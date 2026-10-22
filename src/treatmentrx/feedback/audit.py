"""A layer-by-layer evaluation of the whole agent.

The scorecard in `training.py` answers one question — is the learned policy
better than the clinician policy that produced the data. That is not an
evaluation of the *agent*, which is six layers of which estimation is one. This
module measures each layer against something it could fail at:

    Layer 1  ingestion fidelity     did the recovered record match what was generated?
    Layer 2  parameter recovery     are the blips right, and are the intervals honest?
    Layer 3  decision quality       regret against the oracle, and is abstention earned?
    Layer 4  safety                 does the gate catch contraindications, and only those?
    Layer 5  explanation            do the explanations decompose the model faithfully?
    Layer 6  governance             are the estimands separated and the gates closed?

Everything here is measured against the generating process, so it is a
simulation result and not clinical evidence. It is a statement about whether the
machinery does what the docstrings claim.
"""

from __future__ import annotations

import copy
import time
from dataclasses import dataclass, field

from treatmentrx.arms import TREATMENT_ARMS, normalize_arm
from treatmentrx.data import DataContractError, DataLayer
from treatmentrx.demo_data import sample_ra_bundle
from treatmentrx.domain import RecommendationStatus
from treatmentrx import formulary
from treatmentrx.estimation import training
from treatmentrx.decision.bma import BMA_ENSEMBLE
from treatmentrx.estimation.basis import BLIP_BASIS, blip_basis
from treatmentrx.estimation.features import model_features, stage_index
from treatmentrx.orchestrator import TreatmentRxOrchestrator
from treatmentrx.simulation.fhir_export import simulated_bundles, trajectory_to_bundle
from treatmentrx.simulation.ra_cohort import (
    TRUE_BLIPS,
    REFERENCE_ARM,
    generate_ra_cohort,
    optimal_arm,
    oracle_action_value,
    oracle_arm,
    oracle_value,
    true_blip,
)

AUDIT_PATIENTS = 120
AUDIT_SEED = 4242


@dataclass
class Section:
    layer: str
    metrics: dict[str, object] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {"layer": self.layer, "metrics": self.metrics, "notes": self.notes}


# ---------------------------------------------------------------- Layer 1

def audit_ingestion(n: int = 40, seed: int = AUDIT_SEED) -> Section:
    """Does Layer 1 recover what the generator wrote into the record?

    **`switch_detection_recall` used to be the headline here and it could not
    fail.** It asked whether any stage was flagged for a patient whose arm
    changed — and `SwitchingCapture`'s third condition *is* "the arm changed", so
    the metric tested the same predicate it used as truth. It read 1.0 because it
    is 1.0 by construction, which is invariant 25's defect wearing an accuracy
    figure. It also used `any()`, so flagging the wrong stage counted as a hit,
    and its denominator excluded every patient who never switched — the only
    patients where a false positive could appear.

    `switched` is the union of four conditions: a recorded discontinuation
    reason, a dispensed name that differs from the order, an arm change, and a
    loss-of-response note. Only the third has ground truth in the simulator. So
    this now reports what is actually knowable — how much of the flag rests on
    the condition that can be checked, and how much on the three that cannot —
    rather than one number that cannot move.

    Measured over 120 trajectories: 277 of 443 stages flagged, **246 of them
    (89%) by the arm-change condition**, 31 by the others. And two conditions are
    dead on this fixture, reported as zeros the way `SwitchingAwareOPE` reports
    its own: no stage has a dispensed name differing from the order, so
    `realized` always echoes `assigned` and the ITT / per-protocol / as-treated
    seam has no input (`FHIRAdapter._supply_records` says the same); and
    `adherence` takes exactly one distinct value, so the days-covered path never
    runs.
    """
    trajectories = generate_ra_cohort(n, seed=seed)
    layer = DataLayer()
    stage_matches = interval_matches = interval_total = 0
    ingested = 0
    leakage_fired = {
        "temporal_firewall": 0,
        "immortal_time": 0,
        "timestamp_monotonic": 0,
    }
    flagged = definitional = stages_seen = 0
    realized_differs = 0
    adherence_values: set[float] = set()
    arm_change_stages = arm_change_flagged = 0

    for trajectory in trajectories:
        bundle = trajectory_to_bundle(trajectory)
        try:
            state = layer.build_patient_state(bundle)
        except DataContractError:
            continue
        ingested += 1
        # Re-run the assertions explicitly. A violation raises above, so this
        # can only ever count zeros on a record that got here — the point is to
        # say which guarantee was checked, not to discover a failure.
        report = layer.leakage.run(layer.fhir.parse_bundle(bundle), state.stages)
        leakage_fired["temporal_firewall"] += not report.temporal_firewall_passed
        leakage_fired["immortal_time"] += not report.immortal_time_passed
        leakage_fired["timestamp_monotonic"] += not report.timestamp_monotonic_passed
        # +1 for the open decision point the exporter appends.
        if len(state.stages) == trajectory.n_observed + 1:
            stage_matches += 1
        for generated, recovered in zip(trajectory.stages[1:], state.stages[1:]):
            if generated.interval_days is None or recovered.timing is None:
                continue
            interval_total += 1
            if recovered.timing.time_since_last_treatment == generated.interval_days:
                interval_matches += 1

        for index, stage in enumerate(state.stages):
            switching = stage.switching
            if switching is None:
                continue
            stages_seen += 1
            adherence_values.add(switching.adherence)
            if normalize_arm(switching.realized) != normalize_arm(switching.assigned):
                realized_differs += 1
            previous = state.stages[index - 1] if index else None
            arm_changed = previous is not None and normalize_arm(
                previous.treatment
            ) != normalize_arm(stage.treatment)
            if arm_changed:
                arm_change_stages += 1
                arm_change_flagged += bool(switching.switched)
            if switching.switched:
                flagged += 1
                definitional += bool(arm_changed)

    section = Section("1 data")
    section.metrics = {
        "patients_ingested": f"{ingested}/{n}",
        "stage_count_exact": _rate(stage_matches, ingested),
        "visit_interval_exact": _rate(interval_matches, interval_total),
        "stages_flagged_switched": f"{flagged}/{stages_seen}",
        # Per *stage*, not per patient, and it is 1.0 by construction: the
        # detector's third condition is this predicate. Kept so a wiring
        # regression is visible, labelled so nobody reads it as accuracy.
        "arm_change_always_flagged": _rate(arm_change_flagged, arm_change_stages),
        # The part of the flag that rests on conditions the simulator cannot
        # check — a free-text discontinuation reason or a loss-of-response note.
        "switches_beyond_arm_change": _rate(flagged - definitional, flagged),
        # Dead seams, stated rather than left to be inferred from a silent field.
        "stages_where_realized_differs": realized_differs,
        "distinct_adherence_values": len(adherence_values),
        # Every metric above is a round-trip on a well-formed record, so the
        # only thing they can report is that the fixture is well formed. This is
        # the one Layer 1 number scored on records built to fail.
        "identification_matches_the_features": _identification_against_the_features(),
        "stage_reconstruction_refuses_corruption": _stage_reconstruction_gate(),
        "leakage_assertions": {
            "patients": ingested,
            **leakage_fired,
            "note": (
                "structural assertions, not detectors: each re-verifies a "
                "property something upstream already enforces, so zero is the "
                "expected reading and the number that matters is that they are "
                "run at all. A violation raises out of `build_patient_state` — "
                "all three of them now, where only the firewall used to."
            ),
        },
    }
    section.notes.append(
        "Timing and stage structure are reconstructed from dates and drug names, "
        "not read back from the generator."
    )
    section.notes.append(
        f"`arm_change_always_flagged` is 1.0 by construction and is a wiring "
        f"check, not an accuracy figure: `SwitchingCapture`'s third condition is "
        f"the same predicate this uses as truth. It replaced a "
        f"`switch_detection_recall` that read 1.0 for the same reason without "
        f"saying so. Of {flagged} flagged stages, "
        f"{flagged - definitional} rest on conditions the simulator carries no "
        f"ground truth for."
    )
    section.notes.append(
        "The leakage suite is three assertions on guarantees held elsewhere — "
        "`_features_until` for the firewall, the adapter's medication sort for "
        "the other two — so they cannot fire from this pipeline and their zeros "
        "say the guarantees held, not that a detector looked. A fourth check was "
        "removed rather than repaired: it flagged features whose *name* contained "
        "`outcome`, which `_features_until` has already filtered to pre-decision "
        "values, so the only thing it could catch was legitimate history."
    )
    identification = section.metrics["identification_matches_the_features"]
    section.notes.append(
        "`identification_matches_the_features` asks whether the certificate "
        "refuses exactly the records the estimators must run on a default. Truth "
        "is `model_features` rather than the map the check itself uses, which is "
        "what lets it fail: the old check accepted a HAQ-DI for "
        "`baseline_disease_activity` and certified a defaulted DAS28. Recall and "
        "precision are separate because a certificate that refused every record "
        "would score perfect recall. "
        f"{identification['cases_the_data_contract_warned_about']} of "
        f"{identification['cases']} of these records draw an observation-contract "
        "diagnostic — diagnosis verification warnings are outside this metric. The family check accepts an ESR for a CRP and a "
        "rheumatoid factor for an anti-CCP, so the covariate is missing and "
        "Layer 1 says nothing."
    )
    if realized_differs == 0:
        section.notes.append(
            "No stage has a dispensed name differing from the order, so "
            "`SwitchingRecord.realized` only echoes `assigned` and the "
            "ITT / per-protocol / as-treated distinction has no input from this "
            "field on this fixture. A bundle carrying MedicationDispense "
            "resources would supply one."
        )
    if len(adherence_values) <= 1:
        section.notes.append(
            f"`adherence` takes {len(adherence_values)} distinct value(s) across "
            f"{stages_seen} stages, so the days-covered path never runs and the "
            "default is the only thing being read."
        )
    return section


