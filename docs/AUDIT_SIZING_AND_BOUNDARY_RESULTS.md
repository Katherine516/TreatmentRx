# Audit sizing and continuation-boundary revision: results

See the [implementation and prospective design](AUDIT_SIZING_AND_BOUNDARIES.md).
Both steps are synthetic research. Clinical authorization remains disabled.

## Prospective independent-audit sizing

[Sizing HTML](../artifacts/profile_audit_sizing.html) ·
[Complete sizing JSON](../artifacts/profile_audit_sizing.json) ·
[Sizing protocol](../artifacts/profile_audit_sizing.protocol.json) ·
[Frozen source snapshot](../artifacts/profile_audit_sizing_source_snapshot.tar.gz)

Protocol hash:
`64fc243e22e4e6000aa9adf577b1430719ee058210bb1119c1716dae28283a86`.

The planned study completed all 120 audit replications: 40 per scenario, each
evaluated at five nested sizes. Each scenario used one independently trained,
frozen N=2,400 pilot. Replications are independent within a scenario; sizes
share patients and scenarios share random seeds. They are not independent
experiments to pool into a larger effective replication count.

The smallest **tested** audit size meeting the planning criteria was **61,440
additional patients** for baseline and recorded-modifier controls. This is a
coarse-grid, simulator-specific, conditional planning result—not the exact
minimum or a recommendation to recruit that many real patients.

| Additional audit N | Baseline correct-control family passes | Modifier correct-control family passes | Rare-dose correct-control family passes |
|---|---:|---:|---:|
| 240 | 0/40 | 0/40 | 0/40 |
| 960 | 0/40 | 0/40 | 0/40 |
| 3,840 | 0/40 | 0/40 | 0/40 |
| 15,360 | 21/40 | 21/40 | 0/40 |
| 61,440 | 40/40 | 40/40 | 0/40 |

At 15,360, the 95% Wilson interval for family equivalence power was
37.5%–67.1%, failing the ≥80% lower-bound requirement. At 61,440, it was
91.2%–100%, satisfying that requirement. The deliberately biased controls
produced zero *any-profile* false-pass events in 40 replications at every size
and scenario; the upper Wilson bound was 8.76%, below the prespecified 10%.
These error results concern the specified 0.04-per-visit bias control, **not**
all forms or magnitudes of misspecification, especially bias near the 0.02
equivalence boundary. Intervals are pointwise Monte Carlo intervals, not
simultaneous inference after searching sample sizes.

The rare-dose scenario did not qualify at any size. Its high-/low-activity
profiles violated the actual 5% raw propensity floor in every replication,
even under oracle probabilities. No larger cohort repairs that particular
positivity restriction. The two-dose low-renal profile passed the correct
control in 40/40 audits at 61,440, but cannot substitute for the failed profiles
or justify dropping a feasible comparator from the original target.

### Dose-level precision, not just a five-patient minimum

At the selected grid size, the baseline correct-control audits had the
following medians across 40 replications. Counts/ESS refer to the least
represented dose within each profile, not total cohort counts.

| Profile | Minimum dose count | Minimum weighted ESS | Median contrast-interval width |
|---|---:|---:|---:|
| High activity | 736.5 | 686.0 | 0.01293 |
| Low activity | 1,257.0 | 1,208.0 | 0.01127 |
| Low renal function | 724.5 | 706.2 | 0.01169 |

The corresponding modifier-control median widths were 0.01298, 0.01169 and
0.01302. These are conditional precision measurements under correct oracle
nuisances; real estimated-nuisance requirements can differ substantially.

### Larger audits exposed fitted-model inadequacy

At N=61,440, baseline fitted-agent profile pass counts were 13/40, 0/40 and
39/40 for high activity, low activity and low renal function. The remaining
audits in those cells detected bias. Modifier fitted-agent passes were 8/40,
0/40 and 32/40, again with bias detected in the others. The rare-dose pilot
could not fit its continuation model, so all its operational audits remained
unsupported. Increasing audit size made model deficiencies measurable; it did
not fix them.

