"""The single-cohort integrated pipeline end to end, beside the serving path.

Earlier qualifications scored components on fixed panels. This evaluates
an estimator candidate on fresh assessment histories: one cohort of N patients, the policy
learned on it (`same_data`, `POLICY_REUSE_REPLICATION_RESULTS_20261012.md`),
target-only retention, B=40 with t(39), and all three decisions. It is scored on
assessment patients whose histories come from the same world, not on a panel.

The serving path (the actual orchestrator) is refitted on the **same** cohort
and scored on the same stage-1 and stage-2 patients. Serving has no stage-0
service, so stage 0 is the candidate's alone. The two pipelines declare
different continuation targets before the final visit: the integrated model
estimates the value of its own frozen learned policy, while serving has been
scored against an optimal continuation (`pipeline_validation.py`). Serving is
therefore scored against both that optimal reference and its own frozen greedy
`Q-Pooled` continuation. At the final visit no continuation is involved and
both pipelines share one exact reference.

Stress worlds change the target cohort's dropout (`retention_worlds`). Worlds
that change only an auxiliary source are identical to baseline for a
target-only pipeline and are not run. Research only: the serving process,
its defaults and its outputs are unchanged, and nothing is promoted.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import combinations
import json
import math
import random
import sys

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.inference import normal_critical_value, simultaneous_alpha, student_t_critical_value
from treatmentrx.estimation.integrated_continuation import shared_raw_q
from treatmentrx.feedback import integrated_continuation_study as continuation
from treatmentrx.feedback import policy_reuse as pr
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback import stage_retention_study
from treatmentrx.feedback.stage_zero_numerics import CompiledJointPaths
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.feedback.research_checks import numerical_checks, recommendation_metrics
from treatmentrx.feedback.study_seeds import DEPLOYMENT_BLOCK, EXPOSED_DEPLOYMENT_BLOCK, validate_namespace
from treatmentrx.feedback.terminal_inference import _mean_se, _quantile, _sd
from treatmentrx.simulation import retention_worlds
from treatmentrx.simulation.fhir_export import trajectory_to_bundle

VERSION = "deployment-pipeline-v2"
WORLDS = ("baseline", "stage_shift", "group_violation")
METHODS = ("integrated_complete", "integrated_retained_full", "integrated_retained_stage")
TARGETS = {"integrated_complete": qr.COMPLETE_FOLLOWUP, "integrated_retained_full": qr.RETAINED,
           "integrated_retained_stage": qr.RETAINED}
STAGES = (0, 1, 2)
SERVING_STAGES = (1, 2)
SERVING_REFERENCES = ("optimal", "matched")
BLOCK = DEPLOYMENT_BLOCK
WORLD_STRIDE = 2000
PROTECTED_BLOCKS = pr.PROTECTED_BLOCKS+pr.CONSUMED_BY_V1+pr.CONSUMED_BY_V2+tuple(pr.BLOCKS_3.values())+(EXPOSED_DEPLOYMENT_BLOCK,)
PREDICTIONS = {
    "D1_candidate_baseline_coverage_at_least_every_stage": .93,
    "D2_candidate_minus_serving_optimal_stage1_complete_at_least": .20,
    "D3_serving_matched_stage1_complete_below": .85,
    "D4_candidate_final_stage_complete_at_least": .93,
    "D5_stage_shift_full_below_somewhere_in_stages_0_1": .90,
    "D5_stage_shift_stage_model_at_least_stages_0_1": .93,
    "D6_group_violation_full_at_least_every_stage": .93,
    "D7_complete_at_least_every_world_and_stage": .93,
    "D8_candidate_baseline_below_margin_at_most": 0}


def protocol(datasets=40, size=800, profiles_per_stage=8, assessment_pool=200, bootstrap_replicates=40,
             reference_draws=8000, joint_paths=512, audit_paths=4096, audit_datasets=3, integration_nodes=64,
             minimum_benefit=.02, worlds=WORLDS, block=BLOCK, purpose="study"):
    validate_namespace(block, purpose)
    for key, value in (("datasets", datasets), ("profiles_per_stage", profiles_per_stage),
                       ("bootstrap_replicates", bootstrap_replicates), ("reference_draws", reference_draws),
                       ("integration_nodes", integration_nodes)):
        if type(value) is not int or value < 2:
            raise ValueError(f"{key} must be an integer of at least 2")
    if (type(size) is not int or size < 200 or 10*datasets >= WORLD_STRIDE or not worlds
            or any(w not in WORLDS for w in worlds) or list(worlds) != [w for w in WORLDS if w in worlds]
            or type(joint_paths) is not int or joint_paths % 2 or joint_paths < 16 or audit_paths <= joint_paths
            or type(audit_datasets) is not int or not 0 <= audit_datasets <= datasets
            or type(assessment_pool) is not int or assessment_pool < 6*profiles_per_stage):
        raise ValueError("Known worlds in canonical order, an in-block dataset count and a finer audit rule required")
    if any(block <= old+19999 and block+19999 >= old for old in PROTECTED_BLOCKS):
        raise ValueError("Deployment block overlaps consumed or reserved data")
    alpha = simultaneous_alpha(6)
    base = pr.protocol_v3()
    return {"version": VERSION, "scope": "estimator_screen_with_separate_operational_gate_audit",
            "purpose": purpose, "candidate_outcome_calibration": "unavailable",
            "candidate_operational_release": False,
            "recommendation_scope": "unconstrained_statistical_potential_not_served_actions",
            "clinical_release": False, "confirmatory": False, "worlds": list(worlds), "block": block,
            "world_stride": WORLD_STRIDE, "size": size, "datasets": datasets,
            "profiles_per_stage": profiles_per_stage, "assessment_pool": assessment_pool,
            "assessment": "world_trajectories_stage0_baseline_stage1_and_2_exported_through_that_stage",
            "methods": list(METHODS), "stages": list(STAGES), "serving_stages": list(SERVING_STAGES),
            "bootstrap_replicates": bootstrap_replicates, "reference_draws": reference_draws,
            "joint_paths": joint_paths, "audit_paths": audit_paths, "audit_datasets": audit_datasets,
            "integration_nodes": integration_nodes, "policy_learning": base["policy_learning"],
            "design": "same_data", "bootstrap": "cohort_resampled_policy_held_fixed",
            "retention": "target_only_full_pooled_and_stage_intercept",
            "prior_tnf_transition": "cumulative_exposure_rule",
            "serving": "orchestrator_refit_on_same_cohort_training_generator_patched_in_worker",
            "serving_references": {"optimal": "optimal_unconstrained", "matched": "frozen_q_pooled_greedy"},
            "retention_probability_floor": base["retention_probability_floor"],
            "observation_window_id": base["observation_window_id"],
            "retention_stage_response_penalty": base["retention_stage_response_penalty"],
            "integration_contrast_budget": .001, "reference_error_budget": .002,
            "reference_halfwidth_multiplier": 3.5, "minimum_benefit": minimum_benefit,
            "alpha_per_pair": alpha, "normal_critical": normal_critical_value(alpha),
            "t_critical": student_t_critical_value(alpha, bootstrap_replicates-1),
            "predictions": dict(PREDICTIONS)}


def dataset_seed(world, index, config):
    return config["block"]+WORLD_STRIDE*WORLDS.index(world)+10*index


def assessment(world, index, config):
    """Stage-0 profiles from fresh baselines; stage-1/2 bundles exported through that stage.

    Disjoint trajectories per stage, taken in generation order, so selection
    never looks at outcomes beyond the assessed decision.
    """
    k = config["profiles_per_stage"]
    pool = retention_worlds.cohort(config["assessment_pool"], dataset_seed(world, index, config)+2, world)
    stage0 = [(0, dict(t.stages[0].features), None) for t in pool[:k]]
    rest = pool[k:]
    stage1 = [t for t in rest if len(t.stages) >= 2][:k]
    used = {id(t) for t in stage1}
    stage2 = [t for t in rest if len(t.stages) == 3 and id(t) not in used][:k]
    if len(stage1) < k or len(stage2) < k:
        raise ValueError("Assessment pool too small for the declared profiles per stage")
    return stage0+[(1, None, trajectory_to_bundle(t, through_stage=1)) for t in stage1] \
        + [(2, None, trajectory_to_bundle(t, through_stage=2)) for t in stage2]


def _world(world):
    return qr.World(retention_scenario=world)


def _pairs_reference(features, stage, target, seed, world, continuation_policy, draws):
    values = qr.contrasts(features, stage, 3, target, draws=draws, seed=seed, world=_world(world),
                          continuation=continuation_policy)
    return [[values[(a, b)].value, values[(a, b)].monte_carlo_se] for a, b in continuation.PAIRS]


def ingest(items):
    """Shared ingestion precedes either estimator; downstream errors cannot erase it."""
    from treatmentrx.data import DataLayer
    from treatmentrx.estimation.features import model_features, stage_index
    layer, rows = DataLayer(), []
    for stage, features, bundle in items:
        try:
            state = layer.build_patient_state(bundle) if bundle is not None else None
            if state is not None and stage_index(state.stages, 3) != stage:
                raise ValueError("Exported bundle does not decide at its declared stage")
            rows.append({"state": state, "features": dict(model_features(state.stages)) if state else features,
                         "error": None})
        except Exception as exc:
            rows.append({"state": None, "features": None, "error": f"{type(exc).__name__}: {exc}"})
    return rows


def serving(world, index, config, cohort_seed, items, prepared=None):
    """Refit the orchestrator on the candidate's cohort; score stage-1/2 bundles."""
    from treatmentrx import TreatmentRxOrchestrator
    from treatmentrx.estimation import training
    from treatmentrx.estimation.features import model_features, stage_index

    prepared = ingest(items) if prepared is None else prepared
    saved = (training.COHORT_SIZE, training.COHORT_SEED, training.generate_ra_cohort)
    # Training draws its cohort through this module-level name only, so patching
    # it in a research worker gives serving the candidate's exact cohort. The
    # serving process never imports this module.
    training.COHORT_SIZE, training.COHORT_SEED = config["size"], cohort_seed
    training.generate_ra_cohort = lambda n, seed, **kwargs: retention_worlds.cohort(n, seed, world)
    training.reset()
    try:
        runner = TreatmentRxOrchestrator.legacy_ra()
        fit = training.fitted()
        policy = qr.freeze_q_policy(fit.pooled)
        rows = []
        for k, (stage, _, bundle) in enumerate(items):
            if bundle is None:
                rows.append(None)
                continue
            try:
                if prepared[k]["error"]:
                    raise ValueError(prepared[k]["error"])
                state = prepared[k]["state"]
                card = runner.run(bundle)
                if stage_index(state.stages, fit.pooled.n_stages) != stage:
                    raise ValueError("Exported bundle does not decide at its declared stage")
                estimates = runner.estimation.estimate(state)
                feasible = runner.safety.feasible_arm_names(state, list(estimates[0].q_values))
                decision = runner.decision.decide(state, estimates, feasible_arms=feasible)
                alpha = runner.decision._simultaneous_alpha(len(decision.q_values))
                pairs = []
                for arm, comparator in combinations(tuple(sorted(decision.q_values)), 2):
                    interval = runner.decision._pair_contrast(state, arm, comparator, decision.model_weights,
                                                              alpha=alpha)
                    pairs.append([arm, comparator] + ([interval.lower, interval.upper, interval.difference]
                                                      if interval else [None, None, None]))
                rows.append({"features": dict(model_features(state.stages)), "pairs": pairs,
                             "recommended": card.recommended_arm, "status": card.status.value,
                             "threshold": decision.goal_decision.threshold, "feasible_arms": feasible,
                             "safety_flags": [f.code for f in card.safety_flags], "error": None})
            except Exception as exc:
                rows.append({"features": prepared[k]["features"], "pairs": [], "recommended": None, "status": None,
                             "threshold": None, "error": f"{type(exc).__name__}: {exc}"})
        return {"policy": policy, "policy_id": policy.policy_id, "rows": rows,
                "training_patients": len(fit.train)}
    finally:
        training.COHORT_SIZE, training.COHORT_SEED, training.generate_ra_cohort = saved
        training.reset()


