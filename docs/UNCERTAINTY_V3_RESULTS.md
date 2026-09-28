# Dose uncertainty v3: observed results

The [protocol](UNCERTAINTY_V3.md) and source hashes were recorded before
simulation. Its synthetic findings cannot authorize clinical use.

## Development study: fixed-protocol results

The pilot uses 12 independent datasets per cell and 49 whole-patient bootstrap
draws. All 108 pilot datasets selected the 8-term linear-plus-modifier inference
basis by development-only out-of-fold immediate-reward prediction. This is a
measured selection result, not an instruction to omit the expanded candidate in
future validation.

The table uses the maximum-statistic bands; numbers are out of 12 independent
datasets. Full-family coverage requires all 14 prespecified contrasts to cover.

| Scenario | Total N | Bands available | Full-family coverage | Any false research recommendation |
|---|---:|---:|---:|---:|
| Delayed harm | 600 | 12 | 11 | 0 |
| Delayed harm | 2,000 | 12 | 11 | 0 |
| Delayed harm | 6,000 | 12 | 3 | 0 |
| Population shift | 600 | 11 | 11 | 0 |
| Population shift | 2,000 | 12 | 11 | 1 |
| Population shift | 6,000 | 12 | 11 | 0 |
| Recorded modifier | 600 | 12 | 5 | 0 |
| Recorded modifier | 2,000 | 12 | 0 | 2 |
| Recorded modifier | 6,000 | 12 | 0 | 7 |

For delayed harm at N=6,000, full-family misses concentrate at the high-activity
first-stage probe (4/12 local coverage), while every terminal-stage probe
covered in all 12 datasets. This is evidence of conditional continuation-value
bias, not primarily a terminal dose-outcome or matrix-conditioning failure.

For the recorded-modifier scenario at N=6,000, the low-activity first-stage
probe covered in 0/12 datasets and produced a false research recommendation
in 7/12. Immediate-reward cross-validation therefore selected a basis that was
too simple for the conditional value under the future policy. More data made
the wrong model more confidently wrong. The clinical serving path remains
review-only; these were synthetic research-rule decisions.

The pilot has few independent datasets; these proportions describe the fixed
stress experiment and are not precise population error estimates.

## Overlap audit: fixed-protocol results

Each grid cell contains 50 independent datasets. The event is **any** feasible
action at a fixed probe with a true simulator assignment probability below 0.05
that nonetheless passed the screen. The dataset is the independent unit.

| High-dose assignment multiplier | Total N | Original fitted-propensity screen | Added local Wilson lower-bound screen |
|---|---:|---:|---:|
| 0.02 | 600 | 0/50 | 0/50 |
| 0.02 | 2,000 | 0/50 | 0/50 |
| 0.02 | 6,000 | 2/50 | 0/50 |
| 0.1 | 600 | 0/50 | 0/50 |
| 0.1 | 2,000 | 6/50 | 0/50 |
| 0.1 | 6,000 | 12/50 | 0/50 |
| 1.0 | 600 | 0/50 | 0/50 |
| 1.0 | 2,000 | 0/50 | 0/50 |
| 1.0 | 6,000 | 0/50 | 0/50 |

Zero events out of 50 has a two-sided 95% Wilson upper bound of about 7.1%,
so this audit does not establish a zero error rate. The added screen also
withheld at least one action whose true propensity was at or above 0.05 in
33/50 moderately rare, N=6,000 datasets, compared with 0/50 under the original
screen. Those are *non-clearances*, not necessarily errors: the other count,
effective-size and range requirements may still justify review. The audit's
simulator probabilities never enter the decision rule.

## Locked assessment: completed

The recorded assessment completed all **seven scenarios × 200 independent
datasets**, with **499 whole-patient bootstrap draws** for each dataset that
could fit the inference model. No locked outcome changed the selection rule,
overlap screen, benefit margin, probe family or clinical gate.

[HTML report](../artifacts/uncertainty_v3.html) ·
[Complete JSON](../artifacts/uncertainty_v3.json) ·
[Protocol and source hashes](../artifacts/uncertainty_v3.protocol.json)

Protocol hash: `3b7868765cda8c4f0788b166402640c33f4d330e980555f7d6a1d9a95886eb58`.
The source hashes matched at completion. Each locked dataset's 300/180/120
development/inference/test patient partitions were disjoint. The HTML report's
three result tables were parsed and checked against the seven, nine and nine
completed scenario/grid cells. All **828 unit/regression tests passed**.

For every cell below the denominator is **200 datasets**. The two figures in
each pair are maximum-statistic / Bonferroni-normal bands. A family covers only
when *all 14* fixed feasible contrasts cover. An unavailable band counts as a
failure in that operational coverage metric. Abstention refers to the 1,200
correlated probe decisions per scenario and is descriptive.

