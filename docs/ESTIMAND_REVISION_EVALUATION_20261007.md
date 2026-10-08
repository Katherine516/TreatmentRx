# TreatmentRx: Estimand Revision and Detailed Evaluation

Date: 2026-10-07. Status: research only; no clinical release.

## Executive conclusion

The intermediate-stage Q/dWOLS mixing defect is now contained in the actual RA
workflow, not merely described in documentation. Estimator-owned scientific
targets are checked before combination, incompatible immediate dWOLS estimates
are excluded from sequential scores and their intervals, and missing selected
member intervals cannot silently disappear through renormalization.

A separate exact two-stage laboratory now supplies independently checked
references, target-compatible observed-data estimators, patient-level selection
and bootstrap refitting, and explicit abstention/fallback evaluation. Its locked
independent benchmark completed 300 datasets. These results are encouraging in
supported finite worlds, but they do NOT validate the old RA service or establish
general calibrated DTR inference. The fresh RA diagnostic still exposes major
intermediate-stage deficiencies.

The final regression suite passed **1,055 tests in 607.154 seconds**. Passing
software tests and integrity checks is distinct from statistical validation.

## 1. Implemented changes

| Recommendation | Implemented behavior | Remaining boundary |
| --- | --- | --- |
| Resolve estimand mismatch | Adapter-owned `ScoreTarget` checks outcome, stage horizon, information, actions, continuation, scale, population and observation strategy; Q continuation binds fitted coefficients | Declarations require implementation tests; compatibility is not unbiasedness |
| Exclude incompatible scores | Intermediate RA stages use Q only; the dWOLS exclusion is audited; terminal members must match before combination | Q-only nonterminal intervals remain unvalidated; dWOLS terminal pooling assumptions still need assessment |
| Match point and interval membership | Excluded members do not enter contrasts or joint-bootstrap loadings; an unavailable selected member causes no interval rather than renormalization | Selection and continuation uncertainty in legacy inference remain incomplete |
| Verify reference calculations | Rational full-path enumeration, separate Bellman recursion, literal action-value tests, clamping/death/loss checks | This validates the new finite world, not legacy RA/survival references |
| Compare common-target estimators | Tabular g-computation, sequential IPW, and held-out selection of one candidate under the same frozen continuation | These are reference baselines, not clinical or existing-model replacements |
| Independent evaluation | Frozen protocol/source hashes, disjoint training/selection patients, fresh outer datasets, full patient-bootstrap refitting and explicit failures | Precision-limited simulation, not external clinical confirmation |
| Account for abstention | Per-history/stage recommendation errors and reasons; known fixed-fallback full-system value | Clinician-led fallback requires actual clinician actions and outcomes |
| Correct terminology | Canonical `PolicyScoreEnsemble`; softmax weights explicitly heuristic | Old class/import and serialized weight keys retained only for compatibility |
| Real-data feasibility | English protocol with data requirements, identification checks, partitioning and named reviewer roles | Human review and lawful cohort access remain pending |

The legacy approximate references were not silently replaced. Their limitations
are now explicit in code and the decision audit: mean transitions and
noise-free clamping are not stochastic integration; unrestricted survival-line
means excluding death/horizon are not exact OS, PFS or RMST values. An
arm-invariant death hazard is not an arm-invariant additive utility penalty.

## 2. Reference and numerical verification

The exact laboratory was checked in stages: deterministic transitions;
stochastic transitions with clamped terminal outcomes; absorbing death; then
observation loss. Each action value agrees exactly, using rational arithmetic,
between enumeration and Bellman recursion. Independent literal tests check
every terminal action and both baseline actions in both histories in the
stochastic world. For example, clamping noisy terminal rewards before averaging
gives 0.85 rather than the noise-free value 0.9.

A numerical issue was found and repaired: `0.3 - 0.2` is slightly below the
exact rational 0.1 in binary floating point. With zero bootstrap variance, a
zero-width interval could otherwise report artificial noncoverage. Intervals
now receive a prespecified outward envelope of 16 unit-scale ulps, approximately
3.6e-15 per side here. A regression test limits its total width below 1e-13 and
confirms that it cannot conceal a 1e-9 error. Statistical alpha, support floors
and benefit margins were not changed.

The initial run was interrupted, and its protocol/progress preserved as
development evidence. The corrected study used disjoint seed block 205610071.
No model or threshold was changed after inspecting the completed revised
benchmark. Its seeds are now consumed evidence, not reusable confirmation data
after further tuning.

