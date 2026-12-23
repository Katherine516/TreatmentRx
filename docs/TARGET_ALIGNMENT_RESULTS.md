# Stage Specific Target Alignment Results

The priority diagnostic is implemented and two development studies are complete.
The main finding is persistent nonterminal target mismatch, not a useful gain
from adjusting ensemble weights. Neither study validates a treatment policy.
Clinical gates, benefit thresholds, and multiplicity settings remain unchanged.

## Implementation completed

- Preserved the pre-change source, tests, documentation, examples, and existing
  user edits in the archive identified by the [baseline manifest](PRIORITY_BASELINE_20261003.json).
- Added a feedback-only diagnostic comparing Q-only, dWOLS-only, equal weights,
  and learned weights through the real six-layer RA workflow.
- Added independent-refit fixed-profile bias, sampling-SD, SE, width, and
  coverage diagnostics, plus a conditional frozen-continuation comparator.
- Separated immediate, retained mean-path, and complete-followup mean-path
  references rather than treating them as interchangeable truth.
- Corrected standalone dWOLS intervals to respect arbitrary alpha values.
  Previously an unrecognized alpha, including 0.05/15, used the 95% critical
  value. The serving ensemble already recomputed its critical value separately;
  this defect does not explain the ensemble's reported undercoverage.
- Prepared an [oncology reviewer decision sheet](ONCOLOGY_REVIEW_DECISION_SHEET.md)
  and source-inventory template, with an initial metadata-only resource check,
  without claiming approvals or acquiring patient data.

## Study design and accounting

Each study used 20 independently generated training cohorts and 20 fresh
assessment patients per fit. Total cohort sizes were 400 and 800, with the
existing 70% training and 30% selection/calibration split: 280/120 and 560/240.
Each assessment patient was evaluated under four paired weight interventions.
Across both studies there were 40 fits, 800 distinct generated assessment
patients, and 3,200 patient-variant assessments. All completed; there were no
fit or patient-variant failures.

Within each study, six fixed profiles at three model stages and all 15 unordered
pairs were evaluated under five variants. These are correlated probes, not
additional independent patients. A fifth variant froze continuation using a
separately trained anchor of the corresponding training size. Anchor uncertainty
was not integrated over multiple anchor cohorts.

Protocols and source hashes were written before worker execution. Training
seeds began at 202612000 and 202612200, respectively, stepping by two; the next
integer was the assessment seed. Anchor seed 202611900 was separate. These runs
are exploratory development evidence, not preregistered confirmation. Different
size studies used different training and assessment draws; their differences
are not paired estimates of a sample-size effect.

## Actual serving workflow

The table reports all-pair coverage against the legacy retained mean-path
reference, not exact stochastic optimal value. Entries are means of per-fit
rates; parenthesized values are fit-level Monte Carlo SE in percentage points.
All 20 fits contributed to each stage row, but the patient mix differs by size.

| Weight variant | Cohort 400 overall | Cohort 800 overall |
| --- | ---: | ---: |
| Q-only | 69.50% | 66.00% |
| dWOLS-only | 68.00% | 65.00% |
| Equal weights | 79.25% | 71.75% |
| Learned weights | 79.50% (2.61) | 71.50% (2.21) |

| Learned-weight stage | Cohort 400 | Cohort 800 |
| --- | ---: | ---: |
| Earlier served stage index 1 | 34.63% (5.34), 91 patients | 12.38% (3.77), 81 patients |
| Terminal stage index 2 | 94.21% (1.84), 309 patients | 85.85% (2.10), 319 patients |

Equal and learned weights produced identical recommendation/status decisions
for every paired assessment patient in both studies. Slight coverage differences
remain because interval endpoints change with weights. Learned-weight research
recommendations were 68/400 and 95/400, with one below-minimum-benefit claim
against the retained reference in each study. These few events cannot establish
an acceptably low error rate. No variant produced a safety-infeasible
recommendation or passed a clinical validation gate.

The new overall rates must not replace the prior 74% diagnostic as if the source
code improved: the training seeds, patient draws, and study sizes differ. The
earlier experiment remains preserved development evidence.

## Separating bias from sampling variation

The following are descriptive root-mean-square summaries across the 90 fixed
profile/pair combinations at stage index 1. Bias is measured against the
retained mean-path reference. Empirical SD is first computed across independent
fits at each fixed profile/pair; it is not the spread of errors across different
patients. RMS aggregation must not be interpreted as an independent-sample test.

