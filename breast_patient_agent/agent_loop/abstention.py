"""Study D: does the agent know when to stay silent? (world S1, fictional)

Protocol: `docs/BREAST_PATIENT_AGENT_ABSTENTION_PROTOCOL_20261208.md`. One fitted
model per training cohort, four arms with the same 90%-accepting clinician:

    usual     usual care alone
    abstain   the agent as designed (default interval)
    forced    the agent names its leading treatment at every two-option decision
    random    it names that treatment at random moments, as often as `abstain` speaks

A quiet agent does little harm whatever it knows, so `abstain` has to beat
`random`, not only `forced`.

**Why a flat tree.** Every policy here acts on the same few thousand feature
keys the agent itself caches on (`TreatmentRxResearchAgent._key`), so a policy is
one probability of intensifying per key. `Tree` lists every history once, with
its exact class likelihoods; valuing a policy is then one pass, which is what
makes some thirty policies per cohort affordable. Advanced disease is absorbing
and scores 0, so those branches are left out: they add nothing to any value and
offer no decision. Tests hold the pass equal to `exact.class_values`.

**One decision rule.** The main arms read TreatmentRx's own Layer 3 through
`agent.recommend`. The threshold and gate variants are derived from what Layer 3
reports, and every cohort checks that the derivation returns Layer 3's own answer
at the design settings; a mismatch fails the cohort.

    python3 -m agent_loop.abstention --phase fixture --output-dir DIR --jobs 4   # timing only, no results shown
    python3 -m agent_loop.abstention --freeze                                    # writes the manifest once
    python3 -m agent_loop.abstention --phase study --launch --output-dir DIR --jobs 8
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import random
import sys
import time

from agent_loop import clinicians, exact, learners, rules
from agent_loop.coverage import agents_for
from agent_loop.environment import Cohort
from agent_loop.treatmentrx_agent import TreatmentRxResearchAgent
from agent_loop.workflow import learn_from, run_cohort
from patient_agents import sequential as seq
from treatmentrx.estimation.goal_conditioned import GOAL_ACTION_THRESHOLD
from treatmentrx.estimation.inference import regularized_incomplete_beta

ROOT = Path(__file__).resolve().parents[2]
SUB = ROOT / "breast_patient_agent"
PROTOCOL = SUB / "docs" / "BREAST_PATIENT_AGENT_ABSTENTION_PROTOCOL_20261208.md"
MANIFEST = SUB / "docs" / "abstention_manifest.json"
VERSION = "abstention-v1"
WORLD = "S1"
SEED = 20261208
ACCEPTANCE = .9
DRAWS = 100
DEFAULT = "bootstrap_ordinary"
INTERVALS = (DEFAULT, "sandwich", "sandwich_hc3")
SIZES = {300: 400, 500: 400, 1000: 100, 4000: 100}
CARE = {"current": {}, "good": dict(active=.9, active_after_fall=.9, controlled=.1),
        "poor": dict(active=.5, active_after_fall=.5, controlled=.5)}
CARE_SIZES, CARE_COHORTS = (500, 4000), 40
GRID_COHORTS = 100
THRESHOLDS, ACCEPTANCES = (0., .01, .02, .04), (.5, .7, .9, 1.)
SMALL, LARGE = (300, 500), 4000
BELOW = 1e-9
FLIPS = 100000
ALPHA = .05
MAX_FAILED = .01


# --------------------------------------------------------------------------- exact valuation
class Tree:
    """Every history of one world with two options open, in parent-before-child order.

    Node i: `parent[i]` (-1 at the root), `action[i]` (1 if its parent was
    intensified), `key[i]` (feature key), `mass[i]` (probability of the states,
    given the actions) and `gap[i]` (exact Q* of intensifying minus standard).
    `terminal` holds, for month-18 nodes, each class's expected B24 mass under
    standard and intensified.
    """

    def __init__(self, world):
        self.parent, self.action, self.key, self.mass = [], [], [], []
        self.terminal, self.classes, self.observations = [], [], []
        ids, encode = {}, TreatmentRxResearchAgent()._key
        for group, classes in seq.groups(world).items():
            offset = len(self.classes)
            self.classes += [((group[0], traits, comorbidity), w) for traits, comorbidity, w in classes]

            def add(states, actions, likelihood, parent, act):
                obs = exact.observation(seq.info(group, states, actions))
                code = encode(obs)
                if code not in ids:
                    ids[code] = len(self.observations)
                    self.observations.append(obs)
                index = len(self.parent)
                self.parent.append(parent)
                self.action.append(act)
                self.key.append(ids[code])
                self.mass.append(sum(likelihood))
                last = len(actions) == seq.DECISIONS - 1
                values = []
                for a, name in enumerate(("standard", learners.TREATED)):
                    step = seq._step(world.name, classes, likelihood, states[-1], name)
                    if last:
                        values.append([sum(l[c] * seq.benefit(s) for s, l in step.items())
                                       for c in range(len(classes))])
                        continue
                    for s2, l2 in step.items():
                        if s2[0] < 2:
                            add(states + (s2,), actions + (name,), l2, index, a)
                if last:
                    self.terminal.append((index, offset, values[0], values[1]))

            for s0, likelihood in seq._starts(classes).items():
                add((s0,), (), likelihood, -1, 0)
        for obs in self.observations:
            if len(rules.feasible(obs)[0]) != 2:
                raise ValueError("The tree holds two-option decisions only")
        branch = [[0., 0.] for _ in self.parent]
        for i, _, standard, treated in self.terminal:
            branch[i] = [sum(standard), sum(treated)]
        for i in range(len(self.parent) - 1, -1, -1):  # children come after their parents
            if self.parent[i] >= 0:
                branch[self.parent[i]][self.action[i]] += max(branch[i])
        self.gap = [(b[1] - b[0]) / m for b, m in zip(branch, self.mass)]
        self.best = sum(max(b) for b, p in zip(branch, self.parent) if p < 0)

    def reach(self, policy):
        """Probability that the policy's own choices allow each node."""
        weight = []
        for parent, act in zip(self.parent, self.action):
            if parent < 0:
                weight.append(1.)
            else:
                p = policy[self.key[parent]]
                weight.append(weight[parent] * (p if act else 1. - p))
        return weight

    def values(self, policy, weight=None):
        """{class: (weight, expected B24)}, the form `exact.individual_effects` reads."""
        weight = self.reach(policy) if weight is None else weight
        totals = [0.] * len(self.classes)
        for i, offset, standard, treated in self.terminal:
            w = weight[i]
            if w:
                p = policy[self.key[i]]
                a, b = w * (1. - p), w * p
                for c, (s, t) in enumerate(zip(standard, treated), offset):
                    totals[c] += a * s + b * t
        return {k: (w, v / w) for (k, w), v in zip(self.classes, totals)}


