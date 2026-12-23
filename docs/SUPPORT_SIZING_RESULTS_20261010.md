# Terminal sizing in per-arm support: results

Status: completed under `SUPPORT_SIZING_PROTOCOL_20261009.md` (frozen at
`178c350`). 810 of 810 workers completed: 750 bootstrap datasets x B=200 and
3,000 oracle fits. There were no failures; every dataset was binned and every
bootstrap interval was available. One prediction is met and two fail narrowly.
Synthetic, terminal-stage research evidence; no clinical sample-size rule.

## Coverage by entry size (t(199), B=200)

| Entry N | Min stage-2 arm support, median (range) | `bootstrap_200_t` | `oracle_sd_normal` | SE ratio |
| ---: | --- | ---: | ---: | ---: |
| 400 | 31.5 (19-45) | 93.7% ± 0.8 | 95.1% ± 0.7 | 1.004 |
| 600 | 47 (31-65) | 94.4% ± 0.8 | 95.8% ± 0.7 | 0.996 |
| 800 | 64 (43-80) | 94.5% ± 0.8 | 95.3% ± 0.7 | 0.994 |
| 1200 | 95.5 (76-117) | 95.7% ± 0.7 | 95.8% ± 0.7 | 1.016 |
| 1600 | 130 (100-160) | 96.1% ± 0.7 | 96.2% ± 0.6 | 0.991 |

## Coverage by a dataset's minimum stage-2 arm support

| Support bin | Datasets (sizes) | `bootstrap_200_t` | Oracle | Pair miss / nominal |
| --- | --- | ---: | ---: | ---: |
| 0-29 | 55 (400) | 93.1% ± 1.3 | 94.9% | 2.56x |
| 30-44 | 149 (400-800) | 94.0% ± 0.8 | 95.0% | 1.76x |
| 45-59 | 131 (400-800) | 94.5% ± 0.9 | 95.8% | 1.81x |
| 60-89 | 154 (600-1200) | 94.1% ± 0.8 | 95.1% | 1.68x |
| 90+ | 261 (1200-1600) | 96.4% ± 0.5 | 96.4% | 1.09x |

## Prespecified predictions

| Prediction | Observed | Result |
| --- | --- | --- |
| S1: >= 94% at every N >= 800; < 94% at N=400 | 94.5 / 95.7 / 96.1%; 93.7% | Met |
| S2: lowest scored bin < 93%; every bin from 60 >= 94% | 93.06% (just above 93); 94.05%, 96.4% | **Fails** (first part, by 0.06 points) |
| S3: pair misses >= 2x nominal below support 30; <= 1.5x from 60 | 2.56x; **1.68x** (60-89), 1.09x (90+) | **Fails** (60-89 bin) |

## Interpretation

- **There is no sharp support threshold.** Coverage rises gently from about 93%
  (support < 30) to about 94-94.5% (30-89), then to 96.4% (90+). The rule-based
  sizing statement is **minimum stage-2 arm support 45**, but it is fragile. The
  30-44 bin sits at 93.99% and the 60-89 bin at 94.05%, both within one MCSE
  (about 0.8 points) of the 94% line. Read it as "about 45 or more keeps
  terminal family coverage near 94%", not as a validated cut-off.
- **Pair-level behavior needs about twice that support.** Below 90, pairs miss
  about 1.7-1.8x as often as nominal; Bonferroni slack absorbs this at the family
  level. The bootstrap-to-oracle gap (data-level SE variability, as diagnosed in
  the terminal study) closes only in the 90+ bin (N >= 1200 here).
- **The SE is calibrated on average at every size** (ratio 0.99-1.02). The
  shortfall comes from its dataset-to-dataset variability, not from bias.
- **N=800 is consistent with the terminal study:** 94.5% here vs 95.3% (B=400),
  within combined MCSE.
- Support is mostly determined by entry N in this world, so the bins do not
  separate support from other N-dependent quantities. Real cohorts thin
  differently. A protocol should **check** per-arm stage-2 support
  (`continuation_support.arm_support_by_stage`) rather than assume it from N.

## Recommendation carried forward

For terminal inference, require minimum stage-2 arm support of at least 45 for
development screens, and at least 90 before treating per-pair intervals as
nominal. Restate this for every new world: support is a proxy, not a mechanism.

## Provenance

- Frozen at `178c350`. Store manifest: source SHA-256 prefix `388bec2d4a651689`,
  protocol `e6c8f85f143aecf4`, Python 3.9.7. The run started after the stage-1
  study in a detached chain from a worktree at that commit
  (`artifacts/run_chain_20261009.log`).
- Raw store: `artifacts/support_sizing_20261009/`. Summary copy:
  `docs/results/support_sizing_v1_20261009.json`, SHA-256
  `7ab80572ef2ceb777eb361f6f5f572f7996f183ce815b378b8eab518c63259a6`.
- Seed blocks 204610091, 204630091, 204650091, 204670091 and 204690091 are now consumed.
