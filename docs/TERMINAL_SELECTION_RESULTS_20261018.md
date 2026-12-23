# Validation-score error, refitting and selection stability

Protocol/start date: 2026-10-18. Evaluation completed: 2026-10-19.
Research-only terminal-benefit track. No clinical serving change.
Protocol: [frozen design](TERMINAL_SELECTION_PROTOCOL_20261018.md).

## Implementation and verification

Two new opt-in modules leave the previous estimator and study modules unchanged:

- `estimation/terminal_selection.py` retains every exact outer-fold fitted
  procedure, reproduces the old selector as a matched control, averages repeated
  scores within patients, and implements the fixed consensus/penalty rules.
- `feedback/terminal_selection.py` independently rolls out those fold policies
  and their full-N refits, runs an independent randomized score audit, measures
  same-cohort fit-seed sensitivity, and executes immutable phased experiments.

The research workflow is now:

```text
N=1,000 training patients
  -> two outer patient partitions
  -> refit every complete candidate inside each outer training fold
  -> score only its held-out patients: [repeat, patient, candidate]
  -> average within patients and apply the frozen selection rule
  -> use the chosen candidate's full-N refit to return treatment actions

After choices are frozen, feedback only:
  retained fold policies + full-N policies
  -> independent randomized score audit and paired policy rollouts
  -> separate validation-score error, refit shift and final policy value
```

The first partition, raw validation scores, full-N fit audit and original-policy
actions exactly reproduce `fit_nested` in integration tests. Unequal fold sizes,
patient exclusion, repeated-patient counting, consensus fallback, nonfinite
scores, seed isolation, audit independence and preservation guards are tested.
The first focused run exposed an incorrect path in a new test; that test was
corrected to `estimation/training.py`, and all five contract tests passed on
rerun. All fifteen new tests have passed across the focused runs.

The full regression suite passed **1,408 tests in 1,861.229 seconds** on the
unchanged frozen source. Both study phases completed: 16 diagnostic and 24
independent cohorts, zero fit failures, and passing numerical/integrity checks.
All 40 saved fit/score audits were independently reconstructed and checked.

## Diagnostic: the two errors are now separately measured

All **16/16** new diagnostic cohorts completed, with zero fit failures and passing
numerical checks. Each contains 1,000 training patients; evaluation uses a
separate 1,000-patient randomized score audit and 6,000 paired rollout patients.
There are two training datasets per world, so this is mechanism evidence, not a
precise population-level bias estimate or a confirmation study.

For each complete candidate procedure, the stored quantities are:

`S - R = (S - F) - (R - F)`

S is the outer validation score, F is the population value of the exact frozen
fold policies, and R is the full-cohort refitted policy value. Independent
rollouts approximate F and R and carry paired Monte Carlo errors. The identity
is checked both for absolute values and improvements over selected-single.

F weights folds by their validation sample sizes. It is a mixture selecting a
fold policy once at baseline, **not a stagewise voting ensemble**. R-F combines
training-size, composition, internal-tuning and seed effects; it is not a pure
causal effect of adding patients. A second same-cohort full fit separately
probes seed sensitivity, but one seed pair per cohort does not identify its full
conditional distribution.

### Selected gains: score overstatement is the larger average problem here

The original selector switched away from selected-single in **7/16** datasets.
Among these seven selected improvements:

| Quantity | Mean | Mean absolute magnitude |
| --- | ---: | ---: |
| Validation-score error, S-F | +0.09184 | 0.09184 |
| Full-refit shift, R-F | +0.01580 | 0.03690 |
| Fresh audit-score error, A-F | +0.01201 | 0.07615 |
| Original score minus fresh audit, S-A | +0.07983 | 0.10659 |

All seven selected validation-gain errors were positive. The fresh audit's mean
error is smaller but its scatter remains large: across these seven cohorts its
MCSE is 0.03664. This pattern is consistent with noisy score-based selection and
selection optimism. It does **not** identify systematic DR-estimator bias or
prove that every candidate's score is biased. S-F also includes finite
validation-population composition and rollout error.