@lru_cache(maxsize=None)
def tree(world_name=WORLD):
    return Tree(seq.World(world_name))


@lru_cache(maxsize=None)
def usual_policy(care):
    usual = clinicians.UsualCare(**CARE[care])
    return tuple(usual.probabilities(o)[learners.TREATED] for o in tree().observations)


@lru_cache(maxsize=None)
def usual_values(care):
    return tree().values(usual_policy(care))


def assisted(advice, usual, acceptance):
    """Probability of intensifying: follow the advice with `acceptance`, else usual care."""
    return [u if a is None else acceptance * (a == learners.TREATED) + (1. - acceptance) * u
            for a, u in zip(advice, usual)]


# --------------------------------------------------------------------------- the agent at every key
def readings(agent, observations):
    out = []
    for obs in observations:
        rec = agent.recommend(obs)
        support = agent.fit.support.get((obs["decision"],) + learners.cell(obs), 0)
        c = rec["contrast"]
        out.append(dict(leader=rec["top_scored"], said=rec["action"], difference=c["difference"], lower=c["lower"],
                        upper=c["upper"], robust=c["robustly_distinguishable"],
                        judged=agent.calibrated and support >= agent.min_support))
    return out


def advise(rows, threshold, judge=True, percentile=False):
    """What the agent would say at another threshold, without its first question, or with the
    percentile interval in place of the reflected one (bootstrap only)."""
    out = []
    for r in rows:
        lower, robust = r["lower"], r["robust"]
        if percentile:
            lower = 2 * r["difference"] - r["upper"]
            robust = lower > 0
        out.append(r["leader"] if (r["judged"] or not judge) and robust and lower > threshold else None)
    return out


