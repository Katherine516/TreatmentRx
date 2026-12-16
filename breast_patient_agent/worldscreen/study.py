"""Second round of the world screen: pilot, sizing, freeze, confirmation and gate.

    python3 -m worldscreen.study pilot     20 cohorts per world
    python3 -m worldscreen.study freeze    size the confirmation and write the manifest, or stop
    python3 -m worldscreen.study confirm   refuses unless the source matches the manifest
    python3 -m worldscreen.study report

Protocol: `docs/WORLD_SCREEN_PROTOCOL_20261215.md`, Amendment 1. The worlds come
from the stored screen by rule, never by hand.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import time
import traceback

import numpy as np
from scipy import stats

from followup import stack
from . import learners, screen, world as w

PROJECT = Path(__file__).resolve().parents[1]
RECORDS = PROJECT.parent / "artifacts" / "world-screen-v1"
DOCS = PROJECT / "docs" / "world_screen"
MANIFEST = DOCS / "manifest.json"
PILOT, MINIMUM, MAXIMUM = 20, 100, 300
SD_INFLATION, GAIN_FRACTION, JOINT_POWER, ALPHA = 1.1, .5, .90, .05
MATERIAL, FAILURES = .02, .01
REFERENCE_WORLD = w.World()
SOURCES = ("worldscreen/world.py", "worldscreen/learners.py", "worldscreen/study.py", "worldscreen/screen.py",
           "followup/stack.py", "patient_agents/sequential.py", "patient_agents/persona.py", "patient_agents/world.py",
           "docs/WORLD_SCREEN_PROTOCOL_20261215.md", "docs/world_screen/screen.json",
           "../src/treatmentrx/estimation/terminal_loss_stack.py", "../src/treatmentrx/estimation/terminal_headroom.py",
           "../src/treatmentrx/estimation/terminal_ensemble.py")


class StudyStopped(ValueError):
    """A prespecified stop; the project owner decides what is next."""


def stored():
    return {r["name"]: r for r in json.loads(screen.OUTPUT.read_text())["rows"]}


def second_round(rows):
    """Smallest, median (lower) and largest gain over "intensify if active"."""
    def gain(r):
        return {e: r["values"]["optimum"][e] - r["values"]["if_active"][e] for e in w.ENDPOINTS}
    ok = sorted((r for r in rows if screen.qualifies(gain(r))), key=lambda r: gain(r)["b24"])
    return [ok[i]["name"] for i in (0, (len(ok) - 1)//2, len(ok) - 1)], len(ok)


def worlds():
    rows = stored()
    return [w.World(**rows[name]["factors"]) for name in second_round(list(rows.values()))[0]]


def identity():
    sha = {name: hashlib.sha256((PROJECT / name).read_bytes()).hexdigest() for name in SOURCES}
    import sklearn
    return dict(sources=sha, python=platform.python_version(), numpy=np.__version__, sklearn=sklearn.__version__)


def _task(args):
    phase, world, replicate = args
    start = time.monotonic()
    try:
        out = dict(learners.run(phase, world, replicate), status="completed")
    except Exception as error:  # failures stay in the denominator
        out = dict(world=world.name, replicate=replicate, phase=phase, status="failed", error=repr(error),
                   traceback=traceback.format_exc())
    return dict(out, seconds=time.monotonic() - start)


def path(phase, name, replicate):
    return RECORDS / phase / f"{name}_{replicate:04d}.json"


def execute(phase, counts, jobs):
    todo = [(phase, world, r) for world, n in counts for r in range(n) if not path(phase, world.name, r).exists()]
    (RECORDS / phase).mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(jobs) as pool:
        for k, job in enumerate(as_completed([pool.submit(_task, t) for t in todo]), 1):
            out = job.result()
            target = path(phase, out["world"], out["replicate"])
            part = target.with_suffix(".part")
            part.write_text(json.dumps(out, sort_keys=True))
            os.replace(part, target)
            print(f"{k}/{len(todo)} {out['status']}", flush=True)   # never a value


def load(phase, counts):
    return {world.name: [json.loads(path(phase, world.name, r).read_text()) for r in range(n)] for world, n in counts}


def differences(records, name, rows):
    """{hypothesis: LS-11's gain per cohort} in one world."""
    ok = [r["arms"] for r in records[name] if r["status"] == "completed"]
    ours = np.array([a["ls11"]["b24"] for a in ok])
    return dict(if_active=ours - rows[name]["values"]["if_active"]["b24"],
                learned_rule=ours - [a["learned_rule"]["b24"] for a in ok],
                chosen_single=ours - [a["chosen_single"]["b24"] for a in ok])


def averaged(records, names):
    """LS-11 minus each learner per world, for the equally weighted average."""
    return {learner: [np.array([r["arms"]["ls11"]["b24"] - r["arms"][learner]["b24"] for r in records[n]
                                if r["status"] == "completed"]) for n in names] for learner in stack.NAMES}


def one_sided(values):
    """t test of mean > 0 for one world, or for the equal average of several."""
    groups = values if isinstance(values, list) else [values]
    k = len(groups)
    mean = sum(float(v.mean()) for v in groups)/k
    parts = [float(v.var(ddof=1))/len(v)/k**2 for v in groups]
    se = math.sqrt(sum(parts))
    df = sum(parts)**2/sum(s**2/(len(v) - 1) for s, v in zip(parts, groups)) if se else math.inf
    p = float(stats.t.sf(mean/se, df)) if se else float(mean <= 0)
    half = float(stats.t.ppf(1 - ALPHA, df))*se if se else 0.
    return dict(mean=mean, se=se, lower=mean - half, p=p, passed=bool(mean > 0 and p < ALPHA))


def size(diffs):
    """Smallest common count with joint power 0.90; hypotheses treated as independent."""
    z = NORMAL.ppf(1 - ALPHA)
    plan = [(GAIN_FRACTION*d.mean(), SD_INFLATION*d.std(ddof=1)) for world in diffs.values() for d in world.values()]
    for n in range(MINIMUM, MAXIMUM + 1):
        if math.prod(float(NORMAL.cdf(e/(s/math.sqrt(n)) - z)) for e, s in plan) >= JOINT_POWER:
            return n
    raise StudyStopped(f"More than {MAXIMUM} cohorts per world would be needed")


NORMAL = stats.norm


def freeze():
    rows, chosen = stored(), worlds()
    counts = [(world, PILOT) for world in chosen]
    records, names = load("pilot", counts), [world.name for world in chosen]
    if any(r["status"] != "completed" for v in records.values() for r in v):
        raise StudyStopped("A pilot cohort failed")
    diffs = {n: differences(records, n, rows) for n in names}
    bad = [(n, h, float(d.mean())) for n, v in diffs.items() for h, d in v.items() if d.mean() <= 0]
    bad += [("average", learner, one_sided(v)["mean"]) for learner, v in averaged(records, names).items()
            if one_sided(v)["mean"] <= 0]
    if bad:
        raise StudyStopped(f"Pilot means at or below zero: {bad}")
    n = size(diffs)
    MANIFEST.write_text(json.dumps(dict(worlds=names, cohorts_per_world=n, **identity()), indent=1, sort_keys=True) + "\n")
    print("frozen:", n, "cohorts per world")


def summarize(phase, counts):
    rows, records = stored(), load(phase, counts)
    names = [world.name for world, _ in counts if world != REFERENCE_WORLD]
    out = dict(phase=phase, worlds={}, hypotheses={}, clinical_release=False)
    for world, planned in counts:
        n, ok = world.name, [r for r in records[world.name] if r["status"] == "completed"]
        exact = rows[n]["values"]
        ours = np.array([r["arms"]["ls11"]["b24"] for r in ok])
        out["worlds"][n] = dict(
            planned=planned, completed=len(ok), exact=exact,
            arms={a: {e: statistics.mean(r["arms"][a][e] for r in ok) for e in w.ENDPOINTS} for a in learners.ARMS},
            gain={h: one_sided(d) for h, d in differences(records, n, rows).items()},
            versus_best_simple=one_sided(ours - exact["simple"]["b24"]),
            share_of_room=float((ours.mean() - exact["if_active"]["b24"])/(exact["optimum"]["b24"] - exact["if_active"]["b24"])),
            materially_worse={k: float(np.mean(ours < exact[k]["b24"] - MATERIAL)) for k in ("if_active", "simple")},
            below_if_active=float(np.mean(ours < exact["if_active"]["b24"])),
            rules={str(q): sum(r["audit"]["rule_question"] == q for r in ok) for q in learners.QUESTIONS})
    out["hypotheses"]["average_over_learner"] = {k: one_sided(v) for k, v in averaged(records, names).items()}
    for h in ("if_active", "learned_rule", "chosen_single"):
        out["hypotheses"][h] = {n: out["worlds"][n]["gain"][h] for n in names}
    out["passed"] = {h: all(t["passed"] for t in v.values()) for h, v in out["hypotheses"].items()}
    failed = {n: 1 - v["completed"]/v["planned"] for n, v in out["worlds"].items()}
    out["integrity"] = bool(max(failed.values()) <= FAILURES)
    out["verdict"] = "inconclusive" if not out["integrity"] else "passed" if all(out["passed"].values()) else "failed"
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("phase", choices=("pilot", "freeze", "confirm", "report"))
    parser.add_argument("--jobs", type=int, default=10)
    args = parser.parse_args(argv)
    pilot = [(world, PILOT) for world in worlds() + [REFERENCE_WORLD]]
    if args.phase == "pilot":
        execute("pilot", pilot, args.jobs)
        (DOCS / "pilot.json").write_text(json.dumps(summarize("pilot", pilot), indent=1, sort_keys=True) + "\n")
        return
    if args.phase == "freeze":
        return freeze()
    manifest = json.loads(MANIFEST.read_text())
    if {k: manifest[k] for k in identity()} != identity() or manifest["worlds"] != [x.name for x in worlds()]:
        raise ValueError("The source, environment or worlds differ from the manifest")
    counts = [(world, manifest["cohorts_per_world"]) for world in worlds()]
    if args.phase == "confirm":
        execute("confirm", counts, args.jobs)
    result = summarize("confirm", counts)
    (DOCS / "confirm.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    print(result["verdict"], result["passed"])


if __name__ == "__main__":
    main()