def _fit(cohort, policy, config):
    batch = dict(config, methods=list(METHODS))
    return stage_retention_study.batch(cohort, [], policy, batch)


def points(models, failures, profiles, config, paths=None, diagnostics=None):
    """Stage 0 by compiled joint paths, stages 1-2 by the shared nested rule."""
    present = [m for m in METHODS if m not in failures and m in models]
    out = {m: None for m in METHODS}
    if not present:
        return out
    ordered = [models[m] for m in present]
    values = {m: [] for m in present}
    try:
        compiled = CompiledJointPaths(ordered) if any(stage == 0 for stage, _ in profiles) else None
        for stage, features in profiles:
            if stage == 0:
                q = {a: compiled.values(features, a, 0, paths or config["joint_paths"]) for a in TREATMENT_ARMS}
            else:
                q = {a: shared_raw_q(ordered, features, a, stage) for a in TREATMENT_ARMS}
            for i, m in enumerate(present):
                values[m] += [(q[a][i]-q[b][i])/(3-stage) for a, b in continuation.PAIRS]
        if any(not math.isfinite(v) for vs in values.values() for v in vs):
            raise ValueError("Candidate returned non-finite contrasts")
    except (ValueError, ArithmeticError) as exc:
        if diagnostics is not None:
            diagnostics.append({"phase": "prediction", "error": f"{type(exc).__name__}: {exc}"})
        return out
    out.update(values)
    return out