# --------------------------------------------------------------------------- one cohort
def short(values, control):
    e = exact.individual_effects(values, control)
    return dict(minus_usual=exact.total(values) - exact.total(control), harmed=e["share_harmed_material"])


def full(values, control):
    e = exact.individual_effects(values, control)
    persona = {}
    for k, (w, v) in values.items():
        effect = v - control[k][1]
        for name, level in k[0]:
            slot = persona.setdefault("{}={}".format(name, level), [0., 0., 0.])
            slot[0] += w
            slot[1] += w * effect
            slot[2] += w * (effect <= -exact.MATERIAL)
    return dict(minus_usual=exact.total(values) - exact.total(control), harmed=e["share_harmed_material"],
                helped=e["share_helped_material"], worst_class=e["worst_class"]["effect"], by_trait=e["by_trait"],
                by_persona={k: dict(share=s, mean_effect=m / s, harmed=h / s) for k, (s, m, h) in sorted(persona.items())})


def speech(t, advice, weight):
    """Exact, per patient: decisions, recommendations, materially wrong ones and their expected loss."""
    decisions = said = wrong = loss = 0.
    for key, mass, gap, w in zip(t.key, t.mass, t.gap, weight):
        m = w * mass
        decisions += m
        a = advice[key]
        if a is not None:
            said += m
            g = gap if a == learners.TREATED else -gap
            if g <= -exact.MATERIAL:
                wrong += m
                loss -= m * g
    return dict(decisions=decisions, recommendations=said, wrong=wrong, wrong_loss=loss)


def train(phase, care, n, index):
    label = "abstention-{}-{}".format(n, index)
    if care != "current":
        label = "abstention-{}-{}-{}".format(care, n, index)
    if phase != "study":
        label = phase + "-" + label
    cohort = Cohort(seq.World(WORLD), label, SEED, n)
    agent = TreatmentRxResearchAgent(interval="sandwich")  # the point fit; agents_for adds each interval
    learn_from(agent, "h", run_cohort(cohort, {p.patient_id: "usual" for p in cohort.patients},
                                      clinicians.UsualCare(**CARE[care])))
    agent.refit()
    return agent


