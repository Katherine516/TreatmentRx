# Dose uncertainty validation: implementation and interpretation

## Scope

This milestone implements the uncertainty-validation study recommended in the
workflow review. It does **not** enable clinical treatment recommendations.
The existing RA research API and the dose-study review gate remain unchanged.

The completed run and its implications are summarized in
[measured results and next steps](UNCERTAINTY_VALIDATION_RESULTS.md).

New components:

- `estimation/policy_evaluation.py`: frozen-continuation fitted Q evaluation,
  honest patient splitting, joint patient bootstrap and the strict minimum-benefit
  research decision rule.
- `simulation/uncertainty_scenarios.py`: seven versioned scenarios with exactly
  enumerable conditional truth.
- `feedback/uncertainty_validation.py`: locally prespecified protocol, repeated
  datasets, coverage/error metrics with Monte Carlo intervals, and HTML/JSON
  reports. This is local protocol recording, not registration with an external
  clinical-trial or research registry.

## Run

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_validation --patients 600 --replications 20 --bootstrap 99 --seed 20261001 --workers 4 --output artifacts/uncertainty_validation_complete.html
```

Use a **new output filename** for another run. The program refuses to overwrite
a protocol or results. It writes the settings, registry, probes and source hashes
to `.protocol.json` before generating data, checkpoints JSON after each scenario,
then writes the final HTML report. A partially completed JSON has status
`running`; it is not a completed validation. Output order and random seeds are
independent of worker scheduling. Between one and four worker processes are
supported; these are local numerical computations, not additional AI agents.

The initial serial execution was stopped solely to use four bounded workers.
Its protocol and interruption record remain in `artifacts/uncertainty_validation.*`.
The first parallel attempt (`uncertainty_validation_study.*`) exposed a
near-zero propensity failure in the rare-dose scenario. Its incomplete checkpoint
and failure record are retained, not counted as a completed study. The corrected
evaluation assigns zero importance weight to a nonmatching observed action
without dividing by its propensity. A genuinely unsupported matching action
still fails evaluation. Failed candidate evaluations cannot win selection, and
numerical/support failures in a complete replication remain in the study
denominator with review decisions for every probe.

The completed replacement uses the same scientific settings and seeds under
`uncertainty_validation_complete.*`; the new source hashes identify the fixes.
No threshold or model was tuned to improve measured coverage. Earlier
two-repetition smoke checks use different seeds and are not confirmatory results.

## 1. A common treatment-effect target

The library still selects a complete policy on development patients. The new
evaluation target is

`Q^pi_j(h,a) = E[sum of remaining rewards | H_j=h, take a now, follow pi thereafter]`.

Every action is compared under **the same frozen continuation policy pi**.
The policy's ID hashes its weights and relevant fitted parameters. Mutating that
policy invalidates the target. Contrasts divide cumulative utility by the number
of remaining stages to match the declared per-remaining-visit minimum-benefit
scale. They are not response probabilities.

The evaluator fits terminal outcomes, then earlier pseudo-outcomes using the
frozen policy's next action—not `max` over a newly optimized next-stage model.
Policy-specific fitted evaluators can also be supplied to the existing sequential
DR evaluator, which rejects a different target policy or overlapping fit/evaluation
patients. The older working-nuisance evaluation remains explicitly labeled.

## 2. Honest splits and selection uncertainty

Each simulated dataset has three patient-disjoint partitions:

1. **50% development:** three-fold OOF selection across all 16 models, voting
   and fixed-regimen benchmarks; refit the development library and freeze pi.
2. **30% inference:** fit the fixed-policy evaluator, preprocessing and behavior
   models. No development patient may enter these fits.
3. **20% final evaluation:** estimate the frozen policy's value with the new
   policy-specific nuisance. These outcomes do not select pi or tune intervals.

Inference conditions on the policy selected from independent development data.
It is **not** a confidence interval for an unknown globally optimal policy.
Across repeated simulated datasets, development selection is rerun, so the study
tests the procedure across different selected policies. Within each dataset's
inference bootstrap, pi is held fixed and complete two-stage patient trajectories
are resampled together; both FQE stages and preprocessing are refit.

This separation addresses selection-data reuse. It does not automatically fix
misspecified outcome regressions or weak support. The current inference basis is
a prespecified linear model of mandatory history variables with action-specific
coefficients. No claim of model-free conditional-effect coverage is made.

## 3. Two interval procedures, one declared family

The study compares:

- **Split-bootstrap maximum-statistic bands:** use the bootstrap distribution of
  the maximum standardized absolute contrast deviation.
- **Split-bootstrap SE + Bonferroni-normal bands:** use the same refitted bootstrap
  standard errors with a two-sided Bonferroni-normal critical value.

The family is all 14 unordered **feasible** action contrasts across three fixed
patient profiles and both stages. Consequently, these bands do not imply uniform
coverage over arbitrary new patients. All methods remain marked experimental.

If any bootstrap draw cannot fit an action/stage model, the procedure does not
discard that draw and proceed as though support were adequate. It reports
unavailable intervals and reviews the case. Unavailable fits/bands count as
coverage failures in the repeated-dataset study.

## 4. Scenarios and exact truth

| Scenario | Stress being applied |
|---|---|
| Baseline | Dose-specific benefit and ordinary delayed toxicity |
| Near ties | Action differences below the 0.02 synthetic utility margin; arm-independent transitions |
| Rare high dose | Positive but very small probability of the higher dose |
| Nonlinear | Treatment-effect curvature and interactions outside the inference basis |
| Delayed harm | Additional high-dose toxicity affecting the next stage |
| Population shift | Baseline development population; older/lower-renal inference and test populations |
| Omitted modifier | A recorded simulation modifier excluded from fitted bases; affects benefit but not assignment directly |

Transition noise has three known support points with probabilities 1/4, 1/2,
1/4. The two-stage conditional values are computed by exact enumeration under
the selected frozen policy. This avoids contaminating coverage measurements with
Monte Carlo error in an estimated “truth.” The scenario evaluator, never the
learning/inference code, reads the true reward/transition mechanism.

There are 20 independent dataset repetitions **within each scenario** in the
initial diagnostic run. Scenarios use paired seed schedules to facilitate
comparisons; the 140 datasets must not be treated as 140 independent observations
for one pooled binomial confidence interval. Censoring, death, rescue therapy and
unmeasured-confounding identification are not validated by these scenarios.

## 5. Decision rule and denominators

An experimental research recommendation requires a lower simultaneous contrast
bound **strictly greater than delta against every feasible alternative**. Delta
defaults to 0.02 synthetic utility units, not a clinically approved MCID.
All feasible actions must pass propensity, local-count, effective-count and
range checks. An unsupported comparator is not removed to make a leader look
decisive. Failed development selection support also forces review.

The result is `research_recommend` or `review`, never clinical authorization.
The public dose-serving workflow continues to return review. The evaluated
research rule makes a current action decision under a frozen continuation;
the report does not assume this is the value of a clinician's response to
abstention or a fully deployed adaptive human–agent policy.

Primary metrics:

- **Simultaneous coverage:** all contrasts in the declared family cover their
  truth in an independently generated dataset.
- **Family false-recommendation rate:** at least one research recommendation in
  that dataset has true benefit less than or equal to delta against an alternative.
- **Abstention and interval availability:** reported separately so that zero
  recommendations cannot masquerade as calibrated inference.
- **Candidate regret:** utility loss against the best feasible current action
  under the *same continuation*, not regret against a different global oracle.
- **Per-profile/stage summaries:** descriptive subgroup diagnostics.

Wilson 95% intervals use independent datasets as their denominator. Correlated
patient probes are not pooled into fictitious independent binomial trials.
Conditional error among issued recommendations is descriptive and is null,
not zero, when no recommendations are made.

## 6. What would justify the next step?

The initial 20-dataset/99-resample run is diagnostic. Even preliminary research
assessment requires at least 200 repetitions per scenario and 499 bootstrap
draws, and all scenarios must run. Prespecified preliminary tolerances are a
coverage Monte Carlo lower bound of at least 0.90 and family false-recommendation
upper bound of at most 0.10. These allowances account for Monte Carlo imprecision
around the nominal 0.95 coverage/0.05 error target; they do not certify exact
95% coverage or constitute a clinical approval criterion.

If misspecification or support scenarios fail, redesign the outcome model and/or
abstention strategy under a new protocol, then use fresh simulation seeds for
the next evaluation. Do not merely increase bootstrap draws until a favorable
result appears. No result in this module can switch `clinical_release` to true.
Independent dose-resolved clinical data, approved safety rules and prospective
validation remain separate requirements.

References: [sequential doubly robust policy evaluation](https://proceedings.mlr.press/v48/jiang16.html).
The honest-split conditional-effect regression and provisional bands here are
an implementation to be empirically evaluated, not a coverage guarantee supplied
by that policy-value paper.
