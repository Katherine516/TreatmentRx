"""Standard errors and contrast tests for the blip parameters.

The confidence bands used to be a support-size heuristic — a number that got
narrower with more data but was never a standard error of anything. This module
replaces that with a cluster-robust (sandwich) covariance matrix for the fitted
parameters, and with it the quantity a clinician actually needs: **is the
top-scored arm distinguishable from the runner-up for this patient?**

    Var(beta) = A B A,   A = (X'WX + ridge)^-1,   B = sum_c s_c s_c'

`s_c` is the score contribution of one trajectory, so the clustering is by
patient rather than by visit. Two stages from the same patient are correlated —
the second stage's covariates are a function of the first stage's outcome — and
treating them as independent would understate every standard error by roughly
sqrt(2).

**What this does not cover.** At non-terminal stages the regression target is a
pseudo-outcome built from the fitted stage-2 model, and this treats those
pseudo-outcomes as fixed data. That understates uncertainty at earlier stages,
because it ignores the sampling variability propagated from the downstream fit.
The terminal-stage standard errors are the honest ones; earlier stages are
optimistic and labelled as such in `ContrastTest.caveat`. A full accounting needs
the m-out-of-n bootstrap that non-regular DTR inference calls for, which is
`bootstrap_contrast` below and is deliberately not on the inference path.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

from treatmentrx.estimation import linalg

# Two-sided normal quantiles. Kept explicit rather than pulling in scipy.
Z_QUANTILE = {0.10: 1.6449, 0.05: 1.9600, 0.01: 2.5758}
DEFAULT_ALPHA = 0.05


def confidence_label(alpha: float) -> str:
    """The interval's level, with enough precision to identify which alpha it is.

    Both places that render an interval used `int((1 - alpha) * 100)`, which
    **truncates**. The deployed level is `1 - 0.05/15 = 99.6667%` and the card
    printed **99%** — and so did four, five and seven arms, at 99.167%, 99.5%
    and 99.762%. One label for four different corrections, printed directly
    beside a sentence saying the alpha is Bonferroni-adjusted over every
    unordered arm pair.

    Truncation also errs in the unsafe direction for anyone who reconstructs the
    interval from the label. At six arms the rule uses `z = 2.935`; the printed
    99% implies 2.576, which is a **12.2% narrower** interval than the one
    actually drawn.

        arms  pairs    alpha   true level  printed   z used  z from label
           4      6  0.00833      99.167%      99%    2.638         2.576
           5     10  0.00500      99.500%      99%    2.807         2.576
           6     15  0.00333      99.667%      99%    2.935         2.576
           7     21  0.00238      99.762%      99%    3.038         2.576

    `%.4g` rounds and keeps the digits that distinguish them, while leaving an
    ordinary pointwise interval reading "95" rather than "95.00".
    """
    return f"{100.0 * (1.0 - alpha):.4g}"


def simultaneous_alpha(number_of_arms: int, alpha: float = DEFAULT_ALPHA) -> float:
    """Bonferroni family-wise alpha over all unordered pairs of `number_of_arms`.

    One definition, because two consumers need it and they must agree: Layer 3
    emits the candidate set at this level, and `feedback/coverage` measures that
    set. A study that asks at 0.05 while the agent emits at 0.05/15 reports a
    rule nobody deploys, and the divergence is invisible — the numbers stay
    plausible, they just describe a different object.

    **The divisor is all-pairs, and what that costs is measured rather than
    assumed** (`cli coverage --multiplicity`, 480 patient-draws over 12 refits on
    fresh patients each time):

        family                          alpha   contains best  misses  set   declines
        pointwise, no correction        0.0500     99.17%         4    1.61    46.7%
        leader vs each (5 comparisons)  0.0100     99.17%         4    1.86    55.0%
        all unordered pairs (15)        0.0033     99.58%         2    1.99    58.8%

    Two things to read off it, and the first was misread once. Containment sits
    above 99% at every level, but that is **not** over-coverage against the
    nominal 95%: set containment and interval coverage are different properties.
    The set always holds the leader, and the leader is the true best arm 91% of
    the time, so a high containment rate is structural rather than a margin. The
    *interval* is the calibrated object and it now sits at 95.0% with SE/spread
    1.04 — since `ArmFit.cross_covariance` was kept, this correction sits on an
    honest interval instead of stacking on one that ran 1.27x too wide.

    Second, the all-pairs divisor buys **two avoided misses per 480 patients**
    for **12.1 points of extra abstention**, and the /5 level buys nothing at all
    over pointwise here while costing eight.

    It is kept at 15 anyway, and the reason is not the measurement: the leader is
    *selected* by looking at every arm, so the honest family is the one the search
    ranged over, not the five comparisons that survive into the report. Narrowing
    it would make the agent recommend more often, which is the direction this
    repo's notes warn about — do not change it to buy decisiveness without saying
    that is what you are doing. Note also that these are simulation numbers: the
    over-coverage is a property of *this* generating process and would not
    transfer on its own.
    """
    comparisons = max(number_of_arms * (number_of_arms - 1) // 2, 1)
    return alpha / comparisons


def normal_critical_value(alpha: float) -> float:
    """Two-sided normal critical value for arbitrary valid alpha."""
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be between 0 and 1")
    return Z_QUANTILE.get(alpha, NormalDist().inv_cdf(1.0 - alpha / 2.0))


def _log_beta(a: float, b: float) -> float:
    return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)


def _beta_continued_fraction(a: float, b: float, x: float) -> float:
    """Lentz's modified continued fraction for the incomplete beta.

    Standard, and written out rather than imported because this package has no
    third-party dependencies and a Student-t quantile needs an exact incomplete
    beta. `tests/test_inference.py` pins it against published t tables.
    """
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    result = d
    for m in range(1, 400):
        m2 = 2 * m
        numerator = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + numerator * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + numerator / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        result *= d * c
        numerator = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + numerator * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + numerator / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        step = d * c
        result *= step
        if abs(step - 1.0) < 1e-15:
            break
    return result


def regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    """`I_x(a, b)` — the regularized incomplete beta function."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    front = math.exp(
        a * math.log(x) + b * math.log1p(-x) - _log_beta(a, b)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _beta_continued_fraction(a, b, x) / a
    return 1.0 - front * _beta_continued_fraction(b, a, 1.0 - x) / b