def worker(world, index, config):
    seed = dataset_seed(world, index, config)
    cohort = retention_worlds.cohort(config["size"], seed+1, world)
    items = assessment(world, index, config)
    prepared = ingest(items)
    try:
        served = serving(world, index, config, seed+1, items, prepared)
    except Exception as exc:
        # A serving fit failure is not a candidate fit failure. Its matched
        # reference is unavailable, never silently replaced with the optimum.
        served = {"policy": None, "policy_id": None, "training_patients": None,
                  "rows": [None if stage == 0 else {"features": row["features"], "pairs": [],
                           "recommended": None, "status": None, "threshold": None,
                           "error": f"{type(exc).__name__}: {exc}"}
                           for (stage, _, _), row in zip(items, prepared)]}
    policy, _ = pr.learn_policy(cohort)
    # Every assessment item keeps its slot; one that fails to ingest has no
    # features, is scored as non-covering for both pipelines and is never dropped.
    profiles = [(stage, prepared[k]["features"]) for k, (stage, _, _) in enumerate(items)]
    usable_index = [k for k, (_, features) in enumerate(profiles) if features is not None]
    usable = [profiles[k] for k in usable_index]
    models, failures = _fit(cohort, policy, config)
    point_errors = []
    point = points(models, failures, usable, config, diagnostics=point_errors)
    audit = None
    if index < config["audit_datasets"]:
        stage0 = [p for p in usable if p[0] == 0]
        coarse, fine = points(models, failures, stage0, config), points(models, failures, stage0, config,
                                                                         config["audit_paths"])
        audit = {m: (max(abs(a-b) for a, b in zip(coarse[m], fine[m]))
                     if coarse[m] and fine[m] and len(stage0) == config["profiles_per_stage"] else None) for m in METHODS}
    rng = random.Random(qr.substream_seed(seed, "deployment-bootstrap"))
    draws, draw_errors = {m: [] for m in METHODS}, []
    for replicate in range(config["bootstrap_replicates"]):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            fitted, fit_failures = _fit(sample, policy, config)
            prediction_errors = []
            values = points(fitted, fit_failures, usable, config, diagnostics=prediction_errors)
            draw_errors.extend(dict(error, replicate=replicate) for error in prediction_errors)
            if fit_failures:
                draw_errors.append({"replicate": replicate, "fit": {m: v.get("error") for m, v in fit_failures.items()}})
        except (ValueError, ArithmeticError) as exc:
            values = {m: None for m in METHODS}
            draw_errors.append({"replicate": replicate, "error": str(exc)})
        for m in METHODS:
            draws[m].append(values[m])
    sds = {m: ([_sd([d[k] for d in draws[m]]) for k in range(len(point[m]))]
               if point[m] is not None and all(d is not None for d in draws[m]) else None) for m in METHODS}
    references = {"candidate": {}, "optimal": {}, "matched": {}}
    for target in qr.TARGETS:
        for kind in references:
            references[kind][target] = []
        for k, (stage, features) in enumerate(usable):
            base = qr.substream_seed(config["block"], "deployment-reference", world, index, k, target)
            references["candidate"][target].append(
                _pairs_reference(features, stage, target, base, world, policy, config["reference_draws"]))
            if stage == 0:
                references["optimal"][target].append(None)
                references["matched"][target].append(None)
                continue
            references["matched"][target].append(
                _pairs_reference(features, stage, target, base, world, served["policy"], config["reference_draws"])
                if served["policy"] is not None else None)
            references["optimal"][target].append(
                _pairs_reference(features, stage, target, base, world, None, config["reference_draws"]))
    return {"world": world, "index": index, "seed": seed, "policy_id": policy.policy_id,
            "serving_policy_id": served["policy_id"], "serving_training_patients": served["training_patients"],
            "items": [[stage, features] for stage, features in profiles], "usable": usable_index,
            "point": point, "bootstrap_sd": sds, "bootstrap_draws": draws,
            "ingestion_errors": [row["error"] for row in prepared],
            "operational_candidate": {m: operational_rows(prepared, profiles, usable_index, point[m], sds[m], config)
                                      for m in METHODS},
            "bootstrap_failures": {m: sum(d is None for d in draws[m]) for m in METHODS},
            "fit_failures": failures, "point_errors": point_errors,
            "draw_errors": draw_errors, "integration_audit_max_change": audit,
            "serving": served["rows"], "references": references}