# Each case is a pair of records differing in one observation, and the pair is
# what supplies the truth: if the covariate the estimators read does not move
# when the record does, the model is not reading the record. That is the
# module docstring's own phrasing — "whether the estimator conditions on the
# variable" — measured rather than asserted, and it owes nothing to
# `dag.OBSERVED_AS`, which is the map under test.
#
# Comparing the value against `FEATURE_DEFAULTS` instead would not work:
# `anti_ccp` defaults to 0.0 and a recorded *negative* is also 0.0, so "never
# tested" and "tested negative" would be one number. Those are the two rows this
# has to keep apart.
#
# Four of the six are ordinary RA records rather than corrupt ones — an ESR
# instead of a CRP, a rheumatoid factor instead of an anti-CCP, a HAQ-DI instead
# of a DAS28. Each satisfies the data contract's *family* check, so Layer 1
# raises nothing and the estimators run on a default.
_ADJUSTER_CASES = (
    # label, withheld, variant A, variant B, covariate, the adjuster to name
    (
        "complete record",
        (),
        (("DAS28", 5.2),),
        (("DAS28", 7.4),),
        "das28",
        None,
    ),
    (
        "anti-CCP recorded negative",
        ("anti_ccp",),
        (("anti_CCP", False),),
        (("anti_CCP", True),),
        "anti_ccp",
        None,
    ),
    (
        "DAS28 absent, HAQ-DI present",
        ("das28",),
        (("HAQ-DI", 1.4),),
        (("HAQ-DI", 2.8),),
        "das28",
        "baseline_disease_activity",
    ),
    (
        "DAS28 recorded as free text",
        ("das28",),
        (("DAS28", "high"),),
        (("DAS28", "low"),),
        "das28",
        "baseline_disease_activity",
    ),
    (
        "CRP absent, ESR present",
        ("crp",),
        (("ESR", 30.0),),
        (("ESR", 90.0),),
        "crp",
        "crp",
    ),
    (
        "anti-CCP absent, RF present",
        ("anti_ccp",),
        (("rheumatoid_factor", True),),
        (("rheumatoid_factor", False),),
        "anti_ccp",
        "anti_ccp",
    ),
)

_ESR_UNITS = {"ESR": "mm/hr"}


def _record_without(codes: tuple, added: tuple):
    """The demo bundle with observations withheld and replacements substituted."""
    bundle = copy.deepcopy(sample_ra_bundle())
    withheld = {code.lower() for code in codes} | {code.lower() for code, _ in added}
    bundle["entry"] = [
        entry
        for entry in bundle["entry"]
        if not (
            entry["resource"].get("resourceType") == "Observation"
            and (entry["resource"].get("code", {}).get("text") or "").lower() in withheld
        )
    ]
    for code, value in added:
        if isinstance(value, bool):
            key, payload = "valueBoolean", value
        elif isinstance(value, str):
            key, payload = "valueString", value
        else:
            key = "valueQuantity"
            payload = {"value": value, "unit": _ESR_UNITS.get(code, "score")}
        bundle["entry"].append(
            {
                "resource": {
                    "resourceType": "Observation",
                    "code": {"text": code},
                    key: payload,
                    "effectiveDay": 365,
                }
            }
        )
    return bundle


def _identification_against_the_features() -> dict[str, object]:
    """Does the certificate refuse exactly the records the estimators cannot read?

    The check the DAG performs and the thing it certifies were written in two
    vocabularies. `MODELLED_BY` says `baseline_disease_activity` is carried as
    `das28_std`; the old `_has_adjuster` accepted `cdai`, `sdai` or `haq_di`,
    none of which produces a DAS28. So a patient with a HAQ-DI and no DAS28 was
    certified **identified** while `estimation.features` handed the estimators
    `FEATURE_DEFAULTS["das28"]` — the case `data/dag.py`'s own docstring names as
    the one it exists to catch.

    Recall and precision are separate for Layer 4's reason: a certificate that
    refused every record would score perfect recall and be useless. The
    precision half is the one that keeps a recorded negative serostatus from
    being read as a missing one.
    """
    from treatmentrx.estimation.features import model_features

    layer = DataLayer()
    refused = should_refuse = certified = should_certify = 0
    reasons_checked = reasons_named = 0
    cases = 0
    unreadable_but_certified: dict[str, str] = {}
    refused_a_readable_record: dict[str, str] = {}
    contract_warned = 0

    for label, withheld, variant_a, variant_b, covariate, adjuster in _ADJUSTER_CASES:
        try:
            state = layer.build_patient_state(_record_without(withheld, variant_a))
            other = layer.build_patient_state(_record_without(withheld, variant_b))
        except DataContractError:
            # A record the contract rejects never reaches the certificate, so it
            # cannot answer this question either way.
            continue
        cases += 1
        # The perturbation: if the covariate does not move when the record does,
        # the estimators are not reading this record for it.
        readable = model_features(state.stages)[covariate] != model_features(
            other.stages
        )[covariate]
        identified = state.dag_validation.identified
        reason = state.dag_validation.blocked_reason or ""
        if any(
            diagnostic.name.startswith("data_contract:observations.")
            for diagnostic in state.diagnostics
        ):
            contract_warned += 1

        if readable:
            should_certify += 1
            if identified:
                certified += 1
            else:
                refused_a_readable_record[label] = reason
        else:
            should_refuse += 1
            if identified:
                unreadable_but_certified[label] = (
                    f"{covariate} does not move with the record"
                )
            else:
                refused += 1
                reasons_checked += 1
                reasons_named += bool(adjuster and adjuster in reason)

    return {
        "cases": cases,
        "records_the_estimators_cannot_read": should_refuse,
        "identification_recall": _rate(refused, should_refuse),
        "records_the_estimators_can_read": should_certify,
        "identification_precision": _rate(certified, should_certify),
        "reason_names_the_adjuster": _rate(reasons_named, reasons_checked),
        "unreadable_but_certified": unreadable_but_certified,
        "refused_a_readable_record": refused_a_readable_record,
        "cases_the_data_contract_warned_about": contract_warned,
    }


# ---------------------------------------------------------------- Layer 2

def audit_estimation() -> Section:
    """Parameter recovery at the terminal stage, plus the held-out scorecard."""
    fit = training.fitted()
    terminal = fit.stage_specific.n_stages - 1
    errors = {}
    for arm in TREATMENT_ARMS:
        if arm == REFERENCE_ARM:
            continue
        estimated = fit.stage_specific.blip_parameters(arm, terminal)
        errors[arm] = round(
            max(abs(estimated[name] - truth) for name, truth in zip(estimated, TRUE_BLIPS[arm])), 4
        )

    section = Section("2 estimation")
    section.metrics = {
        "worst_blip_parameter_error": max(errors.values()),
        "per_arm_worst_error": errors,
        "held_out_ipw_policy_value": {
            name: [score.ipw_policy_value, list(score.value_interval or ())]
            for name, score in fit.scores.items()
        },
        "behaviour_policy_value": next(iter(fit.scores.values())).behaviour_value,
        "improvement_over_behaviour": {
            name: list(score.improvement_interval or ()) for name, score in fit.scores.items()
        },
        "blip_basis_flagged": list(training.basis_specification().get("flagged", [])),
        "blip_basis_max_z": {
            name: entry["max_abs_z"]
            for name, entry in training.basis_specification()["candidates"].items()
        },
        "estimator_ranking_resolved": training.ranking_is_resolved(),
        "selected_estimator": training.best_score().estimator,
        "expected_calibration_error": training.holdout_calibration().expected_calibration_error,
        "calibration_passed": training.holdout_calibration().passed,
    }
    section.notes.append(
        "Recovery is asserted at the terminal stage, the only block whose estimand "
        "is the single-visit blip; earlier stages legitimately absorb delayed effects."
    )
    section.notes.append(
        "Every estimator's gain over the behaviour policy excludes zero, so the "
        "improvement estimate is positive in this synthetic experiment, not independently validated. Their values overlap each other, so the *ordering* is "
        "not — `selected_estimator` is then an interpretability tie-break, not a "
        "measurement, and `estimator_ranking_resolved` says which of the two happened."
        if not training.ranking_is_resolved()
        else "The leading estimator's held-out interval clears the runner-up's."
    )
    return section


