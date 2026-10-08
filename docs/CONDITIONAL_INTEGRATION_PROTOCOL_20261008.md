# Conditional continuation integration: development protocol

Protocol v1, written before inspecting seed block 202920081. The methods
question is whether modelling the observed immediate reward and successor-state
distribution improves conditional treatment contrasts under an independently
learned, frozen continuation policy. This is a synthetic RA development study.

## Estimator and target

At a current history h and action a, the candidate estimates

`Q_j(h,a) = E[Y_j | h,a] + E[w_j(h,a,Y_j) Q_(j+1)(H_(j+1), pi(H_(j+1))) | h,a]`.

The weight is 1 for complete follow-up and the estimated conditional return
probability for retained benefit. Both targets remain visible. Policy learning
uses a separate cohort; the policy's coefficients and identity stay fixed during
estimation and bootstrap resampling. The final contrast divides value-to-go by
the number of remaining visits.

The new candidate fits a bounded latent-normal immediate outcome at every stage,
using all currently observed rewards and fitted observation weights. It fits
bounded continuous successor models conditional on current state, action and
current reward. Current raw ALT enters transitions, including values below 40:
such values still affect whether the next state's ALT crosses a response penalty
threshold. Estimated binary prior-TNF transition probabilities are conditional on
current prior-TNF and action. Anti-CCP is required to remain invariant.

Prediction integrates the reward and successor distributions, evaluates the
frozen policy at each successor, then averages future values. Retention is
evaluated using the same reward draw, preserving its dependence on response.
The immediate outcome expectation is analytic. There is no regression on a
generated continuation pseudo-outcome in this candidate.

Structural assumptions: the six-feature Markov state, known bounds of this
synthetic profile, stage-specific latent-normal rewards/transitions, conditional
independence of latent continuous transition errors, and the binary transition
model above. True transition coefficients, noise SDs, assignment probabilities,
retention probabilities and counterfactual rewards are never training inputs.
At least five independent patients per observed action and stage are required;
bootstrap duplicates do not inflate independent support. This is an engineering
floor, not a clinical sample-size requirement.

This is a full-data parametric plug-in estimator. Cross-fitting is not claimed:
there is no adaptive basis search or generated-target residual correction. The
bootstrap refits all estimated components. Misspecification can still bias the
result. A future residual-corrected or flexible nuisance model will need its own
cross-fitting and calibration design.

## Comparators, seeds and numerical precision

Four candidates: bounded backward complete follow-up, integrated complete
follow-up, bounded backward retained benefit, integrated retained benefit.
The backward candidates retain the preceding study's default features and ridge.
Terminal fits are identical within a target and provide a negative control.

Use 20 independent dataset triples, 400 policy-training and 400 estimation
patients per triple, and 10 complete assessment trajectories. Evaluate stages
1 and 2 on the same states. Development base seed **202920081**, with policy,
estimation and assessment seeds `base+10*r`, `base+10*r+1`, `base+10*r+2`.
Smoke tests use 601–605. Reserved confirmation seed **203010081** is untouched.

Use 80 paired whole-patient bootstrap resamples per estimation dataset. Keep the
existing 15-pair Bonferroni normal intervals from bootstrap SD and illustrative
minimum-benefit margin 0.02. Any failed draw makes that candidate's intervals
unavailable for that fit. Failed workers, point fits and draws remain in
operational denominators. No candidate is selected or deployed using these data.

Use 3,200 draws for the independent matched-policy reference, compared with
1,600 previously. Keep its 0.002 / 3.5-MC-SE precision rule and report misses.
The fitted candidate uses 32 five-dimensional Halton normal nodes and their
antithetic counterparts: **64 nodes** at each step. Compare each point fit with
**256 nodes**, after saving its original decisions; record every contrast change
and profiles exceeding **0.001**. This check diagnoses numerical integration; it
does not retroactively change intervals, choose a resolution or certify an error
bound. Stage 0 is implemented and tested but is outside the empirical screen.

## Predictions and reporting fixed before the run

1. Stage-1 complete-follow-up contrast RMSE will decrease by at least 25% versus
   the paired backward candidate. The mechanism is resolving nonlinear future
   reward and ALT-dependent delayed effects, not merely increasing interval width.
2. Stage-1 complete-follow-up simultaneous coverage will improve by at least
   10 percentage points. Neither this prediction nor apparent 95% coverage in
   20 fits establishes confirmation.
3. Terminal estimates and bootstrap contrasts will coincide across candidates;
   any disagreement indicates an implementation or support-selection difference.
4. Retained-benefit precision may improve but calibration remains dependent on
   the fitted return model. Report its performance regardless of direction.
5. Most numerical-integration contrast changes will be below 0.001. Record
   violations explicitly and require a new prospective numerical protocol if
   material changes occur.

Report operational family coverage and fit-level Monte Carlo SE, reference-band
coverage, RMSE, signed errors by arm/history, interval widths, recommendation
frequency, below-margin recommendations, abstention, all failures and integration
precision. Paired coverage differences use independent dataset triples as units.
The shared assessment patients and 15 pairwise contrasts are not independent
simulation replicates. The data are development evidence, not a new holdout for
later confirmatory claims.

## Reproducibility and concurrent work

Claude is concurrently adding an ALT-history candidate in the original bounded
regression and matched-study modules. Those edits are preserved. This candidate
and its runner use independent files. The runner's common bookkeeping was copied
from commit eedbf93 so it can be tested without editing the concurrent experiment.
For the empirical study, freeze eedbf93 plus this candidate, runner and tests in
an external source snapshot; record the complete source manifest. Results apply
to that source snapshot. Do not pool the ALT experiment's results or seeds into
this study. An isolated snapshot prevents mixed-source subprocesses during edits.

Raw worker files retain every bootstrap vector, policy identity, current history,
fit diagnostics and failure. Resumption requires the same source, runtime and
protocol. The serving path remains at its existing configuration. Confirmation,
oncology treatment validation and clinical use remain downstream decisions.

## Method basis

The parametric g-formula estimates conditional outcome and covariate models and
averages over the resulting trajectories. Its validity depends on identification
and modelling assumptions; resampling must repeat nuisance estimation. This
implementation adapts that principle to a conditional state/action value under
a fixed policy, rather than claiming the marginal population estimand of the
reference examples. See the primary [dynamic treatment strategy methods paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC5710813/).
