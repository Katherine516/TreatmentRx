# Stage sharing: P6 mechanism probe and confirmation sizing. Results

Date: 2026-10-21. Protocol: [TERMINAL_SHARING_PROBE_PROTOCOL_20261021.md](TERMINAL_SHARING_PROBE_PROTOCOL_20261021.md),
committed as `cd838cb` before the run. Research only; development and mechanism
evidence, not confirmation. Primary selector: CV argmax (frozen).

## Completion

- Part A: **84/84** N = 40,000 fits complete; Part B: **480/480** fresh-seed
  datasets complete. Zero failures in either.
- All values exact. Artifact root `artifacts/terminal-sharing-probe-v1/`.

## Predictions: 6 of 6 held

| | Prediction | Result |
| --- | --- | --- |
| Q1 | Fresh seeds reproduce the P6 failure at kappa = 1 | **Held**: +.062 (N 300), +.106 (N 1000) |
| Q2 | Interaction survives at N = 40,000 (kappa .5), absent at kappa 0 | **Held**: +.052; exactly 0 at kappa 0 |
| Q3 | Learners' decisions barely change when x*y is added | **Held**: 95-100% table agreement |
| Q4 | Interaction grows with omitted strength | **Held** at kappa .5 and 1 |
| Q5 | Stage-varying modifier interacts with the same sign | **Held** (larger) |
| Q6 | CV beats sharing in every kappa >= .5 cell | **Held**, all 12 cells |

## The mechanism is structural

At N = 40,000 the learners estimate their population limits, so estimation noise
is gone. Interaction `I = D(kappa, omitted) - D(kappa, 0)`, where `D` is
shared regret minus least-pooled regret:

| kappa | omitted .3 | .6 | .9 | .6, stage-varying |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 | 0 |
| .25 | +.026 | +.048 | +.072 | +.068 |
| .5 | +.029 | +.052 | +.073 | +.106 |
| 1 | +.044 | +.070 | +.110 | +.084 |

With no stage heterogeneity, shared and least-pooled learners make identical
decisions with or without x*y, so the interaction is exactly zero. When the
stages differ, both learners stay almost blind to x*y (95-100% of their
decisions are unchanged), yet the regret gap still grows. The most direct
reading, not separately measured here, is that x*y enlarges the true effects in
the states sharing misclassifies by averaging stage departures, so each of
those errors costs more. The wrong model doesn't make the shared fit worse at
learning; it raises the price of the errors sharing already makes.

So P6 encoded the wrong expectation. The sharing contrast is not invariant to
misspecification: its **direction** is robust (Q6) and its **size** scales with
how large the unmodeled effects are. Confirmation claims are therefore stated
per misspecification setting, not pooled across them.

## Fresh-seed replication (Part B)

Paired mean contrast of CV argmax with sharing (MCSE), and frequency of losses
beyond .02:

| Setting | kappa | N = 300 | loss > .02 | N = 1000 | loss > .02 |
| --- | ---: | ---: | ---: | ---: | ---: |
| No modifier | 0 | -.010 (.003) | .15 | -.004 (.001) | 0 |
| | .25 | +.003 (.002) | 0 | +.003 (.001) | 0 |
| | .5 | +.025 (.006) | 0 | +.052 (.001) | 0 |
| | 1 | +.282 (.014) | 0 | +.329 (.005) | 0 |
| Constant x*y .6 | 0 | +.005 (.008) | .20 | -.001 (.004) | .15 |
| | .25 | -.010 (.005) | **.30** | +.021 (.006) | 0 |
| | .5 | +.049 (.012) | 0 | +.075 (.007) | 0 |
| | 1 | +.344 (.029) | 0 | +.435 (.007) | 0 |
| Stage-varying x*y .6 | 0 | -.004 (.006) | .15 | +.000 (.002) | .10 |
| | .25 | +.042 (.009) | 0 | +.042 (.005) | 0 |
| | .5 | +.105 (.012) | 0 | +.148 (.006) | 0 |
| | 1 | +.365 (.022) | 0 | +.419 (.006) | 0 |

**One cell breaches the accepted loss rate.** With the constant omitted
modifier at kappa = .25, N = 300, CV argmax loses more than .02 to sharing in
6 of 20 fresh datasets (30%); pooled with development it is 9 of 40 (22.5%).
The accepted 15-20% held everywhere else. Under misspecification, near the
crossover and at small N, CV argmax's loss tail is at or above the tolerance.

## Confirmation sizing (computed, not launched)

From 40 planning datasets per cell (20 for stage-varying): H1 (gain) needs
10-17 per cell, so every gain claim is easy to confirm. Two hypotheses bind:

- **H2 non-inferiority** at kappa 0, N = 300 needs **557**. CV argmax costs
  about .008 when sharing is right, close to the .01 margin.
- **H3 loss tail** needs **441** per cell at the planning floor .20, and
  **1,811** in the breaching cell (planning frequency .225 against a .25
  tolerance).

Two allocations, both in `artifacts/terminal-sharing-probe-v1/confirmation_plan.json`
(equal) and computed here (per cell):

| Allocation | Datasets | CPU hours | Wall time, 12 workers |
| --- | ---: | ---: | ---: |
| Equal, as the protocol specified: 1,820 per cell x 24 | 43,680 | ~100 | ~8 h |
| Per cell: each cell's own requirement, minimum 20 | 4,540 | ~5.6 | ~30 min |

Per cell: 1,820 in the breaching cell; 560 at kappa 0, N 300, no modifier; 450
in the other four H3 cells; 20 elsewhere. Testing is per cell either way, so
per-cell allocation gives the same power for each hypothesis. Switching to it
amends the sizing rule, so it needs to be recorded in the confirmation protocol
before launch.

The H3 result in the breaching cell is fragile. If its true loss frequency is
.25 or more, no N confirms the claim, and the fresh 30% suggests it may be.
Whether to keep that cell's tolerance, widen it, or report it as an expected
failure is a decision to make before launch, not after.

## What this does not establish

N = 40,000 approximates the population limits; it does not derive them
analytically. One departure shape, two omitted-modifier shapes and one
population shift were tested. Planning SDs come from 20-40 datasets.

## Next steps

1. Decide the breaching cell's H3 tolerance and the allocation rule. Record
   both in a confirmation protocol with a fresh `confirmation` seed namespace
   and a frozen source commit.
2. Launch the confirmation from a worktree at that commit, with a separate
   go-ahead.