def chi_square_survival(statistic: float, degrees_of_freedom: int) -> float:
    """P(X >= statistic) for X ~ chi-square(df), the p-value of a score test.

    The regularized upper incomplete gamma Q(df/2, statistic/2): a power
    series below a+1, Lentz's continued fraction above it, the standard split
    that keeps both in their fast-converging regions. Written here rather than
    imported for the same reason as the t quantile above: no dependencies.
    """
    if type(degrees_of_freedom) is not int or degrees_of_freedom < 1:
        raise ValueError("degrees_of_freedom must be a positive integer")
    if not math.isfinite(statistic) or statistic < 0.0:
        raise ValueError("A finite nonnegative statistic is required")
    if statistic == 0.0:
        return 1.0
    a, x = degrees_of_freedom/2.0, statistic/2.0
    log_front = a*math.log(x)-x-math.lgamma(a)
    if x < a+1.0:
        term = total = 1.0/a
        denominator = a
        for _ in range(10000):
            denominator += 1.0
            term *= x/denominator
            total += term
            if abs(term) < abs(total)*1e-15:
                break
        return max(0.0, 1.0-total*math.exp(log_front))
    tiny = 1e-300
    b = x+1.0-a
    c, d = 1.0/tiny, 1.0/b
    h = d
    for i in range(1, 10000):
        an = -i*(i-a)
        b += 2.0
        d = an*d+b
        d = tiny if abs(d) < tiny else d
        c = b+an/c
        c = tiny if abs(c) < tiny else c
        d = 1.0/d
        delta = d*c
        h *= delta
        if abs(delta-1.0) < 1e-15:
            break
    return min(1.0, h*math.exp(log_front))


