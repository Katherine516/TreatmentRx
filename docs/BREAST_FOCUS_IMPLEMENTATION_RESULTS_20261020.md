# Breast-focused preparation: implementation and development results

Date: 2026-10-20. This report concerns research engineering, not breast-cancer
treatment efficacy, an approved protocol, a clinical cohort or a medical device.
Protocol: [staged implementation](BREAST_FOCUS_PROTOCOL_20261020.md).

## Priority-ordered disposition

| Priority | Implemented | Still requires external decisions/evidence |
| --- | --- | --- |
| P0 | Breast-focused scope; machine-readable clinical decision/review checklist; explicit closed gates | Population/line, strategies, endpoint/horizon and documented specialist/statistical/governance review |
| P1 | Source-by-source availability, limitations and go/no-go matrix; existing downloads preserved | Eligible longitudinal cohort, dictionary, permission and disclosure review |
| P2 | Single-decision research extract audit: chronology, action feasibility, separate planned/actual doses, event types, endpoint missingness, patient splits | Clinical semantic/unit/safety adjudication, actual source adapter and real-data fitting |
| P3 | Fictional three-action one-decision world; exact reference; isolated random streams; fixed-regularization learner library | Breast-specific disease/effect calibration and sequential continuation improvement |
| P4 | Frozen development design; held-out selection/audit; all learners and fixed-action comparators; separate refit diagnosis; saved raw scores and source | Clinical comparator, error/loss tolerance, sizing, locked confirmation and external evaluation |

This deliberately stops short of inventing clinical choices. A clinical reviewer
record cannot be manufactured by code. A structural pass never opens a fitting
or serving gate. Neither subtype demographics nor TCGA membership defines an
eligible sequential breast-cancer cohort. No email or restricted data request was
sent. No historical resource or brain-tumor work was deleted.

## Engineering screen

An intentionally empty [extract template](../examples/breast_decision_audit_template.json)
demonstrates the structural-audit container. It must fail the empty-cohort check;
its fictional actions must not replace an oncologist-reviewed regimen catalog.

Artifact root: `artifacts/breast_focus_20261020/`.
Four fictional worlds, 20 independent datasets each, N=1,000 per dataset.
Patient roles: 600 train / 200 select / 200 audit. This is development, not
confirmation. Clinical population and study settings are not inferred from these
invented modifier states, action labels, toxicity probabilities or utility units.

All **80/80** datasets completed; no failed fits. Policies are frozen before exact
reference evaluation. A separate refit uses 800 patients, never the audit 200.

| World | Mean frozen vote gain vs selected-single | MCSE across 20 datasets | Different frozen policies | Mean refitted gain |
| --- | ---: | ---: | ---: | ---: |
| Homogeneous | 0 | 0 | 0/20 | 0 |
| Effect modification | +0.0004375 | 0.0004375 | 1/20 | +0.0004375 |
| Weak support | 0 | 0 | 1/20 | -0.007125 |
| Missing follow-up | 0 | 0 | 0/20 | 0 |

No frozen vote had a negative population-average contrast in this screen, but
that is not a safety result: the policies were identical in **78/80** datasets.
One additional different policy had zero population-average contrast. Equality
of average values does not mean identical actions or subgroup effects. Full
state-specific contrasts and all individual/fixed-policy values are retained.
The sole positive frozen gain is 0.00875 in one dataset, not general superiority.

The weak-support refit has one negative contrast of **-0.1425** in 20 datasets,
giving mean -0.007125. Thus retaining the smaller-trained selected policy and
refitting the same recipe are genuinely different procedures. This fixture
avoids that ambiguity in its primary analysis; it does not solve refit instability.

## Value-score precision and support

The exact finite reference has no integration Monte Carlo error. Independent
enumeration tests average the invented toxicity event explicitly and check all
81 deterministic policies against the optimal finite-state value. An independent
expectation test verifies AIPW with deliberately incorrect Q under known design
probabilities. This is not proof for estimated observational propensities.

