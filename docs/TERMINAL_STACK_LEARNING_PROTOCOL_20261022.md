# Do learned stacking weights beat every single learner? Protocol

Date: 2026-10-22. Status: **prospective protocol, written before any code or
outcome of this study exists**. Research only: fictional, disease-agnostic
worlds in the professor's simple design. No serving, clinical or breast-cancer
claim. Planned modules: `estimation/terminal_stack.py` and
`feedback/terminal_stack.py`; tests in `tests/test_terminal_stack.py`.

## Why this study, and what it decides

The professor's gate before real data is that a weighted combination of
learners makes better decisions than any individual learner. The
[headroom screen](TERMINAL_HEADROOM_RESULTS_20261022.md) showed that, with
weights chosen using simulator truth, stacking eleven learners' treatment
contrasts (Stack-11) beats the best single learner by 0.022-0.060 benefit units
in four of eight worlds, and gains nothing in the other four. By the dated
[tie-break amendment](TERMINAL_HEADROOM_AMENDMENT_20261022.md), the learned-weight
study targets Stack-11.

Simulator-chosen weights are not available in practice. This study asks:

> When Stack-11's weights are learned from N = 1,000 observed patients by
> cross-validation, does it make better decisions than every individual learner
> in the worlds where combining has room, and no worse decisions in the worlds
> where it does not?

Passing all eight prespecified hypotheses below meets the professor's gate in
this simulation framework. It does not by itself authorize real-data analysis,
which also needs the breast protocol's clinical decisions and data access.

## World and data (unchanged from the screen)

- The eight worlds of the screen: four where Stack-11 had headroom (nonlinear,
  complementary, stage specialists, region specialists; the **GO worlds**) and
  four where it had none (shared, delayed, near ties, stage-varying; the
  **no-harm worlds**).
- Visits at months 0/6/12/18/24; decisions at the first four; two actions; known
  uniform randomization; outcome B24, higher is better; no death, censoring or
  intermediate reward.
- Training cohorts of N = 1,000; **210 independently seeded datasets per world**,
  1,680 in all (sizing below).

## Learners

The same eleven learners as the screen, fitted by
`estimation/terminal_headroom.fit_library` without change: the original seven
(`q_stage_X`, `q_shared_X`, `q_stage_Y`, `q_shared_Y`, `q_pooled_Y`,
`q_nonlinear`, `q_forest`) and the four additions (`q_shared_nonlinear`,
`q_pooled_nonlinear`, `q_boost`, `dr_forest`). If a learner fails to fit in any
fold or in the full fit of a dataset, it is excluded from that dataset's banks
everywhere, the failure is recorded, and it counts against that learner.

## Methods

**Primary: learned Stack-11 (cross-validated argmax).**

1. Bank: the screen's 854-vector bank for eleven learners (vertices first),
   drawn from this study's `weights` stream.