| Scenario | Full-family coverage | Bands available | Datasets with any false research recommendation | Abstention |
|---|---:|---:|---:|---:|
| Baseline | 189 / 189 | 200 | 1 / 2 | 86.8% / 86.4% |
| Near ties | 193 / 193 | 200 | 0 / 0 | 100% / 100% |
| Rare high dose | 0 / 0 | 0 | 0 / 0 | 100% / 100% |
| Nonlinear effects | 190 / 186 | 200 | 0 / 0 | 83.6% / 83.3% |
| Delayed harm | 184 / 182 | 192 | 1 / 1 | 80.6% / 78.9% |
| Population shift | 186 / 182 | 192 | 0 / 0 | 84.8% / 84.3% |
| Recorded modifier | 96 / 88 | 200 | 4 / 4 | 71.4% / 71.1% |

The prespecified exploratory criterion required a **95% Wilson Monte Carlo
lower bound for family coverage ≥0.90** and an upper bound for family
false-recommendation rate ≤0.10 in every scenario. Baseline passed for both
methods (coverage lower bound **90.4%**). Near ties also passed for both
(**93.0%**). In nonlinear effects, maximum-statistic bands passed (**91.0%**)
but Bonferroni did not (**88.6%**). Delayed harm missed with lower bounds
**87.4% / 86.2%**; population shift **88.6% / 86.2%**. The rare-dose scenario
had no estimable bands. The recorded-modifier scenario had coverage only
**48% / 44%**, with Monte Carlo intervals **41.2%–54.9% / 37.3%–50.9%**.
The overall research criteria **failed**; no clinical release occurred.

The rare-dose result demonstrates abstention under inadequate support, but
zero false recommendations with zero estimable intervals is not calibrated
inference. It cannot be removed from the declared validation family after
seeing the result. A future protocol may define a narrower eligible target
population prospectively and separately assess abstention outside it.

In delayed harm and population shift, eight datasets per scenario lost all
bands because at least one full-trajectory bootstrap draw could not refit the
required action/stage model. Among the 192 available delayed-harm families,
another eight maximum-statistic and ten Bonferroni families missed the truth.
Among the 192 available population-shift families, six and ten missed. These
are both data-support and model-coverage problems.

In the recorded-modifier scenario, **all 200 fits were available**. The
coverage failure is therefore chiefly model specification. The four false
research recommendations for each method occurred at the low-activity,
first-stage probe. In the larger-N pilot, that same probe covered in 0/12
datasets and yielded seven false recommendations. Immediate-reward prediction
did not select a basis adequate for the value of taking one dose now and
following the selected future policy. Greater N narrowed intervals around a
biased first-stage contrast. Neither the 8-term nor 13-term basis should be
promoted on these locked results.

The family false-recommendation rate in the modifier locked scenario was
4/200=2%; its 95% Monte Carlo upper bound is about 5.0%. This rate is below
the exploratory 10% tolerance in this specific finite family, but the severe
coverage failure and large-sample pilot errors prohibit calling the decision
rule calibrated. In each scenario, the complete JSON reports the number of
issued recommendations, conditional error among them, interval width, probe
details and candidate regret. These measures cannot be pooled across
correlated probes as independent trials.

## What to do next

1. **Redesign model selection around the actual sequential estimand.**
   Development-only immediate-reward loss chose the lean basis in all 108
   pilot datasets and 1,393/1,400 locked datasets; seven nonlinear datasets
   chose the expanded basis. It did not detect first-stage bias. Compare
   specifications using out-of-fold *policy-specific value* or a properly
   cross-fitted sequential doubly robust pseudo-outcome on development
   patients, with positivity failures recorded. Keep inference and final-test
   patients outside every selection step.
2. **Improve first-stage conditional value approximation.** Represent
   nonlinear history and modifier interactions induced by future treatment
   choice and safety feasibility. Compare prespecified flexible bases or
   cross-fitted nuisance learners, then repeat exact-truth simulation. The
   simulator's true transition or reward functions must not enter fitting or
   real-data decisions. Add a prespecified adequacy/review gate if the
   conditional contrast cannot be supported.
3. **Revisit the overlap trade-off under a new protocol.** The local Wilson
   gate prevented observed false clearance in the 50-dataset grid, but in the
   moderately rare N=6,000 cell it withheld at least one above-floor action in
   33/50 datasets. That can reflect other count/ESS failures and conservatism;
   it is not automatically an error. Preserve all clinically feasible
   comparators and estimate site-specific support rather than lowering the
   threshold based on this test table.
4. **Prespecify a new, independent assessment.** Use fresh seeds after choosing
   the first-stage model and any adequacy gate on development data. Reassess
   all 14 contrasts, unavailable fits, false recommendations, regret and
   abstention at several sample sizes. Selecting the best-looking band or
   removing failed scenarios now would reuse locked evidence.
5. **Acquire a dose-resolved real cohort using the contract in the protocol.**
   Name and timestamp the modifier, record treatment formulation and exact
   dose at each decision, characterize stage/profile overlap, and specify
   censoring, rescue, switching and competing events. There is no real cohort
   yet, so no synthetic result can establish clinical readiness or extension
   to another disease.

The next implementation priority is a **continuation-targeted first-stage
estimator and development-only validation criterion**. Increasing sample size
or bootstrap draws alone is ruled out by the measured large-N bias.
