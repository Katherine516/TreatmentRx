# Terminal ensemble revision: evaluation and next priorities

Updated and independently verified on 2026-10-18. All planned phases are complete.

Research only. This revision is separate from the original independent study.
The original results, source, seeds and checksums were preserved. No clinical
serving behavior was changed, and no clinical release is authorized.

## Status and evidence hierarchy

- **Original v1 independent evaluation:** complete, 240/240 datasets, zero
  failures, all numerical checks passed and checksums verified. It did not
  establish consistent superiority over the OOF-selected single learner. See
  [the original results](TERMINAL_ENSEMBLE_INDEPENDENT_RESULTS_20261017.md).
- **Revision development screen:** complete, 32/32 datasets, zero failures, all
  numerical checks passed; checksum verification and re-summarization agree.
- **Revision sensitivity screen:** complete, 32/32 datasets, zero failures, all
  numerical checks passed; checksum verification and re-summarization agree.
- **Revision independent study:** complete, 160/160 datasets, zero failures, all
  numerical checks passed. Twenty prespecified training datasets per world,
  N=1,000; each fitted policy was assessed on 4,000 separate simulated patients.
  Checksum verification and independent re-summarization agree. Source,
  numerical environment and protocol match the frozen manifest in all phases.
- **Validation:** all 1,375 repository tests passed in 2,117.766 seconds
  (approximately 35 minutes 18 seconds), including the earlier 87 focused tests.
  The original test log was preserved under the revision artifact root.

The regularized global ensemble does not establish superiority over selecting
one learner. A substantial secondary gain for backward learning replicates in
the stage-specialist world, alongside losses in the other seven worlds. This
supports investigating when stage adaptation helps and how to control its cost.

The frozen [protocol](TERMINAL_ENSEMBLE_REVISION_PROTOCOL_20261017.md) and
[implementation record](TERMINAL_ENSEMBLE_REVISION_IMPLEMENTATION_20261017.md)
describe methods, provenance, the fixture reporting fix and the operational
checkpoint restart. The restart preserved all 34 completed records at that point;
interrupted, unsaved work used the same planned seeds on resumption.

## What was implemented

1. Separate simulation-only diagnostics for the best available voting candidate
   and the error in learning its weights. Candidate selection and assessment use
   different simulated patients. These are finite-sample diagnostics, not exact
   upper bounds or deployable oracle procedures.
2. A regularized global ensemble with exact vote-function deduplication, both
   tie rules, two patient-level five-fold partitions, paired score penalties,
   and saved scores, proposals and OOF-to-refit disagreements.
3. Honest backward voting and contrast stacking with a common learned future
   policy. Core fitting, anchor selection and each stage's selection patients are
   disjoint. Incompatible original Q scores are not averaged.
4. Two additional stress worlds, preservation of all six original worlds,
   N=500/1,000/2,000 comparisons, independent seed namespaces, explicit failures,
   complete-policy evaluation and approximate replication planning.

The primary revision is **regularized global voting**, fixed before revision
results were observed. Backward voting and contrast stacking are secondary.
Choosing a single learner remains a legitimate ensemble solution.

## Independent results: primary evidence for this revision

Twenty independent training datasets per world. Entries are differences in mean
terminal benefit from the v1-style OOF-selected single learner; parentheses
contain across-dataset Monte Carlo standard errors (MCSEs). All comparisons use
paired assessment patients and include finite rollout variability.

| World | Regularized global vote, primary | Backward vote | Backward contrast |
| --- | ---: | ---: | ---: |
| Shared | +0.00085 (0.00261) | -0.01442 (0.00530) | -0.01420 (0.00574) |
| Stage-varying | +0.00121 (0.00271) | -0.02478 (0.01062) | -0.02699 (0.00955) |
| Nonlinear | 0.00000 (0.00000) | -0.09572 (0.03060) | -0.05023 (0.01878) |
| Complementary | -0.00084 (0.00084) | -0.13410 (0.02478) | -0.05453 (0.02072) |
| Delayed | -0.00021 (0.00057) | -0.03415 (0.01135) | -0.03717 (0.00873) |
| Near ties | +0.00227 (0.00142) | -0.00400 (0.00223) | -0.00213 (0.00229) |
| Stage specialists | +0.01308 (0.00821) | +0.08039 (0.01644) | +0.09322 (0.01314) |
| Region specialists | 0.00000 (0.00000) | -0.16683 (0.03302) | -0.09815 (0.02028) |

