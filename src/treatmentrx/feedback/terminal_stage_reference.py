"""Own-policy conditional references and stage-resolved DR diagnostics.

Feedback only. Truth never supplies a fitted policy, nuisance, or selection.
Conditional integration averages stochastic trajectories, not mean transitions.
"""
from __future__ import annotations

import random

from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.feedback.terminal_revision import tree_outcomes
from treatmentrx.simulation.terminal_revision import increment, transition


def conditional_samples(target, policy, histories, stage, action, draws, seed):
    """Rao-Blackwellized terminal outcomes under a frozen continuation.

Force the current action, then follow THIS policy at every later decision.
Integrate the last zero-mean innovation exactly. The remaining columns are
independent stochastic draws; common draws pair histories/actions/policies.
"""
    np = backend()
    if (policy.target != target or type(stage) is not int or stage not in range(4)
            or type(action) is not int or action not in (0, 1)
            or type(draws) is not int or draws < 2 or not histories):
        raise ValueError("Compatible policy, histories, binary action, stage and draws required")
    if stage == 3:
        return np.repeat(np.asarray([h.biomarker+increment(target, h, 3, action)
                                     for h in histories])[:, None], draws, axis=1)
    rng = random.Random(seed)
    # Draw indices, rather than action paths, identify shared exogenous noise.
    uniforms = [[rng.random() for _ in range(draws)] for _ in range(stage, 3)]
    noises = [[rng.gauss(0, .5) for _ in range(draws)] for _ in range(stage, 3)]
    current = [h for h in histories for _ in range(draws)]
    for t in range(stage, 3):
        actions = np.full(len(current), action) if t == stage else np.asarray(policy.choose(current, t))
        if actions.shape != (len(current),) or not np.isin(actions, (0, 1)).all():
            raise ValueError("Invalid continuation action")
        current = [transition(target, h, t, int(a), uniforms[t-stage][i % draws],
                              noises[t-stage][i % draws]) for i, (h, a) in enumerate(zip(current, actions))]
    actions = np.asarray(policy.choose(current, 3))
    if actions.shape != (len(current),) or not np.isin(actions, (0, 1)).all():
        raise ValueError("Invalid final continuation action")
    return np.asarray([h.biomarker+increment(target, h, 3, int(a))
                       for h, a in zip(current, actions)]).reshape(len(histories), draws)


def conditional_bank(target, policies, histories, stage, draws, seed):
    """Return history x policy x action x draw; final-stage Q is exact."""
    np = backend()
    if not policies:
        raise ValueError("Nonempty policy bank required")
    return np.stack([np.stack([conditional_samples(target, p, histories, stage, a, draws, seed)
                              for a in (0, 1)], axis=1) for p in policies], axis=1)


def dr_terms(cohort, q, actions):
    """Telescoping identity: Q0(d0) + sum Wt [V(t+1) - Qt(At)].

Stage terms are correlated. Their sample covariance, not the sum of variances,
recovers score variance. A contribution is not a separately identified bias.
"""
    np = backend()
    q, actions = np.asarray(q, dtype=float), np.asarray(actions)
    n = len(cohort)
    if (q.ndim != 4 or q.shape[0] != 4 or q.shape[1] != n or q.shape[3] != 2
            or actions.shape != q.shape[:3] or not np.isfinite(q).all()
            or not np.isin(actions, (0, 1)).all()):
        raise ValueError("Four finite stage x patient x policy x action predictions required")
    c = q.shape[2]
    chosen = np.take_along_axis(q, actions[..., None].astype(int), axis=3)[..., 0]
    terms, weights = [chosen[0]], []
    weight = np.ones((n, c))
    for t in range(4):
        observed = np.asarray([p.actions[t] for p in cohort])
        actual = np.take_along_axis(q[t], np.broadcast_to(observed[:, None, None], (n, c, 1)),
                                   axis=2)[:, :, 0]
        weight = weight*(actions[t] == observed[:, None])/np.asarray(
            [p.probabilities[t] for p in cohort])[:, None]
        future = chosen[t+1] if t < 3 else np.asarray([p.endpoint for p in cohort])[:, None]
        terms.append(weight*(future-actual))
        weights.append(weight.copy())
    return np.stack(terms), np.stack(weights)


def term_summary(terms, actions, weights):
    """Keep disagreement and agreement contributions on the original denominator."""
    np = backend()
    delta = terms-terms[:, :, :1]
    output = []
    for j in range(1, terms.shape[2]):
        d = delta[:, :, j]
        covariance = np.cov(d, ddof=1)/d.shape[1]
        groups = []
        for t in range(4):
            different = actions[t, :, j] != actions[t, :, 0]
            groups.append(dict(stage=t, disagreement_n=int(different.sum()),
                agreement_n=int((~different).sum()),
                disagreement_contribution=float((d[t+1]*different).mean()),
                agreement_contribution=float((d[t+1]*(~different)).mean()),
                matched_paths=int((weights[t, :, j] > 0).sum()),
                anchor_matched_paths=int((weights[t, :, 0] > 0).sum())))
        output.append(dict(candidate=j, term_means=d.mean(axis=1).tolist(),
            covariance_of_mean=covariance.tolist(),
            score=float(d.sum(axis=0).mean()), empirical_se=float(d.sum(axis=0).std(ddof=1)/len(d.T)**.5),
            groups=groups))
    return output


class OutcomeCache:
    """Identity-scoped reference cache; cannot reuse predictions across refits.

Keep strong references to the exact tree/policy objects to prevent id recycling.
Copy on return so a caller cannot corrupt later reference calculations.
"""
    def __init__(self, tree):
        self.tree = tree
        self._entries = {}
        self.hits = 0
        self.misses = 0

    def evaluate(self, policy):
        key = id(policy)
        if key not in self._entries:
            self._entries[key] = (policy, tree_outcomes(self.tree, policy))
            self.misses += 1
        else:
            self.hits += 1
        return self._entries[key][1].copy()


def confirmation_requirements(*, objective=None, loss_margin=None, loss_rate=None,
                              independent_pilot=False, nondegenerate_variance=False):
    """Planning gate, not authorization to launch a confirmation or deploy."""
    import math
    blockers = []
    if objective != "mean_terminal_value_gain_vs_selected_single":
        blockers.append("Review and freeze the primary mean terminal-value objective")
    if (loss_margin is None or not math.isfinite(loss_margin) or loss_margin < 0 or
            loss_rate is None or not math.isfinite(loss_rate) or not 0 <= loss_rate < 1):
        blockers.append("Review an acceptable loss magnitude and frequency")
    if not independent_pilot or not nondegenerate_variance:
        blockers.append("Obtain independent nondegenerate pilot variation before sizing")
    return dict(ready_for_sizing=not blockers, blockers=blockers,
                confirmation_authorized=False, clinical_release=False)