def keys(config):
    return [(w, i) for w in config["worlds"] for i in range(config["datasets"])]


def _run(key, config):
    try:
        return {"result": worker(*key, config), "failure": None}
    except Exception as exc:
        return {"result": None, "failure": {"key": list(key), "type": type(exc).__name__, "error": str(exc)}}


def _lookup(reference, arm, comparator):
    """Value for an ordered pair from values stored in `continuation.PAIRS` orientation."""
    for k, (a, b) in enumerate(continuation.PAIRS):
        if (a, b) == (arm, comparator):
            return reference[k]
        if (b, a) == (arm, comparator):
            return [-reference[k][0], reference[k][1]]
    raise ValueError("Pair outside the declared action menu")


def operational_rows(prepared, profiles, usable, point, sds, config):
    from treatmentrx.feedback.research_actions import audit_action
    position = {item: g for g, item in enumerate(usable)}
    rows, width = [], len(continuation.PAIRS)
    for item, row in enumerate(prepared):
        if row["error"]:
            rows.append({"status": "unavailable", "recommended": None, "reasons": ["ingestion_failed"]})
            continue
        start = position[item]*width
        rows.append(audit_action(row["state"], point[start:start+width] if point is not None else None,
                                 sds[start:start+width] if sds is not None else None, config))
    return rows