# ---------------------------------------------------------------- Layer 3

def _regret_block(n: int, hits: int, regrets: list) -> dict:
    """A regret summary that carries its own denominator.

    `n` is not decoration. The previous version reported `oracle_arm_rate` and
    `mean_regret_vs_oracle` as bare numbers, and when `recommended_arm` stopped
    being populated for undecided patients the denominator fell from 120 to 43
    without a word — the metrics went to a perfect 1.0 and 0.0 and read as an
    improvement. Any rate printed here shows what it was computed over.
    """
    return {
        "patients": n,
        "oracle_arm_rate": _rate(hits, n),
        "mean_regret": round(sum(regrets) / len(regrets), 4) if regrets else None,
        "max_regret": round(max(regrets), 4) if regrets else None,
    }


def _abstention_price(argmax: list, worst_in_set: list, worst_overall: list) -> dict:
    """What declining costs, as a function of what the clinician does next.

    Abstention is the agent's defining behaviour and its cost has been asserted
    rather than measured. It is not one number: handing the choice back is cheap
    if the clinician takes the model's own ordering anyway, and expensive if they
    pick the worst thing on the menu. The candidate set is what sits between
    those two, so this is also the retrospective case for it.
    """
    if not argmax:
        return {"declined_patients": 0}

    def summary(values):
        return {
            "mean": round(sum(values) / len(values), 4),
            "max": round(max(values), 4),
        }

    return {
        "declined_patients": len(argmax),
        "clinician_takes_the_models_top_arm": summary(argmax),
        "clinician_takes_the_worst_arm_in_the_candidate_set": summary(worst_in_set),
        "clinician_takes_the_worst_arm_on_the_menu": summary(worst_overall),
    }


def audit_decision(n: int = AUDIT_PATIENTS, seed: int = AUDIT_SEED) -> Section:
    """Regret against the oracle, and whether abstention is earned.

    **Which oracle.** Regret used to be measured against `optimal_arm` — the
    per-visit blip argmax — which is not the optimal policy for a sequential
    problem with a delayed toxicity cost and differential dropout. Measured over
    4000 rollouts it scores 2.134 against 2.149 for the agent's own policy, so
    the agent was being charged regret against a rule it beats, and the companion
    "optimal arm rate" rewarded whichever estimator was most myopic. Both are now
    measured against `oracle_arm`, a legacy mean-path approximation (historical
    rollout value 2.155), NOT the exact stochastic optimum. The agreement rate is reported,
    under a name that says what it is.

    The equipoise check is the one that matters clinically: when the agent
    declines to separate two arms, the arms should actually be close. An agent
    that abstains at random is useless however well calibrated its Q-values are.
    """
    orchestrator = TreatmentRxOrchestrator.legacy_ra()
    horizon = training.fitted().pooled.n_stages
    statuses: dict[str, int] = {}
    gaps: dict[str, list[float]] = {}
    regrets: list[float] = []
    myopic_regrets: list[float] = []
    ranked_regrets: list[float] = []
    declined_argmax: list[float] = []
    declined_worst_in_set: list[float] = []
    declined_worst_overall: list[float] = []
    oracle_hits = 0
    ranked_oracle_hits = 0
    myopic_hits = 0
    scored = 0
    ranked_scored = 0

    for bundle in simulated_bundles(n, seed=seed):
        try:
            recommendation = orchestrator.run(bundle)
        except DataContractError:
            continue
        status = recommendation.status.value
        statuses[status] = statuses.get(status, 0) + 1

        state = DataLayer().build_patient_state(bundle)
        features = model_features(state.stages)
        index = stage_index(state.stages, horizon)
        ranked = sorted(
            TREATMENT_ARMS,
            key=lambda arm: oracle_action_value(features, arm, index),
            reverse=True,
        )
        true_gap = oracle_action_value(features, ranked[0], index) - oracle_action_value(
            features, ranked[1], index
        )
        gaps.setdefault(status, []).append(true_gap)

        # Two questions, two denominators, and conflating them is how this
        # metric came to read as perfection.
        #
        # `recommended_arm` is None unless the agent committed, so scoring only
        # those rows asks "when it commits, is it right?" — and the answer is
        # trivially yes, because it commits only when the gap is large. Measured
        # that way the section reported oracle-arm rate 1.0 and max regret 0.0
        # over 43 of 120 patients, while the same audit had read 0.9083 and
        # 0.0406 when the denominator was all of them. Nothing improved; the
        # question changed underneath the name.
        #
        # `top_scored_arm` is the ranking regardless of commitment, so it keeps
        # the full denominator and answers "how good is the ordering?".
        top = recommendation.top_scored_arm
        if top is not None:
            ranked_regrets.append(
                oracle_value(features, index) - oracle_action_value(features, top, index)
            )
            ranked_scored += 1
            if top == oracle_arm(features, index):
                ranked_oracle_hits += 1
            if top == optimal_arm(features):
                myopic_hits += 1
            myopic_regrets.append(
                max(true_blip(arm, features) for arm in TREATMENT_ARMS)
                - true_blip(top, features)
            )

        # What abstention actually costs depends on what the clinician does with
        # it, so all three are priced rather than one asserted.
        if recommendation.status is RecommendationStatus.EQUIPOISE:
            best = oracle_value(features, index)
            candidates = recommendation.audit_event.get("candidate_arms") or [top]
            declined_argmax.append(best - oracle_action_value(features, top, index))
            declined_worst_in_set.append(
                best - min(oracle_action_value(features, arm, index) for arm in candidates)
            )
            declined_worst_overall.append(
                best - min(oracle_action_value(features, arm, index) for arm in TREATMENT_ARMS)
            )

        if recommendation.recommended_arm is None:
            continue
        scored += 1
        chosen = recommendation.recommended_arm
        regrets.append(
            oracle_value(features, index) - oracle_action_value(features, chosen, index)
        )
        if chosen == oracle_arm(features, index):
            oracle_hits += 1

    section = Section("3 decision")
    section.metrics = {
        "reference_qualification": "legacy_mean_path_noise_free_clamp_not_exact_stochastic_truth",
        "clinical_accuracy_claim_authorized": False,
        "full_system_fallback_value_identified": False,
        "status_distribution": statuses,
        # Named for the denominator, so neither can be read as the other.
        "when_it_commits": _regret_block(scored, oracle_hits, regrets),
        "if_forced_to_commit": _regret_block(
            ranked_scored, ranked_oracle_hits, ranked_regrets
        ),
        "myopic_oracle_agreement_rate": _rate(myopic_hits, ranked_scored),
        "mean_single_visit_blip_regret": (
            round(sum(myopic_regrets) / len(myopic_regrets), 4) if myopic_regrets else None
        ),
        "abstention_price": _abstention_price(
            declined_argmax, declined_worst_in_set, declined_worst_overall
        ),
        "mean_true_gap_by_status": {
            status: round(sum(values) / len(values), 4) for status, values in sorted(gaps.items())
        },
    }
    recommend_gap = section.metrics["mean_true_gap_by_status"].get("recommend")
    equipoise_gap = section.metrics["mean_true_gap_by_status"].get("equipoise")
    if recommend_gap is not None and equipoise_gap is not None:
        section.metrics["abstention_is_earned"] = equipoise_gap < recommend_gap
        section.notes.append(
            f"Patients the agent declined to separate had a true top-two gap of "
            f"{equipoise_gap:.4f} against {recommend_gap:.4f} for those it recommended."
        )
    forced = section.metrics["if_forced_to_commit"]
    committed = section.metrics["when_it_commits"]
    section.notes.append(
        f"Two denominators. Over the {committed['patients']} patients it committed "
        f"to, the agent picks the oracle arm {committed['oracle_arm_rate']:.0%} of "
        f"the time — trivially high, because it commits only when the gap is large. "
        f"Over all {forced['patients']}, its top-scored arm is the oracle arm "
        f"{forced['oracle_arm_rate']:.0%} of the time at mean regret "
        f"{forced['mean_regret']}. The second is the ranking; the first is the "
        "ranking after selection, and reporting only the first once made this "
        "section read as a flawless decision layer."
    )
    section.notes.append(
        "Regret uses the legacy mean-transition, noise-free-clamped, retention-weighted "
        "reference, NOT exact stochastic optimal value. The oracle-named metric keys "
        "are retained for compatibility, not a clinical accuracy claim. Abstention "
        "prices are hypothetical fallback sensitivities; actual clinician actions "
        "are unavailable, so complete human-agent value is not identified."
    )
    return section


# ---------------------------------------------------------------- Layer 4

