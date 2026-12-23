"""E5m simulation and archived HHH queue probes."""

import numpy as np
from e5.patient import simulate
from e5b.forecast import backward
from e5c.policy import function_forecast
from e5d.experiment import partitions
from e5e.forecast import forecast
from e5f.experiment import prepare
from e5k.experiment import (
    COUNTS,
    SCENARIOS,
    TEST,
    TRAIN,
    endpoints,
    fingerprint,
    redraw,
)
from e5l.experiment import TERMINAL, Substitution, flows, prepare_case

from .policy import schedule

NEW = 171212000
PROBES = 3


class Queue(Substitution):
    def __init__(self, rule, cache, *args):
        super().__init__("HHH", cache, *args)
        self.rule = rule
        self.logs = []

    def scores(self, arm, view, t, wait, service):
        if arm != "G" or t != len(self.logs) + 1:
            raise ValueError("Visit sequence")
        if self.rule == "probe":
            prior = self.prior.copy()
            h = super().scores(arm, view, t, wait, service).astype(bool)
            if t == 1 and "probe" in self.cache:
                self.logs.append(self.cache["probe"])
            else:
                _, d, logs = schedule(self, view, t, wait, service, prior, h=h)
                if not np.array_equal(d, self.benchmark[-1]):
                    raise ValueError("Oldest mismatch")
                if t == 1:
                    self.cache["probe"] = logs
                self.logs.append(logs)
            return h.astype(float)
        if t == 1 and self.rule in self.cache:
            y, d, logs = self.cache[self.rule]
        else:
            y, d, logs = schedule(
                self, view, t, wait, service, self.prior, rule=self.rule
            )
            if t == 1:
                self.cache[self.rule] = y, d, logs
        self.prior |= y
        self.benchmark.append(d)
        self.logs.append(logs)
        return y.astype(float)


def probe(raw, source, i, service):
    seed, pop, params, masks = prepare_case(source, i)
    svc = SCENARIOS[service]
    windows = 10 if service == "rolling" else 1
    starts = {}
    records = []
    for r in range(PROBES):
        new = redraw(pop, seed, r)
        q = Queue("probe", dict(starts), *params, new.tie, COUNTS, windows)
        path = simulate(new, q, "G", svc, COUNTS)
        starts.update({a: q.cache[a] for a in ("H", "probe")})
        old = raw["draws"][r]
        if (
            seed != raw["seed"]
            or fingerprint(new.movement[1:]) != old["stream"]
            or flows(path, q.benchmark, masks["slow_recovery=1"])
            != old["arms"]["HHH"]["visits"]
        ):
            raise ValueError("Archive mismatch")
        for t, logs in enumerate(q.logs, 1):
            if t == 1 and r:
                continue
            for j, window in enumerate(logs):
                for rule, record in window.items():
                    records.append(
                        dict(
                            source=source,
                            block=i,
                            service=service,
                            rep=r,
                            month=t * 6,
                            window=j,
                            rule=rule,
                            **record,
                        )
                    )
    return records


def fresh_case(i):
    seed = NEW + 1000 * i
    planner, kernel, rates, pop = prepare(seed, TRAIN, TEST)
    svc = SCENARIOS["base"]
    params = (
        planner,
        backward(kernel, rates, svc),
        function_forecast(kernel, rates, svc),
        forecast(kernel, rates, svc),
    )
    return seed, pop, params, partitions(pop)


def repeat(case, r, service, starts, rule):
    seed, pop, params, masks = case
    svc = SCENARIOS[service]
    windows = 10 if service == "rolling" else 1
    new = redraw(pop, seed, r)
    data = {}
    for name in ("DDD", "HHH", rule):
        cache = dict(starts)
        cls = Queue if name == rule else Substitution
        q = cls(name, cache, *params, new.tie, COUNTS, windows)
        path = simulate(new, q, "G", svc, COUNTS)
        if name == "DDD":
            ref = path
        if not np.array_equal(ref.states[:2], path.states[:2]):
            raise ValueError("Different baseline")
        key = name[0]
        if not np.array_equal(path.events[1]["request"], cache[key][0]):
            raise ValueError("Initial list mismatch")
        starts[key] = cache[key]
        item = endpoints(path, ref, new, svc, masks)
        data[name] = dict(
            summary={k: item[k] for k in TERMINAL},
            groups=item["groups"],
            visits=flows(path, q.benchmark, masks["slow_recovery=1"]),
            initial=fingerprint(path.events[1]["request"]),
        )
    audit = [[window[rule] for window in visit] for visit in q.logs]
    return dict(
        rep=r, stream=fingerprint(new.movement[1:]), arms=data, allocation=audit
    )