def _candidate_cells(result, method, config):
    """Per-stage family coverage, errors, widths and recommendations for one dataset."""
    pairs, k = len(continuation.PAIRS), config["profiles_per_stage"]
    target = TARGETS[method]
    point, sds = result["point"][method], result["bootstrap_sd"][method]
    out = {s: {"covered": 0, "covered_normal": 0, "errors": [], "widths": [], "recommended": 0,
               "below_margin": 0, "reference_se": 0.} for s in STAGES}
    if point is None:
        return out
    for g, item in enumerate(result["usable"]):
        cell = out[result["items"][item][0]]
        truth = result["references"]["candidate"][target][g]
        columns = range(g*pairs, (g+1)*pairs)
        cell["reference_se"] = max(cell["reference_se"], max(t[1] for t in truth))
        cell["errors"] += [point[c]-truth[c-g*pairs][0] for c in columns]
        if sds is None:
            continue
        cell["widths"] += [config["t_critical"]*sds[c] for c in columns]
        cell["covered"] += all(abs(point[c]-truth[c-g*pairs][0]) <= config["t_critical"]*sds[c] for c in columns)
        cell["covered_normal"] += all(abs(point[c]-truth[c-g*pairs][0]) <= config["normal_critical"]*sds[c]
                                      for c in columns)
        score = {a: 0. for a in TREATMENT_ARMS}
        for c, (a, b) in zip(columns, continuation.PAIRS):
            score[a] += point[c]
            score[b] -= point[c]
        leader = max(TREATMENT_ARMS, key=lambda a: score[a])
        bounds, gains = [], []
        for c, (a, b) in zip(columns, continuation.PAIRS):
            if leader in (a, b):
                sign = 1. if leader == a else -1.
                bounds.append(sign*point[c]-config["t_critical"]*sds[c])
                gains.append(sign*truth[c-g*pairs][0])
        if all(b > config["minimum_benefit"] for b in bounds):
            cell["recommended"] += 1
            cell["below_margin"] += min(gains) <= config["minimum_benefit"]
    return out