Across all sixteen datasets, including the nine zero contrasts when the anchor
was selected, mean S-F is +0.04018 and mean R-F is +0.00691. Conditional-on-switch
and unconditional denominators should not be interchanged. Cross-world pooling
here equally weights the eight simulation worlds; it is not a clinical
population estimand.

### Results by world

These are mean selected **contrasts against selected-single**, with two fitted
training datasets per world. Zero error in a no-switch row is a zero contrast,
not evidence that absolute selected-single value estimation is perfect.

| World | Switches / 2 | Final gain | Score error S-F | Refit shift R-F | Fresh audit error A-F |
| --- | ---: | ---: | ---: | ---: | ---: |
| shared | 0 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |
| stage_varying | 1 | -0.00808 | +0.04221 | +0.00490 | -0.06139 |
| nonlinear | 1 | +0.00935 | +0.04022 | +0.01959 | +0.01587 |
| complementary | 1 | -0.00272 | +0.06228 | -0.03291 | -0.04338 |
| delayed | 1 | 0.00000 | +0.06771 | +0.02700 | +0.02707 |
| near_ties | 1 | +0.00539 | +0.05650 | +0.00682 | +0.08266 |
| stage_specialists | 2 | +0.14714 | +0.05251 | +0.02991 | +0.02121 |
| region_specialists | 0 | 0.00000 | 0.00000 | 0.00000 | 0.00000 |

One stage-varying run is particularly clear: its selected validation-gain error
is +0.08441, while refitting changes the relative value by +0.00981. The final
gain is -0.01616 (within-rollout MCSE 0.00109). The problem was present before
refitting. In contrast, one complementary run has a substantial negative refit
shift of -0.06583 (MCSE 0.00735); its final gain of -0.00543 (MCSE 0.00987) is
too imprecise to call a resolved loss. Both mechanisms must remain visible.

### Refitting is not negligible for the backward procedures

For fixed, not post-selected, candidate procedures across all sixteen cohorts:

| Candidate | Mean absolute score error in gain | Mean absolute refit shift in gain |
| --- | ---: | ---: |
| global_0 | 0.0330 | 0.0167 |
| global_0.5 | 0.0297 | 0.0126 |
| global_1 | 0.0215 | 0.0087 |
| backward_legacy | 0.0729 | 0.0706 |
| backward_rich | 0.0713 | 0.0639 |
| backward_rotated | 0.0432 | 0.0320 |

Thus the selected-gain finding should not be generalized to claim that score
error dominates refitting for every procedure. Mean absolute **same-cohort
fit-seed** changes in absolute value are 0.04280 for legacy backward, 0.03822 for
rich backward, 0.02052 for rotated backward, and 0.00122 for selected-single.
These descriptive paired-seed measurements motivate retaining rotation and
separately measuring refit sensitivity, not declaring them solved.

## Stabilization comparison

The original three-fold one-SE rule is the matched comparator. All new rules
share its full-N candidate fit. Two fresh outer partitions feed:

- `repeated`: one-SE penalty after averaging scores within patients.
- `conservative`: two-SE penalty on the same averages, a secondary ablation.
- `consensus`: primary experimental rule; one-SE on the averages, with a
  candidate eligible only if its paired mean gain is positive in both splits.

N remains 1,000, not 2,000. The partitions are dependent; the SE penalties are
selection heuristics, not confidence bounds. All rules return a single complete
policy and are fixed before independent outcomes are seen. No simulator truth
or fresh score-audit outcomes enter fitting or selection.

Comparisons are paired within the fresh screen, not a comparison of a new phase
mean with an older study's mean. A "switch" is a change in selected procedure
identity; two procedures can still give identical actions. A harmful switch
below means negative **whole-policy value relative to the selected-single
procedure**, not an individual patient's adverse event. Point-negative gains
and gains below minus two within-rollout MCSE are reported separately; the
latter is a numerical-resolution check, not multiplicity-adjusted inference.

Independent screen status: **complete**, 24/24 scheduled fresh cohorts, three
per world, zero failures. All numerical checks pass. The table gives final
policy-value differences against the same full-N selected-single procedure;
parentheses are across-training-cohort MCSE, not confidence limits. Each cohort
has a separate 6,000-patient paired rollout with its own numerical MCSE.

