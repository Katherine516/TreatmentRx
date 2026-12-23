# Stage-zero numerical integration and local support

Research-only diagnostic following the retention precision review. The default
estimator, serving behavior and clinical gates are unchanged. This report
distinguishes a prespecified fresh diagnostic from an explicitly selected
historical regression; neither is an interval coverage study.

## Implementation

`feedback/stage_zero_numerics.py` adds an opt-in joint-path rule. The existing
recursive rule evaluates a grid inside each outer grid point, with quadratic
growth over two future steps. The new rule uses ten-dimensional Halton nodes,
five independent integration coordinates per nonterminal step, paired
antithetically in normal space. It enumerates the fitted binary prior-treatment
transition exactly, evaluates the frozen policy at each successor, and preserves
the dependence between realized response, retention and transition.

Immediate bounded rewards are integrated analytically. Future retention uses
the same sampled response as its transition. No generator truth enters this
calculation. Optional shifted rules are numerical checks, not bootstrap draws or
uncertainty intervals. Model fitting, inference and model selection are separate.

Tests cover the exact constant-reward/retention recursion with a nondegenerate
binary transition, exclusion of simulator truth, invalid probabilities,
stage-specific integration coordinates, deterministic antithetic nodes and
patient-deduplicated support counts.

## Fresh diagnostic (fixed before evaluation)

Protocol: `RETENTION_ROBUSTNESS_PROTOCOL_20261008.md`, source commit `4e26eee`.
Two independent N=800 policy/main training datasets, two assessment histories
each, complete and full-logistic retained targets: **eight target/profile checks**.
No statistical bootstrap or model promotion was performed.

All differences below compare per-remaining-visit action contrasts with the
4,096-node joint-path calculation. That comparator is not an exact oracle.

| Numerical rule | Maximum contrast difference | Checks exceeding 0.001 |
| --- | ---: | ---: |
| Existing nested, 16 nodes per step | 0.0023913 | 4 / 8 |
| Existing nested, 64 nodes per step | 0.0004822 | 0 / 8 |
| Joint paths, 256 total nodes | 0.0002676 | 0 / 8 |
| Joint paths, 1,024 total nodes | 0.0001129 | 0 / 8 |
| Shifted joint paths A, 4,096 nodes | 0.0001223 | 0 / 8 |
| Shifted joint paths B, 4,096 nodes | 0.0000731 | 0 / 8 |

Both workers completed without failure. Agreement under refinement and shifted
rules is encouraging, not an absolute error bound. The rule may behave worse
near unassessed policy-switching boundaries, in higher dimensions, or under
different transition/error dependence. Timings are saved, but concurrent jobs
make this an unsuitable formal speed benchmark.

## Recheck of historical failures (separate selected regression)

The first fresh dataset had easy profiles, including for the old coarse rule.
To avoid treating that as resolution of known defects, an explicit addendum
was written before rechecking the historical profiles:
`STAGE_ZERO_NUMERICAL_REGRESSION_ADDENDUM_20261008.md`.

All six point fits in the old stage-zero, weak-support and nonlinear-transition
smoke screens were reconstructed. **Every frozen policy identity and original
16-node contrast reproduced exactly** (maximum difference zero). No historical
bootstrap was rerun, and no prior result was overwritten. These retain the old
linear-retention multiplier rather than switching to the fresh diagnostic's
full-logistic multiplier.

| Historical world | Old 16-to-64 rule checks exceeding budget | Largest new 1,024-to-4,096 or shifted-rule difference |
| --- | ---: | ---: |
| Stage-zero baseline | 2 / 4 | 0.0000835 |
| Weak support, N=200 | 2 / 4 | 0.0001470 |
| Nonlinear transition | 2 / 4 | 0.0000836 |

All **12 / 12** historical target/profile checks meet the new refinement budget.
The largest difference between the original 16-node and joint 4,096-node
contrasts is 0.0021535. The historical selection is explicit: this is a numerical
regression check, not independent validation, coverage or evidence that a
misspecified transition model became correct.

## Information support and regularization

In the two fresh main cohorts, the smallest transition action/prior-TNF cell
has 16 distinct patients. Splitting terminal support further by anti-CCP produces
48 cohort-specific action/prior-TNF/anti-CCP cells. None is empty or endpoint-only,
but the smallest contains **three independent patients**. A total N=800 therefore
does not establish local support. Bootstrap duplicates never add independent
patients to these counts.

Refitting terminal likelihoods at ridge 1e-8 and 1e-4, relative to 1e-6, changes
the assessed terminal contrasts by at most 0.000000013 and 0.000001288,
respectively. This is limited sensitivity on four assessment histories, not
evidence that all sparse histories are identified or insensitive to modeling.
It does not overturn previously documented one-patient cells.

## Decision and next step

Retain the new method as a **numerically promising research candidate**, with no
default switch yet. Before whole-horizon inference, prespecify broader
switching-boundary and low-support profiles, qualify the integration rule on
those profiles, and rerun that same numerical procedure within every bootstrap.
Then assess statistical bias, coverage, failure rates and recommendation errors
under the reviewed scientific target. More retention-only data cannot repair
main-cohort outcome or transition support.

## Reproducibility

- Fresh raw store: `artifacts/retention_robustness_20261008.G00JPp/stage_zero/`.
- Historical regression store: `artifacts/retention_robustness_20261008.G00JPp/historical_stage_zero/`.
- Fresh summary: `docs/results/stage_zero_numerics_20261008.json`.
- Historical summary: `docs/results/stage_zero_historical_regression_20261008.json`.
- Read-only analysis: `scripts/analyse_stage_zero_numerics.py` (use `--historical`
  for the historical store); no fitting is performed by the analysis.
- Package-source fingerprint:
  `105b5929b04e6a3ec3ec2e1fa258d4351f218518a674426f65d2d465e9d605d3`.

The confirmation seed block is untouched. Clinical choices and the professor
email remain on hold.