## 3. Locked independent finite-world benchmark

See [the full protocol](EXACT_TARGET_VALIDATION_PROTOCOL.md). Each of five worlds
used 60 independent datasets, with 1,000 training and 400 selection patients
per dataset. There were 99 requested bootstrap resamples per dataset, refitting
nuisances, outcome candidates and selection. The continuation and fallback
were externally fixed, so their learning uncertainty is not included.

There are **300 independent datasets and 900 paired method records**, not 900
independent experiments. There were 29,700 distinct requested bootstrap
resamples. Each method's six-contrast family includes two baseline histories
and four terminal histories. The same finite-population target is evaluated
exactly; references never enter model fitting or selection.

### Availability and simultaneous coverage

Entries show whole families covered out of 60 planned datasets. Available
intervals numbered 60 in every supported method/world and zero in weak support.

| World | g-computation | Sequential IPW | Selected procedure | Selected family-coverage 95% Wilson interval |
| --- | ---: | ---: | ---: | --- |
| Deterministic | 60/60 | 60/60 | 60/60 | 94.0%–100.0% |
| Stochastic/clamped | 57/60 | 58/60 | 58/60 | 88.6%–99.1% |
| Death and observation loss | 57/60 | 56/60 | 57/60 | 86.3%–98.3% |
| Near tie | 58/60 | 57/60 | 57/60 | 86.3%–98.3% |
| Weak support | 0/60 available | 0/60 available | 0/60 available | Conditional coverage undefined |

For supported worlds, operational and conditional coverage coincide because
all fits/resamples completed. Weak-support operational coverage is recorded as
zero, while conditional coverage is null: no interval is not a failed claim of
zero uncertainty and not evidence of zero benefit.

The observed supported-world rates are compatible with approximately nominal
coverage, but 60 datasets cannot establish precise 95% calibration. Their
Monte Carlo intervals are wide and pointwise across the declared scenarios,
not a simultaneous certificate after method comparison. The deterministic case
is principally an arithmetic check, not evidence of general inferential quality.

The fixed baseline-A complete-policy value is a separate pointwise endpoint.
For the selected method its operational interval coverage was 60/60, 60/60,
57/60 and 58/60 in the four supported worlds, respectively. It is not included
in the six-contrast family and must not be advertised as joint coverage with it.

### Support failures are retained

All 60 original weak-support fits were refused; no point fit falsely accepted
the true baseline probability 0.02 under this lab's 0.05 rule. Of the 5,940
requested bootstrap resamples in this world, 5,926 failed: 5,340 for a raw
assignment probability below the floor and 586 for insufficient action counts.
Fourteen resamples happened to pass; they were NOT salvaged into an interval.
No supported-world bootstrap failed.

This confirms refusal in the tested weak-support scenario, not universal
support-screen accuracy. Probabilities just above/below the floor, beneficial
rare actions, continuous histories and assignment misspecification need
separate prespecified scenarios. A positive probability below 0.05 is not a
structural zero. This lab's floor is distinct from the three-stage benefit
study's 0.025 baseline rule.

### Bias, selection and abstention

The selected method's baseline contrast RMSE by the two history groups was:

| World | History 0 RMSE | History 1 RMSE | Baseline recommendations / 120 profile assessments |
| --- | ---: | ---: | ---: |
| Deterministic | Numerically zero | Numerically zero | 120/120 |
| Stochastic/clamped | 0.03649 | 0.03591 | 30/120 |
| Death and loss | 0.05936 | 0.06254 | 3/120 |
| Near tie | 0.03915 | 0.04195 | 1/120 |
| Weak support | Unavailable | Unavailable | 0/120 |

These profile assessments are paired within 60 datasets, not 120 independent
replications. In the stochastic world, history-specific recommendation counts
were 24/60 and 6/60; average contrast-band widths were 0.2228 and 0.2378.
The disparity is a measured difference between synthetic histories, not a
demographic fairness conclusion. In the death/loss world, observed baseline
biases were +0.01842 and +0.01464; these are finite-replicate summaries, not
proof of persistent asymptotic bias.

No method made a false research benefit claim in any tested world. With zero
dataset-level events in 60 datasets, however, the two-sided 95% Wilson upper
bound is still approximately **6.02% per world/method**. Pooling methods,
correlated profiles or scenarios would not justify a low-risk clinical claim.

