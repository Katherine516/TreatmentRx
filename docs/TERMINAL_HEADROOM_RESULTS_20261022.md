# Can combining learners beat the best one? Headroom screen results

Date: 2026-10-22. Protocol: [TERMINAL_HEADROOM_PROTOCOL_20261021.md](TERMINAL_HEADROOM_PROTOCOL_20261021.md),
committed as `cb32796` before any code or outcome existed. Implementation
`8689b14`; the screen ran from a clean worktree at that commit. One post hoc
change, to the tie-break that picks the next study's family, is recorded in
[TERMINAL_HEADROOM_AMENDMENT_20261022.md](TERMINAL_HEADROOM_AMENDMENT_20261022.md).
Research only: fictional, disease-agnostic worlds in the professor's simple
design. No serving, clinical or breast-cancer claim.

**Every weight here was chosen with the simulator's truth.** The numbers bound
what each combination family can represent with these fitted learners. They are
not achievable performance: weights learned from data may fall short, and that
is the next study's question.

## Completion and integrity

- **160/160 datasets complete, zero failures**: eight worlds x 20, N = 1,000.
  No learner failed to fit in any dataset.
- Every numerical check passes in every dataset: the exact optimal policy's
  particle-tree value lies within 3 Monte Carlo SE of its exact value, and each
  learner's value from the vectorized evaluator equals a direct policy
  evaluation on the same particles.
- Runtime: 89 minutes wall clock with 8 workers; 262 s per dataset on average
  (maximum 584 s) against the fixture's 162 s, so the protocol's "under an
  hour" estimate was missed. Other work was probably competing for the machine;
  the cause was not checked.

## Verdicts

The margin is 0.01 benefit units. GO requires a mean headroom of at least 0.01
and more than two between-dataset MCSEs in a world; broad GO requires that in at
least three of eight worlds.

| Family | GO worlds | Verdict |
| --- | --- | --- |
| Vote-7 | stage specialists | GO (narrow) |
| Vote-11 | complementary, stage specialists, region specialists | Broad GO |
| Stack-7 | nonlinear, complementary, stage specialists, region specialists | Broad GO |
| **Stack-11 (primary)** | nonlinear, complementary, stage specialists, region specialists | **Broad GO** |
| Stage-stack-11 | nonlinear, complementary, stage specialists, region specialists | Broad GO |

The prespecified tie-break selects Vote-7 for the next study, because it takes
each family's minimum over its own GO worlds and so rewards qualifying in fewer
worlds. By the dated amendment, the learned-weight study targets **Stack-11**.

## Headroom by world

Mean over 20 datasets of assessment value minus the best single learner's, both
chosen on separate selection particles. Parentheses: between-dataset MCSE.
Brackets: datasets with headroom above 0.005. A star marks a GO world. Stack-7
and Vote-7 are measured against the best of the original seven; the other
families against the best of all eleven.

| World | Vote-7 | Vote-11 | Stack-7 | **Stack-11** | Stage-stack-11 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Complementary | +0.0051 (0.0023) [5] | +0.0471 (0.0032) [20]* | +0.1072 (0.0088) [20]* | **+0.0603 (0.0049) [20]*** | +0.0685 (0.0049) [20]* |
| Stage specialists | +0.0835 (0.0099) [19]* | +0.0386 (0.0024) [20]* | +0.1401 (0.0083) [20]* | **+0.0270 (0.0020) [20]*** | +0.0587 (0.0035) [20]* |
| Region specialists | +0.0000 (0.0000) [0] | +0.0294 (0.0027) [20]* | +0.0531 (0.0053) [20]* | **+0.0315 (0.0034) [20]*** | +0.0503 (0.0047) [20]* |
| Nonlinear | +0.0000 (0.0000) [0] | +0.0080 (0.0015) [12] | +0.0173 (0.0029) [16]* | **+0.0216 (0.0030) [17]*** | +0.0219 (0.0030) [17]* |
| Stage-varying | +0.0013 (0.0006) [3] | +0.0018 (0.0007) [4] | +0.0032 (0.0009) [5] | +0.0030 (0.0007) [5] | +0.0052 (0.0010) [8] |
| Near ties | +0.0002 (0.0001) [0] | +0.0002 (0.0001) [0] | +0.0008 (0.0004) [1] | +0.0007 (0.0004) [1] | +0.0036 (0.0009) [5] |
| Shared | +0.0001 (0.0001) [0] | +0.0001 (0.0001) [0] | +0.0004 (0.0002) [0] | +0.0005 (0.0003) [0] | +0.0010 (0.0003) [0] |
| Delayed | 0.0000 (0.0000) [0] | 0.0000 (0.0000) [0] | 0.0000 (0.0000) [0] | 0.0000 (0.0000) [0] | -0.0000 (0.0000) [0] |

