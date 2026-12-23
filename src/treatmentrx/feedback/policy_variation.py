"""Does stage-1 interval coverage hold across independently learned policies?

`STAGE_INFERENCE_RESULTS_20261010.md` qualified stage-1 inference for **one**
frozen Q policy. A continuation value integrates the policy's choices at
random successor states, so a policy whose switching boundaries cut through
likely successors makes that value non-smooth in the fitted parameters. The
bootstrap may then misbehave in a way one well-behaved policy would never
reveal. This study repeats the step-1 design across ten independently learned
policies, with B=40 + t(39) (justified by that study), and asks whether
coverage varies between them.

The 30-patient stage-1 panel is step 1's (seed 204510092), reused on purpose
so that only the policy changes. Each policy gets its own matched references.
Research only; nothing is promoted.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import math
import random
import sys

from treatmentrx.arms import TREATMENT_ARMS
from treatmentrx.estimation.inference import normal_critical_value, simultaneous_alpha, student_t_critical_value
from treatmentrx.estimation.integrated_continuation import shared_raw_q
from treatmentrx.estimation.q_learning import QLearningModel, DEFAULT_POOLING_RIDGE
from treatmentrx.feedback import integrated_continuation_study as continuation
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback import stage_inference as si
from treatmentrx.feedback import stage_retention_study
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.feedback.terminal_inference import _mean_se, _quantile, _sd
from treatmentrx.feedback.arm_calibration import PROTECTED_BLOCKS as _EARLIER, BLOCKS as _ARM
from treatmentrx.simulation import retention_worlds

VERSION = "policy-variation-v1"
BLOCK = 204990091
PROTECTED_BLOCKS = _EARLIER+tuple(_ARM.values())
METHODS = ("integrated_complete", "integrated_retained_full")
TARGETS = {"integrated_complete": qr.COMPLETE_FOLLOWUP, "integrated_retained_full": qr.RETAINED}
# Seed layout in the block: policy k cohort +k; datasets for policy k at
# +100+1000k+10i (estimation cohort +1).
DATASET_OFFSET, POLICY_STRIDE = 100, 1000


def protocol(policies=10, datasets=20, bootstrap_replicates=40, cohort_size=800, reference_draws=16000,
             integration_nodes=64, block=BLOCK):
    for key, value in (("policies", policies), ("datasets", datasets), ("bootstrap_replicates", bootstrap_replicates),
                       ("cohort_size", cohort_size), ("reference_draws", reference_draws),
                       ("integration_nodes", integration_nodes)):
        if type(value) is not int or value < 2:
            raise ValueError(f"{key} must be an integer of at least 2")
    if policies > DATASET_OFFSET or DATASET_OFFSET+POLICY_STRIDE*(policies-1)+10*datasets > 19999 or 10*datasets > POLICY_STRIDE:
        raise ValueError("Requested policies and datasets exceed the block's reserved seed layout")
    if any(block <= old+19999 and block+19999 >= old for old in PROTECTED_BLOCKS):
        raise ValueError("Policy-variation block overlaps consumed or reserved data")
    step1 = si.protocol()
    alpha = simultaneous_alpha(6)
    return {"version": VERSION, "scope": "stage_one_coverage_across_learned_policies_no_selection",
            "clinical_release": False, "confirmatory": False, "world": "retention_worlds_baseline",
            "block": block, "policies": policies, "datasets": datasets, "bootstrap_replicates": bootstrap_replicates,
            "cohort_size": cohort_size, "reference_draws": reference_draws, "integration_nodes": integration_nodes,
            "methods": list(METHODS), "stage": 1,
            "panel": {"seed": step1["panel_seed"], "patients": step1["panel_patients"], "source": "stage_inference_v1"},
            "step1_policy_id": step1["policy_id"],
            "policy_ids": [frozen(block, k, cohort_size)[0].policy_id for k in range(policies)],
            "retention_probability_floor": .05, "observation_window_id": stage_retention_study.WINDOW_ID,
            "retention_stage_response_penalty": .1, "reference_error_budget": .002, "reference_halfwidth_multiplier": 3.5,
            "alpha_per_pair": alpha, "normal_critical": normal_critical_value(alpha),
            "t_critical": student_t_critical_value(alpha, bootstrap_replicates-1),
            "predictions": {
                "V1_pooled_family_coverage_at_least_each_target": .94,
                "V2_every_policy_family_coverage_at_least": .88,
                "V3_between_policy_sd_at_most_each_target": .02}}


def frozen(block, k, cohort_size):
    model = QLearningModel(retention_worlds.cohort(cohort_size, block+k, "baseline"),
                           pooling_ridge=DEFAULT_POOLING_RIDGE, compute_covariance=False)
    if model.n_stages != 3:
        raise ValueError("Policy training did not observe the prespecified three-stage horizon")
    return qr.freeze_q_policy(model), model


def _policy(config, k):
    policy, model = frozen(config["block"], k, config["cohort_size"])
    if policy.policy_id != config["policy_ids"][k]:
        raise ValueError("Learned policy differs from the identity this protocol recorded")
    return policy, model


def panel(config, stages=(1,)):
    cohort = retention_worlds.cohort(config["panel"]["patients"], config["panel"]["seed"], "baseline", dropout=False)
    return [(t.patient_index, j, dict(t.stages[j].features)) for t in cohort for j in stages]


def describe(model, policy, config):
    """How close the policy's stage-2 choices sit to a switch, on the panel's stage-2 states."""
    gaps, chosen, agree = [], set(), 0
    step1 = si._policy(si.protocol())
    for _, _, features in panel(config, stages=(2,)):
        values = sorted((model.raw_q(features, a, 2) for a in TREATMENT_ARMS), reverse=True)
        gaps.append(values[0]-values[1])
        arm = policy(features, 2)
        chosen.add(arm)
        agree += arm == step1(features, 2)
    return {"distinct_stage2_arms": len(chosen), "median_stage2_q_gap": _quantile(gaps, .5),
            "share_stage2_q_gap_below_0_02": sum(g < .02 for g in gaps)/len(gaps),
            "stage2_agreement_with_step1_policy": agree/len(gaps)}


def reference_worker(k, patient, config):
    policy, model = _policy(config, k)
    out = {}
    for method, target in TARGETS.items():
        for _, stage, features in [p for p in panel(config) if p[0] == patient]:
            seed = qr.substream_seed(config["block"], "policy-variation-reference", k, patient, stage, target)
            paths = qr.action_paths(features, stage, 3, target, draws=config["reference_draws"], seed=seed,
                                    continuation=policy)
            out[method] = [{"value": s.value, "monte_carlo_se": s.monte_carlo_se} for s in
                           (qr._summarise([x-y for x, y in zip(paths[a], paths[b])], 3-stage, "monte_carlo",
                                          policy.policy_id) for a, b in continuation.PAIRS)]
    result = {"policy": k, "patient": patient, "references": out}
    if patient == min(p for p, _, _ in panel(config)):
        result["policy_description"] = describe(model, policy, config)
    return result


def _fit(cohort, policy, config):
    return stage_retention_study.batch(cohort, [], policy, dict(config, methods=list(METHODS)))


def _points(models, failures, profiles):
    present = [m for m in METHODS if m not in failures and m in models]
    out = {m: None for m in METHODS}
    if not present:
        return out
    try:
        ordered = [models[m] for m in present]
        values = {m: [] for m in present}
        for _, stage, features in profiles:
            q = {arm: shared_raw_q(ordered, features, arm, stage) for arm in TREATMENT_ARMS}
            for i, m in enumerate(present):
                values[m] += [(q[a][i]-q[b][i])/(3-stage) for a, b in continuation.PAIRS]
        if any(not math.isfinite(v) for vs in values.values() for v in vs):
            raise ValueError("Candidate returned non-finite contrasts")
        out.update(values)
    except (ValueError, ArithmeticError):
        for m in present:
            try:
                out[m] = continuation._predictions(models[m], profiles)
            except (ValueError, ArithmeticError):
                out[m] = None
    return out


def dataset_worker(k, index, config):
    seed = config["block"]+DATASET_OFFSET+POLICY_STRIDE*k+10*index
    policy, _ = _policy(config, k)
    profiles = panel(config)
    cohort = retention_worlds.cohort(config["cohort_size"], seed+1, "baseline")
    models, failures = _fit(cohort, policy, config)
    point = _points(models, failures, profiles)
    rng = random.Random(qr.substream_seed(seed, "policy-variation-bootstrap"))
    draws = {m: [] for m in METHODS}
    for _ in range(config["bootstrap_replicates"]):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            fitted, fit_failures = _fit(sample, policy, config)
            values = _points(fitted, fit_failures, profiles)
        except (ValueError, ArithmeticError):
            values = {m: None for m in METHODS}
        for m in METHODS:
            draws[m].append(values[m])
    sds = {m: ([_sd([d[j] for d in draws[m]]) for j in range(len(point[m]))]
               if point[m] is not None and all(d is not None for d in draws[m]) else None) for m in METHODS}
    return {"policy": k, "index": index, "seed": seed, "estimation_seed": seed+1, "point": point,
            "bootstrap_sd": sds, "bootstrap_failures": {m: sum(d is None for d in draws[m]) for m in METHODS},
            "fit_failures": failures}


def keys(config):
    patients = sorted({p for p, _, _ in panel(config)})
    return ([("reference", k, p) for k in range(config["policies"]) for p in patients]
            + [("dataset", k, i) for k in range(config["policies"]) for i in range(config["datasets"])])


def _run(key, config):
    kind, k, index = key
    try:
        result = reference_worker(k, index, config) if kind == "reference" else dataset_worker(k, index, config)
        return {"result": result, "failure": None}
    except (ValueError, ArithmeticError) as exc:
        return {"result": None, "failure": {"key": list(key), "type": type(exc).__name__, "error": str(exc)}}


def summarise(records, config):
    """Per-policy coverage, pooled coverage and a method-of-moments between-policy SD.

    The between-policy variance subtracts the average squared within-policy
    MCSE from the variance of policy means; a negative estimate is reported
    as zero. Failed datasets count as non-covering in their policy.
    """
    pairs = len(continuation.PAIRS)
    patients = sorted({p for p, _, _ in panel(config)})
    out = {"protocol": config, "clinical_release": False, "confirmatory": False,
           "worker_failures": [r["failure"] for r in records if r["failure"]], "policies": {}, "targets": {}}
    references, descriptions = {}, {}
    for r in records:
        if r["kind"] == "reference" and r["result"]:
            references[(r["result"]["policy"], r["result"]["patient"])] = r["result"]["references"]
            if "policy_description" in r["result"]:
                descriptions[r["result"]["policy"]] = r["result"]["policy_description"]
    for method in METHODS:
        policy_means, policy_mcse, all_rates, budget_ok = [], [], [], True
        for k in range(config["policies"]):
            if any((k, p) not in references for p in patients):
                out["policies"].setdefault(str(k), {})[method] = {"error": "references incomplete"}
                policy_means.append(0.)
                policy_mcse.append(0.)
                all_rates += [0.]*config["datasets"]
                continue
            truth = [v["value"] for p in patients for v in references[(k, p)][method]]
            mcse_ref = max(v["monte_carlo_se"] for p in patients for v in references[(k, p)][method])
            budget_ok &= config["reference_halfwidth_multiplier"]*mcse_ref <= config["reference_error_budget"]
            results = {r["result"]["index"]: r["result"] for r in records
                       if r["kind"] == "dataset" and r["result"] and r["result"]["policy"] == k}
            rates, errors = [], []
            for i in range(config["datasets"]):
                result = results.get(i)
                point = None if result is None else result["point"][method]
                sds = None if result is None else result["bootstrap_sd"][method]
                hits = 0
                if point is not None:
                    e = [a-b for a, b in zip(point, truth)]
                    errors += e
                    if sds is not None:
                        hits = sum(all(abs(e[j]) <= config["t_critical"]*sds[j] for j in range(g*pairs, (g+1)*pairs))
                                   for g in range(len(patients)))
                rates.append(hits/len(patients))
            mean, mcse = _mean_se(rates)
            policy_means.append(mean)
            policy_mcse.append(mcse or 0.)
            all_rates += rates
            out["policies"].setdefault(str(k), {})[method] = {
                "family_coverage_t": mean, "dataset_mcse": mcse, "datasets_completed": len(results),
                "contrast_rmse": math.sqrt(sum(v*v for v in errors)/len(errors)) if errors else None,
                "max_reference_monte_carlo_se": mcse_ref}
        pooled, pooled_mcse = _mean_se(all_rates)
        between = _sd(policy_means)**2-sum(m*m for m in policy_mcse)/len(policy_mcse) if len(policy_means) > 1 else 0.
        out["targets"][method] = {"pooled_family_coverage_t": pooled, "pooled_dataset_mcse": pooled_mcse,
                                  "policy_coverage_min": min(policy_means), "policy_coverage_max": max(policy_means),
                                  "between_policy_sd": math.sqrt(max(between, 0.)),
                                  "reference_budget_met_all_policies": budget_ok}
    for k, description in descriptions.items():
        out["policies"].setdefault(str(k), {})["description"] = description
    p = config["predictions"]
    out["predictions"] = {
        "V1": all(t["pooled_family_coverage_t"] >= p["V1_pooled_family_coverage_at_least_each_target"]
                  for t in out["targets"].values()),
        "V2": all(t["policy_coverage_min"] >= p["V2_every_policy_family_coverage_at_least"] for t in out["targets"].values()),
        "V3": all(t["between_policy_sd"] <= p["V3_between_policy_sd_at_most_each_target"] for t in out["targets"].values())}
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
            records.append({"kind": key[0], **saved})
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(_run, key, config): key for key in pending}
        for future in as_completed(futures):
            key = futures[future]
            record = future.result()
            store.save(key, record)
            records.append({"kind": key[0], **record})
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
    json.dump({"predictions": summary["predictions"], "targets": summary["targets"]}, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
