"""Trace the eleven-learner agent, with and without its rule for staying silent.

    python3 -m advice_tracing.eleven freeze
    python3 -m advice_tracing.eleven run --output DIR --jobs 10
    python3 -m advice_tracing.eleven report --output DIR

Protocol: `docs/ADVICE_TRACING_ELEVEN_PROTOCOL_20261215.md`. Simulation only.

The combination is the world-screen pilot's, step for step. What is new is the
silence rule, which needs an interval: whole patients are resampled and all
eleven learners refitted, with the weights held fixed. Ignoring the choice of
weights makes the interval somewhat too narrow, as in the four-learner agent.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import time
import traceback

import numpy as np

from followup import stack
from treatmentrx.estimation import terminal_loss_stack as ls
from worldscreen import learners as pilot, world as w
from . import known, trace as tr

MANIFEST, OUTPUT = known.DOCS / "eleven_manifest.json", known.DOCS / "eleven.json"
SOURCES = known.SOURCES[1:3] + (
    "docs/ADVICE_TRACING_ELEVEN_PROTOCOL_20261215.md", "advice_tracing/eleven.py", "tests/test_advice_tracing_eleven.py",
    "worldscreen/world.py", "worldscreen/learners.py", "worldscreen/screen.py", "docs/world_screen/screen.json",
    "followup/stack.py", "patient_agents/sequential.py", "patient_agents/persona.py", "patient_agents/world.py",
    "../src/treatmentrx/estimation/terminal_loss_stack.py", "../src/treatmentrx/estimation/terminal_headroom.py",
    "../src/treatmentrx/estimation/terminal_ensemble.py")
N, DRAWS, THRESHOLD, SUPPORT, CALIBRATION = 1000, 100, .02, 10, .05
COHORTS = {"S1": 20, "Late A": 30, "Late B": 30, "Late C": 30}
PRIMARY = ("Late A", "Late B", "Late C")
FAMILY, ALLOWED_FAILURES = .05, 1


def worlds():
    return dict(zip(COHORTS, known.worlds()))


def seed(name, replicate):
    key = f"advice-tracing-eleven-v1/{name}/{replicate}"
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:4], "big") % 2**31


def calibration_error(predicted, observed, bins=10):
    """Mean gap between predicted and observed outcome over equal groups of predictions."""
    order = np.argsort(predicted, kind="stable")
    return float(sum(abs(predicted[i].mean() - observed[i].mean())*len(i) for i in np.array_split(order, bins))/len(order))


def fit(cohort, seed_value):
    """The pilot's LS-11, plus its held-out calibration error at the last visit."""
    x, a, p, y = cohort.x, cohort.a, cohort.p, cohort.y
    folds = np.array(ls.inner_folds(len(y), seed_value))
    q = np.full(a.shape + (2, len(stack.NAMES)), np.nan)
    for fold in range(ls.INNER_FOLDS):
        keep = folds != fold
        models = stack.fit_library(x[:, keep], a[:, keep], y[keep], p[:, keep], seed_value + 10*fold)
        for t in range(len(a)):
            q[t, ~keep] = stack.values(models, x[t, ~keep], t)
    weights, _ = stack.weight_fit(q, a, y, p, seed_value + 200)
    weights = weights["ls11"]
    had_choice = p[-1] > 0
    taken = q[-1][np.arange(len(y)), a[-1]] @ weights
    return stack.fit_library(x, a, y, p, seed_value + 300), weights, calibration_error(taken[had_choice], y[had_choice])


class Grid:
    """Every input the agent can meet in a world, each predicted once."""

    def __init__(self, world):
        rows, _ = w.profiles(world)
        self.inputs, self.where = [], []
        self.shape = (len(rows),)
        for level in w.tree(world):
            unique, where = np.unique(level.features(), axis=0, return_inverse=True)
            self.inputs.append(np.column_stack((np.repeat(unique, len(rows), axis=0),
                                                np.tile(rows, (len(unique), 1)))).astype(float))
            self.where.append(where.reshape(-1))

    def contrasts(self, models, weights):
        """Combined contrast per visit, as [distinct summary, profile]."""
        out = []
        for t, x in enumerate(self.inputs):
            v = stack.values(models, x, t)
            out.append(((v[:, 1] - v[:, 0]) @ weights).reshape(-1, *self.shape))
        return out

    def spread(self, per_summary):
        return [v[where] for v, where in zip(per_summary, self.where)]


