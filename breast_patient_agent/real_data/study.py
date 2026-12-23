"""The analyses of protocol Sections 7 and 9 (results-v2), written to a git-ignored folder.

    PYTHONPATH=src:breast_patient_agent python3 -m real_data.study \
        --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json \
        --out artifacts/msk-chord-20261222/results-v2 --replicates 40 --jobs 8

Aggregate output only. Categories under SMALL_CELL are merged into "other/unknown"
before counting (and, if that bucket is still small, with the smallest remaining
category), so no reported cell is under 11 and none can be recovered by
subtraction from a reported total. The source of this package is copied into the
output folder, which must not already exist.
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

from real_data import agent as ag
from real_data import survival as sv
from real_data import world as wd

SMALL_CELL = 11
SIM_PATIENTS = 20000
CHECK_MONTHS = (6, 12, 18, 24)
SEED = 20261223
BOOTSTRAPS = 200
WORLD_GAMMAS = (0.5, 1.0, 1.5)
SENSITIVITY_PENALTIES = (2.0, 1e6)
STATUSES = ("recommend", "equipoise", "review", "blocked")


def collapse(counter):
    """Merge categories under SMALL_CELL into 'other/unknown'; merge a still-small bucket further."""
    out = collections.Counter()
    other = 0
    for k, v in counter.items():
        if v < SMALL_CELL:
            other += v
        else:
            out[k] = v
    if other:
        if other < SMALL_CELL and out:
            k = min(out, key=lambda c: (out[c], c))
            other += out.pop(k)
            out["{} or other/unknown".format(k)] = other
        else:
            out["other/unknown"] = other
    return dict(out)


def small(n):
    """A single count with no complement reported."""
    return n if n == 0 or n >= SMALL_CELL else "<{}".format(SMALL_CELL)


def outcome(rows, stratified=False):
    def pseudo(sub):
        return [v / ag.TAU for v in sv.pseudo_rmst([r["time"] for r in sub], [r["event"] for r in sub], ag.TAU)]
    if not stratified:
        return pseudo(rows)
    y = [None] * len(rows)
    for a in (0, 1):
        idx = [i for i, r in enumerate(rows) if r["a"] == a]
        for i, v in zip(idx, pseudo([rows[i] for i in idx])):
            y[i] = v
    return y


def describe(rows):
    out = {}
    for a, arm in enumerate(ag.ARMS):
        sub = [r for r in rows if r["a"] == a]
        km = sv.kaplan_meier([r["time"] for r in sub], [r["event"] for r in sub])
        binary = collections.Counter()
        for r in sub:
            for name in ("visceral", "liver", "cns", "progression", "de_novo", "prior_chemo", "prior_endocrine",
                         "event"):
                binary[name] += r[name]
            binary["CA15-3 missing"] += r["log_ca153"] is None
        out[arm] = dict(
            patients=len(sub), **{k: small(v) for k, v in sorted(binary.items())},
            ecog=collapse(collections.Counter(r["ecog"] for r in sub)),
            outside_treatment=collapse(collections.Counter(r["outside"] for r in sub)),
            cdk_months_median=round(statistics.median(r["cdk_months"] for r in sub), 1),
            km_median_months=sv.median(km),
            km_survival={m: round(sv.survival_at(km, m), 3) for m in CHECK_MONTHS},
            censor_free_24=round(sv.survival_at(sv.reverse_km([r["time"] for r in sub], [r["event"] for r in sub]),
                                                ag.TAU), 3),
            rmst24_months=round(sv.rmst(km, ag.TAU), 2),
            classified_late=small(sum(r.get("classified_late", 0) for r in sub)))
    return out


def statuses(decisions):
    counts = collections.Counter(d["status"] for d in decisions)
    return {k: counts.get(k, 0) for k in STATUSES if counts.get(k, 0)}


def suppressed_row(counts):
    """A status row: cells under SMALL_CELL suppressed, and a second one too if only one would be."""
    small_keys = [k for k, v in counts.items() if 0 < v < SMALL_CELL]
    if len(small_keys) == 1 and len(counts) > 1:
        rest = sorted((v, k) for k, v in counts.items() if k not in small_keys and v)
        if rest:
            small_keys.append(rest[0][1])
    return {k: ("suppressed" if k in small_keys else v) for k, v in counts.items()}


def age_band(r):
    a = r["age"]
    if a is None:
        return "unknown"
    return "<50" if a < 50 else "50-64" if a < 65 else "65+"


def subgroup_tables(rows, decisions):
    tables = {}
    for name, key in (("age band (approximate)", age_band), ("smoking class", lambda r: r["descriptive"]["smoking"]),
                      ("race", lambda r: r["descriptive"]["race"])):
        raw = collections.Counter(key(r) for r in rows)
        merged = collapse(raw)
        label = {}
        for level in raw:
            label[level] = next((m for m in merged if m == level), None) or next(
                m for m in merged if m.endswith("other/unknown"))
        table = {}
        for m in merged:
            sub = [d for r, d in zip(rows, decisions) if label[key(r)] == m]
            table[m] = dict(patients=len(sub), status=suppressed_row(statuses(sub)))
        tables[name] = table
    return tables


def overlap(rows, ps):
    e = [ps[r["key"]] for r in rows]
    out = dict(min=round(min(e), 3), max=round(max(e), 3),
               clipped=small(sum(1 for v in e if v <= ag.CLIP or v >= 1 - ag.CLIP)))
    for a, arm in enumerate(ag.ARMS):
        w = [1 / ps[r["key"]] if a else 1 / (1 - ps[r["key"]]) for r in rows if r["a"] == a]
        out["ess " + arm] = round(sum(w) ** 2 / sum(v * v for v in w), 1)
    return out


def _round(d, k=4):
    return {key: round(v, k) if isinstance(v, float) else v for key, v in d.items()}


def bootstrap_ratio(rows, y_unused, fit, model):
    """Patient bootstrap of the selected model's contrast, pseudo-values recomputed on each resample,
    penalties and weights held at the full-sample fit. Returns the median ratio of bootstrap SE to
    sandwich SE over the cohort's patients."""
    rng = random.Random(SEED)
    draws = [[] for _ in rows]
    for b in range(BOOTSTRAPS):
        sample = [dict(rows[rng.randrange(len(rows))]) for _ in rows]
        for i, r in enumerate(sample):
            r["key"] = "{}#{}".format(r["key"], i)
        yb = outcome(sample)
        library = {}
        for name, learner in fit.library.items():
            if name == "tabular":
                library[name] = ag.fit_tabular(sample, yb, None, library["core"], covariance=False)
            else:
                library[name] = ag.fit_ridge(name, sample, yb, None, penalty=learner.penalty, covariance=False)
        boot = ag.Combination(library, model.weights)
        for i, r in enumerate(rows):
            draws[i].append(boot.q(r, 1) - boot.q(r, 0))
    ratios = []
    for i, r in enumerate(rows):
        _, se = model.contrast(r)
        if se > 0:
            ratios.append(statistics.stdev(draws[i]) / se)
    return dict(bootstraps=BOOTSTRAPS, median_ratio=round(statistics.median(ratios), 3),
                quartiles=[round(v, 3) for v in statistics.quantiles(ratios, n=4)])