Exact values are in the saved summary; the rounded table is descriptive. The
primary method was fixed before these results. Backward-method findings are
secondary, and choosing the most favorable method/world after inspection does
not turn it into a prespecified confirmatory result.

### Interpretation

**The primary research objective remains unmet for global voting.** Its
stage-specialist development gain of +0.06146 shrank to +0.01308 in the independent
screen. A descriptive t(19) 95% interval is approximately [-0.00411, +0.03026].
The positive primary differences in the other worlds also have descriptive
intervals spanning zero. Exact zero differences in two worlds reflect equality
on all recorded paired rollouts, not a proof of population equivalence.

**Backward stage adaptation has a credible, scenario-specific signal.** Backward
contrast improves on the selected single in 19/20 stage-specialist datasets;
backward voting improves in 16/20. Mean values are 1.17602 for selected single,
1.18909 for regularized global voting, 1.25640 for backward voting, 1.26923 for
backward contrast and 1.35828 for the simulator oracle. The contrast method closes
about 51% of the selected single's mean oracle-value gap in this world. Its paired
gain against the primary global ensemble is +0.08014 (MCSE 0.01473).

The seven fixed base learners' highest average value in this world is
q_nonlinear, also 1.17602. This is evidence of a useful learned combination in
this scenario, rather than merely beating a poor selected comparator. The
backward methods also differ in regression targets and data allocation, so the
gain cannot be attributed solely to stage-specific weights.

Saved weight audits are consistent with stage adaptation: mean q_nonlinear weight
for backward voting rises from 0.574/0.370 at stages 0/1 to 0.900/0.975 at stages
2/3. For contrast stacking, the corresponding weights are
0.529/0.338/0.764/0.875. These describe fitted combinations, not causal variable
importance or a prescription to hard-code the simulator's structure.

**The same backward methods have substantial costs elsewhere.** Both have
negative mean differences in the other seven worlds. In the region-specialist
world, both lose in 18/20 datasets. Backward voting loses as much as 0.59459 in one
dataset; contrast stacking's worst difference is -0.31659. In the complementary
world, contrast wins in 6/20, loses in 14/20 and averages -0.05453. A default
replacement based on the favorable stage-specialist result is not justified.

**Regularization trades some gain for fewer damaging changes.** Complementary
world losses decline from three legacy-vote datasets to one primary-method
dataset; the mean difference improves from -0.01202 to -0.00084. However, in the
stage-varying world, unpenalized repeated voting gains +0.01048 (MCSE 0.00299),
while the primary gains +0.00121. The paired primary-minus-unpenalized difference
is -0.00928 (MCSE 0.00322). A fixed one-SE penalty therefore deserves controlled
development tuning; its value is not uniformly established by stabilization.

**Improving learner selection also matters.** Against the repeated selected
single, the primary differences are -0.00274 (MCSE 0.00213) in the shared world,
+0.00072 (0.00050) in stage-varying, +0.00089 (0.00068) near ties and +0.01308
(0.00821) in stage specialists. They are zero in nonlinear and region specialists
and negative in complementary and delayed. Thus gains over the original selector
cannot all be described as gains from mixing learners.

### Candidate-class headroom

The diagnostic compares a simulator-selected original voting-bank candidate with
a simulator-selected base learner on a separate assessment sample. It measures
the fitted search bank; it is not an exact bound over all voting policies.

| World | Diagnostic representation gain (MCSE) | Legacy weight-learning gap (MCSE) |
| --- | ---: | ---: |
| Shared | -0.00000 (0.00011) | +0.00846 (0.00339) |
| Stage-varying | +0.00076 (0.00030) | +0.01956 (0.00343) |
| Nonlinear | 0.00000 (0.00000) | 0.00000 (0.00000) |
| Complementary | +0.00200 (0.00200) | +0.01402 (0.00780) |
| Delayed | 0.00000 (0.00000) | +0.00384 (0.00158) |
| Near ties | +0.00044 (0.00033) | +0.01107 (0.00199) |
| Stage specialists | +0.03458 (0.01146) | +0.01770 (0.00908) |
| Region specialists | 0.00000 (0.00000) | 0.00000 (0.00000) |

The tiny negative shared-world estimate is possible because candidate selection
and assessment use different Monte Carlo samples. Headroom and optimization gap
are paired complete-policy diagnostics, not clinical effects.