def student_t_critical_value(alpha: float, degrees_of_freedom: int) -> float:
    """Two-sided Student-t critical value.

    **Why this is not a normal quantile.** A standard error estimated from the
    same small sample as the effect is itself uncertain, and the normal
    approximation ignores that. Measured on
    `trials.simulate_precision_power` under the null, the randomized precision
    module rejected at **0.101 unadjusted and 0.138 adjusted** at n=8 — its own
    accepted minimum — against a nominal 0.05, and the *adjusted* analysis was
    worse because it spends a further degree of freedom the normal quantile
    cannot see. Those are 95% intervals behaving like 86-90% ones.

    The degrees of freedom were already being computed and reported and then not
    used. This closes that.

    Solved by bisection on the exact t CDF, `P(T <= t) = 1 - I_{nu/(nu+t^2)}(nu/2,
    1/2) / 2` for `t >= 0`, rather than by a Cornish-Fisher expansion — that
    expansion is 0.25% low at five degrees of freedom, which is the end of the
    range this is for.
    """
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be between 0 and 1")
    if degrees_of_freedom < 1:
        raise ValueError("degrees_of_freedom must be at least 1")
    target = 1.0 - alpha / 2.0
    nu = float(degrees_of_freedom)

    def cdf(t: float) -> float:
        x = nu / (nu + t * t)
        tail = 0.5 * regularized_incomplete_beta(nu / 2.0, 0.5, x)
        return 1.0 - tail if t >= 0.0 else tail

    low, high = 0.0, 1.0
    while cdf(high) < target and high < 1e6:
        high *= 2.0
    for _ in range(200):
        middle = (low + high) / 2.0
        if cdf(middle) < target:
            low = middle
        else:
            high = middle
        if high - low < 1e-12:
            break
    return (low + high) / 2.0

# How much wider an honest interval is than the sandwich's, measured rather than
# assumed: `cli coverage` puts the sandwich at 0.88 of the estimator's actual
# spread, so a correct interval is about 1/0.88 = 1.14x wider, and the bootstrap
# runs a little more conservative still at ~1.20. A separation verdict that flips
# anywhere inside that range is not a verdict, so the band is set at the
# conservative end.
SANDWICH_INFLATION = 1.25


@dataclass(frozen=True)
class ContrastTest:
    """Whether two arms are separable for this patient, and by how much."""

    arm: str
    comparator: str
    difference: float
    standard_error: float
    lower: float
    upper: float
    alpha: float
    caveat: str = ""
    # True when the interval is already at least as wide as an honest one. Set
    # explicitly rather than inferred from the caveat text, because whether an
    # interval has already paid its correction is a property of how it was
    # built, not of how it was described.
    conservative: bool = False

    @property
    def distinguishable(self) -> bool:
        """True when the interval for the difference excludes zero."""
        return self.lower > 0.0

    @property
    def exact(self) -> bool:
        """Is this interval already honest, needing no further widening?

        Inflating an interval that has already accounted for the shortfall would
        charge for the same correction twice and push borderline decisions into
        equipoise for no statistical reason.
        """
        return self.conservative or not self.caveat or self.caveat.startswith("m-out-of-n")

    def survives_inflation(self, factor: float = SANDWICH_INFLATION) -> bool:
        """Would the verdict hold if the interval were `factor` times wider?"""
        half_width = (self.upper - self.lower) / 2.0
        return abs(self.difference) > half_width * factor

    @property
    def robustly_distinguishable(self) -> bool:
        """Separation that does not depend on which interval method was used.

        The sandwich is measurably too narrow, and it is what drives the
        equipoise decision — a clinical output. Rather than pay for a bootstrap
        on every patient, a verdict is only accepted when it survives the
        interval being as wide as the honest one would be. Near the boundary,
        where the two methods disagree, the system declines to claim separation.
        """
        if not self.distinguishable:
            return False
        return self.exact or self.survives_inflation()

    @property
    def z(self) -> float:
        if self.standard_error <= 0.0:
            return 0.0
        return self.difference / self.standard_error

    def as_dict(self) -> dict[str, object]:
        return {
            "arm": self.arm,
            "comparator": self.comparator,
            "difference": round(self.difference, 4),
            "standard_error": round(self.standard_error, 4),
            "interval": [round(self.lower, 4), round(self.upper, 4)],
            "distinguishable": self.distinguishable,
            "robustly_distinguishable": self.robustly_distinguishable,
            "conservative": self.conservative,
            "alpha": self.alpha,
            "caveat": self.caveat,
        }


