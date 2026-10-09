"""Numerical regression on historical stress profiles; never rerun bootstraps."""
from __future__ import annotations

import argparse
from copy import copy
import json
from pathlib import Path
import time

from treatmentrx.estimation.integrated_continuation import IntegratedContinuationModel
from treatmentrx.estimation.q_learning import QLearningModel, DEFAULT_POOLING_RIDGE
from treatmentrx.feedback import qualified_reference as qr
from treatmentrx.feedback.stage_zero_numerics import joint_path_value
from treatmentrx.feedback.study_artifacts import StudyStore
from treatmentrx.simulation.ra_cohort import generate_ra_cohort, TREATMENT_ARMS


def recheck(record,config):
    seed = record["seed"]
    world = qr.World(transition_alt_curve=config.get("transition_alt_curve",0.))
    transition = lambda f,a,y,rng:qr.world_transition(f,a,y,rng,world)
    policy = qr.freeze_q_policy(QLearningModel(generate_ra_cohort(config["cohort_size"],seed,transition_fn=transition),
        pooling_ridge=DEFAULT_POOLING_RIDGE,compute_covariance=False))
    if policy.policy_id!=record["policy_id"]:
        raise ValueError("Historical frozen policy was not reproduced")
    cohort = generate_ra_cohort(config["cohort_size"],seed+1,transition_fn=transition)
    backbone = IntegratedContinuationModel(cohort,policy,policy.policy_id,integration_nodes=8,bounded_solver="newton")
    output = []
    for row in record["rows"]:
        if row["stage"]!=0 or row["method"] not in ("integrated_complete","integrated_retained"):
            continue
        model = copy(backbone)
        model.target,model._cache = row["target"],{}
        features = row["features"]
        historical = [p["estimate"] for p in row["pairs"]]
        reproduced = [model.contrast(features,p["arm"],p["comparator"],0) for p in row["pairs"]]
        drift = max(abs(x-y) for x,y in zip(historical,reproduced))
        if drift>1e-10:
            raise ValueError("Historical fitted contrast changed: "+str(drift))
        estimates = {}
        for name,count,shift in (("joint256",256,None),("joint1024",1024,None),("joint4096",4096,None),
                                 ("shiftA4096",4096,seed+4),("shiftB4096",4096,seed+5)):
            start = time.monotonic()
            values = {a:joint_path_value(model,features,a,0,count,shift) for a in TREATMENT_ARMS}
            contrasts = [(values[p["arm"]]-values[p["comparator"]])/3 for p in row["pairs"]]
            estimates[name] = {"contrasts":contrasts,"seconds":time.monotonic()-start}
        reference = estimates["joint4096"]["contrasts"]
        for estimate in estimates.values():
            estimate["maximum_contrast_difference_from_joint4096"] = max(abs(x-y) for x,y in zip(estimate["contrasts"],reference))
        output.append({"method":row["method"],"patient":row["patient"],"historical_point_drift":drift,
            "historical_16_to_64_node_change":next(r["maximum_absolute_contrast_change"] for r in record["integration_audit"][row["method"]]
                if r["patient"]==row["patient"] and r["stage"]==0),
            "historical_16_to_joint4096_change":max(abs(x-y) for x,y in zip(historical,reference)),
            "estimates":estimates})
    return {"seed":seed,"policy_id":policy.policy_id,"rows":output}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("historical_root")
    parser.add_argument("--output-dir",required=True)
    args = parser.parse_args()
    root = Path(args.historical_root)
    worlds = ("stage_zero","weak_support","nonlinear_transition")
    manifests = {name:json.loads((root/name/"manifest.json").read_text()) for name in worlds}
    store = StudyStore(args.output_dir,{"version":"historical-stage-zero-numerical-regression-v1",
        "original_manifests":manifests,"scope":"selected_historical_profiles_not_fresh_validation",
        "bootstrap_refits":0,"budget":.001})
    records = []
    for name in worlds:
        for path in sorted((root/name/"workers").glob("*.json")):
            old = json.loads(path.read_text())["result"]["result"]
            key = (name,old["seed"])
            saved = store.read(key)
            if saved is None:
                try:
                    saved = {"result":recheck(old,manifests[name]["protocol"]),"failure":None,"world":name}
                except (ValueError,ArithmeticError) as exc:
                    saved = {"result":None,"failure":{"error":str(exc),"type":type(exc).__name__},"world":name}
                store.save(key,saved)
            records.append(saved)
            print("saved",name,old["seed"],flush=True)
    store.finish({"records":records,"clinical_release":False,"historical_regression_only":True})
