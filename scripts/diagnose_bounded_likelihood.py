"""Reproduce historical terminal failures; never replace the original attempts."""
from __future__ import annotations

import argparse
import random

from treatmentrx.estimation.bounded_continuation import BoundedNormalRegression, action_row
from treatmentrx.estimation.censoring import CensoringModel
from treatmentrx.feedback.qualified_reference import substream_seed
from treatmentrx.feedback.study_artifacts import atomic_json
from treatmentrx.simulation.ra_cohort import generate_ra_cohort, TREATMENT_ARMS


def diagnose():
    cohort = generate_ra_cohort(400,202920172)
    rng = random.Random(substream_seed(202920171,"conditional-bootstrap"))
    report = {"scope":"retrospective_failure_diagnosis_not_new_coverage",
              "dataset_seed":202920171,"estimation_seed":202920172,"replicates":[]}
    for b in range(11):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        if b not in (8,10):
            continue
        censor = CensoringModel(sample)
        patients = [p for p in sample if len(p.stages)>2]
        records = [p.stages[2] for p in patients]
        design = [action_row(r.features,r.arm) for r in records]
        outcomes = [r.outcome for r in records]
        weights = [censor.row_weight(p,2,False) for p in patients]
        cell = [p for p in patients if p.stages[2].arm=="rituximab" and p.stages[2].features["prior_tnf"]==0]
        row = {"replicate":b,"terminal_rows":len(records),
               "rituximab_prior_zero_rows":len(cell),
               "rituximab_prior_zero_independent_patients":len({p.patient_index for p in cell}),
               "rituximab_prior_zero_outcomes":[p.stages[2].outcome for p in cell],"solvers":{}}
        try:
            em = BoundedNormalRegression(design,outcomes,weights)
            row["solvers"]["em"] = {"completed":True,"iterations":em.iterations}
        except ValueError as exc:
            row["solvers"]["em"] = {"completed":False,"error":str(exc)}
        fits = {}
        for ridge in (1e-4,1e-6,1e-8):
            fit = BoundedNormalRegression(design,outcomes,weights,solver="newton",ridge=ridge)
            fits[ridge] = fit
            row["solvers"]["newton_ridge_"+str(ridge)] = {
                "completed":True,"iterations":fit.iterations,"sd":fit.sd,"beta":fit.beta,**fit.diagnostics}
        # Observed histories, every action: descriptive regularization sensitivity,
        # not a claim of counterfactual support at each profile.
        rows = [action_row(p.stages[2].features,a) for p in cohort if len(p.stages)>2 for a in TREATMENT_ARMS]
        row["maximum_prediction_change_ridge_1e4_vs_1e8"] = max(abs(fits[1e-4].predict(x)-fits[1e-8].predict(x)) for x in rows)
        report["replicates"].append(row)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    atomic_json(args.output,diagnose())