`detected_bias` means that a contrast interval excludes zero while the profile
does not satisfy equivalence. It is not, by itself, proof that bias exceeds
0.02: an interval can exclude zero yet straddle the equivalence boundary.
Conversely, a sufficiently precise small nonzero bias can still be equivalent.

The control sample-size result is conditional on one frozen pilot per scenario,
its learned neighborhood normalization, the simulator, and the particular probe
family. It does not average over new training-cohort uncertainty, certify
exact-point effects, or establish clinical sample-size requirements.

## Boundary-aware model comparison

[Comparison HTML](../artifacts/switching_continuation_development.html) ·
[Complete comparison JSON](../artifacts/switching_continuation_development.json) ·
[Comparison protocol](../artifacts/switching_continuation_development.protocol.json) ·
[Comparison source snapshot](../artifacts/switching_continuation_source_snapshot.tar.gz)

Protocol hash:
`aa112b6a754c5001543beaeb1bda07f596b99cd05b567f1f0e2ed4420aa70109`.

The comparison uses new training/test and audit seeds, three paired procedures,
five scenarios, three replications per scenario, and 19 patient bootstrap
draws per available fit. Every method receives the same 61,440 additional
independent audit patients per dataset. This size was control-qualified under
the earlier baseline pilot; adequacy under these new learned policies is an
empirical question, not assumed.

The new candidate learns dose-specific successor histories and a nine-node
joint residual approximation, evaluates the frozen continuation policy at each
successor, and adds that integrated future-value offset to a 14-term corrected-
residual regression. Neither simulated transition rules nor oracle rewards
are available to this estimator. The forced candidate receives development-fold
support screening even though it has no alternative candidate to select.

All 15 paired dataset replications completed, evaluating three procedures on
each (45 procedure runs). The four non-rare scenarios had available point fits
and all 19 requested bootstrap draws in every procedure/dataset; rare-dose
initial fits failed and remain in the denominators. No result changed the
candidate library, audit size, support floor or remaining run settings.

### First-stage contrast accuracy and family coverage

RMSE averages the prespecified probe contrasts in utility per remaining visit.
For each non-rare scenario it uses all three datasets, matched across the
three procedures. Coverage requires all 14 stage/profile contrasts to cover
using maximum-statistic bootstrap bands. Each coverage count has denominator
three, so even 3/3 is not evidence of calibrated 95% coverage.

| Scenario | RMSE: previous library | RMSE: forced boundary | RMSE: augmented library | Family coverage: previous / forced / augmented |
|---|---:|---:|---:|---:|
| Baseline | 0.015722 | 0.012157 | 0.015722 | 2/3 / 3/3 / 2/3 |
| Nonlinear | 0.019856 | 0.017434 | 0.018220 | 2/3 / 2/3 / 2/3 |
| Delayed harm | 0.017006 | 0.009539 | 0.017006 | 2/3 / 3/3 / 2/3 |
| Recorded modifier | 0.040870 | 0.013558 | 0.013558 | 0/3 / 3/3 / 3/3 |
| Rare high dose | Unavailable (0 matched fits) | Unavailable | Unavailable | 0/3 / 0/3 / 0/3 |

The strongest improvement from automatic model selection was in the modifier
scenario: the augmented library selected the boundary candidate in all three
datasets, reducing mean first-stage contrast RMSE by **66.8%** and improving
observed family coverage from 0/3 to 3/3. Its mean band width decreased slightly,
from 0.11719 to 0.11484. This is a promising development result, not confirmation.

The forced candidate reduced mean first-stage contrast RMSE by 22.7% in
baseline, 12.2% in nonlinear, and 43.9% in delayed harm. Baseline and delayed-harm
mean widths increased from 0.10320 to 0.10785 and 0.10542 to 0.11673 respectively;
their better coverage cannot be attributed solely to lower prediction error.

The augmented selector chose the boundary candidate in **0/3 baseline,
1/3 nonlinear, 0/3 delayed-harm, and 3/3 modifier** datasets. Baseline and
delayed-harm augmented results therefore stayed identical to the old library.
In baseline, the lean model had the best average held-out loss in two datasets;
in the third the boundary model's advantage was within the one-SE preference
for the lean model. Better accuracy at a few fixed profiles is not proof of
lower population-wide prediction risk. The discrepancy motivates a prospectively
specified contrast-focused selection objective, not post-hoc forced selection
of whichever model looked best at the reported probes.