Global voting has little measured representation gain in most worlds, although
learning its weights can still lose value. Stage adaptation enlarges the policy
family and shows a gain where the strongest original learner is insufficient.
The region-specialist label alone did not produce a complementary fitted global
library; all 20 primary fits selected q_nonlinear there. Adding more weights or
more named algorithms without useful alternative decisions is unlikely to solve
this specific limitation.

## Precision and study sizing

The prespecified planning report estimates 173 independent training datasets for
the primary method's stage-specialist comparison to detect an illustrative
0.01-unit gain with 80% power and familywise 5% across eight worlds, using the
observed paired SD and a normal approximation. This is a future design estimate,
not retrospective evidence of effectiveness. It refers to simulation
replications, each with N=1,000 training patients, not 173 participants.

The 20/world minimum returned for other worlds is an implementation floor under
their observed variances. In particular, zero observed variance does not certify
an adequate universal sample size. Requirements for a new backward method or a
new selector must use that procedure's own variability and comparison family.
Do not extend the completed independent screen after inspection to seek a
positive result. The N=500/2,000 screens below are too small to establish a
participant sample-size requirement.

## Development results

Four training datasets per world; N=1,000. Differences below are mean terminal
benefit minus the v1-style OOF-selected single learner. Parentheses are Monte
Carlo standard errors across independently generated training datasets, including
finite rollout noise. They are not patient-level uncertainty intervals.

| World | Regularized vote, primary | Backward vote | Backward contrast |
| --- | ---: | ---: | ---: |
| Shared | -0.00051 (0.00051) | -0.00909 | -0.00948 |
| Stage-varying | +0.00324 (0.00447) | -0.01457 | -0.00626 |
| Nonlinear | 0.00000 (0.00000) | -0.09957 | -0.04652 |
| Complementary | 0.00000 (0.00000) | -0.17205 | -0.17410 |
| Delayed | -0.00010 (0.00010) | 0.00000 | 0.00000 |
| Near ties | +0.00068 (0.00068) | -0.00229 | -0.00253 |
| Stage specialists | +0.06146 (0.03569) | +0.00660 | +0.04850 |
| Region specialists | 0.00000 (0.00000) | -0.13710 | -0.15340 |

The full machine-readable summary retains standard errors for every comparator,
oracle regrets and failures. Four datasets per world are insufficient to declare
superiority, equivalence or a general sample-size effect.

### What these results do and do not show

**There is a plausible combination gain in the stage-specialist world.** Its
diagnostic original-bank representation gain is +0.08092 (MCSE 0.02924); learned
regularized voting gains +0.06146 against both selected-single comparators. This
is more informative than requiring a mixture to win where one learner already
dominates. The independent primary gain is smaller and remains imprecise, as
reported above; backward adaptation has the stronger secondary signal.

**Many other worlds offer no measured gain within the current global voting
class.** Development representation gain is zero in shared, stage-varying,
nonlinear, complementary, delayed and region-specialist worlds, and approximately
+0.00103 near ties. These are results for the fitted library and sampled search
bank, not proofs that no ensemble can improve. Global weights still cannot vary
by patient history or stage, even after stabilization and deduplication.

**Repeating selection and combining learners are different mechanisms.** The
primary method equals the repeated selected single in policy value in six of
eight development worlds. Its +0.00068 near-tie difference from the original
selected single is therefore not a mixing benefit. Comparisons with the repeated
selected single are retained throughout the study.

**The backward methods are not ready to replace global voting.** Sharing a
continuation target removes an estimand mismatch; it does not guarantee accurate
regression, efficient fitting or optimal complete-policy selection. Their large
development losses must remain visible, not be averaged away across scenarios.

## Sample-size sensitivity results

Two independently generated training datasets per world and sample size. These
are **unpaired across sample sizes**: differences between N=500 and N=2,000 also
reflect different training realizations. Each entry is a mean policy-value
difference from the selected single; full MCSEs are in the saved summary.