def sandwich_covariance(
    rows: list[list[tuple[int, float]]],
    residuals: list[float],
    weights: list[float],
    clusters: list[int],
    bread: list[list[float]],
    n_features: int,
) -> list[list[float]]:
    """Cluster-robust covariance of a weighted least-squares fit.

    `clusters` assigns each row to a patient.

    **`bread` is the already-inverted normal matrix, not the normal matrix.**
    This used to take X'WX and invert it here, and both callers that needed the
    inverse for anything else inverted it a second time themselves — the same
    matrix, fifteen lines apart. `QLearningModel._fit` factors a 98x98 X'WX once
    for the fixed point and then handed the un-inverted matrix to this function,
    which redid a 272ms Gauss-Jordan; `ArmFit._fit` let this compute the bread,
    discarded it, and rebuilt the identical 10x10 for `_bread`. Taking the
    inverse as the argument makes that impossible rather than merely fixed:
    there is now only one object to pass, so a caller cannot hold one and hand
    over the other.
    """
    scores: dict[int, list[float]] = {}
    for row, residual, weight, cluster in zip(rows, residuals, weights, clusters):
        score = scores.setdefault(cluster, [0.0] * n_features)
        for index, value in row:
            score[index] += weight * value * residual

    meat = [[0.0] * n_features for _ in range(n_features)]
    for score in scores.values():
        active = [(i, v) for i, v in enumerate(score) if v != 0.0]
        for i, vi in active:
            row_i = meat[i]
            for j, vj in active:
                row_i[j] += vi * vj

    # Small-cluster correction: without it the sandwich is anti-conservative.
    n_clusters = len(scores)
    scale = n_clusters / max(n_clusters - 1, 1)
    covariance = linalg.sandwich_product(bread, meat)
    return [[value * scale for value in row] for row in covariance]


def contrast_test(
    covariance: list[list[float]],
    loading: list[float],
    difference: float,
    arm: str,
    comparator: str,
    alpha: float = DEFAULT_ALPHA,
    caveat: str = "",
) -> ContrastTest:
    """Interval for a linear contrast `loading' beta` of the fitted parameters."""
    variance = max(linalg.quadratic_form(loading, covariance), 0.0)
    standard_error = math.sqrt(variance)
    z = normal_critical_value(alpha)
    margin = z * standard_error
    return ContrastTest(
        arm=arm,
        comparator=comparator,
        difference=difference,
        standard_error=standard_error,
        lower=difference - margin,
        upper=difference + margin,
        alpha=alpha,
        caveat=caveat,
    )


# --------------------------------------------------------------------------
# m-out-of-n bootstrap for the non-regular, non-terminal stages
# --------------------------------------------------------------------------

# Tuning constant for the adaptive resample size. Larger values shrink the
# resample harder as non-regularity rises. The literature chooses this by a
# double bootstrap; this is a documented default, not a tuned one.
DEFAULT_BOOTSTRAP_ALPHA = 0.5
DEFAULT_REPLICATES = 200
MIN_RESAMPLE = 25


def adaptive_resample_size(n: int, non_regularity: float, alpha: float = DEFAULT_BOOTSTRAP_ALPHA) -> int:
    """Resample size m for the m-out-of-n bootstrap.

        m = n ** ((1 + alpha * (1 - p)) / (1 + alpha))

    With p = 0 (no patient sits near a decision boundary) this returns n and the
    procedure degenerates to the ordinary bootstrap, which is correct: the
    estimator is regular there. As p rises toward 1 the resample shrinks, which
    is what restores consistency — the ordinary bootstrap is *inconsistent* at a
    non-smooth point, and taking m < n with m/n → 0 is the standard repair.
    """
    non_regularity = max(0.0, min(1.0, non_regularity))
    exponent = (1.0 + alpha * (1.0 - non_regularity)) / (1.0 + alpha)
    return max(MIN_RESAMPLE, min(n, int(round(n ** exponent))))


def _quantile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        return 0.0
    position = q * (len(sorted_values) - 1)
    low = int(math.floor(position))
    high = min(low + 1, len(sorted_values) - 1)
    weight = position - low
    return sorted_values[low] * (1.0 - weight) + sorted_values[high] * weight


