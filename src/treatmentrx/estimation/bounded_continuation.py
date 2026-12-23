"""Research regressions for a fixed continuation and a bounded terminal outcome.

Two-sided censored-normal EM fits observed endpoint masses and interior density.
The latent mean and noise SD are estimated, never supplied by a simulator.
Backward regressions repeat nuisance fitting and pseudo-outcome construction in
each patient bootstrap. They can still misspecify the continuation surface.
"""
from __future__ import annotations

from dataclasses import replace
import math

from treatmentrx.arms import REFERENCE_ARM, TREATMENT_ARMS
from treatmentrx.estimation import linalg
from treatmentrx.estimation.basis import treatment_free_basis, blip_basis
from treatmentrx.estimation.censoring import CensoringModel
from treatmentrx.score_target import legacy_score_target


def bounded_normal_mean(mu, sd):
    """Integrate endpoint masses and the interior first moment independently.

    Uses erfc for stable tail probabilities. The reference implementation is
    separately checked against random draws; fitting has no reference imports.
    """
    if not math.isfinite(mu) or not math.isfinite(sd) or sd <= 0:
        raise ValueError("A finite latent mean and positive SD are required")
    a, b = -mu / sd, (1.0 - mu) / sd
    cdf = lambda z: 0.5 * math.erfc(-z / math.sqrt(2.0))
    pdf = lambda z: math.exp(-z * z / 2.0) / math.sqrt(2.0 * math.pi)
    return mu * (cdf(b) - cdf(a)) + sd * (pdf(a) - pdf(b)) + cdf(-b)


def _left_moments(mu, sd, bound):
    z = (bound - mu) / sd
    if z < -8:
        t = -z
        ratio = t + 1 / t - 2 / t**3 + 10 / t**5
    else:
        ratio = math.exp(-z*z/2) / math.sqrt(2*math.pi) / (0.5 * math.erfc(-z/math.sqrt(2)))
    expected = mu - sd * ratio
    variance = max(sd * sd * (1 - z * ratio - ratio * ratio), 0.0)
    return expected, expected * expected + variance


def latent_moments(y, mu, sd):
    if y == 0:
        return _left_moments(mu, sd, 0.0)
    if y == 1:
        first, second = _left_moments(-mu, sd, -1.0)
        return -first, second
    return y, y * y


def _log_cdf_mills(z):
    """Stable log Phi and inverse Mills ratio, including far censored tails."""
    if z < -8:
        t, tail = -z, 0.
        for k in range(60, 0, -1):
            tail = k / (t + tail)
        ratio = t + tail
        return -.5*z*z-.5*math.log(2*math.pi)-math.log(ratio), ratio
    probability = .5*math.erfc(-z/math.sqrt(2))
    return math.log(probability), math.exp(-.5*z*z)/math.sqrt(2*math.pi)/probability


def _bounded_objective(parameters, design, outcomes, weights, ridge, derivatives=True):
    """Convex negative observed likelihood in theta=beta/sd, precision=1/sd.

    The explicit penalty is ridge*||theta||^2/2. This is a regularized
    estimator, not evidence that a separated latent coefficient is identified.
    """
    theta, precision = parameters[:-1], parameters[-1]
    if precision <= 0:
        return (float("inf"), None, None)
    width = len(parameters)
    value = .5*ridge*sum(b*b for b in theta)
    gradient = [ridge*b for b in theta]+[0.]
    hessian = [[0.]*width for _ in range(width)]
    for i in range(width-1):
        hessian[i][i] = ridge
    for x, y, w in zip(design, outcomes, weights):
        linear = linalg.dot(x, theta)
        if y in (0, 1):
            vector = [-v for v in x]+[0.] if y == 0 else list(x)+[-1.]
            z = -linear if y == 0 else linear-precision
            logcdf, mills = _log_cdf_mills(z)
            value -= w*logcdf
            slope, curvature = -w*mills, w*mills*(mills+z)
        else:
            vector = [-v for v in x]+[y]
            residual = precision*y-linear
            value += w*(.5*residual*residual-math.log(precision)+.5*math.log(2*math.pi))
            slope, curvature = w*residual, w
            gradient[-1] -= w/precision
            hessian[-1][-1] += w/(precision*precision)
        if derivatives:
            active = [(i,v) for i,v in enumerate(vector) if v]
            for i, a in active:
                gradient[i] += slope*a
                for j, b in active:
                    hessian[i][j] += curvature*a*b
    return value, gradient, hessian