| World | Primary, N=500 | Primary, N=2,000 | Backward vote, N=500 | Backward vote, N=2,000 | Backward contrast, N=500 | Backward contrast, N=2,000 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Shared | +0.00020 | +0.00852 | -0.02521 | -0.00795 | -0.00364 | -0.00849 |
| Stage-varying | +0.00005 | 0.00000 | -0.06665 | +0.00132 | -0.07427 | -0.00467 |
| Nonlinear | 0.00000 | 0.00000 | -0.22358 | -0.02638 | -0.09879 | +0.00352 |
| Complementary | 0.00000 | 0.00000 | -0.01049 | -0.07901 | -0.05987 | +0.02972 |
| Delayed | +0.02704 | +0.00303 | -0.02816 | -0.00851 | +0.02731 | -0.03631 |
| Near ties | -0.00467 | -0.00545 | +0.00351 | +0.00430 | +0.00472 | +0.00426 |
| Stage specialists | +0.04921 | +0.05117 | -0.03316 | +0.02365 | +0.02571 | +0.07483 |
| Region specialists | 0.00000 | 0.00000 | -0.11464 | +0.00149 | -0.11424 | -0.04691 |

There are examples of smaller backward-method losses at the larger sample size,
but the pattern is neither uniform nor established by two datasets. In
particular, backward voting in the complementary world and contrast stacking in
the delayed world do not show monotone improvement. The primary stage-specialist
gains have MCSEs 0.04921 and 0.05117, respectively: the screen is too small to
interpret similar means as stable performance. No sample-size requirement or
superiority claim follows from this table.

## Why backward alignment can still lose

The following are distinct, testable explanations, not established causal
attributions of the observed losses:

1. **Restricted continuation regression.** The backward nuisance uses the
   nonlinear-tailoring Q candidate, but its treatment-free component is linear.
   The global policy evaluator instead uses a richer action-specific regression.
   Earlier-stage values under a nonlinear future policy need not have a linear
   treatment-free component. An uncentered action-interaction regression can
   also transfer prognostic misspecification into estimated treatment contrasts.
2. **Data allocation and score variability.** At N=1,000, backward core models
   use 500 patients; the anchor and each stage's weight fit use only 100. Under
   uniform binary randomization, a fixed four-decision rule matches roughly
   100/16 complete anchor paths in expectation. Augmentation uses more than those
   matches, but the small role-specific samples still create a variance concern.
3. **Plug-in continuation and reuse within the core.** Earlier regression targets
   are predictions from a fitted future nuisance on the same core. Honest
   validation prevents current selection outcomes entering future-policy
   training, but does not remove continuation-regression error or in-sample
   nuisance overfitting.
4. **History-distribution mismatch.** Stage selection averages suffix value over
   randomized observed histories. With a restricted policy class, this need not
   optimize performance under the histories induced by the final earlier-stage
   policy. The complete-policy rollout is the relevant outcome.

## Exploratory local complementarity

`scripts/analyze_terminal_revision.py` reads saved development proposals and
regenerates the recorded synthetic histories without refitting any model. It is
an exploratory diagnostic, added after the algorithm freeze, not a new primary
endpoint or a source of training labels.

In the complementary world's negative-X subgroup, q_nonlinear has positive
optimal-continuation action cost on about 17.6% of stage-0 histories and 14.4% of
stage-3 histories. Another library member supplies an optimal action on all those
observed error histories in this small screen. The corresponding recoverable
one-step costs average approximately 0.0749 and 0.0599 within that subgroup.

This suggests that alternative actions exist locally even when global voting
finds no improvement. However, these are optimal-continuation costs on randomized
histories, not attainable gains of a learned complete policy. They do not justify
hard-coding an oracle-informed subgroup rule or claiming a clinical subgroup
effect. A history-dependent gate would require separate learning and evaluation.

## Next priorities based on the completed evaluation

1. **Run a paired mechanism study before another large screen.** Use fresh
   development seeds and all eight worlds at N=1,000. First compare fixed base
   learners fit on the same 500-patient core with their full-N counterparts, to
   quantify the cost of the split. Then hold the core/anchor/stage split,
   candidate library, penalties and stage objective fixed and replace only the
   backward augmentation/propagation nuisance with the richer action-specific
   regression already used by global policy evaluation. Include a common-
   continuation single-learner control to distinguish combination from changed
   regression. For conditional-error diagnosis, freeze a learned suffix and
   assess both regressions against that same suffix's value, using independent
   conditional simulations with a stated Monte Carlo precision requirement.
   The optimal-continuation oracle answers a different question. In particular,
   learned forest rules can depend on the noisy biomarker, so a noise-free or
   mean-state substitution is not a valid fixed-policy reference. Then refit each
   complete procedure to measure the end-to-end effect of propagating its new
   nuisance predictions. Save stage-specific continuation errors, selected
   weights, validation-score variability and independently assessed complete-
   policy value.
   A richer prognostic basis and action-centered treatment contrasts are separate
   ablations. Prewrite the expected direction of each change.