Selection was not automatically better. In the stochastic world, fixed
g-computation had baseline RMSE 0.02291/0.02338 versus 0.03649/0.03591 for the
selected procedure. Selection chose IPW in 22/60 datasets despite the stronger
fixed g-computation benchmark in this correctly specified finite world.
Bootstrap selection uncertainty also contributes to the selected bands.
This motivates a new, prespecified study of selection-risk precision and
parsimony, including misspecification; it does NOT authorize promoting the
most favorable method after observing this locked result.

### Complete-system value with a known fallback

The laboratory implements A after baseline abstention, followed by the same
frozen continuation. Its implemented baseline actions are recorded. In the
stochastic world:

| Procedure | Baseline recommendations | Mean gain over fixed fallback | Mean regret against best current action with same continuation |
| --- | ---: | ---: | ---: |
| g-computation | 96/120 | 0.09208 | 0.02042 |
| Sequential IPW | 14/120 | 0.01333 | 0.09917 |
| Selected | 30/120 | 0.03000 | 0.08250 |

These are fictional total-utility units. They show why few false recommendations
and acceptable coverage do not automatically imply useful decisions: abstention
can leave considerable attainable benefit unrealized. No clinical effect size
or sample-size recommendation follows.

In the death/loss, near-tie and weak-support worlds, fixed fallback A already
has the best baseline value under the declared continuation. Zero full-system
regret there is therefore NOT evidence that the agent solved a difficult
decision problem. A future weak-support world should include a genuinely
beneficial rare action to measure the cost of declining it.

## 4. Fresh assessment of the actual RA service

The final-source diagnostic used 20 isolated fits with 400 generated training
cohort trajectories each and 40 fresh assessment patients per fit. All 800
patient assessments completed without fit or patient errors. The original
70/30 fitting versus selection/calibration reuse remains in this legacy branch;
this new assessment does not retroactively create an untouched training-era
final test or validate prior tuning.

| Metric | Fresh result |
| --- | ---: |
| Research recommendations | 116/800 (14.5%) |
| Equipoise/abstention | 684/800 (85.5%) |
| All-pair containment against approximate reference | 74.0%; fit-level MCSE 3.07 percentage points |
| Earlier served stage, index 1 | 47/169 (27.8%) |
| Terminal stage, index 2 | 545/631 (86.4%) |
| Below-margin recommendation against approximate reference | 1/116 recommendations |
| Safety-infeasible recommendations | 0 |
| Clinical gate passed | No |

Every earlier-stage assessment used Q alone. Terminal assessments used Q and
dWOLS. There were no stage-index-0 cases in this clinical-style assessment,
which is an explicit coverage gap, not evidence about the unobserved stage.
Stage-specific percentages pool patients within fits and are descriptive.

The one below-margin claim occurred at the terminal stage: the approximate
reference minimum gain was 0.0094 against the 0.02 rule. Its occurrence shows
that the concern is not confined to intermediate stages. Because the reference
is approximate, neither this count nor the containment percentages are exact
clinical error/coverage estimates. They are warning diagnostics. The overall
74% happens to match an older result; different datasets and changed serving
membership make this coincidence unsuitable as a paired improvement claim.

## 5. Layer-by-layer evaluation

| Layer | Fresh evidence | Remaining requirement |
| --- | --- | --- |
| Data/state construction | 40/40 fixture records ingested; exact stage/interval reconstruction; corruption and feature-readability checks passed | Real timestamp semantics, actual exposure deviations, adherence variation, complex missingness and measured confounders. The fixture had zero prescribed/realized deviations and one adherence value |
| Estimation | Actual intermediate mixing blocked; member target and continuation identity exported; finite-world baselines independently evaluated | Actual nonterminal model bias, feasible continuation, selection uncertainty and robust reference integration. ECE 0.011 is outcome calibration, not contrast coverage |
| Decision/uncertainty | Fixed audit: 10/120 research recommendations and 110 equipoise; fresh refits: 116/800 recommendations; no selected-member interval silently dropped | Legacy undercoverage remains. More recommendation is not the acceptance criterion; all-stage conditional error and availability need validation |
| Safety | 20 labeled scenarios, 12 expected removals, no observed rule violations; no infeasible recommendation in the 800-patient diagnostic | Clinical curation, approved units/doses/freshness, broader fault injection and real adverse-event ascertainment. Only one natural fixture removed the leading arm |
| Explanation/communication | 30/30 attributions matched the source within rounding; memory altered narrative but not scores/recommendation; no leak in 31 tested cards | Evidence/version management and stronger privacy evaluation. Most tested cards had no episodic text; this is not a privacy certificate |
| Feedback/governance | 60-patient audit kept 60 observational and full-system records, only 4 recommendation OPE records; no abstention top score leaked as an action | Durable actual-action/outcome logging, clinician-fallback identification, external validation; silent mode and no automatic retraining remain appropriate |