class BoundedNormalRegression:
    """Observed-data fit for Y = min(1, max(0, X beta + normal noise)).

    A small numerical ridge stabilises linear solves. This distributional
    assumption is explicit; bounded values alone do not justify it in real data.
    Exhausting the iteration budget is a failed fit, never a converged model.
    """

    def __init__(self, design, outcomes, weights=None, max_iterations=300, tolerance=1e-7,
                 solver="em", ridge=1e-6):
        weights = [1.0] * len(outcomes) if weights is None else list(weights)
        if (not design or len(design) != len(outcomes) or len(weights) != len(outcomes)
                or not design[0] or any(len(row) != len(design[0]) for row in design)
                or any(not math.isfinite(v) for row in design for v in row)
                or any(not math.isfinite(y) or not 0 <= y <= 1 for y in outcomes)
                or any(not math.isfinite(w) or w <= 0 for w in weights)
                or type(max_iterations) is not int or max_iterations < 1
                or not math.isfinite(tolerance) or tolerance <= 0
                or solver not in ("em", "newton") or not math.isfinite(ridge) or ridge <= 0):
            raise ValueError("Finite aligned bounded observations and positive weights are required")
        if sum(0 < y < 1 for y in outcomes) <= len(design[0]):
            raise ValueError("Insufficient interior observations to identify latent mean and noise")
        width = len(design[0])
        rows = [[(i, v) for i, v in enumerate(row) if v] for row in design]
        inverse = linalg.inverse(linalg.sparse_normal_matrix(rows, weights, width, ridge))
        solve = lambda y: linalg.solve_precomputed(inverse, rows, y, weights, width)
        beta = solve(outcomes)
        predicted = [linalg.dot(x, beta) for x in design]
        sd = max(math.sqrt(sum(w * (y-mu)**2 for w, y, mu in zip(weights, outcomes, predicted)) / sum(weights)), 1e-5)
        if solver == "newton":
            self._newton(design, outcomes, weights, beta, sd, max_iterations, tolerance, ridge)
            return
        for iteration in range(1, max_iterations + 1):
            moments = [latent_moments(y, mu, sd) for y, mu in zip(outcomes, predicted)]
            updated = solve([m[0] for m in moments])
            next_predicted = [linalg.dot(x, updated) for x in design]
            variance = sum(w * max(second - 2 * mu * first + mu * mu, 0.0)
                           for w, (first, second), mu in zip(weights, moments, next_predicted)) / sum(weights)
            next_sd = max(math.sqrt(variance), 1e-5)
            change = max(max(abs(a-b) for a, b in zip(beta, updated)), abs(sd-next_sd))
            beta, predicted, sd = updated, next_predicted, next_sd
            if change <= tolerance:
                self.beta, self.sd, self.iterations = tuple(beta), sd, iteration
                self.endpoint_count = sum(y in (0, 1) for y in outcomes)
                return
        raise ValueError("Censored-normal EM did not converge within the prespecified iteration budget")

    def _newton(self, design, outcomes, weights, beta, sd, max_iterations, tolerance, ridge):
        parameters = [b/sd for b in beta]+[1/sd]
        history = []
        for iteration in range(1, max_iterations+1):
            value, gradient, hessian = _bounded_objective(parameters, design, outcomes, weights, ridge)
            direction = linalg.solve(hessian, gradient)
            decrement = linalg.dot(gradient, direction)
            if not math.isfinite(decrement) or decrement < -1e-10:
                raise ValueError("Invalid bounded-likelihood Newton direction")
            history.append(value)
            # Newton decrement is invariant to linear reparameterization; unlike
            # an EM coefficient increment it measures remaining objective error.
            if max(decrement, 0.) <= tolerance*tolerance*(1+abs(value)):
                self.beta = tuple(b/parameters[-1] for b in parameters[:-1])
                self.sd, self.iterations = 1/parameters[-1], iteration
                self.endpoint_count = sum(y in (0, 1) for y in outcomes)
                self.diagnostics = {"solver":"damped_newton_observed_likelihood",
                    "ridge_on_standardized_mean":ridge,"objective":value,
                    "newton_decrement":max(decrement,0.),"objective_history":history}
                return
            step = 1.
            for _ in range(60):
                trial = [p-step*d for p,d in zip(parameters,direction)]
                candidate, _, _ = _bounded_objective(trial, design, outcomes, weights, ridge, False)
                if math.isfinite(candidate) and candidate <= value-1e-4*step*decrement+1e-12:
                    parameters = trial
                    break
                step *= .5
            else:
                raise ValueError("Bounded-likelihood line search failed")
        raise ValueError("Bounded-likelihood Newton fit did not converge within the prespecified iteration budget")

    def predict(self, row):
        if len(row) != len(self.beta):
            raise ValueError("Prediction design differs from the fitted model")
        return bounded_normal_mean(linalg.dot(row, self.beta), self.sd)


