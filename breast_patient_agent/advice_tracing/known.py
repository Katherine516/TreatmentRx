"""Known-answer test: plant timing and action skill, then see whether tracing finds it.

    python3 -m advice_tracing.known --freeze     hash the protocol, code and tests before any agent is valued
    python3 -m advice_tracing.known              refuses unless the hashes still match

Protocol: `docs/ADVICE_TRACING_KNOWN_ANSWER_PROTOCOL_20261215.md`. The planted
agents use the exact treatment effect, which no real agent could know.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from itertools import product
import json
from pathlib import Path
import platform

import numpy as np

from patient_agents import persona as personas
from patient_agents import sequential as seq
from worldscreen import screen, world as w
from . import trace as tr

PROJECT = Path(__file__).resolve().parents[1]
DOCS = PROJECT / "docs" / "advice_tracing"
MANIFEST, OUTPUT = DOCS / "known_answer_manifest.json", DOCS / "known_answer.json"
SOURCES = ("docs/ADVICE_TRACING_KNOWN_ANSWER_PROTOCOL_20261215.md", "advice_tracing/trace.py",
           "advice_tracing/known.py", "tests/test_advice_tracing.py", "worldscreen/world.py",
           "docs/world_screen/screen.json", "patient_agents/sequential.py", "patient_agents/persona.py",
           "patient_agents/world.py")
RATE, RESOLUTION, EXACT, SEPARATE = .25, .001, 1e-10, 1e-9
TIMINGS, ACTIONS = ("blind", "good", "bad"), ("reference", "good", "bad")
DOSES = (0., .25, .5, .75, 1.)


def worlds():
    """S1, then the world screen's second-round choice: smallest, median and largest room over S."""
    rows = json.loads(screen.OUTPUT.read_text())["rows"]

    def gain(r):
        return {e: r["values"]["optimum"][e] - r["values"]["if_active"][e] for e in w.ENDPOINTS}
    ok = sorted((r for r in rows if screen.qualifies(gain(r))), key=lambda r: gain(r)["b24"])
    chosen = [ok[0], ok[(len(ok) - 1)//2], ok[-1]]
    return [w.World()] + [w.World(**r["factors"]) for r in chosen]


def effects(world):
    """D[visit][history, profile]: exact gain in B24 from intensifying now, usual care afterwards."""
    _, weight = w.profiles(world)
    out = [None]*seq.DECISIONS

    def choose(visit, level, q):
        gain, mass = q[:, 1, :, 0] - q[:, 0, :, 0], tr.masses(world)[visit]
        out[visit] = np.divide(gain, mass, out=np.zeros_like(gain), where=mass > 0)  # the tree lists impossible starts
        return w.usual_care(visit, level, q)
    w.solve(world, weight, choose)
    return out


def usual_mass(world):
    """Two-option probability of each [history, profile] under usual care."""
    out, reach = [], None
    for visit, (level, mass) in enumerate(zip(w.tree(world), tr.masses(world))):
        if visit:
            p = before[level.parent][:, None]
            reach = reach[level.parent]*np.where(level.action[:, None] == 1, p, 1 - p)
        else:
            reach = np.ones_like(mass)
        before = level.usual
        out.append(reach*mass*level.choice[:, None])
    return out


def top(score, mass, share):
    """Offer probability covering the `share` of mass with the highest score; ties are split evenly."""
    values, index = np.unique(np.round(score, 12).ravel(), return_inverse=True)
    block = np.bincount(index.ravel(), mass.ravel())[::-1]
    above = np.concatenate(([0.], np.cumsum(block)[:-1]))
    target = share*block.sum()
    with np.errstate(divide="ignore", invalid="ignore"):
        part = np.where(block > 0, np.clip((target - above)/block, 0., 1.), 0.)
    return part[::-1][index.ravel()].reshape(score.shape)


class Plant:
    """Every planted agent of one world."""

    def __init__(self, world):
        self.world = world
        levels, shapes = w.tree(world), [m.shape for m in tr.masses(world)]
        self.effect, self.mass = effects(world), usual_mass(world)
        self.reference = [np.broadcast_to((l.disease == 1)[:, None].astype(float), s) for l, s in zip(levels, shapes)]
        good = [(d > seq.TIE).astype(float) for d in self.effect]
        self.lead = dict(reference=self.reference, good=good, bad=[1 - g for g in good])
        self.usual = [l.usual[:, None] for l in levels]
        self.choice = [l.choice[:, None] for l in levels]

    def offer(self, timing, lead, rate=RATE):
        if timing == "blind":
            return tr.blind(self.world, [rate]*seq.DECISIONS)
        sign = 1 if timing == "good" else -1
        return [top(sign*(a - u)*d, m, rate)*c
                for a, u, d, m, c in zip(lead, self.usual, self.effect, self.mass, self.choice)]

    def agent(self, timing, action):
        return self.lead[action], self.offer(timing, self.lead[action])

    def trace(self, lead, offer):
        return tr.trace(self.world, lead, offer, self.reference)

    def doses(self):
        """Timing skill mixed into the reference action; action skill mixed into blind timing."""
        blind = self.offer("blind", self.reference)
        timed, good = self.offer("good", self.reference), self.lead["good"]

        def mix(a, b, s):
            return [(1 - s)*x + s*y for x, y in zip(a, b)]
        return dict(timing=[self.trace(self.reference, mix(blind, timed, s))["b24"]["timing_skill"] for s in DOSES],
                    action=[self.trace(mix(self.reference, good, s), blind)["b24"]["action_skill"] for s in DOSES])

    def twins(self):
        """Two agents with the same gain over usual care, one by timing and one by action."""
        first = self.trace(*self.agent("good", "reference"))
        target, low, high = first["cells"]["GL"]["b24"], 0., 1.

        def value(rate):
            return tr.measure(self.world, self.lead["good"], self.offer("blind", None, rate))["b24"]
        if value(high) < target:
            return dict(matched=False, timing_agent=first)
        for _ in range(60):
            middle = (low + high)/2
            low, high = (middle, high) if value(middle) < target else (low, middle)
        second = self.trace(self.lead["good"], self.offer("blind", None, high))
        return dict(matched=abs(second["cells"]["GL"]["b24"] - target) <= SEPARATE, rate=high,
                    timing_agent=first, action_agent=second)


class Recursive:
    """The same S1 policy for `sequential.evaluate`, which shares no valuation code with `trace`."""
    privileged, stochastic = False, True

    def __init__(self, world, lead, offer):
        rows, _ = w.profiles(world)
        groups = {tuple(r): i for i, r in enumerate(rows.tolist())}
        self.table, paths = {}, None
        for visit, level in enumerate(w.tree(world)):
            p = tr.intensify(level, lead[visit], offer[visit], w.ACCEPTANCE)
            now = [((d, f),) for d, f in zip(level.disease.tolist(), level.function.tolist())]
            if visit:
                paths = [(paths[k][0] + s, paths[k][1] + (a,))
                         for k, s, a in zip(level.parent.tolist(), now, level.action.tolist())]
            else:
                paths = [(s, ()) for s in now]
            for path, row in zip(paths, p):
                self.table[path] = row
        self.groups = groups

    def probabilities(self, inf):
        persona = dict(inf["persona"])
        key = tuple(int(persona[k] == personas.ATTRIBUTES[k][1]) for k in w.ATTRIBUTES[:-1]) + (0,)
        taken = tuple(seq.ACTIONS.index(a) for a in inf["actions"])
        p = float(self.table[inf["states"], taken][self.groups[key]])
        return dict(standard=1 - p, intensified=p)


def recursive_check(plant, timing, action):
    lead, offer = plant.agent(timing, action)
    found = plant.trace(lead, offer)["cells"]
    random = tr.blind(plant.world, found["GL"]["rates"])
    arms = dict(U=(plant.reference, tr.blind(plant.world, [0.]*4)), GL=(lead, offer), GS=(plant.reference, offer),
                RL=(lead, random), RS=(plant.reference, random))
    return {k: abs(seq.evaluate(seq.World("S1"), Recursive(plant.world, *v))["b24"] - found[k]["b24"])
            for k, v in arms.items()}


def checks(results, separate):
    """The seven prespecified checks, each with the cases that break it."""
    bad = {k: [] for k in ("K1", "K2", "K3", "K4", "K5", "K6", "K7")}
    for world, r in results.items():
        for name, t in r["agents"].items():
            timing, action = name.split("/")
            b, where = t["b24"], world + " " + name
            if timing == "blind" and abs(b["timing_skill"]) > EXACT:
                bad["K1"].append(where)
            if action == "reference" and abs(b["action_skill"]) > EXACT:
                bad["K1"].append(where)
            if any(abs(t[e]["speaking"] + t[e]["timing_share"] + t[e]["action_share"] - t[e]["total"]) > EXACT
                   for e in w.ENDPOINTS):
                bad["K2"].append(where)
            for key, skill, plant in (("K3", "timing_skill", timing), ("K4", "action_skill", action)):
                if (plant == "good" and not b[skill] > EXACT) or (plant == "bad" and not b[skill] < -EXACT):
                    bad[key].append(where)
        for kind, values in r["doses"].items():
            if any(y < x - EXACT for x, y in zip(values, values[1:])):
                bad["K5"].append(world + " " + kind)
        if r["delay"]:
            twins = r["twins"]
            ok = twins["matched"]
            if ok:
                a, b = twins["timing_agent"]["b24"], twins["action_agent"]["b24"]
                ok = (a["timing_skill"] >= RESOLUTION and abs(a["action_skill"]) <= EXACT
                      and b["action_skill"] >= RESOLUTION and abs(b["timing_skill"]) <= EXACT)
            if not ok:
                bad["K6"].append(world)
    bad["K7"] = [a + " " + k for a, cells in separate.items() for k, e in cells.items() if e > SEPARATE]
    return {k: dict(passed=not v, broken=v) for k, v in bad.items()}


def identity():
    return dict(sources={f: hashlib.sha256((PROJECT/f).read_bytes()).hexdigest() for f in SOURCES},
                worlds=[x.name for x in worlds()], python=platform.python_version(), numpy=np.__version__)


def freeze():
    DOCS.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("x") as f:
        json.dump(dict(frozen_utc=datetime.now(timezone.utc).isoformat(), inputs=identity()), f, indent=1, sort_keys=True)
        f.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true")
    if parser.parse_args().freeze:
        return freeze()
    if json.loads(MANIFEST.read_text())["inputs"] != identity():
        raise SystemExit("Source differs from the frozen manifest")
    results = {}
    for world in worlds():
        plant = Plant(world)
        results[world.name] = dict(delay=world.delay, doses=plant.doses(), twins=plant.twins(), agents={
            t + "/" + a: plant.trace(*plant.agent(t, a)) for t, a in product(TIMINGS, ACTIONS)})
        print(world.name, "done", flush=True)
    s1 = Plant(w.World())
    separate = {t + "/" + a: recursive_check(s1, t, a) for t, a in (("good", "good"), ("bad", "bad"))}
    verdict = checks(results, separate)
    OUTPUT.write_text(json.dumps(dict(results=results, separate=separate, checks=verdict,
                                      passed=all(v["passed"] for v in verdict.values()), clinical_release=False),
                                 indent=1, sort_keys=True) + "\n")
    print(json.dumps(verdict, indent=1))


if __name__ == "__main__":
    main()
