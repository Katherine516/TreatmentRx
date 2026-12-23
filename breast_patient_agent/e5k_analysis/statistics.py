"""Policy differences, averaged within block before any population interval."""

from __future__ import annotations

import numpy as np
from e5i_analysis.report import ci
from scipy.stats import t

EPS = 1e-12


def tt(x):
    return ci(map(float, x))


def welch(a, b):
    a, b = map(np.asarray, (a, b))
    va, vb = (x.var(ddof=1) / len(x) for x in (a, b))
    mean = float(a.mean() - b.mean())
    se = float(np.sqrt(va + vb))
    df = (
        float((va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1)))
        if se
        else None
    )
    width = se * float(t.ppf(0.975, df)) if se else 0.0
    return dict(estimate=mean, se=se, df=df, lower=mean - width, upper=mean + width)


def sign(x):
    return np.where(abs(x) <= EPS, 0, np.sign(x))


def variance(y):
    """Balanced random-effects moment estimator. y is blocks by futures."""
    y = np.asarray(y, dtype=float)
    if y.ndim != 2 or min(y.shape) < 2 or not np.isfinite(y).all():
        raise ValueError("Need paired block by draw matrix")
    n, r = y.shape
    means = y.mean(axis=1)
    within = float(y.var(axis=1, ddof=1).mean())
    observed = float(means.var(ddof=1))
    between = max(0.0, observed - within / r)
    return dict(
        within_sd=within**0.5,
        mean_mcse=(within / r) ** 0.5,
        pooled_mcse=(within / (r * n)) ** 0.5,
        observed_sd=observed**0.5,
        between_sd=between**0.5,
        within_share=within / (within + between) if within + between > EPS**2 else None,
        negative=int((y < -EPS).sum()),
        ties=int((abs(y) <= EPS).sum()),
        positive_draws=int((y > EPS).sum()),
        mixed_blocks=int(((y.min(axis=1) < -EPS) & (y.max(axis=1) > EPS)).sum()),
    )


def calibration(pred, y):
    pred = np.asarray(pred)
    actual = np.asarray(y).mean(axis=1)
    if len(pred) != len(actual) or not np.isfinite(pred).all():
        raise ValueError("Missing block predictions")
    gap = actual - pred
    # Model-free comparator trained without the current block.
    other = (actual.sum() - actual) / (len(actual) - 1)
    signs = sign(pred) * sign(actual)
    return dict(
        predicted=float(pred.mean()),
        realized=float(actual.mean()),
        **{"bias_" + k: v for k, v in tt(gap).items()},
        rmse=float(np.sqrt(np.mean(gap**2))),
        zero_rmse=float(np.sqrt(np.mean(actual**2))),
        loo_mean_rmse=float(np.sqrt(np.mean((actual - other) ** 2))),
        r=float(np.corrcoef(pred, actual)[0, 1])
        if min(pred.std(), actual.std()) > EPS
        else None,
        same=int((signs > 0).sum()),
        opposite=int((signs < 0).sum()),
        neutral=int((signs == 0).sum()),
    )


def conditional_replays(y, seed=51213001, n=20000):
    """One draw per block per pseudo-experiment. Descriptive quantiles only."""
    y = np.asarray(y)
    rows, cols = y.shape
    which = np.random.default_rng(seed).integers(cols, size=(n, rows))
    return y[np.arange(rows), which].mean(axis=1)


def interval(x):
    lo, hi = np.quantile(x, [0.025, 0.975])
    return dict(replay_lower=float(lo), replay_upper=float(hi))
