"""The patient's behaviour after an order, as a multi-state process with piecewise-constant rates.

States (time is months since the order, which is time zero of the target trial):

    on        taking the ordered line
    paused    a gap inside the line, resumed later                 -> on      (resume)
    lost      missed follow-up: no recorded contact for 90+ days   -> on      (return)
    stopped   stopped before any recorded progression, no new line -> switched (next_line)
    switched  on a new line begun before progression (directly, or after a stop)
    done      progressed: the line ended at or after recorded progression (absorbing)

From `on`: pause, miss_follow_up, stop_early, switch, progression_end. Progression
is disease, not behaviour, so every other state also moves to `done` at the
fitted progression rate of the ordered line (`progression`; an assumption for the
states the data do not follow, stated in the protocol). A patient who never
starts the ordered line begins in `stopped`. Death can happen in every
state with hazard c * h(t) * exp(theta) in the three deviation states (paused,
lost, stopped), c * h(t) * exp(phi) after the line ended at progression (`done`)
and c * h(t) while on the line or switched, where h is the MSK1 hazard of the
ordered arm and c the calibration constant (`world`). theta is assumed; phi is
fitted (`behaviour.fit_death`): death follows progression, and without phi the
world has too many patients dying while still on the line.

Two operations, both exact up to the stated tolerance:
`rmst` integrates the state-occupancy equations with fourth-order Runge-Kutta in
steps of at most STEP months inside each constant-rate piece (error far below the
fourth decimal at these rates); `sample` draws a trajectory by competing
exponential clocks inside each piece, which is exact.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math

STATES = ("on", "paused", "lost", "stopped", "switched", "done")
FROM_ON = {"pause": "paused", "miss_follow_up": "lost", "stop_early": "stopped", "switch": "switched",
           "progression_end": "done"}
RETURNS = {"paused": ("resume", "on"), "lost": ("return", "on"), "stopped": ("next_line", "switched")}
PROGRESSING = ("paused", "lost", "stopped", "switched")  # progress at the line's progression_end rate
DEVIATIONS = ("pause", "miss_follow_up", "stop_early", "switch")  # the transitions persistence scales
OFF_THERAPY = ("paused", "lost", "stopped")  # where theta applies
STEP = 0.25


@dataclass(frozen=True)
class Process:
    """One patient's behaviour and death hazards under one order.

    cuts       piece boundaries (months), the last piece extending to infinity
    death      base death hazard per piece (the MSK1 hazard of the ordered arm)
    leave_on   per piece, {transition: rate} out of `on`
    returns    {state: rate} back out of paused, lost, stopped
    theta      log hazard ratio of death in an off-therapy state (assumed)
    phi        log hazard ratio of death after the line ended at progression (`done`; fitted)
    """
    cuts: tuple
    death: tuple
    leave_on: tuple = field(hash=False)
    returns: dict = field(hash=False)
    theta: float = 0.0
    phi: float = 0.0

    def rates(self, j, c):
        """Generator pieces for piece j: (outflow per state, [(from, to, rate)], death per state)."""
        flows = [("on", FROM_ON[k], v) for k, v in self.leave_on[j].items() if v > 0]
        flows += [(s, to, self.returns[s]) for s, (_, to) in RETURNS.items() if self.returns.get(s, 0) > 0]
        progression = self.leave_on[j].get("progression_end", 0.0)
        if progression > 0:
            flows += [(s, "done", progression) for s in PROGRESSING]
        factor = {s: math.exp(self.theta) if s in OFF_THERAPY else 1.0 for s in STATES}
        factor["done"] = math.exp(self.phi)
        death = {s: c * self.death[j] * factor[s] for s in STATES}
        return flows, death


def _derivative(p, flows, death):
    d = {s: -death[s] * p[s] for s in STATES}
    for a, b, v in flows:
        m = v * p[a]
        d[a] -= m
        d[b] += m
    return d


def occupancy(process, c, tau, start=None):
    """(RMST to tau in months, state probabilities at tau) from `start` ({state: probability})."""
    p = {s: 0.0 for s in STATES}
    p.update(start or {"on": 1.0})
    area = 0.0
    cuts = process.cuts
    for j in range(len(cuts)):
        lo = cuts[j]
        hi = min(cuts[j + 1] if j + 1 < len(cuts) else math.inf, tau)
        if hi <= lo:
            break
        flows, death = process.rates(j, c)
        steps = max(1, int(math.ceil((hi - lo) / STEP - 1e-9)))
        h = (hi - lo) / steps
        for _ in range(steps):
            k1 = _derivative(p, flows, death)
            p2 = {s: p[s] + h / 2 * k1[s] for s in STATES}
            k2 = _derivative(p2, flows, death)
            p3 = {s: p[s] + h / 2 * k2[s] for s in STATES}
            k3 = _derivative(p3, flows, death)
            p4 = {s: p[s] + h * k3[s] for s in STATES}
            k4 = _derivative(p4, flows, death)
            alive = [sum(q.values()) for q in (p, p2, p3, p4)]
            # Simpson on the RK4 stages: the integral of survival over the step.
            area += h / 6 * (alive[0] + 2 * alive[1] + 2 * alive[2] + alive[3])
            p = {s: p[s] + h / 6 * (k1[s] + 2 * k2[s] + 2 * k3[s] + k4[s]) for s in STATES}
        if hi >= tau:
            break
    return area, p


def rmst(process, c, tau, start=None):
    return occupancy(process, c, tau, start)[0]


def sample(process, c, rng, horizon, state="on"):
    """One exact trajectory: (death time or None if alive at `horizon`, [(month, transition, new state)])."""
    t = 0.0
    events = []
    cuts = process.cuts
    j = 0
    while t < horizon:
        while j + 1 < len(cuts) and cuts[j + 1] <= t:
            j += 1
        end = min(cuts[j + 1] if j + 1 < len(cuts) else math.inf, horizon)
        flows, death = process.rates(j, c)
        options = [(death[state], "death", None)]
        options += [(v, _name(a, b), b) for a, b, v in flows if a == state]
        total = sum(v for v, _, _ in options)
        wait = rng.expovariate(total) if total > 0 else math.inf
        if t + wait >= end:
            t = end
            continue
        t += wait
        u = rng.random() * total
        for v, name, to in options:
            u -= v
            if u <= 0:
                break
        if name == "death":
            return t, events
        events.append((t, name, to))
        state = to
    return None, events


def _name(a, b):
    if a == "on":
        return next(k for k, v in FROM_ON.items() if v == b)
    if b == "done":
        return "progression"
    return RETURNS[a][0]