## Where the gains come from

Mean assessment value (B24) and the exact optimal value:

| World | Best of 7 | Best of 11 | Stack-7 | Stack-11 | Stage-stack-11 | Optimal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Complementary | 0.697 | 0.793 | 0.804 | 0.853 | 0.861 | 0.863 |
| Stage specialists | 1.175 | 1.302 | 1.315 | 1.329 | 1.361 | 1.359 |
| Region specialists | 1.265 | 1.350 | 1.318 | 1.381 | 1.400 | 1.427 |
| Nonlinear | 1.462 | 1.467 | 1.479 | 1.489 | 1.489 | 1.496 |
| Stage-varying | 1.273 | 1.274 | 1.277 | 1.277 | 1.279 | 1.279 |
| Near ties | 0.024 | 0.025 | 0.025 | 0.026 | 0.028 | 0.038 |
| Shared | 1.021 | 1.021 | 1.021 | 1.021 | 1.022 | 1.024 |
| Delayed | 0.703 | 0.703 | 0.703 | 0.703 | 0.703 | 0.700 |

Assessment values carry particle noise of order 0.01, so a value can sit at or
slightly above the exact optimum (stage specialists, delayed).

- **Voting was the bottleneck.** With the same seven learners, Stack-7 gains
  0.017-0.140 over the best single learner in four worlds; Vote-7 gains only in
  stage specialists.
- **The library also matters, separately.** The best single learner among
  eleven beats the best of the original seven by +0.096 (complementary), +0.127
  (stage specialists) and +0.085 (region specialists), and by at most +0.005
  elsewhere. Gradient-boosted Q is the selected best single learner in 12, 19
  and 17 of those worlds' 20 datasets. This is a better learner, not a combining
  gain.
- **Stacking adds value beyond the best of eleven** in the four GO worlds. As a
  ratio of mean values, Stack-11 closes 74% (nonlinear), 86% (complementary),
  47% (stage specialists) and 41% (region specialists) of the gap from the best
  single learner to the optimum; Stage-stack-11 closes 75%, 98%, 103% and 65%.
  The summary's per-dataset ratio averages are unstable when the gap is small
  (for example 117% in complementary) and are not quoted.
- **Where one learner is already right, nothing is gained.** Shared, delayed,
  near ties and stage-varying stay below the margin in every family. Delayed
  selects `q_stage_X` in 20/20 datasets and stage-varying `q_stage_Y` in 17/20.
- **Which learners the stack uses.** Stack-11 puts weight above 0.05 on about 2
  learners in nonlinear, 3 in complementary, 4 in region specialists and 7 in
  stage specialists. These are fitted combinations chosen with simulator truth,
  not evidence of variable importance or a recipe to hard-code.

## Predictions: 3 of 6 held

Evaluated mechanically from the stored summary.

