# Terminal mechanism and complete-policy selection results

Research only. Implementation does not imply a policy-value improvement or a
clinical release. The original and previous-revision independent evaluations
are preserved unchanged.

**All scheduled phases are complete and verified.** Role rotation improves mean
value over the single rich backward fit in all eight scenarios, but the primary
nested selector does not establish consistent superiority over selecting one
learner. The strongest signal remains specific to stage specialists.

## Execution status

The source is frozen at
`ead1a84e20410e9a63a6e72e7053732b1f03eecd55238bc445c78377116398a9`.

- Two full-size implementation fixtures passed.
- All 105 focused tests passed before the study.
- The complete regression suite passed: **1,393 tests in 1,228.441 seconds**.
  Its recorded source remained unchanged. A subsequent 23-test documentation
  check also passed.
- The initial mechanism phase completed all 32 fits without fit failures, but
  two conditional-reference MCSEs exceeded 0.03: 0.03389 and 0.03610. Its gate
  correctly blocked development and independent evaluation.
- The separately documented reference-only repair completed all 32 mechanism
  datasets. Its maximum reference MCSE is **0.01777**. Every learned-policy
  value, paired difference, oracle regret and fitted-policy audit hash is exactly
  unchanged from the initial run. These are matched repeated computations, not
  32 additional independent training datasets.
- Development completed 16/16 datasets with zero failures and passing numerical
  checks; checksums and independent re-summarization agree.
- Independent evaluation completed 80/80 datasets with zero recorded fit
  failures and passing numerical checks. All three phases passed checksum
  verification and independent re-summarization: **128 planned training
  datasets**, excluding the 32 matched reference-repair repetitions.
- An operational interruption left 72 completed independent records and a stale
  lock, with no live coordinator or workers. The lock was archived, 248 existing
  files were hashed, and only the eight unfinished runs were resumed with their
  original seeds. All 248 checkpointed files remain byte-for-byte unchanged.
  Zero recorded fit failures does not mean execution was uninterrupted.

The [prospective protocol](TERMINAL_MECHANISM_PROTOCOL_20261018.md),
[reference amendment](TERMINAL_MECHANISM_REFERENCE_AMENDMENT_20261018.md) and
[implementation record](TERMINAL_MECHANISM_IMPLEMENTATION_20261018.md) specify
the sequence, scientific target, candidate procedures and integrity controls.
No learner, penalty, candidate set or independent seed was changed in response
to a study result. The reference repair increased Monte Carlo draws, not the
acceptance threshold.

## What was implemented, in priority order

1. **Matched mechanism controls.** Compare all seven original learners at full
   N=1,000 and on the exact half-size core used by backward learning. Verify
   that a fixed nonlinear single learner inside the backward recursion
   reproduces the same-core nonlinear Q learner.
2. **Continuation regression and patient reuse.** Test a richer, action-specific
   continuation nuisance and the majority action of three honestly split,
   role-rotated backward policies. Every patient reaches a regression core at
   least once, but no component regression secretly uses all N patients.
3. **Whole-procedure selection.** Three outer patient folds independently refit
   selected-single, three global voting penalties, legacy backward contrast,
   rich backward contrast and rotated rich policies. A regularized selector and
   a prespecified unpenalized control choose among these complete procedures.
   Refit on full N and assess the exact resulting policy separately.
4. **Frozen evaluation.** Separate mechanism, development and independent seed
   blocks, source snapshots, numerical gates, saved patient-level audits,
   checksum verification, failed-fit accounting and future replication planning.

The comparison target remains mean continuous benefit at month 24 after four
treatment decisions, with no death or missingness and known binary randomization.
The outer scores train the selector; they are not independent final evidence.

## Mechanism screen: reduced sample size is only part of the problem

Four independently generated training datasets per world, N=1,000. Each policy
is assessed on 3,000 separate paired simulated patients. Entries are mean paired
terminal-benefit differences; parentheses are across-dataset MCSEs. The reference
single learner in this table is fixed q_nonlinear, not an OOF-selected learner.

