# Stabilization development results

The [planned revision](SEQUENTIAL_STABILITY.md) is implemented and evaluated.
All **856 unit/regression tests passed** in 579.3 seconds, including 14 new tests
covering the interaction model, preserved dose/modifier effects, partial-pooling
support, bootstrap refitting, selection and protocol integrity.

[HTML report](../artifacts/sequential_stability_development.html) ·
[Complete JSON](../artifacts/sequential_stability_development.json) ·
[Recorded protocol](../artifacts/sequential_stability_development.protocol.json) ·
[Post-hoc overlap audit](../artifacts/sequential_stability_overlap_audit.json)

Protocol hash:
`38bb69fc22a48941de3671aa1f74e9dbb72d06947954aed2c497f1d3ebcdd2c1`.

The ablation completed **24 dataset replicates**: four scenarios × two sample
sizes × three replicates, evaluating three procedures on each. Replicates are
independent within each cell; seeds are paired across scenarios and procedures,
so these must not be pooled as 24 independent error-rate observations. Every
available initial fit requested 19 whole-patient bootstrap draws. This is a
small development diagnostic, not a locked coverage assessment.

## Accuracy at N=2,400

All three procedures produced initial point estimates for all three datasets
in each larger-sample cell. The table reports mean first-stage contrast RMSE
over those matched datasets and the fixed probes, in utility per remaining visit.

| Scenario | Previous 8/30-term procedure | Stabilized nuisances, 8/30 terms | Stabilized nuisances, 8/14/30 terms |
|---|---:|---:|---:|
| Baseline | 0.012462 | 0.012456 | 0.012456 |
| Nonlinear | 0.017063 | 0.017069 | 0.017069 |
| Delayed harm | 0.015564 | 0.015572 | 0.015572 |
| Recorded modifier | 0.045835 | 0.045869 | 0.043507 |

Stabilized terminal regressions had slightly lower terminal contrast RMSE in
all four N=2,400 cells: 0.021243→0.020957, 0.019698→0.019556,
0.021150→0.021047 and 0.016494→0.015849, respectively. These small changes in
three-dataset means do not establish an expected accuracy or variance improvement.
The nuisance-only ablation combines outcome pooling with assignment-model
regularization; it cannot separate their contributions.

The intermediate model was selected in the one supported modifier dataset.
Its held-out sequential loss was 0.005202, compared with 0.006391 for the lean
model and 0.005940 for the spline model. The old and nuisance-only procedures
selected their spline models there. In the other two modifier datasets all
candidates failed selection support; their lean labels are unsupported fallback
identifiers, not evidence that the lean model won cross-validation.

## Availability and coverage

Each count below has denominator **three datasets**. The support and availability
counts were identical across the three procedures. Usable inference requires
both policy/model-selection support and available bands.

| N=2,400 scenario | Model selection supported | Bands available | Usable inference | Family coverage: previous / stabilized pair / stabilized library |
|---|---:|---:|---:|---:|
| Baseline | 1/3 | 3/3 | 1/3 | 3/3 / 3/3 / 3/3 |
| Nonlinear | 0/3 | 3/3 | 0/3 | 2/3 / 2/3 / 2/3 |
| Delayed harm | 0/3 | 1/3 | 0/3 | 1/3 / 1/3 / 1/3 |
| Recorded modifier | 1/3 | 3/3 | 1/3 | 1/3 / 1/3 / 0/3 |

Coverage here uses the maximum-statistic bands and requires every one of the
14 prespecified contrasts to cover. The JSON also retains the Bonferroni-normal
results and each probe. Unavailable bands count as coverage failures.

**The intermediate model's lower average error did not improve coverage.** In
the supported modifier dataset, its bands missed at the high-activity and
low-activity first-stage probes; the old and stabilized spline fits covered
the full family. Terminal probes covered for all three procedures in that
dataset. This is direct evidence that better global sequential prediction loss
does not guarantee adequate conditional contrast inference.

There were no false research recommendations in the tested families, but most
decisions were reviews and this run was small. Zero observed errors cannot
establish calibration or compensate for failed coverage.

At **N=600**, model selection and bands were unavailable in every cell for all
three procedures. None had usable inference. Only one delayed-harm and one
modifier dataset had matched initial point fits across all three procedures;
baseline and nonlinear cells had none. Accuracy summaries from these incomplete
cells cannot be interpreted as general improvements. Their unavailability
remains in all operational denominators.

## Post-hoc overlap diagnosis

After the prespecified comparison, the baseline N=2,400 first-stage assignment
fits were reconstructed using the recorded splits. This exploratory audit used
simulator probabilities **only to diagnose errors**, after fitting and decisions;
they never entered model selection, shrinkage or inference.

| Replicate / fold | Flagged action-history pairs | Estimated probabilities | True simulated probabilities |
|---|---:|---:|---:|
| 0 / 2 | 1 | 4.951% | 12.378% |
| 1 / 0 | 1 | 4.895% | 8.812% |
| 1 / 1 | 3 | 3.217%–4.823% | 10.990%–12.907% |

All five pairs were incorrectly screened below the 5% floor in this diagnostic.
The global all-rows rule then made the corresponding selection folds unavailable,
causing two baseline datasets to fail selection. This demonstrates estimation
error in these cases, not true assignment probabilities below 5%. It does not
justify automatically clearing similar patients in real data, where the true
probabilities are unknown. Later-stage and rare-dose failures need their own
assessment.

## Decision and next priority

Keep the stabilized procedures experimental. They retain dose distinctions and
add a useful intermediate representation, but **usable inference did not
increase**, and the interaction candidate worsened family coverage in the
supported modifier example. Clinical authorization remains disabled.

1. **Evaluate propensity estimation directly.** Compare prespecified
   regularization levels and assignment specifications using independent
   development folds and proper probability scores. Audit both false support
   clearance and false rejection, including rare doses. Preserve raw overlap
   probabilities and keep simulator truth confined to diagnostics.
2. **Add conditional adequacy checks for first-stage contrasts.** Examine
   prespecified profile neighborhoods and cross-fitted sequential residuals,
   alongside global selection loss. Consider whether the current candidate
   family can represent policy-switching boundaries. More bootstrap draws
   alone will not correct conditional model bias.
3. **Freeze any further change before confirmation.** Use another fresh seed
   schedule and adequate per-dose sample sizes for all seven stress scenarios.
   Reconsider an eligible target population prospectively if necessary; do not
   discard failed cells or narrow the estimand after observing results. A large
   locked assessment is premature until these development problems are resolved.