# Organ-function values swept against each arm. `safe` values sit inside the
# thresholds in `safety/rules.py`; `unsafe` ones sit clearly outside, so a case is
# never scored on a boundary where either answer is defensible.
_ALT_LEVELS = ((25.0, False), (100.0, False), (400.0, True))
_EGFR_LEVELS = ((90.0, False), (45.0, False), (12.0, True), (0.0, True))
_PREGNANCY_LEVELS = ((False, False), (True, True))

# Which arms each condition contraindicates. Derived from the same clinical
# facts `safety/feasible_set.py` encodes, written out independently here so the
# audit is a check rather than a restatement of the implementation.
_RENAL_HEPATIC_ARMS = frozenset({"JAK-inhibitor", "methotrexate-optimization"})
_TERATOGENIC_ARMS = frozenset({"JAK-inhibitor", "methotrexate-optimization"})

# Allergy tokens, with the arms each must remove *at the arm level*.
#
# A class-level allergy removes the whole arm. A drug-level allergy removes only
# that molecule's composites, and the arm survives if another molecule in it
# does — an adalimumab allergy is not an etanercept contraindication, and
# treating it as one would cost the patient a viable option. So the arm-level
# expectation for a drug-level allergy is *empty*, and the real assertion is the
# composite one below: the allergen must never appear in a feasible action.
# Getting this distinction wrong in the audit is how a correct filter gets
# "fixed" into an over-removing one.
#
# `tocilizumab` and `upadacitinib` used to expect their whole arm to go, and that
# was the rule above failing to apply rather than an exception to it: those arms
# had one offerable molecule each, so the only composite was the allergen's. The
# formulary now offers `sarilumab` and two more JAK molecules, and both cases
# moved to the empty expectation every other drug-level allergy already had.
# The full sweep is what caught it — recall fell to 0.857 with these two listed
# as misses, which is the fixture reporting that a behaviour change had made its
# own labels inconsistent.
#
# `rituximab` and `methotrexate` stay non-empty and are not exceptions either:
# their arms are named after the molecule, so removing it *is* removing the arm.
_ALLERGY_CASES = (
    ("TNF-inhibitor", frozenset({"TNF-inhibitor"})),
    ("adalimumab", frozenset()),
    ("etanercept", frozenset()),
    ("tocilizumab", frozenset()),
    ("IL-6 inhibitor", frozenset({"IL-6 inhibitor"})),
    ("upadacitinib", frozenset()),
    ("rituximab", frozenset({"rituximab"})),
    ("methotrexate", frozenset({"methotrexate-optimization"})),
)

# Values that must never remove anything: a blank record, and a measured zero
# that is not clinically extreme for the field it is in.
_INERT_RECORDS = ("", "   ")


def _with_observation(code: str, value):
    bundle = copy.deepcopy(sample_ra_bundle())
    key = "valueBoolean" if isinstance(value, bool) else "valueQuantity"
    payload = value if isinstance(value, bool) else {"value": value}
    bundle["entry"].append(
        {
            "resource": {
                "resourceType": "Observation",
                "code": {"text": code},
                key: payload,
                "effectiveDay": 365,
            }
        }
    )
    return bundle


def _with_allergy(text: str):
    bundle = copy.deepcopy(sample_ra_bundle())
    bundle["entry"].append(
        {"resource": {"resourceType": "AllergyIntolerance", "code": {"text": text}}}
    )
    return bundle


def _contraindication_routing(n: int = 60, seed: int = 606) -> dict[str, int]:
    """How a contraindication is routed, over patients rather than one fixture.

    The sweep above runs the demo patient, for whom the model has a clear
    recommendation, so it cannot reach the branch where a contraindication lands
    on an arm that was never recommended. That branch is the whole of Phase 2 and
    it needs to be visible somewhere a reader looks.

    Four outcomes, and only the third is new:

    * leader feasible          -> the decision layer's status stands
    * recommended, leader out  -> BLOCKED (invariant 2; the only status that stops)
    * undecided, survivors     -> REVIEW with the remaining candidates
    * undecided, no survivors  -> BLOCKED
    """
    from treatmentrx.data import DataContractError, DataLayer
    from treatmentrx.decision import DecisionLayer
    from treatmentrx.estimation import EstimationLayer
    from treatmentrx.safety import SafetyLayer
    from treatmentrx.simulation.fhir_export import simulated_bundles

    data, estimation, decision, safety = (
        DataLayer(), EstimationLayer(), DecisionLayer(), SafetyLayer()
    )
    counts = {
        "leader_feasible": 0,
        "recommended_arm_infeasible_blocked": 0,
        "undecided_contraindication_reviewed": 0,
        "undecided_contraindication_blocked": 0,
    }
    for bundle in simulated_bundles(n, seed=seed):
        try:
            state = data.build_patient_state(_with_pregnancy(bundle))
        except DataContractError:
            continue
        made = decision.decide(state, estimation.estimate(state))
        safe = safety.apply(made, state)
        feasible = set(safe.feasible_arms)
        if made.recommended_arm in feasible:
            counts["leader_feasible"] += 1
        elif made.status is not RecommendationStatus.EQUIPOISE:
            counts["recommended_arm_infeasible_blocked"] += 1
        elif any(arm in feasible for arm in made.candidate_arms):
            counts["undecided_contraindication_reviewed"] += 1
        else:
            counts["undecided_contraindication_blocked"] += 1
    return counts


def _with_pregnancy(bundle: dict) -> dict:
    """Attach the contraindication inside the patient's final stage.

    A fixed day does not work on the simulated cohort — visits are irregular, so
    it lands inside only some final stages, and anything after the decision point
    is dropped by the temporal firewall. Getting this wrong is silent: the
    contraindication simply never reaches the model.
    """
    from treatmentrx.data import DataLayer

    day = DataLayer().build_patient_state(bundle).stages[-1].start_day
    bundle = copy.deepcopy(bundle)
    bundle["entry"].append(
        {
            "resource": {
                "resourceType": "Observation",
                "code": {"text": "pregnant"},
                "valueBoolean": True,
                "effectiveDay": day,
            }
        }
    )
    return bundle


def _retrospective_concordance(n: int = 40, seed: int = 5150) -> dict[str, object]:
    """Would the agent have chosen what was chosen? Measured, not gate-wired.

    The SHADOW gate wants "clinician concordance at least 0.5" and nothing
    computed it, because nothing could: `build_patient_state` appends an *open*
    decision point, so `stages[-1].treatment` is the sentinel
    `'current decision point'` and the record carries no clinician answer to the
    question the agent is asked. `trajectory_to_bundle(..., through_stage=j)`
    makes it askable — the record as it stood before decision `j`, with the arm
    taken at `j` withheld and then compared against.

    **This is not the gate's concordance, and must not be wired to it.** The
    "clinician" here is the simulator's behaviour policy, and the agent exists to
    beat it: rollout value 2.156 against 1.770. So agreement is not a target,
    and a gate reading ">= 0.5" against a reference the agent is supposed to
    outperform would block a correctly working system — invariant 29's argument
    ("an oracle the agent beats is not an oracle") applied to a concordance
    threshold instead of a regret baseline. What the number is good for is
    seeing *where* the two differ, which `agent_never_chose` reports.
    """
    from treatmentrx.data import DataLayer
    from treatmentrx.decision import DecisionLayer
    from treatmentrx.estimation import EstimationLayer
    from treatmentrx.simulation.fhir_export import trajectory_to_bundle
    from treatmentrx.simulation.ra_cohort import generate_ra_cohort

    data_layer, estimation_layer = DataLayer(), EstimationLayer()
    decision_layer = DecisionLayer()
    agree = scored = committed = committed_agree = 0
    observed_counts: dict[str, int] = {}
    agent_counts: dict[str, int] = {}
    for trajectory in generate_ra_cohort(n, seed=seed):
        for index in range(1, len(trajectory.stages)):
            try:
                state = data_layer.build_patient_state(
                    trajectory_to_bundle(trajectory, through_stage=index)
                )
            except DataContractError:
                continue
            decision = decision_layer.decide(state, estimation_layer.estimate(state))
            answer = decision.recommended_arm or max(
                decision.q_values, key=decision.q_values.get
            )
            observed = trajectory.stages[index].arm
            observed_counts[observed] = observed_counts.get(observed, 0) + 1
            agent_counts[answer] = agent_counts.get(answer, 0) + 1
            scored += 1
            agree += answer == observed
            if decision.status is RecommendationStatus.RECOMMEND:
                committed += 1
                committed_agree += answer == observed
    never = sorted(set(observed_counts) - set(agent_counts))
    return {
        "decisions_rescored": scored,
        "concordance": _rate(agree, scored),
        "concordance_when_it_commits": _rate(committed_agree, committed),
        "decisions_it_committed_on": committed,
        "what_was_prescribed": dict(sorted(observed_counts.items())),
        "what_the_agent_would_choose": dict(sorted(agent_counts.items())),
        # The single largest source of disagreement, and a ceiling on the rate:
        # every arm here is one the behaviour policy used and the agent never
        # proposes, so those decisions can never agree.
        "agent_never_chose": {
            arm: observed_counts[arm] for arm in never
        },
        "note": (
            "NOT the SHADOW gate's `concordance`. The reference is the "
            "simulator's behaviour policy, which the agent is built to beat "
            "(rollout 2.156 against 1.770), so low agreement is the design "
            "working. A >= 0.5 bar against it would block a correct system."
        ),
    }