| World | Selected-single policy-value RMSE, AIPW | RMSE, IPW | Minimum observed training history/action cell |
| --- | ---: | ---: | ---: |
| Homogeneous | 0.04896 | 0.10153 | 17 |
| Effect modification | 0.07028 | 0.15145 | 19 |
| Weak support | 0.17281 | 0.34490 | 1 |
| Missing follow-up | 0.06260 | 0.13423 | 7 |

AIPW has lower policy-value RMSE in this screen, but known treatment and
observation probabilities make this an easier problem than observational data.
Zero ensemble-contrast errors in worlds with identical policies are algebraic
cancellation, not zero uncertainty about either policy's value. Do not use the
degenerate contrast variances to size confirmation.

For the weak cell, population mass 0.30 times action probability 0.02 yields only
**3.6 expected training observations** at train N=600 (6 at total N=1,000).
For an illustrative target of m expected observations, total N under this split
would be at least `ceil(m / (0.60 * 0.30 * 0.02))`. This is an expectation-based
support calculation only: it does not guarantee a realized minimum, adequate
effective sample size, clinical power or interval coverage. Real clinical sizing
requires actual histories, event rates, overlap and a reviewed precision target.

## Verification and preservation

- The 28 new tests cover unresolved/release gates, privacy, zero/false values,
  duplicates, temporal leakage, missing exposures, invalid numerics, feasibility,
  grace periods, missing outcomes, death, unchanged disease registration,
  deterministic streams, exact references, policy optimality, score expectations,
  training/selection leakage, sparse-action failure, voting and raw reconstruction.
- All 80 saved records were independently reconstructed: exact values, refit
  contrasts and raw AIPW/IPW audit contributions match their reported quantities.
- **3,097 non-bytecode files across eight completed historical study roots**
  were pinned and verified unchanged. Generated `__pycache__` files are excluded;
  this count is not directly comparable to previous inventories including them.
- Source/configuration were archived before execution and remained unchanged.
  Source and record checksums passed after the run.
- Full regression: **1,489 tests across 82 files passed**, including serving
  baseline/import-quarantine tests. Source/test hashes remained unchanged during
  the suite. The 23 documentation tests also passed again after handoff edits.
  Logs are in `artifacts/breast_focus_20261020/regression/`; the final verification
  record and complete artifact inventory accompany the study.

## What happens next

1. Choose the data route with the PI and breast oncologist. Prefer a clinically
   coherent question supported by accessible histories over a broad disease label.
2. Complete the clinical review checklist and obtain the dictionary/aggregate
   feasibility counts. If no treatment-choice data exist, explicitly choose a
   response-prediction or simulation-methods paper instead of relabeling it a DTR.
3. Implement the source-specific clinical adapter and outcome construction only
   after those decisions. Preserve a one-decision baseline before sequential work.
4. For sequential methods, the existing early conditional-reference warnings,
   score noise and refit instability remain open. Improve common-history reference
   precision before another broader comparative study. The exact one-step fixture
   cannot qualify the four-stage estimator.
5. Freeze the real intended comparator, acceptable loss and precision criteria;
   then prospectively size independent evaluation. No ensemble promotion or
   clinical confirmation is justified by this development screen.

Reproduce checks without changing saved artifacts:

```bash
PYTHONPATH=src python3 scripts/breast_focus_workflow.py verify --root artifacts/breast_focus_20261020
PYTHONPATH=src python3 -m treatmentrx.feedback.breast_readiness --protocol examples/breast_focus_protocol_v1.json
PYTHONPATH=src python3 -m unittest discover -s tests -p test_breast_focus.py
```

The study runner and derived-analysis writer refuse overwrite. The exact
configuration and source archive are the reproduction specification; a rerun
requires a new output root and does not restore independence to consumed seeds.
