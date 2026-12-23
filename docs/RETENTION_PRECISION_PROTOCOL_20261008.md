# Retention precision: prespecified development comparison

Prepared after reviewing commits `1a7c8a8` and `d9741a0`; this protocol is frozen
before evaluating the new seed block. Research only. No serving promotion, no
clinical grouping approval, no email sending and no confirmation-seed access.

## Review finding and scientific question

The v3 experiment implicates retention probability estimation as an important
source of retained-value error. It does **not** isolate sampling variance from
misspecification bias: replacing an estimate with truth removes both. Nor does
97% coverage prove the logistic candidate is a wrong model; it had modestly
lower RMSE and wider intervals. Compare accuracy, width, availability and
coverage jointly. Complete and retained targets answer different questions;
their recommendation rates also depend on different true treatment contrasts.

The logistic class added in v3 returned 1.0 if there were too few observations
to fit. This research-only failure path now raises explicitly. It does not
change the saved v3 results, where all fits completed. The legacy serving
weight model is unchanged. External multiplier outputs are now validated as
finite probabilities in [0,1].

Question: can shrinkage, an explicit synthetic structural restriction, or an
independent larger retention cohort reduce retained-value error and interval
width without losing calibration?

## Candidates and fixed design

All candidates use identical reward models, transition models, fitted linear
censoring weights and the same independently trained frozen Q continuation.
Only the retained-benefit multiplier differs. A fitted backbone is shared to
avoid repeated identical computation, but every backbone component is refitted
in every whole-patient bootstrap. No model is carried from the point fit into a
resample. Candidate caches and metadata remain separate.

| Candidate | Retention data | Probability design |
| --- | --- | --- |
| Complete-follow-up anchor | None for multiplier | Multiplier 1; separate scientific target |
| Retained linear anchor | Main estimation cohort, 800 | Existing linear probability fit |
| Retained full logistic | Same 800 | 17 coefficients, small 1e-4 ridge |
| Retained shrunk logistic | Same 800 | Same 17 coefficients, arm intercept/slope deviations penalized at 0.1 |
| Retained grouped logistic | Same 800 | Nine coefficients, explicit two-group intercept/slope sharing |
| Retained independent-small | First 800 of auxiliary cohort | Full 17-coefficient logistic |
| Retained independent-large | All 3,200 auxiliary patients | Full 17-coefficient logistic |

The grouped candidate uses the **synthetic burden** groups `{IL-6 inhibitor,
rituximab}` versus the other actions, with identity
`synthetic_burden_v1_not_clinically_approved`. The second group is **not** an oral
drug class; it includes actions that cannot validly be called oral. This map
matches a known feature of this simulation and therefore gives a deliberately
favorable structural scenario. It is not evidence that actual patients on those
arms have equal retention. No real disease workflow receives the map.

All new logistic fits use damped Newton optimization of summed penalized
Bernoulli log likelihood; penalty choice is fixed, not selected on the
assessment data. The 0.05 prediction floor is held equal to the historical
comparators for this experiment; its binding frequency is reported. This floor
is not an intrinsic property of retention probabilities. Risk rows use an
explicit three-stage horizon, not the last observed visit as the terminal stage.
At least five independent patients per observed action and both return/loss
events overall are required; duplicates cannot increase the independent count.
Model loss counts are descriptive, not an events-per-parameter guarantee.

## Partitions and inference

- Fresh base seed **203310081**, 20 independent datasets spaced by 10.
- Policy cohort: seed, N=800. Main estimation cohort: seed+1, N=800.
- Independent assessment: seed+2, five complete trajectories, stages 1 and 2.
- Auxiliary retention cohort: seed+3, N=3,200; small cohort is its first 800.
  This cohort never trains the policy, rewards or transitions. It shares the
  simulator population, a transportability assumption that needs review in
  real data. The small/large comparison isolates resource size within this
  independent-cohort design; comparison with same-cohort fitting also changes
  dependence between nuisance estimates, so it is not a pure N intervention.
- 80 patient bootstrap draws: the main cohort indices are shared by every
  candidate; each auxiliary dataset is separately patient-resampled with a
  named deterministic stream. Auxiliary models are refitted, not held fixed.
- 256 integration nodes; 1,024-node point-fit audit. Fixed reference: 3,200
  common-random-number paths, analytic terminal expectation. Numerical budgets
  remain 0.001 contrast resolution and 3.5*reference MCSE <=0.002.
- Normal bootstrap-SD intervals, 15-pair Bonferroni, minimum gain 0.02. Any
  failed bootstrap draw makes that candidate/dataset's intervals unavailable.
  Every requested point/draw/worker remains in denominator accounting.

No known retention probability enters any estimator. Truth is read only by the
feedback evaluation at fixed response probes {0.3, 0.5, 0.7, 0.9} for each
assessment history/action. These are diagnostic design points, not a population
distribution of possible responses. Report probability bias/RMSE overall, by
synthetic burden group and by response. Outcome reasons recorded after dropout
never enter the design.

Implementation seeds 1001–1007 are not fresh evaluation. All previous study
blocks are consumed; confirmation block 203010081 remains reserved. v4 checks
range overlaps, including worker seeds inside protected blocks, rather than
only testing equality with the first seed.

## Predictions, stated before inspecting new results

- **P1, pooling tradeoff:** the shrunk candidate reduces stage-1 retained-value
  RMSE by at least 10% and median available interval half-width by at least 10%
  versus full logistic. Refuted if either ratio exceeds 1.0; intermediate
  reductions fail to meet the predicted magnitude.
- **P2, favorable structural case:** grouped retention reduces both measures by
  at least 20% versus full logistic, with operational family coverage >=90%.
  Refuted if either ratio exceeds 1.0 or coverage is below 90%. This is not a
  clinical acceptance threshold and is explicitly conditional on this grouping.
- **P3, more independent retention data:** auxiliary-large reduces probability
  probe RMSE and stage-1 value RMSE by at least 20% versus auxiliary-small, and
  does not increase median half-width. Refuted if either RMSE ratio exceeds
  1.0 or width increases. Both auxiliary models undergo their own bootstrap.
- **P4, wiring:** terminal predictions and bootstrap contrasts agree exactly
  across all candidates; censoring weights remain shared, and no truth/reason
  fields enter a retention fit. Any violation is a software defect, not a
  statistical outcome to explain away.

Report all candidates; do not automatically select one based on these data.
Retained coverage is primary on the requested denominator, not conditional on
available intervals. Include bias/RMSE, dataset-level paired differences/MCSE,
half-width, standardized errors (descriptive correlated pairs), recommendations,
false-benefit recommendations and abstention. Use dataset-level jackknife for
exploratory paired RMSE/width ratios, not an independent-pair standard error.
Probability accuracy gains do not imply stage-0 robustness or clinical validity.

## Auxiliary information and clinical follow-up

Prepare a dated reason-for-leaving collection specification, but do not use the
generator's reason labels to improve prediction. Those labels are deterministic
functions of information already used by the generator, not independent extra
clinical evidence. Review distinctions between observation loss, discontinuation,
switching, toxicity, progression, death and administrative end of follow-up.
Any new prediction feature must be available when the model needs it, or be
explicitly modeled as a future random variable and integrated out.

Freeze source/protocol, retain raw draws and manifests, archive with checksums.
After this development comparison, prioritize whichever probability-error,
identification or numerical issue remains. Clinical dropout semantics and
confirmation approval cannot be substituted by selecting the easiest target.