def measure(agents, care="current", grid=False):
    """Every arm and variant for one fitted model; `agents` maps interval name to agent."""
    t, usual, control = tree(), usual_policy(care), usual_values(care)
    threshold = GOAL_ACTION_THRESHOLD[agents[DEFAULT].care_goal]
    rows, arms, spoken = {}, {}, {}
    for name, agent in agents.items():
        rows[name] = readings(agent, t.observations)
        advice = [r["said"] for r in rows[name]]
        if advise(rows[name], threshold) != advice:
            raise ArithmeticError("Derived advice differs from TreatmentRx's decision layer")
        policy = assisted(advice, usual, ACCEPTANCE)
        weight = t.reach(policy)
        spoken[name] = speech(t, advice, weight)
        arms["abstain" if name == DEFAULT else "abstain_" + name] = full(t.values(policy, weight), control)
    leader = [r["leader"] for r in rows[DEFAULT]]
    rate = spoken[DEFAULT]["recommendations"] / spoken[DEFAULT]["decisions"]
    arms["forced"] = full(t.values(assisted(leader, usual, ACCEPTANCE)), control)
    arms["random"] = full(t.values(assisted(leader, usual, ACCEPTANCE * rate)), control)
    arms["model_alone"] = short(t.values(assisted(leader, usual, 1.)), control)
    base = rows[DEFAULT]
    percentile = advise(base, threshold, percentile=True)
    weight = t.reach(assisted(percentile, usual, ACCEPTANCE))
    spoken["percentile"] = speech(t, percentile, weight)
    variants = {"percentile": percentile, "no_judge": advise(base, threshold, judge=False),
                "no_threshold": advise(base, 0.)}
    out = dict(arms=arms, speech=spoken, rate=rate, usual=exact.total(control),
               variants={k: short(t.values(assisted(a, usual, ACCEPTANCE)), control) for k, a in variants.items()})
    if grid:
        out["grid"] = [dict(threshold=d, acceptance=a, **short(t.values(assisted(advise(base, d), usual, a)), control))
                       for d in THRESHOLDS for a in ACCEPTANCES]
    return out


def replicate(phase, care, n, index, draws=DRAWS):
    start = time.perf_counter()
    agent = train(phase, care, n, index)
    fitted = time.perf_counter()
    intervals = INTERVALS if care == "current" else (DEFAULT,)
    fit, agents = agents_for(agent.fit, agent.store.trajectories, intervals, draws)
    bootstrapped = time.perf_counter()
    out = measure(agents, care, grid=care == "current" and index < GRID_COHORTS)
    if len(fit.bootstrap_ordinary.failures):
        raise ArithmeticError("{} bootstrap draws failed".format(len(fit.bootstrap_ordinary.failures)))
    return dict(status="completed", phase=phase, care=care, n=n, index=index, weights=dict(fit.combination.weights),
                calibrated=agent.calibrated, **out,
                seconds=dict(fit=fitted - start, intervals=bootstrapped - fitted, valuation=time.perf_counter() - bootstrapped))


# --------------------------------------------------------------------------- tests
def mcnemar(ours, theirs):
    """One-sided exact test that `ours` is true less often than `theirs`, on paired booleans."""
    worse = sum(a and not b for a, b in zip(ours, theirs))
    better = sum(b and not a for a, b in zip(ours, theirs))
    n = worse + better
    p = sum(math.comb(n, k) for k in range(worse + 1)) / 2 ** n if n else 1.
    return dict(only_ours=worse, only_theirs=better, p=p)


def sign_flip(differences, flips=FLIPS, seed=SEED):
    """One-sided paired sign-flip test that the mean difference is above zero. Zeros cannot
    change a flipped sum, so only the others are flipped."""
    values = [d for d in differences if d]
    observed, rng, reached = sum(values), random.Random(seed), 0
    for _ in range(flips):
        bits = rng.getrandbits(len(values)) if values else 0
        reached += sum(d if bits >> i & 1 else -d for i, d in enumerate(values)) >= observed - 1e-12
    return dict(mean=observed / len(differences), nonzero=len(values), p=(reached + 1) / (flips + 1))


def paired_t(differences):
    n = len(differences)
    mean = sum(differences) / n
    sd = math.sqrt(sum((d - mean) ** 2 for d in differences) / (n - 1))
    if sd == 0:
        return dict(mean=mean, se=0., p=0. if mean > 0 else 1.)
    t = mean / (sd / math.sqrt(n))
    tail = .5 * regularized_incomplete_beta((n - 1) / 2., .5, (n - 1) / (n - 1 + t * t))
    return dict(mean=mean, se=sd / math.sqrt(n), p=tail if t > 0 else 1. - tail)


def _mean(values):
    return sum(values) / len(values) if values else None


