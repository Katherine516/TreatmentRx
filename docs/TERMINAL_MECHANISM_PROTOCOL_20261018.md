# Terminal ensemble mechanism and selection protocol

Written before running the new experiments. Target: E[B24 under a learned
four-decision policy], continuous benefit, binary randomized actions, N=1,000,
all eight terminal revision worlds. This is an opt-in synthetic methods study.
Completed v1 and revision stores retain their original source snapshots and data.

## Prespecified order

1. Mechanism screen: four datasets/world (32), 3,000 paired assessment patients.
   Fit every base learner on full N and the same 50% core; compare legacy
   backward contrast, richer-nuisance backward contrast and a fixed nonlinear
   single-learner backward control. Legacy settings reproduce the prior method.
2. Nested-selection development screen: two datasets/world (16). Its purpose is
   to test the complete algorithm and estimate future replication requirements.
3. Frozen independent validation: ten datasets/world (80), 3,000 assessment
   patients/fit. The primary procedure is the nested complete-policy selector
   defined below. This is an independent screen, not a powered superiority trial.
   Report approximate power requirements for a future 0.01-unit difference,
   80% power and familywise 5% across eight worlds; no automatic extension of
   the independent screen. Zero observed variance must be flagged explicitly.

Each phase requires complete successful workers and numerical qualification
before the next phase begins. Negative policy-value differences do not trigger
method tuning or exclusion. Any implementation fix after a study starts requires
a new version/output namespace; failures and interrupted work remain recorded.

## Mechanism controls and predictions

Use the same seeded core/anchor/four-stage split as the previous backward
algorithm: 50% regression core and five 10% blocks. Both nuisance variants keep
the candidate library, penalties and selection objective fixed. The rich variant
uses separate action-specific regressions on the existing nonlinear feature basis
plus current biomarker, in place of the linear-prognostic nonlinear-blip nuisance.
It changes augmentation and continuation propagation; candidate blip designs stay
fixed. Its own final-stage action proposals therefore match the legacy variant,
although stage-selection scores can differ.

The fixed single control assigns all stage weights to q_nonlinear. With the
legacy nuisance, it must reproduce q_nonlinear fit on the same core. This is a
quantity check on the continuation recursion, not a new selected baseline.

Predictions, recorded before results:
- Smaller core fits explain some losses, especially in nonlinear worlds, but do
  not explain every backward-versus-full-single difference.
- Rich nuisance regression lowers fixed-policy continuation value error at
  earlier stages in nonlinear/complementary worlds; it may increase variance.
- Stage-specialist gains need not survive changing the nuisance; retain that
  scenario as an explicit preservation check.
- Rotation may improve stability, but majority voting among rotated policies can
  itself lose value and must be evaluated as a complete policy.
- A fixed one-SE penalty can discard useful mixtures; validation-based choice
  among penalties may help but adds another selection problem.

For conditional error diagnosis, fit both nuisance regressions on the core under
the same frozen legacy backward policy. Use two fresh randomized histories per
stage, both initial actions, and 4,096 conditional simulations per history/action.
At the final stage use the exact expected outcome. At earlier stages retain all
stochastic state transitions and biomarker noises in subsequent decisions.
Subtract the sum of zero-mean innovations from the final outcome as a reference
control variate; this does not remove noise from the policy's histories.
Require every reference mean MCSE <= 0.03. Save predictions, reference means,
MCSEs and paired contrasts; empirical RMSE over this small history panel is a
diagnostic, not a population calibration claim. Reference information never
enters fitting or policy selection. End-to-end rollout assesses the independently
refit changed procedure, separately from this frozen-suffix comparison.

## Nested complete-policy selection

Three outer patient folds. Each outer training cohort independently runs all
internal fitting and selection. Global voting inside each cohort uses three
patient folds, one partition, all seven original learners and 32 random weight
draws, with the existing pairwise/vertex candidates and both tie rules. This
differs from the earlier five-fold/two-repeat study and is reported explicitly.
All within-study comparisons use this same global fitting recipe. The existing
five-fold/two-repeat results remain the historical benchmark.

Candidates are: selected single; global vote with paired-score penalty 0, 0.5 or
1; legacy backward contrast; rich backward contrast; and the majority vote of
three rich backward policies with role rotations 0, 3 and 6 tenths of the seeded
cohort. The inner scores learn weights; outer scores choose among complete
procedures, including the global penalty. Original learner Q scores with different
continuations are never averaged.

Role rotation fits three complete honest-split procedures. Each component keeps
its current-stage validation patients out of its core, anchor and future-policy
tuning. Together the rotations place every patient in a regression core at least
once. The aggregate's actions require fresh whole-policy evaluation: component
validation scores are not an honest score of their aggregate. Outer-fold scoring
refits every component without the outer held-out patients, then uses
policy-specific fitted evaluation and sequential doubly robust terminal scores.
The exact three-component majority vote is deployed and independently assessed.
This is an ensemble of role splits, not a claim that each regression uses full N.

The metalearner maximizes mean paired gain over the outer selected-single
procedure minus one empirical paired-score SE. This is a fixed regularizer and
has no confidence-interval guarantee. Retain both this primary and the
unpenalized outer selector as prespecified controls. Refit the entire chosen
procedure on full N after outer selection; assess that exact policy on separate
simulated patients. Selection scores are training information, not final evidence
of the chosen procedure's performance. No patient-specific gate is added yet.

## Integrity and reporting

Use SHA-256 seed namespace `terminal-mechanism-v1`, distinct fixture, mechanism,
development and independent phases, with separate training, fitting, profile,
conditional-reference and assessment roles. Save source, environment, protocol,
prior-study manifest hashes, complete worker records, compressed patient-level
audits, checksums and all failures. Freeze the source before the scheduled run.
Do not modify old estimator entry points or clinical serving.

Numerical checks include legacy-method equality, fixed-single recursion equality,
outer-fold/within-component patient exclusion, exact final-stage references,
noise-dependent-policy reference checks, and paired rollout versus the existing
particle-tree evaluator. The full learned-policy value is always the objective;
stage-local scores and optimal-continuation regret are not substitutes.

Report all worlds, selection frequencies, paired differences, failures, reference
precision and comparisons with individual candidates. A future paper study needs
its own frozen algorithm, chosen effect target/loss tolerance and adequate
replications. The current screen cannot independently validate later changes
that its results motivate.
