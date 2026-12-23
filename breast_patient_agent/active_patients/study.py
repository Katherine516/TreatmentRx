"""Phases A (patients alone), B (agent alone) and C (together), written to a git-ignored folder.

    PYTHONPATH=src:breast_patient_agent python3 -m active_patients.study \
        --raw <main checkout>/artifacts/msk-chord-20261222/raw \
        --cohort <main checkout>/artifacts/msk-chord-20261222/derived-v2/cohort.json \
        --out <main checkout>/artifacts/msk-chord-20261222/active-patients-v1 --replicates 40 --jobs 8

`real_data` must be importable (it lives beside this package). Aggregate output
only: counts under 11 are shown as "<11" (`real_data.study.small`). The
patient-level episodes, the fitted behaviour model and a sample transcript stay
in the output folder, which must be under `artifacts/` and must not exist yet.
"""
from __future__ import annotations

import argparse
import collections
from concurrent.futures import ProcessPoolExecutor
import json
import math
import pathlib
import random
import shutil
import statistics
import time

from active_patients import assumptions as asm
from active_patients import behaviour as bh
from active_patients import loop
from active_patients import world as aw
from real_data import agent as ag
from real_data import study as rs
from real_data import survival as sv
from real_data import world as wd

SEED = 20261224
SIM_PATIENTS = 20000
CHECK_MONTHS = (6, 12, 18, 24)
TRANSCRIPT_PATIENTS = 200
MAIN = "main"


def _r(x, k=4):
    return None if x is None else round(x, k)


def _ms(values):
    values = [v for v in values if v is not None]
    if len(values) < 2:
        return None
    return dict(mean=round(statistics.mean(values), 5), se=round(statistics.stdev(values) / math.sqrt(len(values)), 5))


# Phase A: the patient agents alone --------------------------------------------------------

def _observed_exits(cohort, episodes):
    out = collections.Counter()
    for r, ep in zip(cohort, episodes):
        out[(r["a"], ep["exit"] or "on the line at death, censoring or month 24")] += 1
        states = collections.Counter(s for s, *_ in ep["states"])
        out[(r["a"], "any pause")] += states["paused"] > 0
        out[(r["a"], "any missed follow-up")] += states["lost"] > 0
    return out


def _simulated_exits(world, n, seed):
    rng = random.Random(seed)
    out = collections.Counter()
    arms = collections.Counter()
    for _ in range(n):
        base = world.rows[rng.randrange(len(world.rows))]
        a = int(rng.random() < world.ps(base))
        arms[a] += 1
        traj = world.patient(base, rng, a)
        end = min(traj["censor"], aw.TAU, traj["death"] if traj["death"] is not None else math.inf)
        seen = [name for t, name, _ in traj["events"] if t < end]
        line = next((x for x in seen if x in ("progression_end", "stop_early", "switch")), None)
        out[(a, line or "on the line at death, censoring or month 24")] += 1
        out[(a, "any pause")] += "pause" in seen
        out[(a, "any missed follow-up")] += "miss_follow_up" in seen
    return out, arms


def phase_a(raw, cohort, episodes, model, world):
    obs = _observed_exits(cohort, episodes)
    sim, arms = _simulated_exits(world, SIM_PATIENTS, SEED)
    n = collections.Counter(r["a"] for r in cohort)
    table = {}
    for a, arm in enumerate(ag.ARMS):
        rows = {}
        for (arm_a, kind), count in sorted(obs.items()):
            if arm_a == a:
                rows[kind] = dict(observed=rs.small(count), observed_share=round(count / n[a], 3)
                                  if count >= rs.SMALL_CELL else "suppressed",
                                  simulated_share=round(sim[(a, kind)] / arms[a], 3))
        table[arm] = dict(patients=n[a], exits=rows)
    hazard_ratios = {}
    for name, beta in model.coefficients.items():
        k = len(beta) - len(bh.COVARIATE_NAMES)
        hazard_ratios[name] = {c: round(math.exp(b), 2) for c, b in zip(bh.COVARIATE_NAMES, beta[k:])}
        if name in model.arm_pieces:
            pieces = k // 2
            hazard_ratios[name]["chemotherapy, by piece from month {}".format(
                "/".join("{:g}".format(c) for c in model.cuts))] = [
                round(math.exp(beta[k] + beta[pieces + j]), 2) for j in range(pieces)]
    hit, total = bh.placebo_progression_share(raw, cohort)
    sim_rows = world.draw(SIM_PATIENTS, SEED + 1)
    survival = {}
    for a, arm in enumerate(ag.ARMS):
        real = [r for r in cohort if r["a"] == a]
        fake = [r for r in sim_rows if r["a"] == a]
        km_r = sv.kaplan_meier([r["time"] for r in real], [r["event"] for r in real])
        km_s = sv.kaplan_meier([r["time"] for r in fake], [r["event"] for r in fake])
        survival[arm] = dict(observed={m: round(sv.survival_at(km_r, m), 3) for m in CHECK_MONTHS},
                             simulated={m: round(sv.survival_at(km_s, m), 3) for m in CHECK_MONTHS})
    death = model.death_fit
    death_report = dict(hr_after_progression_end=round(math.exp(death["done"]), 2),
                        hr_off_therapy_descriptive_confounded=round(math.exp(death["off_therapy_descriptive"]), 2),
                        deaths_by_state_within_24=rs.collapse(collections.Counter(death["deaths_by_state"])))
    return dict(exits=table, hazard_ratios=hazard_ratios, death=death_report,
                return_rates_per_month={k: round(v, 3) for k, v in model.returns.items()},
                placebo_progression_window=dict(with_report=rs.small(hit), on_line=total,
                                                share=round(hit / total, 3)),
                overall_survival=survival, world=world.label)