@dataclass(frozen=True)
class BootstrapDistribution:
    """Parameter draws from an m-out-of-n resampling of whole trajectories.

    Storing the draws rather than a single standard error is what makes this
    affordable: the refits are paid once, and the interval for *any* linear
    contrast afterwards is a dot product per draw.
    """

    draws: list[list[float]]
    point: list[float]
    n: int
    m: int
    non_regularity: float
    alpha: float
    replicates: int
    requested_replicates: int | None = None
    failures: tuple[dict, ...] = ()

    def accounting(self) -> dict:
        return {"requested": self.requested_replicates, "completed": len(self.draws),
                "failed": len(self.failures), "failures": list(self.failures)}

    @property
    def scale(self) -> float:
        """sqrt(m/n) — converts the resample's spread to the full sample's."""
        return math.sqrt(self.m / self.n) if self.n else 1.0

    def standard_error(self, loading: list[float]) -> float:
        values = [_dot_sparse(loading, draw) for draw in self.draws]
        if len(values) < 2:
            raise ValueError("Bootstrap uncertainty needs at least two successful replicates")
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
        return math.sqrt(variance) * self.scale

    def interval(self, loading: list[float], alpha: float = DEFAULT_ALPHA) -> tuple[float, float]:
        """Percentile interval from the centred, scaled bootstrap statistics.

        Percentile rather than normal-approximation on purpose: non-regularity
        produces an asymmetric sampling distribution, and capturing that
        asymmetry is the whole reason for using a bootstrap here.
        """
        if len(self.draws) < 2:
            raise ValueError("Bootstrap interval needs at least two successful replicates")
        estimate = _dot_sparse(loading, self.point)
        root_m = math.sqrt(self.m)
        statistics = sorted(root_m * (_dot_sparse(loading, draw) - estimate) for draw in self.draws)
        root_n = math.sqrt(self.n) if self.n else 1.0
        upper_statistic = _quantile(statistics, 1.0 - alpha / 2.0)
        lower_statistic = _quantile(statistics, alpha / 2.0)
        return (estimate - upper_statistic / root_n, estimate - lower_statistic / root_n)


def _dot_sparse(loading: list[float], values: list[float]) -> float:
    return sum(l * v for l, v in zip(loading, values) if l != 0.0)


def m_out_of_n_bootstrap(
    refit,
    cohort: list,
    point: list[float],
    non_regularity: float,
    replicates: int = DEFAULT_REPLICATES,
    alpha: float = DEFAULT_BOOTSTRAP_ALPHA,
    seed: int = 17,
) -> BootstrapDistribution:
    """Resample m whole trajectories with replacement and re-run the full fit.

    `refit(sample) -> list[float]` must repeat the *entire* estimation procedure,
    pseudo-outcome construction included. That is what the sandwich cannot do and
    why this exists: at a non-terminal stage the regression target is built from
    the fitted downstream model, and treating it as fixed data understates the
    uncertainty.

    Clusters are trajectories, never rows — resampling visits independently would
    break the within-patient correlation the whole design depends on.
    """
    import random

    _validate_bootstrap_request(cohort, point, replicates)
    n = len(cohort)
    m = adaptive_resample_size(n, non_regularity, alpha)
    rng = random.Random(seed)
    draws, failures = [], []
    for index in range(replicates):
        sample = [cohort[rng.randrange(n)] for _ in range(m)]
        try:
            draw = refit(sample)
            _validate_bootstrap_draw(draw, point)
            draws.append(draw)
        except (ValueError, ArithmeticError) as exc:
            failures.append({"replicate": index, "type": type(exc).__name__, "error": str(exc)})
    return BootstrapDistribution(
        draws=draws,
        point=list(point),
        n=n,
        m=m,
        non_regularity=non_regularity,
        alpha=alpha,
        replicates=len(draws),
        requested_replicates=replicates,
        failures=tuple(failures),
    )


def _validate_bootstrap_draw(draw, point):
    if not isinstance(draw, (list, tuple)) or len(draw) != len(point) or any(not isinstance(x, (int, float)) or not math.isfinite(x) for x in draw):
        raise ValueError("Bootstrap refit returned a non-finite or incompatible parameter vector")


def _validate_bootstrap_request(cohort, point, replicates):
    if not cohort or type(replicates) is not int or replicates < 2:
        raise ValueError("Bootstrap requires a nonempty cohort and at least two requested replicates")
    if not point:
        raise ValueError("Bootstrap needs a nonempty parameter vector")