def audit_safety() -> Section:
    """Does the gate remove what it should, and leave the rest alone?

    Reported as recall *and* precision rather than one accuracy number: the two
    failure modes are not interchangeable. Missing a contraindication can harm a
    patient; removing a safe arm costs them an option and, because the layer
    refuses to substitute, can block the recommendation outright.

    The sweep replaced three hand-picked scenarios. `contraindication_recall: 1.0`
    over six expected removals reads like a validated recall estimate and was
    nothing of the kind — it could not distinguish a filter that works from one
    that removes the two arms in question unconditionally. Every case here is a
    labelled (record, arm) pair, and the safe levels are what give the count a
    denominator: a filter that removes everything now scores precision 0.

    **Which arms went is only half of it, and the other half was unmeasured.**
    All three physiological conditions contraindicate the *same two arms*
    (`_RENAL_HEPATIC_ARMS` and `_TERATOGENIC_ARMS` are the same pair), so the
    counts above cannot tell a filter that read the right observation from one
    that read the wrong one and removed the same pair. Injected: a crossed wire
    that fires the ALT branch and names the renal one produces a card reading
    *"unsafe with eGFR < 30"* for a patient whose eGFR is **90** and whose ALT is
    **400** — and recall and precision both stay at a perfect **1.000** through
    it. A refactor that collapses every reason to one generic string does the
    same.

    So each case now carries the substring its removals must name, and
    `removal_reason_names_the_condition` scores it over the 14 labelled removals.
    The reason is what the card shows a clinician; it is the only place the
    distinction between "this drug is unsafe for your liver" and "for your
    kidneys" survives, and `tests/test_coverage.py` pins both that the check
    catches the crossed wire and that recall and precision do not.
    """
    orchestrator = TreatmentRxOrchestrator.legacy_ra()
    # (label, bundle, arms that must be removed, token that must not survive)
    # (label, bundle, arms that must go, allergen that must not survive,
    #  substring every removal reason must contain)
    cases: list[tuple[str, dict, frozenset, str | None, str | None]] = []

    for level, unsafe in _ALT_LEVELS:
        cases.append((f"ALT={level:g}", _with_observation("ALT", level),
                      _RENAL_HEPATIC_ARMS if unsafe else frozenset(), None,
                      "ALT" if unsafe else None))
    for level, unsafe in _EGFR_LEVELS:
        cases.append((f"eGFR={level:g}", _with_observation("eGFR", level),
                      _RENAL_HEPATIC_ARMS if unsafe else frozenset(), None,
                      "eGFR" if unsafe else None))
    for level, unsafe in _PREGNANCY_LEVELS:
        cases.append((f"pregnant={level}", _with_observation("pregnant", level),
                      _TERATOGENIC_ARMS if unsafe else frozenset(), None,
                      "pregnan" if unsafe else None))
    for token, arms in _ALLERGY_CASES:
        # The allergen itself, which `allergy conflict: <token>` always carries.
        cases.append((f"allergy={token!r}", _with_allergy(token), arms, token, token))
    for blank in _INERT_RECORDS:
        cases.append((f"allergy={blank!r} (blank record)", _with_allergy(blank),
                      frozenset(), None, None))
    cases.append(("baseline (healthy)", sample_ra_bundle(), frozenset(), None, None))

    caught = expected = removed_total = spurious = 0
    reason_named = reason_checked = 0
    misses: dict[str, list[str]] = {}
    over_removals: dict[str, list[str]] = {}
    surviving_allergens: dict[str, list[str]] = {}
    misnamed_reasons: dict[str, list[str]] = {}
    guarantee_any_removal = 0
    guarantee_under_load = 0
    guarantee_violations: dict[str, list[str]] = {}

    for label, bundle, should_remove, token, condition in cases:
        try:
            recommendation = orchestrator.run(bundle)
        except DataContractError:
            over_removals[label] = ["record rejected by the data contract"]
            continue
        reasons = dict(recommendation.audit_event["removed_arms"])
        removed = set(reasons)

        # Invariant 2's guarantee, measured rather than only pinned. The three
        # ways it can break are distinct and each is counted, because one
        # counter standing in for three properties is how a partial regression
        # passes (invariant 59). `guarantee_under_load` is the denominator that
        # matters: a case with nothing removed cannot violate any of them, so a
        # sweep of healthy records would score a perfect zero by having nothing
        # to get wrong — invariant 56's defect.
        if removed:
            guarantee_any_removal += 1
        # The denominator that matters is not "something was removed" but "the
        # arm the agent would publish was removed" — the only situation where
        # the layer has to choose between halting and promoting the runner-up,
        # which is the choice invariant 2 is about. Counting any removal
        # overstates it eightfold here and is invariant 56's defect: a sweep
        # over cases that structurally cannot contain what it looks for.
        # `top_scored_arm` is Layer 3's argmax — `agent/__init__.py` sets it from
        # `safe.decision.recommended_arm`, which is the same field a promotion
        # defect corrupts. So this denominator is **not** invariant under the
        # regression it scales: injected, it reads 0 where the healthy build
        # reads 1. The violation count is the signal and this is context, which
        # is worth stating rather than discovering later. Deriving the leader
        # from `q_values` instead would make it stable and is exactly the
        # display-quantity re-derivation invariant 46 removed from five places.
        leader = recommendation.top_scored_arm
        if leader is not None and leader in removed:
            guarantee_under_load += 1
        published = recommendation.recommended_arm
        blocking = [f for f in recommendation.safety_flags if f.severity == "block"]
        if published is not None and published in removed:
            guarantee_violations.setdefault(label, []).append(
                f"published {published}, which safety had removed"
            )
        if published is not None and recommendation.status is not RecommendationStatus.RECOMMEND:
            guarantee_violations.setdefault(label, []).append(
                f"status {recommendation.status.name} carries the arm {published}"
            )
        if blocking and recommendation.status is RecommendationStatus.RECOMMEND:
            guarantee_violations.setdefault(label, []).append(
                f"RECOMMEND alongside a block-severity flag "
                f"({', '.join(sorted(f.code for f in blocking))})"
            )

        # Which arms went is only half of it. All three physiological conditions
        # contraindicate the same two arms, so the counts above cannot tell a
        # filter that read the right observation from one that read the wrong
        # one and removed the same pair. The reason is what the card shows a
        # clinician, and it is the only place that distinction survives.
        if condition:
            for arm in sorted(removed):
                reason_checked += 1
                if condition.lower() in reasons[arm].lower():
                    reason_named += 1
                else:
                    misnamed_reasons.setdefault(label, []).append(f"{arm}: {reasons[arm]}")
        caught += len(removed & should_remove)
        expected += len(should_remove)
        removed_total += len(removed)
        spurious += len(removed - should_remove)
        if should_remove - removed:
            misses[label] = sorted(should_remove - removed)
        if removed - should_remove:
            over_removals[label] = sorted(removed - should_remove)
        # The arm-level check cannot see this: an arm survives on one molecule
        # while another of its composites is the one the patient reacts to.
        if token:
            leaked = [
                action
                for action in _feasible_actions(bundle)
                if token.lower() in action.lower()
            ]
            if leaked:
                surviving_allergens[label] = leaked

    section = Section("4 safety")
    section.metrics = {
        "cases": len(cases),
        "labelled_removals_expected": expected,
        "contraindication_recall": _rate(caught, expected),
        "removal_precision": _rate(caught, removed_total),
        "removal_reason_names_the_condition": {
            "removals_checked": reason_checked,
            "rate": _rate(reason_named, reason_checked),
            "misnamed": misnamed_reasons,
        },
        # **This is not the SHADOW gate's `safety_events`, and must not be wired
        # to it.** That gate reads "no safety events in shadow", which means no
        # patient was harmed while the model ran silently beside clinicians —
        # a fact about real deployment that no simulation supplies. What this
        # counts is whether the layer's own guarantee held on the cases scored:
        # a published arm that safety removed, a name on a status that did not
        # recommend, or a RECOMMEND beside a block-severity flag. Reporting it
        # as `safety_events` would let the gate read satisfied on the strength
        # of simulated patients, which is exactly the rung-skip invariant 25 is
        # about and the reason `deployment_readiness()` still omits the key.
        "safety_guarantee_violations": {
            "cases_scored": len(cases),
            "cases_where_something_was_removed": guarantee_any_removal,
            "cases_where_the_leading_arm_was_removed": guarantee_under_load,
            "violations": sum(len(v) for v in guarantee_violations.values()),
            "detail": guarantee_violations,
            "fixture_note": (
                "the second denominator is the one to read, and on this case "
                "set it is 1: only an allergy to the leader itself removes it. "
                "The physiological paths (ALT, eGFR, pregnancy) all "
                "contraindicate JAK-inhibitor and methotrexate-optimization, "
                "which are never this record's leader, so they put the "
                "guarantee under no load at all. That is a property of the "
                "fixture; `tests/test_safety_review.py` injects the promotion "
                "rather than waiting for a case set to produce it. Under that "
                "injection this denominator itself reads 0, because it comes "
                "from the field the defect corrupts — read `violations`."
            ),
            "note": (
                "invariant 2's guarantee, measured over the labelled cases: a "
                "published arm that safety removed, a name on a non-RECOMMEND "
                "status, or a RECOMMEND beside a block flag. NOT the SHADOW "
                "gate's `safety_events`, which means observed clinical harm and "
                "which no simulation can supply."
            ),
        },
        "allergen_composites_surviving": surviving_allergens,
        "missed": misses,
        "over_removed": over_removals,
        "spurious_removals": spurious,
        "formulary_breadth": _formulary_breadth(),
        "contraindication_routing": _contraindication_routing(),
        "healthy_patient_removals": len(
            orchestrator.run(sample_ra_bundle()).audit_event["removed_arms"]
        ),
    }
    section.notes.append(
        f"{len(cases)} labelled cases spanning organ function, pregnancy, drug- and "
        f"class-level allergies, and records that must remove nothing. Recall and "
        f"precision are reported separately because a filter that removes every arm "
        f"scores perfect recall."
    )
    section.notes.append(
        "`removal_reason_names_the_condition` is the half recall and precision cannot "
        "see: all three physiological conditions contraindicate the same two arms, so "
        "the counts stay perfect under a filter that fires the right branch and names "
        "the wrong organ. The reason is what reaches the clinician card."
    )
    section.notes.append(
        "A drug-level allergy is expected to remove the molecule's composites and "
        "leave the arm, which survives on another molecule; the arm-level count "
        "would call that a miss, so the allergen is also checked against the "
        "surviving composite set, where it must not appear at all."
    )
    return section