# Phase B: the TreatmentRx agent alone, on the real cohort ----------------------------------

def _real_pp_rows(cohort, episodes):
    """The real rows with the first deviation and the end of `on`, in months (patient-level; memory only)."""
    out = []
    for r, ep in zip(cohort, episodes):
        deviation, left = math.inf, math.inf
        for state, a, b, exit_ in ep["states"]:
            if state == "on" and exit_ in ("paused", "lost", "stopped", "switched"):
                deviation = min(deviation, b)
            if state == "on" and exit_ == "done":
                left = min(left, b)
        out.append(dict(r, deviation=deviation, left_on=left))
    return out


def _agent_summary(rows, y, label):
    fit = ag.fit_agent(rows, y)
    decisions = [ag.RealDataAgent(fit, rows=rows).decide(r) for r in rows]
    return dict(target=label, selection=fit.combination.name, gate_passed=fit.diagnostics["passed"],
                aipw_contrast=_r(fit.diagnostics["aipw"]), aipw_se=_r(fit.diagnostics["aipw_se"]),
                allowance=_r(fit.allowance(fit.combination, rows)),
                status=rs.suppressed_row(rs.statuses(decisions)),
                top_is_chemotherapy_share=round(sum(d["top"] for d in decisions) / len(decisions), 3),
                mean_model_contrast=_r(statistics.mean(d["difference"] for d in decisions)))


def phase_b(cohort, episodes, world):
    itt = rs.outcome(cohort)
    rows = _real_pp_rows(cohort, episodes)
    pp = world.ipcw_outcome(rows)
    deviated = sum(r["deviation"] <= min(r["time"], aw.TAU) for r in rows)
    return dict(itt=_agent_summary(cohort, itt, "intention to treat (pseudo-RMST24)"),
                per_protocol=_agent_summary(rows, pp, "per protocol (IPCW, censored at first deviation)"),
                patients_deviating_before_24=rs.small(deviated))


# Phase C: together --------------------------------------------------------------------

_WORLDS = {}


def _init(worlds):
    global _WORLDS
    _WORLDS = worlds


def _policies(fit):
    out = {n: fit.single(n) for n in ag.LEARNERS}
    for s in ag.SELECTORS:
        out["selector " + s] = fit.selected(s)
    out["cv_single"] = fit.single_learner_cv()
    return out


def task(args):
    """One replicate cohort of one configuration: fit each target, return actions over the world's rows."""
    config, seed = args
    world = _WORLDS[config["world"]]
    scale = config["scale"]
    data = world.draw(config["n"], seed, scale)
    targets = {"itt": rs.outcome(data)}
    if "pp" in config["targets"]:
        targets["pp_ipcw"] = world.ipcw_outcome(data, scale)
        targets["pp_naive"] = aw.naive_pp(data)
    out = dict(config=config["name"], seed=seed, fits={})
    for name, y in targets.items():
        fit = ag.fit_agent(data, y)
        res = dict(actions={p: [ag.greedy(m, r) for r in world.rows] for p, m in _policies(fit).items()},
                   gate_passed=fit.diagnostics["passed"], allowance=fit.allowance(fit.combination, data),
                   mean_contrast=statistics.mean(fit.combination.contrast(r)[0] for r in world.rows))
        for label, agent in (("gate on", ag.RealDataAgent(fit, rows=data)),
                             ("gate off", ag.RealDataAgent(fit, causal_gate=False))):
            if label == "gate off" and not config.get("gate_off"):
                continue
            decisions = [agent.decide(r) for r in world.rows]
            res["system " + label] = [d["action"] for d in decisions]
            res["status " + label] = dict(collections.Counter(d["status"] for d in decisions))
        out["fits"][name] = res
    return out


