# Terminal-outcome policy ensemble: development protocol

Status: prospective development protocol, dated 2026-10-17. Research only.
This profile does not replace, relabel, or promote any RA or dose study.

Runtime: Python 3.9.7 with numpy 1.26.4, scipy 1.13.1, scikit-learn 1.6.1,
joblib 1.5.3 and threadpoolctl 3.6.0, already available locally and pinned in the
optional extra. The new study records this environment; no Python-version identity
claim is made relative to historical Python 3.11 RA runs. Set BLAS/OMP threads to
one per worker. Initial smoke data are in the separate fixture namespace.

## Scientific contract

- Population: fictional adults with two discrete baseline modifiers, a continuous
  biomarker, and a time-varying state. Not a disease-calibrated population.
- Visits: months 0, 6, 12, 18, 24. Decisions at the first four visits only.
- Primary outcome: continuous, higher-is-better benefit at month 24.
- Estimand: E[B24 under policy pi]; comparisons are differences in this mean.
- No death, censoring, discounting, or intermediate rewards. Intermediate
  biomarkers are predecision predictors. No implicit toxicity composite.
- Main design: N=1,000, two fictional actions, sequential uniform randomization
  with known probabilities. Three actions and N=500/2,000 are sensitivities.
- All actions are feasible in the initial world. Invalid or incomplete records
  are rejected. Research recommendations cannot authorize clinical treatment.

## Learning and evaluation

The library consists of stage-specific and shared linear Q with tailoring sets
X/Y, partially pooled Q with Y, nonlinear stage-specific Q, and random-forest Q.
Shared fits use stage-specific prognostic blocks and shared treatment contrasts;
partial pooling penalizes stage deviations. Iterative fits must converge or fail
explicitly. dWOLS is not included until its new terminal-target implementation is
independently verified; existing immediate-reward implementations are not reused.

The initial meta-learner searches nonnegative global vote weights summing to one.
The frozen search contains every vertex, equal weights, pair mixtures at
0.25/0.5/0.75, and 32 seeded simplex draws. It is a finite-search approximation,
not a claim of finding the global continuous optimum. Exact action ties choose
the lowest action index. Candidate feature sets never inspect future records.

Five patient-level folds provide held-out sequential augmented scores. For each
candidate voting policy, fit policy-specific backward outcome regressions on the
training fold. The final-stage target is B24; earlier targets follow that voting
policy, not the base learners' separate greedy continuations. Known randomized
assignment probabilities supply the augmentation. No oracle quantities enter
fitting, weight optimization, or choice of the best single learner.

Select weights by mean held-out terminal value (not mean minus SE). Refit base
learners on all 1,000 patients. Evaluate frozen policies through independent
counterfactual rollouts using common exogenous draws across methods. The selected
OOF value is a training criterion, not an unbiased final estimate or confidence
interval. Store fold provenance, support, candidate scores, weights and failures.

## Worlds and reference

Six prespecified worlds: shared linear effects, stage-varying effects, nonlinear
effects, complementary feature effects, delayed action consequences, and near
ties. The continuous biomarker follows an affine transition with zero-mean
Gaussian noise. The remaining dynamic state has finite support. Consequently,
optimal value is affine in the current biomarker and its intercept is obtained
by exact finite-state Bellman recursion. Test this reference against independent
exhaustive enumeration and rollout. Noise is not clamped. Learned policies may
depend on the biomarker, so their values are measured by rollout, not the oracle's
affine formula. This restricted world is a correctness benchmark, not a claim of
realistic clinical biology or a fully general nonlinear transition benchmark.

## Comparison and reporting

Comparators: each base learner, OOF-selected single learner, equal voting, every
fixed action, and the exact optimal rule. Primary metrics: terminal value, paired
differences, and oracle regret. Report per-dataset rollout Monte Carlo error,
between-dataset Monte Carlo SE, weight stability, failures, and runtime. Failures
remain in the attempted denominator; complete-case summaries cannot qualify a
study with failures. No formal superiority claim is made from this pilot.

Initial pilot: 20 independently generated training datasets per world, N=1,000,
5 folds, 4,000 independent evaluation patients per dataset. This is development,
not confirmation. Fixture, pilot and future confirmation streams are disjoint
SHA-256-derived namespaces. Test code may use fixture streams only.

Before confirmation, use the pilot's paired dataset SD to size replication for
a declared Monte Carlo SE (default planning value 0.02 benefit units); report the
required count, not an automatic claim that 200 replicates suffice. A confirmation
manifest must name a frozen source hash and a reviewed, positive replicate count.
No old RA confirmation seed block is consumed. No automatic promotion follows.

Predictions written before the pilot: (1) no method beats the exact oracle beyond
rollout numerical uncertainty; (2) shared Q is competitive in the shared world;
(3) stage-specific/nonlinear learners improve relative to restricted learners in
their favorable worlds; (4) the ensemble may improve complementary-world value,
but uniform superiority is not assumed. Failures of predictions are retained.

## Scope and later work

Individual all-pairs intervals and MCID abstention are not the primary endpoints
of this track. Clinical safety and release gates remain unchanged. Stage-specific
weights, dWOLS, observational assignment, dropout, oncology, demographic scenarios,
and patient-specific weighting are extensions, not silently enabled here.

Existing methodological foundations (no novelty claim for voting itself):
- https://pmc.ncbi.nlm.nih.gov/articles/PMC6056197/
- https://pmc.ncbi.nlm.nih.gov/articles/PMC10238854/

The proposed paper question is whether policy-value-trained heterogeneous shared,
partially pooled and unshared DTR learners improve finite-sample terminal value
relative to equal voting and selecting one learner. Real-data analysis requires
the separate feasibility review; simulation is not clinical validation.
