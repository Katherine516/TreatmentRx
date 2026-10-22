# Terminal ensemble revision: diagnostic and development protocol

Research only. Written before running revision experiments. The v1 independent
study, its frozen worktree, source, manifest, seeds and output store are immutable
inputs, not tuning data. No serving imports, clinical promotion or email sending.

## Order and scientific target

1. Preserve v1; independently verify its completed store when available.
2. Measure representation versus weight-learning headroom on fresh development
   datasets. Fit policies using observed data only. Choose a simulation-only
   candidate on one counterfactual sample and assess it on another. This is a
   finite-Monte-Carlo diagnostic, not an exact upper bound or deployable method.
3. Deduplicate voting functions, include both action tie rules, save patient-level
   scores/proposals, and compare unpenalized and stability-penalized optimization.
4. Fit honest backward continuation-aligned voting and contrast combinations.
5. Retain all six original worlds; add stage- and region-specialist stress worlds.
   Freeze the implementation before independent revision evaluation.

The target remains E[B24 under a four-decision policy], with visits at months
0/6/12/18/24, continuous higher-is-better benefit, two randomized actions, no death
or missingness. N=1,000 is primary; N=500/2,000 are separate sensitivities.
All numerical values describe fictional patients, not a disease or clinical MCID.

## Global voting comparison

The seven original learners remain unchanged. Enumerate all 128 possible binary
proposal vectors to deduplicate vote functions exactly, including both tie rules.
Keep the original 103-vector search as a separately identified v1 comparator.
Two independently shuffled five-fold partitions provide repeat-averaged scores.
Each patient's complete trajectory remains in one fold. Every fold refits the
base learners and policy-specific outcome regressions without held-out patients.
Final base learners are refit on the complete development cohort.

Prespecified primary global revision: maximize paired OOF gain over the
repeat-averaged selected single minus one empirical paired-score standard error.
The single learner remains available. This is a regularization heuristic, NOT a
confidence bound, clinical recommendation gate, or valid post-selection interval.
Report unpenalized and repeated-selected-single controls. No coefficient tuning
against independent rollouts. Fold score differences, proposals, actions,
refit disagreement and policy weights are retained, not just hashes.

## Honest backward alternatives

One seeded, disjoint split: 50% outcome-regression core, 10% global-anchor
selection, and 10% for each of four stage-specific weight fits. At each backward
stage, candidates share the same learned future ensemble. Current-stage weight
patients occur in neither the core nor any later-stage/anchor fitting block.
They are never reused to refit the final stage models. This deliberately spends
sample size to make continuation leakage impossible; compare its efficiency
cost, rather than describe it as equivalent to full-cohort cross-fitting.

Stage-specific and forest candidates regress common terminal-continuation
targets. Shared and partially pooled candidates pool the remaining stages under
that same future policy. Stage evaluation uses sequential augmented suffix
returns with known assignment probabilities. Vote combinations and weighted
terminal-benefit contrasts are separate complete algorithms, each learned
backward. The stage objective subtracts one paired-score SE relative to the
global anchor and a prespecified 0.01 times L1 distance from its weights.
The latter is an engineering regularizer in synthetic benefit units, not an MCID.

Contrast combinations are allowed only inside this shared-continuation family;
the original learners' different greedy-continuation Q scores are never averaged.
Each method still returns exactly one feasible action. Patient-specific weights
are deferred until stage-specific performance is demonstrated.

Stage-wise tuning averages conditional suffix value over randomized observed
histories. With a restricted weight family this is not guaranteed to maximize
the value under the earlier stages' eventual history distribution. Only the
independent complete-policy comparison judges overall performance. Honest
validation does not confer unrestricted dynamic-programming optimality.

## Evaluation and provenance

Separate SHA-256 seed namespaces: fixture, development, sensitivity, independent;
roles additionally separate training, folds, search, forest, headroom selection,
final evaluation and diagnostic profiles. No v1 seed function is used.
Independent final rollouts use common exogenous draws across policies. A binary
action tree batches all candidate policies without substituting mean states.
Validate it against the original rollout and explicit enumeration.

Initial development screen: 4 training datasets per world (32 total), N=1,000,
5 folds, 2 repeats, 8,000 headroom-selection patients and 4,000 independent
evaluation patients per fit. Sensitivity screen: 2 datasets per world at each of
N=500 and N=2,000 (32 total). These are diagnostic screens, not efficacy evidence.
Independent revision evaluation: prespecified 20 datasets per world (160 total),
same primary N and evaluation size. Its purpose is replicated estimation, not
automatic proof of superiority. Report Monte Carlo precision and calculate the
replicate requirements for an illustrative 0.01-unit improvement at 80% power,
with familywise 5% across eight worlds. Do not add replications after inspecting
independent results to obtain significance. A fully powered paper study remains
a separately reviewed design if required replication exceeds this screen.

Primary revised method is stability-penalized global voting, fixed before any
revision results. Backward vote/contrast are secondary methodological comparisons.
Always compare with the v1 OOF-selected single, repeat-selected single, v1 vote,
equal vote, every base learner and the oracle. Do not pick a new primary method
after seeing this screen. No automatic claim of novelty or superiority.

Save immutable manifest, source/environment hashes, resumable per-dataset records,
compressed patient audits, failures, paired differences, oracle regrets, raw
headroom candidate values and checksums. Failed datasets remain in denominators.
Require complete numerical checks for a qualified study. Report all scenarios,
including negative findings; retain unresolved headroom when Monte Carlo noise
prevents distinguishing representation from optimization limits.

Predictions: regularization may reduce damaging policy changes but may also miss
real gains; backward alignment may improve policy construction but lose value
through smaller fitting blocks; neither nonlinear effects nor a scenario named
specialist guarantees that the fitted learner library is complementary.

Methodological references:
- https://pmc.ncbi.nlm.nih.gov/articles/PMC6056197/
- https://pmc.ncbi.nlm.nih.gov/articles/PMC10238854/
