"""Paired held-out risk selection with a prespecified reference candidate.

The one-standard-error rule is a parsimony heuristic, NOT a significance test
or a confidence guarantee. Neither outcomes from an audit nor oracle values
may be supplied as losses. Candidate order/reference must be fixed in advance.
"""
from __future__ import annotations

import math
from statistics import mean, stdev


def select_by_paired_risk(losses, reference, rule="minimum_risk"):
    if rule not in ("minimum_risk", "one_se") or reference not in losses:
        raise ValueError("Unknown selection rule or reference")
    n = len(losses[reference])
    if n < 2 or any(len(xs) != n or any(not math.isfinite(x) for x in xs) for xs in losses.values()):
        raise ValueError("At least two aligned finite patient losses per candidate required")
    risks = {name: mean(xs) for name, xs in losses.items()}
    # Ties prefer the prespecified reference, then stable candidate order.
    order = list(losses)
    winner = min(order, key=lambda k: (risks[k], k != reference, order.index(k)))
    differences = [a-b for a, b in zip(losses[reference], losses[winner])]
    improvement, se = mean(differences), stdev(differences)/math.sqrt(n)
    selected = winner if rule == "minimum_risk" or improvement > se else reference
    return selected, {"rule": rule, "reference": reference, "empirical_winner": winner,
        "selected": selected, "risk": risks, "paired_improvement_over_reference": improvement,
        "paired_improvement_se": se, "selection_patients": n,
        "inferential_significance_claim": False}