def _serving_cells(result, target, kind):
    """Serving family coverage per stage against the optimal or its own matched continuation."""
    out = {s: {"covered": 0, "estimable": 0, "widths": [], "recommended": 0, "below_margin": 0, "assessed": 0}
           for s in SERVING_STAGES}
    position = {item: g for g, item in enumerate(result["usable"])}
    for item, row in enumerate(result["serving"]):
        stage = result["items"][item][0]
        if row is None or stage not in SERVING_STAGES:
            continue
        cell = out[stage]
        cell["assessed"] += 1
        if item not in position or row["error"]:
            continue
        reference = result["references"][kind][target][position[item]]
        if reference is None:
            continue
        covered, estimable = True, True
        for arm, comparator, lower, upper, _ in row["pairs"]:
            if lower is None:
                covered = estimable = False
                continue
            value = _lookup(reference, arm, comparator)[0]
            covered = covered and lower <= value <= upper
            cell["widths"].append((upper-lower)/2)
        cell["covered"] += covered and bool(row["pairs"])
        cell["estimable"] += estimable and bool(row["pairs"])
        if row["recommended"]:
            cell["recommended"] += 1
            gains = [_lookup(reference, row["recommended"], other)[0]
                     for other in row.get("feasible_arms", []) if other != row["recommended"]]
            cell["below_margin"] += bool(gains) and min(gains) <= row["threshold"]
    return out