2. Scores: two repeats of five-fold patient-level cross-validation, each repeat
   with its own shuffle from the `folds` stream. In each fold, fit the eleven
   learners on the training folds; compute every candidate's stacked actions
   (sign of the weighted contrast sum) for training and held-out patients at
   each stage; and score each candidate on the held-out patients with
   policy-specific fitted-Q evaluation plus sequential augmentation, using the
   known propensity 0.5 (the terminal track's `score_actions`). Each candidate's
   score is its held-out mean, averaged over the two repeats.
3. Selection: the candidate with the highest score; exact ties choose the lowest
   index, which favors single learners.
4. Deployment: refit the eleven learners on all 1,000 patients and apply the
   selected weights. The cross-validated score is a training criterion, not
   evidence of performance.

**Secondary: one-SE Stack-11.** The same scores, with the selected candidate
maximizing its paired held-out gain over the cross-validated single learner
minus one paired standard error; if no candidate exceeds the single learner, the
single learner is kept. This is the revision study's regularization, applied to
stacking.

**Attainable comparators**, all refit on the full 1,000 patients:
each of the eleven learners; the **cross-validated single learner** (the best
vertex by the same scores); the equal-weight stack; and learned Vote-11 and
Vote-7 (the same procedure with weighted votes over the 854- and 618-vector
banks).

**References, not attainable:** the simulator-chosen Stack-11, chosen on 8,000
selection particles as in the screen, and the exact optimal value.

## Evaluation

Each dataset draws one assessment particle tree of 8,000 particles. Every
policy is valued on the same particles along its exact action paths, so all
comparisons are paired. A separate 8,000-particle selection tree serves only
the simulator-chosen reference.

## Primary endpoint and hypotheses

For world w, let k*_w be the single learner with the highest mean assessment
value across that world's completed datasets, chosen after the run. It is the
hardest fixed comparator. Choosing it as the maximum of eleven means
biases the comparator upward, which makes every test below conservative. For
dataset i, the paired difference is

`d_i = V_i(learned Stack-11) - V_i(k*_w)`, and `Delta_w` is its mean.

- **Superiority**, in each GO world: H0 `Delta_w <= 0` against H1 `Delta_w > 0`.
- **Non-inferiority**, in each no-harm world, margin 0.01: H0
  `Delta_w <= -0.01` against H1 `Delta_w > -0.01`.

Each test is a one-sided paired t-test with R - 1 degrees of freedom. The eight
p-values are adjusted by Holm's procedure at familywise one-sided alpha 0.05.

**Gate: passes only if all eight null hypotheses are rejected.** Failed datasets
stay in the denominator; if more than 1% of a world's datasets fail, its
hypothesis is not rejected and the gate fails. The 0.01 margin is synthetic,
the same as the screen's, not a clinical one.

## Secondary quantities

Per world, with between-dataset MCSE:

- Paired differences of learned Stack-11 against each learner, the
  cross-validated single learner, the equal stack, learned Vote-11 and learned
  Vote-7.
- **Learning loss**: simulator-chosen Stack-11 minus learned Stack-11, and the
  fraction of the screen's Stack-11 headroom realized.
- Oracle regret of every policy.
- Loss tail: share of datasets with `d_i < -0.02` and `d_i < -0.05`, and the
  worst `d_i`.
- Weight behavior: how often the selected vector is a vertex, its number of
  learners above 0.05, and the most-weighted learners.
- Selection optimism: the selected candidate's cross-validated score minus its
  assessment value.
- The same quantities for one-SE Stack-11.

## Predictions, written before any run

Evaluated mechanically by `predictions()`. Failures are retained and reported.

- **Q1** Learned Stack-11 beats learned Vote-11 (mean paired difference > 0) in
  all four GO worlds.
- **Q2** Learning realizes at least half of the screen's Stack-11 headroom in at
  least two of the four GO worlds.
- **Q3** In each no-harm world, fewer than 10% of datasets have `d_i < -0.02`.
- **Q4** One-SE Stack-11 has a lower `d_i < -0.02` frequency than learned
  Stack-11 in every no-harm world, and a smaller mean gain in every GO world.
- **Q5** The selected candidate's cross-validated score exceeds its assessment
  value on average in every world.

## Sizing

Sizing uses the screen's paired variability, inflated for weight learning, and
the variability earlier learned-weight methods actually showed.

- **Planning SD per world**: the larger of twice the screen's per-dataset SD of
  Stack-11 headroom, and the largest per-dataset SD of a learned global-weight
  method against a fixed comparator in earlier studies (the revision study's
  repeated and regularized votes against the selected single learner, and the
  original ensemble against the world's best fixed learner where that world was
  run).
- **Planning effect**: in GO worlds, half the screen's Stack-11 headroom (the
  revision study lost 0.004-0.020 to weight learning); in no-harm worlds, a true
  difference of 0 against the 0.01 margin.
- **Requirement per world**: `n = ceil(((z(1 - 0.05/8) + z(0.90)) x SD / effect)^2)`,
  one-sided Bonferroni alpha 0.00625 (conservative for Holm) and 90% power;
  `z` total 3.7793.

| World | Screen headroom | Screen SD | Earlier learned SD | Planning SD | Planning effect | n | Power at R = 210 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nonlinear | 0.0216 | 0.0136 | 0.0000 | 0.0271 | 0.0108 | 90 | 0.9995 |
| Complementary | 0.0603 | 0.0220 | 0.0316 | 0.0440 | 0.0302 | 31 | 1.0000 |
| Stage specialists | 0.0270 | 0.0090 | 0.0509 | 0.0509 | 0.0135 | 203 | 0.9117 |
| Region specialists | 0.0315 | 0.0151 | 0.0000 | 0.0303 | 0.0157 | 53 | 1.0000 |
| Shared | 0.0005 | 0.0011 | 0.0173 | 0.0173 | 0.0100 | 43 | 1.0000 |
| Delayed | 0.0000 | 0.0000 | 0.0280 | 0.0280 | 0.0100 | 113 | 0.9962 |
| Near ties | 0.0007 | 0.0016 | 0.0112 | 0.0112 | 0.0100 | 18 | 1.0000 |
| Stage-varying | 0.0030 | 0.0033 | 0.0134 | 0.0134 | 0.0100 | 26 | 1.0000 |