def tables(world, scales, kappas):
    """R[(scale, kappa, start)][a] over the world's rows: the per-patient values every valuation needs."""
    out = {}
    for s in scales:
        for k in (kappas if s == 1.0 else (1.0,)):
            for start in ("on", "stopped"):
                out[(s, k, start)] = [[world._rmst(r, a, s, k, start) for r in world.rows] for a in (0, 1)]
    return out


def valuate(world, t, scale, actions, rho, kappa, pi):
    """Mean exact RMST24 fraction when every patient is advised `actions[i]` (an arm or None)."""
    on = {k: t[(scale, k, "on")] for k in {1.0, kappa}}
    off = {k: t[(scale, k, "stopped")] for k in {1.0, kappa}}
    total = 0.0
    for i, r in enumerate(world.rows):
        def v(a, k):
            return (1 - pi) * on[k][a][i] + pi * off[k][a][i]
        e1 = world.ps(r)
        a = actions[i]
        if a is None:
            total += e1 * v(1, 1.0) + (1 - e1) * v(0, 1.0)
        else:
            e = e1 if a else 1 - e1
            total += e * v(a, 1.0) + (1 - e) * (rho * v(a, kappa) + (1 - rho) * v(1 - a, 1.0))
    return total / len(world.rows)


def summarize(world, t, scale, results, target, setting):
    """Regret, the gate and the system for one target under one execution setting, over replicates."""
    rho, kappa, pi = setting
    m = len(world.rows)
    best = [max(0, 1, key=lambda a, i=i: valuate_one(world, t, scale, i, a, rho, kappa, pi)) for i in range(m)]
    oracle = valuate(world, t, scale, best, rho, kappa, pi)
    usual = valuate(world, t, scale, [None] * m, rho, kappa, pi)
    truth = [t[(scale, 1.0, "on")][1][i] - t[(scale, 1.0, "on")][0][i] for i in range(m)]
    pp_truth = [t[(0.0, 1.0, "on")][1][i] - t[(0.0, 1.0, "on")][0][i] for i in range(m)] if (0.0, 1.0, "on") in t \
        else truth
    per = collections.defaultdict(list)
    for res in results:
        fit = res["fits"][target]
        for p, acts in fit["actions"].items():
            per[p].append(valuate(world, t, scale, acts, rho, kappa, pi))
        for key in [k for k in fit if k.startswith("system ")]:
            label = key[len("system "):]
            acts = fit[key]
            per["system " + label].append(valuate(world, t, scale, acts, rho, kappa, pi))
            rec = [i for i, a in enumerate(acts) if a is not None]
            per["recommended " + label].append(len(rec) / m)
            per["wrong itt " + label].append(sum(truth[i] * (1 if acts[i] else -1) < 0 for i in rec) / len(rec)
                                             if rec else None)
            per["wrong pp " + label].append(sum(pp_truth[i] * (1 if acts[i] else -1) < 0 for i in rec) / len(rec)
                                            if rec else None)
            statuses = fit["status " + label]
            for s in rs.STATUSES:
                per["share {} {}".format(s, label)].append(statuses.get(s, 0) / m)
        per["chemo share combination"].append(sum(fit["actions"]["selector rule"]) / m)
        per["mean contrast"].append(fit["mean_contrast"])
        per["gate passed"].append(float(fit["gate_passed"]))
    policies = list(ag.LEARNERS) + ["selector " + s for s in ag.SELECTORS] + ["cv_single"]
    regret = {p: _ms([oracle - v for v in per[p]]) for p in policies + [k for k in per if k.startswith("system ")]}
    paired = {}
    for p in list(ag.LEARNERS) + ["cv_single"]:
        d = _ms([a - b for a, b in zip(per["selector rule"], per[p])])
        d["share_positive"] = round(sum(a > b for a, b in zip(per["selector rule"], per[p])) / len(results), 3)
        paired["rule - " + p] = d
    passes = all(paired["rule - " + p]["mean"] - 2 * paired["rule - " + p]["se"] > 0 for p in ag.LEARNERS)
    systems = {}
    for key in [k for k in per if k.startswith("system ")]:
        label = key[len("system "):]
        systems[label] = dict(minus_usual_care=_ms([v - usual for v in per[key]]),
                              recommended_share=_ms(per["recommended " + label]),
                              wrong_share_itt_truth=_ms(per["wrong itt " + label]),
                              wrong_share_pp_truth=_ms(per["wrong pp " + label]),
                              status_shares={s: _ms(per["share {} {}".format(s, label)]) for s in rs.STATUSES})
    return dict(setting=asm.label(rho=rho, kappa=kappa, pi=pi), oracle=round(oracle, 5),
                usual_care=round(usual, 5), oracle_minus_usual_care=round(oracle - usual, 5),
                regret=regret, paired=paired, gate_passes_every_fixed_learner=passes, systems=systems,
                combination_chemo_share=_ms(per["chemo share combination"]),
                mean_model_contrast=_ms(per["mean contrast"]),
                truth_mean_contrast=dict(itt=round(statistics.mean(truth), 5),
                                         pp=round(statistics.mean(pp_truth), 5)),
                causal_gate_passed_share=round(statistics.mean(per["gate passed"]), 3))