def support(world, cohort):
    """Training records matching each history's visit, reported disease, function and recent fall."""
    out = []
    for t, level in enumerate(w.tree(world)):
        x, kept = cohort.x[t], cohort.p[t] > 0
        seen = np.column_stack((x[kept, 0], np.round(x[kept, 1]*3), x[kept, 2])).astype(int) @ (8, 2, 1)
        counts = np.bincount(seen, minlength=16)
        out.append(counts[np.clip(8*(level.disease == 1) + 2*level.function + level.fell.astype(int), 0, 15)])
    return out


def confident(point, draws):
    """Basic bootstrap: is the lower end for the preferred treatment above the threshold?"""
    low, high = np.quantile(draws, (.025, .975), axis=0)
    return np.where(point > 0, 2*point - high, low - 2*point) > THRESHOLD


def agent(world, seed_value, n=N, draws=DRAWS):
    """Train once. Returns lead and offer per history, and an audit."""
    cohort, grid = pilot.simulate(world, seed_value, n), Grid(world)
    models, weights, calibration = fit(cohort, (seed_value + 1) % 2**31)
    point = grid.contrasts(models, weights)
    rng, samples = np.random.default_rng((seed_value + 2) % 2**31), []
    for b in range(draws):
        pick = rng.integers(0, n, n)
        refit = stack.fit_library(cohort.x[:, pick], cohort.a[:, pick], cohort.y[pick], cohort.p[:, pick],
                                  (seed_value + 1000 + 10*b) % 2**31)
        samples.append(grid.contrasts(refit, weights))
    lead = [(v > 0).astype(float) for v in grid.spread(point)]
    sure = grid.spread([confident(p, np.stack([s[t] for s in samples])) for t, p in enumerate(point)]) if draws else None
    offer = None
    if draws:
        offer = [(s & (c >= SUPPORT)[:, None] & level.choice[:, None] & (calibration <= CALIBRATION)).astype(float)
                 for s, c, level in zip(sure, support(world, cohort), w.tree(world))]
    return lead, offer, dict(weights=weights.tolist(), calibration=calibration)


def disagreement(world, lead, offer, reference):
    """Share of the agent's offers that name something other than the reference action."""
    differs = [o*(a != r) for a, o, r in zip(lead, offer, reference)]
    offers = different = 0.
    for visit, (level, mass) in enumerate(zip(w.tree(world), tr.masses(world))):
        if visit:
            before = p[level.parent]
            reach = reach[level.parent]*np.where(level.action[:, None] == 1, before, 1 - before)
        else:
            reach = np.ones_like(mass)
        offers += float((reach*mass*offer[visit]).sum())
        different += float((reach*mass*differs[visit]).sum())
        p = tr.intensify(level, lead[visit], offer[visit], w.ACCEPTANCE)
    return different/offers if offers else 0.


def reference_action(world):
    return [np.broadcast_to((level.disease == 1)[:, None].astype(float), mass.shape)
            for level, mass in zip(w.tree(world), tr.masses(world))]


def cohort_result(name, replicate):
    world, s = worlds()[name], seed(name, replicate)
    lead, offer, audit = agent(world, s)
    reference, always = reference_action(world), tr.blind(world, [1.]*4)
    return dict(world=name, replicate=replicate, seed=s, audit=audit, silent=tr.trace(world, lead, offer, reference),
                always=tr.trace(world, lead, always, reference),
                disagreement=dict(silent=disagreement(world, lead, offer, reference),
                                  always=disagreement(world, lead, always, reference)), clinical_release=False)


def task(job):
    start = time.monotonic()
    try:
        out = dict(cohort_result(*job), status="completed")
    except Exception as error:  # failures stay in the denominator
        out = dict(world=job[0], replicate=job[1], status="failed", error=repr(error), traceback=traceback.format_exc())
    return dict(out, seconds=time.monotonic() - start)


def record(folder, name, replicate):
    return folder / "records" / "{}_{:03d}.json".format(name.replace(" ", "-"), replicate)


def identity():
    import sklearn
    return dict(sources={f: hashlib.sha256((known.PROJECT / f).read_bytes()).hexdigest() for f in SOURCES},
                cohorts=COHORTS, worlds={k: v.name for k, v in worlds().items()}, draws=DRAWS, patients=N,
                python=platform.python_version(), numpy=np.__version__, sklearn=sklearn.__version__)


def require_frozen():
    if json.loads(MANIFEST.read_text())["inputs"] != identity():
        raise SystemExit("Source differs from the frozen manifest")