def bounded_row_scores(parameters, design, outcomes, weights):
    """Per-row gradients of `_bounded_objective` without its ridge term.

    Mirrors that objective's three cases term by term; `tests/test_terminal_inference.py`
    checks their sum against its gradient so the two cannot drift apart.
    """
    theta, precision = parameters[:-1], parameters[-1]
    scores = []
    for x, y, w in zip(design, outcomes, weights):
        linear = linalg.dot(x, theta)
        if y in (0, 1):
            vector = [-v for v in x]+[0.] if y == 0 else list(x)+[-1.]
            _, mills = _log_cdf_mills(-linear if y == 0 else linear-precision)
            scores.append([-w*mills*v for v in vector])
        else:
            residual = precision*y-linear
            score = [w*residual*v for v in [-v for v in x]+[y]]
            score[-1] -= w/precision
            scores.append(score)
    return scores


def bounded_sandwich_covariance(model, design, outcomes, weights, ridge=1e-6):
    """Robust covariance of (theta=beta/sd, precision=1/sd) with weights held fixed.

    The bootstrap refits the observation weights; this does not, so any gap
    between the two measures what estimating the weights costs (or saves).
    Rows must be independent patients, as at the terminal stage. The
    n/(n-1) factor matches `inference.sandwich_covariance`. No Monte Carlo
    noise, which is the point: it is the bootstrap's B=infinity comparator
    under the model, not a replacement for it.

    **Diagnostic only; do not build intervals on it.** Measured in
    `TERMINAL_INFERENCE_RESULTS_20261009.md`, its SE runs at 0.96 (N=800) and
    0.92 (N=400) of the true spread, and its family coverage (93.7% / 87.5%)
    is below the bootstrap's at both sizes. A sandwich that stacks the weight
    model's estimating equations is the only variant worth a future comparison.
    """
    parameters = [b/model.sd for b in model.beta]+[1/model.sd]
    _, _, hessian = _bounded_objective(parameters, design, outcomes, weights, ridge)
    width = len(parameters)
    meat = [[0.]*width for _ in range(width)]
    for score in bounded_row_scores(parameters, design, outcomes, weights):
        active = [(i, v) for i, v in enumerate(score) if v]
        for i, a in active:
            for j, b in active:
                meat[i][j] += a*b
    scale = len(design)/max(len(design)-1, 1)
    return [[v*scale for v in row] for row in linalg.sandwich_product(linalg.inverse(hessian), meat)]


def bounded_mean_gradient(model, row):
    """d E[clamp(x beta + sd Z)] / d(theta, precision), for the delta method.

    dm/dmu is the interior probability and dm/dsd is phi(a)-phi(b); the chain
    rule then maps (mu, sd) onto the convex parameterization the fit uses.
    """
    mu, sd = linalg.dot(row, model.beta), model.sd
    precision = 1/sd
    a, b = -mu/sd, (1.0-mu)/sd
    cdf = lambda z: 0.5*math.erfc(-z/math.sqrt(2.0))
    pdf = lambda z: math.exp(-z*z/2.0)/math.sqrt(2.0*math.pi)
    d_mu, d_sd = cdf(b)-cdf(a), pdf(a)-pdf(b)
    return [d_mu*v*sd for v in row]+[-d_mu*mu/precision-d_sd/(precision*precision)]


def _basis(features, rich=False, alt_history=False):
    free, blip = treatment_free_basis(features), blip_basis(features)
    if rich:
        severity, crp, alt = free[1], free[2], free[5]
        ccp, prior = free[3], free[4]
        free += [severity**2, crp**2, severity*ccp, severity*prior, crp*ccp, alt*severity]
        blip += [severity**2, crp, alt, ccp*prior]
    if alt_history:
        # Current ALT on its raw scale, as an earlier-stage effect modifier. The
        # rich term above is `alt_excess`, max(ALT - 40, 0), which is constant
        # for every patient under 40. But a hepatotoxic arm's delayed cost lands
        # on the *next* visit's ALT, roughly the current value plus 30, so how
        # much it costs varies over current ALT from about 10 upward, the range
        # where the hinge at 40 cannot see it. ALT is recorded before the
        # decision, so it is legitimate history for that decision; this is not
        # the mediator the terminal specification test excludes.
        blip += [(features["alt"] - 30.0) / 25.0]
    return free, blip


