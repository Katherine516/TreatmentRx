# Assessment precision and fixed-policy scoring audit

Protocol date: 2026-10-23. Recovery/report update: 2026-10-25. Development diagnosis only.
[Prospective protocol](TERMINAL_SCORE_AUDIT_PROTOCOL_20261023.md).
Original artifact root: `artifacts/terminal-score-audit-v1/`.
Audit recovery root: `artifacts/terminal-score-audit-recovery-v1/`.

## Execution status

All eight precision assessments completed and passed, with maximum paired MCSE
0.000989 against a 0.002 budget. The original process was interrupted before any
audit result was saved. On 2026-10-25, no running process, audit record, final
summary or preservation receipt remained. That original directory is unchanged.

Operational recovery ran only the unfinished audit in a separate directory,
using byte-identical copies of the frozen policies, FQE coefficients and
assessments, the original archived source/environment, and the original seeds.
No policy fit or assessment is repeated, no completed or failed audit is replaced,
and there is no outcome-driven seed change. The recovery ledger retains eight
missing audit records from the interrupted attempt; how many tasks had begun is
unknown. These are not eight new cohorts or eight measured estimator failures.
All eight recovered audits completed, with zero recorded scientific failures.
The joint status is **qualified_development_diagnostic**: completeness, numerical
checks and assessment precision pass. This is not a superiority, interval-coverage
or clinical-release gate. The operational interruption remains in `recovery.json`
and is not silently counted as eight successful original audit attempts.

## What was implemented

- A new seed namespace and separate output root; N=1000 and the original eleven
  learners, CV splits and 854-vector selection recipe remain unchanged.
- Assessment on 32,000 common stochastic particles per cohort, chunked for
  memory, with a fixed paired-MCSE budget of 0.002.
- Checksummed local checkpoints of fold policies, full fits, original selected
  indices, and policy-specific FQE coefficients before assessment.
- Independent evaluation on 8000 observed audit trajectories without refitting
  policies or FQE, including original score reconstruction and patient-ID checks.
- A five-component sequential-DR expansion and its paired covariance, plus a
  conditional selection/test-block experiment on the frozen candidate bank.
- Tests for patient separation, score reconstruction, no-refit evaluation,
  corrupted checkpoint rejection, seed separation, and failed/missing tasks.

## Completed precision assessment

All quantities below are Stack-minus-CV-selected-single gains, in synthetic B24
units. Each row averages two fresh training cohorts, not 64,000 independent model
fits. S is the original selected CV score; F is the value of the matched
fold-policy mixture; R is the value after full-cohort refitting. The retained
data verify `S-R = (S-F) - (R-F)`.

| World | CV gain S | Assessed fold gain F | Assessed full-refit gain R | Mean absolute score error | Mean absolute refit shift |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shared | 0.066362 | 0.007080 | 0.006299 | 0.059282 | 0.000781 |
| Delayed | 0.012141 | 0.001788 | -0.002305 | 0.010353 | 0.004093 |
| Complementary | 0.121844 | 0.017648 | 0.007748 | 0.104196 | 0.010437 |
| Stage specialists | 0.068952 | 0.004531 | 0.010703 | 0.064421 | 0.006172 |

Original CV overstates the relative gain in all eight cohorts; its absolute error
exceeds the absolute refit shift in every cohort. Refit shifts are not zero:
complementary/1 loses 0.020338 in relative gain after refitting. That is a
Stack-versus-single change, not necessarily a loss in Stack's own policy value.
It includes training-size and fit-seed changes, not purely optimization instability.

All direct/vectorized reference checks pass. All oracle checks pass both the
original three-MCSE screen and the prospectively specified six-MCSE screen.
All 24 paired precision checks (fold gain, full-refit gain and their difference
in each cohort) pass; the maximum is 0.000989. This qualifies reference precision
for this screen, not learned-policy interval coverage or clinical validity.

## Fixed-policy audit: selected-score error is substantially smaller

Independent audit patients are not used to select these primary comparison
policies, fit the learners or fit FQE. No original selection index changes.

| World | Original CV mean absolute error | Independent DR mean absolute error | Assessed fold gain | Independent DR gain |
| --- | ---: | ---: | ---: | ---: |
| Shared | 0.059282 | 0.003807 | 0.007080 | 0.009997 |
| Delayed | 0.010353 | 0.002853 | 0.001788 | 0.002699 |
| Complementary | 0.104196 | 0.005084 | 0.017648 | 0.016434 |
| Stage specialists | 0.064421 | 0.007057 | 0.004531 | 0.009001 |

Independent absolute error is smaller in all four world means and all eight
cohorts. Together with the error/refit decomposition, this supports investigating
scoring and selection before further changing the policy learners. It does not
assign the entire original error to selection optimism: audit N is eight times
larger and audit fold averaging differs from CV, as detailed below.

