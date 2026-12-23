"""MSK1: patient agents calibrated to the MSK-CHORD extract, with an exact benchmark (protocol Sections 6, 9).

A patient agent is a real covariate row (resampled whole, so correlations are the
data's), a usual-care clinician who chooses chemotherapy with the fitted
propensity, and a survival process with piecewise-constant hazards fitted to the
cohort by Poisson regression, arm-specific baselines and arm-specific covariate
effects. Censoring is drawn from each arm's reverse Kaplan-Meier curve,
independently of the covariates, which is the assumption the pooled
pseudo-observations need (and the arm-specific curves already strain it).

msk1-v2 (decision D3) chooses the penalty on the arm-interaction block by
5-fold held-out Poisson deviance with a one-standard-error rule towards the larger
penalty, so the world's heterogeneity is what the data support rather than
regression noise. Fixed-penalty sensitivity worlds: 2 (the v1 heterogeneity) and
1e6 (a common covariate effect, arm-specific baselines only).

MSK1-U(gamma) (decision D2) adds a hidden binary confounder U ~ Bernoulli(0.5),
independent of the covariates, that raises the odds of chemotherapy by exp(gamma)
and every hazard by exp(gamma). The assignment intercept s(x) and the hazard
scale c(x, a) are solved by bisection so that what the data can see is unchanged:
the usual-care propensity e(x) and the RMST24 of the patients who received each
arm. The truth under an intervention averages over U's marginal, not its
conditional distribution given the arm, and that difference is the bias an agent
fitted to observed data cannot see. gamma = 0 is msk1-v2 exactly.

The exact value of a policy is the mean over the real covariate rows of the
RMST24 fraction under the action it chooses: exact for these worlds because their
population is the empirical distribution of those rows.

What these worlds are not. Their truth is a fitted model of confounded
observational data, plus in MSK1-U an invented confounder of a chosen strength.
They test the agent's machinery, not what chemotherapy does.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import random

from real_data import agent as ag
from real_data import survival as sv

CUTS = (0.0, 3.0, 6.0, 12.0, 18.0, 24.0)
MAIN_PENALTY = 2.0
INTERACTION_GRID = (2.0, 8.0, 32.0, 128.0, 512.0, 1e6)
VERSION = "msk1-v2"


def full_columns(r):
    return ag.features("full", r, tempo=False)


def _hazard_row(r, a, j, pieces, columns=None):
    phi = (columns or full_columns)(r)[1:]  # the baseline dummies carry the intercept
    base = [float(j == k) for k in range(pieces)]
    own = base + phi
    return own + [v if a else 0.0 for v in own]


def _penalties(pieces, width, interaction, main=MAIN_PENALTY):
    """Baselines of both arms unpenalized (shrinking the treated baseline would shrink the arm effect);
    main effects MAIN_PENALTY; covariate-by-arm interactions `interaction`."""
    return ([False] * pieces + [main] * (width - pieces)
            + [False] * pieces + [interaction] * (width - pieces))


def _pieces(rows, columns=None):
    pieces = len(CUTS) - 1
    out = []
    for r in rows:
        time = min(r["time"], CUTS[-1])
        event = r["event"] if r["time"] <= CUTS[-1] else 0
        out.append([(_hazard_row(r, r["a"], j, pieces, columns), e, d) for j, e, d in sv.split(time, event, CUTS)])
    return out


def _fit(split_rows, interaction, main=MAIN_PENALTY):
    x = [p[0] for rows in split_rows for p in rows]
    e = [p[1] for rows in split_rows for p in rows]
    d = [p[2] for rows in split_rows for p in rows]
    width = len(x[0]) // 2
    return sv.fit_poisson(x, e, d, _penalties(len(CUTS) - 1, width, interaction, main), 0.0)


def choose_interaction(rows, grid=INTERACTION_GRID, columns=None):
    """5-fold held-out deviance per patient for each penalty; one-SE rule towards the larger penalty."""
    split_rows = _pieces(rows, columns)
    folds = [ag.fold_of(r["key"]) for r in rows]
    table = {}
    for penalty in grid:
        per_patient = [0.0] * len(rows)
        for f in range(ag.FOLDS):
            beta = _fit([s for s, g in zip(split_rows, folds) if g != f], penalty)
            for i, (s, g) in enumerate(zip(split_rows, folds)):
                if g == f and s:
                    per_patient[i] = sv.poisson_deviance(beta, [p[0] for p in s], [p[1] for p in s],
                                                         [p[2] for p in s])
        mean, se = ag.mean_se(per_patient)
        table[penalty] = (mean, se)
    best = min(grid, key=lambda p: table[p][0])
    limit = table[best][0] + table[best][1]
    chosen = max(p for p in grid if table[p][0] <= limit)
    return chosen, {str(p): dict(mean_deviance=round(m, 5), se=round(s, 5)) for p, (m, s) in table.items()}


@dataclass(frozen=True)
class World:
    rows: list = field(hash=False)
    propensity_beta: tuple
    hazard_beta: tuple
    censoring: dict = field(hash=False)  # arm -> reverse-KM steps
    interaction_penalty: float = 0.0
    label: str = VERSION
    cuts: tuple = CUTS
    columns: object = field(default=None, hash=False, compare=False)  # None: the 17 primary features

    @property
    def pieces(self):
        return len(self.cuts) - 1

    def hazards(self, r, a):
        out = []
        for j in range(self.pieces):
            x = _hazard_row(r, a, j, self.pieces, self.columns)
            out.append(math.exp(sum(b * v for b, v in zip(self.hazard_beta, x) if v)))
        return out

    def observed_rmst(self, r, a):
        """RMST24 fraction among patients like r who received a (equal to the truth in this world)."""
        return sv.piecewise_rmst(self.hazards(r, a), self.cuts, ag.TAU) / ag.TAU

    def truth(self, r, a):
        """Exact RMST24 fraction for this patient under action a."""
        return self.observed_rmst(r, a)

    def ps(self, r):
        columns = (self.columns or full_columns)(r)  # never the agent-only tempo columns
        return _logistic(sum(b * v for b, v in zip(self.propensity_beta, columns)))

    def usual_care(self, r):
        """Expected outcome of a patient like r under the usual-care clinician."""
        e = self.ps(r)
        return e * self.truth(r, 1) + (1 - e) * self.truth(r, 0)

    def value(self, policy):
        return sum(self.truth(r, policy(r)) for r in self.rows) / len(self.rows)

    def usual_care_value(self):
        return sum(self.usual_care(r) for r in self.rows) / len(self.rows)

    def _censor(self, a, rng):
        c = sv.draw_from_steps(self.censoring[a], 1.0 - rng.random())
        return math.inf if c is None else c

    def _assign_and_draw(self, base, rng, policy):
        a = policy(base) if policy else int(rng.random() < self.ps(base))
        return a, sv.piecewise_draw(self.hazards(base, a), self.cuts, 1.0 - rng.random())

    def draw(self, n, seed, policy=None):
        """A cohort of n patient agents under usual care (or `policy`), with censored survival."""
        rng = random.Random(seed)
        out = []
        for i in range(n):
            base = self.rows[rng.randrange(len(self.rows))]
            a, t = self._assign_and_draw(base, rng, policy)
            c = self._censor(a, rng)
            out.append(dict(base, key="msk1-{}-{:05d}".format(seed, i), a=a, time=max(min(t, c), 1e-3),
                            event=int(t <= c)))
        return out


def _bisect(f, lo, hi, iterations=80):
    """Root of an increasing f on [lo, hi]."""
    for _ in range(iterations):
        mid = (lo + hi) / 2.0
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def _logistic(v):
    return 1.0 / (1.0 + math.exp(-v))


@dataclass(frozen=True)
class ConfoundedWorld(World):
    """MSK1-U(gamma): msk1-v2 plus a hidden binary confounder; see the module docstring."""
    gamma: float = 0.0
    cache: dict = field(hash=False, default=None, compare=False)

    def _solve(self, r):
        key = r["key"]
        if key in self.cache:
            return self.cache[key]
        g = self.gamma
        e = self.ps(r)
        s = _bisect(lambda v: 0.5 * _logistic(v) + 0.5 * _logistic(v + g) - e, -40.0, 40.0)
        p1 = {1: 0.5 * _logistic(s + g) / e, 0: 0.5 * (1 - _logistic(s + g)) / (1 - e)}  # P(U=1 | x, a)
        scale = {}
        for a in (0, 1):
            h = World.hazards(self, r, a)
            target = World.observed_rmst(self, r, a)

            def gap(log_c, h=h, a=a, target=target):
                c = math.exp(log_c)
                mix = ((1 - p1[a]) * sv.piecewise_rmst([c * v for v in h], self.cuts, ag.TAU)
                       + p1[a] * sv.piecewise_rmst([c * math.exp(g) * v for v in h], self.cuts, ag.TAU)) / ag.TAU
                return target - mix  # increasing in log c
            scale[a] = math.exp(_bisect(gap, -20.0, 20.0))
        self.cache[key] = (s, scale)
        return s, scale

    def u_hazards(self, r, a, u):
        _, scale = self._solve(r)
        factor = scale[a] * (math.exp(self.gamma) if u else 1.0)
        return [factor * v for v in World.hazards(self, r, a)]

    def truth(self, r, a):
        return 0.5 * sum(sv.piecewise_rmst(self.u_hazards(r, a, u), self.cuts, ag.TAU) for u in (0, 1)) / ag.TAU

    def usual_care(self, r):
        s, _ = self._solve(r)
        total = 0.0
        for u in (0, 1):
            e = _logistic(s + self.gamma * u)
            for a in (0, 1):
                total += 0.5 * (e if a else 1 - e) * sv.piecewise_rmst(self.u_hazards(r, a, u), self.cuts, ag.TAU)
        return total / ag.TAU

    def _assign_and_draw(self, base, rng, policy):
        u = int(rng.random() < 0.5)
        s, _ = self._solve(base)
        a = policy(base) if policy else int(rng.random() < _logistic(s + self.gamma * u))
        return a, sv.piecewise_draw(self.u_hazards(base, a, u), self.cuts, 1.0 - rng.random())


def fit_world(rows, interaction=None, columns=None, version=VERSION, main=MAIN_PENALTY):
    """msk1-v2 with the cross-validated interaction penalty, or a fixed one; `columns` (a picklable
    function whose first entry is the intercept) replaces the 17 primary features in both the hazard
    model and the usual-care propensity. Returns (world, deviance table)."""
    table = None
    if interaction is None:
        interaction, table = choose_interaction(rows, columns=columns)
    beta = _fit(_pieces(rows, columns), interaction, main)
    censoring = {a: sv.reverse_km([r["time"] for r in rows if r["a"] == a], [r["event"] for r in rows if r["a"] == a])
                 for a in (0, 1)}
    label = version if table is not None else "{} interaction penalty {:g}".format(version, interaction)
    if columns is None:
        propensity = ag.fit_propensity(rows)
    else:
        propensity = ag.fit_logistic([columns(r) for r in rows], [r["a"] for r in rows], ag.PROPENSITY_PENALTY)
    world = World([dict(r) for r in rows], tuple(propensity), tuple(beta), censoring, interaction, label,
                  columns=columns)
    return world, table


def confounded(world, gamma):
    prefix = "MSK1" if world.columns is None else world.label.split(" ")[0]  # e.g. msk1-v3-U(1)
    return ConfoundedWorld(world.rows, world.propensity_beta, world.hazard_beta, world.censoring,
                           world.interaction_penalty, "{}-U({:g})".format(prefix, gamma), world.cuts,
                           columns=world.columns, gamma=gamma, cache={})