| World | Original | Repeated, one SE | Repeated, two SE | Consensus (primary) |
| --- | ---: | ---: | ---: | ---: |
| shared | -0.04461 (0.04468) | +0.00172 (0.00172) | 0.00000 (0.00000) | 0.00000 (0.00000) |
| stage_varying | 0.00000 (0.00000) | -0.00226 (0.00226) | 0.00000 (0.00000) | -0.00226 (0.00226) |
| nonlinear | +0.00306 (0.00306) | +0.00306 (0.00306) | +0.00306 (0.00306) | +0.00306 (0.00306) |
| complementary | 0.00000 (0.00000) | 0.00000 (0.00000) | 0.00000 (0.00000) | 0.00000 (0.00000) |
| delayed | 0.00000 (0.00000) | 0.00000 (0.00000) | 0.00000 (0.00000) | 0.00000 (0.00000) |
| near_ties | -0.00318 (0.00318) | -0.00318 (0.00318) | 0.00000 (0.00000) | -0.00318 (0.00318) |
| stage_specialists | -0.04470 (0.06883) | +0.08490 (0.05244) | +0.06023 (0.06023) | +0.08490 (0.05244) |
| region_specialists | 0.00000 (0.00000) | 0.00000 (0.00000) | 0.00000 (0.00000) | 0.00000 (0.00000) |

### Selection stability and its cost

| Rule | Procedure switches / 24 | Negative-gain switches / 24 | Negative beyond 2 rollout MCSE / 24 | Equal-world mean gain |
| --- | ---: | ---: | ---: | ---: |
| Original | 9 | 4 | 4 | -0.01118 |
| Repeated, one SE | 8 | 2 | 2 | +0.01053 |
| Repeated, two SE | 2 | 0 | 0 | +0.00791 |
| Consensus | 6 | 2 | 2 | +0.01032 |

Consensus retained selected-single in 18/24 cohorts and changed procedure
identity relative to the original rule in eight. Its final value improved
relative to the original in four cohorts, worsened in two, and tied in eighteen.
The equal-world mean paired improvement was +0.02149. These are descriptive
screen results, not a target-population effect or a multiplicity-controlled
claim of superiority. Zero estimated variance in three identical outcomes does
not establish equivalence or a zero future failure probability.

The stronger penalty avoids both remaining small negative gains, but it also
rejects a useful stage-specialist policy: in replicate 1, consensus selected
legacy backward with a gain of **+0.07402**, whereas the two-SE rule retained
selected-single. Both selected rotated backward in replicate 0, gaining
**+0.18068**. In replicate 2, both retained selected-single. The two-SE rule's
zero observed harmful switches therefore comes with 22/24 anchor selections,
not proof of safety or a free improvement. It remains a secondary research
candidate; it is not promoted after inspecting the test results.

Consensus does not guarantee improvement: its stage-varying replicate-2 gain
was -0.00677 and near-tie replicate-0 gain was -0.00955. Reusing one cohort in
two partitions cannot remove correlated outcome noise. Conversely, more changes
are not automatically useful: several differently named procedures produced
identical measured rollout values.

### Both mechanisms persist in the independent screen

For original selected gains across all 24 cohorts, mean absolute score error
was **0.02398**, versus **0.02175** for the refit shift. Their RMSEs were 0.04648
and **0.05739**, respectively. Unlike the diagnostic screen, large refit shifts
now make the second component at least as important. The smaller diagnostic
sample must not be used to declare refitting a minor problem.

Two examples identify why keeping both measurements matters:

- Shared replicate 1: rich backward had a fold-policy gain of +0.00293, a
  validation score of +0.06013, and a full-refit gain of -0.13398. Score error
  was +0.05719; refit shift was **-0.13691**. Consensus rejected this candidate
  because its paired mean gains disagreed across the two outer partitions.
- Stage-specialist replicate 1: the original rich-backward choice had score
  error +0.04474 and refit shift **-0.23144**, producing a final gain of
  -0.17678. Repeated/consensus selection instead chose legacy backward with
  +0.07402. No rollout value was used in making that choice.

Repeated scoring also improves accuracy for fixed candidates, not just through
more frequent anchor choices. Mean absolute score error across the 24 cohorts:

