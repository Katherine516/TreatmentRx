# Version 2: inference specification and dose-specific data support

## Purpose and boundary

Version 1 exposed poor coverage under nonlinear effects and omitted effect
modification. This revision changes the **conditional outcome inference model**,
not the dose catalogue, benefit threshold, or clinical authorization gate.
It evaluates prespecified alternatives on fresh datasets. It does not tune a
winner using evaluation coverage.

See [completed results and next-step decisions](UNCERTAINTY_REVISION_V2_RESULTS.md).

Run:

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_revision --workers 4 --output artifacts/uncertainty_revision_v2.html
```

Use a new output filename for another execution. Protocols and results cannot be
overwritten. The recorded manifest binds settings and source hashes before
generating any study datasets. Partial JSON checkpoints have status `running`.

## What changed

### 1. Three prespecified inference bases

Every stage/action has its own coefficients. Thus covariate effects may differ
by medication **and dose**, rather than being common prognostic adjustments.

| Specification | Terms per action/stage | Role |
|---|---|---|
| Linear | Intercept plus activity, age, sex, prior response, renal function, toxicity: 7 coefficients | Paired reference |
| Nonlinear | Linear terms plus activity squared, renal squared, activity × renal, sex × renal: 11 coefficients | Curvature/interaction comparator |
| Nonlinear + modifier | Nonlinear terms plus recorded modifier and activity × modifier: 13 coefficients | Prespecified primary revision |

Continuous terms use inference-training normalization, which is refitted in each
whole-patient bootstrap. Both FQE stages are refitted. All specifications use the
same frozen continuation policy selected on independent development patients.
The new basis does not read simulator rewards, true treatment effects, or known
assignment probabilities. Missing, nonfinite or Boolean modifier values fail
closed; a missing modifier is not imputed.

The `modifier` field is a **fictional, recorded pre-decision variable** in this
study, not a clinical biomarker approved for use. Real-data adoption requires a
named measurement, units, timing contract and availability audit. An unmeasured
modifier cannot be recovered merely by adding a regression term.

The policy-selection library remains unchanged to isolate the inference change.
Improving inference about a frozen policy does not prove that the selected
policy is optimal or that its own tailoring variables are sufficient.

### 2. Honest paired evaluation

- Seven scenarios and 20 dataset repetitions per scenario, 600 patients each.
- Each dataset is split 300 development / 180 inference / 120 locked test.
- New evaluation seed schedule: `20261117 + 100003 × repetition`.
- All three bases use identical data, selected policy, and bootstrap indices.
- 99 bootstrap draws, two experimental band methods, and the same 14-contrast
  family over six patient-stage probes as version 1.
- The primary specification is declared before evaluation. All results remain
  visible; no final-test model or interval-method selection occurs.
- Missing fits and unavailable bands remain in coverage denominators and lead
  to review. Clinical release is always false.

This is a **diagnostic** comparison, not the larger preliminary assessment that
requires at least 200 repetitions per scenario and 499 bootstrap draws. Monte
Carlo intervals use datasets, not correlated patient probes, as the sampling
unit. Paired scenarios/specifications cannot be pooled as independent trials.

### 3. Dose-support study

The grid crosses total cohort sizes **600, 2,000, 6,000** with high-dose
assignment multipliers **0.02, 0.1, 1.0**, with 20 repetitions per cell. These
multipliers change prescribing frequency/odds relative to other feasible
actions; they do not change medication strength. Safety-infeasible actions keep
zero assignment probability.

Separate support seed schedule: `20261203 + 100003 × repetition`. Grid cells use
paired schedules for comparison, and these cohorts do not enter the inference
evaluation. The same 30% inference fraction is used.

Recorded outcomes include:

- Distinct patient counts for every action at each stage.
- Point-fit availability of the richest inference model, with the fixed A-low
  continuation benchmark. This is not bootstrap-band availability.
- Local counts, inverse-propensity effective counts, fitted raw propensity,
  covariate range and all-comparator support at every probe.
- Known simulation propensity as a **diagnostic only**, never as a fitted
  decision input.
- A planning target of **65 patients per action/stage**, five times the richest
  basis dimension. This is an explicit heuristic, not a power theorem or a
  clinical minimum.

For planning, each cell's observed marginal action frequency is plugged into a
binomial count calculation. The required inference size makes the chance of
falling below 65 in each of six action/stage cells at most `0.05/6`, under the
plug-in model. The maximum requirement is divided by 0.30 to express a total
cohort proxy. The union-bound calculation does not require stages to be
independent, but treats each stage's patients as independent and the plugged-in
frequency as fixed.

This proxy **does not account for uncertainty in the frequency estimate** and
does not ensure local overlap, useful precision, bootstrap availability or
clinical power. It must not be presented as a required clinical sample size.
If the true treatment probability at a probe is below the unchanged 0.05 support
threshold, collecting more patients from the same assignment mechanism will
not make that probe adequately supported under this rule.

### 4. Support geometry and safety

Neighborhood distance uses the original standardized covariates, with the
measured modifier added when it enters inference. Polynomial terms do not
artificially count as extra independent neighborhood dimensions. Support checks
retain **every feasible comparator**. The decision rule still requires the
simultaneous lower benefit bound to be strictly greater than 0.02 against all
of them; unsupported alternatives are not dropped.

The separate class-level RA serving path is not replaced or validated by this
module. The dose-serving review gate remains closed.

## Interpretation before the results

The revised terminal outcome basis can represent the added curvature and
modifier effects in these fixtures; regression tests check exact noiseless
terminal contrasts. Earlier-stage values also include future policy decisions,
state transitions and feasibility boundaries. Correctly representing immediate
outcomes does **not** imply a correct earlier-stage conditional value model.
The simulation must assess remaining bias as well as sampling variability.

Adding terms can reduce bias while increasing variance and data requirements.
Do not interpret wider intervals or higher abstention alone as a regression bug.
Conversely, a high rate of available intervals is not evidence that they cover.

The methodological motivation is episode-level bootstrap FQE, studied in
[Hao et al. (2021)](https://proceedings.mlr.press/v139/hao21b.html). That work is
not a guarantee for this implementation's finite patient-profile contrast
family, selected nonlinear basis, misspecified models or small sample sizes.
The empirical coverage study remains necessary.

## Files

- `estimation/inference_design.py`: the three fixed feature bases and modifier
  integrity checks.
- `estimation/policy_evaluation.py`: parameterized common-continuation inference.
- `feedback/uncertainty_revision.py`: paired comparison, dose-support grid,
  planning proxy, protocols and HTML/JSON reporting.
- `tests/test_uncertainty_revision.py`: basis recovery, missing modifiers,
  bootstrap specification, fresh seeds, pairing and count-planning tests.

No additional package dependency is introduced.
