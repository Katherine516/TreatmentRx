# Assignment calibration and independent local contrast checks

This opt-in development procedure addresses the next two issues identified in
`SEQUENTIAL_STABILITY_RESULTS.md`: estimated assignment probabilities sometimes
rejected genuinely supported histories, and a better average sequential-value
loss did not establish accurate contrasts at individual profiles. It does not
change the clinical service or authorize treatment.

## Data roles and frozen choices

The seeded patient split is 25% policy/assignment development, 25% sequential
model selection, 30% honest inference, 10% independent profile audit, and 10%
final evaluation. At N=2,400 these are 600/600/720/240/240 patients. The last
20% from the previous workflow is split deterministically in half. No audit
patient enters model selection, inference, or assignment fitting.

Each stage's assignment model uses the mandatory decision-time histories and
the recorded modifier, with a masked multinomial logistic fit. Candidate ridge
penalties are 0.25, 1, and 4; probability temperatures are 0.75, 1, and 1.5.
Three-fold held-out assignment log loss selects one pair per stage. Separate
outer three-fold validation, with selection repeated inside each training fold,
reports the selection procedure's log loss, multiclass Brier score, and fixed
per-dose reliability bins. Structural zeros are counted explicitly. Outcomes
and oracle assignment probabilities do not enter this procedure.

Selected hyperparameters are frozen before sequential model selection and
inference. Coefficients and preprocessing are refitted within each allowed
nuisance fold and every patient bootstrap; hyperparameters and the continuation
policy are not reselected. Failed folds remain failures. No raw probability is
raised to the support floor: it stays 0.05. A good proper score is not proof of
conditional probability calibration or adequate overlap.

The paired reference fixes ridge=0.25 and temperature=1. Both methods use the
same modifier-aware assignment basis for selection, continuation correction,
probe support, profile checks, and final policy evaluation. This harmonized
reference is not exactly the historical stability run, whose probe-support
classifier had a different basis/penalty. It isolates specification selection
within the new workflow.

## Independent neighborhood contrast screen

For each prespecified first-stage profile, audit patients must have the same
sex, modifier, and feasible dose menu. Root-mean-square standardized distance
over the other five histories must be at most one. Normalization is learned
only in inference. The neighborhood is fixed without inspecting audit outcomes.

For an audit patient, form the corrected continuation target

`Z = R0 + m1(H1,pi(H1)) + I(A1=pi(H1))/e1(pi(H1)|H1) * (R1-m1(H1,A1))`.

The residual is `(Z - Q0(H0,A0))/2`, matching utility per remaining visit.
Compute inverse-assignment-weighted residual means within each observed dose
and compare every pair. This estimates **neighborhood-average residual contrast
bias**, under correct assignment/continuation nuisance assumptions—not bias
exactly at the query history. It remains sensitive to nuisance misspecification.

Each dose requires at least five independent patients and weighted ESS of five.
Every feasible first-stage probability and the chosen continuation probability
in the neighborhood must meet the unchanged floor. One unsupported patient
invalidates the check; it is not silently trimmed out. All comparators remain.

Approximate t intervals use weighted influence variances, conservative minimum
dose-ESS degrees of freedom, and Bonferroni adjustment across all seven
first-stage probe contrasts. All contrast intervals must lie wholly within
[-0.02, 0.02] to pass the experimental equivalence screen. These intervals are
conditional on fitted nuisance models; they do not propagate nuisance-training
uncertainty and have no established finite-sample coverage guarantee.

Statuses are `passed`, `detected_bias`, `inconclusive`, or `unsupported`.
Failure to detect a difference is **not** equivalence. All but `passed` force
first-stage review; terminal decisions are unchanged. The original decision is
retained for comparison. This screen only adds restrictions and never repairs,
widens, or certifies the existing effect intervals.

## Fresh-seed development comparison

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.assignment_profiles
```

The protocol is persisted and source-hashed before simulation. The initial run
uses N=2,400, three independent datasets per scenario, 19 bootstrap draws, and
baseline, rare-high-dose, and omitted-modifier scenarios. Seeds are
20,351,119 + replication × 100,003, shared across procedures/scenarios but
disjoint from earlier recorded schedules. Existing reports are never replaced.

Report family coverage retaining every failure, support and availability,
paired point-error denominators, pre/post-screen recommendations, and local
status counts. Final-test assignment diagnostics report proper scores,
reliability, and simulation-only probability RMSE and counts of false support
clearance/rejection. Action-history pairs are correlated; pooled counts are
descriptive, not independent-binomial experiments. Simulator truth is read
only after fitting and audit decisions, and cannot select hyperparameters.

This small study is insufficient for calibration claims. The subsequent choice
of estimator, sample-size study, or larger protocol must be informed by measured
results, not by assuming this revision improves the agent. The clinical gate
remains disabled, and real-cohort validation is still absent.
