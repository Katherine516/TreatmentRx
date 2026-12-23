# Prospective audit sizing and continuation-switch models

This revision is synthetic research. No clinical service or authorization gate
is changed. Execute sizing first; do not inspect audit outcomes to tune the
subsequent estimator. A separate fresh-seed experiment evaluates model changes.

## Step 1: prospective independent audit sizing

`PYTHONPATH=src python3 -m treatmentrx.feedback.profile_audit_sizing`

Before generating audit data, persist the protocol and source hashes. Fix one
independent N=2,400 training pilot per scenario, using development-only policy,
assignment and sequential-model selection. The audit grid is 240, 960, 3,840,
15,360, and 61,440 additional patients, with 40 independent audit cohorts per
scenario. Sizes are nested prefixes within a replication. Baseline, rare-dose,
and recorded-modifier scenarios share seeds, so scenario results are paired.

Training seed is 20,500,111; audit seeds are 20,510,009 + replication × 100,003.
Audit identities are explicitly separate from training. These seeds differ
from the recorded prior experiments. The planned screen remains unchanged:
same sex/modifier/menu, radius one, minimum five patients and ESS five per dose,
raw propensity floor 0.05, all seven first-stage contrasts, and approximate
simultaneous equivalence intervals within ±0.02 utility per visit.

Three screens share the same audit patients:

1. **Known-correct oracle control:** exact simulated conditional values and
   assignment probabilities. This measures screen precision when its models
   are correct, not performance achievable automatically in real data.
2. **Known-biased oracle control:** the same control, with B's first-stage
   prediction shifted upward by 0.04 utility per visit. Every profile has a
   genuinely non-equivalent contrast; any profile passing is a false pass.
3. **Fitted agent:** estimated assignment and outcome models from the frozen
   pilot, with failed fits retained. No oracle quantity enters its estimator.

Select the smallest tested N whose correct-control whole-family pass rate has
a 95% Wilson lower bound ≥0.80 and whose biased-control probability of *any*
profile false pass has an upper bound ≤0.10. These Monte Carlo intervals are
pointwise, not simultaneous after searching the prespecified grid. The result
is exploratory planning conditional on one pilot per scenario, not a real-
cohort sample-size guarantee. If no N qualifies, report that explicitly.

True assignment below the fixed floor cannot be repaired merely by increasing
audit size. Count sufficiency and equivalence precision are different targets.
Passing a neighborhood-average check still does not certify exact-point bands.

## Step 2: boundary-aware first-stage continuation

The planned candidate learns next-history transitions using training
trajectories, propagates a small joint residual distribution through the frozen
continuation policy, and uses the resulting expected future utility as a
first-stage offset. A modifier-aware regression fits the remaining corrected
continuation residual. Evaluating the policy at possible successor histories
can represent treatment-switching and safety-menu boundaries without fitting
another greedy policy or using simulator transition/reward functions.

Only predecision history is supplied at prediction time. Transition and terminal
models are fitted inside model-selection training folds and refitted in patient
bootstraps. Selection patients are separate from policy learning; audit outcomes
are never an estimator-selection objective. Compare the existing candidate
library with the augmented library on held-out sequential-value loss, retaining
the existing one-standard-error complexity rule and all failed folds/resamples.
The prospective model-comparison protocol will record its own fresh seeds and
source hashes after sizing, before comparison data are generated.

The implemented `switching_continuation` candidate uses 14-term per-dose
transition regressions for activity, prior response and toxicity. Age, sex,
renal function and modifier must be invariant across visits in this fictional
profile; data violating that restriction are rejected, not silently frozen.
Nine joint empirical-residual bins approximate next-history variation, with
empirical bin masses. Dynamic predictions are bounded to [0,1]. The residual
law is assumed constant within each dose; heteroskedasticity and transition
misspecification remain limitations. Every quadrature node uses the frozen
policy and must satisfy its chosen-dose raw probability floor.

Training transitions use observed successor histories as supervised responses.
This is not access to a prediction patient's future: all components are learned
inside selection-training folds and rebuilt during bootstrap inference. The
final first-stage fit uses its own training trajectories for both generated
offsets and residual regression; the offsets are not separately cross-fitted.
The underlying corrected continuation targets remain cross-fitted. Honest
outer validation and full-pipeline bootstraps do not establish calibrated
inference for this generated-regressor procedure.

The comparison command is
`PYTHONPATH=src python3 -m treatmentrx.feedback.switching_revision`.
It requires a completed sizing JSON with a valid protocol hash, records the
entire sizing-result file's hash, and selects the baseline control-qualified
audit size. If none qualifies it uses the largest grid size for diagnostics
only, explicitly marked unqualified. That size is not automatically adequate
under another fitted policy or scenario.

The comparison freezes seeds 20,600,131 + replicate × 100,003 for training/test
and 20,640,031 + replicate × 100,003 for additional audits. At N=2,400, methods
share 600 policy/assignment, 600 sequential-selection, 720 inference and 480
final-test patients, plus an independent additional audit cohort with distinct
IDs. Baseline, nonlinear, delayed-harm, modifier and rare-dose scenarios each
have three replications and 19 bootstrap draws. Previous-library selection,
the forced boundary candidate, and augmented-library selection isolate model
behavior from the selection rule. The boundary candidate is ordered last in
the one-SE complexity preference because it adds transition fitting, despite
having only 14 residual-regression terms.
The forced candidate still undergoes the same development-fold support checks;
it is not allowed to appear more usable by skipping failed selection folds.

Runtime audit IDs are validated for uniqueness and disjointness from every
training and final-test patient. Large ID arrays are stored as count/range/hash
with the audit seed after validation. Audit outcomes cannot refit or select
models. Existing 10%-audit behavior is unchanged when no external audit is
provided. Existing default estimators and clinical service are unchanged.

The sizing experiment's exact recorded sources are preserved in
`artifacts/profile_audit_sizing_source_snapshot.tar.gz`; every archived source
hash was checked before integrating the next revision. The already-running
sizing process uses that loaded version, while the later comparison records
the new implementation separately.