2. **Tune stability and sample allocation within development.** Compare a small
   fixed penalty grid, including the existing unpenalized and one-SE methods,
   using nested patient-level policy-value evaluation. Then compare the honest
   split with properly nested role rotation or cross-fitting. A participant
   validating stage t must not have helped learn its future policy. Include the
   full-N selected single as a practical comparator and matched-core controls for
   mechanism attribution. Evaluate the exact final refitting procedure.
3. **Learn when to use stage adaptation.** Treat selected single, global voting
   and backward combinations as candidate complete-policy learning procedures.
   Outer training folds must refit each entire procedure before a terminal-value
   score is computed on held-out patients. Use regularization toward the
   selected single/global policy and allow a simpler solution. This is intended
   to retain stage-specialist gains while reducing the observed losses; the
   present results do not establish that such a selector will succeed. A small
   stage/history-dependent gate can follow if useful local complementarity
   persists; start with stage variation before adding patient-specific routing.
   Use observed-data value scores rather than simulator-informed action labels.
4. **Confirm a focused paper question after development.** A defensible question
   is whether a data-adaptive choice of global versus stage-adaptive combination
   improves terminal policy value while controlling losses in simple worlds.
   Predefine the primary algorithm, comparator, gain target, loss tolerance and
   multiplicity family. Use the new procedure's paired variability to size a
   fresh confirmation study. Retain every present scenario, including negative
   ones. This completed independent study becomes development evidence for any
   further algorithm it motivates and cannot validate that new algorithm.

The immediate implementation priority is step 1: identify whether continuation
regression or sample allocation explains the failures, while preserving the
strong stage-specialist result as a benchmark. A larger library or a larger
confirmation run alone would not answer that mechanism question.

The simulation remains a randomized, binary-action, uncensored synthetic methods
study. Real-data feasibility, clinical endpoint interpretation, action/dose
availability, observational assignment models and disease-specific validation
remain separate future work. Adding oncology scope does not address the current
ensemble-learning bottleneck.

## Verification and provenance

No models were refit for this evaluation. All 457 checksummed revision entries
were verified across development, sensitivity and independent stores, and all
three summaries were independently regenerated from worker records. The
original v1 store was also verified and re-summarized from its original frozen
worktree; its 240 records, source, environment and published checksums agree.
All 34 completed records from the earlier operational restart still match their
saved hashes.

- Revision source SHA-256:
  `25285b10cc31f79f25d3cc72868cafee6214372daf82074540981d0720533108`.
- Independent manifest SHA-256:
  `80535c9122c7149a3102f66c03cacca66994112927291a3d377814aacfafbddd`.
- Independent summary SHA-256:
  `bb44282c0f058eb1c1367fc47e61718cce2f0b6884adc3338c5dc6ba7cb96119`.
- Independent checksum inventory SHA-256:
  `089b581dc9431f8226025c4ce668006362b440fbae7f1fc00c480dc1fb0f819f`.
- Complete regression log: `artifacts/terminal_revision_20261017/full_regression_20261017.log`;
  SHA-256 `e9aa0c84b5701a50cc1ab3e4570ba20fd05e93dd755cd438213646c7d5ca0621`.

The log's `saved 202910081: failed` message comes from the test that deliberately
injects and preserves a failed study worker (`test_resuming_does_not_retry_a_failed_worker`).
The suite ends `Ran 1375 tests ... OK`; the message is not a regression failure.
The full suite verifies implementation contracts. Statistical performance is
assessed by the separate simulation results above.

## Methodological context

The sequential super-learning literature motivates selecting rules using losses
aligned with the treatment-value target, and explicitly distinguishes blip and
classification approaches. Its asymptotic results do not guarantee that this
finite-sample, restricted and regularized implementation beats a selected single
learner in every world. See [Super-Learning of an Optimal Dynamic Treatment
Rule](https://pmc.ncbi.nlm.nih.gov/articles/PMC6056197/).

The ODTR SuperLearner simulation literature also supports examining library
composition, metalearner choice and mean outcome under the rule as separate
design decisions. That supports controlled ablations here, not importing a
published superiority claim into this implementation. See
[The optimal dynamic treatment rule superlearner: considerations, performance, and application](https://pmc.ncbi.nlm.nih.gov/articles/PMC10238854/).