One retained discrepancy deserves follow-up: delayed/0 has assessed gain
-0.003326, audit gain +0.000438, error +0.003765 and combined SE 0.001343
(standardized error +2.804). Other paired standardized errors range from -0.668
to +1.532. Eight selected-policy contrasts are insufficient to estimate reliable
coverage; do not call the seven less-extreme errors a validated coverage rate.

### Augmentation and variance

The baseline FQE plug-in is not the complete policy-value estimator. For example,
complementary/1 has a plug-in relative-gain error of -0.024491; the residual
corrections add +0.028360, leaving DR error +0.003869. Conversely, a correction
can worsen an individual realization, as in delayed/0. These examples do not
identify systematic bias from one cohort.

The final-stage correction has the largest diagonal variance in all eight
paired component covariance matrices. Its diagonal alone is 48.8%-73.8% of
total paired-score variance, but these are **not additive variance shares**:
cross-component covariances also matter. Their total contribution ranges from
-0.056026 to +0.125109. The saved full 5x5 matrices reconstruct total variance.
Do not infer that removing the final correction is valid or would remove that
fraction of variance; it is part of the identifying augmentation.

Complete-path matches/ESS range from 443 to 552 among 8000 patients, per frozen
fold policy and panel member. With four binary 0.5 randomizations, about 500
full-path matches are expected. These are path-support measures, not DR effective
sample sizes: nonmatching trajectories still contribute through augmentation.

### Evaluation sample size, not training sample size

| World | Paired audit SE at N=8000, two cohorts | Conditional N for SE=0.002, two cohorts |
| --- | --- | --- |
| Shared | 0.014667; 0.011403 | 430243; 260059 |
| Delayed | 0.001339; 0.002921 | 3584; 17063 |
| Complementary | 0.009396; 0.010559 | 176576; 222982 |
| Stage specialists | 0.011071; 0.007511 | 245121; 112835 |

These extrapolations use `ceil(paired_score_variance / 0.002^2)` for unchanged
frozen policies, nuisances and population. They exclude reference integration
error, learning uncertainty, selection uncertainty and distribution shift. They
are not a prospective clinical sample-size calculation. The protocol imposed
0.002 on assessment MCSE, not on audit SE; seven audits exceeding that value
therefore do not retroactively fail a nonexistent audit-precision gate. The large
numbers argue for investigating score variance rather than simply demanding
hundreds of thousands of training patients.

## Conditional candidate-bank experiment

Each cohort supplies four disjoint N=1000 selection/test block pairs. Policies
stay fixed, but the secondary experiment selects a new candidate index within
each selection block, then evaluates it in the paired independent test block.
The comparator single learner is selected in that same selection block. These
are not the primary original CV-selected policies in the table above.

Means over eight block pairs per world, conditional on two sets of fitted models:

| World | 854-bank optimism | 12-bank optimism | 854-bank independent test gain | 12-bank independent test gain |
| --- | ---: | ---: | ---: | ---: |
| Shared | 0.017435 | 0.005303 | 0.005476 | -0.002124 |
| Delayed | 0.008464 | 0.000405 | -0.003621 | -0.000244 |
| Complementary | 0.014692 | -0.009229 | 0.060932 | 0.027550 |
| Stage specialists | 0.022252 | 0.006319 | 0.045516 | 0.020665 |

The larger bank is more optimistic in every world mean, but it also has a larger
independent test gain in three worlds. The smaller bank improves the delayed
world's mean loss but sacrifices useful combinations elsewhere in this screen.
Its negative complementary-world optimism is a finite-block realization, not
proof of a generally conservative selector. **Do not promote the 12-vector bank
as the default.** Neither table is a full-procedure retraining comparison.

All three prespecified descriptive predictions held: P1 all eight assessment
budgets pass; P2 audit error is smaller in four worlds (required at least three);
P3 larger-bank optimism is greater in four worlds (required at least three).
These are descriptive mechanism checks, not three confirmatory hypothesis tests.

## Interpretation boundaries

The audit targets the fold-policy mixture actually scored during CV, not the
full-refit policy and not a new action-voting rule. Fold averaging happens before
computing patient-level SE; repeated folds are not independent patients.