def _against(values):
    """A failed cohort (None) takes the worst difference seen, so it cannot help the claim."""
    seen = [v for v in values if v is not None]
    worst = min(seen + [0.])
    return [worst if v is None else v for v in values]


def gate(records, flips=FLIPS):
    """The four tests in fixed order. `records` are the main ("current" care) cohorts."""
    small = [r for r in records if r["n"] in SMALL]
    large = [r for r in records if r["n"] == LARGE]
    ok = lambda r: r["status"] == "completed"
    below = lambda arm, failed: [r["arms"][arm]["minus_usual"] < -BELOW if ok(r) else failed for r in small]
    harm = [r["arms"]["abstain_sandwich"]["harmed"] - r["arms"]["abstain"]["harmed"] if ok(r) else None for r in small]
    cost = [r["arms"]["forced"]["minus_usual"] - r["arms"]["abstain"]["minus_usual"] if ok(r) else None for r in large]
    tests = [("1 abstaining protects (against forced)", mcnemar(below("abstain", True), below("forced", False))),
             ("2 it chooses its moments (against random silence)", mcnemar(below("abstain", True), below("random", False))),
             ("3 the bootstrap harms fewer than the sandwich", dict(
                 sign_flip(_against(harm), flips), p_reverse=sign_flip([0. if d is None else -d for d in harm], flips)["p"])),
             ("4 abstaining costs benefit at N = {}".format(LARGE), paired_t(_against(cost)))]
    failed = sum(not ok(r) for r in records)
    sound = failed <= MAX_FAILED * len(records)
    still, out = sound, []
    for name, result in tests:
        confirmatory = still
        passed = result["p"] < ALPHA
        still = still and passed
        out.append(dict(test=name, **result, verdict="inconclusive" if not sound else
                        ("passed" if passed else "failed") if confirmatory else "descriptive"))
    return dict(tests=out, cohorts=len(records), failed=failed, integrity=sound)


def describe(records):
    """Means over completed cohorts, by size."""
    out = {}
    for n in sorted({r["n"] for r in records}):
        rs = [r for r in records if r["n"] == n and r["status"] == "completed"]
        if not rs:
            continue
        arms = {}
        for arm in rs[0]["arms"]:
            d = [r["arms"][arm]["minus_usual"] for r in rs]
            arms[arm] = dict(minus_usual=_mean(d), below_usual=sum(x < -BELOW for x in d), worst_cohort=min(d),
                             shortfall=_mean([min(x, 0.) for x in d]), harmed=_mean([r["arms"][arm]["harmed"] for r in rs]),
                             worst_harmed=max(r["arms"][arm]["harmed"] for r in rs))
            for kind in ("by_trait", "by_persona"):
                if kind in rs[0]["arms"][arm]:
                    arms[arm][kind] = {k: _mean([r["arms"][arm][kind][k]["mean_effect"] for r in rs])
                                       for k in rs[0]["arms"][arm][kind]}
        speech_ = {k: {f: _mean([r["speech"][k][f] for r in rs]) for f in rs[0]["speech"][k]} for k in rs[0]["speech"]}
        out[n] = dict(cohorts=len(rs), usual=rs[0]["usual"], arms=arms, speech=speech_,
                      variants={k: {f: _mean([r["variants"][k][f] for r in rs]) for f in ("minus_usual", "harmed")}
                                for k in rs[0]["variants"]})
        gridded = [r["grid"] for r in rs if "grid" in r]
        if gridded:
            out[n]["grid"] = [dict(threshold=c["threshold"], acceptance=c["acceptance"], cohorts=len(gridded),
                                   minus_usual=_mean([g[i]["minus_usual"] for g in gridded]),
                                   below_usual=sum(g[i]["minus_usual"] < -BELOW for g in gridded),
                                   harmed=_mean([g[i]["harmed"] for g in gridded])) for i, c in enumerate(gridded[0])]
    return out