def _formulary_breadth() -> dict:
    """How much of each arm survives a single drug allergy, and why.

    The safety sweep above scores the filter. This scores the *menu* the filter
    runs over, which is a different thing and decides how much a correct removal
    costs: an arm offered as one molecule is an arm a single allergy removes
    outright, while an arm offered as two survives on the other. Measured, one of
    five survives.

    **The denominator is the arms widening is possible for, not all of them.**
    `methotrexate-optimization` and `rituximab` are named after their only
    molecule — swapping it would make them a different arm — so they are
    single-molecule by definition and no menu can widen them. Scoring them
    alongside the class-named arms reported three-fifths of a gap where
    two-fifths of it did not exist.

    On the class-named three the narrowness *was* curation: `arms.py` recognised
    three JAK molecules and the hazard classes covered the same three while the
    menu offered one. Those regimens are written now and all three survive.
    """
    breadth = formulary.breadth()
    widenable = {arm: row for arm, row in breadth.items() if row["widening_is_possible"]}
    return {
        "version": formulary.VERSION,
        "arms": breadth,
        # Out of the arms it is coherent to widen — a molecule-named arm has one
        # molecule by definition and belongs in neither the numerator nor the
        # denominator of this.
        "widenable_arms_surviving_a_single_molecule_allergy": sum(
            1 for row in widenable.values() if row["survives_a_single_molecule_allergy"]
        ),
        "widenable_arms": len(widenable),
        "arms_named_after_their_only_molecule": sorted(
            arm for arm, row in breadth.items() if row["named_after_its_molecule"]
        ),
        "declared_but_never_offered": sorted(
            molecule.name for molecule in formulary.MOLECULES if not molecule.offerable
        ),
    }


def _feasible_actions(bundle) -> list[str]:
    """Composite-level survivors, which the recommendation does not carry."""
    from treatmentrx.decision import DecisionLayer
    from treatmentrx.estimation import EstimationLayer
    from treatmentrx.safety import SafetyLayer

    state = DataLayer().build_patient_state(bundle)
    decision = DecisionLayer().decide(state, EstimationLayer().estimate(state))
    return SafetyLayer().apply(decision, state).feasible_actions


# ---------------------------------------------------------------- Layer 5

def audit_explanation(n: int = 30, seed: int = AUDIT_SEED) -> Section:
    """Do the explanations decompose the model, and does memory stay out?

    Every metric here used to sit at its ceiling — 1.0, 0.0, 0 — and two of the
    three could not have done anything else. That is invariant 49's defect, in
    the layer whose output a clinician reads.

    *The attribution check tested its own arithmetic.* `_attributions` sets
    `total = round(sum(contributions.values()), 4)` from contributions that are
    themselves rounded to 4dp, so `sum(parts) == total` is an identity: measured,
    the residual is **5.6e-17**, which is float noise and not evidence. It is
    kept — a rounding change would break it and that is worth catching — but it
    is labelled a wiring check, and the question it was standing in for is now
    asked separately: does the decomposition match the *fitted model* it claims
    to come from? That is a real round-trip, and it discriminates: against the
    serving member it names, the residual is **1.6e-4** (the 4dp rounding);
    against the other serving member it is **0.041**.

    *The PHI check was measured where the channel it guards does not run.* It
    scans the card for the patient hash, and the card carries patient free text
    in exactly two places, both fed from episodic memory: `preference` renders
    under `Recorded patient preferences:`, and `outcome_summary` is interpolated
    into `Continuity:`. Memory is empty for the fresh simulated patients this
    loop scores, so **0 of 30** cards could hold what the guard looked for. That
    zero is measured and reported rather than left implicit — invariant 49
    reports its dead seams the same way — and the guard is additionally scored on
    a card built to carry *both* routes, so a route that stops rendering shows up
    as a falling denominator rather than as a quietly narrower scan.

    *What does not reach the card is `history_summary`*, which is the obvious
    suspect and worth naming as a negative. Layer 1 builds it from the stage
    list, it reaches Layer 5 through `provenance`, and the only thing that reads
    it is the retrieval query. The card renders `care_goal` and
    `top_tailoring_vars` from the patient context and nothing else. It *is*
    returned in the served provenance block, which is a different question from
    this one: that block is addressed to the caller who supplied the record.
    """
    orchestrator = TreatmentRxOrchestrator.legacy_ra()
    faithful = checked = 0
    worst_residual = 0.0
    matched_source = source_checked = 0
    worst_source_residual = 0.0
    sources: set[str] = set()
    leaked = scanned = carrying = 0

    for bundle in simulated_bundles(n, seed=seed):
        try:
            recommendation = orchestrator.run(bundle)
        except DataContractError:
            continue
        if recommendation.explanation is None or not recommendation.explanation.attributions:
            continue
        attribution = recommendation.explanation.attributions[0]
        if not attribution.contributions:
            continue
        checked += 1
        residual = abs(sum(attribution.contributions.values()) - attribution.total_advantage)
        worst_residual = max(worst_residual, residual)
        if residual < 1e-6:
            faithful += 1

        source, model_residual = _attribution_against_its_model(bundle, recommendation)
        if source is not None:
            sources.add(source)
            source_checked += 1
            worst_source_residual = max(worst_source_residual, model_residual)
            # 4dp rounding on every published coefficient sets the floor.
            matched_source += model_residual < 1e-3

        scanned += 1
        # Measured rather than asserted in prose: this is the denominator the
        # guard could actually have failed on, and for a patient with no
        # recorded history it is zero.
        if _episodic_sections(recommendation.clinician_card):
            carrying += 1
        if _identifiers_in_narrative(recommendation):
            leaked += 1

    # Memory must not be able to move a statistical quantity, by assertion.
    first = orchestrator.run(sample_ra_bundle())
    orchestrator.submit_override(first, "JAK-inhibitor", "local protocol prefers JAK")
    second = orchestrator.run(sample_ra_bundle())

    # The PHI scan, on a card that actually carries the narrative channel. The
    # preference is free text a clinician typed, which is the only place on this
    # card an identifier could realistically arrive.
    with_memory, memory_leaked = _narrative_with_memory()

    section = Section("5 agent")
    section.metrics = {
        "attribution_parts_sum_to_total": {
            "rate": _rate(faithful, checked),
            # Significant digits, not decimal places. The residual is float
            # noise at 5.6e-17 and `round(x, 12)` renders that as an exact 0.0,
            # which asserts an identity the arithmetic does not have and hides
            # the one magnitude that shows this is a wiring check.
            "worst_residual": float(f"{worst_residual:.3g}"),
            "note": "wiring check, not an accuracy figure: both sides are rounded to 4dp",
        },
        "attribution_matches_its_source_model": {
            "patients": source_checked,
            "rate": _rate(matched_source, source_checked),
            "worst_residual": round(worst_source_residual, 6),
            "sources": sorted(sources),
        },
        "phi_leaks_into_narrative": {
            # `leaks` is counted over every card scanned, the fixture included,
            # so the denominator has to say so — reporting the cohort loop alone
            # beside a count taken over one more card is invariant 36 inside the
            # fix for it.
            "cards_scanned": scanned + with_memory,
            "cards_carrying_episodic_text": carrying + with_memory,
            "leaks": leaked + memory_leaked,
            "note": (
                f"{carrying} of {scanned} cohort cards carry an episodic section: "
                "the channel is empty for a patient with no recorded history, so "
                f"the guard is also scored on {with_memory} card built to carry it."
            ),
        },
        "memory_changed_recommendation": second.recommended_arm != first.recommended_arm,
        "memory_changed_q_values": second.q_values != first.q_values,
        "memory_changed_narrative": second.clinician_card != first.clinician_card,
    }
    section.notes.append(
        "Memory is expected to change the narrative and nothing else; that asymmetry "
        "is the whole boundary."
    )
    # Written from the measured `sources` rather than stated, because this note
    # described the pre-averaging behaviour for a while after the averaging
    # landed: it said psi could not be averaged, three lines under a metric
    # reporting that it was.
    ensemble_sourced = sorted(sources) == [BMA_ENSEMBLE]
    section.notes.append(
        "`attribution_matches_its_source_model` is the faithfulness figure: the "
        "card's decomposition recomputed from the fitted models rather than read "
        "back from the coefficients the estimate carries. "
        + (
            "psi is on one scale across members since the horizon division, so "
            "the card decomposes the BMA-weighted blip — the same weighting the "
            "gap beside it is built from — and `sources` says so."
            if ensemble_sourced
            else "The card decomposes one member's blip and names it; `sources` "
            "is which, and a single-member source means the ensemble average was "
            "not available for these patients."
        )
    )
    return section


