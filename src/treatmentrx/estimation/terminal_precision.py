"""Opt-in backward-fit aggregation and fixed-policy value-score regularization.

No simulator transitions, rewards, references or test outcomes enter fitting.
Aggregating actions defines a new policy, not an average of component values.
"""
from __future__ import annotations

from dataclasses import dataclass

from treatmentrx.estimation.terminal_ensemble import backend, _nuisance_design, _rows
from treatmentrx.estimation.terminal_mechanism import MajorityPolicy, fit_backward_variant
from treatmentrx.estimation.terminal_revision import score_actions
from treatmentrx.simulation.terminal_benefit import validate_cohort

SCORE_METHODS = ("legacy", "ridge", "spline")
FIT_SEED_STRIDE = 15485863


@dataclass(frozen=True)
class StabilizedFit:
    policy: object
    components: tuple
    audit: dict


def fit_stabilized(cohort, target, seed, random_draws=32):
    """Three independently seeded, honest role-split backward fits; majority rule.

    All patients stay inside the supplied training cohort. Each component keeps
    the original disjoint core/anchor/stage-validation roles. No refitting on
    its validation blocks and no averaging of validation values occur here.
    """
    validate_cohort(cohort, target)
    seeds = [seed + i*FIT_SEED_STRIDE for i in range(3)]
    fits = tuple(fit_backward_variant(cohort, target, s, nuisance="rich",
                                     random_draws=random_draws) for s in seeds)
    return StabilizedFit(MajorityPolicy(tuple(f.policy for f in fits), target), fits,
                         dict(seeds=seeds, training_ids=[p.patient_id for p in cohort],
                              components=[f.audit for f in fits], rule="three-fit majority",
                              component_values_are_not_aggregate_value=True,
                              clinical_release=False))


def value_design(histories, target, actions, method):
    np = backend()
    if method not in ("ridge", "spline"):
        raise ValueError("Unknown regularized nuisance design")
    a = np.asarray(actions)
    if a.shape != (len(histories),) or not np.isin(a, (0, 1)).all():
        raise ValueError("One feasible binary action per history required")
    if method == "ridge":
        return _nuisance_design(histories, target, actions)
    b, x, y, z, prior = _rows(histories, target).T
    # Prespecified zero-knot hinges and interactions, not generator coefficients.
    base = np.column_stack((np.ones(len(x)), x, y, x*y, x*x, y*y,
                            np.maximum(x, 0), np.maximum(y, 0)))
    modifiers = np.column_stack((np.ones(len(x)), z, prior, z*prior))
    f = np.column_stack(((base[:, :, None]*modifiers[:, None, :]).reshape(len(x), -1), b))
    return np.concatenate([f*(a == arm)[:, None] for arm in (0, 1)], axis=1)


def ridge_predict(x, y, designs, penalty=10.):
    """Train-only centering/scaling, unpenalized response intercept, fixed ridge.

    Constant/absent columns get scale one. This retains full-column shapes at
    baseline, where previous treatment is constant. No validation tuning.
    """
    np = backend()
    if (x.ndim != 2 or y.ndim != 2 or len(x) != len(y) or len(x) < 2 or
            not np.isfinite(x).all() or not np.isfinite(y).all() or
            not np.isfinite(penalty) or penalty <= 0):
        raise ValueError("Invalid ridge inputs")
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale = np.where(scale > 1e-10, scale, 1.)
    z, mean = (x-center)/scale, y.mean(axis=0)
    beta = np.linalg.solve(z.T @ z + penalty*np.eye(x.shape[1]), z.T @ (y-mean))
    return tuple(mean+(v-center)/scale @ beta for v in designs)


def policy_actions(cohort, policies, target):
    np = backend()
    if not policies or any(p.target != target for p in policies):
        raise ValueError("Nonempty target-compatible policy bank required")
    out = [np.column_stack([p.choose([row.histories[t] for row in cohort], t)
                           for p in policies]) for t in range(4)]
    if any(a.shape != (len(cohort), len(policies)) or not np.isin(a, (0, 1)).all() for a in out):
        raise ValueError("Infeasible policy action")
    return out


def precision_scores(train, heldout, target, policies, method="spline", *, return_trace=False):
    """Honest held-out sequential DR, targeting each supplied complete policy.

    A caller doing outer cross-fitting must fit policies on `train` only. This
    function never uses held-out endpoints to fit or tune the nuisance. The
    nuisance's future target follows the supplied policy, never a max operator.
    Known randomization is retained without clipping or self-normalization.
    """
    np = backend()
    validate_cohort(train, target)
    validate_cohort(heldout, target)
    if target.n_actions != 2 or method not in SCORE_METHODS:
        raise ValueError("Unknown binary fixed-policy scoring recipe")
    ti, vi = {p.patient_id for p in train}, {p.patient_id for p in heldout}
    if ti & vi:
        raise ValueError("Training/validation overlap")
    # Provenance is recursively checked for aggregates and backward policies.
    def check(policy):
        if hasattr(policy, "policies"):
            for member in policy.policies:
                check(member)
        elif not hasattr(policy, "training_ids") or not set(policy.training_ids) <= ti:
            raise ValueError("Policy training provenance outside nuisance training cohort")
    for policy in policies:
        check(policy)
    ta, va = policy_actions(train, policies, target), policy_actions(heldout, policies, target)
    if method == "legacy" and return_trace:
        raise ValueError("Stage traces are implemented for regularized scorers only")
    if method == "legacy":
        return score_actions(train, heldout, target, ta, va)
    n, m, c = len(train), len(heldout), len(policies)
    pseudo = np.repeat(np.asarray([p.endpoint for p in train])[:, None], c, axis=1)
    dr = np.repeat(np.asarray([p.endpoint for p in heldout])[:, None], c, axis=1)
    path = np.ones((m, c))
    trace = [None]*4
    for t in reversed(range(4)):
        ht, hv = [p.histories[t] for p in train], [p.histories[t] for p in heldout]
        at, av = [p.actions[t] for p in train], np.asarray([p.actions[t] for p in heldout])
        designs = [value_design(hs, target, [a]*len(hs), method)
                   for hs in (ht, hv) for a in (0, 1)]
        pred = ridge_predict(value_design(ht, target, at, method), pseudo, designs)
        qt, qv = np.stack(pred[:2], axis=2), np.stack(pred[2:], axis=2)
        pseudo = np.take_along_axis(qt, ta[t][:, :, None], axis=2)[:, :, 0]
        chosen = np.take_along_axis(qv, va[t][:, :, None], axis=2)[:, :, 0]
        actual = np.take_along_axis(qv, np.broadcast_to(av[:, None, None], (m, c, 1)), axis=2)[:, :, 0]
        ratio = (va[t] == av[:, None])/np.asarray([p.probabilities[t] for p in heldout])[:, None]
        dr = chosen + ratio*(dr-actual)
        path *= ratio
        if return_trace:
            trace[t] = dict(q=qv.tolist(), actions=va[t].tolist(), ratio=ratio.tolist())
    if not np.isfinite(dr).all():
        raise ValueError("Nonfinite fixed-policy scores")
    if return_trace:
        return dr, path, trace
    return dr, path