| Variant | Bias RMS at 400 | Bias RMS at 800 | Sampling SD RMS at 400 | Sampling SD RMS at 800 |
| --- | ---: | ---: | ---: | ---: |
| Q-only | 0.0249 | 0.0242 | 0.0189 | 0.0121 |
| dWOLS-only | 0.0443 | 0.0441 | 0.0148 | 0.0097 |
| Learned weights | 0.0203 | 0.0195 | 0.0143 | 0.0092 |
| Q with frozen continuation | 0.0257 | 0.0232 | 0.0183 | 0.0119 |

Sampling variation decreased, but bias against this reference barely changed.
This is consistent with a persistent target/model problem, not a sufficient
reason to collect more patients or enlarge the audit. The frozen-continuation
comparison did not remove it; changing both the target and conditioning means
this cannot quantify the causal share attributable to continuation estimation.

dWOLS fixed-profile bias RMS against its immediate-blip reference was much
smaller, 0.0038 and 0.0037. At the same nonterminal stage, Q-only bias RMS against
the complete-followup reference was 0.0133 and 0.0138, versus 0.0249 and 0.0242
against the retained reference. These findings support investigating estimand
alignment. They do not authorize choosing the most favorable reference after
seeing the results.

The fitted boundary split also does not establish that all failures originate
near treatment switches. Stage-1 retained-reference coverage for learned weights
was 37.98% near versus 31.37% clear at cohort 400, and 10.63% near versus 23.96%
clear at cohort 800. Subgroups are small, have different numbers of contributing
fits, and use model-dependent mean-transition classifications. No causal or
confirmatory subgroup conclusion follows.

## Verification and interpretation limits

All 12 new targeted tests passed. A separate identity check confirmed that the
learned-weight variant exactly reproduced the existing production evaluator's
statuses, recommendations, and interval endpoints on 20 paired patients.
Both report protocols matched their saved protocol files, and all recorded
source hashes matched the evaluated source. The professor email's checksum
also matched the pre-change archive.

Full regression verification passed all 961 tests in 627.923 seconds, including
the 12 new tests, as recorded in
[the implementation test log](../artifacts/priority_implementation_tests.log).
The final whitespace check and local documentation-link checks also passed.
Statistical shortcomings cannot be repaired by passing these software tests.

The reference evaluator remains approximate. It uses conditional-mean paths,
not integrated stochastic continuation; the immediate latent blip also differs
from clipped observed response at extreme states. A complete-followup target
and utility earned only while retained in care are different scientific targets.
No implemented comparator resolves that choice, future safety-constrained
optimization, or uncertainty from a newly selected continuation policy.

## Next dependency in priority order

1. Approve the continuation and dropout target, including whether dropout is
   missing follow-up or termination of the utility process. Record the choice
   with the clinical/statistical endpoint decisions, not by choosing the best
   coverage table.
2. Implement and independently verify a stochastic reference evaluator for that
   target, including numerical integration uncertainty and outcome clipping.
   Distinguish fixed-policy evaluation from optimization over future policies.
3. Under a separate research configuration, compare target-compatible sequential
   models. Do not average the immediate dWOLS blip into a nonterminal sequential
   contrast. Preserve this diagnostic as the comparator; do not silently replace
   serving behavior or claim that Q-only already solves inference.
4. Address propagated nuisance/continuation uncertainty and honest selection,
   calibration, and testing. Compare the bounded residual/shrinkage library in
   the separate dose workflow only under its own declared target.
5. Freeze the chosen procedure and size independent confirmation. Oncology
   model implementation still depends on the reviewer decisions and approved
   cohort feasibility described in the companion sheet.

## Reproducible artifacts

- [Diagnostic design and commands](TARGET_ALIGNMENT_DIAGNOSTIC.md)
- [Cohort 400 complete results](../artifacts/target_alignment_n400.json)
- [Cohort 400 frozen protocol](../artifacts/target_alignment_n400.protocol.json)
- [Cohort 800 complete results](../artifacts/target_alignment_n800.json)
- [Cohort 800 frozen protocol](../artifacts/target_alignment_n800.protocol.json)

Result SHA256 values are
`66c0a897928683a797024672fed497a6db90125a0e4c5b4033701f3d32e05e77`
for cohort 400 and
`c0606bfba58993974fb8f5c0f91127eef41c675bb3454a0880341471fe932dcf`
for cohort 800. Results are local generated artifacts and are not committed by
this implementation.