def run(folder, jobs):
    require_frozen()
    (folder / "records").mkdir(parents=True, exist_ok=True)
    # Interleaved, so that all worlds advance together.
    todo = [(name, r) for r in range(max(COHORTS.values())) for name, n in COHORTS.items()
            if r < n and not record(folder, name, r).exists()]
    with ProcessPoolExecutor(jobs) as pool:
        for k, done in enumerate(as_completed([pool.submit(task, job) for job in todo]), 1):
            out = done.result()
            target = record(folder, out["world"], out["replicate"])
            part = target.with_suffix(".part")
            part.write_text(json.dumps(out, sort_keys=True))
            os.replace(part, target)
            print(f"{k}/{len(todo)} {out['status']} {out['seconds']:.0f}s", flush=True)  # never a value
    require_frozen()


def summary(values, level=.95):
    from scipy import stats
    x = np.asarray(values, dtype=float)
    se = float(x.std(ddof=1)/np.sqrt(len(x)))
    half = float(stats.t.ppf((1 + level)/2, len(x) - 1))*se
    return dict(mean=float(x.mean()), se=se, low=float(x.mean()) - half, high=float(x.mean()) + half,
                positive=int((x > known.EXACT).sum()), negative=int((x < -known.EXACT).sum()))


def report(folder):
    out, level = dict(worlds={}, primary={}, clinical_release=False), 1 - FAMILY/(2*len(PRIMARY))
    for name, n in COHORTS.items():
        rows = [json.loads(record(folder, name, r).read_text()) for r in range(n)]
        ok = [r for r in rows if r["status"] == "completed"]
        part = dict(planned=n, completed=len(ok), usable=n - len(ok) <= ALLOWED_FAILURES,
                    never_spoke=sum(r["silent"]["cells"]["GL"]["offers"] == 0 for r in ok),
                    calibration=summary([r["audit"]["calibration"] for r in ok]))
        for version in ("silent", "always"):
            part[version] = {e: {k: summary([r[version][e][k] for r in ok]) for k in ok[0][version][e]} for e in w.ENDPOINTS}
            part[version]["cells"] = {c: {k: float(np.mean([r[version]["cells"][c][k] for r in ok]))
                                          for k in w.ENDPOINTS + ("offers", "harmed")} for c in ("U", "GL", "GS", "RL", "RS")}
            part[version]["disagreement"] = float(np.mean([r["disagreement"][version] for r in ok]))
            part[version]["below_usual"] = sum(r[version]["b24"]["total"] < -1e-9 for r in ok)
        # The always-speaking trace's RS is the one-line rule offered at every two-option visit.
        part["versus_rule_every_visit"] = {e: summary([r["silent"]["cells"]["GL"][e] - r["always"]["cells"]["RS"][e]
                                                       for r in ok]) for e in w.ENDPOINTS}
        part["silence_effect"] = {e: summary([r["silent"]["cells"]["GL"][e] - r["always"]["cells"]["GL"][e]
                                              for r in ok]) for e in w.ENDPOINTS + ("harmed",)}
        out["worlds"][name] = part
        if name in PRIMARY:
            out["primary"][name] = {k: summary([r["silent"]["b24"][k] for r in ok], level)
                                    for k in ("timing_skill", "action_skill")}
    ws = out["worlds"]
    out["predictions"] = dict(
        E1=all(out["primary"][n]["action_skill"]["low"] > 0 for n in ("Late B", "Late C")),
        E2=all(out["primary"][n]["timing_skill"]["low"] > 0 for n in PRIMARY),
        E3=all(ws[n]["silent"]["b24"]["speaking"]["mean"] < .5*ws[n]["silent"]["b24"]["total"]["mean"] for n in ("Late B", "Late C")),
        E4=not ws["S1"]["silent"]["b24"]["action_skill"]["low"] > 0,
        E5=all(v["silence_effect"]["harmed"]["mean"] < 0 for v in ws.values()))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("phase", choices=("freeze", "run", "report"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--jobs", type=int, default=10)
    args = parser.parse_args(argv)
    if args.phase == "freeze":
        with MANIFEST.open("x") as f:
            json.dump(dict(frozen_utc=datetime.now(timezone.utc).isoformat(), inputs=identity()), f, indent=1, sort_keys=True)
            f.write("\n")
    elif args.phase == "run":
        run(args.output, args.jobs)
    else:
        OUTPUT.write_text(json.dumps(report(args.output), indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