def summarise(records, config):
    supplied = [tuple(r["key"]) for r in records]
    if len(supplied) != len(set(supplied)) or any(key not in keys(config) for key in supplied):
        raise ValueError("Duplicate or out-of-protocol worker records")
    results = {tuple(r["key"]): r["result"] for r in records if r["result"]}
    k = config["profiles_per_stage"]
    out = {"protocol": config, "clinical_release": False, "confirmatory": False, "selected": None,
           "worker_failures": [r["failure"] for r in records if r["failure"]], "candidate": {}, "serving": {},
           "paired": {}, "candidate_vs_optimal_descriptive": {}}
    per = {}
    for world in config["worlds"]:
        datasets = [results.get((world, i)) for i in range(config["datasets"])]
        for method in METHODS:
            cells = [(_candidate_cells(r, method, config) if r else None) for r in datasets]
            for stage in STAGES:
                rates = [c[stage]["covered"]/k if c else 0. for c in cells]
                rates_z = [c[stage]["covered_normal"]/k if c else 0. for c in cells]
                errors = [e for c in cells if c for e in c[stage]["errors"]]
                widths = [w for c in cells if c for w in c[stage]["widths"]]
                mean, mcse = _mean_se(rates)
                key = f"{world}/{method}/stage{stage}"
                per[("candidate", key)] = rates
                out["candidate"][key] = {
                    "family_coverage_t": mean, "dataset_mcse": mcse, "family_coverage_normal": _mean_se(rates_z)[0],
                    "intervals_available": sum(1 for r in datasets if r and r["bootstrap_sd"][method] is not None),
                    "contrast_rmse": math.sqrt(sum(e*e for e in errors)/len(errors)) if errors else None,
                    "mean_signed_error": sum(errors)/len(errors) if errors else None,
                    "median_halfwidth_t": _quantile(widths, .5) if widths else None,
                    "recommendations": sum(c[stage]["recommended"] for c in cells if c),
                    "below_margin_recommendations": sum(c[stage]["below_margin"] for c in cells if c),
                    "assessments": config["datasets"]*k,
                    "reference_budget_met": len([c for c in cells if c]) == config["datasets"] and all(config["reference_halfwidth_multiplier"]*c[stage]["reference_se"]
                                                <= config["reference_error_budget"] for c in cells if c)}
                out["candidate"][key].update(recommendation_metrics(
                    out["candidate"][key]["recommendations"], out["candidate"][key]["below_margin_recommendations"],
                    config["datasets"]*k))
                out["candidate"][key]["recommendation_scope"] = config["recommendation_scope"]
        for target in qr.TARGETS:
            for kind in SERVING_REFERENCES:
                cells = [(_serving_cells(r, target, kind) if r else None) for r in datasets]
                for stage in SERVING_STAGES:
                    rates = [c[stage]["covered"]/k if c else 0. for c in cells]
                    widths = [w for c in cells if c for w in c[stage]["widths"]]
                    mean, mcse = _mean_se(rates)
                    key = f"{world}/{target}/{kind}/stage{stage}"
                    per[("serving", key)] = rates
                    out["serving"][key] = {
                        "family_coverage": mean, "dataset_mcse": mcse,
                        "estimable_share": sum(c[stage]["estimable"] for c in cells if c)/(config["datasets"]*k),
                        "median_halfwidth": _quantile(widths, .5) if widths else None,
                        "recommendations": sum(c[stage]["recommended"] for c in cells if c),
                        "below_margin_recommendations": sum(c[stage]["below_margin"] for c in cells if c),
                        "assessments": config["datasets"]*k}
                    out["serving"][key].update(recommendation_metrics(
                        out["serving"][key]["recommendations"], out["serving"][key]["below_margin_recommendations"],
                        config["datasets"]*k))
        for method, target in (("integrated_complete", qr.COMPLETE_FOLLOWUP),
                               ("integrated_retained_full", qr.RETAINED),
                               ("integrated_retained_stage", qr.RETAINED)):
            for kind in SERVING_REFERENCES:
                for stage in SERVING_STAGES:
                    x = per[("candidate", f"{world}/{method}/stage{stage}")]
                    y = per[("serving", f"{world}/{target}/{kind}/stage{stage}")]
                    mean, mcse = _mean_se([u-v for u, v in zip(x, y)])
                    out["paired"][f"{world}/{method}_minus_serving_{kind}/stage{stage}"] = {
                        "coverage_difference": mean, "dataset_mcse": mcse}
        # The candidate against the optimal continuation: how far its learned
        # policy's value sits from the optimum, read only descriptively.
        for method in METHODS:
            for stage in SERVING_STAGES:
                covered = 0
                for r in datasets:
                    if not r or r["bootstrap_sd"][method] is None:
                        continue
                    pairs = len(continuation.PAIRS)
                    for g, item in enumerate(r["usable"]):
                        if r["items"][item][0] != stage:
                            continue
                        truth = r["references"]["optimal"][TARGETS[method]][g]
                        covered += all(abs(r["point"][method][c]-truth[c-g*pairs][0])
                                       <= config["t_critical"]*r["bootstrap_sd"][method][c]
                                       for c in range(g*pairs, (g+1)*pairs))
                out["candidate_vs_optimal_descriptive"][f"{world}/{method}/stage{stage}"] = \
                    covered/(config["datasets"]*k)
    audits = [r["integration_audit_max_change"] for r in results.values() if r["integration_audit_max_change"]]
    out["integration_audit"] = {m: max((a[m] for a in audits if a.get(m) is not None), default=None)
                                for m in METHODS}
    out["integration_audit_count"] = len(audits)
    out["draw_errors"] = sum(len(r["draw_errors"]) for r in results.values())
    out["serving_errors"] = sum(1 for r in results.values() for row in r["serving"] if row and row["error"])
    out["unusable_items"] = sum(len(r["items"])-len(r["usable"]) for r in results.values())
    out["operational_candidate"] = {}
    for method in METHODS:
        for stage in STAGES:
            statuses, reasons = {}, {}
            recommendations = 0
            for key in keys(config):
                r = results.get(key)
                rows = ([row for item, row in enumerate(r["operational_candidate"][method])
                         if r["items"][item][0] == stage] if r else
                        [{"status": "unavailable", "recommended": None, "reasons": ["worker_failed_or_missing"]}]*k)
                for row in rows:
                    statuses[row["status"]] = statuses.get(row["status"], 0)+1
                    recommendations += row["recommended"] is not None
                    for reason in row["reasons"]:
                        reasons[reason] = reasons.get(reason, 0)+1
            out["operational_candidate"][f"{method}/stage{stage}"] = {
                "status_counts": statuses, "reason_counts": reasons, "recommendations": recommendations,
                "assessments": len(keys(config))*k, "full_system_fallback_value": None,
                "note": "Candidate-owned calibration absent; no clinical or complete-system value claim"}
    out["numerical_checks"] = check_numerics(results, config)
    out["raw_predictions"] = predictions(out, config)
    valid = all(check["passed"] for check in out["numerical_checks"].values())
    out["predictions"] = {key: value if valid else None for key, value in out["raw_predictions"].items()}
    qualifies = valid and all(out["predictions"].get(key) is True for key in ("D1", "D4", "D7"))
    out["qualification"] = {
        "status": ("inconclusive" if not valid or config["purpose"] != "study" else
                   "passed_estimator_screen" if qualifies else "failed_estimator_screen"),
        "scope": "conditional_frozen_policy_estimators_in_declared_synthetic_worlds_only",
        "clinical_release": False, "whole_pipeline_qualified": False,
        "blockers": [key for key, check in out["numerical_checks"].items() if not check["passed"]]
                    + (["fixture_run_not_scientific_evidence"] if config["purpose"] != "study" else [])}
    return out