The rare-dose first attempted terminal nuisance training folds contained only
3–5 independent high-dose patients, below the fixed minimum of nine. Every
method remained unavailable, with no research recommendation. Labels such as
`stable_linear` in those failed cells are fallback identifiers, not evidence
that a model won cross-validation.

### Independent profile checks and research decisions

| Scenario | Profiles passing: previous / forced / augmented (out of 9) | Research recommendations after audit: previous / forced / augmented |
|---|---:|---:|
| Baseline | 4 / 5 / 4 | 5 / 6 / 5 |
| Nonlinear | 4 / 5 / 6 | 5 / 6 / 6 |
| Delayed harm | 4 / 6 / 4 | 5 / 7 / 5 |
| Recorded modifier | 4 / 5 / 5 | 8 / 9 / 9 |
| Rare high dose | 0 / 0 / 0 | 0 / 0 / 0 |

All non-passing profiles in the non-rare cells were `detected_bias`; rare-dose
profiles were unsupported. Thus, even where the new candidate covered the
fixed probe family, some neighborhood-average contrasts failed adequacy checks.
These are different statistical targets. The audit correctly continued to
withhold first-stage recommendations in those profiles.

Profile and recommendation counts pool correlated observations and are
descriptive. No false research recommendation was observed in any tested
scenario/procedure, but the small number of training datasets, restricted probe
family, and substantial abstention prohibit a safety or calibration claim.
Terminal decisions were unchanged by the first-stage audit guard. All clinical
authorization flags remained false.

## Recommended next steps

1. **Prespecify contrast-aligned selection.** Compare held-out cross-fitted
   dose-contrast risk with the current absolute-value prediction loss, retaining
   population-level diagnostics and the lean comparator. Boundary/profile
   weighting, if used, must be specified from training data—not tuned using the
   independent audit or simulator truth. Do not simply force the boundary model
   after seeing these results.
2. **Resolve remaining local bias before a large confirmation study.** Separate
   transition-law error, terminal-nuisance error and residual-regression error
   in new development diagnostics. Examine history-dependent transition
   variability and near-switch behavior. Larger audits detect bias; they do
   not repair it, and more bootstrap draws alone will not do so either.
3. **Refine audit planning.** A fresh grid between 15,360 and 61,440 could locate
   a smaller qualifying size. Include multiple independently trained pilots
   and bias controls near ±0.02, not only the current ±0.04 contrast shift.
   Real-cohort covariate distributions, clinical margins and missingness would
   require a separate design; do not transfer the synthetic N directly.
4. **Address rare-dose support prospectively.** The 5% rule is a fixed practical
   overlap requirement, not a claim that every probability below 5% is literally
   zero or theoretically unidentified. Prespecify an overlap/data-acquisition
   or eligible-population strategy; do not lower the threshold or drop failed
   comparators after observing results. When development problems are resolved,
   freeze an adequately replicated fresh-seed assessment across all seven stress
   scenarios before making any coverage claim.

## Software verification

The full regression suite passed: **892 tests in 499.9 seconds**. The final
support-routing changes also passed all five targeted boundary integration
tests. Eighteen tests were added across sizing, boundary-component and pipeline
integration tests. They cover known bias shifts, nested audit sizes, retained
rare-dose failures, empirical quadrature mass, both sides of a treatment switch,
training-only transition learning, independent patient counts, invariant-history
rejection, successor support, bootstrap refitting, selection-fold isolation,
external-audit disjointness and completed-sizing provenance.

All 120 sizing replications, the frozen source archive, both protocol hashes,
and the comparison's binding to the complete sizing-result file were verified.
Final comparison checks verified all 45 procedure runs, identical paired
policies/assignment specifications/partitions, external-audit ID hashes and
disjointness, 684 successful bootstrap resamples across 36 available interval
runs, nine retained rare-dose initial-fit failures, and unchanged clinical gates.
Both HTML reports passed programmatic structural checks; no browser-render
verification is claimed.
Neither the existing default inference path nor clinical authorization was
replaced by the experimental candidate.
