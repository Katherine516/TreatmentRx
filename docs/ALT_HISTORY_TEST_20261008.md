# Does stage-1 error come from current ALT? A pre-registered test

Protocol committed 2026-10-08, before the run. Results are added below in a
later commit, so the order of the two is in the history. Research only; no
serving change, no clinical gate opened.

## What motivated it, and why that was post hoc

The coverage diagnosis (`COVERAGE_DIAGNOSIS.md`, seed block 202810081) left
stage 1 unexplained: no variant fixed it, and the standardised error had mean
near zero but spread 1.70. That pattern points at a bias that differs from
patient to patient rather than at intervals that are uniformly too narrow.

Reading the baseline's per-patient rows afterwards, the largest spread was in
the hepatotoxic arms' contrasts (JAK inhibitor, then methotrexate), and their
error tracked the patient's current ALT. Reproducible from the archived rows with
`scripts/analyse_alt_history.py` (archive SHA-256 `0c3204ad...`):

| stage | pairs | correlation of error with current ALT | control pairs | control correlation |
| --- | ---: | ---: | ---: | ---: |
| 1 | 1,416 hepatotoxic vs other | **+0.717** | 1,239 | +0.014 |
| final | 4,984 | -0.066 | 4,361 | +0.099 |

The final stage is the built-in control: with no future visit there is no
delayed cost for ALT to modify, and the correlation vanishes. This was found by
looking, so it is a hypothesis, not a result.

## Hypothesis

A hepatotoxic arm's cost lands at the next visit, as a penalty on the next
visit's ALT, which is roughly the current value plus 30. So the stage-1 contrast
between a hepatotoxic arm and any other varies with current ALT, from about 10
upward. No earlier-stage blip term can represent that. The serving blip basis
has no ALT term, and the rich basis in `bounded_continuation` has only
`alt_excess`, which is `max(ALT - 40, 0)` and so constant for every patient
under 40. The stage-1 median ALT in the diagnosis was 33.7.

Knowing to look at ALT used knowledge of how this generator charges toxicity.
The clinical version of the same idea, that a hepatotoxic drug's value depends
on current liver function, is one an analyst would also consider. ALT is
recorded before the decision, so it is legitimate history for that decision.
It is not the mediator that the terminal specification test excludes
(`EXCLUDED_CANDIDATES`), which concerns the effect of the *previous* arm.

## Test

`feedback.matched_continuation_study --protocol-version v2` runs Codex's v1
study unchanged and adds two paired candidates:

- `linear_complete_alt` and `bounded_complete_alt`, each identical to its v1
  counterpart except for one earlier-stage blip term: raw current ALT,
  `(ALT - 30) / 25`. The final stage is untouched.

Every candidate shares the policy, estimation and assessment cohorts and the
bootstrap resamples, so the comparison is paired. Settings are v1's: 20
dataset triples, cohorts of 400, 10 assessment patients, 80 bootstrap
resamples, 1,600 reference draws, complete-follow-up and retained targets.

**Seeds:** a fresh development block, base **203110081** (triples at
`base + 10r`). It does not overlap v1's development block (202910081) or the
confirmation block Codex reserved (203010081), which stays uninspected.

## Predictions

Each states what would refute it.

- **A1, the finding replicates.** For `q_fixed_complete`, `linear_complete` and
  `bounded_complete`, the stage-1 correlation between hepatotoxic-versus-other
  error and current ALT is at least 0.4, while control pairs stay within ±0.15.
  *Refuted if any of the three is below 0.3: the post hoc finding did not
  replicate on fresh seeds.*
- **A2, the term removes it.** For both `_alt` candidates the stage-1
  correlation is within ±0.2.
- **A3, and that matters for coverage.** Stage-1 complete-follow-up family
  coverage of each `_alt` candidate exceeds its v1 counterpart by at least 5
  points, and its stage-1 RMSE is at least 15% lower. *Refuted if the paired
  coverage gain is under 2 points or the RMSE reduction under 5%.*
- **A4, wiring.** Final-stage contrasts of each `_alt` candidate equal its v1
  counterpart's exactly.
- **A5, not the whole story.** No candidate is predicted to reach 95% stage-1
  family coverage. Switching boundaries and the clamp inside the continuation
  are expected to remain. Reaching 95% would be a surprise to report, not a
  prediction confirmed.

## Results

