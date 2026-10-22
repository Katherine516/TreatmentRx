"""Frozen confirmation of the stage-sharing phase diagram. Opt-in research only.

Protocol: `docs/TERMINAL_SHARING_CONFIRMATION_PROTOCOL_20261022.md`. Everything
that decides the verdict is fixed here before launch: the selector (CV argmax),
the 24 cells and their per-cell replicate counts, the three hypothesis
families, the tolerances, and the failure rules. Launching needs a manifest
naming the frozen source identity and an explicit --launch flag, so freezing
and running are separate acts.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
import os
from pathlib import Path
from statistics import mean, stdev

from treatmentrx.estimation.inference import regularized_incomplete_beta
from treatmentrx.feedback import terminal_sharing as study
from treatmentrx.feedback.terminal_study import atomic_json, environment, source_identity
from treatmentrx.simulation import terminal_sharing as world

PHASE = "confirmation"
SETTINGS = ((0.0, "constant"), (0.6, "constant"), (0.6, "stage_varying"))
KAPPAS, SIZES, FOLDS = (0.0, 0.25, 0.5, 1.0), (300, 1000), 5
# Per-cell replicates sized in TERMINAL_SHARING_PROBE_RESULTS_20261021.md: each
# cell's own requirement rounded up to 10, minimum 20. Same power per test as
# equal allocation at a tenth of the compute.
ALLOCATION = {("constant", 0.0, 0.0, 300): 560, ("constant", 0.25, 0.0, 300): 450,
              ("constant", 0.0, 0.6, 300): 450, ("constant", 0.25, 0.6, 300): 1820,
              ("stage_varying", 0.0, 0.6, 300): 450, ("stage_varying", 0.25, 0.6, 300): 450}
DEFAULT_REPLICATES = 20
ALPHA, NONINFERIORITY = 0.05, 0.01
LOSS_MARGIN, LOSS_TOLERANCE = 0.02, 0.25
# Planning loss frequency .225 against .25, and 30% on fresh probe seeds:
# reported as a prespecified likely failure, with the tolerance unchanged.
EXPECTED_H3_FAILURE = ("constant", 0.25, 0.6, 300)
# Above this failed-dataset share the confirmation is inconclusive, not failed.
MAX_FAILURE_SHARE = 0.01


def cells():
    return [(shape, k, o, n) for o, shape in SETTINGS for k in KAPPAS for n in SIZES]


def replicates(cell):
    return ALLOCATION.get(cell, DEFAULT_REPLICATES)


def tasks():
    return [(PHASE, k, o, n, r, FOLDS, shape) for shape, k, o, n in cells() for r in range(replicates((shape, k, o, n)))]


def t_upper_p(t, df):
    """One-sided P(T >= t) for Student t, exact through the incomplete beta."""
    tail = 0.5 * regularized_incomplete_beta(df / 2, 0.5, df / (df + t * t))
    return tail if t >= 0 else 1 - tail


def binomial_cdf(k, n, p):
    if k >= n:
        return 1.0
    log = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i*math.log(p) + (n - i)*math.log1p(-p)
           for i in range(k + 1)]
    top = max(log)
    return min(1.0, math.exp(top) * sum(math.exp(v - top) for v in log))


def clopper_pearson_upper(k, n, alpha=ALPHA):
    """One-sided exact upper bound: the p at which P(X <= k) = alpha."""
    if k >= n:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if binomial_cdf(k, n, mid) > alpha else (lo, mid)
    return hi


def holm(pvalues, alpha=ALPHA):
    """Step-down Holm over a dict of p-values; returns rejections by key."""
    order = sorted(pvalues, key=lambda key: pvalues[key])
    rejected, stop = {}, False
    for rank, key in enumerate(order):
        stop = stop or pvalues[key] > alpha / (len(order) - rank)
        rejected[key] = not stop
    return rejected


def _contrast(result):
    return study.method_value(result, "cv_argmax") - study.method_value(result, "shared")


def analyze(records):
    by_cell = {cell: [] for cell in cells()}
    for r in records:
        k, o, n, _ = r["key"]
        by_cell.setdefault((r["modifier"], k, o, n), []).append(r)
    attempted = sum(len(v) for v in by_cell.values())
    failed = sum(1 for v in by_cell.values() for r in v if r["error"])
    rows, pvalues = [], {}
    for cell, group in by_cell.items():
        shape, k, o, n = cell
        values = [_contrast(r["result"]) for r in group if r["result"]]
        row = dict(modifier=shape, kappa=k, omitted=o, n=n, planned=replicates(cell), attempted=len(group),
                   completed=len(values), mean_contrast=mean(values) if values else None,
                   sd_contrast=stdev(values) if len(values) > 1 else None)
        family = "H1" if k >= 0.5 else "H2" if k == 0 and o == 0 else None
        if family and len(values) > 1 and row["sd_contrast"] > 0:
            shift = NONINFERIORITY if family == "H2" else 0.
            t = (row["mean_contrast"] + shift) / (row["sd_contrast"] / math.sqrt(len(values)))
            pvalues[cell] = t_upper_p(t, len(values) - 1)
            row.update(family=family, statistic=t, pvalue=pvalues[cell])
        elif family:
            row.update(family=family, statistic=None, pvalue=None)
        if k <= 0.25 and n == 300:
            # A failed dataset counts as a loss: failures must not help the tail claim.
            losses = sum(v < -LOSS_MARGIN for v in values) + (len(group) - len(values))
            row.update(h3=dict(losses=losses, n=len(group), frequency=losses/len(group) if group else None,
                               pvalue=binomial_cdf(losses, len(group), LOSS_TOLERANCE) if group else None,
                               upper_bound=clopper_pearson_upper(losses, len(group)) if group else None,
                               prespecified_likely_failure=cell == EXPECTED_H3_FAILURE))
            row["h3"]["confirmed"] = row["h3"]["pvalue"] is not None and row["h3"]["pvalue"] <= ALPHA
        rows.append(row)
    rejected = holm(pvalues)
    for row in rows:
        cell = (row["modifier"], row["kappa"], row["omitted"], row["n"])
        if "family" in row:
            row["confirmed"] = rejected.get(cell, False)
    complete = attempted == sum(replicates(c) for c in cells())
    inconclusive = not complete or (failed / attempted if attempted else 1) > MAX_FAILURE_SHARE
    families = {f: all(r.get("confirmed") for r in rows if r.get("family") == f) for f in ("H1", "H2")}
    h3 = [r["h3"] for r in rows if "h3" in r]
    families["H3_all_cells"] = all(h["confirmed"] for h in h3)
    families["H3_excluding_prespecified_likely_failure"] = all(h["confirmed"] for h in h3 if not h["prespecified_likely_failure"])
    return dict(status="inconclusive" if inconclusive else "complete", attempted=attempted, failed=failed,
                families=families, cells=rows, selector="cv_argmax", confirmatory=not inconclusive,
                clinical_release=False)


def _task(args):
    record = study._task(args)
    record["modifier"] = args[6]
    return record


def run(output, manifest, jobs=1, launch=False, resume=False):
    identity = source_identity()["sha256"]
    frozen = json.loads(Path(manifest).read_text())
    if frozen.get("source_identity") != identity:
        raise ValueError("Source differs from the frozen manifest; run from a worktree at the frozen commit")
    if not launch:
        raise PermissionError("The confirmation is frozen, not launched; pass --launch after an explicit go-ahead")
    output = Path(output)
    protocol = dict(phase=PHASE, manifest=frozen, cells=[list(c) for c in cells()],
                    replicates=[replicates(c) for c in cells()], source=identity)
    if output.exists() and not resume:
        raise FileExistsError(f"{output} exists; completed studies are immutable")
    if resume:
        if json.loads((output / "protocol.json").read_text()) != protocol:
            raise ValueError("Protocol or source changed; start a new output directory")
    else:
        (output / "records").mkdir(parents=True)
        atomic_json(output / "protocol.json", protocol)
        atomic_json(output / "environment.json", environment())
    todo = [(a, output / "records" / f"{a[6]}_{a[1]:g}_{a[2]:g}_{a[3]}_{a[4]}.json") for a in tasks()]
    todo = [(a, p) for a, p in todo if not p.exists()]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for (args, path), record in zip(todo, pool.map(_task, [a for a, _ in todo])):
            atomic_json(path, record)
    records = [json.loads(p.read_text()) for p in sorted((output / "records").glob("*.json"))]
    summary = analyze(records)
    summary["secondary"] = {f"{shape}_{o:g}": study.summarize(
        [r for r in records if r["modifier"] == shape and r["key"][1] == o], {})["cells"] for o, shape in SETTINGS}
    atomic_json(output / "summary.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--manifest", default="docs/results/terminal_sharing_confirmation_manifest.json")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--launch", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    summary = run(args.output_dir, args.manifest, args.jobs, args.launch, args.resume)
    print(json.dumps(dict(status=summary["status"], families=summary["families"]), indent=2))


if __name__ == "__main__":
    main()