def real_fit(rows):
    y = outcome(rows)
    fit = ag.fit_agent(rows, y)
    model = fit.combination
    vertex = {n: tuple((m, float(m == n)) for m in ag.LEARNERS) for n in ag.LEARNERS}
    policies = {n: fit.single(n) for n in ag.LEARNERS}
    for s in ag.SELECTORS:
        policies["selector " + s] = fit.selected(s)
    decisions = {"gate off": [ag.RealDataAgent(fit, causal_gate=False).decide(r) for r in rows]}
    for g in ag.GAMMAS:
        decisions["gate on, Gamma {:g}".format(g)] = [ag.RealDataAgent(fit, gamma=g, rows=rows).decide(r)
                                                       for r in rows]
    primary = decisions["gate on, Gamma 1"]
    recommended = {k: dict(collections.Counter(ag.ARMS[d["action"]] for d in v if d["action"] is not None))
                   for k, v in decisions.items()}
    nested, nested_se, scores = ag.nested_value(rows, y)
    paired, paired_se = ag.mean_se([s - v for s, v in zip(scores, y)])
    diag = fit.diagnostics
    survivors = [d for d in primary if d["action"] is not None and d["robust_lower"] <= 0.02]
    return dict(
        cv_value={n: round(fit.cv_values[w], 4) for n, w in vertex.items()},
        cv_se={n: round(fit.cv_ses[w], 4) for n, w in vertex.items()},
        selections={s: ag.Combination(fit.library, w).name for s, w in fit.selections.items()},
        argmax_cv_value=round(fit.cv_values[fit.selections["argmax"]], 4),
        nested_value=round(nested, 4), nested_se=round(nested_se, 4),
        nested_minus_observed=round(paired, 4), nested_minus_observed_se=round(paired_se, 4),
        observed_policy_value=round(sum(y) / len(y), 4),
        penalties={n: getattr(l, "penalty", None) or getattr(getattr(l, "base", None), "penalty", None)
                   for n, l in fit.library.items()},
        calibration_error={n: round(v, 4) for n, v in fit.calibration.items()},
        chemo_share={n: round(sum(ag.greedy(m, r) for r in rows) / len(rows), 3) for n, m in policies.items()},
        diagnostics=dict(passed=diag["passed"], ess_ratio=_round(diag["ess_ratio"], 3),
                         max_weighted_smd=round(diag["max_weighted_smd"], 4),
                         clipped_share=round(diag["clipped_share"], 4),
                         aipw_contrast=round(diag["aipw"], 4), aipw_se=round(diag["aipw_se"], 4),
                         b_loo_by_group=_round(diag["loo"]), b_loo=round(diag["b_loo"], 4),
                         b_cal=round(abs(sum(model.contrast(r)[0] for r in rows) / len(rows) - diag["aipw"]), 4),
                         allowance=round(fit.allowance(model, rows), 4)),
        status={k: suppressed_row(statuses(v)) for k, v in decisions.items()},
        recommended={k: {a: small(n) for a, n in v.items()} for k, v in recommended.items()},
        recommendations_surviving_at_or_below_bar=small(len(survivors)),
        selected_contrast_quartiles=[round(v, 4) for v in statistics.quantiles(
            [d["difference"] for d in primary], n=4)],
        contrast_se_median=round(statistics.median(d["se"] for d in primary), 4),
        positivity_review=small(sum(1 for r in rows
                                    if not ag.POSITIVITY[0] <= ag.raw_propensity(fit.propensity_beta, r)
                                    <= ag.POSITIVITY[1])),
        overlap=overlap(rows, fit.propensities),
        observed_chemo_share=round(sum(r["a"] for r in rows) / len(rows), 3),
        bootstrap=bootstrap_ratio(rows, y, fit, model),
        subgroups=subgroup_tables(rows, primary)), fit, y