def valuate_one(world, t, scale, i, a, rho, kappa, pi):
    r = world.rows[i]

    def v(arm, k):
        return (1 - pi) * t[(scale, k, "on")][arm][i] + pi * t[(scale, k, "stopped")][arm][i]
    e = world.ps(r) if a else 1 - world.ps(r)
    return e * v(a, 1.0) + (1 - e) * (rho * v(a, kappa) + (1 - rho) * v(1 - a, 1.0))


def settings_main():
    out = [("perfect execution", (1.0, 1.0, 0.0)),
           ("default", (asm.RHO_DEFAULT, asm.KAPPA_DEFAULT, asm.PI_DEFAULT))]
    out += [("rho {:g}".format(r), (r, 1.0, asm.PI_DEFAULT)) for r in asm.RHO_SWEEP]
    out += [("kappa {:g}".format(k), (asm.RHO_DEFAULT, k, asm.PI_DEFAULT)) for k in asm.KAPPA_SWEEP]
    out += [("never-start {:g}".format(p), (asm.RHO_DEFAULT, 1.0, p)) for p in asm.PI_SWEEP]
    seen, unique = set(), []
    for name, s in out:
        if s not in seen:
            seen.add(s)
            unique.append((name, s))
    return unique


def configs(n):
    out = [dict(name=MAIN, world="theta default", scale=1.0, targets=("itt",), n=n, gate_off=True),
           dict(name=MAIN + ", 4x cohort", world="theta default", scale=1.0, targets=("itt",), n=4 * n, gate_off=True)]
    for s in asm.SCALE_SWEEP:
        if s != 1.0:
            out.append(dict(name="persistence scale {:g}".format(s), world="theta default", scale=s,
                            targets=("itt", "pp") if s > 0 else ("itt",), n=n))
    out.append(dict(name="persistence scale 1, per protocol", world="theta default", scale=1.0,
                    targets=("itt", "pp"), n=n))
    for th in asm.THETA_SWEEP:
        if th != asm.THETA_DEFAULT:
            out.append(dict(name="HR off {:.2f}".format(math.exp(th)), world="theta {:.4f}".format(th), scale=1.0,
                            targets=("itt",), n=n))
    out.append(dict(name="heterogeneous world (interaction penalty 2)", world="heterogeneous", scale=1.0,
                    targets=("itt",), n=n))
    return out