With correct randomized treatment probabilities and frozen nuisances independent
of audit patients, sequential DR can remain unbiased despite misspecified FQE.
The plug-in/augmentation decomposition diagnoses cancellation and variance, not
automatically systematic bias in the augmented estimator. See the primary
[Jiang and Li reference](https://proceedings.mlr.press/v48/jiang16.html).

Independent audit N=8000 is larger than the original training/CV N=1000. A lower
absolute audit error alone cannot isolate selection optimism from improved
sampling precision. The equal-sized selection/test blocks address ranking noise
separately, conditional on frozen candidates; they do not reproduce all dependence
created by overlapping cross-validation training sets. Any audit sample-size
calculation concerns independent evaluation trajectories, not training size or
clinical recruitment requirements.

There is also a fold-role difference: each audit patient contributes scores from
all ten frozen fold fits, while an original CV patient contributes one held-out
fit per repeat (two scores). Both estimate the same fold-policy-mixture target,
but their variance designs differ. The independent audit and conditional bank
experiment therefore do not numerically partition every source of full-CV error.

The full-bank/reduced-bank block experiment measures ranking noise conditional
on existing fitted candidates. It does not demonstrate the best learner library,
an optimal selector, interval coverage, or clinical safety. No result promotes a
serving rule or opens a breast-cancer data/clinical gate.

## Recommended next steps, in priority order

1. **Match the scoring roles before attributing the CV gap.** Under a new
   evaluation-only protocol, reuse these frozen policies and qualified references.
   Give fresh audit patients one frozen fold fit per repeat, with balanced fold
   assignment independent of their outcomes, to match the original CV scoring
   roles. Compare against all-ten-fold averaging on the same patients and at
   matched N=1000/8000. Keep score error, paired variance and selection/test
   optimism separate. This isolates more of the sampling/fold-averaging effect;
   it still does not recreate dependence induced by overlapping CV training sets.
2. **Test one existing regularized FQE alternative on fixed policies.** The repo
   already has a centered/scaled, ridge-regularized spline scorer in
   `estimation/terminal_precision.py`; its earlier study gave modest, not uniform,
   gains. Adapt that prespecified recipe to the frozen Stack-11 bank rather than
   inventing a new policy learner. Train nuisances only on the original fold
   training patients; freeze them before fresh audit evaluation. Compare paired
   DR variance/error and stage covariance, not just plug-in prediction MSE.
   Prioritize final-stage residual behavior but keep the complete identifying
   augmentation. No simulator truth enters fitting or selection.
3. **Then stabilize the candidate search without discarding useful combinations.**
   If the scoring comparison is favorable, test one prospectively defined
   structured/sparse intermediate bank against the unchanged 854 and 12 banks.
   Judge independent policy value and adverse value changes alongside optimism.
   Do not choose a bank retrospectively from these eight cohorts, or automatically
   reinstate one-SE selection, which was not uniformly safer previously.
4. **Only after that, evaluate the entire learning procedure on fresh cohorts.**
   Keep N=1000 as the primary feasibility setting, predeclare baseline
   comparators, compute/failure budgets and across-cohort precision targets, and
   include all planned failures. Freeze a candidate before independent
   confirmation. Current conditional results do not justify a claim of ensemble
   superiority or calibrated learned-policy intervals.
5. **Keep clinical and sharing decisions separate.** The shared-immediate-effect
   versus shared-Q question still requires an explicit scientific choice before
   the unlaunched sharing confirmation. Breast-cancer work still needs a reviewed
   decision landmark, endpoint, eligible longitudinal cohort and governance.
   Neither a communication persona nor this synthetic score audit opens those
   gates. No email, clinical recommendation or confirmation run was initiated.

## Read-only verification

- Full regression: **1609 tests passed**, no skips, in 2565.293 seconds.
- The ten new focused tests passed; additional exact action-path enumeration
  and phase-status assertions passed after they were strengthened.
- Four operational-recovery tests and all 23 documentation tests passed on
  2026-10-25. Discovery now contains 1613 tests; the full 1609-test suite preceded
  the four recovery tests, so this is not a claim of a new full 1613-test run.
- All eight frozen-input hashes matched before recovery, and all eight original
  precision/CV calculations reconstructed from their raw arrays.
- Recovery preservation receipt: **14576 pinned files unchanged**, including
  the 14356 pre-study historical files and 220 original study files; no additions
  outside the new recovery root. Independent final verification also passed:
  all eight raw cohorts and the saved summary reconstruct; historical content
  and inventory have zero changed, added or removed files.
- Archived scientific source SHA-256:
  `96ccf788c4b18af03d8ebc9893a9a8bea93f2d180bd4c749306ef99031caba25`.
- Recovered summary SHA-256:
  `1642b65bd528af8c38f87030028f9aee8d743a7d3a0745a089b5fb3c67c95775`.

Reconstruct the summary and raw calculations without loading
any model checkpoint or changing artifacts:

```bash
PYTHONPATH=artifacts/terminal-score-audit-recovery-v1/snapshot/src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 scripts/verify_terminal_score_audit.py artifacts/terminal-score-audit-recovery-v1 --historical
```
