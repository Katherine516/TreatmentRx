# Terminal sizing in per-arm support: prospective protocol

Written before any outcome of this study was generated. This implements
recommendation 2 of `TERMINAL_INFERENCE_RESULTS_20261009.md`. Research only:
nothing is promoted, and no clinical sample-size claim follows.

## Question

At N=800 the terminal intervals reached nominal coverage. At N=400 they did not,
even with B=400: the bootstrap SE varied too much across datasets. The minimum
stage-2 arm support was 45 versus 19. Entry N is the wrong sizing unit for a
real protocol, because dropout and confounded assignment thin arms unevenly and
a real cohort will thin differently. **How much per-arm stage-2 support does the
terminal interval rule need?** That number can be checked on any cohort with
`continuation_support.arm_support_by_stage`.

## Design

- Estimator, exact references and the 60-profile panel are the terminal study's
  (`terminal_inference.py`; panel seed 204330081, reused on purpose for
  comparability; no new panel draw).
- Interval rule: the one now recommended for future studies, B=200 bootstrap SD
  with a t(199) critical value. B=200 normal and an oracle-SD rule (600
  independent point fits per size) are reported alongside.
- Entry sizes 400, 600, 800, 1200 and 1600, 150 datasets each, in fresh blocks
  204610091, 204630091, 204650091, 204670091 and 204690091. These are checked
  against every protected block, including the terminal (204310091, 204410091)
  and stage-inference (204510091) blocks.
- For each dataset, record per-arm stage-2 support (distinct patients) and its
  minimum.
- Bins on a dataset's minimum support: 0-29, 30-44, 45-59, 60-89, 90+. A bin
  with fewer than 10 datasets is reported but cannot drive a prediction or the
  sizing statement.
- Pair-level analysis: each pair's miss rate under t(199), grouped by the
  smaller of its two arms' support in that dataset.

Failed datasets stay in their size's denominator. With no measured support they
cannot be binned; the count is reported. Any failed draw makes that dataset's
bootstrap interval unavailable (non-covering).

Support varies mostly with entry size here, so bins largely track sizes. Binning
by support asks whether support explains coverage better than N; it does not
separate support from other N-dependent quantities, such as the number of
interior outcomes.

## Predictions frozen before the run

1. **S1:** t(199) family coverage is >= 94% at every size >= 800 and < 94% at N=400.
2. **S2:** the lowest scored support bin has t(199) coverage < 93%, and every
   scored bin from support 60 upward has >= 94%.
3. **S3:** pairs whose smaller arm has support < 30 miss at >= 2.0x the nominal
   per-pair rate (0.333%); pairs with smaller-arm support >= 60 miss at <= 1.5x.

## Output and decision

The **sizing statement** is the lowest bin edge from which every scored bin
reaches 94% t(199) family coverage. It is a terminal-stage, synthetic-baseline
statement. Future protocols would quote it as a minimum per-arm stage-2 support
to check before running terminal inference, not as an entry N. If no edge
qualifies, report that support alone does not determine adequacy at these sizes.

## Execution

`PYTHONPATH=src python3 -m treatmentrx.feedback.support_sizing --output-dir <new-dir> --jobs 13`
