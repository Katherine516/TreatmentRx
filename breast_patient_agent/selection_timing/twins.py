"""Independent message-loop verification with matched patient agents."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path
import time
import traceback
import numpy as np

from agent_loop import protocol
from agent_loop.environment import Cohort, Oracle
from agent_loop.treatmentrx_agent import TreatmentRxResearchAgent
from patient_agents.sequential import ACTIONS
from .snapshots import SEED, WORLD, Snapshot, labels, atomic, DEFAULT_OUTPUT, digest, sha
from .policies import ARMS, order
from .evaluate import Experiment, read_fit
from .tree import Tree

COUNT = 10000
FILES = ("__init__", "snapshots", "policies", "tree", "evaluate", "twins")


def version():
    return {name: sha(Path(__file__).with_name(name + ".py")) for name in FILES}


class FrozenAgent:
    """Observable grid adapter. No privileged fields or alternative actions in native cards."""
    def __init__(self, tree, rows):
        self.encoder = TreatmentRxResearchAgent()
        self.rows = {self.encoder._key(o): r for o, r in zip(tree.base.observations, rows)}
        if len(self.rows) != len(tree.base.observations):
            raise ValueError("Incomplete decision table")

    def snapshot(self, obs):
        self.encoder.intake(obs)
        if obs["history"][-1]["disease"] == "advanced":
            # The one feasible order is mandatory. No statistical comparison exists.
            return Snapshot("constraint", "standard", "standard", False, 0, False, None, None, .02)
        return self.rows[self.encoder._key(obs)]


class PatientTwins:
    """Fresh cohort per policy. An arm may change exposure, never the stream of exogenous draws."""
    def __init__(self, label, n, agent, usual):
        self.label, self.n, self.agent, self.usual = label, n, agent, usual

    def run(self, policy, keep=0):
        cohort = Cohort(WORLD, self.label+"-twins", SEED, self.n)
        orders = np.zeros((self.n, 4), dtype=np.int8)
        traces = []
        while not cohort.done:
            batch = {}
            logged = []
            for i, obs in enumerate(cohort.observations()):
                pid, v = obs["patient"], obs["decision"]
                snap = self.agent.snapshot(obs)
                msg, info = order(obs, snap, policy, self.usual,
                                  cohort.uniform(pid, "communication", v, "offer_e1"),
                                  cohort.uniform(pid, "communication", v, "accept"),
                                  cohort.uniform(pid, "assignment", v, "choice"))
                batch[pid] = msg
                orders[i, v] = ACTIONS.index(msg["action"])
                if i < keep:
                    logged.append(dict(fit=self.label, policy=policy.arm, patient=pid, decision=v,
                                       observation=digest(obs), eligible=snap.eligible, native=snap.status,
                                       reason="eligible" if snap.eligible else snap.status,
                                       gate=snap.gate, simple=snap.simple, learned=snap.learned,
                                       ordered=msg["action"], **info))
            cohort.apply(batch)
            for i, entry in enumerate(logged):
                patient = cohort.patients[i]
                if patient.actions[-1] != entry["actual"]:
                    raise ArithmeticError("Patient exposure differs from order")
                entry["subsequent"] = (protocol.check_outcome(patient.outcome()) if patient.done
                                       else patient.observation())
                traces.append(entry)
        oracle = Oracle(cohort)
        values = np.array([oracle.true_b24(p.patient_id) for p in cohort.patients])
        # Do not publish evaluator-only truth in the ordinary message log.
        truth = [dict(patient=p.patient_id, traits=vars(oracle.traits(p.patient_id)), b24=values[i])
                 for i,p in enumerate(cohort.patients[:keep])]
        states = np.asarray([p.states for p in cohort.patients])
        secondary = dict(function=states[:, -1, 1], advanced=(states[:, -1, 0] == 2).astype(float),
                         controlled=(states[:, -1, 0] == 0).astype(float),
                         declines=(np.diff(states[:, :, 1], axis=1) < 0).sum(axis=1))
        return values, orders, traces, truth, secondary


def comparison(values, exact):
    error = float(values.mean()-exact)
    se = float(values.std(ddof=1)/np.sqrt(len(values)))
    return dict(mean=float(values.mean()), exact=exact, error=error, se=se, passed=abs(error)<=4*se+1e-6)


def validate(folder, label):
    start = time.monotonic()
    sources = version()
    t = Tree()
    fit, rows = read_fit(folder, label)
    exp = Experiment(t, rows)
    exp.core()
    exp.controls()
    exp.verify(rows)
    twins = PatientTwins(label, COUNT, FrozenAgent(t, rows), t.usual)
    checks, values, changes, trace, truth, secondary = {}, {}, {}, [], {}, {}
    for arm in ARMS:
        y, actions, log, hidden, metrics = twins.run(exp.policies[arm], keep=2)
        for field, array in metrics.items():
            secondary[arm+"-"+field] = comparison(array, exp.stats[arm][field])
        if arm == "U":
            base = actions
        trace.extend(log)
        truth[arm] = hidden
        values[arm] = y
        checks[arm] = comparison(y, exp.stats[arm]["value"])
        changes[arm] = comparison((actions != base).any(axis=1).astype(float), exp.stats[arm]["changed"])
        print(label, arm, "verified" if checks[arm]["passed"] else "outside tolerance", flush=True)
    replica = PatientTwins(label, 2, twins.agent, t.usual).run(exp.policies["LG"], keep=2)
    if replica[2] != log or replica[3] != hidden:
        raise ArithmeticError("Same-arm twins differ")
    for a,b in combinations(ARMS, 2):
        checks[a+"-"+b] = comparison(values[a]-values[b], exp.stats[a]["value"]-exp.stats[b]["value"])
    if sources != version():
        raise RuntimeError("Verification code changed during evaluation")
    out = dict(label=label, n=COUNT, checks=checks, changes=changes, secondary=secondary, sources=sources,
               seconds=time.monotonic()-start, fit_sha256=fit["sha256"],
               passed=all(x["passed"] for x in [*checks.values(), *changes.values(), *secondary.values()]))
    atomic(folder/"traces"/(label+".json"), trace)
    atomic(folder/"oracle"/(label+".json"), truth)
    atomic(folder/"checks"/(label+".json"), out)
    return out["passed"]


def task(args):
    folder, label = args
    try:
        return validate(folder, label)
    except Exception:
        atomic(folder/"failures"/(label+"-check.json"), dict(error=traceback.format_exc()))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    with ProcessPoolExecutor(args.jobs) as pool:
        done = list(pool.map(task, [(args.output, name) for name in labels() if "-fixture-" in name]))
    if not all(done):
        raise RuntimeError("Investigate exact versus twin discrepancies")
