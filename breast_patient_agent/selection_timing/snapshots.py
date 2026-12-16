"""Capture native TreatmentRx decisions on the entire supported S1 observation grid.

Each fit is evaluated once. Only immutable observable decisions cross into the
experimental arms. Neither the agent nor the clinical protocol is modified.
"""
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional
from concurrent.futures import ProcessPoolExecutor
import argparse
import hashlib
import json
import platform
import time
import traceback

from agent_loop import abstention, clinicians, learners, protocol, rules
from agent_loop.environment import Cohort
from agent_loop.treatmentrx_agent import TreatmentRxResearchAgent
from agent_loop.workflow import learn_from, run_cohort
from patient_agents import sequential as seq
from treatmentrx.estimation.goal_conditioned import GOAL_ACTION_THRESHOLD

ROOT = Path(__file__).resolve().parents[2]
SUB = ROOT / "breast_patient_agent"
PLAN = SUB / "docs/TREATMENT_SELECTION_AND_TIMING_PLAN_20261212.md"
NAMESPACE = "e1-s1-v1"
SEED = 20261212
PHASES = {"fixture": 3, "pilot": 20}
WORLD = seq.World("S1")
DEFAULT_OUTPUT = ROOT / "artifacts" / "selection-timing-e1-dev-v1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def atomic(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(obj, sort_keys=True, allow_nan=False) + "\n")
    tmp.replace(path)


def inputs():
    paths = [PLAN, Path(__file__).resolve()]
    for folder in (SUB / "agent_loop", SUB / "patient_agents", ROOT / "src/treatmentrx"):
        paths.extend(sorted(folder.rglob("*.py")))
    return dict(namespace=NAMESPACE, seed=SEED, phases=PHASES, n=1000, draws=100,
                python=platform.python_version(), world="S1", care="current",
                sources={str(p.relative_to(ROOT)): sha(p) for p in paths})


def labels():
    return [f"{NAMESPACE}-{phase}-{i:02d}" for phase, count in PHASES.items() for i in range(count)]


@dataclass(frozen=True)
class Snapshot:
    status: str
    learned: str
    simple: str
    two: bool
    support: int
    calibrated: bool
    lower: Optional[float]
    upper: Optional[float]
    threshold: float

    @property
    def eligible(self):
        return self.two and self.status in ("recommend", "equipoise")

    @property
    def gate(self):
        return self.eligible and self.status == "recommend"


def capture(agent, observation):
    rec = protocol.check_recommendation(agent.recommend(observation))
    allowed, _ = rules.feasible(observation)
    learned = rec["top_scored"]
    simple = "intensified" if observation["history"][-1]["disease"] == "active" else "standard"
    if learned not in allowed or simple not in allowed:
        raise ValueError("Infeasible leader")
    cell = (observation["decision"],) + learners.cell(observation)
    c = rec["contrast"]
    snap = Snapshot(rec["status"], learned, simple, len(allowed) == 2,
                    agent.fit.support.get(cell, 0) if agent.fit else 0, agent.calibrated,
                    c["lower"] if c else None, c["upper"] if c else None,
                    GOAL_ACTION_THRESHOLD[agent.care_goal])
    if snap.eligible and (snap.support < agent.min_support or not snap.calibrated or c is None):
        raise ValueError("Unsupported opportunity")
    if snap.two and rec["action"] != (learned if snap.gate else None):
        raise ValueError("LG diverges from native action")
    return snap


@lru_cache(maxsize=1)
def grid_id():
    return digest(abstention.tree().observations)


def train(label):
    if label not in labels():
        raise ValueError("Only the prespecified fixture and development fits are available")
    start = time.monotonic()
    cohort = Cohort(WORLD, label, SEED, 1000)
    run = run_cohort(cohort, {p.patient_id: "usual" for p in cohort.patients}, clinicians.UsualCare())
    agent = TreatmentRxResearchAgent(interval="bootstrap_ordinary", replicates=100)
    learn_from(agent, label, run)
    fit = agent.refit()
    if fit.bootstrap_ordinary.failures or fit.n_trajectories != 1000:
        raise ArithmeticError("Incomplete fit")
    fitted = time.monotonic()
    rows = [asdict(capture(agent, obs)) for obs in abstention.tree().observations]
    return dict(label=label, seed=cohort.seed, grid=grid_id(), rows=rows,
                weights=dict(fit.combination.weights), calibration=fit.calibration_error,
                fit_seconds=fitted-start, grid_seconds=time.monotonic()-fitted)


def worker(job):
    folder, label, identity = job
    try:
        result = train(label)
        result["identity"] = identity
        atomic(folder / "fits" / (label + ".json"), result)
        print(label, "captured", round(result["fit_seconds"], 1), "fit seconds", flush=True)
        return True
    except Exception:
        atomic(folder / "failures" / (label + ".json"),
               dict(label=label, identity=identity, error=traceback.format_exc()))
        print(label, traceback.format_exc(), flush=True)
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    folder = args.output
    manifest = folder / "training.json"
    data = inputs()
    if args.resume:
        if json.loads(manifest.read_text()) != data:
            raise ValueError("Training inputs changed")
    else:
        folder.mkdir(parents=True, exist_ok=False)
        atomic(manifest, data)
    jobs = []
    for label in labels():
        path = folder / "fits" / (label + ".json")
        if not path.exists():
            jobs.append((folder, label, digest(data)))
        elif json.loads(path.read_text())["identity"] != digest(data):
            raise ValueError("Foreign fit")
    with ProcessPoolExecutor(args.jobs) as pool:
        done = list(pool.map(worker, jobs))
    if not all(done):
        raise RuntimeError("One or more paired blocks failed")
    atomic(folder / "fit_hashes.json", {name: sha(folder / "fits" / (name + ".json")) for name in labels()})


if __name__ == "__main__":
    main()
