# Stage-0 interval diagnosis: results

Status: completed under `STAGE_ZERO_INFERENCE_PROTOCOL_20261011.md` (frozen
`5f4d14f`, Python 3.11.15, 92 minutes detached). All 150 workers completed
(30 reference, 40 oracle chunks, 80 bootstrap datasets). There were no
failures: every one of 3,280 bootstrap refits per candidate and all 400 oracle
fits completed. **All ten prespecified predictions are met.** No interval or
integration rule is promoted, and serving is unchanged. Synthetic, conditional,
single-policy research evidence.

## Answer

With the joint-path rule used identically in the point fit and every bootstrap
draw, stage-0 inference behaves like the later stages. The estimator is close
to unbiased with normal tails, the B=40 bootstrap SE matches the true sampling
spread, and B=40 + t(39) family coverage is nominal for both targets. Together
with the earlier studies, **every decision in the three-stage horizon is now
qualified** for frozen policies in the baseline world at N=800.

## Family coverage (15 pairs, 30 profiles, 80 datasets)

| Rule | Complete, stage 0 | Retained, stage 0 | Complete, stage 1 (control) | Retained, stage 1 (control) |
| --- | ---: | ---: | ---: | ---: |
| `bootstrap_t` (B=40, t(39)) | **97.0% ± 0.7** | **96.8% ± 0.8** | 95.9% ± 0.9 | 96.8% ± 0.7 |
| `bootstrap_normal` (B=40, z) | 94.5% ± 1.0 | 95.4% ± 1.1 | 93.6% ± 1.2 | 94.6% ± 1.0 |
| `oracle_sd_normal` (ceiling) | 97.0% ± 0.7 | 95.3% ± 1.1 | 97.0% ± 0.9 | 94.0% ± 1.2 |

Paired differences: `bootstrap_t` minus oracle is +0.0 ± 0.5 (complete, stage 0)
and +1.5 ± 0.9 (retained, stage 0). `bootstrap_t` minus `bootstrap_normal` is
+1.4 to +2.6 points in every cell, the finite-B correction again.

## Estimator properties (400 oracle fits)

| | Complete, stage 0 | Retained, stage 0 |
| --- | ---: | ---: |
| B=40 SE / oracle SD, median (10th-90th) | 1.004 (0.955-1.065) | 1.008 (0.957-1.071) |
| Max abs standardized bias (MCSE 0.05) | 0.16 | 0.13 |
| Profile-pairs with abs standardized bias > 0.1 / > 0.25 | 6.9% / 0% | 4.9% / 0% |
| Oracle errors beyond z = 2.935 (nominal 0.33%) | 0.33% | 0.50% |
| Contrast RMSE (per remaining visit) | 0.0070 | 0.0194 |

Stage-0 contrasts are scaled per remaining visit (divided by 3), which is why
their RMSE can be smaller than stage 1's. Retained benefit again has slightly
heavier tails, absorbed by a mildly conservative bootstrap.

## Numerics and references

- **Integration audit (Z5):** on datasets 0-9, the 256-path rule differs from
  4,096 paths by at most 0.00076 (complete) and 0.00079 (retained), against the
  0.001 budget. That passes, but with roughly a 20% margin. A finer default (or
  a variance-reduced rule) should precede any study that needs tighter
  contrasts.
- **References:** maximum Monte Carlo SE 0.00012 (complete) and 0.00017
  (retained) at stage 0. The 3.5 x SE half-width is within the 0.002 budget for
  every profile and pair.

## Prespecified predictions

| Prediction | Complete | Retained |
| --- | --- | --- |
| Z1/Z2: stage-0 oracle coverage >= 94% | Met (97.0%) | Met (95.3%) |
| Z3: SE ratio median in [0.93, 1.07] | Met (1.004) | Met (1.008) |
| Z4: B=40 t >= 93% and within 2.5 points of oracle | Met (97.0%, +0.0) | Met (96.8%, +1.5) |
| Z5: audit change <= 0.001 | Met (0.00076) | Met (0.00079) |
| Z6: stage-1 control >= 94% | Met (95.9%) | Met (96.8%) |

Under the prespecified rule (all hold), whole-horizon inference is qualified
for this frozen policy, world and size. This does not cover policy-learning
uncertainty, transport, real data or serving.

## Efficiency after the run (no change to any number)

The run took 92 minutes, mostly stage-0 path evaluation. After it finished, two
bit-identical speedups were added and verified end to end.

1. **`CompiledJointPaths`** (`feedback/stage_zero_numerics.py`) compiles each fit's
   coefficients once and evaluates dot products over structurally nonzero
   entries in the original order. Skipped terms are exact zeros, so sums are
   unchanged. It also removes the duplicated reward dot product and computes
   the treatment-free basis once per state. Retention models it does not
   specialise go through the generic code.
2. **Frozen-policy inner loop** (`qualified_reference.freeze_q_policy`): explicit
   loops over pre-flattened coefficients, with the same summation order and the
   same first-maximum tie rule as `max()`. The policy identity hash is unchanged.

Verification: unit tests assert bit-for-bit equality with the generic walk
(including the generic retention fallback) and with the original policy
closure. An independent check matched 24,300 policy decisions on perturbed
states with zero mismatches. **End to end, recomputing bootstrap dataset 0's
full point estimate with the new code reproduces the frozen run's stored
record exactly.** Uncontended timings on the same dataset (laptop, so noisy):
stage-0 evaluation 6.8 s -> 3.1 s (2.2x), stage-1 control 0.82 s -> 0.55 s
(1.5x), a whole refit about 1.6-2.2x faster. A rerun of this design would take
roughly 45-60 minutes instead of 92.

## Recommended next steps

1. **Policy-learning uncertainty.** All qualification so far is conditional on a
   frozen policy. A deployed recommendation also depends on the policy being
   learned from data. Test whether intervals that ignore that step undercover
   when the policy is re-learned in each bootstrap draw.
2. **Integration margin.** Z5 passed with about 20% to spare. Qualify a finer or
   variance-reduced stage-0 rule before relying on stage-0 contrasts below about
   0.005.
3. **Clinical prerequisites** (`OPEN_CLINICAL_DECISIONS.md`), especially the
   dropout target, before any confirmation-block study.

## Provenance

- Frozen at `5f4d14f` before any outcome. Store manifest: source SHA-256 prefix
  `ed81c6845c5f88b2`, protocol `4c00d159eeaca72e`, Python 3.11.15. Raw store:
  `artifacts/stage_zero_inference_20261011/`. Summary copy:
  `docs/results/stage_zero_inference_v1_20261011.json`, SHA-256
  `ebad8b9ecc7fb0715c8f043f9a492137af9cdfdd36dccd7b433e3c1723bc68c1`.
- Seed block 205010091 is now consumed. Step 1's frozen policy and panel were
  reused by design (no new data).