| World | Half-core minus full-N single | Legacy backward minus half-core single | Rich minus legacy backward |
| --- | ---: | ---: | ---: |
| Shared | -0.00989 (0.00599) | +0.00255 (0.03165) | +0.00543 (0.02643) |
| Stage-varying | -0.00395 (0.00237) | +0.01459 (0.01235) | -0.00034 (0.00411) |
| Nonlinear | -0.00093 (0.00296) | +0.00622 (0.00270) | -0.01451 (0.00698) |
| Complementary | -0.05826 (0.03022) | -0.10067 (0.08971) | +0.00187 (0.08821) |
| Delayed | 0.00000 (0.00000) | -0.00826 (0.00826) | +0.00069 (0.00069) |
| Near ties | +0.00110 (0.00314) | -0.00073 (0.00548) | +0.00219 (0.00209) |
| Stage specialists | -0.01891 (0.01711) | +0.09723 (0.01479) | -0.04240 (0.03169) |
| Region specialists | -0.06404 (0.02070) | -0.01222 (0.01699) | -0.07257 (0.04519) |

The first two columns add to the total legacy-backward minus full-N nonlinear
single difference. The half-core cost is substantial in complementary and
region-specialist worlds. However, it does not explain all differences: stage
adaptation adds value in stage specialists and can lose value even relative to
the same-core learner elsewhere. Four datasets/world are a diagnostic screen,
not enough to characterize these effects precisely.

## Better conditional estimation does not guarantee a better policy

Both nuisance regressions below evaluate the **same frozen learned legacy
continuation policy**. Earlier-stage references simulate stochastic transitions
and retain biomarker noise in future decisions. The terminal reference is exact.
The reference is not the optimal-continuation oracle.

Entries are mean per-fit stage-0 RMSEs over two fresh histories and both initial
actions, averaged across four fits. These small profile panels are diagnostic,
not population calibration results.

| World | Conditional value RMSE, legacy / rich | Treatment-contrast RMSE, legacy / rich |
| --- | ---: | ---: |
| Shared | 0.259 / 0.301 | 0.219 / 0.117 |
| Stage-varying | 0.431 / 0.465 | 0.268 / 0.187 |
| Nonlinear | 1.427 / 0.306 | 1.494 / 0.137 |
| Complementary | 0.458 / 0.453 | 0.395 / 0.399 |
| Delayed | 0.178 / 0.331 | 0.108 / 0.133 |
| Near ties | 0.231 / 0.316 | 0.130 / 0.128 |
| Stage specialists | 0.997 / 0.248 | 0.425 / 0.155 |
| Region specialists | 0.873 / 0.672 | 0.605 / 0.673 |

The prediction of improved nonlinear continuation estimation held in the
nonlinear and stage-specialist worlds, but not consistently in the complementary
world. The end-to-end rich procedure nevertheless loses mean value against the
legacy procedure in the nonlinear and stage-specialist mechanism screens.
The fixed-suffix diagnostic and end-to-end comparison answer different questions:
the changed procedure learns a new suffix and new stage combinations. Improved
fixed-policy regression error alone therefore cannot justify deployment.

The nuisance change affects both augmentation and recursive propagation. This
experiment does not separately identify their effects, and it does not establish
which stage-selection error caused a given policy loss. The saved records support
further targeted diagnosis without interpreting prediction RMSE as policy value.

## Independent evaluation

Ten independent training datasets per world, each with N=1,000 and 3,000 separate
paired assessment patients. Differences are relative to this study's OOF-selected
single learner; parentheses are across-dataset MCSEs, including finite rollout
variation. The primary method is the regularized nested selector. The earlier
study used a different inner-CV recipe and is not a matched control here.

