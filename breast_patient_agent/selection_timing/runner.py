"""Study E1 development evaluation. There is deliberately no confirmation launch path here."""
import argparse
import json
import math
import platform
import time
import traceback
from pathlib import Path

import numpy as np
import scipy
from scipy.stats import t as student

from .evaluate import Experiment, read_fit
from .policies import ARMS
from .snapshots import DEFAULT_OUTPUT, PHASES, SEED, atomic, inputs, labels, sha
from .tree import Tree
from .twins import COUNT, version

PRIMARY = ("selection", "timing")


def paired(values):
    x = np.asarray(values, float)
    if len(x) < 2 or not np.isfinite(x).all():
        raise ValueError("Need independent finite paired observations")
    sd = x.std(ddof=1)
    half = student.ppf(.9875, len(x)-1)*sd/math.sqrt(len(x))
    indices = np.random.default_rng(SEED).integers(len(x), size=(5000, len(x)))
    return dict(mean=x.mean(), sd=sd, se=sd/math.sqrt(len(x)),
                interval=[x.mean()-half, x.mean()+half],
                bootstrap=np.quantile(x[indices].mean(axis=1), [.0125, .9875]).tolist(),
                positive=int((x > 1e-10).sum()), tied=int((abs(x) <= 1e-10).sum()),
                negative=int((x < -1e-10).sum()), structural_review=bool(sd < 1e-12))


def sizing(results):
    def scale(k):
        return (2.2414+1.2816)*1.2*float(results[k]["sd"])
    required = {k: math.ceil((scale(k)/.001)**2) for k in PRIMARY}
    count = max(100, max(required.values()))
    return dict(raw=required, planned=count, cap=500, exceeds_cap=count>500,
                detectable_at_cap={k: scale(k)/math.sqrt(500) for k in PRIMARY},
                structural_review=any(results[k]["structural_review"] for k in PRIMARY))


def mean_dict(records):
    return {k: np.mean([x[k] for x in records], axis=0).tolist() for k in records[0]}


def summary(records):
    if len(records) != PHASES["pilot"] or len({r["fit"]["seed"] for r in records}) != len(records):
        raise ValueError("Incomplete or duplicate paired blocks")
    results = {k: paired([r["contrasts"][k] for r in records]) for k in records[0]["contrasts"]}
    arms = {}
    for arm in records[0]["arms"]:
        rows = [r["arms"][arm] for r in records if arm in r["arms"]]
        s = mean_dict([{k:v for k,v in row.items() if not isinstance(v, dict)} for row in rows])
        s["n"] = len(rows)
        for ref in ("vs_U", "vs_S-full"):
            vals = [row[ref] for row in rows]
            worst = min(vals, key=lambda v:v["worst"])
            s[ref] = dict(gain=np.mean([v["gain"] for v in vals]),
                          below=sum(v["below"] for v in vals),
                          loss=np.mean([v["loss"] for v in vals]),
                          p95_loss=np.quantile([v["loss"] for v in vals], .95),
                          max_loss=max(v["loss"] for v in vals),
                          worst=worst["worst"], worst_weight=worst["worst_weight"])
        s["groups"] = {k: mean_dict([row["groups"][k] for row in rows]) for k in rows[0]["groups"]}
        arms[arm] = s
    acceptance = {q:mean_dict([r["acceptance"][q] for r in records]) for q in records[0]["acceptance"]}
    return dict(n=len(records), arms=arms, contrasts=results, sizing=sizing(results),
                optimal=records[0]["optimal"], acceptance=acceptance,
                unmatched={s:sum(r["matches"][s]["rate"] is None for r in records) for s in ("S","L")},
                fit_seconds=sum(r["fit"]["fit_seconds"] for r in records),
                grid_seconds=sum(r["fit"]["grid_seconds"] for r in records),
                evaluation_seconds=sum(r["evaluation_seconds"] for r in records))


def evaluate(folder, label, tree):
    start = time.monotonic()
    fit, rows = read_fit(folder, label)
    exp = Experiment(tree, rows)
    effects = exp.core()
    matches = exp.controls()
    sensitivity = {}
    for a in (.5, .7, 1.):
        alt = Experiment(tree, rows, a)
        sensitivity[str(a)] = alt.core()
    return dict(fit=fit, contrasts=effects, arms=exp.results(), optimal=tree.base.best, matches=matches,
                acceptance=sensitivity, evaluation_seconds=time.monotonic()-start)


def run(folder, resume=False):
    hashes = json.loads((folder/"fit_hashes.json").read_text())
    if set(hashes) != set(labels()) or inputs() != json.loads((folder/"training.json").read_text()):
        raise ValueError("Unexpected fits or source change")
    for label in labels():
        if hashes[label] != sha(folder/"fits"/(label+".json")):
            raise ValueError("Fit hash mismatch")
    manifest = dict(phase="pilot", n=1000, cohorts=20, training_sha256=sha(folder/"training.json"),
                    fits=hashes, sources=dict(version(), runner=sha(Path(__file__))),
                    python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                    bootstrap_seed=SEED, bootstrap_draws=5000, acceptance=.9,
                    primary=list(PRIMARY), verification_n=COUNT, clinical_release=False,
                    confirmation_started=False)
    target = folder/"evaluation.json"
    if target.exists():
        if not resume or manifest != json.loads(target.read_text()):
            raise ValueError("Existing evaluation or source change")
    else:
        atomic(target, manifest)
    t = Tree()
    records = []
    for label in labels():
        if "-pilot-" not in label:
            continue
        path = folder/"records"/(label+".json")
        if not path.exists():
            try:
                record = evaluate(folder, label, t)
                atomic(path, record)
            except Exception:
                atomic(folder/"failures"/(label+"-evaluation.json"),dict(error=traceback.format_exc()))
                raise
        record = json.loads(path.read_text())
        if record["fit"]["sha256"] != hashes[label] or record["fit"]["label"] != label:
            raise ValueError("Mismatched paired block")
        records.append(record)
        print(label, "complete", flush=True)
    result = summary(records)
    result["manifest_sha256"] = sha(target)
    result["integrity"] = integrity(folder, manifest)
    atomic(folder/"summary.json", result)
    print(result["integrity"], result["sizing"])


def integrity(folder, manifest):
    failures = sorted(p.name for p in (folder/"failures").glob("*.json"))
    checks = {}
    for name in labels():
        if "-fixture-" not in name:
            continue
        path = folder/"checks"/(name+".json")
        ok = False
        if path.exists():
            block = json.loads(path.read_text())
            ok = (block["fit_sha256"] == manifest["fits"][name] and block["sources"] == version()
                  and block["label"] == name and block["n"] == COUNT and block["passed"]
                  and len(block["checks"]) == 36 and len(block["changes"]) == len(ARMS)
                  and len(block["secondary"]) == 4*len(ARMS)
                  and all(v["passed"] for k in ("checks","changes","secondary") for v in block[k].values()))
        checks[name] = ok
    return dict(failures=failures, fixtures=checks, passed=all(checks.values()) and not failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    run(args.output, args.resume)