def action_row(features, arm, rich=False, arms=TREATMENT_ARMS, alt_history=False):
    if arm not in arms:
        raise ValueError("Unknown action in conditional value regression")
    free, blip = _basis(features, rich, alt_history)
    return free + [value if arm == candidate else 0.0
                   for candidate in arms if candidate != REFERENCE_ARM for value in blip]


class FixedContinuationModel:
    """Backward outcome regressions under an independently frozen future policy.

    Complete follow-up drops unavailable continuation rows and weights them for
    observation. Retained benefit includes a final dropout reward with zero
    future benefit. Rich terms at earlier stages address curvature generated by
    the fixed policy and transitions; they do not ensure correct specification.
    """

    def __init__(self, cohort, policy, policy_id, target="complete_followup",
                 terminal_method="censored_normal", n_stages=3, min_arm_count=5, alt_history=False,
                 bounded_solver="em"):
        if (not cohort or not callable(policy) or not isinstance(policy_id, str) or not policy_id
                or target not in ("complete_followup", "retained")
                or terminal_method not in ("linear", "censored_normal")
                or type(n_stages) is not int or n_stages < 2):
            raise ValueError("Explicit fixed policy, outcome target and terminal method are required")
        self.policy, self.policy_id, self.target = policy, policy_id, target
        self.terminal_method, self.n_stages, self.arms = terminal_method, n_stages, TREATMENT_ARMS
        # Earlier stages only: the terminal block has no future cost to modify.
        self.alt_history = bool(alt_history)
        censoring = CensoringModel(cohort)
        self.coefficients, self.support = {}, {}
        for j in reversed(range(n_stages)):
            rows, values, weights, counts = [], [], [], {a: 0 for a in self.arms}
            for trajectory in cohort:
                if len(trajectory.stages) <= j:
                    continue
                record = trajectory.stages[j]
                following = trajectory.stages[j+1] if len(trajectory.stages) > j+1 else None
                needs_next = j < n_stages-1 and target == "complete_followup"
                if needs_next and following is None:
                    continue
                if j < n_stages-1 and following is None and not trajectory.censored:
                    raise ValueError("Missing continuation without an explicit censoring event")
                value = record.outcome
                if j < n_stages-1 and following is not None:
                    chosen = policy(dict(following.features), j+1)
                    if chosen not in self.arms:
                        raise ValueError("Frozen policy chose an unknown continuation action")
                    value += self.raw_q(following.features, chosen, j+1)
                rows.append(action_row(record.features, record.arm, rich=j < n_stages-1,
                                       alt_history=self.alt_history and j < n_stages-1))
                values.append(value)
                weights.append(censoring.row_weight(trajectory, j, needs_next))
                counts[record.arm] += 1
            if min(counts.values()) < min_arm_count or not rows or len(rows) <= len(rows[0]):
                raise ValueError(f"Insufficient dose/action-history support at stage {j}: {counts}")
            self.support[str(j)] = counts
            if j == n_stages-1 and terminal_method == "censored_normal":
                self.terminal = BoundedNormalRegression(rows, values, weights, solver=bounded_solver)
            else:
                self.coefficients[j] = tuple(linalg.weighted_least_squares(rows, values, weights, ridge=0.01))

    def raw_q(self, features, arm, stage):
        if type(stage) is not int or not 0 <= stage < self.n_stages:
            raise ValueError("Conditional score stage lies outside its horizon")
        row = action_row(features, arm, rich=stage < self.n_stages-1,
                         alt_history=self.alt_history and stage < self.n_stages-1)
        if stage == self.n_stages-1 and self.terminal_method == "censored_normal":
            return self.terminal.predict(row)
        return linalg.dot(row, self.coefficients[stage])

    def contrast(self, features, arm, comparator, stage):
        return (self.raw_q(features, arm, stage)-self.raw_q(features, comparator, stage)) / (self.n_stages-stage)

    def score_target(self, stage):
        value = legacy_score_target(stage, self.n_stages, self.arms, True,
                                    self.policy_id, frozen_continuation=True)
        if stage < self.n_stages-1 and self.target == "retained":
            value = replace(value, observation_strategy="benefit_stops_at_dropout")
        return value
