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

Pending: added in the commit after the run.
