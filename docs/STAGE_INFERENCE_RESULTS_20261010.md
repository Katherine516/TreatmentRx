# Stage-1 interval diagnosis with bootstrap noise removed: results

Status: completed under `STAGE_INFERENCE_PROTOCOL_20261009.md` (frozen at
`f8488c4`). 180 of 180 workers completed: 30 reference, 50 oracle and 100
bootstrap. There were no worker failures and no failed bootstrap draws
(2 candidates x 100 datasets x 200 draws), and all 1,000 oracle fits completed.
**All twelve prespecified predictions are met.** No interval rule is promoted,
serving is unchanged, and this is synthetic, single-policy research evidence.

## Answer

With bootstrap Monte Carlo noise handled, stage-1 inference for **one frozen
policy** in the baseline world at N=800 is consistent with nominal family
coverage for both targets. The estimator is close to unbiased with normal tails,
and the bootstrap SE matches the true sampling spread. This conditional result
does not cover learned-policy variation, stage 0, transport or real data.

## Family coverage (15 pairs, 30 profiles, 100 datasets)

| Interval rule | Complete, stage 1 | Retained, stage 1 | Terminal control (stage 2) |
| --- | ---: | ---: | ---: |
| `oracle_sd_normal` (ceiling) | 95.9% ± 0.9 | 95.0% ± 0.8 | 96.7% ± 0.7 |
| `bootstrap_200_t` (recommended rule) | 94.5% ± 1.0 | 96.8% ± 0.6 | 95.4% ± 1.0 |
| `bootstrap_200_normal` | 94.0% ± 1.1 | 96.1% ± 0.7 | 95.1% ± 1.0 |
| `bootstrap_40_t` | 95.1% ± 1.0 | 97.1% ± 0.6 | 95.1% ± 1.0 |
| `bootstrap_40_normal` (v5/v6 rule) | 93.2% ± 1.1 | 95.1% ± 0.8 | 93.2% ± 1.3 |

The terminal control is identical for both candidates, because the retention
multiplier does not enter the final stage.

Paired differences (points, ± dataset MCSE):

| Comparison | Complete | Retained | Terminal |
| --- | ---: | ---: | ---: |
| B=200 t minus B=40 normal | +1.27 ± 0.51 | +1.63 ± 0.43 | +2.20 ± 0.60 |
| B=200 t minus oracle | -1.43 ± 0.53 | +1.73 ± 0.73 | -1.27 ± 0.63 |
| **B=40 t minus B=200 t** | **+0.57 ± 0.48** | **+0.37 ± 0.38** | **-0.37 ± 0.47** |

## Estimator properties (500 oracle fits)

| | Complete, stage 1 | Retained, stage 1 | Terminal |
| --- | ---: | ---: | ---: |
| B=200 SE / oracle SD, median (10th-90th) | 0.982 (0.951-1.013) | 1.006 (0.970-1.047) | 0.987 (0.946-1.032) |
| Max abs standardized bias (MCSE 0.045) | 0.119 | 0.138 | 0.101 |
| Profile-pairs with abs standardized bias > 0.1 / > 0.25 | 0.9% / 0% | 4.0% / 0% | 0.2% / 0% |
| Oracle errors beyond z = 2.935 (nominal 0.33%) | 0.32% | 0.45% | 0.38% |
| Contrast RMSE | 0.0093 | 0.0183 | 0.0161 |

Retained-benefit bias is slightly larger but still far below interval scale.
Its bootstrap is mildly conservative (+1.7 points over the oracle rule).
Reference precision passes, with a maximum Monte Carlo SE of 0.00015 against a
0.002/3.5 budget. The 128-pair integration audit on datasets 0-9 changes
contrasts by at most 0.00088 against a 0.001 budget. That passes, but with less
margin than v4's 0.00053; a future study at finer nodes should re-audit.

## Prespecified predictions

