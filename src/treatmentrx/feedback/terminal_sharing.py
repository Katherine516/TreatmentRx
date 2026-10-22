"""When does sharing a treatment effect across stages help? A phase-diagram study.

Opt-in research only; never imported by serving. Protocol:
`docs/TERMINAL_SHARING_PROTOCOL_20261021.md`. Each dataset crosses a true
stage-heterogeneity level (kappa), an omitted-modifier strength, and a training
size. Every pooling level is fitted on the full cohort and valued exactly, so
the study reports what the best pooling level could achieve in hindsight, what
cross-validated selection actually achieves, and what that choice costs
relative to the shared model. Frozen policies are also valued in a shifted
population that selection never sees. Exact values carry no Monte Carlo error,
so every MCSE here is between-dataset variation only.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import statistics

from treatmentrx.estimation import terminal_sharing as dial
from treatmentrx.feedback.terminal_study import atomic_json, environment, estimate, source_identity
from treatmentrx.simulation import terminal_sharing as world

PHASES = ("fixture", "development", "probe", "confirmation")
DEVELOPMENT = dict(kappas=[0.0, 0.25, 0.5, 1.0], omitted=[0.0, 0.6], sizes=[300, 1000],
                   replicates=20, folds=5)
# Loss margins for the "harm" tail, in benefit units. Synthetic, not a clinical MCID.
MARGINS = (0.02, 0.05)
METHODS = ("shared", "least_pooled", "stage", "cv_argmax", "cv_one_se", "oracle_lambda")


def seed(phase, kappa, omitted, n, replicate, role, modifier="constant"):
    if phase not in PHASES or role not in ("train", "folds", "large") or modifier not in world.MODIFIERS:
        raise ValueError("Invalid sharing-study seed namespace")
    # The constant shape keeps the original key, so development seeds are unchanged.
    shape = "" if modifier == "constant" else f"/{modifier}"
    key = f"{world.VERSION}/{phase}/{kappa:g}/{omitted:g}/{n}/{replicate}/{role}{shape}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")


def _mismatches(model, cohort, table):
    """Exact valuation assumes choices ignore the biomarker; check it on real rows."""
    count = 0
    for t in range(4):
        histories = [p.histories[t] for p in cohort]
        actual = model.choose(histories, t)
        count += sum(int(a) != table[t][(h.x, h.y, h.state, h.previous)] for a, h in zip(actual, histories))
    return count


def run_dataset(phase, kappa, omitted, n, replicate, folds, modifier="constant"):
    target = world.SharingTarget(kappa, omitted, modifier=modifier)
    cohort = world.generate(n, seed(phase, kappa, omitted, n, replicate, "train", modifier), target)
    shifted = dict(weights_x=world.SHIFTED_X, weights_y=world.SHIFTED_Y)
    candidates = {}
    for name in dial.DIAL + (dial.STAGE_COMPARATOR,):
        model = dial.fit_dial_member(cohort, target, name)
        table = world.policy_table(model)
        candidates[name] = dict(value=world.policy_value(target, table),
                                shifted_value=world.policy_value(target, table, **shifted),
                                iterations=model.iterations, biomarker_mismatches=_mismatches(model, cohort, table),
                                treated_share=[sum(table[t].values())/len(table[t]) for t in range(4)])
    scores, fold_models = dial.cross_validate(cohort, target, seed(phase, kappa, omitted, n, replicate, "folds", modifier),
                                              folds)
    chosen = dial.select(scores)
    # F: exact value of the fold-trained policies that the CV score actually scored.
    fold_values = [statistics.mean(world.policy_value(target, world.policy_table(models[j])) for models in fold_models)
                   for j in range(len(dial.DIAL))]
    values = [candidates[name]["value"] for name in dial.DIAL]
    hindsight = max(range(len(values)), key=lambda j: (values[j], j))
    picks = dict(shared=dial.DIAL.index("shared"), least_pooled=0, cv_argmax=chosen["argmax"],
                 cv_one_se=chosen["one_se"], oracle_lambda=hindsight)
    return dict(key=[kappa, omitted, n, replicate], target=target.contract(), n=n, folds=folds,
                oracle=dict(value=world.optimal_value(target), shifted_value=world.optimal_value(target, **shifted)),
                candidates=candidates, cv=chosen, fold_values=fold_values,
                picks={m: dial.DIAL[j] for m, j in picks.items()}, clinical_release=False)


def _task(args):
    try:
        return dict(result=run_dataset(*args), error=None, key=list(args[1:5]))
    except Exception as error:  # Failures stay in the denominator.
        return dict(result=None, error=f"{type(error).__name__}: {error}", key=list(args[1:5]))


def method_value(record, method, shifted=False):
    field = "shifted_value" if shifted else "value"
    name = dial.STAGE_COMPARATOR if method == "stage" else record["picks"][method]
    return record["candidates"][name][field]


def summarize(records, config):
    cells = {}
    for r in records:
        cells.setdefault(tuple(r["key"][:3]), []).append(r)
    out = []
    for (kappa, omitted, n), rows in sorted(cells.items()):
        ok = [r["result"] for r in rows if r["result"]]
        cell = dict(kappa=kappa, omitted=omitted, n=n, attempted=len(rows), completed=len(ok),
                    failures=[r["error"] for r in rows if r["error"]])
        for label, shifted in (("training_population", False), ("shifted_population", True)):
            oracle = "shifted_value" if shifted else "value"
            block = {}
            for m in METHODS:
                regret = [r["oracle"][oracle] - method_value(r, m, shifted) for r in ok]
                contrast = [method_value(r, m, shifted) - method_value(r, "shared", shifted) for r in ok]
                block[m] = dict(regret=estimate(regret), versus_shared=estimate(contrast),
                                worst_versus_shared=min(contrast) if contrast else None,
                                loss_frequency={f"{d:g}": (sum(c < -d for c in contrast)/len(contrast) if contrast else None)
                                                for d in MARGINS})
            cell[label] = block
        # The best single pooling level for the whole cell, chosen with hindsight across datasets.
        fixed = {name: statistics.mean(r["oracle"]["value"] - r["candidates"][name]["value"] for r in ok)
                 for name in dial.DIAL} if ok else {}
        cell["best_fixed_lambda"] = min(fixed, key=lambda k: (fixed[k], -dial.DIAL.index(k))) if fixed else None
        cell["fixed_lambda_regret"] = fixed
        sr = cell["training_population"]
        gap = (sr["shared"]["regret"]["mean"] - sr["oracle_lambda"]["regret"]["mean"]) if ok else None
        cell["cv_gap_closed"] = ((sr["shared"]["regret"]["mean"] - sr["cv_argmax"]["regret"]["mean"])/gap
                                 if gap and gap > 1e-9 else None)
        cover_f, cover_r, optimism_f, optimism_r = [], [], [], []
        for r in ok:
            j = r["cv"]["argmax"]
            s, se = r["cv"]["means"][j], r["cv"]["standard_errors"][j]
            f, full = r["fold_values"][j], r["candidates"][dial.DIAL[j]]["value"]
            cover_f.append(abs(s - f) <= 1.96*se)
            cover_r.append(abs(s - full) <= 1.96*se)
            optimism_f.append(s - f)
            optimism_r.append(s - full)
        cell["naive_selected_interval"] = dict(
            covers_fold_policy_value=sum(cover_f)/len(cover_f) if ok else None,
            covers_refit_value=sum(cover_r)/len(cover_r) if ok else None,
            optimism_versus_fold=estimate(optimism_f), optimism_versus_refit=estimate(optimism_r),
            note="Post-selection, descriptive; not a calibrated interval")
        cell["selections"] = {m: {name: sum(r["picks"][m] == name for r in ok) for name in dial.DIAL}
                              for m in ("cv_argmax", "cv_one_se", "oracle_lambda")}
        cell["integrity"] = dict(biomarker_mismatches=sum(c["biomarker_mismatches"] for r in ok for c in r["candidates"].values()))
        out.append(cell)
    return dict(cells=out, predictions=predictions(out), attempted=len(records),
                failures=sum(1 for r in records if r["error"]), clinical_release=False, confirmatory=False)


def _cell(cells, kappa, omitted, n):
    return next((c for c in cells if (c["kappa"], c["omitted"], c["n"]) == (kappa, omitted, n) and c["completed"]), None)


def predictions(cells):
    """The protocol's predictions, evaluated mechanically. None means not evaluable."""
    def mean(c, m, pop="training_population", field="versus_shared"):
        return c[pop][m][field]["mean"]
    sizes = sorted({c["n"] for c in cells})
    out = {}
    homogeneous = [_cell(cells, 0.0, 0.0, n) for n in sizes]
    out["P1_shared_not_worse_when_homogeneous"] = (all(mean(c, "least_pooled") <= 0 for c in homogeneous)
                                                   if homogeneous and all(homogeneous) else None)
    big = _cell(cells, 1.0, 0.0, max(sizes)) if sizes else None
    out["P2_least_pooled_beats_shared_when_heterogeneous"] = mean(big, "least_pooled") > 0 if big else None
    middle = [c for c in cells if c["omitted"] == 0 and c["kappa"] in (0.25, 0.5) and c["completed"]]
    out["P3_interior_lambda_best_somewhere"] = (any(c["best_fixed_lambda"] not in (dial.DIAL[0], "shared") for c in middle)
                                                if middle else None)
    out["P4_cv_closes_half_the_gap"] = (big["cv_gap_closed"] >= .5 if big and big["cv_gap_closed"] is not None else None)
    low = [c for c in cells if c["kappa"] <= .25 and c["completed"]]
    out["P5_one_se_harms_no_more_often"] = (all(c["training_population"]["cv_one_se"]["loss_frequency"]["0.02"] <=
                                                c["training_population"]["cv_argmax"]["loss_frequency"]["0.02"] for c in low)
                                            if low else None)
    paired = [(c, _cell(cells, c["kappa"], 0.6, c["n"])) for c in cells if c["omitted"] == 0 and c["completed"]]
    paired = [(a, b) for a, b in paired if b]
    out["P6_sharing_conclusion_robust_to_omitted_modifier"] = (
        all(abs(mean(a, "cv_argmax") - mean(b, "cv_argmax")) < .02 for a, b in paired) if paired else None)
    clear = [c for c in cells if c["completed"] > 1 and c["training_population"]["cv_argmax"]["versus_shared"]["mcse"]
             and abs(mean(c, "cv_argmax")) > 2*c["training_population"]["cv_argmax"]["versus_shared"]["mcse"]]
    out["P7_ordering_survives_population_shift"] = (
        all(math.copysign(1, mean(c, "cv_argmax")) == math.copysign(1, mean(c, "cv_argmax", "shifted_population"))
            for c in clear) if clear else None)
    out["P8_selected_cv_score_is_optimistic"] = (
        all(c["naive_selected_interval"]["optimism_versus_fold"]["mean"] > 0 for c in cells if c["completed"])
        if cells else None)
    return out


