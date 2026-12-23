"""Fail-closed numerical and recommendation accounting for research screens.

These checks qualify a calculation, never a clinical release. Missing audits
are not zero numerical error, and zero recommendations are not evidence of a
zero conditional error rate. Profiles within a fitted dataset are dependent.
"""
from __future__ import annotations

import math


def finite_nonnegative(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def numerical_checks(reference_rows, expected_reference_rows, audit_rows, expected_audit_keys,
                     methods, config):
    """Require every declared reference and every scheduled method-level audit.

    `reference_rows` contains lists of Monte Carlo standard errors, one list
    per assessment. An empty list cannot count as a completed reference.
    """
    references_complete = (len(reference_rows) == expected_reference_rows and expected_reference_rows > 0
                           and all(row and all(finite_nonnegative(v) for v in row) for row in reference_rows))
    reference_max = max((v for row in reference_rows for v in row if finite_nonnegative(v)), default=None)
    reference_pass = references_complete and reference_max * config["reference_halfwidth_multiplier"] <= config["reference_error_budget"]
    expected = set(expected_audit_keys)
    audit_complete = bool(expected) and all(
        key in audit_rows and all(finite_nonnegative(audit_rows[key].get(m)) for m in methods)
        for key in expected)
    audit_max = max((audit_rows[key][m] for key in expected if key in audit_rows for m in methods
                     if finite_nonnegative(audit_rows[key].get(m))), default=None)
    audit_pass = audit_complete and audit_max <= config["integration_contrast_budget"]
    reasons = []
    if not references_complete:
        reasons.append("missing_or_invalid_reference_calculations")
    elif not reference_pass:
        reasons.append("reference_precision_budget_exceeded")
    if not audit_complete:
        reasons.append("missing_or_invalid_scheduled_integration_audits")
    elif not audit_pass:
        reasons.append("integration_precision_budget_exceeded")
    return {"passed": bool(reference_pass and audit_pass), "reasons": reasons,
            "reference_rows": len(reference_rows), "expected_reference_rows": expected_reference_rows,
            "reference_max_se": reference_max, "reference_budget_met": bool(reference_pass),
            "expected_audits": len(expected), "audits_complete": audit_complete,
            "integration_max_change": audit_max, "integration_budget_met": bool(audit_pass)}


def recommendation_metrics(recommended, below_margin, assessments):
    """Observed counts only; do not attach an iid patient-level binomial CI."""
    if not 0 <= below_margin <= recommended <= assessments:
        raise ValueError("Recommendation counts must have nested denominators")
    return {"recommendations": recommended, "below_margin_recommendations": below_margin,
            "assessments": assessments, "recommendation_rate": recommended/assessments if assessments else None,
            "abstentions": assessments-recommended,
            "error_among_recommendations": below_margin/recommended if recommended else None,
            "conditional_error_interval": None,
            "error_interval_note": "Not estimated: assessments share fitted datasets; an iid binomial interval is inappropriate",
            "zero_error_verdict": None if recommended == 0 else below_margin == 0}
