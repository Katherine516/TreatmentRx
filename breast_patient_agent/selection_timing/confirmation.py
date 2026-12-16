"""Frozen E1 confirmation, separate from the pilot CLI. See the adjacent protocol."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from datetime import datetime, timezone
from functools import lru_cache
from importlib import metadata
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback

import numpy as np
from scipy.stats import t

from agent_loop import abstention, clinicians
from agent_loop.environment import Cohort, cohort_seed
from agent_loop.treatmentrx_agent import TreatmentRxResearchAgent
from agent_loop.workflow import learn_from, run_cohort
from . import runner, snapshots as s, twins
from .evaluate import Experiment
from .tree import Tree, check

DOC = s.SUB / "docs"
PLAN = DOC / "STUDY_E1_CONFIRMATION_PROTOCOL_20261212.md"
AUDIT = DOC / "e1_pilot/audit.json"
LOCK = DOC / "e1_confirmation_manifest.json"
VERSION = "e1-confirm-v1"
MASTER = 2026121201
RESAMPLE = 2026121202
N = 100
VERIFY = (0, 49, 99)


def read(path):
    return json.loads(path.read_text())


def now():
    return datetime.now(timezone.utc).isoformat()


def labels():
    return {
        f"{VERSION}-{i:03d}": cohort_seed("S1", f"{VERSION}-{i:03d}", MASTER)
        for i in range(N)
    }


def validate_seeds(seeds):
    excluded = {
        cohort_seed("S1", name + suffix, s.SEED)
        for name in s.labels()
        for suffix in ("", "-twins")
    }
    for care, size, index in abstention.tasks("study"):
        name = (
            "abstention-"
            + ("" if care == "current" else care + "-")
            + f"{size}-{index}"
        )
        excluded.add(cohort_seed("S1", name, abstention.SEED))
    if (
        len(seeds) != N
        or len(set(seeds.values())) != N
        or excluded.intersection(seeds.values())
    ):
        raise ValueError("Overlapping or incomplete seeds")


def identity():
    pilot = read(AUDIT)
    sources = dict(twins.version(), runner=s.sha(Path(runner.__file__)))
    if s.inputs() != pilot["training"] or sources != pilot["manifest"]["sources"]:
        raise ValueError("Pilot inputs changed")
    seeds = labels()
    validate_seeds(seeds)
    return dict(
        version=VERSION,
        count=N,
        patients=1000,
        seed=MASTER,
        labels=seeds,
        resampling=dict(seed=RESAMPLE, draws=5000),
        checks=VERIFY,
        settings=dict(
            world="S1",
            care="current",
            acceptance=0.9,
            interval="bootstrap_ordinary",
            draws=100,
            seed=17,
            threshold=0.02,
            support=10,
            calibration=0.05,
        ),
        primary={"selection": "LG-SG", "timing": "LG-LR"},
        confidence=0.975,
        protocol=s.sha(PLAN),
        audit=s.sha(AUDIT),
        pilot_inputs=s.digest(s.inputs()),
        sources=dict(sources, confirmation=s.sha(Path(__file__))),
        python=platform.python_version(),
        executable=s.sha(Path(sys.executable)),
        dependencies={
            pkg: dict(
                version=metadata.version(pkg),
                record=s.digest(metadata.distribution(pkg).read_text("RECORD")),
            )
            for pkg in ("numpy", "scipy")
        },
        clinical_release=False,
    )


def freeze(pilot):
    audit = read(AUDIT)
    report = read(pilot / "summary.json")
    if (
        not runner.integrity(pilot, audit["manifest"])["passed"]
        or not report["integrity"]["passed"]
        or report["n"] != 20
        or report["sizing"]["planned"] != N
        or report["sizing"]["structural_review"]
        or s.sha(pilot / "summary.json") != audit["summary_sha256"]
        or any(s.sha(pilot / f) != h for f, h in audit["files"].items())
        or any(
            s.sha(pilot / "fits" / (k + ".json")) != h
            for k, h in audit["manifest"]["fits"].items()
        )
    ):
        raise ValueError("Pilot audit failed")
    lock = dict(frozen_utc=now(), inputs=identity())
    with LOCK.open("x") as f:
        json.dump(lock, f, indent=2, sort_keys=True)
        f.write("\n")
    print(LOCK, s.sha(LOCK))


def validate():
    expected = read(LOCK)
    if s.digest(expected["inputs"]) != s.digest(identity()):
        raise ValueError("Confirmation manifest mismatch")
    return s.sha(LOCK)


@lru_cache(None)
def tree():
    return Tree()


def block(label, seed):
    start = time.monotonic()
    cohort = Cohort(s.WORLD, label, MASTER, 1000)
    if cohort.seed != seed:
        raise ValueError("Unexpected seed")
    history = run_cohort(
        cohort, {p.patient_id: "usual" for p in cohort.patients}, clinicians.UsualCare()
    )
    agent = TreatmentRxResearchAgent(
        interval="bootstrap_ordinary", replicates=100, seed=17
    )
    learn_from(agent, label, history)
    fit = agent.refit()
    if fit.bootstrap_ordinary.failures or fit.n_trajectories != 1000:
        raise ArithmeticError("Incomplete training fit")
    fitted = time.monotonic()
    t0 = tree()
    rows = [s.capture(agent, obs) for obs in t0.base.observations]
    if len(rows) != 9920 or any(r.threshold != 0.02 for r in rows):
        raise ArithmeticError("Decision grid mismatch")
    grid = time.monotonic()
    exp = Experiment(t0, rows)
    effects = exp.core()
    matches = exp.controls()
    verify = int(label[-3:]) in VERIFY
    if verify:
        exp.verify(rows)
    sensitivity = {str(a): Experiment(t0, rows, a).core() for a in (0.5, 0.7, 1.0)}
    arms = exp.results()
    check(arms["U"]["value"], 0.5989704189148398, "U benchmark")
    for k in ("LG", "SG", "LR", "SR"):
        if any(
            x > y + 1e-10 for x, y in zip(arms[k]["stage_offers"], arms[k]["eligible"])
        ):
            raise ArithmeticError("Excess offers")
    return dict(
        label=label,
        seed=seed,
        fit_seconds=fitted - start,
        grid_seconds=grid - fitted,
        evaluation_seconds=time.monotonic() - grid,
        calibrated=agent.calibrated,
        calibration=fit.calibration_error,
        weights=dict(fit.combination.weights),
        grid=s.grid_id(),
        decisions=s.digest([asdict(r) for r in rows]),
        verified=verify,
        contrasts=effects,
        arms=arms,
        matches=matches,
        acceptance=sensitivity,
        optimal=t0.base.best,
    )


def worker(folder, key, label, seed):
    try:
        record = block(label, seed)
        record["manifest"] = key
        s.atomic(
            folder / "records" / (label + ".json"),
            dict(record=record, digest=s.digest(record)),
        )
        return label
    except Exception:
        s.atomic(
            folder / "failures" / (label + ".json"),
            dict(manifest=key, label=label, seed=seed, error=traceback.format_exc()),
        )
        raise


def load(folder, key):
    expected = labels()
    records = {}
    for path in sorted((folder / "records").glob("*.json")):
        data = read(path)
        r = data["record"]
        if (
            s.digest(r) != data["digest"]
            or r["manifest"] != key
            or r["label"] != path.stem
            or expected.get(path.stem) != r["seed"]
        ):
            raise ValueError(f"Invalid block {path.name}")
        records[path.stem] = r
    return records


def paired(values):
    x = np.array(values, float)
    if len(x) != N or not np.isfinite(x).all():
        raise ValueError("Invalid sample")
    sd = x.std(ddof=1)
    se = sd / math.sqrt(N)
    mean = x.mean()
    half = t.ppf(0.9875, N - 1) * se
    draws = np.random.default_rng(RESAMPLE).integers(0, N, size=(5000, N))
    review = sd < 1e-12
    p = None if review else float(2 * t.sf(abs(mean / se), N - 1))
    verdict = (
        "structural_review"
        if review
        else "positive"
        if mean - half > 0
        else "negative"
        if mean + half < 0
        else "inconclusive"
    )
    return dict(
        mean=mean,
        sd=sd,
        se=se,
        interval=[mean - half, mean + half],
        bootstrap=np.quantile(x[draws].mean(axis=1), [0.0125, 0.9875]).tolist(),
        positive=int(sum(x > 1e-10)),
        tied=int(sum(abs(x) <= 1e-10)),
        negative=int(sum(x < -1e-10)),
        p=p,
        adjusted_p=None if review else min(1.0, 2 * p),
        direction=verdict,
        small=bool(abs(mean) < 0.001),
    )


def summarize(records):
    if (
        set(records) != set(labels())
        or len({r["grid"] for r in records.values()}) != 1
        or {int(k[-3:]) for k, r in records.items() if r["verified"]} != set(VERIFY)
    ):
        raise ValueError("Incomplete confirmation")
    rows = list(records.values())
    contrasts = {
        k: paired([r["contrasts"][k] for r in rows]) for k in rows[0]["contrasts"]
    }
    arms = {}
    for k in sorted(set.union(*(set(r["arms"]) for r in rows))):
        vals = [r["arms"][k] for r in rows if k in r["arms"]]
        a = runner.mean_dict(
            [{n: v for n, v in x.items() if not isinstance(v, dict)} for x in vals]
        )
        a["n"] = len(vals)
        a["groups"] = {
            g: runner.mean_dict([x["groups"][g] for x in vals])
            for g in vals[0]["groups"]
        }
        for ref in ("vs_U", "vs_S-full"):
            vs = [x[ref] for x in vals]
            worst = min(vs, key=lambda x: x["worst"])
            losses = [x["loss"] for x in vs]
            a[ref] = dict(
                gain=np.mean([v["gain"] for v in vs]),
                below=sum(v["below"] for v in vs),
                loss=np.mean(losses),
                p95_loss=np.quantile(losses, 0.95),
                max_loss=max(losses),
                worst=worst["worst"],
                worst_weight=worst["worst_weight"],
            )
        arms[k] = a
    return dict(
        n=N,
        primary={k: contrasts[k] for k in runner.PRIMARY},
        descriptive=contrasts,
        optimal=rows[0]["optimal"],
        arms=arms,
        calibrated=sum(r["calibrated"] for r in rows),
        acceptance={
            a: runner.mean_dict([r["acceptance"][a] for r in rows])
            for a in rows[0]["acceptance"]
        },
        unmatched={k: sum(r["matches"][k]["rate"] is None for r in rows) for k in "SL"},
    )


def run(folder, jobs, resume):
    key = validate()
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=s.ROOT, text=True
    ).strip()
    if subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"], cwd=s.ROOT
    ):
        raise ValueError("Run from the clean frozen commit")
    path = folder / "launch.json"
    if resume:
        header = read(path)
        if (
            header["manifest"] != key
            or header["commit"] != commit
            or (folder / "summary.json").exists()
        ):
            raise ValueError("Frozen inputs changed or already complete")
    else:
        folder.mkdir(parents=True, exist_ok=False)
        header = dict(start=now(), manifest=key, commit=commit, jobs=jobs)
        s.atomic(path, header)
    if list((folder / "failures").glob("*.json")):
        raise ValueError("Unresolved failure. Preserve evidence for review.")
    done = load(folder, key)
    print("Validated", key, "resuming at", len(done), flush=True)
    with ProcessPoolExecutor(jobs) as pool:
        tasks = [
            pool.submit(worker, folder, key, k, v)
            for k, v in labels().items()
            if k not in done
        ]
        for count, task in enumerate(as_completed(tasks), len(done) + 1):
            print(now(), count, task.result(), "completed", flush=True)
    if validate() != key or list((folder / "failures").glob("*.json")):
        raise ValueError("Unresolved integrity issue")
    records = load(folder, key)
    result = summarize(records)
    result.update(
        header,
        end=now(),
        clinical_release=False,
        integrity=True,
        hashes={k: s.sha(folder / "records" / (k + ".json")) for k in records},
    )
    s.atomic(folder / "summary.json", result)
    print("Complete", s.sha(folder / "summary.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--freeze", type=Path, metavar="PILOT_FOLDER")
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--launch", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--jobs", type=int, default=10)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if args.freeze:
        freeze(args.freeze)
    elif args.check:
        print(validate())
    elif args.output and 1 <= args.jobs <= 16:
        run(args.output.resolve(), args.jobs, args.resume)
    else:
        parser.error("Supply --output and 1 to 16 jobs")
