"""Why did the omitted modifier enlarge sharing's cost? Probe and confirmation sizing.

Opt-in research only. Protocol: `docs/TERMINAL_SHARING_PROBE_PROTOCOL_20261021.md`.
Part A fits the dial endpoints on N = 40,000 cohorts, where estimation noise
is negligible, so an interaction that survives there is structural. Part B
replicates the development pipeline on fresh seeds with two modifier shapes.
The sizing step reads development and Part B records and reports replicate
counts for the confirmation's primary hypotheses; it launches nothing.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
import os
from pathlib import Path
from statistics import NormalDist, mean, stdev

from treatmentrx.estimation import terminal_sharing as dial
from treatmentrx.feedback import terminal_sharing as study
from treatmentrx.feedback.terminal_study import atomic_json, environment, source_identity
from treatmentrx.simulation import terminal_sharing as world

LARGE = dict(n=40_000, seeds=3, kappas=[0.0, 0.25, 0.5, 1.0], omitted=[0.0, 0.3, 0.6, 0.9],
             learners=["shared", "pool_30", "pool_0.1"])
REPLICATION = dict(kappas=[0.0, 0.25, 0.5, 1.0], sizes=[300, 1000], replicates=20, folds=5,
                   settings=[[0.0, "constant"], [0.6, "constant"], [0.6, "stage_varying"]])
# H3's tolerance: the accepted 15-20% loss frequency plus a .05 margin.
LOSS_MARGIN, LOSS_TOLERANCE, LOSS_PLANNING_FLOOR = 0.02, 0.25, 0.20
NONINFERIORITY, ALPHA, POWER = 0.01, 0.05, 0.80


def large_settings(config):
    for k in config["kappas"]:
        for o in config["omitted"]:
            for shape in (("constant",) if o == 0 else world.MODIFIERS):
                for r in range(config["seeds"]):
                    yield (float(k), float(o), shape, r)


def large_task(args):
    kappa, omitted, modifier, replicate = args
    try:
        target = world.SharingTarget(kappa, omitted, modifier=modifier)
        n = LARGE["n"]
        cohort = world.generate(n, study.seed("probe", kappa, omitted, n, replicate, "large", modifier), target)
        best = world.optimal_value(target)
        out = {}
        for name in LARGE["learners"]:
            table = world.policy_table(dial.fit_dial_member(cohort, target, name))
            out[name] = dict(regret=best - world.policy_value(target, table),
                             table=[[table[t][s] for s in world.STATES] for t in range(4)])
        return dict(key=list(args), result=out, error=None)
    except Exception as error:  # Failures stay in the denominator.
        return dict(key=list(args), result=None, error=f"{type(error).__name__}: {error}")


def replication_tasks(config):
    return [("probe", float(k), float(o), int(n), r, config["folds"], shape) for o, shape in config["settings"]
            for k in config["kappas"] for n in config["sizes"] for r in range(config["replicates"])]


def analyze_large(records):
    ok = [r for r in records if r["result"]]
    groups = {}
    for r in ok:
        groups.setdefault(tuple(r["key"][:3]), []).append(r)
    gap = {key: mean(r["result"]["shared"]["regret"] - r["result"]["pool_0.1"]["regret"] for r in rows)
           for key, rows in groups.items()}
    cells = []
    for (k, o, shape), rows in sorted(groups.items()):
        base = groups.get((k, 0.0, "constant"), [])
        agreement = {}
        for name in ("shared", "pool_0.1"):
            pairs = [(a["result"][name]["table"], b["result"][name]["table"]) for a in rows for b in base
                     if a["key"][3] == b["key"][3]]
            agreement[name] = (mean(sum(x == y for ta, tb in zip(p, q) for x, y in zip(ta, tb)) / (4*len(world.STATES))
                                    for p, q in pairs) if pairs else None)
        cells.append(dict(kappa=k, omitted=o, modifier=shape, completed=len(rows),
                          regret={name: mean(r["result"][name]["regret"] for r in rows) for name in LARGE["learners"]},
                          sharing_gap=gap[(k, o, shape)],
                          interaction=gap[(k, o, shape)] - gap[(k, 0.0, "constant")] if (k, 0.0, "constant") in gap else None,
                          table_agreement_with_omitted_zero=agreement))
    return cells


def _large(cells, k, o, shape="constant"):
    return next((c for c in cells if (c["kappa"], c["omitted"], c["modifier"]) == (k, o, shape)), None)


def replication_summary(records):
    out = {}
    for o, shape in REPLICATION["settings"]:
        subset = [r for r in records if r.get("modifier", "constant") == shape and r["key"][1] == o]
        out[f"{shape}_{o:g}"] = study.summarize(subset, {})["cells"]
    return out


def predictions(large, replication):
    def cv(cells, k, n):
        c = next((c for c in cells if (c["kappa"], c["n"]) == (k, n) and c["completed"]), None)
        return c["training_population"]["cv_argmax"]["versus_shared"]["mean"] if c else None
    base, constant = replication["constant_0"], replication["constant_0.6"]
    q1 = [(cv(constant, 1.0, n), cv(base, 1.0, n)) for n in REPLICATION["sizes"]]
    out = dict(Q1_replication=all(a is not None and b is not None and a - b > .02 for a, b in q1))
    mid = _large(large, 0.5, 0.6)
    zero = [_large(large, 0.0, o) for o in LARGE["omitted"][1:]]
    out["Q2_structural"] = (mid is not None and mid["interaction"] > .02 and all(c and abs(c["interaction"]) < .01 for c in zero))
    blind = [c for c in large if c["omitted"] == 0.6 and c["modifier"] == "constant"]
    out["Q3_learners_blind_to_omitted_term"] = bool(blind) and all(
        v is not None and v >= .9 for c in blind for v in c["table_agreement_with_omitted_zero"].values())
    out["Q4_dose_response"] = all(
        all(_large(large, k, a) and _large(large, k, b) and _large(large, k, a)["interaction"] < _large(large, k, b)["interaction"]
            for a, b in ((0.3, 0.6), (0.6, 0.9))) for k in (0.5, 1.0))
    c, v = _large(large, 1.0, 0.6), _large(large, 1.0, 0.6, "stage_varying")
    out["Q5_shape_same_sign"] = bool(c and v) and math.copysign(1, c["interaction"]) == math.copysign(1, v["interaction"])
    out["Q6_direction_robust"] = all(cell["training_population"]["cv_argmax"]["versus_shared"]["mean"] > 0
                                     for cells in replication.values() for cell in cells if cell["kappa"] >= .5 and cell["completed"])
    return out


def _contrasts(records):
    cells = {}
    for r in records:
        if not r["result"]:
            continue
        k, o, n, _ = r["key"]
        value = study.method_value(r["result"], "cv_argmax") - study.method_value(r["result"], "shared")
        cells.setdefault((r["result"]["target"].get("modifier", "constant"), k, o, n), []).append(value)
    return cells


def confirmation_plan(records):
    """Replicates per cell for 80% power on each primary hypothesis. Planning only."""
    z = NormalDist().inv_cdf
    cells = _contrasts(records)
    grid = [(shape, float(k), float(o), n) for o, shape in REPLICATION["settings"]
            for k in REPLICATION["kappas"] for n in REPLICATION["sizes"]]
    h1 = [g for g in grid if g[1] >= .5]
    h2 = [g for g in grid if g[1] == 0 and g[2] == 0]
    h3 = [g for g in grid if g[1] <= .25 and g[3] == 300]
    critical = z(1 - ALPHA/(len(h1) + len(h2))) + z(POWER)
    rows = []
    for family, keys in (("H1_gain", h1), ("H2_noninferiority", h2), ("H3_loss_tail", h3)):
        for key in keys:
            values = cells.get(key, [])
            row = dict(hypothesis=family, modifier=key[0], kappa=key[1], omitted=key[2], n=key[3], planning_datasets=len(values))
            if len(values) < 2:
                row.update(required=None, reason="no planning data")
            elif family == "H3_loss_tail":
                observed = sum(v < -LOSS_MARGIN for v in values)/len(values)
                p = max(observed, LOSS_PLANNING_FLOOR)
                q = LOSS_TOLERANCE
                need = ((z(1 - ALPHA)*math.sqrt(q*(1 - q)) + z(POWER)*math.sqrt(p*(1 - p)))/(q - p))**2 if p < q else None
                row.update(observed_loss_frequency=observed, planning_frequency=p,
                           required=math.ceil(need) if need else None, reason=None if need else "planning frequency at or above tolerance")
            else:
                shift = NONINFERIORITY if family == "H2_noninferiority" else 0.
                m, sd = mean(values), stdev(values)
                effect = m + shift
                row.update(planning_mean=m, planning_sd=sd,
                           required=max(10, math.ceil((critical*sd/effect)**2)) if effect > 0 and sd > 0 else (10 if effect > 0 else None),
                           reason=None if effect > 0 else "planning mean on the wrong side of the null")
            rows.append(row)
    sized = [r["required"] for r in rows if r["required"] is not None]
    replicates = int(math.ceil(max(sized)/10)*10) if sized else None
    return dict(hypotheses=rows, replicates_per_cell=replicates, cells=len(grid),
                datasets=replicates*len(grid) if replicates else None, not_sizable=[r for r in rows if r["required"] is None],
                selector="cv_argmax (frozen 2026-10-21)", launched=False,
                requires=["frozen source commit", "fresh seed namespace", "its own protocol", "explicit go-ahead"])


def _pool(jobs, fn, items, directory, name):
    todo = [(item, directory / (name(item) + ".json")) for item in items]
    todo = [(item, path) for item, path in todo if not path.exists()]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for (item, path), record in zip(todo, pool.map(fn, [i for i, _ in todo])):
            atomic_json(path, record)
            print(f"{path.name}: {'failed ' + record['error'] if record['error'] else 'ok'}", flush=True)
    return [json.loads(p.read_text()) for p in sorted(directory.glob("*.json"))]


def _replication_task(args):
    record = study._task(args)
    record["modifier"] = args[6]
    return record


def run(output, jobs=1, resume=False, development=Path("artifacts/terminal-sharing-dev-v1")):
    output = Path(output)
    protocol = dict(version=world.VERSION, phase="probe", large=LARGE, replication=REPLICATION,
                    source=source_identity()["sha256"], confirmatory=False)
    if output.exists() and not resume:
        raise FileExistsError(f"{output} exists; completed studies are immutable")
    if resume:
        if json.loads((output / "protocol.json").read_text()) != protocol:
            raise ValueError("Source, configuration or protocol changed; start a new output directory")
    else:
        for sub in ("large", "replication"):
            (output / sub).mkdir(parents=True)
        atomic_json(output / "protocol.json", protocol)
        atomic_json(output / "environment.json", environment())
    large = _pool(jobs, large_task, list(large_settings(LARGE)), output / "large",
                  lambda a: f"{a[0]:g}_{a[1]:g}_{a[2]}_{a[3]}")
    replication = _pool(jobs, _replication_task, replication_tasks(REPLICATION), output / "replication",
                        lambda a: f"{a[6]}_{a[1]:g}_{a[2]:g}_{a[3]}_{a[4]}")
    large_cells, replication_cells = analyze_large(large), replication_summary(replication)
    summary = dict(large=large_cells, replication=replication_cells,
                   predictions=predictions(large_cells, replication_cells),
                   failures=dict(large=sum(1 for r in large if r["error"]), replication=sum(1 for r in replication if r["error"])),
                   attempted=dict(large=len(large), replication=len(replication)), confirmatory=False)
    atomic_json(output / "summary.json", summary)
    planning = [json.loads(p.read_text()) for p in sorted((Path(development) / "records").glob("*.json"))] + replication
    atomic_json(output / "confirmation_plan.json", confirmation_plan(planning))
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    summary = run(args.output_dir, args.jobs, args.resume)
    print(json.dumps(summary["predictions"], indent=2))


if __name__ == "__main__":
    main()