| World | Global vote, penalty 1 | Rich backward | Rotated rich backward | Nested selector, primary | Unpenalized selector |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shared | +0.0008 (0.0009) | -0.0068 (0.0048) | -0.0033 (0.0044) | +0.0002 (0.0001) | +0.0010 (0.0028) |
| Stage-varying | +0.0002 (0.0006) | -0.0459 (0.0204) | -0.0226 (0.0108) | -0.0049 (0.0042) | -0.0038 (0.0044) |
| Nonlinear | 0.0000 (0.0000) | -0.0091 (0.0073) | +0.0010 (0.0056) | +0.0003 (0.0026) | -0.0269 (0.0245) |
| Complementary | 0.0000 (0.0000) | -0.1062 (0.0418) | -0.0284 (0.0156) | 0.0000 (0.0000) | -0.0045 (0.0148) |
| Delayed | -0.0003 (0.0003) | -0.0040 (0.0040) | +0.0009 (0.0025) | -0.0012 (0.0012) | -0.0035 (0.0025) |
| Near ties | -0.0007 (0.0006) | -0.0027 (0.0038) | -0.0014 (0.0030) | -0.0020 (0.0012) | -0.0015 (0.0025) |
| Stage specialists | +0.0188 (0.0131) | +0.0830 (0.0207) | +0.1092 (0.0198) | +0.0502 (0.0232) | +0.0640 (0.0235) |
| Region specialists | 0.0000 (0.0000) | -0.1079 (0.0416) | -0.0566 (0.0211) | -0.0069 (0.0069) | -0.0067 (0.0069) |

### What worked

**Role rotation is a useful candidate improvement, not a universal solution.**
Its paired mean gain over the single rich backward fit is positive in every
world. The largest are +0.07777 (MCSE 0.03671) in complementary and +0.05137
(0.04361) in region specialists; these small-sample estimates remain uncertain.
In stage specialists, the paired rotation-minus-rich difference is +0.02621
(0.02296). Rotation reduces some large losses without adding simulator truth to
training, but it still loses against selected-single in five worlds on average.

**Stage adaptation retains a substantial scenario-specific signal.** Rotated
backward learning beats selected-single in all 10 stage-specialist datasets.
Mean policy values are 1.17778 for selected-single, 1.28695 for rotated backward,
1.22795 for the primary selector and 1.35944 for the rollout oracle. Rotation
closes approximately 60% of the baseline's mean oracle-value gap in this world.
The selected-single comparator is q_nonlinear in all ten fits. This does not
establish superiority over every fixed learner: the independent nested screen
does not separately report all seven full-N individual learner values.

**The primary selector avoids many unfavorable backward substitutions.** It
chooses selected-single in 54/80 fits, including all ten complementary fits and
nine region-specialist fits. It returns one action from the chosen complete
policy; retaining the single learner is an allowed outcome, not abstention.

### What remains unresolved

**The primary research claim remains unestablished.** The primary stage-specialist
gain is +0.05017 (MCSE 0.02321). Its descriptive, unadjusted t(9) 95% interval is
approximately [-0.00233, +0.10267], before accounting for multiple comparisons.
Ten datasets/world are not a powered confirmatory trial. Exact zero differences
in a finite screen do not establish population equivalence.

**Selection leaves useful performance unrealized.** The primary selector chooses
rotated backward only 3/10 times in stage specialists and retains selected-single
4/10 times. Rotated backward exceeds the primary selector by a paired +0.05900
(MCSE 0.02108) there. The primary wins in five, loses in one and ties in four
stage-specialist fits. These are observations about this screen, not permission
to hard-code a simulator-world-specific choice.

**Regularization has a real trade-off.** Removing the outer penalty increases the
stage-specialist mean gain to +0.06398, but the paired improvement over the primary
is only +0.01381 (MCSE 0.02115). In nonlinear scenarios it instead loses an
additional -0.02724 (0.02430). Simply removing the penalty is not a reliable fix.
The primary also loses in four near-tie fits and in one region-specialist fit;
the latter loss is -0.06895 despite choosing baseline in the other nine fits.

**Outer-score gains do not reliably survive full refitting.** In the exploratory
saved-audit analysis, mean selected outer-score gain minus independent full-refit
gain is +0.07367 in near ties, +0.03661 in stage-varying and +0.01923 in stage
specialists. This apparent gap mixes selection optimism, fitting at roughly
667 rather than 1,000 patients, fold-to-refit policy instability and finite
simulation error. It does not isolate any one cause. Outer scores are training
data for the selector, not an independent estimate of the selected full-refit
procedure's value.

