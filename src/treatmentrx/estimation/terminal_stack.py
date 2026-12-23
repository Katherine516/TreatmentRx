"""Cross-validated combination weights for the learned-weight Stack-11 study.

Opt-in research only; never imported by serving. Protocol:
`docs/TERMINAL_STACK_LEARNING_PROTOCOL_20261022.md`. Observed trajectories only.
Every candidate weighting is scored on held-out patients by policy-specific
fitted-Q evaluation plus sequential augmentation with the known propensity, and
the learners behind each held-out score never saw that patient. The selected
weights are applied to learners refitted on the whole cohort.

The cross-validated score is how weights are chosen, not evidence of how well
they do: picking the best of 854 noisy scores overstates the winner. The
feedback module measures true decision quality against simulator truth.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import random

from treatmentrx.estimation import terminal_headroom as lib
from treatmentrx.estimation.terminal_ensemble import backend
from treatmentrx.estimation.terminal_revision import score_actions, stable_winner
from treatmentrx.simulation.terminal_benefit import validate_cohort

REPEATS, FOLDS = 2, 5
POLICIES = ("stack_11", "stack_11_one_se", "single", "equal_stack", "vote_11", "vote_7")


def candidate_actions(models, names, cohort, banks):
    """Per stage, every bank's candidate actions on the cohort's observed histories."""
    np = backend()
    out = []
    for t in range(4):
        hs = [p.histories[t] for p in cohort]
        values = [models[name].values(hs, t) for name in names]
        contrasts = np.column_stack([v[:, 1] - v[:, 0] for v in values])
        proposals = np.column_stack([v.argmax(axis=1) for v in values])
        out.append(np.concatenate([lib.stacked_actions(contrasts[:, b["columns"]], b["weights"]) if b["rule"] == "stack"
                                   else lib.voted_actions(proposals[:, b["columns"]], b["weights"]) for b in banks], axis=1))
    return out


def select(averaged, banks):
    """Indices of the selected candidates in the concatenated bank.

    `averaged` holds held-out scores (patients x candidates), averaged over
    repeats. Exact ties take the lowest index, and each bank lists its single
    learners first, so ties favor a single learner. The one-SE rule keeps the
    cross-validated single learner unless a stack clears its paired gain by one
    paired standard error.
    """
    means = averaged.mean(axis=0)
    starts, start = {}, 0
    for b in banks:
        starts[b["family"]] = (start, start + len(b["weights"]))
        start += len(b["weights"])
    s, e = starts["stack_11"]
    k = len(banks[0]["columns"])
    chosen = {family: lo + int(means[lo:hi].argmax()) for family, (lo, hi) in starts.items()}
    single = s + int(means[s:s + k].argmax())
    one_se, detail = stable_winner(averaged[:, s:e], single - s)
    chosen.update(single=single, equal_stack=s + k, stack_11_one_se=s + one_se)
    detail = dict(paired_gain=detail["paired_gain"][one_se], empirical_se=detail["empirical_se"][one_se],
                  penalty=detail["penalty"], kept_single=one_se == single - s)
    return chosen, means, detail


@dataclass(frozen=True)
class StackFit:
    models: dict
    names: tuple
    selected: dict
    audit: dict

    def policy(self, name):
        spec = self.selected[name]
        return lib.CombinedPolicy(tuple(self.models[self.names[c]] for c in spec["columns"]),
                                  (spec["weights"],)*4, spec["rule"])


def fit_stack(cohort, target, fit_seed, fold_seed, weights_seed, fit=lib.fit_library, names=lib.NAMES,
              repeats=REPEATS, folds=FOLDS, draws=lib.DIRICHLET_DRAWS, trace=None):
    """Fit the unchanged rule; optionally retain observed-data diagnostic inputs.

    `trace` is populated only after selection. No truth or feedback callback is
    accepted. Omitting it retains the original memory footprint and output.
    """
    np = backend()
    validate_cohort(cohort, target)
    n = len(cohort)
    if type(repeats) is not int or repeats < 1 or type(folds) is not int or not 2 <= folds <= n // 20:
        raise ValueError("Invalid repeated patient-fold design")
    splits = []
    for r in range(repeats):
        order = list(range(n))
        random.Random(fold_seed + 100003*r).shuffle(order)
        splits += [(r, f, sorted(order[f::folds])) for f in range(folds)]
    fits, failures = [], {}
    for r, f, held in splits:
        held_set = set(held)
        train = tuple(p for i, p in enumerate(cohort) if i not in held_set)
        models, failed = fit(train, target, fit_seed + 1000*(r*folds + f + 1))
        ids = frozenset(p.patient_id for p in train)
        if any(m.training_ids != ids for m in models.values()):
            raise ValueError("Held-out scoring must use learners fitted without the held-out patients")
        fits.append((train, tuple(cohort[i] for i in held), models))
        for name, error in failed.items():
            failures.setdefault(name, []).append(f"repeat {r} fold {f}: {error}")
    full, failed = fit(cohort, target, fit_seed)
    for name, error in failed.items():
        failures.setdefault(name, []).append(f"full: {error}")
    # A learner missing anywhere is excluded everywhere, so every fold scores the same banks.
    available = tuple(name for name in names if name not in failures and name in full
                      and all(name in models for _, _, models in fits))
    if not available:
        raise ValueError("Every learner failed to fit")
    every = list(range(len(available)))
    original = [i for i, name in enumerate(available) if name in lib.ORIGINAL]
    bank = lib.weight_bank(len(every), weights_seed + len(every), draws)
    banks = [dict(family="stack_11", rule="stack", columns=every, weights=bank),
             dict(family="vote_11", rule="vote", columns=every, weights=bank)]
    if original:
        banks.append(dict(family="vote_7", rule="vote", columns=original,
                          weights=lib.weight_bank(len(original), weights_seed + len(original), draws)))
    total = sum(len(b["weights"]) for b in banks)
    scores, paths = np.zeros((repeats, n, total)), np.zeros((repeats, n, total))
    provenance = []
    for (r, f, held), (train, heldout, models) in zip(splits, fits):
        scores[r, held], paths[r, held] = score_actions(
            train, heldout, target, candidate_actions(models, available, train, banks),
            candidate_actions(models, available, heldout, banks))
        provenance.append(dict(repeat=r, fold=f, heldout_ids=[p.patient_id for p in heldout]))
    averaged = scores.mean(axis=0)
    chosen, means, one_se = select(averaged, banks)
    flat = [(b, i) for b in banks for i in range(len(b["weights"]))]
    selected = {}
    for name in POLICIES:
        if name not in chosen:
            continue
        b, i = flat[chosen[name]]
        selected[name] = dict(rule=b["rule"], columns=list(b["columns"]), weights=[float(w) for w in b["weights"][i]],
                              cv_score=float(means[chosen[name]]), matched_paths=int((paths[:, :, chosen[name]] > 0).sum()))
    selected["single"]["learner"] = available[int(np.argmax(selected["single"]["weights"]))]
    audit = dict(available=list(available), failures=failures, folds=provenance, repeats=repeats, fold_count=folds,
                 bank_sizes={b["family"]: len(b["weights"]) for b in banks},
                 learner_cv_scores={name: float(means[i]) for i, name in enumerate(available)},
                 one_se=one_se, patient_scores_sha256=hashlib.sha256(scores.tobytes()).hexdigest(),
                 cv_score_is_evidence=False, clinical_release=False)
    if trace is not None:
        trace.update(scores=scores, paths=paths, splits=splits, fits=fits,
                     banks=banks, chosen=chosen)
    return StackFit({name: full[name] for name in available}, available, selected, audit)