Earlier learned SDs of zero in nonlinear and region specialists reflect earlier
learned votes that always chose the same single learner; the screen's inflated
SD governs there. Stage specialists needs the most datasets (203). **R = 210 per
world** gives every test at least 91% power and the strict eight-hypothesis gate
a joint power of **0.908** at the planning effects. Datasets are independent
across worlds, so joint power is the product.

Inputs, pinned by SHA-256:

- Screen summary `artifacts/terminal-headroom-v1/summary.json`:
  `a0f420fd3796bb0b91192696ac9d19e8962f6b1ab2401587a11d783fabe2b432`.
- Revision independent summary
  `artifacts/terminal_revision_20261017/study/independent/summary.json`:
  `bb44282c0f058eb1c1367fc47e61718cce2f0b6884adc3338c5dc6ba7cb96119`.
- Original ensemble summary `artifacts/terminal_confirmation_20261017/summary.json`:
  `23a8bf8e5dbb0a718af87d5890f2024a8ef4f2fd870bb8042148ef8aa10c7cfb`.

The feedback module's `plan_sizes()` must reproduce this table from those files,
and the runner must refuse to start if their hashes differ or the table does
not match.

## Design, seeds and integrity

- Seeds are SHA-256 derived from
  `terminal-stack-learning-v1/{phase}/{world}/{replicate}/{role}`, with roles
  `train`, `fit`, `folds`, `weights`, `selection` and `assessment`. Phases:
  `fixture` (tests and the runtime fixture) and `study`. Both are disjoint from
  every earlier namespace, including the screen's.
- The estimation module reads observed trajectories only. Simulator truth,
  particle trees and reference values are reachable only from the feedback
  module, after every fit and selection in a dataset is complete.
- Every held-out score comes from learners and nuisance regressions fitted
  without that patient; this is asserted, and fold provenance and a hash of the
  patient-level scores are stored.
- Numerical checks per dataset, as in the screen: the exact optimal policy's
  particle-tree value lies within 3 Monte Carlo SE of its exact value, and the
  vectorized evaluator equals direct policy evaluation for every learner and for
  the learned Stack-11.
- The runner archives source identity, configuration, this protocol's hash and
  the sizing inputs' hashes; it refuses to overwrite an output root and resumes
  only with an identical source and configuration. No seed is replaced.
- Environment: the pinned `terminal-research` extra on Python 3.9 or 3.11, never
  3.12+, one BLAS/OMP thread per worker. Run detached, from a worktree at the
  frozen commit.
- Runtime is estimated at 4-5 minutes per dataset, about 15-18 hours on 8
  workers or 9-10 hours on 14. It is measured in a fixture run (one dataset
  per world, fixture seeds) before launch; that run's outcomes are not
  inspected beyond integrity and timing.

## Required tests before the study

- With one learner, or vertex weights, learned Stack-11 reproduces that
  learner's actions.
- Held-out scoring is patient-disjoint, and corrupting the disjointness raises.
- With an oracle-quality learner library on a fixture, cross-validated
  selection picks a candidate whose true value is within Monte Carlo error of
  the bank's best.
- The one-SE rule keeps the single learner when no candidate clears one paired
  standard error.
- `plan_sizes()` reproduces the sizing table and R = 210 from the pinned inputs.
- Holm adjustment and the gate logic give the prespecified answers on synthetic
  p-values, including the more-than-1%-failures rule.
- Seed namespaces are disjoint from the screen's and every earlier study's.
- The frozen terminal and headroom modules, and the screen's stored artifacts,
  are unchanged.

## What this study does not establish

- Anything beyond these eight fictional worlds at N = 1,000, or any claim about
  breast cancer, real data or clinical use.
- Calibrated uncertainty for individual recommendations; the professor deferred
  it, and this study measures overall decision quality only.
- That the gate's result transfers to worlds unlike these, to other sample
  sizes, or to observational assignment with unknown propensities.

## Relation to other work

This study follows the professor's build-phase direction: a simple world, a
continuous benefit at 24 months, N = 1,000, and one treatment from a weighted
combination of learners, judged against every individual learner. It reuses the
screen's learners and evaluator unchanged and depends on the dated amendment for
its choice of Stack-11. Methodological background:
[Super-learning of an optimal dynamic treatment rule](https://pmc.ncbi.nlm.nih.gov/articles/PMC6056197/)
and [The optimal dynamic treatment rule superlearner](https://pmc.ncbi.nlm.nih.gov/articles/PMC10238854/).