def tasks(phase, config):
    return [(phase, float(k), float(o), int(n), r, config["folds"]) for k in config["kappas"]
            for o in config["omitted"] for n in config["sizes"] for r in range(config["replicates"])]


def run(output, phase, config, jobs=1, resume=False):
    output = Path(output)
    identity = source_identity()
    protocol = dict(version=world.VERSION, phase=phase, config=config, source=identity["sha256"],
                    dial=list(dial.DIAL), margins=list(MARGINS), methods=list(METHODS), confirmatory=False)
    if output.exists() and not resume:
        raise FileExistsError(f"{output} exists; completed studies are immutable")
    records_dir = output / "records"
    if resume:
        saved = json.loads((output / "protocol.json").read_text())
        if saved != protocol:
            raise ValueError("Source, configuration or protocol changed; start a new output directory")
    else:
        records_dir.mkdir(parents=True)
        atomic_json(output / "protocol.json", protocol)
        atomic_json(output / "environment.json", environment())
    todo = []
    for args in tasks(phase, config):
        path = records_dir / ("_".join(f"{v:g}" if isinstance(v, float) else str(v) for v in args[1:5]) + ".json")
        if not path.exists():
            todo.append((args, path))
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for (args, path), record in zip(todo, pool.map(_task, [a for a, _ in todo])):
            atomic_json(path, record)
            print(f"{record['key']}: {'failed ' + record['error'] if record['error'] else 'ok'}", flush=True)
    records = [json.loads(p.read_text()) for p in sorted(records_dir.glob("*.json"))]
    summary = summarize(records, config)
    atomic_json(output / "summary.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--phase", choices=("development",), default="development")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--replicates", type=int, default=DEVELOPMENT["replicates"])
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    config = dict(DEVELOPMENT, replicates=args.replicates)
    summary = run(args.output_dir, args.phase, config, args.jobs, args.resume)
    print(json.dumps(summary["predictions"], indent=2))


if __name__ == "__main__":
    main()
