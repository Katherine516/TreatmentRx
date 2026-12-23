"""The one-decision TreatmentRx research agent for real records (protocol Section 5).

The structure is `agent_loop`'s, cut to one decision: four learners of the form
`Q(h, a) = phi(h).b0 + a phi(h).b1`, ridge penalties chosen by 5-fold squared
error, and Q_w = sum_j w_j Q_j on the step-1/4 simplex chosen by cross-fitted
doubly robust value of the greedy policy. Layer 3 is TreatmentRx's
`DecisionLayer.assess_contrasts`, unchanged.

What differs from the simulation, and why it matters. The clinician's
propensities are unknown, so they are estimated (ridge logistic, cross-fitted,
truncated to [0.05, 0.95]); doubly robust values then rest on that model or the
outcome model being right. The outcome is a jackknife pseudo-observation of the
24-month RMST fraction, so each learner estimates E[RMST24 | h, a] only under
independent censoring. Contrast standard errors are HC0 sandwiches that treat the
pseudo-values as independent and the penalty as fixed; they are labelled so
TreatmentRx's inflation guard applies.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product
import math
from types import SimpleNamespace

from patient_agents.learners import choose_penalty, moments, ridge_solve
from treatmentrx.contracts import RegimeEstimate
from treatmentrx.decision import DecisionLayer
from treatmentrx.domain import CareGoal, RegimeType, Uncertainty
from treatmentrx.estimation.inference import DEFAULT_ALPHA, ContrastTest, simultaneous_alpha
from treatmentrx.estimation.linalg import inverse, solve

ARMS = ("endocrine-based", "chemotherapy")  # a = 0, a = 1
LEARNERS = ("core", "history", "full", "tabular")
NUISANCE = "history"
SHRINK = 10.0
WEIGHT_STEPS = 4
FOLDS = 5
CLIP = 0.05
PROPENSITY_PENALTY = 1.0
TAU = 24.0
CA_CENTER = math.log(30.0)
MIN_SUPPORT = 10
CALIBRATION_LIMIT = 0.05
CAVEAT = ("Sandwich interval on a ridge stage fitted to jackknife RMST pseudo-values treated as independent; "
          "penalty held fixed; too narrow.")


def _tempo(r, on):
    """The seven disease-tempo columns (protocol Section 12), only for a row that carries them under `tempo`."""
    return [float(v) for v in r["tempo"]] if on and "tempo" in r else []


def features(kind, r, tempo=True):
    """The learner's columns; `tempo=False` gives the 17 primary features whatever the row carries, which
    is what the patient-agent worlds use, so their truth never depends on what the agent sees."""
    ca = r["log_ca153"]
    x = [1.0, float(r["ecog"] == "1"), float(r["ecog"] == "2+"), float(r["ecog"] == "missing"),
         float(r["visceral"]), 0.0 if ca is None else ca - CA_CENTER, float(ca is None)]
    if kind == "core":
        return x
    x += [r["cdk_months"] / 12.0, float(r["progression"]), float(r["prior_chemo"]),
          float(r["prior_endocrine"]), float(r["de_novo"])]
    if kind == "history":
        return x + _tempo(r, tempo)
    age = r["age"]
    return x + [float(r["liver"]), float(r["cns"]), float(r["outside"] == "yes"),
                float(r["outside"] == "unknown"), 0.0 if age is None else (age - 60.0) / 10.0] + _tempo(r, tempo)


def cell(r):
    return r["ecog"], r["visceral"], int(r["cdk_months"] > 12.0)


def design(phi, treated):
    return phi + [v if treated else 0.0 for v in phi]


@dataclass(frozen=True)
class RidgeLearner:
    kind: str
    beta: tuple
    penalty: float
    covariance: list = field(hash=False, compare=False, default=None)

    def q(self, r, a):
        return sum(b * v for b, v in zip(self.beta, design(features(self.kind, r), a)))

    def contrast(self, r):
        phi = features(self.kind, r)
        p = len(phi)
        difference = sum(b * v for b, v in zip(self.beta[p:], phi))
        if self.covariance is None:
            return difference, None
        g = [0.0] * p + phi
        var = sum(g[j] * sum(self.covariance[j][k] * g[k] for k in range(2 * p)) for j in range(2 * p))
        return difference, math.sqrt(max(var, 0.0))


def fit_ridge(kind, rows, y, keys, penalty=None, covariance=True):
    x = [design(features(kind, r), r["a"]) for r in rows]
    if penalty is None:
        penalty = choose_penalty(x, y, keys)
    gram, rhs = moments(x, y)
    beta = ridge_solve(gram, rhs, penalty)
    cov = None
    if covariance:
        p = len(rhs)
        unpenalized = (0, p // 2)
        a = [[g + (penalty if j == k and j not in unpenalized else 0.0) for k, g in enumerate(row)]
             for j, row in enumerate(gram)]
        a_inv = inverse(a)
        meat = [[0.0] * p for _ in range(p)]
        for xi, yi in zip(x, y):
            e2 = (yi - sum(b * v for b, v in zip(beta, xi))) ** 2
            for j in range(p):
                if xi[j]:
                    for k in range(p):
                        if xi[k]:
                            meat[j][k] += e2 * xi[j] * xi[k]
        left = [[sum(a_inv[i][m] * meat[m][j] for m in range(p)) for j in range(p)] for i in range(p)]
        cov = [[sum(left[i][m] * a_inv[m][j] for m in range(p)) for j in range(p)] for i in range(p)]
    return RidgeLearner(kind, tuple(beta), penalty, cov)


@dataclass(frozen=True)
class TabularLearner:
    """Cell-by-arm means shrunk towards the core fit with a prior weight of SHRINK records."""
    base: RidgeLearner
    cells: dict = field(hash=False)

    kind = "tabular"

    def q(self, r, a):
        n, total, _ = self.cells.get((cell(r), a), (0, 0.0, 0.0))
        return (total + SHRINK * self.base.q(r, a)) / (n + SHRINK)

    def contrast(self, r):
        difference = self.q(r, 1) - self.q(r, 0)
        # Approximate: the cell means and the core fit share data, and their covariance is
        # ignored; a cell with one record contributes no residual variance of its own.
        var = 0.0
        prior = 0.0
        for a in (0, 1):
            n, total, square = self.cells.get((cell(r), a), (0, 0.0, 0.0))
            resid = square / n - (total / n) ** 2 if n > 1 else 0.0
            var += (n / (n + SHRINK)) ** 2 * resid / max(n, 1)
            prior = max(prior, SHRINK / (n + SHRINK))
        _, base_se = self.base.contrast(r)
        var += prior ** 2 * (base_se or 0.0) ** 2
        return difference, math.sqrt(var)


def fit_tabular(rows, y, keys, base=None, covariance=True):
    base = base or fit_ridge("core", rows, y, keys, covariance=covariance)
    cells = {}
    for r, v in zip(rows, y):
        n, total, square = cells.get((cell(r), r["a"]), (0, 0.0, 0.0))
        cells[(cell(r), r["a"])] = (n + 1, total + v, square + v * v)
    return TabularLearner(base, cells)


def fit_library(rows, y, keys, names=LEARNERS, covariance=True):
    library = {}
    for name in names:
        if name == "tabular":
            library[name] = fit_tabular(rows, y, keys, library.get("core"), covariance)
        else:
            library[name] = fit_ridge(name, rows, y, keys, covariance=covariance)
    return library


@dataclass(frozen=True)
class Combination:
    learners: dict = field(hash=False)
    weights: tuple

    @property
    def name(self):
        return "combination " + " ".join("{}={:g}".format(n, w) for n, w in self.weights if w)

    def q(self, r, a):
        return sum(w * self.learners[n].q(r, a) for n, w in self.weights if w)

    def contrast(self, r):
        parts = [(w, self.learners[n].contrast(r)) for n, w in self.weights if w]
        return sum(w * c for w, (c, _) in parts), sum(w * (s or 0.0) for w, (_, s) in parts)


def greedy(model, r):
    """1 = chemotherapy only when its Q is strictly higher; ties go to endocrine-based."""
    return int(model.q(r, 1) > model.q(r, 0))


def weight_grid(names=LEARNERS, steps=WEIGHT_STEPS):
    return [tuple((n, c / steps) for n, c in zip(names, counts))
            for counts in product(range(steps + 1), repeat=len(names)) if sum(counts) == steps]


# Propensity -----------------------------------------------------------------------

# Columns of features("full", r), grouped as the bias allowance drops them (index 0 is the intercept).
GROUPS = {"ECOG": (1, 2, 3), "visceral": (4,), "CA15-3": (5, 6), "CDK4/6 length": (7,), "progression": (8,),
          "prior therapy": (9, 10), "de novo": (11,), "liver+CNS": (12, 13), "outside treatment": (14, 15),
          "age": (16,)}
# The tempo columns follow the 17 primary features (indices 17-23) when a row carries them.
TEMPO_GROUPS = {"P1 CEA": (17, 18), "P2 CA15-3 rise": (19, 20), "P3 new distant site": (21,),
                "P4 new visceral site": (22,), "P5 recent radiation": (23,)}
NUISANCE_PENALTY = 10.0
POSITIVITY = (0.10, 0.90)
ESS_MIN = 0.50
SMD_MAX = 0.10
CLIPPED_MAX = 0.05
GAMMAS = (0.5, 1.0, 2.0)
SELECTORS = ("argmax", "uniform", "rule")
UNIFORM = tuple((n, 1.0 / len(LEARNERS)) for n in LEARNERS)


def fit_logistic(x, a, penalty=PROPENSITY_PENALTY, iterations=50):
    """Ridge logistic regression, intercept (column 0) unpenalized, by Newton steps."""
    p = len(x[0])
    beta = [0.0] * p
    for _ in range(iterations):
        grad = [0.0] * p
        hess = [[0.0] * p for _ in range(p)]
        for xi, ai in zip(x, a):
            eta = sum(b * v for b, v in zip(beta, xi))
            mu = 1.0 / (1.0 + math.exp(-eta))
            w = mu * (1.0 - mu)
            nz = [(j, v) for j, v in enumerate(xi) if v]
            for j, v in nz:
                grad[j] += (ai - mu) * v
                row = hess[j]
                for k, u in nz:
                    row[k] += w * v * u
        for j in range(1, p):
            grad[j] -= penalty * beta[j]
            hess[j][j] += penalty
        step = solve(hess, grad)
        beta = [b + s for b, s in zip(beta, step)]
        if max(abs(s) for s in step) < 1e-10:
            break
    return tuple(beta)


def fit_propensity(rows, penalty=PROPENSITY_PENALTY):
    """Ridge logistic regression of chemotherapy on the full feature set."""
    return fit_logistic([features("full", r) for r in rows], [r["a"] for r in rows], penalty)


def raw_propensity(beta, r):
    eta = sum(b * v for b, v in zip(beta, features("full", r)))
    return 1.0 / (1.0 + math.exp(-eta))


def propensity(beta, r, clip=CLIP):
    return min(max(raw_propensity(beta, r), clip), 1.0 - clip)


# Cross-fitted selection -------------------------------------------------------------

def fold_of(key):
    return sum(map(ord, key)) % FOLDS


def cross_validate(rows, y, names=LEARNERS, steps=WEIGHT_STEPS):
    """Cross-fitted doubly robust contributions of every grid weight (one per patient, in a common
    order), held-out calibration pairs and cross-fitted propensities."""
    grid = weight_grid(names, steps)
    contributions = {w: [] for w in grid}
    calibration = []
    held_ps = {}
    keys = [r["key"] for r in rows]
    for f in range(FOLDS):
        train = [i for i, k in enumerate(keys) if fold_of(k) != f]
        held = [i for i, k in enumerate(keys) if fold_of(k) == f]
        if not train or not held:
            continue
        tr = [rows[i] for i in train]
        ty = [y[i] for i in train]
        library = fit_library(tr, ty, [keys[i] for i in train], names, covariance=False)
        ps_beta = fit_propensity(tr)
        nuisance = library[NUISANCE]
        for i in held:
            r = rows[i]
            e = propensity(ps_beta, r)
            held_ps[r["key"]] = e
            q = {n: (library[n].q(r, 0), library[n].q(r, 1)) for n in names}
            m = (nuisance.q(r, 0), nuisance.q(r, 1))
            p_obs = e if r["a"] else 1.0 - e
            for w in grid:
                q0 = sum(wt * q[n][0] for n, wt in w if wt)
                q1 = sum(wt * q[n][1] for n, wt in w if wt)
                act = int(q1 > q0)
                contributions[w].append(m[act] + (r["a"] == act) / p_obs * (y[i] - m[r["a"]]))
            calibration.append(({n: q[n][r["a"]] for n in names}, y[i]))
    return contributions, calibration, held_ps


def mean_se(v):
    n = len(v)
    mean = sum(v) / n
    return mean, math.sqrt(max(sum((x - mean) ** 2 for x in v) / (n - 1), 0.0) / n)


def select(contributions, names=LEARNERS, steps=WEIGHT_STEPS):
    """The three selectors of decision D4.

    argmax   the v1 rule: the grid weight with the largest cross-validated value
    uniform  equal weights, fixed in advance
    rule     uniform, unless the argmax beats it by more than one paired standard error
    """
    grid = weight_grid(names, steps)
    means = {w: sum(v) / len(v) for w, v in contributions.items()}
    best = max(grid, key=lambda w: (means[w], -grid.index(w)))
    uniform = tuple((n, 1.0 / len(names)) for n in names)
    if steps % len(names):
        raise ValueError("the uniform weight must be on the grid")
    diff, se = mean_se([a - b for a, b in zip(contributions[best], contributions[uniform])])
    return dict(argmax=best, uniform=uniform, rule=best if diff > se else uniform)


def calibration_error(pairs, bins=10):
    """Expected calibration error of predictions against (pseudo-)outcomes, equal-count bins."""
    pairs = sorted(pairs)
    n = len(pairs)
    error = 0.0
    for b in range(bins):
        chunk = pairs[b * n // bins:(b + 1) * n // bins]
        if chunk:
            error += len(chunk) / n * abs(sum(p for p, _ in chunk) / len(chunk) - sum(t for _, t in chunk) / len(chunk))
    return error


# Causal diagnostics (decision D1) ------------------------------------------------------

def _columns(r, drop):
    return [v for j, v in enumerate(features("full", r)) if j not in drop]


def aipw_contrast(rows, y, drop=(), penalty=NUISANCE_PENALTY, clip=CLIP, columns=None):
    """Cross-fitted AIPW estimate of E[Y(1) - Y(0)] with ridge outcome and propensity nuisances on the
    full features minus `drop` (or on `columns(r)`, whose first entry must be the intercept); the same
    folds and clip as the selection. Returns (estimate, se)."""
    if columns is None:
        columns = lambda r: _columns(r, drop)  # noqa: E731
    keys = [r["key"] for r in rows]
    scores = []
    for f in range(FOLDS):
        train = [i for i, k in enumerate(keys) if fold_of(k) != f]
        held = [i for i, k in enumerate(keys) if fold_of(k) == f]
        if not train or not held:
            continue
        x = [columns(rows[i]) for i in train]
        gram, rhs = moments([design(xi, rows[i]["a"]) for xi, i in zip(x, train)], [y[i] for i in train])
        beta = ridge_solve(gram, rhs, penalty)
        ps = fit_logistic(x, [rows[i]["a"] for i in train], penalty)
        for i in held:
            xi = columns(rows[i])
            m0 = sum(b * v for b, v in zip(beta, design(xi, 0)))
            m1 = sum(b * v for b, v in zip(beta, design(xi, 1)))
            e = min(max(1.0 / (1.0 + math.exp(-sum(b * v for b, v in zip(ps, xi)))), clip), 1.0 - clip)
            a = rows[i]["a"]
            scores.append(m1 - m0 + a * (y[i] - m1) / e - (1 - a) * (y[i] - m0) / (1 - e))
    return mean_se(scores)


def balance(rows, ps):
    """Largest absolute IPW-weighted standardized mean difference over the full features."""
    worst = 0.0
    x = [features("full", r) for r in rows]
    for j in range(1, len(x[0])):
        col = [xi[j] for xi in x]
        by = {a: [(c, r) for c, r in zip(col, rows) if r["a"] == a] for a in (0, 1)}
        raw = []
        for a in (0, 1):
            vals = [c for c, _ in by[a]]
            mean = sum(vals) / len(vals)
            raw.append(sum((v - mean) ** 2 for v in vals) / max(len(vals) - 1, 1))
        sd = math.sqrt((raw[0] + raw[1]) / 2.0)
        if sd <= 0:
            continue
        weighted = []
        for a in (0, 1):
            w = [(1.0 / ps[r["key"]] if a else 1.0 / (1.0 - ps[r["key"]])) for _, r in by[a]]
            weighted.append(sum(wi * c for wi, (c, _) in zip(w, by[a])) / sum(w))
        worst = max(worst, abs(weighted[1] - weighted[0]) / sd)
    return worst


def causal_diagnostics(rows, y, held_ps):
    """The cohort-level gate and the leave-one-group-out part of the bias allowance."""
    n = {a: sum(1 for r in rows if r["a"] == a) for a in (0, 1)}
    ess = {}
    for a in (0, 1):
        w = [1.0 / held_ps[r["key"]] if a else 1.0 / (1.0 - held_ps[r["key"]]) for r in rows if r["a"] == a]
        ess[ARMS[a]] = sum(w) ** 2 / sum(v * v for v in w) / n[a]
    clipped = sum(1 for e in held_ps.values() if e <= CLIP or e >= 1 - CLIP) / len(held_ps)
    smd = balance(rows, held_ps)
    full, full_se = aipw_contrast(rows, y)
    groups = dict(GROUPS, **(TEMPO_GROUPS if "tempo" in rows[0] else {}))
    loo = {g: abs(aipw_contrast(rows, y, drop)[0] - full) for g, drop in groups.items()}
    passed = min(ess.values()) >= ESS_MIN and smd <= SMD_MAX and clipped <= CLIPPED_MAX
    return dict(passed=passed, ess_ratio=ess, max_weighted_smd=smd, clipped_share=clipped,
                aipw=full, aipw_se=full_se, loo=loo, b_loo=max(loo.values()))


@dataclass(frozen=True)
class AgentFit:
    library: dict = field(hash=False)
    combination: Combination
    cv_values: dict = field(hash=False)
    cv_ses: dict = field(hash=False)
    calibration: dict = field(hash=False)
    propensities: dict = field(hash=False)
    support: dict = field(hash=False)
    selections: dict = field(hash=False, default=None)
    propensity_beta: tuple = ()
    diagnostics: dict = field(hash=False, default=None)

    def single(self, name):
        return Combination(self.library, tuple((n, float(n == name)) for n in LEARNERS))

    def selected(self, selector):
        return Combination(self.library, self.selections[selector])

    def single_learner_cv(self):
        vertices = [w for w in self.cv_values if max(v for _, v in w) == 1.0]
        best = max(vertices, key=lambda w: (self.cv_values[w], -vertices.index(w)))
        return Combination(self.library, best)

    def allowance(self, model, rows):
        """B = max(B_loo, B_cal) for `model`: B_cal is the gap between the model's mean contrast over the
        cohort and the cross-fitted AIPW contrast."""
        if not self.diagnostics:
            return 0.0
        mean = sum(model.contrast(r)[0] for r in rows) / len(rows)
        return max(self.diagnostics["b_loo"], abs(mean - self.diagnostics["aipw"]))


def fit_agent(rows, y, names=LEARNERS, steps=WEIGHT_STEPS, selector="rule", diagnostics=True):
    keys = [r["key"] for r in rows]
    contributions, pairs, held_ps = cross_validate(rows, y, names, steps)
    means, ses = {}, {}
    for w, v in contributions.items():
        means[w], ses[w] = mean_se(v)
    selections = select(contributions, names, steps)
    library = fit_library(rows, y, keys, names)
    calibration = {n: calibration_error([(p[n], t) for p, t in pairs]) for n in names}
    support = {}
    for r in rows:
        support[cell(r)] = support.get(cell(r), 0) + 1
    diag = causal_diagnostics(rows, y, held_ps) if diagnostics else None
    return AgentFit(library, Combination(library, selections[selector]), means, ses, calibration, held_ps,
                    support, selections, fit_propensity(rows), diag)


def nested_value(rows, y, selector="rule"):
    """Cross-fitted value of the whole procedure: selection inside four folds, scored on the fifth with
    nuisances fitted on those four folds. Returns (mean, se, per-patient contributions in row order)."""
    keys = [r["key"] for r in rows]
    scores = [None] * len(rows)
    for f in range(FOLDS):
        train = [i for i, k in enumerate(keys) if fold_of(k) != f]
        held = [i for i, k in enumerate(keys) if fold_of(k) == f]
        tr = [rows[i] for i in train]
        ty = [y[i] for i in train]
        contributions, _, _ = cross_validate(tr, ty)
        weights = select(contributions)[selector]
        library = fit_library(tr, ty, [keys[i] for i in train], covariance=False)
        model = Combination(library, weights)
        ps_beta = fit_propensity(tr)
        nuisance = library[NUISANCE]
        for i in held:
            r = rows[i]
            e = propensity(ps_beta, r)
            act = greedy(model, r)
            m = (nuisance.q(r, 0), nuisance.q(r, 1))
            p_obs = e if r["a"] else 1.0 - e
            scores[i] = m[act] + (r["a"] == act) / p_obs * (y[i] - m[r["a"]])
    mean, se = mean_se(scores)
    return mean, se, scores


class RealDataAgent:
    """Layers 2-5 for one decision; Layer 3 is TreatmentRx's DecisionLayer, unchanged.

    With `causal_gate=True` (the default since results-v2) the gate acts only through Layer 3's inputs:
    a failed cohort check sets `diagnostics_passed=False` (BLOCKED for everyone); a propensity outside
    POSITIVITY sets `ood=1.0` (REVIEW); and the leader's interval is moved towards the comparator by
    the bias allowance gamma * B, so a recommendation needs its lower bound, after the allowance, above
    the care-goal bar. `causal_gate=False` reproduces the v1 agent.
    """

    def __init__(self, fit, care_goal=CareGoal.INDUCTION, min_support=MIN_SUPPORT, model=None,
                 causal_gate=True, gamma=1.0, rows=None):
        self.fit = fit
        self.model = model or fit.combination
        self.care_goal = care_goal
        self.min_support = min_support
        self.decision_layer = DecisionLayer()
        used = [n for n, w in self.model.weights if w]
        self.calibrated = max(fit.calibration[n] for n in used) <= CALIBRATION_LIMIT
        self.causal_gate = causal_gate and fit.diagnostics is not None
        self.bias = gamma * fit.allowance(self.model, rows) if self.causal_gate and rows else 0.0
        if self.causal_gate and not rows:
            raise ValueError("the bias allowance needs the training rows")

    def decide(self, r):
        model = self.model
        leader = greedy(model, r)
        q = {ARMS[a]: model.q(r, a) for a in (0, 1)}
        alpha = simultaneous_alpha(len(ARMS), DEFAULT_ALPHA)
        difference, se = model.contrast(r)
        z = _z(alpha)
        sign = 1.0 if leader else -1.0
        low, high = difference - z * se, difference + z * se
        lower, upper = (low, high) if sign > 0 else (-high, -low)
        bias = self.bias
        other = ARMS[1 - leader]
        contrasts = {other: ContrastTest(arm=ARMS[leader], comparator=other, difference=sign * difference - bias,
                                         standard_error=se, lower=lower - bias, upper=upper - bias, alpha=alpha,
                                         caveat=CAVEAT, conservative=False)}
        support = self.fit.support.get(cell(r), 0)
        ood = support < self.min_support
        flags = ["support {} at this cell".format(support)]
        passed = True
        if self.causal_gate:
            e = raw_propensity(self.fit.propensity_beta, r)
            if not POSITIVITY[0] <= e <= POSITIVITY[1]:
                ood = True
                flags.append("propensity {:.3f} outside {}".format(e, POSITIVITY))
            passed = self.fit.diagnostics["passed"]
        uncertainty = Uncertainty(aleatoric=0.0, epistemic=se, model=0.0, ood=1.0 if ood else 0.0,
                                  calibrated=self.calibrated, flags=flags)
        selected = RegimeEstimate(estimator=model.name, regime_type=RegimeType.DTR,
                                  recommended_arm=ARMS[leader], q_values=q,
                                  policy_value=self.fit.cv_values.get(model.weights, 0.0),
                                  confidence_band=(min(q.values()), max(q.values())))
        state = SimpleNamespace(care_goal=self.care_goal, diagnostics_passed=passed)
        _, candidates, contrast, status, rationale = self.decision_layer.assess_contrasts(
            state, selected, uncertainty, contrasts, expected_comparators=1)
        status = status.value
        return dict(status=status, top=leader, action=leader if status == "recommend" else None,
                    difference=difference, se=se, lower=lower, robust_lower=lower - bias,
                    bias_allowance=bias, candidates=list(candidates), rationale=rationale)


def _z(alpha):
    from statistics import NormalDist
    return NormalDist().inv_cdf(1.0 - alpha / 2.0)
