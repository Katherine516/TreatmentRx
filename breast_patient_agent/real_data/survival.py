"""Survival pieces the one-decision agent and the MSK1 world need, standard library only.

Kaplan-Meier and RMST are the textbook estimators. Jackknife pseudo-observations
(Andersen, Hansen and Klein 2004) turn a censored RMST into one continuous value
per patient whose conditional mean is the RMST under independent censoring, so
the existing regression learners can be used unchanged. What they do not give:
validity under covariate-dependent censoring, and independence. Pseudo-values are
correlated through the shared estimator, which a sandwich ignores at order 1/n.

The piecewise-exponential model is a Poisson regression on split person-time with
log exposure as the offset, fitted by ridge-penalized IRLS. It is the MSK1 world's
outcome model; its fitted hazards are the world's truth, not nature's.
"""
from __future__ import annotations

import math

from treatmentrx.estimation.linalg import solve


def kaplan_meier(times, events):
    """Step function as [(t, S(t))] at each distinct event time, S(0) = 1 implied."""
    order = sorted(range(len(times)), key=lambda i: times[i])
    at_risk = len(times)
    survival = 1.0
    steps = []
    i = 0
    while i < len(order):
        t = times[order[i]]
        deaths = removed = 0
        while i < len(order) and times[order[i]] == t:
            deaths += events[order[i]]
            removed += 1
            i += 1
        if deaths:
            survival *= 1.0 - deaths / at_risk
            steps.append((t, survival))
        at_risk -= removed
    return steps


def survival_at(steps, t):
    s = 1.0
    for time, value in steps:
        if time > t:
            break
        s = value
    return s


def rmst(steps, tau):
    """Area under the Kaplan-Meier curve on [0, tau]."""
    area, last_t, last_s = 0.0, 0.0, 1.0
    for time, value in steps:
        if time >= tau:
            break
        area += last_s * (time - last_t)
        last_t, last_s = time, value
    return area + last_s * (tau - last_t)


def median(steps):
    for time, value in steps:
        if value <= 0.5:
            return time
    return None


def pseudo_rmst(times, events, tau):
    """Jackknife pseudo-observations n*theta - (n-1)*theta_(-i) of RMST(tau)."""
    n = len(times)
    full = rmst(kaplan_meier(times, events), tau)
    out = []
    for i in range(n):
        rest_t = times[:i] + times[i + 1:]
        rest_e = events[:i] + events[i + 1:]
        out.append(n * full - (n - 1) * rmst(kaplan_meier(rest_t, rest_e), tau))
    return out


def reverse_km(times, events):
    """Kaplan-Meier of the censoring distribution (censoring is the event).

    At a tied time, deaths leave the risk set before censoring is counted, the usual convention
    that a patient who died at t could not also have been censored at t."""
    order = sorted(range(len(times)), key=lambda i: times[i])
    at_risk = len(times)
    survival = 1.0
    steps = []
    i = 0
    while i < len(order):
        t = times[order[i]]
        deaths = censored = 0
        while i < len(order) and times[order[i]] == t:
            deaths += events[order[i]]
            censored += 1 - events[order[i]]
            i += 1
        if censored:
            survival *= 1.0 - censored / (at_risk - deaths)
            steps.append((t, survival))
        at_risk -= deaths + censored
    return steps


def draw_from_steps(steps, u):
    """Inverse-transform draw from a step survival curve; None when beyond its last step."""
    for time, value in steps:
        if value <= u:
            return time
    return None


# Piecewise-exponential (Poisson) regression --------------------------------------

def split(time, event, cuts):
    """Exposure and death indicator per interval [cuts[j], cuts[j+1]) for one patient."""
    pieces = []
    for j in range(len(cuts) - 1):
        lo, hi = cuts[j], cuts[j + 1]
        if time <= lo:
            break
        exposure = min(time, hi) - lo
        died = int(event and lo < time <= hi)
        pieces.append((j, exposure, died))
    return pieces


def fit_poisson(rows, exposures, deaths, penalized, penalty, iterations=50, tol=1e-10):
    """Ridge-penalized Poisson IRLS with log(exposure) offset.

    `penalized[j]` is either a flag (the column takes `penalty`) or a number (the column's own
    penalty; `penalty` is then ignored for it)."""
    p = len(rows[0])
    beta = [0.0] * p
    total_d = sum(deaths)
    total_e = sum(exposures)
    beta[0] = math.log(max(total_d, 0.5) / total_e)
    for _ in range(iterations):
        gram = [[0.0] * p for _ in range(p)]
        rhs = [0.0] * p
        for x, e, d in zip(rows, exposures, deaths):
            eta = sum(b * v for b, v in zip(beta, x) if v)
            mu = e * math.exp(eta)
            z = eta + (d - mu) / mu
            nz = [(j, v) for j, v in enumerate(x) if v]
            for j, v in nz:
                rhs[j] += mu * v * z
                row = gram[j]
                for k, w in nz:
                    row[k] += mu * v * w
        for j in range(p):
            own = penalized[j]
            if own is True:
                gram[j][j] += penalty
            elif own:
                gram[j][j] += own
        new = solve(gram, rhs)
        change = max(abs(a - b) for a, b in zip(new, beta))
        beta = new
        if change < tol:
            break
    return beta


def piecewise_survival(hazards, cuts, t):
    """S(t) for piecewise-constant hazards on `cuts` (the last hazard extends beyond the last cut)."""
    cumulative = 0.0
    for j, h in enumerate(hazards):
        lo = cuts[j]
        hi = cuts[j + 1] if j + 1 < len(hazards) else math.inf
        if t <= lo:
            break
        cumulative += h * (min(t, hi) - lo)
    return math.exp(-cumulative)


def piecewise_rmst(hazards, cuts, tau):
    """Exact area under a piecewise-exponential survival curve on [0, tau]."""
    area, s = 0.0, 1.0
    for j, h in enumerate(hazards):
        lo = cuts[j]
        hi = min(cuts[j + 1] if j + 1 < len(hazards) else math.inf, tau)
        if hi <= lo:
            break
        length = hi - lo
        area += s * length if h <= 0 else s * (1.0 - math.exp(-h * length)) / h
        s *= math.exp(-h * length)
        if hi >= tau:
            break
    return area


def piecewise_draw(hazards, cuts, u):
    """Survival time with S(T) = u under piecewise-constant hazards."""
    target = -math.log(u)
    cumulative = 0.0
    for j, h in enumerate(hazards):
        lo = cuts[j]
        hi = cuts[j + 1] if j + 1 < len(hazards) else math.inf
        add = h * (hi - lo)
        if cumulative + add >= target:
            return lo + (target - cumulative) / h
        cumulative += add
    return math.inf


def poisson_deviance(beta, rows, exposures, deaths):
    """Poisson deviance 2 * sum[d log(d / mu) - (d - mu)] of held-out pieces."""
    total = 0.0
    for x, e, d in zip(rows, exposures, deaths):
        mu = e * math.exp(sum(b * v for b, v in zip(beta, x) if v))
        total += 2.0 * ((d * math.log(d / mu) if d else 0.0) - (d - mu))
    return total