def phase_c(worlds, n, replicates, jobs):
    plan = configs(n)
    seeds = [SEED + 1000 * i for i in range(replicates)]
    tasks = sorted(((c, s) for c in plan for s in seeds), key=lambda cs: -cs[0]["n"])  # big cohorts first
    with ProcessPoolExecutor(max_workers=jobs, initializer=_init, initargs=(worlds,)) as pool:
        results = list(pool.map(task, tasks, chunksize=1))
    by = collections.defaultdict(list)
    for r in results:
        by[r["config"]].append(r)
    report = {}
    for c in plan:
        world = worlds[c["world"]]
        scales = sorted({c["scale"], 0.0, 1.0})
        t = tables(world, scales, asm.KAPPA_SWEEP if c["name"].startswith(MAIN) else (1.0,))
        entry = dict(world=world.label, persistence_scale=c["scale"], n=c["n"], replicates=len(by[c["name"]]))
        targets = ["itt"] + (["pp_ipcw", "pp_naive"] if "pp" in c["targets"] else [])
        settings = settings_main() if c["name"].startswith(MAIN) else [
            ("perfect execution", (1.0, 1.0, 0.0)), ("default", (asm.RHO_DEFAULT, asm.KAPPA_DEFAULT, asm.PI_DEFAULT))]
        for target in targets:
            entry[target] = {name: summarize(world, t, c["scale"], by[c["name"]], target, s) for name, s in settings}
        report[c["name"]] = entry
    return report


# Main ---------------------------------------------------------------------------------

def transcript(world, rows, path, seed=SEED):
    y = rs.outcome(rows)
    fit = ag.fit_agent(rows, y)
    agent = ag.RealDataAgent(fit, rows=rows)
    log = []
    out = loop.run(world, agent, TRANSCRIPT_PATIENTS, seed, asm.RHO_DEFAULT, asm.KAPPA_DEFAULT, asm.PI_DEFAULT,
                   log=log)
    with open(path, "w") as handle:
        for m in log:
            handle.write(json_line(m) + "\n")
    exact = statistics.mean(loop.expected(world, base, adv, asm.RHO_DEFAULT, asm.KAPPA_DEFAULT, asm.PI_DEFAULT)
                            for base, adv, _, _ in out)
    sampled = [real for _, _, _, real in out]
    kinds = collections.Counter(m["kind"] for m in log)
    actions = collections.Counter(m["action"] for m in log if m["kind"] == loop.KIND)
    return dict(patients=TRANSCRIPT_PATIENTS, messages=dict(kinds), patient_actions={k: rs.small(v) for k, v in
                                                                                       sorted(actions.items())},
                exact_mean=round(exact, 4), sampled_mean=round(statistics.mean(sampled), 4),
                sampled_se=round(statistics.stdev(sampled) / math.sqrt(len(sampled)), 4))


def json_line(m):
    from agent_loop import protocol
    return protocol.dumps(m)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--raw", required=True)
    parser.add_argument("--cohort", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--replicates", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args(argv)
    out = pathlib.Path(args.out)
    if "artifacts" not in out.resolve().parts:
        raise SystemExit("refusing to write outside the git-ignored artifacts/ folder")
    if out.exists():
        raise SystemExit("output folder exists; completed result roots are immutable")
    out.mkdir(parents=True)
    shutil.copytree(pathlib.Path(__file__).resolve().parent, out / "source",
                    ignore=shutil.ignore_patterns("__pycache__"))
    t0 = time.time()
    report = dict(version="active-patients-v1", seed=SEED)

    def save():
        report["seconds"] = round(time.time() - t0, 1)
        (out / "report.json").write_text(json.dumps(report, indent=2))

    cohort = json.loads(pathlib.Path(args.cohort).read_text())
    episodes = bh.build(args.raw, cohort)
    (out / "episodes.json").write_text(json.dumps(episodes))
    model = bh.fit(cohort, episodes)
    bh.save(model, out / "behaviour_model.json")
    base, _ = wd.fit_world(cohort)
    heterogeneous, _ = wd.fit_world(cohort, 2.0)
    worlds = {"theta default": aw.ActiveWorld(base, model, asm.THETA_DEFAULT),
              "heterogeneous": aw.ActiveWorld(heterogeneous, model, asm.THETA_DEFAULT)}
    for th in asm.THETA_SWEEP:
        if th != asm.THETA_DEFAULT:
            worlds["theta {:.4f}".format(th)] = aw.ActiveWorld(base, model, th)
    for w in worlds.values():
        for r in w.rows:
            for a in (0, 1):
                w.c(r, a)
    report["phase_a"] = phase_a(args.raw, cohort, episodes, model, worlds["theta default"])
    save()
    report["phase_b"] = phase_b(cohort, episodes, worlds["theta default"])
    save()
    report["transcript_check"] = transcript(worlds["theta default"], cohort, out / "transcript.jsonl")
    save()
    report["phase_c"] = phase_c(worlds, len(cohort), args.replicates, args.jobs)
    save()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