def sensitivity(rows):
    """D6: the ECOG-available subset, and arm-stratified pseudo-values."""
    sub = [r for r in rows if r["ecog"] != "missing"]
    ys = outcome(sub)
    fit = ag.fit_agent(sub, ys)
    decisions = [ag.RealDataAgent(fit, rows=sub).decide(r) for r in sub]
    strat = outcome(rows, stratified=True)
    a, se = ag.aipw_contrast(rows, strat)
    return dict(ecog_available=dict(patients=len(sub), aipw_contrast=round(fit.diagnostics["aipw"], 4),
                                    aipw_se=round(fit.diagnostics["aipw_se"], 4),
                                    endocrine_better_share=round(sum(1 - ag.greedy(fit.combination, r)
                                                                     for r in sub) / len(sub), 3),
                                    gate_passed=fit.diagnostics["passed"],
                                    status=suppressed_row(statuses(decisions))),
                arm_stratified_pseudo=dict(aipw_contrast=round(a, 4), aipw_se=round(se, 4)))


def calibration_check(world, rows):
    sim = world.draw(SIM_PATIENTS, seed=SEED)
    out = {}
    for a, arm in enumerate(ag.ARMS):
        real = [r for r in rows if r["a"] == a]
        fake = [r for r in sim if r["a"] == a]
        km_r = sv.kaplan_meier([r["time"] for r in real], [r["event"] for r in real])
        km_s = sv.kaplan_meier([r["time"] for r in fake], [r["event"] for r in fake])
        obs = {m: round(sv.survival_at(km_r, m), 3) for m in CHECK_MONTHS}
        simu = {m: round(sv.survival_at(km_s, m), 3) for m in CHECK_MONTHS}
        out[arm] = dict(observed=obs, simulated=simu, max_gap=round(max(abs(obs[m] - simu[m]) for m in CHECK_MONTHS), 3),
                        observed_median=sv.median(km_r), simulated_median=sv.median(km_s),
                        observed_share=round(len(real) / len(rows), 3), simulated_share=round(len(fake) / len(sim), 3))
    truth = [(world.truth(r, 0), world.truth(r, 1)) for r in world.rows]
    diffs = [t1 - t0 for t0, t1 in truth]
    out["world"] = dict(
        label=world.label, interaction_penalty=world.interaction_penalty,
        average_effect_chemo_minus_endocrine=round(sum(diffs) / len(diffs), 4),
        share_chemo_better=round(sum(d > 0 for d in diffs) / len(diffs), 3),
        share_effect_over_threshold=round(sum(abs(d) > 0.02 for d in diffs) / len(diffs), 3),
        contrast_quartiles=[round(v, 4) for v in statistics.quantiles(diffs, n=4)],
        oracle=round(sum(max(t) for t in truth) / len(truth), 4),
        usual_care=round(world.usual_care_value(), 4),
        all_endocrine=round(sum(t[0] for t in truth) / len(truth), 4),
        all_chemo=round(sum(t[1] for t in truth) / len(truth), 4))
    return out


