"""Real-data training of the TreatmentRx research agent and the patient agents (MSK-CHORD).

One decision: in HR+/HER2- metastatic breast cancer, after a first CDK4/6
inhibitor course, is the next line chemotherapy or endocrine-based? Protocol:
`docs/BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md` at the repository root.

    extract   the cohort from the local release (rules, covariates, flow counts)
    survival  Kaplan-Meier, RMST, jackknife pseudo-observations, piecewise-exponential fits
    agent     the one-decision research agent: four learners, a weighted combination chosen
              by cross-fitted doubly robust value, TreatmentRx's DecisionLayer unchanged
    world     MSK1: patient agents calibrated to the extract, with an exact benchmark
    study     the analyses in Section 7 of the protocol

Exploratory and local only. The data are CC BY-NC-ND 4.0 and the repository is
public, so nothing here reads data from a tracked path or writes outside the
git-ignored `artifacts/` folder. Nothing is registered with TreatmentRx's disease
registry, and no result is a treatment-effect claim.
"""