| Prediction | Complete | Retained |
| --- | --- | --- |
| P1/P2 oracle coverage >= 94% | Met (95.9%) | Met (95.0%) |
| P3 B=200 SE ratio in [0.95, 1.05] | Met (0.982) | Met (1.006) |
| P4 B=200 t within 2 points of oracle | Met (-1.43) | Met (+1.73) |
| P5 B=200 t exceeds B=40 normal by >= 1 point | Met (+1.27) | Met (+1.63) |
| P6 terminal control B=200 t >= 94% | Met (95.4%) | Met (95.4%) |

Under the prespecified decision rule (all hold), this is a conditional,
single-policy, synthetic qualification of stage-1 inference under t(B-1). It
changes no serving rule.

## What this says about the earlier stage-1 shortfalls

The v5/v6 B=40 normal rule costs 1.3-2.2 points here. That does not account for
earlier figures such as 87.5% (v6 baseline complete anchor, 8 datasets) or
81.5% (matched continuation, N=400). The remaining candidate explanations
differ from this design in three ways, and this study cannot tell them apart:

- the earlier screens re-learned the continuation policy per dataset;
- they had few datasets (MCSE around 4-5 points);
- they ran at N=400 in some studies (see `SUPPORT_SIZING_RESULTS_20261010.md`).

**Variation between learned policies is now the most important untested
assumption.** A policy whose switching boundaries cut through likely successor
states makes the continuation value non-smooth in the fitted parameters.

## Cost: why it was slow, and what is now justified

Each bootstrap dataset took about 29 minutes. A single uncontended refit (both
candidates, 60 profile-stages) takes 2.45 s on Python 3.9, which is 8.2 minutes
for 201 refits. The rest is the machine: an 8-core Intel i9-9880H laptop ran 13
worker processes, oversubscribing physical cores and throttling under all-core
load. The session also ended twice, killing child processes. The run finished
only after being relaunched detached from frozen worktrees, as recorded in
`artifacts/stage_inference_20261009_frozen/resume.log`. Those interrupted
workers had written no records, so resuming them was not a retry of failures.

Three speedups, in order of size:

1. **B=40 with t(39) instead of B=200: 5x fewer refits.** The paired
   B=40-t minus B=200-t difference is +0.57, +0.37 and -0.37 points (all within
   1.2 MCSE). The terminal study found the same at N=800 (+0.12 vs B=400). This
   justifies B=40 + t(39) for development screens. B=200 remains appropriate
   where a decision depends on coverage within about 1 point.
2. **Run research studies under Python 3.11: 1.62x per refit, bit-identical.**
   On a benchmark refit, 3.9.7 takes 2.45 s and 3.11.15 takes 1.51 s, with
   identical contrast hashes and policy identity. The package stays
   3.9-compatible; only study execution changes. **Python 3.12+ must not be
   used for studies**: its float `sum()` became compensated summation and would
   change numerical results. A store created under one Python cannot be resumed
   under another; `StudyStore` refuses.
3. **Fewer jobs than logical CPUs, run detached.** Use about 8-12 jobs on this
   machine, and always launch long studies in their own process session from a
   frozen worktree. Throughput per job count was not measured.

Together, the first two (about 8x) would cut a study of this shape from about
4.3 hours of uninterrupted wall-clock time (3.7 h of bootstrap workers plus
references and oracles) to roughly 35 minutes.

## Provenance

- Protocol and code frozen at `f8488c4` before any outcome. Store manifest:
  source SHA-256 prefix `fdf5197e703f6262`, protocol `f779fe5ebffa5a41`, Python 3.9.7.
- Raw store: `artifacts/stage_inference_20261009/`. Summary copy:
  `docs/results/stage_inference_v1_20261009.json`, SHA-256
  `265ff524296d87bd12021b6af9726f9d091bdf583c906141facbf2681b0b3f8c`.
- Seed block 204510091 is now consumed.