_WORLD = None


def _init(world):
    global _WORLD
    _WORLD = world


def _system(agent, world, truth, usual, detail=None):
    """Value, recommended share and wrong share; if `detail` is a dict, it also receives where the
    gain over usual care comes from: a recommendation of a gains (chance usual care gives the other
    arm) x (true benefit of a), so few, large, likely switches can beat many small ones."""
    value, recommended, wrong = 0.0, 0, 0
    by_arm, benefit, switch = [0, 0], [], []
    for r, t, u in zip(world.rows, truth, usual):
        d = agent.decide(r)
        if d["action"] is None:
            value += u
        else:
            a = d["action"]
            recommended += 1
            wrong += t[a] < t[1 - a]
            value += t[a]
            by_arm[a] += 1
            benefit.append(t[a] - t[1 - a])
            e = world.ps(r)
            switch.append(1 - e if a == 1 else e)
    n = len(truth)
    if detail is not None:
        detail.update(
            recommended_endocrine=by_arm[0] / n, recommended_chemo=by_arm[1] / n,
            benefit=statistics.mean(benefit) if benefit else None,
            switch_chance=statistics.mean(switch) if switch else None,
            gain=sum(b * c for b, c in zip(benefit, switch)) / n)
    return value / n, recommended / n, (wrong / recommended if recommended else None)


def replicate(args):
    seed, n = args
    world = _WORLD
    rows = world.draw(n, seed)
    y = outcome(rows)
    fit = ag.fit_agent(rows, y)
    truth = [(world.truth(r, 0), world.truth(r, 1)) for r in world.rows]
    usual = [world.usual_care(r) for r in world.rows]
    m = len(truth)

    def value(model):
        return sum(t[ag.greedy(model, r)] for r, t in zip(world.rows, truth)) / m

    out = {name: value(fit.single(name)) for name in ag.LEARNERS}
    for s in ag.SELECTORS:
        out["selector " + s] = value(fit.selected(s))
        out["weights " + s] = fit.selected(s).name
    out["cv_single"] = value(fit.single_learner_cv())
    out["oracle"] = sum(max(t) for t in truth) / m
    out["usual_care"] = sum(usual) / m
    model = fit.combination
    for label, agent in (("gate off", ag.RealDataAgent(fit, causal_gate=False)),
                         ("gate on", ag.RealDataAgent(fit, rows=rows))):
        detail = {}
        v, rec, wrong = _system(agent, world, truth, usual, detail)
        out["detail " + label] = detail
        out["system " + label] = v
        out["recommended " + label] = rec
        out["wrong " + label] = wrong
    out["gate passed"] = fit.diagnostics["passed"]
    out["allowance"] = fit.allowance(model, rows)
    z = ag._z(0.05)
    cover = inflated = 0
    ratio = []
    for r, t in zip(world.rows, truth):
        d, se = model.contrast(r)
        err = abs(d - (t[1] - t[0]))
        cover += err <= z * se
        inflated += err <= 1.25 * z * se
        if err > 0:
            ratio.append(se / err)
    out["coverage"] = cover / m
    out["coverage inflated"] = inflated / m
    out["se over error median"] = statistics.median(ratio)
    return out