| | Prediction | Result |
| --- | --- | --- |
| P1 | Vote-7 headroom below 0.005 in all six original worlds | **Failed, narrowly.** Complementary is +0.0051 (MCSE 0.0023); the other five are at most +0.0013 |
| P2 | Stack-7 beats Vote-7 in at least four of eight worlds | **Held** |
| P3 | Eleven learners disagree more than seven at stage 0 in every world | **Failed** in delayed, region specialists and stage-varying |
| P4 | Stage-stack-11 is GO in stage specialists | **Held** (+0.0587) |
| P5 | Stack-11 is GO in at least one world | **Held** (four worlds) |
| P6 | Every family's headroom below 0.005 in shared and nonlinear | **Failed.** Shared holds (at most +0.0010); nonlinear reaches +0.017 to +0.022 |

The P6 failure is the informative one. The nonlinear world was expected to
leave no room because a correctly specified quadratic learner exists, but only
its final-stage contrast is in that basis; earlier stages' continuation is not.

### Diversity

Mean pairwise stage-0 action disagreement and contrast correlation on the
assessment particles, original seven against all eleven:

| World | Disagreement, 7 | Disagreement, 11 | Correlation, 7 | Correlation, 11 |
| --- | ---: | ---: | ---: | ---: |
| Complementary | 0.193 | 0.213 | 0.81 | 0.71 |
| Stage specialists | 0.082 | 0.162 | 0.88 | 0.77 |
| Region specialists | 0.327 | 0.305 | 0.47 | 0.48 |
| Nonlinear | 0.222 | 0.292 | 0.60 | 0.49 |
| Stage-varying | 0.255 | 0.242 | 0.56 | 0.59 |
| Near ties | 0.334 | 0.351 | 0.48 | 0.40 |
| Shared | 0.088 | 0.114 | 0.93 | 0.92 |
| Delayed | 0.042 | 0.039 | 0.86 | 0.81 |

Lower contrast correlation in most worlds shows the added learners err
differently, even where action disagreement did not rise.

## Interpretation

In its representational form, the professor's gate can be passed: one global
weighting of eleven learners' treatment-contrast estimates makes better decisions
than the best single learner in four of eight worlds, by 0.022-0.060 benefit
units, with no world harmed. The earlier finding that the ensemble never beats
the best learner was a property of voting over correlated learners, not of
combining as such.

The remaining question is whether weights learned from N = 1,000 observed
patients reach this headroom. In the earlier revision study, learning vote
weights lost 0.004-0.020 against the simulator-chosen vote in most worlds; a
comparable loss would consume much of Stack-11's 0.022-0.032 headroom in
nonlinear, stage specialists and region specialists, though not complementary's
0.060.

## Next study

A prespecified learned-weight study of **Stack-11**: weights chosen by
cross-validated held-out sequential value on observed data only, compared with
each learner, the cross-validated single learner and equal-weight stacking, in
all eight worlds (the four no-headroom worlds act as no-harm checks). It needs
its own protocol, a fresh seed namespace and sizing from this screen's paired
variability before any outcome exists. The earlier planning estimate of about
173 datasets per world was for a 0.01 gain; the larger effects here should need
fewer, to be computed in that protocol.

## What this screen does not establish

- That data-learned weights reach the measured headroom, or any achievable gain.
- The exact optimum of any family; the bank and coordinate search give lower
  bounds on its headroom.
- Anything beyond these eight fictional worlds at N = 1,000, and anything about
  breast cancer, real data or clinical use.

## Provenance

- Store: `artifacts/terminal-headroom-v1/` (160 records, `summary.json`,
  `protocol.json`, `environment.json`); log `artifacts/terminal-headroom-v1.log`.
- Frozen worktree: `TreatmentRx-headroom-8689b14`, beside the repository, at `8689b14`.
- Source identity SHA-256: `9688b70730970b5fd6656a4ac340451e264ecd0bdef902c506353dd8be861c13`.
- Protocol SHA-256: `d568fc7a957753aa6714daabbce7e81db118b281319fa12e7b1dfa493e874b66`.
- `summary.json` SHA-256: `a0f420fd3796bb0b91192696ac9d19e8962f6b1ab2401587a11d783fabe2b432`.
- Environment: Python 3.9.7, numpy 1.26.4, scipy 1.13.1, scikit-learn 1.6.1.