def check_numerics(results, config):
    """Audit completeness by scheduled worker identity, not a pooled maximum."""
    audits = {key: r["integration_audit_max_change"] for key, r in results.items()
              if r.get("integration_audit_max_change") is not None}
    expected_audits = [(world, i) for world in config["worlds"] for i in range(config["audit_datasets"])]
    checks = {}
    for kind in ("candidate", "optimal", "matched"):
        for target in qr.TARGETS:
            rows = []
            for r in results.values():
                for g, item in enumerate(r["usable"]):
                    if kind != "candidate" and r["items"][item][0] == 0:
                        continue
                    reference = r["references"][kind][target][g]
                    rows.append([v[1] for v in reference] if reference and len(reference) == len(continuation.PAIRS) else [])
            stages = len(STAGES) if kind == "candidate" else len(SERVING_STAGES)
            checks[f"{kind}/{target}"] = numerical_checks(
                rows, len(keys(config))*config["profiles_per_stage"]*stages,
                audits, expected_audits, METHODS, config)
    return checks


def predictions(summary, config):
    p, cand, serv, paired, out = config["predictions"], summary["candidate"], summary["serving"], summary["paired"], {}
    worlds = config["worlds"]

    def cov(world, method, stage):
        return cand[f"{world}/{method}/stage{stage}"]["family_coverage_t"]
    if "baseline" in worlds:
        out["D1"] = all(cov("baseline", m, s) >= p["D1_candidate_baseline_coverage_at_least_every_stage"]
                        for m in ("integrated_complete", "integrated_retained_full") for s in STAGES)
        out["D2"] = (paired["baseline/integrated_complete_minus_serving_optimal/stage1"]["coverage_difference"]
                     >= p["D2_candidate_minus_serving_optimal_stage1_complete_at_least"])
        out["D3"] = (serv[f"baseline/{qr.COMPLETE_FOLLOWUP}/matched/stage1"]["family_coverage"]
                     < p["D3_serving_matched_stage1_complete_below"])
        out["D4"] = (cov("baseline", "integrated_complete", 2) >= p["D4_candidate_final_stage_complete_at_least"]
                     and cov("baseline", "integrated_complete", 2)
                     >= serv[f"baseline/{qr.COMPLETE_FOLLOWUP}/optimal/stage2"]["family_coverage"])
        exposure = sum(cand[f"baseline/{m}/stage{s}"]["recommendations"] for m in METHODS for s in STAGES)
        out["D8"] = (None if not exposure else
                     sum(cand[f"baseline/{m}/stage{s}"]["below_margin_recommendations"] for m in METHODS for s in STAGES)
                     <= p["D8_candidate_baseline_below_margin_at_most"])
    if "stage_shift" in worlds:
        out["D5"] = (any(cov("stage_shift", "integrated_retained_full", s)
                         < p["D5_stage_shift_full_below_somewhere_in_stages_0_1"] for s in (0, 1))
                     and all(cov("stage_shift", "integrated_retained_stage", s)
                             >= p["D5_stage_shift_stage_model_at_least_stages_0_1"] for s in (0, 1)))
    if "group_violation" in worlds:
        out["D6"] = all(cov("group_violation", "integrated_retained_full", s)
                        >= p["D6_group_violation_full_at_least_every_stage"] for s in STAGES)
    out["D7"] = all(cov(w, "integrated_complete", s) >= p["D7_complete_at_least_every_world_and_stage"]
                    for w in worlds for s in STAGES)
    return out


def run(output_dir, config, jobs=8):
    if type(jobs) is not int or jobs < 1:
        raise ValueError("jobs must be a positive integer")
    store = StudyStore(output_dir, config)
    records, pending = [], []
    for key in keys(config):
        saved = store.read(key)
        if saved is None:
            pending.append(key)
        else:
            records.append({"key": list(key), **saved})
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(_run, key, config): key for key in pending}
        for future in as_completed(futures):
            key = futures[future]
            try:
                record = future.result()
            except Exception as exc:
                record = {"result": None, "failure": {"key": list(key), "type": type(exc).__name__, "error": str(exc)}}
            store.save(key, record)
            records.append({"key": list(key), **record})
            print(f"saved {key}: {'completed' if record['result'] else 'failed'}", file=sys.stderr, flush=True)
    summary = summarise(records, config)
    store.finish(summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    summary = run(args.output_dir, protocol(), args.jobs)
    json.dump({"predictions": summary.get("predictions")}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