def _ms(values):
    values = [v for v in values if v is not None]
    if len(values) < 2:
        return None
    return dict(mean=round(statistics.mean(values), 5), se=round(statistics.stdev(values) / math.sqrt(len(values)), 5))


def run_replicates(world, n, replicates, jobs):
    """Per-cohort results for `replicates` cohorts of size n; the seeds depend only on the index."""
    seeds = [(SEED + 1000 * i, n) for i in range(replicates)]
    with ProcessPoolExecutor(max_workers=jobs, initializer=_init, initargs=(world,)) as pool:
        return list(pool.map(replicate, seeds))


def gate(world, n, replicates, jobs):
    return summarize(world, n, run_replicates(world, n, replicates, jobs))


def summarize(world, n, results):
    replicates = len(results)
    policies = list(ag.LEARNERS) + ["selector " + s for s in ag.SELECTORS] + ["cv_single", "system gate off",
                                                                             "system gate on", "usual_care"]
    regret = {p: _ms([r["oracle"] - r[p] for r in results]) for p in policies}
    paired = {}
    for s in ag.SELECTORS:
        for p in list(ag.LEARNERS) + ["cv_single"]:
            d = _ms([r["selector " + s] - r[p] for r in results])
            d["share_positive"] = round(sum(r["selector " + s] > r[p] for r in results) / len(results), 3)
            paired["{} - {}".format(s, p)] = d
    passes = {s: all(paired["{} - {}".format(s, p)]["mean"] - 2 * paired["{} - {}".format(s, p)]["se"] > 0
                     for p in ag.LEARNERS) for s in ag.SELECTORS}
    systems = {}
    for label in ("gate off", "gate on"):
        systems[label] = dict(
            minus_usual_care=_ms([r["system " + label] - r["usual_care"] for r in results]),
            recommended_share=_ms([r["recommended " + label] for r in results]),
            wrong_share_of_recommended=_ms([r["wrong " + label] for r in results]),
            replicates_with_recommendations=sum(r["wrong " + label] is not None for r in results))
    return dict(world=world.label, n=n, replicates=replicates, regret=regret, paired=paired,
                gate_passes_every_fixed_learner=passes,
                distinct_weights={s: len({r["weights " + s] for r in results}) for s in ag.SELECTORS},
                rule_weights=dict(collections.Counter(r["weights rule"] for r in results).most_common(5)),
                systems=systems, causal_gate_passed_share=round(sum(r["gate passed"] for r in results) / len(results), 3),
                allowance=_ms([r["allowance"] for r in results]),
                coverage=_ms([r["coverage"] for r in results]),
                coverage_inflated=_ms([r["coverage inflated"] for r in results]),
                se_over_error_median=_ms([r["se over error median"] for r in results]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--replicates", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--large", type=int, default=2800, help="second size, primary world only")
    args = parser.parse_args(argv)
    out = pathlib.Path(args.out)
    if "artifacts" not in out.resolve().parts:
        raise SystemExit("refusing to write outside the git-ignored artifacts/ folder")
    if out.exists():
        raise SystemExit("output folder exists; completed result roots are immutable")
    out.mkdir(parents=True)
    shutil.copytree(pathlib.Path(__file__).resolve().parent, out / "source",
                    ignore=shutil.ignore_patterns("__pycache__"))
    rows = json.loads(pathlib.Path(args.cohort).read_text())
    t0 = time.time()
    report = dict(version=wd.VERSION, cohort=len(rows), describe=describe(rows))

    def save():
        report["seconds"] = round(time.time() - t0, 1)
        (out / "report.json").write_text(json.dumps(report, indent=2))

    report["real_fit"], _, _ = real_fit(rows)
    save()
    report["sensitivity"] = sensitivity(rows)
    save()
    primary, deviance = wd.fit_world(rows)
    report["interaction_penalty_deviance"] = deviance
    worlds = [primary] + [wd.fit_world(rows, p)[0] for p in SENSITIVITY_PENALTIES]
    worlds += [wd.confounded(primary, g) for g in WORLD_GAMMAS]
    report["worlds"] = {}
    report["gate"] = []
    for w in worlds:
        report["worlds"][w.label] = calibration_check(w, rows)
        save()
        report["gate"].append(gate(w, len(rows), args.replicates, args.jobs))
        save()
    report["gate"].append(gate(primary, args.large, args.replicates, args.jobs))
    save()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