Run 2026-10-08 on the committed protocol (`645eaaf`), 11 minutes with 6 jobs.
All 20 dataset triples completed. Every candidate completed 1,600 of 1,600
bootstrap draws, with no fit or bootstrap failures. The tracked summary is
[alt_history_v2_20261008.json](results/alt_history_v2_20261008.json)
(SHA-256 `f5b517b8...`), byte-identical to the run's `summary.json`. The raw
directory (worker records, manifest `f6110199...`) is archived outside Git at
`~/Documents/TreatmentRx-archives/alt-history-v2-20261008-645eaaf.tar.gz`
(SHA-256 `605e14d4...`). The 20 triples are the independent units; the 200
patient-stages per stage are not.

| candidate | stage-1 family coverage | stage-1 RMSE | ALT correlation, stage 1 | control pairs | final-stage coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q-Pooled basis, complete | 50.0% | 0.02736 | **+0.765** | -0.010 | 87.0% |
| rich linear, complete | 86.5% | 0.03159 | +0.299 | -0.006 | 89.0% |
| rich bounded, complete | 83.0% | 0.03229 | +0.252 | -0.006 | 93.5% |
| **rich linear + ALT, complete** | **93.5%** | 0.02842 | **+0.012** | +0.017 | 89.0% |
| **rich bounded + ALT, complete** | **89.0%** | 0.02935 | **-0.030** | +0.012 | 93.5% |
| rich linear, retained | 93.5% | 0.07630 | +0.106 | -0.040 | 89.0% |
| rich bounded, retained | 94.0% | 0.07594 | +0.089 | -0.040 | 93.5% |

Paired over the 20 triples, stage 1:

| comparison | coverage gain | paired SE | triples better / worse / tied | RMSE ratio (jackknife SE) |
| --- | ---: | ---: | --- | ---: |
| linear + ALT vs linear | +7.0 points | 3.9 | 8 / 5 / 7 | 0.899 (0.027) |
| bounded + ALT vs bounded | +6.0 points | 2.6 | 9 / 3 / 8 | 0.909 (0.023) |
| linear + ALT vs Q-Pooled basis | +43.5 points | 4.9 | 19 / 1 / 0 | 1.039 (0.054) |

The paired SEs and the jackknife were computed after the run from the saved
worker records; they were not prespecified.

### Predictions against outcomes

- **A1: refuted as written, and the reason is informative.** The finding
  replicates strongly where it was found: the Q-Pooled basis, which is the
  serving one, reads +0.765, against +0.717 on the earlier block. It does not
  replicate at the prespecified strength for the rich designs: +0.299 and
  +0.252, under the 0.3 refutation line. Their `alt_excess` and
  `alt * severity` terms already absorb part of the ALT dependence. Controls
  stayed within ±0.04.
- **A2: confirmed.** The ALT term takes the correlation to +0.012 and -0.030.
- **A3: half met.** Coverage gains of 7.0 and 6.0 points clear the 5-point
  prediction, but at about two paired SEs, with 7 and 8 tied triples, in a
  development screen. RMSE fell about 10%: short of the predicted 15%, and
  well clear of the 5% refutation line.
- **A4: confirmed.** Final-stage coverage and RMSE are identical for each pair
  of candidates.
- **A5: confirmed.** The best stage-1 coverage is 93.5%, below 95%. The
  retained-target candidates also read 93.5-94.0%, but with RMSE near 0.076,
  which is a different target, not a better estimate.

### What this establishes, and what it does not

It establishes a mechanism and its size in this generator. The stage-1
contrast of a hepatotoxic arm depends on current ALT through the delayed cost,
and a stage-1 model without an ALT term carries an error that tracks ALT. The
serving basis has no ALT term, and that is where the error is largest. Adding
the term removes the ALT-correlated error and about a tenth of stage-1 RMSE.

It does not establish that the term closes the stage-1 gap. The best
candidate still reads under 95%, its gain is about two paired SEs, and other
continuation structure is still expected to remain. It is not a serving
change. `BLIP_BASIS` is untouched, and adding ALT to it would be a model
change needing its own protocol, measured on both coverage and abstention.
The integrated-continuation work learns transitions from data and should
capture this dependence without naming ALT; this result is the check it
should pass: its stage-1 ALT correlation for hepatotoxic pairs should be near
zero.

This block (203110081) is now consumed development data. The confirmation
block (203010081) stays uninspected.
