"""Paired same-queue substitutions, archived rollouts and fresh E5n schedules."""

import numpy as np
from e5.patient import simulate
from e5b.forecast import scores
from e5b.queue import allocate
from e5c.policy import function_gain
from e5d.policy import strata
from e5e.forecast import prevention
from e5k.experiment import COUNTS, SCENARIOS, TEST, redraw, fingerprint, endpoints
from e5l.experiment import Substitution, TERMINAL, flows
from e5m.policy import bands
from e5m.experiment import Queue as Access
from .solver import window

RULES = ("NB", "NA", "NH")
NEW = 181212000


class Queue(Substitution):
    """Fixed through the selected prefix only. Every later decision uses its own history."""

    def __init__(self, rule, starts, *args):
        super().__init__("HHH", dict(starts), *args)
        self.rule = rule
        self.starts = starts
        self.logs = []
        self.lists = []

    def scores(self, arm, view, t, wait, service):
        if arm != "G" or len(self.logs) + 1 != t:
            raise ValueError("Invalid visit")
        h = None
        prior = self.prior.copy()
        if self.rule == "probe":
            h = super().scores(arm, view, t, wait, service).astype(bool)
            if t == 1:
                self.starts["H"] = self.cache["H"]
        if t == 1 and self.rule in self.starts:
            choices, d, logs = self.starts[self.rule]
        else:
            args = view, t, wait, service
            age = self.planner.scores("D", *args)
            e = (view.ages[t] > 0) & (view.reports[t] < 2)
            x = np.column_stack(
                (
                    *scores(self.planner, self.q, *args),
                    function_gain(self.planner, self.function, *args),
                    prevention(self.planner, self.risk, *args),
                )
            )
            c = 2 * strata(view.persona[:, :3]) + prior
            b = bands(view.functions[0], view.functions[t])
            d = np.zeros_like(e)
            choices = {a: d.copy() for a in (RULES if h is not None else (self.rule,))}
            base, extra = divmod(self.counts[t - 1], self.windows)
            logs = []
            for j, idx in enumerate(np.split(np.arange(len(d)), self.windows)):
                d[idx], picks, log, stats = window(
                    e[idx],
                    self.ties[t, idx],
                    base + int(j < extra),
                    age[idx],
                    x[idx],
                    c[idx],
                    b[idx],
                    t,
                    h[idx] if h is not None else None,
                    None if h is not None else self.rule,
                )
                for a in choices:
                    choices[a][idx] = picks[a]
                logs.append((log, stats))
            if t == 1:
                self.starts[self.rule] = (choices, d, logs)
                if h is not None:
                    for a in ("NB", "NA"):
                        self.starts[a] = (choices, d, logs)
        self.logs.append(logs)
        self.lists.append(choices)
        if h is not None:
            if not np.array_equal(d, self.benchmark[-1]):
                raise ValueError("Local D")
            return h.astype(float)
        y = choices[self.rule]
        self.prior |= y
        self.benchmark.append(d)
        return y.astype(float)


class Hybrid:
    def __init__(self, prefix, pop, planner, windows):
        self.prefix, self.pop, self.planner, self.windows = (
            prefix,
            pop,
            planner,
            windows,
        )

    def scores(self, arm, view, t, wait, service):
        if t <= len(self.prefix):
            return self.prefix[t - 1].astype(float)
        e = (view.ages[t] > 0) & (view.reports[t] < 2)
        age = self.planner.scores("D", view, t, wait, service)
        d, _ = allocate("D", e, self.pop.tie[t], COUNTS[t - 1], self.windows, age)
        return d.astype(float)