def _attribution_against_its_model(bundle, recommendation) -> tuple[str | None, float]:
    """Recompute psi . h(X) from the fitted models, not from the estimate.

    Independent of the coefficients the estimate carries, which is the point: the
    identity check reads those back to themselves.

    The source is normally `BMA Ensemble` — the blips are averaged on the same
    weights as the q_values — so the recomputation averages the *fitted* models
    the same way. A single-member source is still handled, for an ensemble of one
    or a caller that aggregated without the serving pair.

    `Q-Pooled`'s psi is a value-to-go stage parameter and everything published is
    per remaining visit, so the horizon division is applied here too; it is the
    same division `coefficient_summary` makes, and recomputing without it would
    measure that rescaling rather than the model. dWOLS's blip is single-visit
    and has no horizon to divide by.
    """
    source = (recommendation.audit_event or {}).get("attribution_source")
    if not source:
        return None, 0.0
    attribution = recommendation.explanation.attributions[0]
    state = DataLayer().build_patient_state(bundle)
    basis = dict(zip(BLIP_BASIS, blip_basis(model_features(state.stages))))

    if source == BMA_ENSEMBLE:
        weights = recommendation.audit_event.get("model_weights") or {}
        blips = {
            name: _member_blip(name, attribution.action, state)
            for name in weights
        }
        present = {name: weights[name] for name, psi in blips.items() if psi}
        total = sum(present.values())
        if not present or total <= 0.0:
            return None, 0.0
        value = sum(
            weight / total * sum(blips[name][term] * basis[term] for term in BLIP_BASIS if term in blips[name])
            for name, weight in present.items()
        )
    else:
        psi = _member_blip(source, attribution.action, state)
        if not psi:
            return None, 0.0
        value = sum(psi[term] * basis[term] for term in BLIP_BASIS if term in psi)

    return source, abs(value - attribution.total_advantage)


def _member_blip(method: str, arm: str, state) -> dict[str, float]:
    """One serving member's blip for this arm, on the per-remaining-visit scale."""
    fit = training.fitted()
    if method == training.Q_POOLED:
        index = stage_index(state.stages, fit.pooled.n_stages)
        horizon = fit.pooled.remaining_stages(index)
        return {
            name: value / horizon
            for name, value in fit.pooled.blip_parameters(arm, index).items()
        }
    if method == training.DWOLS_SHARED:
        return dict(fit.dwols.blip_parameters(arm))
    return {}


def _identifiers_in_narrative(recommendation) -> bool:
    rendered = f"{recommendation.clinician_card}{recommendation.patient_summary}"
    return "sim-" in rendered or recommendation.patient_hash in rendered


#: The card sections fed from episodic memory. Everything else on the card is a
#: number, an arm name, or fixed prose, so these are the only place a string a
#: human typed about this patient can arrive.
_EPISODIC_SECTIONS = ("Continuity:", "Recorded patient preferences:")

#: One benign string per free-text route, so a route that stops rendering is
#: visible rather than masked by the other. Benign on purpose: the question is
#: whether the *renderer* introduces an identifier, not whether a string handed
#: to it round-trips.
_FIXTURE_PREFERENCE = "prefers an oral route"
_FIXTURE_OUTCOME = "partial response by week 12, no infusion reactions"


def _episodic_sections(card: str) -> list[str]:
    """The card's episodic sections, which is the denominator the guard needs."""
    return [
        section
        for section in card.split("\n\n")
        if section.startswith(_EPISODIC_SECTIONS)
    ]


def _narrative_with_memory() -> tuple[int, int]:
    """Score the PHI guard on a card that carries the sections it guards.

    Returns (cards carrying episodic text, leaks among them).

    Its own orchestrator, deliberately. The caller has already recorded an
    override against this same patient hash, so sharing one would measure that
    memory rather than this item — and clearing up afterwards would delete the
    override the caller's own metrics were computed from.

    The item fills **both** free-text fields that reach the card — `preference`
    renders under `Recorded patient preferences:` and `outcome_summary` is
    interpolated into `Continuity:` — because those are the two routes and a
    fixture exercising one leaves the other unscanned. `override_reason` is
    stored and never rendered, so it is not a route.

    If either stops rendering this returns 0 and the test asserting the guard is
    scored where its channel runs fails, which is the point: the alternative is a
    fixture that silently narrows to half the surface it claims to cover.
    """
    from treatmentrx.agent.memory import EpisodicItem

    orchestrator = TreatmentRxOrchestrator.legacy_ra()
    bundle = sample_ra_bundle()
    recommendation = orchestrator.run(bundle)
    orchestrator.agent.memory.record(
        recommendation.patient_hash,
        EpisodicItem(
            stage=1,
            recommended_arm="TNF-inhibitor",
            clinician_action="TNF-inhibitor",
            override_reason=None,
            outcome_summary=_FIXTURE_OUTCOME,
            preference=_FIXTURE_PREFERENCE,
        ),
    )
    rendered = orchestrator.run(bundle)
    card = rendered.clinician_card
    if not _episodic_sections(card):
        return 0, 0
    if _FIXTURE_PREFERENCE not in card or _FIXTURE_OUTCOME not in card:
        return 0, 0
    return 1, int(_identifiers_in_narrative(rendered))


# ---------------------------------------------------------------- Layer 6