The analysis also saves assessment-sample candidate maxima. Those use the
assessment outcomes to choose a winner and are optimistically selected; they
must not be reported as independently validated oracle-selection performance.

## Next priorities

1. **Diagnose selection error before expanding the model library.** On a new
   development seed block, save and independently roll out each outer-fold
   policy as well as its full-N refit. Compare its held-out DR score with the
   value of that exact frozen policy, then separately measure the value change
   caused by refitting. Prewrite predictions separating score noise, selection
   optimism and training-size/refit instability. Current data do not identify
   which mechanism dominates.
2. **Stabilize selection and reuse while preserving the current baseline.**
   Compare repeated outer splits and a small prespecified shrinkage/penalty menu
   using full-policy value. Test closer-to-full-N fitting sizes or deployment of
   a frozen fold-policy aggregate as separate procedures. Any aggregate is a
   new policy and needs its own honest value assessment; averaging component
   scores is not enough. Keep selected-single available and report harmful
   switches, not just average gains. Do not default to unpenalized selection.
3. **Run a targeted common-continuation ablation.** Hold a suffix and candidate
   proposals fixed to distinguish improvement in augmentation from improvement
   in propagation and stage selection. Use a larger independent history panel
   to check whether the stage-0 RMSE findings generalize. Evaluate both action
   contrasts and full-policy value. Do not assume more nonlinear terms alone
   will improve decisions.
4. **Specify the paper claim, then power a fresh confirmation.** Decide whether
   the primary claim is stage-adaptive gain with bounded losses elsewhere or
   broad superiority over selected-single. Specify an acceptable loss margin
   and the comparison family before a new confirmation. Include all seven fixed
   learners, selected-single, global voting and the chosen complete adaptive
   procedure on the same evaluation target. The present independent screen
   cannot confirm later changes it motivates. Clinical/oncology expansion is
   not the next evidentiary milestone.

The prespecified illustrative power calculation uses a 0.01-unit difference,
80% power and familywise 5% across eight worlds. Based on this primary selector's
paired SD, it suggests **689 independent training datasets** for stage specialists,
61 for region specialists and 23 for stage-varying. The 20-run floor in several
other worlds is not a robust sample-size guarantee. Complementary-world variance
is unresolved because all ten primary differences are zero. These are uncertain
simulation-replication requirements, not participant counts or a clinical MCID;
each training dataset still has N=1,000. Do not automatically extend this screen.

Before a larger study, profile and cache repeated deterministic fitting/design
work only where equality tests show unchanged policies and scores. The nested
procedure is expensive; computational changes also need a new frozen source and
equivalence checks rather than edits to this completed experiment.

## Integrity records

- Completed amended study root:
  `artifacts/terminal_mechanism_20261018/study_reference_precision_v2`.
- Preserved blocked initial store: `artifacts/terminal_mechanism_20261018/study`.
- Exact policy/audit preservation check:
  `study_reference_precision_v2/matched_repair.json`.
- Final verification: `artifacts/terminal_mechanism_20261018/final_verification.json`;
  264 phase-level checksum entries verified, with source/environment agreement.
- Post-run descriptive audit: `artifacts/terminal_mechanism_20261018/analysis.json`;
  all 80 independent patient-level audit hashes verified.
- Recovery record: `artifacts/terminal_mechanism_20261018/recovery_20261018.json`;
  original stale lock retained outside the study store.
- Independent summary SHA-256:
  `7b2af0c5bb81e11262d0a1f377f84e0d838f9dcc1a5ef208637d01c2e1c9c3a8`.
- Independent checksums-file SHA-256:
  `f6ad51f4f71e1e5c0feb202a3cf2c90c8650704a8eb83a38933e42ab44d181cf`.
- Full regression log SHA-256:
  `e8dd24ff7512cc27d5e615061f7381716ce0b73a6cbf1c598ec0968d019a5d02`.
- Reference amendment SHA-256:
  `512ae5406c995458c81c2da3067676c711b4594cbd965546a02d2809ef525211`.

These files are local research artifacts, not clinical validation evidence.
