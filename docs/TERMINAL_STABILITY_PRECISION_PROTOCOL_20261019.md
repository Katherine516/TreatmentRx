# Backward-fit stability and fixed-policy score precision

Prospective research screen, version `terminal-stability-precision-v1`.
Written before new study results. No clinical serving change or promotion.

## Scientific target and priorities

Retain four binary decisions at months 0/6/12/18, continuous B24, known
randomization, and no censoring/death. Target E[B24 under the complete policy].
N=1,000 independent patients per learning dataset. Historical completed studies
are immutable and are not reused as development or confirmation observations.

1. Stabilize the backward candidate itself with an odd, three-member majority
   of independently seeded rich-backward fits. Each member retains its original
   disjoint core, anchor, and four stage-tuning roles. Component zero is the
   matched unaggregated control. A second, nonoverlapping three-fit seed bank
   measures sensitivity to the complete fitting seed (roles, proposals, forests).
   This is policy aggregation, not coefficient shrinkage, and its complete
   sequential value must be evaluated directly.
2. On the same frozen policies, compare the current sequential DR score with
   (a) train-standardized ridge on the existing nuisance basis and (b) a fixed
   richer hinge/interaction basis with the same ridge. The penalty is 10 on
   standardized centered columns; the response intercept is unpenalized.
   No hyperparameter is chosen on held-out scores or rollout truth.
3. Keep a selected-single comparator and a one-empirical-SE selector over
   selected_single, rich backward, and aggregated backward. This smaller-menu
   diagnostic does not replace the completed seven-procedure nested experiment
   or validate its repeated/consensus selector end to end.

## Sample roles and matched comparisons

For each new N=1,000 cohort, shuffle once using a separate composition stream.
Train policies/nuisances on the first 667; score only on the remaining 333.
Fit complete policies again on the first 800 (diagnostic phase only) and all
1,000. Identical fit-seed recipes at each N yield paired training-size/composition
comparisons. The sizes are nested but changed membership also changes role
allocation. Thus N contrasts are not pure sample-size effects. The two seed
banks at fixed N isolate fitting randomization conditional on that cohort; six
seeds are not six independent patient cohorts.

The selected-single comparator uses the existing three-fold observed-data
selector on each training size. Compare backward controls and aggregates with
that same size-specific selected single. No learner gets additional patients.
N=667/800/1,000 is input-cohort size: each backward component fits outcome models
on roughly half and tunes each stage on roughly one tenth of that input.

Both new score recipes fit a policy-specific continuation regression backwards,
following the supplied policy rather than maximizing over actions. No score-row
outcome enters nuisance fitting. The 667/333 split is an honest single outer
fold, not a claim of full-cohort cross-fitting. The API can be used inside outer
cross-fitting later. No internal pseudo-outcome CV or simulator-based tuning is
performed. Compare paired contrast score error, absolute value error, empirical
score SE, and realized selection value; a smaller SE alone is not an improvement.

## Locked schedule and hypotheses

- Diagnostic: all eight existing worlds, one cohort per world; N fits at
  667/800/1,000, two independent three-member banks at each N.
- Independent screen: all eight worlds, two new cohorts per world; N fits at
  667/1,000, same frozen recipes. This is a small independent **screen**, not
  a sufficiently powered superiority confirmation.
- Both phases use a new SHA-256 seed namespace and disjoint train/composition/
  fit/evaluation roles. Fixture seeds are separate. No result-driven method
  changes between phases. A failed diagnostic numerical gate blocks the screen.
- Each fit retains the existing 32 random weight proposals. The second bank
  begins at seed index three; members use stride 15,485,863.
- A common 16,384-particle stochastic action tree evaluates each policy directly.
  Common random numbers pair differences. Oracle means must agree with the
  independent exact optimum within six MCSEs; no policy may exceed the oracle
  by more than six paired MCSEs; paired two-MCSE half-widths for reported seed,
  size, aggregation, and selection contrasts must not exceed 0.03.

Predictions written before fitting: aggregation will reduce mean absolute
same-cohort seed changes and 667-to-1,000 value changes, at a possible cost to
stage-specialist gains. Richer regularized scoring will reduce contrast RMSE
especially in stage/region-specialist worlds, but need not reduce it in near-tie
or shared worlds. These predictions can fail. No synthetic threshold is a
clinical MCID and the empirical SE selector is not a confidence guarantee.

## Integrity and reporting

Freeze source, protocol, numerical environment, schedule, and all old artifact
inventories before running. Save raw score matrices, role audits, seeds, paired
rollout contrasts/MCSEs, worker failures, and checksums. Failed fits remain in
scheduled denominators and are not silently retried. Re-summarize records and
verify checksums before interpreting results. Report per-world results and
equal-world pooled descriptive results; independent unit is a learning cohort.
An evaluation-only rollout reference is not a learned value estimator. A
conditional oracle-nuisance variance ceiling is deferred, not approximated by
averaging greedy-Q references from a different continuation policy.

Only proceed to larger fresh confirmation after choosing the research objective
and freezing an entire selection/refit procedure. No automatic clinical serving
promotion, oncology expansion, email, or changes to completed evaluations.