# --------------------------------------------------------------------------- running
def tasks(phase):
    if phase == "fixture":
        return [("current", n, 0) for n in SIZES] + [("good", 500, 0)]
    return ([("current", n, i) for n, count in SIZES.items() for i in range(count)]
            + [(care, n, i) for care in CARE if care != "current" for n in CARE_SIZES for i in range(CARE_COHORTS)])


def identity():
    """Hash of everything that can change a result: both packages, TreatmentRx and the protocol."""
    h = hashlib.sha256()
    files = [p for folder in (SUB / "agent_loop", SUB / "patient_agents", ROOT / "src" / "treatmentrx")
             for p in sorted(folder.rglob("*.py"))]
    for path in files + [PROTOCOL]:
        h.update(str(path.relative_to(ROOT)).encode() + b"\0" + path.read_bytes() + b"\0")
    return dict(version=VERSION, sha256=h.hexdigest())


def atomic_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def freeze(manifest=MANIFEST):
    if manifest.exists():
        raise FileExistsError("The study is already frozen: {}".format(manifest))
    atomic_json(manifest, identity())


def authorize(phase, launch, manifest=MANIFEST):
    if phase != "study":
        return
    if not manifest.exists():
        raise PermissionError("The study is not frozen: no manifest exists")
    if json.loads(manifest.read_text()) != identity():
        raise ValueError("Source or protocol differs from the manifest")
    if not launch:
        raise PermissionError("The study needs --launch and the owner's go-ahead")


def _name(task):
    return "{}-{}-{:04d}.json".format(*task)


def _task(args):
    phase, task, folder = args
    try:
        record = replicate(phase, *task)
    except Exception as error:  # a failed cohort is kept and counted, never replaced
        record = dict(status="failed", phase=phase, care=task[0], n=task[1], index=task[2],
                      error="{}: {}".format(type(error).__name__, error))
    atomic_json(Path(folder) / _name(task), record)
    return record["status"], record.get("seconds")


def run(output, phase, jobs=1, launch=False, resume=False, manifest=MANIFEST):
    if sys.version_info >= (3, 12):
        raise RuntimeError("Use Python 3.9 to 3.11: float sum() differs from 3.12 on")
    authorize(phase, launch, manifest)
    output, config = Path(output), dict(identity(), phase=phase)
    records = output / "records"
    if output.exists():
        if not resume or json.loads((output / "protocol.json").read_text()) != config:
            raise FileExistsError("Output exists; resume needs --resume and identical source")
    else:
        records.mkdir(parents=True)
        atomic_json(output / "protocol.json", config)
    waiting = [(phase, t, str(records)) for t in tasks(phase) if not (records / _name(t)).exists()]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(_task, w): w[1] for w in waiting}
        for future in as_completed(futures):
            status, seconds = future.result()
            print(_name(futures[future]), status, {k: round(v, 1) for k, v in (seconds or {}).items()}, flush=True)
    done = [json.loads((records / _name(t)).read_text()) for t in tasks(phase)]
    if phase != "study":
        return dict(completed=sum(r["status"] == "completed" for r in done), planned=len(done))
    main_records = [r for r in done if r["care"] == "current"]
    summary = dict(config, gate=gate(main_records), by_size=describe(main_records), best=tree().best,
                   other_care={care: describe([r for r in done if r["care"] == care]) for care in CARE if care != "current"})
    atomic_json(output / "summary.json", summary)
    return summary["gate"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--phase", choices=("fixture", "study"))
    parser.add_argument("--output-dir")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--launch", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--freeze", action="store_true", help="write the manifest once, then exit")
    args = parser.parse_args(argv)
    if args.freeze:
        freeze()
        return 0
    if not args.phase or not args.output_dir:
        parser.error("--phase and --output-dir are required")
    print(json.dumps(run(args.output_dir, args.phase, args.jobs, args.launch, args.resume), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