The feedback gate still reports sequential IPW ESS approximately 15, below the
existing research threshold 30; only three holdout trajectories follow the
evaluated regime to the end. It also reports no independent final-test
partition and no live data. Component-model OPE values are not the measured
value of the stage-dependent ensemble or of a clinician-agent system.

The dose workflow separately passed all eight scenario checks, eleven invalid
input rejections and artifact round-trip equality. Its research gate remained
closed. This is integration/safety evidence, not new dose-effect calibration.

## 6. Prioritized next work

1. **Bridge the actual estimators to independently qualified references.**
   Test the actual outcome/continuation implementations under controlled
   compatible targets, covering every stage including index 0. For the
   three-stage benefit branch, independently verify its stochastic evaluator,
   death/horizon and loss handling. Do not equate finite-lab success with
   validation of legacy Q, dWOLS or survival references.
2. **Study selection precision and remaining continuation error.** Preserve
   fixed g-computation/lean candidates as comparators. Prespecify contrasts,
   switching boundaries, misspecification and selection-risk uncertainty;
   evaluate whether a simpler or precision-aware selection rule helps without
   looking at the new final audit. Do not force a winner from this benchmark.
3. **Revisit support and inference availability prospectively.** Include
   probabilities just above/below each branch's declared floor, beneficial
   rare actions, later-stage support, alternative loss mechanisms and omitted
   effect modifiers. Preserve failed attempts. Any target-population restriction
   or alternative inference procedure requires its own protocol and study.
4. **Run a properly sized independent full-procedure study after choices are
   frozen.** Size for Monte Carlo precision, bias/width, false benefit claims,
   availability, and full-system utility, not just nominal coverage or total N.
   Frozen-policy inference and relearned-policy inference are different targets.
5. **Obtain human review of the real-data feasibility protocol before clinical
   expansion.** The professor, specialist, custodian and privacy/ethics team
   must resolve the question and obtainable data. No actual approval is claimed.

Communication profiles remain presentation-only. Population demographic
calibration cannot establish treatment-effect realism or make a selected
imaging/genomics cohort representative at a treatment decision. No new disease
workflow, clinical rule, patient data acquisition or external message was enabled.

## 7. Evidence and reproducibility

- [Frozen exact-target protocol](EXACT_TARGET_VALIDATION_PROTOCOL.md)
- [Exact benchmark results](../artifacts/exact_target_independent_v2_20261007.json)
- [Machine protocol and source hashes](../artifacts/exact_target_independent_v2_20261007.protocol.json)
- [Final-source RA diagnostic](../artifacts/estimand_revision_20261007.GRAzKs/final_ra/ra_diagnostic.json)
- [Final workflow/layer audit](../artifacts/estimand_revision_20261007.GRAzKs/workflow_audit_final.json)
- [Read-only evidence validator](../scripts/validate_exact_target_evidence.py)
- [Real-data feasibility protocol, review pending](REAL_DATA_FEASIBILITY_PROTOCOL.md)
- [Interrupted-run explanation](../artifacts/estimand_revision_20261007.GRAzKs/INTERRUPTED_RUN.md)

Exact benchmark SHA256:
`89e0e0d66f164e0f06ad46a28ddf0d5994e270629c9e614a00b6dba14be0cd73`.
Protocol SHA256:
`c6a1b9ca2d117346b2e35b3bf2f48d9a849b38e8243d2383fb14bf2728de92ae`.

The validator passed 300 unique datasets, 900 method records, source/target/
protocol identity, exact references, failure denominators, decisions and
fixed-fallback arithmetic. All final RA source hashes also matched. These are
integrity checks, not clinical or statistical certification.

An initial regression run caught a stale documented test count and an active
source-change guard while the numerical repair was being made. Neither test
was weakened. The count was corrected, source was frozen, and the final full
suite passed all 1,055 tests. Whitespace and local documentation-link checks
passed. No original project file was removed; pre-change source/tests/docs are
preserved in `artifacts/estimand_revision_20261007.GRAzKs/before.tar.gz`.
Previous professor emails and existing numerical studies were not changed.

Artifacts are ignored by Git. Preserve their explicit directory and protocol
files when transferring the project; a Git-only copy is not the complete
evaluation record.