@dataclass(frozen=True)
class JointBootstrap:
    """Every estimator refit on the *same* resample, replicate by replicate.

    The decision is made on a weighted average of the three estimators, so its
    standard error depends on how they co-vary. Fitting them separately leaves
    that covariance unmeasured, and the only defensible fallback is the
    perfect-correlation upper bound — which measures 1.29x the averaged
    estimator's actual spread, so every interval is about a quarter wider than it
    needs to be and borderline decisions are pushed into equipoise for no
    statistical reason.

    Refitting all three on one resample recovers the joint distribution directly.
    The averaged contrast is then evaluated per replicate and its spread read off,
    with no assumption about correlation at all.
    """

    draws: list[dict[str, list[float]]]
    point: dict[str, list[float]]
    n: int
    m: int
    non_regularity: float
    requested_replicates: int | None = None
    failures: tuple[dict, ...] = ()

    def accounting(self) -> dict:
        return {"requested": self.requested_replicates, "completed": len(self.draws),
                "failed": len(self.failures), "failures": list(self.failures)}

    @property
    def replicates(self) -> int:
        return len(self.draws)

    @property
    def scale(self) -> float:
        return math.sqrt(self.m / self.n) if self.n else 1.0

    def _averaged(self, draw, loadings, weights) -> float:
        total = sum(weights.get(name, 0.0) for name in loadings)
        if total <= 0.0:
            return 0.0
        return (
            sum(
                weights.get(name, 0.0) * _dot_sparse(loading, draw[name])
                for name, loading in loadings.items()
                if name in draw
            )
            / total
        )

    def contrast(
        self,
        loadings: dict[str, list[float]],
        weights: dict[str, float],
        arm: str,
        comparator: str,
        alpha: float = DEFAULT_ALPHA,
        scale_by: float = 1.0,
    ) -> ContrastTest:
        """Percentile interval for the model-averaged contrast."""
        estimate = self._averaged(self.point, loadings, weights)
        values = [self._averaged(draw, loadings, weights) for draw in self.draws]
        if len(values) < 2:
            raise ValueError("joint bootstrap needs at least two usable replicates")

        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
        standard_error = math.sqrt(variance) * self.scale

        root_m, root_n = math.sqrt(self.m), math.sqrt(self.n) if self.n else 1.0
        statistics = sorted(root_m * (value - estimate) for value in values)
        lower = estimate - _quantile(statistics, 1.0 - alpha / 2.0) / root_n
        upper = estimate - _quantile(statistics, alpha / 2.0) / root_n

        return ContrastTest(
            arm=arm,
            comparator=comparator,
            difference=estimate / scale_by,
            standard_error=standard_error / scale_by,
            lower=lower / scale_by,
            upper=upper / scale_by,
            alpha=alpha,
            conservative=True,
            caveat=(
                f"joint m-out-of-n bootstrap over {len(loadings)} estimators "
                f"(m={self.m} of n={self.n}, {self.replicates} replicates); the "
                "components' covariance is measured rather than bounded."
            ),
        )


def joint_bootstrap(
    refit_all,
    cohort: list,
    point: dict[str, list[float]],
    non_regularity: float,
    replicates: int = DEFAULT_REPLICATES,
    alpha: float = DEFAULT_BOOTSTRAP_ALPHA,
    seed: int = 17,
) -> JointBootstrap:
    """Resample once per replicate and refit *every* estimator on that resample.

    Sharing the resample is the whole point: fitting them on independent
    resamples would destroy exactly the correlation this exists to measure.
    """
    import random

    _validate_bootstrap_request(cohort, point, replicates)
    n = len(cohort)
    m = adaptive_resample_size(n, non_regularity, alpha)
    rng = random.Random(seed)
    draws: list[dict[str, list[float]]] = []
    failures = []
    for index in range(replicates):
        sample = [cohort[rng.randrange(n)] for _ in range(m)]
        try:
            draw = refit_all(sample)
            if not isinstance(draw, dict) or set(draw) != set(point):
                raise ValueError("Joint refit changed the estimator set")
            for name in point:
                _validate_bootstrap_draw(draw[name], point[name])
            draws.append(draw)
        except (ValueError, ArithmeticError) as exc:
            failures.append({"replicate": index, "type": type(exc).__name__, "error": str(exc)})
    return JointBootstrap(
        draws=draws, point=dict(point), n=n, m=m, non_regularity=non_regularity,
        requested_replicates=replicates, failures=tuple(failures),
    )


__all__ = [
    "ContrastTest",
    "JointBootstrap",
    "joint_bootstrap",
    "DEFAULT_ALPHA",
    "bootstrap_contrast",
    "contrast_test",
    "sandwich_covariance",
]
