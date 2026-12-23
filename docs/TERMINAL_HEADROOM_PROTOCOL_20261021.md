# Can combining learners beat the best one? Headroom screen protocol

Date: 2026-10-21. Status: **prospective protocol, written before any code or
outcome of this screen exists**. Research only: fictional, disease-agnostic
methods benchmark in the professor's simple design. No serving, clinical or
breast-cancer claim. Planned modules: `estimation/terminal_headroom.py` and
`feedback/terminal_headroom.py`; tests in `tests/test_terminal_headroom.py`.

## Why this screen, and what it gates

The professor's main gate before real data is that a weighted combination of
learners makes better decisions than any individual learner. The terminal track
already implements the professor's design (B24 benefit, decisions at months
0/6/12/18, no death or censoring, N = 1,000, a weighted vote over seven Q
learners). Its [independent evaluation](TERMINAL_ENSEMBLE_INDEPENDENT_RESULTS_20261017.md)
shows the vote ignores poor learners but never beats the best one: it trails the
per-world best learner by 0.006-0.010 in five of six worlds and ties in the
sixth. The [revision's headroom diagnostic](TERMINAL_ENSEMBLE_REVISION_RESULTS_20261017.md)
explains why: even vote weights chosen with the simulator's truth beat the best
base learner by at most 0.002 in seven of eight worlds (0.035 in stage
specialists). A global vote over correlated learners' binary choices has almost
nothing to gain.

This screen asks the prior question for two changes, before anyone learns
weights from data:

> With weights chosen using the simulator's truth, can (a) stacking the
> learners' estimated treatment contrasts instead of their votes, and (b) a
> more diverse learner library, produce decisions measurably better than the
> best single learner in any world?

If no simulator-chosen combination clears the margin, no data-learned weighting
of that family can, and a learned-weight study would be wasted. If one does, the
screen says which family and worlds a prespecified learned-weight study should
target. Simulator-chosen weights are **not deployable**; they bound what a
family can represent, nothing more.

## World and data (unchanged from the terminal track)

- Worlds: the six of `terminal-benefit-v1` (shared, stage-varying, nonlinear,
  complementary, delayed, near ties) and the two of `terminal-revision-v1`
  (stage specialists, region specialists). No new world is added, so no world
  is tuned to the methods screened here.
- Visits at months 0/6/12/18/24; decisions at the first four; two actions;
  known uniform randomization; outcome B24, higher is better; no death,
  censoring or intermediate reward.
- Training cohorts of N = 1,000; **20 independently seeded datasets per world**,
  160 in all.
- Exact optimal value per world from the existing finite-state recursion.

## Learner library

**Original seven**, fitted exactly as in the terminal track:
`q_stage_X`, `q_shared_X`, `q_stage_Y`, `q_shared_Y`, `q_pooled_Y`,
`q_nonlinear`, `q_forest`.

**Four additions**, chosen to make different errors rather than to be better
individually:

| Learner | Specification | Why it differs |
| --- | --- | --- |
| `q_shared_nonlinear` | Existing `fit_learner`, `Spec(kind="shared", tailoring="nonlinear")` | Quadratic contrast shared across stages: a bias-variance trade the stage-specific quadratic lacks |
| `q_pooled_nonlinear` | Existing `fit_learner`, `Spec(kind="pooled", tailoring="nonlinear")`, stage-departure penalty 50 | Partial pooling of the quadratic contrast |
| `q_boost` | Backward stage-specific Q with `HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=20, l2_regularization=1.0, early_stopping=False, random_state=seed+t)` on the five history features plus action | A second nonlinear method with different inductive bias from the forest |
| `dr_forest` | Backward DR-learner (below) | Models the treatment contrast directly instead of through outcome regression |

`dr_forest` at stage t, working backward from the stage-3 pseudo-outcome
`P_3 = B24`:

1. Outcome model `mu_t(h, a)`: stage-specific linear Q with Y tailoring, fitted
   to `P_t` by two-fold cross-fitting within the training data.
2. AIPW contrast with the known propensity 0.5:
   `phi = mu_t(h,1) - mu_t(h,0) + 2A(P_t - mu_t(h,1)) - 2(1-A)(P_t - mu_t(h,0))`.
3. Contrast model `tau_t(h)`: the pinned forest recipe (`forest_regressor`)
   regressing `phi` on the five history features.
4. Decision: action 1 when `tau_t(h) > 0`. Values for stacking:
   `Q(h,0) = mu_t(h,0)`, `Q(h,1) = mu_t(h,0) + tau_t(h)`.
5. Continuation: `P_(t-1) = mu_t(h,0) + max(tau_t(h), 0)`.

New learners are implemented in the new estimation module. `terminal_ensemble.py`
and every frozen study module stay unchanged. A learner that fails to fit in a
dataset is recorded and the dataset's families are evaluated without it; the
failure counts against that learner in the report.

## Combination families

All families decide per patient and stage from the fitted learners' values on
the same history. The fitted learners are shared across families within a
dataset.

| Family | Rule | Weights |
| --- | --- | --- |
| **Base** | Each single learner | Vertex |
| **Vote-7** | Weighted vote of the original seven's actions (the earlier diagnostic, reproduced) | One simplex vector for all stages |
| **Vote-11** | Weighted vote of all eleven learners' actions | One simplex vector |
| **Stack-7** | Action 1 when `sum_k w_k (Q_k(h,1) - Q_k(h,0)) > 0` over the original seven | One simplex vector |
| **Stack-11 (primary)** | The same over all eleven | One simplex vector |
| **Stage-stack-11** | The same with a separate vector per stage | Four simplex vectors |

Contrasts are combined in their native benefit units; every learner estimates
the same quantity on the same scale. Restricting weights to the simplex loses
nothing for a sign decision, because the sign is invariant to positive scaling.
An exact zero combined contrast or vote tie chooses action 0.

The 2 x 2 of library (7 or 11) by rule (vote or stack) separates what diversity
buys from what the combining rule buys. Stage-stack-11 is a ceiling diagnostic;
the professor's design is one global weighting.

## Simulator-chosen weights

**Candidate bank**, fixed before outcomes, for K learners: the K vertices; equal
weights; every pair at (0.25, 0.75), (0.5, 0.5) and (0.75, 0.25); every triple at
equal thirds; and 512 Dirichlet(1) draws from the dataset's `weights` stream.
K = 11 gives 854 vectors; K = 7 gives 618. The bank contains every base learner,
so each family includes the best single learner as a candidate.

**Stage-specific search** (Stage-stack-11): start from the selected Stack-11
vector at every stage; then, for stages 3, 2, 1, 0 in turn, replace that stage's
vector with the best bank vector while holding the other stages fixed; make two
passes. This is a coordinate search over a finite bank, not the family's exact
optimum.

**Selection and assessment.** For each dataset, draw two independent particle
trees from the simulator: 8,000 selection particles and 8,000 assessment
particles. Each particle carries all 16 binary action paths with shared draws
(`particle_tree` from the revision study), so every policy's outcome is exact
for that particle and comparisons are paired. Within each family, choose the
vector with the highest mean B24 on the selection particles, and choose the best
single learner the same way. Score both on the assessment particles only, so
selection optimism does not enter the headroom estimate.

## Quantities

For family F in a dataset:

- **Headroom** `H_F = V_assess(best F vector) - V_assess(best single learner)`,
  where both were chosen on the selection particles. The best single learner
  comes from the same library as F: the original seven for Vote-7 and Stack-7,
  all eleven for the other families.
- **Gap closed** `H_F / (V_optimal - V_assess(best single learner))`, reported
  where the denominator exceeds 0.005.
- **Library effect**: the best single learner among eleven minus the best among
  the original seven. A better new learner is not a combining gain.
- **Diversity**: mean pairwise action disagreement and mean pairwise contrast
  correlation among learners at stage 0 on the assessment particles, for the
  original seven and for all eleven.
- **Weight concentration** of each selected vector: the number of learners with
  weight above 0.05, and its entropy.

Per world: mean over the 20 datasets with between-dataset Monte Carlo SE, and
the number of datasets with `H_F > 0.005`. Worlds are not averaged into a
population effect.

## Decision rule (fixed now)

The margin is **0.01 benefit units**, the scale of the current ensemble's
shortfall and the illustrative gain used in earlier sizing. It is a synthetic
margin, not a clinical one.

- **GO** for a learned-weight study of family F when, in at least one world,
  mean `H_F >= 0.01` and mean `H_F - 2 x MCSE > 0`.
- **Broad GO** when that holds in at least three of the eight worlds; a
  narrower GO signals a niche method and is reported as such.
- **NO-GO** for F when no world meets the GO condition. No learned-weight study
  of F follows. The result goes to the professor with the library and world
  design as the next questions, not a new selector.

If several families qualify, the learned-weight study targets the qualifying
global family with the largest minimum headroom across its GO worlds;
Stage-stack-11 alone qualifies only a stage-specific follow-up, which needs the
professor's agreement because it departs from one global weighting.

## Predictions, written before any run

Evaluated mechanically by `predictions()`. Failures are retained and reported.

- **P1 (reproduction)** Vote-7 headroom is below 0.005 in all six original
  worlds, reproducing the revision's diagnostic.
- **P2** Stack-7 headroom exceeds Vote-7 headroom (mean paired difference > 0)
  in at least four of eight worlds.
- **P3** Mean pairwise stage-0 action disagreement is higher among the eleven
  learners than among the original seven, in every world.
- **P4** Stage-stack-11 meets the GO condition in the stage-specialist world.
- **P5** Stack-11 meets the GO condition in at least one world.
- **P6** In the shared and nonlinear worlds, every family's headroom is below
  0.005: one correctly specified learner already exists there.

## Design, seeds and integrity

- Seeds are SHA-256 derived from
  `terminal-headroom-v1/{phase}/{world}/{replicate}/{role}` with roles `train`,
  `fit`, `weights`, `selection` and `assessment`. Phases: `fixture` (tests
  only) and `screen`. Both are disjoint from every earlier namespace.
- Environment: the pinned `terminal-research` extra (numpy 1.26.4, scipy
  1.13.1, scikit-learn 1.6.1) on Python 3.9 or 3.11, never 3.12+. One BLAS/OMP
  thread per worker.
- The runner archives source identity, configuration and this protocol's hash,
  refuses to overwrite an output root, and resumes only with an identical source
  and configuration. Failed datasets stay in the denominator and are listed; no
  seed is replaced.
- Numerical checks: particle-tree values of the exact optimal policy agree with
  the exact optimal value within 3 Monte Carlo SE; each base learner's
  assessment value from the vectorized evaluator equals that of a direct
  policy evaluation on the same particles.
- Planned command, after implementation and fixture tests:

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_headroom --output-dir artifacts/terminal-headroom-v1 --jobs 8
```

Runtime is estimated at under an hour with 8 workers and is measured in the
fixture run before the screen starts.

## Required tests before the screen

- Stack with one learner reproduces that learner's actions; vote with one
  learner likewise.
- Positive rescaling of a weight vector never changes stacked actions.
- The bank contains all vertices, and its size matches the stated formula.
- `dr_forest` recovers the sign of a known contrast in a one-stage fixture with
  known propensity; its pseudo-outcome has the correct expectation under the
  fixture's truth.
- Particle-tree evaluation equals direct rollout for a fixed policy on the same
  draws.
- No learner or combiner receives simulator truth; the selection and assessment
  streams are only reachable from the feedback module.
- The frozen terminal modules and their pinned artifacts are unchanged.

## What this screen does not establish

- That weights learned from data reach the measured headroom. That is the next
  study's question, with its own protocol, fresh seeds and sizing (the earlier
  planning estimate was about 173 datasets per world to detect 0.01).
- The exact optimum of any family; the bank and coordinate search give lower
  bounds.
- Anything beyond these eight fictional worlds at N = 1,000, or anything about
  breast cancer, real data or clinical use.

## Relation to other work

This screen follows the professor's direction for the build phase: a simple
world, a continuous benefit at 24 months, N = 1,000, and one treatment from a
weighted combination of learners. The mechanistic
[breast virtual-population draft](BREAST_VIRTUAL_POPULATION_PROTOCOL_20261021.md)
is parked under that direction; this screen does not depend on it.
Methodological background:
[Super-learning of an optimal dynamic treatment rule](https://pmc.ncbi.nlm.nih.gov/articles/PMC6056197/)
and [The optimal dynamic treatment rule superlearner](https://pmc.ncbi.nlm.nih.gov/articles/PMC10238854/),
which distinguish contrast-based (blip) from vote-based combination.