| Fixed procedure | First partition | Average of two partitions |
| --- | ---: | ---: |
| global_0 | 0.02341 | 0.01722 |
| global_1 | 0.01048 | 0.00549 |
| backward_legacy | 0.06375 | 0.05033 |
| backward_rich | 0.05607 | 0.04048 |
| backward_rotated | 0.04347 | 0.04238 |

Each error is measured against its own exact frozen-fold-policy mixture target.
The primary selector's mean absolute score error was 0.00911 and mean absolute
refit shift 0.00468, partly because it chooses different candidates and more
often retains the anchor. **The underlying candidate fits were not repaired**:
all selectors share the same full-N fitted bundle. The change stabilizes which
procedure is used, not the coefficient estimates inside every procedure.

The prospective predictions were directionally supported: diagnostic selected
gains overstated value in near_ties/stage_varying; refitting did not explain
everything; and repeated/consensus selection reduced observed harmful switches.
The predicted conservative trade-off also appeared. The important qualification
is that refit instability was more consequential in the independent screen than
the diagnostic average suggested. Broad superiority remains unestablished.

## Reproducibility and preservation

New store: `artifacts/terminal_selection_20261018/`.
Frozen source SHA-256:
`69a6f3b0e6f9fc955c69bd6bff038a0f8bc5a02c6ba176958120d859e91df416`.
An archived source copy, protocol digest, environment, locked schedule and all
fit/score audits accompany the records. The diagnostic summary was recomputed
from its workers, all sixteen audits were checked against their raw scores and
fold references, and the algebraic identities were independently rechecked.
All 162 source/protocol files in the preceding mechanism study's source identity
are byte-identical in the working source; only the two new research modules
were added. `source_isolation.json` records this check.

All **1,090** pinned files from the original independent evaluation, revision
independent evaluation and completed mechanism study root remain byte-identical
after both phases. None was rescored or used as new confirmation.
`scripts/analyze_terminal_selection.py` reproduces the saved-audit checks and
descriptive analyses without selecting a test-set winner.

Existing completed stores can be verified without rerunning their fits:

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_selection --output artifacts/terminal_selection_20261018 --phase diagnostic --jobs 6
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_selection --output artifacts/terminal_selection_20261018 --phase independent --jobs 6
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src python3 scripts/analyze_terminal_selection.py --root artifacts/terminal_selection_20261018
```

Use the matching frozen source/environment; the runner refuses changed plans.
The analysis command updates only the new root's derived analysis, never worker
records or completed phase summaries. Reproducing these seeds is not a new
independent confirmation.

## Next priorities and decision boundary

1. **Preserve both screens and the selected-single anchor.** Consensus is a
   promising research candidate, not an established default. Keep the two-SE
   alternative as a prespecified development comparator. Choose a paper-level
   gain/loss objective before tuning more thresholds; do not call a synthetic
   value-unit threshold a clinical MCID.
2. **Stabilize the backward candidate fits themselves.** On new development
   seeds, compare multiple fit seeds at fixed N and matched outer training sizes
   (for example 667 versus 800 versus 1,000). Separate algorithmic randomness
   from training-size/composition effects before choosing continuation shrinkage
   or a frozen-policy aggregate. Any aggregate needs its own honest whole-policy
   assessment; averaging component values does not assess a voting policy.
3. **Improve honest value-score precision.** Use the retained-policy diagnostic
   to compare current nuisance regression with stronger, cross-fitted fixed-
   policy value estimators and an explicitly evaluation-only oracle ceiling.
   Judge error and variance, not simply how often a selector switches. Additional
   partitions do not add independent patients; N=1,000 remains the budget.
4. **Freeze and evaluate a larger fresh comparison after those decisions.**
   Three cohorts per world cannot establish broad superiority, a loss bound or
   a reliable failure probability. Retain individual-learner and selected-single
   benchmarks. Size training-dataset replication for the frozen claim, and
   profile/cache demonstrably equivalent computation before a large run. Do not
   automatically extend these completed screens or choose a winner on them and
   then relabel their results as confirmation.

Clinical serving, existing independent evaluations and release gates remain
unchanged. No real-data/oncology expansion or clinical recommendation is
authorized by this simulation screen.
