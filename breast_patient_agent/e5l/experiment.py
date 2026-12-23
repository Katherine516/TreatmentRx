"""Single-visit substitutions and evaluator-only recovery-stratified flows."""

from __future__ import annotations

import numpy as np
from e5.patient import simulate
from e5b.forecast import backward
from e5b.queue import allocate
from e5c.policy import function_forecast
from e5d.experiment import partitions
from e5e.forecast import forecast
from e5f.experiment import prepare
from e5f.policy import SearchQueue
from e5h.policy import SharedStart
from e5j.policy import Midpoint
from e5k.experiment import (
    COUNTS,
    SCENARIOS,
    SEEDS,
    TEST,
    TRAIN,
    endpoints,
    fingerprint,
    redraw,
)

ARMS = (
    "DDD",
    "HHH",
    "JHH",
    "DHH",
    "HDH",
    "HHD",
    "JDH",
    "JHD",
    "DDH",
    "DHD",
    "HDD",
    "JDD",
)
CONTROLS = {"DDD": "D", "HHH": "HHH", "JHH": "JHH"}
OPTIONS = ("DHH", "HDH", "HHD")
NEW = 161212000
FLAGS = ("slow", "other")
TERMINAL = (
    "advanced",
    "persistent",
    "function",
    "value",
    "net",
    "any_request",
    "returned",
    "onset_6",
)


def prepare_case(source, i):
    seed = (NEW if source == "fresh" else SEEDS[source]) + 1000 * i
    planner, kernel, rates, pop = prepare(seed, TRAIN, TEST)
    svc = SCENARIOS["base"]
    params = (
        planner,
        backward(kernel, rates, svc),
        function_forecast(kernel, rates, svc),
        forecast(kernel, rates, svc),
    )
    return seed, pop, params, partitions(pop)


class Substitution(SharedStart):
    """Reuse only identical prefixes, with the same visible inputs and prior requests."""

    def __init__(self, code, cache, *args):
        super().__init__("H", None, *args)
        self.code, self.cache, self.benchmark = code, cache, []

    def scores(self, arm, view, t, wait, service):
        if t != len(self.audit) + 1 or arm != "G":
            raise ValueError("Visit sequence")
        eligible = (view.ages[t] > 0) & (view.reports[t] < 2)
        key = self.code[:t]
        age = self.planner.scores("D", view, t, wait, service)
        tie = self.ties[t]
        visible = (
            age,
            view.reports[t],
            view.functions[t],
            wait,
            self.prior.copy(),
            tie,
        )
        if key in self.cache:
            picked, d, signature = self.cache[key]
            if not all(np.array_equal(a, b) for a, b in zip(visible, signature)):
                raise ValueError("Different inputs for a common prefix")
        else:
            d, _ = allocate("D", eligible, tie, self.counts[t - 1], self.windows, age)
            args = (arm, view, t, wait, service)
            if key[-1] == "D":
                picked = d
            elif t == 1 and key == "J":
                midpoint = Midpoint(
                    self.planner,
                    self.q,
                    self.function,
                    self.risk,
                    self.ties,
                    self.counts,
                    self.windows,
                )
                picked = midpoint.scores(*args).astype(bool)
            else:
                if t == 1:
                    picked = SearchQueue.scores(self, *args).astype(bool)
                else:
                    picked = super().scores(*args).astype(bool)
                self.audit.pop()
            if picked.sum() != self.counts[t - 1] or (picked & ~eligible).any():
                raise ValueError("Ineligible or wrong quota")
            self.cache[key] = (picked, d, visible)
        self.prior |= picked
        self.audit.append(key)
        self.benchmark.append(d)
        return picked.astype(float)


def counts(values, slow):
    """Count the disjoint baseline groups without exposing membership to allocation."""
    out = {g: {} for g in FLAGS}
    for k, x in values.items():
        n = int(np.count_nonzero(x & slow))
        out["slow"][k] = n
        out["other"][k] = int(np.count_nonzero(x)) - n
    return out


