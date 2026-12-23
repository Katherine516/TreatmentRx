"""Repeated post-decision paths with fixed training, agents, queues and policies."""

from __future__ import annotations

import hashlib
from copy import copy

import numpy as np
from e4.simulation import DAYS, DELAYS, MISSING
from e5.experiment import request_counts
from e5.patient import simulate
from e5.policy import quotas
from e5b.forecast import backward, scores
from e5b.queue import Queue
from e5c.policy import function_forecast, function_gain
from e5d.experiment import MARGINAL, evaluate, partitions
from e5e.experiment import first_events
from e5e.forecast import forecast, prevention
from e5f.experiment import prepare, recovery
from e5h.policy import SharedStart
from e5i.experiment import SEED as I
from e5i.policy import Schedule
from e5i.progression import progression
from e5j.experiment import ARMS, BUDGET, SCENARIOS, TEST, TRAIN
from e5j.experiment import SEED as J
from e5j.policy import Midpoint

SEEDS = {"e5i": I, "e5j": J}
SERVICES = ("base", "rolling")
REPS = 20
STREAM = 151212000
COUNTS = quotas(TEST, BUDGET)
FOCUS = ("advanced", "persistent", "function", "net")
METRICS = (
    *FOCUS,
    "value",
    "any_request",
    "during_wait",
    "returned",
    "below_24",
    "first_12",
    "first_18",
    "first_24",
    "onset_6",
    "onset_12",
    "onset_18",
    "onset_24",
)
GROUP = ("advanced", "persistent", "value", "request", "any_request")


def redraw(pop, seed, rep):
    """Leave the month-6 report and tie ranks in the past. Service starts now."""
    if not 0 <= rep < REPS:
        raise ValueError("Invalid replicate")
    rng = np.random.default_rng([STREAM, seed, rep])
    new = copy(pop)
    for name in (
        "complete",
        "correct",
        "return_visit",
        "hazard",
        "assignment",
        "accept",
        "movement",
        "tie",
        "shift",
        "change",
        "delay",
        "missing",
    ):
        x = getattr(pop, name).copy()
        start = 2 if name in ("tie", "shift", "change", "delay", "missing") else 1
        shape = x[start:].shape
        if name == "change":
            x[start:] = rng.integers(1, DAYS + 1, size=shape)
        elif name == "delay":
            x[start:] = rng.choice(DELAYS, size=shape)
        elif name == "missing":
            x[start:] = rng.random(shape) < MISSING
        else:
            x[start:] = rng.random(shape)
        setattr(new, name, x)
    return new


class ScoredStart(Schedule):
    """Capture four evaluator forecasts on exactly the visible month-6 queue."""

    def scores(self, arm, view, t, wait, service):
        if t == 1:
            args = (view, t, wait, service)
            net, reduction = scores(self.planner, self.q, *args)
            self.effects = dict(
                advanced=-reduction,
                persistent=-prevention(self.planner, self.risk, *args),
                function=function_gain(self.planner, self.function, *args),
                net=net,
            )
        return super().scores(arm, view, t, wait, service)


def endpoints(path, ref, pop, service, masks):
    if request_counts(path) != COUNTS:
        raise ValueError("Quota mismatch")
    x = evaluate(path, ref, pop, service, masks)
    x.update(progression(path), **first_events(path), **recovery(path))
    return {
        **{k: x[k] for k in METRICS},
        "groups": {g: {k: x["groups"][g][k] for k in GROUP} for g in MARGINAL},
    }


def check_old(data, archive, queue):
    for key, value in data.items():
        if key == "groups":
            for g, group in value.items():
                if any(archive[key][g][k] != v for k, v in group.items()):
                    raise ValueError("Group mismatch")
        elif archive[key] != value:
            raise ValueError("Original outcome mismatch " + key)
    if archive["queues"] != queue.audit:
        raise ValueError("Original allocation mismatch")


def original(pop, params, masks, service, windows, archived):
    starts, results, cache = {}, {}, {}
    planner, q, _, _ = params
    tail = (pop.tie, COUNTS, windows)
    for code in ARMS:
        if code == "D":
            queue = Queue(planner, q, code, *tail)
        elif code == "JHH":
            queue = Midpoint(*params, *tail)
        else:
            queue = ScoredStart(code, cache, *params, *tail)
        path = simulate(pop, queue, "G", service, COUNTS)
        if code == "D":
            reference = path
        if code == "HHH":
            effects = queue.effects
        starts[code] = (path.events[1]["request"], queue.audit[0])
        data = endpoints(path, reference, pop, service, masks)
        if code in archived:
            check_old(data, archived[code], queue)
        elif code != "JHH":
            raise ValueError("Missing control")
        results[code] = data
    if not np.array_equal(starts["KKK"][0], starts["KHH"][0]):
        raise ValueError("K differs at month 6")
    predictions = {}
    for code in ("HHH", "KHH", "JHH"):
        pick, rows = starts[code]
        delta = pick.astype(int) - starts["D"][0]
        predictions[code] = {
            k: float(np.sum(v * delta) / TEST) for k, v in effects.items()
        }
        for outcome, key, sign in [
            ("advanced", "reduction", -1),
            ("persistent", "prevention", -1),
            ("net", "net", 1),
            ("function", "function", 1),
        ]:
            if code == "KHH" and outcome == "persistent":
                continue
            recorded = sign * sum(c[key] for w in rows for c in w["cells"])
            if abs(predictions[code][outcome] * TEST - recorded) > 1e-8:
                raise ValueError("Forecast mismatch")
    return starts, reference, results, predictions


def future(pop, params, masks, service, windows, starts, original_d):
    result = {}
    for code in ARMS:
        tail = (pop.tie, COUNTS, windows)
        if code == "D":
            queue = Queue(*params[:2], code, *tail)
        elif code == "KKK":
            queue = Schedule(code, {"K": (*starts[code], None)}, *params, *tail)
        else:
            queue = SharedStart("H", starts[code], *params, *tail)
        path = simulate(pop, queue, "G", service, COUNTS)
        if code == "D":
            ref = path
        if (
            not np.array_equal(path.states[:2], original_d.states[:2])
            or not np.array_equal(path.events[1]["request"], starts[code][0])
            or any(
                not np.array_equal(path.events[1][k], original_d.events[1][k])
                for k in ("eligible", "age", "missing")
            )
        ):
            raise ValueError("Changed predecision state or action")
        result[code] = endpoints(path, ref, pop, service, masks)
    return result


def prepare_block(source, i):
    seed = SEEDS[source] + 1000 * i
    planner, kernel, rates, pop = prepare(seed, TRAIN, TEST)
    svc = SCENARIOS["base"]
    if svc != SCENARIOS["rolling"]:
        raise ValueError("Unexpected service change")
    params = (
        planner,
        backward(kernel, rates, svc),
        function_forecast(kernel, rates, svc),
        forecast(kernel, rates, svc),
    )
    return seed, pop, params, partitions(pop)


def fingerprint(x):
    return hashlib.sha256(x.tobytes()).hexdigest()