def probe(case, service, rep, starts, archive, legacy):
    seed, pop, params, masks = case
    new = redraw(pop, seed, rep)
    svc = SCENARIOS[service]
    windows = 10 if service == "rolling" else 1
    args = (*params, new.tie, COUNTS, windows)

    def run(q):
        return simulate(new, q, "G", svc, COUNTS)

    q = Queue("probe", starts, *args)
    h = run(q)
    old = archive["draws"][rep]
    if (
        seed != archive["seed"]
        or fingerprint(new.movement[1:]) != old["stream"]
        or flows(h, q.benchmark, masks["slow_recovery=1"])
        != old["arms"]["HHH"]["visits"]
    ):
        raise ValueError("Archive mismatch")
    ref = run(Substitution("DDD", {}, *args))

    def outcomes(path):
        item = endpoints(path, ref, new, svc, masks)
        return {k: item[k] for k in TERMINAL}

    baseline = outcomes(ref)
    if (
        baseline != old["arms"]["DDD"]["summary"]
        or outcomes(h) != old["arms"]["HHH"]["summary"]
    ):
        raise ValueError("Archived end points")
    records = []
    forecasts = []
    prefix = []
    for t, logs in enumerate(q.logs, 1):
        for j, (log, stats) in enumerate(logs):
            for a, row in stats.items():
                saved = legacy[(rep if t > 1 else 0, t * 6, j, a)]
                if any(abs(float(saved[k]) - v) > 1e-9 for k, v in row.items()):
                    raise ValueError("E5m mismatch")
            if rep == 0 or t != 1:
                for a, v in log.items():
                    records.append(dict(rep=rep, month=t * 6, window=j, rule=a, **v))

        def substitute(y):
            branch = run(Hybrid([*prefix, y], new, params[0], windows))
            if not np.array_equal(
                branch.states[: t + 1], h.states[: t + 1]
            ) or not np.array_equal(branch.events[t]["request"], y):
                raise ValueError("Substitution")
            return outcomes(branch)

        control = substitute(q.benchmark[t - 1])
        for a in RULES:
            result = substitute(q.lists[t - 1][a])
            forecasts.append(
                dict(
                    rep=rep,
                    month=6 * t,
                    rule=a,
                    pred_net=sum(z[a]["net"] for z, _ in logs) / TEST,
                    pred_reduction=sum(z[a]["reduction"] for z, _ in logs) / TEST,
                    net=result["net"] - control["net"],
                    reduction=control["advanced"] - result["advanced"],
                )
            )
        prefix.append(h.events[t]["request"])
    full = []
    for a in ("NB", "NA"):
        own = Queue(a, starts, *args)
        path = run(own)
        if not np.array_equal(path.events[1]["request"], q.lists[0][a]):
            raise ValueError("First decision")
        item = outcomes(path)
        full.append(
            dict(rep=rep, rule=a, **{k: item[k] - baseline[k] for k in TERMINAL})
        )
    return dict(stream=old["stream"], records=records, forecasts=forecasts, full=full)


def fresh(case, service, rep, starts, rule):
    seed, pop, params, masks = case
    new = redraw(pop, seed, rep)
    svc = SCENARIOS[service]
    args = (*params, new.tie, COUNTS, 10 if service == "rolling" else 1)
    arms = {}
    for a in ("DDD", "HHH", "A", rule):
        if a == rule:
            q = Queue(rule, starts, *args)
        elif a == "A":
            q = Access(a, dict(starts), *args)
        else:
            q = Substitution(a, dict(starts), *args)
        path = simulate(new, q, "G", svc, COUNTS)
        if a != rule:
            starts[a[0]] = q.cache[a[0]]
        if a == "DDD":
            ref = path
        if not np.array_equal(ref.states[:2], path.states[:2]):
            raise ValueError("Initial history")
        row = endpoints(path, ref, new, svc, masks)
        arms[a] = dict(
            summary={k: row[k] for k in TERMINAL},
            groups=row["groups"],
            visits=flows(path, q.benchmark, masks["slow_recovery=1"]),
            initial=fingerprint(path.events[1]["request"]),
        )
    return dict(
        rep=rep,
        stream=fingerprint(new.movement[1:]),
        arms=arms,
        allocation=[[z[rule] for z, _ in logs] for logs in q.logs],
    )