def flows(path, oldest, slow):
    prior = np.zeros(len(slow), bool)
    below = path.states % 4 < path.states[0] % 4
    advanced = path.states // 4 == 2
    result = {}
    for t, d in enumerate(oldest, 1):
        e = path.events[t]
        request = e["request"]
        elig = e["eligible"]
        fell = path.states[t] % 4 < path.states[t - 1] % 4
        onset = advanced[t + 1] & ~advanced[t]
        missing = e["missing"]
        measures = dict(
            eligible=elig,
            eligible_missing=elig & missing,
            eligible_low=elig & below[t],
            eligible_fell=elig & fell,
            eligible_prior=elig & prior,
            local=d,
            local_first=d & ~prior,
            local_repeat=d & prior,
            added=request & ~d,
            removed=d & ~request,
            request=request,
            first=request & ~prior,
            repeat=request & prior,
            complete=e["complete"],
            correct=e["complete"] & ~e["incorrect"],
            failed=e["failed"],
            wait_event=e["during_wait"],
            updated=e["updated"],
            order_change=e["order_change"],
            intensified=e["intensified"] > 0,
            requested_intense=request & (e["intensified"] > 0),
            onset=onset,
            low=below[t],
            fell=fell,
            prior=prior,
            confirmed_low=below[t] & below[t - 1],
        )
        for name, mask in (
            ("low", below[t]),
            ("fell", fell),
            ("missing", missing),
            ("old_observed", (e["age"] == 180) & ~missing),
            ("recent", e["age"] < 180),
            ("repeated_low", below[t] & below[t - 1]),
        ):
            measures["requested_" + name] = request & mask
            measures["oldest_" + name] = d & mask
        row = counts(measures, slow)
        for group, mask in (("slow", slow), ("other", ~slow)):
            row[group]["age_sum"] = int(e["age"][mask & request].sum())
            row[group]["local_age_sum"] = int(e["age"][mask & d].sum())
        result[str(6 * t)] = row
        prior |= request
    return result


def repeat(case, rep, name, starts, previous, selected):
    seed, pop, params, masks = case
    new = redraw(pop, seed, rep)
    stream = fingerprint(new.movement[1:])
    svc = SCENARIOS[name]
    windows = 10 if name == "rolling" else 1
    cache = dict(starts)
    arms = ARMS if previous else ("DDD", "HHH", selected)
    results = {}
    signatures = {}
    if previous and previous["draws"][rep]["stream"] != stream:
        raise ValueError("Stream mismatch")
    for code in arms:
        queue = Substitution(code, cache, *params, new.tie, COUNTS, windows)
        path = simulate(new, queue, "G", svc, COUNTS)
        if code == "DDD":
            ref = path
            if previous and fingerprint(path.states[:2]) != previous["states"]:
                raise ValueError("Initial states mismatch")
        for t in range(1, 4):
            key = code[:t]
            sig = (
                path.states[t + 1],
                path.events[t]["request"],
                path.events[t]["intensified"],
            )
            if key in signatures and not all(
                np.array_equal(x, y) for x, y in zip(signatures[key], sig)
            ):
                raise ValueError("Prefix drift")
            signatures[key] = sig
        if not np.array_equal(path.states[:2], ref.states[:2]):
            raise ValueError("Changed baseline")
        item = endpoints(path, ref, new, svc, masks)
        if previous and code in CONTROLS:
            a = CONTROLS[code]
            if (
                fingerprint(path.events[1]["request"]) != previous["requests"][a]
                or item != previous["draws"][rep]["results"][a]
            ):
                raise ValueError("E5k replay mismatch " + code)
        results[code] = dict(
            summary={k: item[k] for k in TERMINAL},
            groups=item["groups"],
            visits=flows(path, queue.benchmark, masks["slow_recovery=1"]),
        )
    starts.update({k: v for k, v in cache.items() if len(k) == 1})
    return dict(rep=rep, stream=stream, arms=results)