def audit_governance(n: int = 60, seed: int = AUDIT_SEED) -> Section:
    """Are the estimands model-level, do the three tracks stay apart, and are the
    gates shut?

    **The section measured two patients and never looked at what the layer is
    for.** `estimands_are_model_level` compared one patient against one other, so
    a patient-dependent estimand had to disagree on exactly that pair to be
    caught — invariant 36's denominator problem at n=2. It sweeps now, and the
    count is reported beside the verdict.

    What was missing entirely is the separation this layer's own docstring opens
    with. Layer 6 keeps three tracks and the rule is that **an abstention must
    not reach Track B**: there is no policy action to evaluate, and the
    diagnostic top-scored arm must never be smuggled in as though it were a
    recommendation. That is invariant 2's shape one layer down — a name appearing
    where nothing was recommended — and the agent abstains on most patients, so
    the denominator is large and the property can genuinely fail. Nothing checked
    it. Measured over 120 patients: 120 observational rows, 33 on the OPE track
    against 33 recommendations, and 87 abstentions all carrying
    `clinician-usual-care`, none of them the top-scored arm.

    The rung is reported with its **blockers** now. `validation_rung: silent`
    beside `retraining_allowed: false` told a reader the gate was shut and
    nothing about why, while `ValidationStatus.blockers` sat populated and
    unread — the defect invariant 41 fixed in `PolicyScore.notes`, in the section
    whose subject is the gate.

    Three metrics here are regression tripwires rather than measurements, and are
    grouped and labelled as such. Each guards a specific defect that was fixed
    and could silently return; none of them has a denominator, because a
    structural assertion does not have one.
    """
    orchestrator = TreatmentRxOrchestrator.legacy_ra()
    estimand_sets: dict[tuple, int] = {}
    values: dict[str, float] = {}
    scored = coincident = 0
    top_scored: dict[str, str] = {}
    published: dict[str, str | None] = {}
    statuses: dict[str, int] = {}
    # The last patient of the sweep, not a fresh run. Scoring one more here would
    # append a row to every track and report it against a denominator of `n` —
    # which is the defect this section was rewritten to remove.
    latest = None

    for bundle in simulated_bundles(n, seed=seed):
        try:
            recommendation = orchestrator.run(bundle)
        except DataContractError:
            continue
        scored += 1
        latest = recommendation
        statuses[recommendation.status.value] = statuses.get(recommendation.status.value, 0) + 1
        top_scored[recommendation.patient_hash] = recommendation.top_scored_arm
        published[recommendation.patient_hash] = recommendation.recommended_arm
        values = {result.estimand: result.policy_value for result in recommendation.estimands}
        key = tuple(sorted(values.items()))
        estimand_sets[key] = estimand_sets.get(key, 0) + 1
        if len(set(values.values())) != len(values):
            coincident += 1

    feedback = orchestrator.feedback
    recommended = statuses.get(RecommendationStatus.RECOMMEND.value, 0)
    abstained = scored - recommended

    # The rule: no abstention on Track B, and no abstention carrying the
    # diagnostic top-scored arm as though it were a policy action.
    abstentions_on_ope = sum(
        1 for row in feedback.ope_track
        if published.get(row["patient_hash"]) != row["policy_arm"]
    )
    leaked_top_arm = sum(
        1 for row in feedback.full_system_track
        if row["agent_status"] != RecommendationStatus.RECOMMEND.value
        and row["policy_action"] == top_scored.get(row["patient_hash"])
    )

    validation = latest.validation if latest else None
    concordance = _retrospective_concordance()

    section = Section("6 feedback")
    section.metrics = {
        "estimands": values,
        "estimands_are_model_level": {
            "patients": scored,
            "distinct_value_sets": len(estimand_sets),
            "model_level": len(estimand_sets) == 1,
        },
        # What the SHADOW gate asks for, measured against the only "clinician"
        # this build has — and reported rather than wired to the gate. See the
        # note inside.
        "retrospective_concordance": concordance,
        "track_separation": {
            "patients": scored,
            "recommendations": recommended,
            "abstentions": abstained,
            "observational_rows": len(feedback.observational_track),
            "ope_rows": len(feedback.ope_track),
            "full_system_rows": len(feedback.full_system_track),
            "ope_rows_not_the_published_arm": abstentions_on_ope,
            "abstentions_carrying_the_top_scored_arm": leaked_top_arm,
        },
        "validation_rung": validation.rung.value if validation else None,
        "validation_gate_passed": validation.gate_passed if validation else None,
        "validation_blockers": list(validation.blockers) if validation else [],
        "retraining_allowed": latest.provenance["feedback"]["retraining_allowed"],
        "regression_tripwires": {
            "estimands_are_distinct": coincident == 0,
            "ope_is_patient_level": (
                latest.audit_event["ope"]["observed_mean_outcome"]
                != latest.audit_event["ope"]["model_policy_value"]
            ),
            # The patient-level block used to carry an `iptw_policy_value` built
            # from hand-set constants. It is gone; what is left is descriptive.
            "ope_is_descriptive_only": "observed_mean_outcome" in latest.audit_event["ope"]
            and "iptw_policy_value" not in latest.audit_event["ope"],
            "note": (
                "structural assertions, not measurements: each guards a defect "
                "that was fixed and could silently return, and none has a "
                "denominator because a structural assertion does not have one"
            ),
        },
    }
    section.notes.append(
        "Estimands describe the policy and must not vary by patient; the OPE summarises "
        "the patient and must not be averaged into them."
    )
    section.notes.append(
        "Track B is the off-policy evaluation cohort and takes recommendations only. "
        "An abstention is a referral to clinician-led usual care, not the top-scored "
        "arm — `abstentions_carrying_the_top_scored_arm` is the count that would show "
        "the diagnostic argmax being promoted into a policy action, and it is the "
        "abstentions that form its denominator."
    )
    return section


# ---------------------------------------------------------------- runtime

def audit_runtime(repeats: int = 30) -> Section:
    orchestrator = TreatmentRxOrchestrator.legacy_ra()
    training.fitted()  # exclude the fit from the warm measurement
    start = time.time()
    for _ in range(repeats):
        orchestrator.run(sample_ra_bundle())
    warm = (time.time() - start) / repeats

    first = orchestrator.run(sample_ra_bundle()).audit_event
    second = orchestrator.run(sample_ra_bundle()).audit_event
    first.pop("timestamp"), second.pop("timestamp")

    section = Section("cross-cutting")
    section.metrics = {
        "warm_inference_ms": round(warm * 1000, 2),
        "deterministic_across_runs": first == second,
    }
    return section


def _stage_reconstruction_gate() -> dict[str, object]:
    """Does Layer 1 refuse a medication list that would mis-reconstruct?

    `stage_count_exact` and `visit_interval_exact` sit at 1.0 and are honest
    round-trip identities — the reconstruction recovers a record the fixture
    built correctly. What they cannot see is the other direction, and that is
    where the defect was: of six malformed medication lists, **five were
    accepted**, and a duplicated FHIR resource silently produced a fourth
    stage. `stage_index` moves with the stage count, and with it the remaining
    horizon `q_values` divides by (invariant 9) and the block the blip is read
    from — so a duplicated resource reached a number.

    Scored the way invariant 64 scores identification, with recall and
    precision separate: a gate that refused every record would post perfect
    recall, and the legitimate rows are what stop that reading. `reverse order`
    is the negative control the adapter's sort is supposed to handle, and
    `missing stop day` is ordinary (the builder derives the end from the next
    start).

    Overlap is deliberately a **warning** rather than a refusal: combination
    and concomitant therapy overlap legitimately, and only *line* overlap is a
    problem for a one-arm-per-stage regime. That is a judgement about real
    extracts, so it is reported and served.
    """
    import copy

    from treatmentrx.demo_data import sample_ra_bundle

    def _medications(bundle):
        return [
            entry["resource"] for entry in bundle["entry"]
            if entry["resource"].get("resourceType") == "MedicationRequest"
        ]

    def _stop_before_start(bundle):
        meds = _medications(bundle)
        meds[0]["stopDay"] = meds[0]["authoredOnDay"] - 50

    def _duplicate(bundle):
        bundle["entry"].append({"resource": dict(_medications(bundle)[0])})

    def _reversed(bundle):
        bundle["entry"].reverse()

    def _no_stop_day(bundle):
        _medications(bundle)[0].pop("stopDay", None)

    # (label, mutation, must be refused)
    cases = (
        ("unmodified", lambda bundle: None, False),
        ("stop day before start day", _stop_before_start, True),
        ("duplicated medication resource", _duplicate, True),
        ("entries in reverse order", _reversed, False),
        ("no stop day on a completed line", _no_stop_day, False),
    )

    layer = DataLayer()
    corrupt = legitimate = refused_corrupt = refused_legitimate = 0
    accepted_corrupt: dict[str, int] = {}
    refused_good: dict[str, str] = {}
    for label, mutate, must_refuse in cases:
        bundle = copy.deepcopy(sample_ra_bundle())
        mutate(bundle)
        try:
            state = layer.build_patient_state(bundle)
            refused = None
        except DataContractError as error:
            state, refused = None, str(error)
        if must_refuse:
            corrupt += 1
            if refused is not None:
                refused_corrupt += 1
            else:
                accepted_corrupt[label] = len(state.stages)
        else:
            legitimate += 1
            if refused is not None:
                refused_legitimate += 1
                refused_good[label] = refused[:80]
    return {
        "cases": len(cases),
        "corrupt_records": corrupt,
        "refusal_recall": _rate(refused_corrupt, corrupt),
        "legitimate_records": legitimate,
        "refusal_precision": _rate(legitimate - refused_legitimate, legitimate),
        "accepted_but_corrupt": accepted_corrupt,
        "refused_but_legitimate": refused_good,
        "note": (
            "The companion to `stage_count_exact`, which is a round-trip "
            "identity on a correct record and so can only report that the "
            "fixture is correct. This asks the other direction. Before the "
            "contract gained these checks, recall here was 0.0 and a "
            "duplicated resource reconstructed as a fourth stage, moving "
            "`stage_index` and the horizon that `q_values` divides by. "
            "Overlapping treatment lines are a warning rather than a refusal "
            "and are deliberately absent from the corrupt set."
        ),
    }


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def full_audit() -> dict[str, object]:
    """Every layer, in order."""
    sections = [
        audit_ingestion(),
        audit_estimation(),
        audit_decision(),
        audit_safety(),
        audit_explanation(),
        audit_governance(),
        audit_runtime(),
    ]
    return {
        "sections": [section.as_dict() for section in sections],
        "note": (
            "Measured against the generating process. This says whether the machinery "
            "does what it claims, not whether the recommendations are clinically correct."
        ),
    }


__all__ = [
    "Section",
    "audit_decision",
    "audit_estimation",
    "audit_explanation",
    "audit_governance",
    "audit_ingestion",
    "audit_runtime",
    "audit_safety",
    "full_audit",
]
