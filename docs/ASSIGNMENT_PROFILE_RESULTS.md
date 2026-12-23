# Assignment calibration and profile-check development results

The [planned procedure](ASSIGNMENT_PROFILE_CHECKS.md) is implemented and its
fresh-seed paired study completed. This is synthetic development evidence,
not clinical validation or a successful coverage assessment.

[HTML report](../artifacts/assignment_profile_development.html) ·
[Complete JSON](../artifacts/assignment_profile_development.json) ·
[Recorded protocol](../artifacts/assignment_profile_development.protocol.json)

Protocol hash:
`01632d022e92f11ab25689b332436d90dca585e3bb9d55a3d911e2bec1ed7cb1`.

Three scenarios each used three paired datasets, N=2,400, and 19 patient
bootstrap draws per available initial fit. Replications are independent within
each scenario; common seeds pair scenarios and procedures. Do not pool nine
datasets as nine independent error-rate experiments. All failures remain in
the operational denominators. The fixed-assignment reference is harmonized to
the new assignment basis and data partitions, not the exact historical run.

## Main findings

Each entry below has denominator three datasets. Coverage uses the maximum
bootstrap-statistic bands over all 14 prespecified contrasts. Usability here is
policy/model-selection support plus available bands, **before** the extra
profile guard—not authorization to recommend.

| Scenario | Usable: fixed → selected assignment | Family coverage: fixed → selected | First-stage contrast RMSE: fixed → selected |
|---|---:|---:|---:|
| Baseline | 2/3 → 3/3 | 2/3 → 2/3 | 0.013295 → 0.013507 |
| Rare high dose | 0/3 → 0/3 | 0/3 → 0/3 | Unavailable: no paired point fits |
| Recorded modifier | 2/3 → 3/3 | 0/3 → 0/3 | 0.045097 → 0.045277 |

Baseline and modifier RMSE use all three matched point fits. The selection
change improved availability in these small cells but did not improve their
contrast accuracy or family coverage. No general improvement can be inferred
from three replications. The modifier procedure selected the 14-term interaction
model in all three datasets; missed first-stage contrasts at high/low activity
had estimated-minus-true errors of approximately 0.054–0.079 utility per visit.
Terminal modifier probes covered in all three datasets. The first-stage problem
therefore remains unresolved despite improved selection support.

## Assignment probability diagnostics

Mean log losses on the untouched final evaluation patients:

| Scenario | First stage: fixed → selected | Terminal stage: fixed → selected |
|---|---:|---:|
| Baseline | 0.932245 → 0.936191 | 0.992854 → 0.977585 |
| Rare high dose | 0.713213 → 0.705789 | 0.710885 → 0.712545 |
| Recorded modifier | 0.932245 → 0.936191 | 0.988928 → 0.975230 |

Nested development scores favored selection in both stages for all baseline
and modifier datasets. Final-test first-stage scores nevertheless worsened
slightly in those scenarios. This demonstrates why development diagnostics and
untouched evaluation are both needed; neither should be relabeled proof of
conditional calibration. Two of the three rare-dose datasets had at least one
failed nested assignment-assessment fold, which was retained and caused the
assignment-selection support flag to fail.

The rare-dose final tests contained 521 genuinely low-probability feasible
action/history pairs per stage across the three datasets:

| Raw support-screen error | Fixed assignment | Selected assignment |
|---|---:|---:|
| First-stage false clearance | 40/521 (7.68%) | 40/521 (7.68%) |
| Terminal false clearance | 18/521 (3.45%) | 19/521 (3.65%) |

These pairs are correlated, so percentages are descriptive, not independent
binomial error estimates. No false rejection occurred among the final-test
truly supported pairs in this run. That does not mean there were no selection-
fold false rejections: the final-test audit assesses a different fitted model
and different patients. The earlier diagnosed selection-fold issue and this
final-test metric must not be conflated.

The rare-dose initial continuation fits failed because the first attempted
terminal nuisance training folds had only 3–4 independent high-dose patients,
below the fixed minimum of nine. Thus erroneous assignment-screen clearance
did not bypass the separate count/support gates. Probability scaling is not a
substitute for collecting observations of a genuinely rare dose.

## Independent profile audits and decisions

Every first-stage profile check was `unsupported`: 9 checks per scenario per
procedure. In baseline and modifier data, the 240-person audit partition left
only 4–18 patients in each prespecified profile neighborhood, often 0–3 in a
particular dose. Some doses with five observations still had weighted ESS below
five. For rare-dose datasets no sequential model was available to audit.

Consequently **no first-stage research recommendation passed the new guard**.
There were no data-supported profile equivalence conclusions or bias detections;
insufficient support is not evidence of either correctness or detected bias.

| Scenario | Fixed: recommendations before → after guard | Selected: before → after guard |
|---|---:|---:|
| Baseline | 4 → 2 | 6 → 3 |
| Rare high dose | 0 → 0 | 0 → 0 |
| Recorded modifier | 8 → 4 | 12 → 6 |

Counts pool the six correlated probe decisions per dataset and are descriptive.
All surviving recommendations are terminal-stage **research** decisions, not
clinical authorizations. Neither procedure made an observed false research
recommendation in these small cells; that does not establish safety or valid
coverage, particularly when most decisions are withheld.

## Verification

The 18 new targeted tests passed, covering assignment-only fitting, nested
patient separation, structural zeros, retained fold failures, false clearance
and rejection diagnostics, frozen bootstrap specifications, independent audit
patients, all-comparator equivalence checks, low-precision abstention, and
first-stage-only gating. The 14 existing stabilization tests also passed.
The full regression suite subsequently passed: **874 tests in 430.0 seconds**.

Protocol/source hashes, identical paired frozen policies, exhaustive disjoint
patient partitions, nested-fold separation, and disabled clinical gates were
checked against generated artifacts. The HTML table structure was checked
programmatically; browser preview was blocked by the local-file URL policy,
so no visual-render verification is claimed.

## Recommended next move

1. **Size an independent profile-audit cohort prospectively.** Within each
   prespecified dose-frequency scenario, freeze its trained policy/nuisance
   models and vary the independent audit size, reporting
   per-dose count, ESS, equivalence precision, and false-pass rates under known
   local misspecification. Do not widen neighborhoods or lower thresholds after
   seeing these failures. Five observations is only a minimum support rule,
   not a precision calculation. A 10% audit allocation was plainly insufficient
   here.
2. **Address first-stage contrast approximation, not just assignment scores.**
   Add candidates able to represent continuation-policy switching boundaries
   and compare contrast-focused, profile-aware losses within development data.
   Keep the audit partition outside selection. First-stage modifier coverage
   remained 0/3; more bootstrap draws will not resolve systematic bias.
3. **Keep calibrated assignment experimental and strengthen overlap assessment.**
   Evaluate uncertainty-aware support checks against genuinely rare doses,
   preserving false-clearance and false-rejection endpoints. Do not treat
   larger ridge penalties or softer probabilities as evidence of positivity.
   Prespecify an unpenalized dose-intercept alternative: the current scalar
   ridge also shrinks assignment intercepts, so rare-dose base rates deserve
   explicit protection and measurement rather than assumed improvement.
   Only after these development issues are resolved should a new, all-scenario,
   adequately replicated locked protocol be frozen.

The dose-serving clinical gate remains disabled. No real cohort, external
validation, or clinical readiness evidence was introduced by this revision.
