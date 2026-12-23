# Why the world and the doubly robust estimate disagree

Date: 2026-12-23. Plan:
[protocol Section 13](BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md#13-why-the-world-and-the-doubly-robust-estimate-disagree-2026-12-23),
written before any of these numbers was computed.
- Code: `breast_patient_agent/real_data/gap.py`.
- Output: `artifacts/msk-chord-20261222/gap-v1/report.json` (git-ignored, with its
  source copied in).
- Run time 5.5 minutes.

**Exploratory. Not a treatment-effect claim and not clinical advice.** Aggregates
only.

## Summary

1. **The doubly robust machinery is not the cause.**
   - We drew cohorts from the worlds themselves, where the hazard model is true.
   - There, AIPW on pseudo-values finds the truth: bias −0.003 (Monte Carlo SE
     0.005) with tempo, −0.002 (0.005) without.
   - Its small bias points away from 0, not towards it. It would have to point
     towards 0 by at least 0.011 to explain half the gap.
2. **Neither shrinkage nor the common-effect form explains it.**
   - Removing almost all of the ridge on covariate effects moves the world's
     contrast by only +0.002.
   - Allowing differences in effect between patients (interaction penalty 128)
     moves it by +0.004.
   - Together they give +0.006, against a gap of 0.021.
3. **The hazard model misfits the real data where the weights look.**
   - With the hazard model as the outcome model, the doubly robust correction is
     **+0.028** on the real cohort (tempo set) and +0.016 (primary set).
   - In cohorts drawn from the world it is −0.002 (tempo set) and +0.002 (primary
     set).
   - Corrected, the hazard model's estimate becomes −0.013, against AIPW's −0.018.
     That misses the attribution threshold fixed in advance (within 0.005) by
     0.0001, in both adjustment sets.
   - It is the only cause that comes close.
4. **Every estimator that uses the propensity lands nearer 0 than the world.**
   - On the real cohort with tempo, the eight estimators run from −0.041 (the
     world's g-formula, cross-fitted) to −0.013. The three doubly robust ones are
     the closest to 0.
   - Where the world is true, all eight are within 0.011 of its truth.
5. **Censoring is descriptive only, and inconclusive.** Endocrine patients are
   censored before 24 months almost twice as often (25% against 14%), and better-prognosis
   patients more often in both arms. That pattern is partly mechanical, because
   patients who die cannot be censored, so it neither shows nor rules out censoring
   that depends on covariates.

**Reading.**
- The worlds fit the marginal survival curves (within 1 point) and recover their
  own truth.
- On the real data, though, their conditional treatment contrast is more negative
  than what weighting-based and doubly robust estimators find. The weighting
  corrects the hazard model by a lot on real data and by nothing in the worlds.
  That is the signature of an outcome model that is wrong for these data, not of a
  biased estimator.
- **So msk1-v3's truth overstates the endocrine advantage by about 0.02 relative
  to the doubly robust estimates.** That is why the blind agent, whose bias points
  the same way, looked better than the seeing one (Section 12).

## Real cohort

Each figure is the mean RMST24 contrast, chemotherapy minus endocrine, as a
fraction of 24 months. The two doubly robust SEs are about 0.025.

| Estimator | Primary set | Primary + tempo |
| --- | ---: | ---: |
| G-haz (the world's g-formula) | **−0.059** | **−0.039** |
| G-haz-cf (cross-fitted) | −0.059 | −0.041 |
| G-pv (linear outcome model on pseudo-values) | −0.052 | −0.031 |
| IPW-KM (weighted Kaplan–Meier) | −0.050 | −0.030 |
| IPW-pv (weighted pseudo-values) | −0.050 | −0.030 |
| AIPW-pv (the agent's estimator) | **−0.048** (SE .025) | **−0.018** (SE .025) |
| AIPW-pv, arm-stratified pseudo-values | −0.047 | −0.016 |
| A-haz (hazard model + weighting) | −0.043 (SE .024) | −0.013 (SE .025) |
| Gap, G-haz − AIPW-pv | −0.011 | −0.021 |

**World-form variants** (G-haz on the real cohort, primary + tempo):

| Main-effect ridge | Interaction 1e6 (common effect) | Interaction 128 |
| ---: | ---: | ---: |
| 0.01 | −0.037 | −0.033 |
| 2 (primary) | −0.039 | −0.035 |
| 10 | −0.046 | −0.042 |

Without tempo the same pattern is smaller: −0.057 to −0.065.

## Where the world is true

There are 40 cohorts of 698 drawn from each world, under usual care and with its
per-arm censoring. The hazard model is refitted on each draw.

| Estimator | msk1-v2: bias (MC SE) | msk1-v3: bias (MC SE) | Biased here? (both) |
| --- | ---: | ---: | --- |
| G-haz | −0.002 (.004) | +0.000 (.004) | no |
| G-haz-cf | −0.003 (.004) | +0.000 (.004) | no |
| A-haz | −0.001 (.005) | −0.002 (.005) | no |
| G-pv | −0.005 (.004) | −0.004 (.004) | no |
| AIPW-pv | −0.002 (.005) | −0.003 (.005) | no |
| AIPW-pv-strat | −0.002 (.005) | −0.003 (.005) | no |
| IPW-pv | **−0.011** (.004) | **−0.011** (.004) | **yes** |
| IPW-KM | **−0.012** (.005) | **−0.011** (.004) | **yes** |

The truths are −0.059 (msk1-v2) and −0.039 (msk1-v3).
- Weighting alone is biased by about −0.011 in both worlds. The likely reason is
  that the ridge-10 propensity under-adjusts.
- Read that way, the real-data IPW values (−0.030 with tempo) correspond to about
  −0.019, in line with AIPW.
- This is an interpretation, not a fixed-in-advance reading.

**The doubly robust correction to the hazard model** (A-haz − G-haz-cf):

| | Real cohort | Drawn from the world (mean of 40) |
| --- | ---: | ---: |
| Primary set | +0.016 | +0.002 |
| Primary + tempo | **+0.028** | −0.002 |

## Censoring before 24 months (real cohort)

Tertiles are of the msk1-v3 predicted RMST24 under the arm received. Cells under 11
are suppressed.

| | Worst third | Middle third | Best third | All |
| --- | --- | --- | --- | ---: |
| Endocrine-based | n = 45, suppressed | n = 110, 0.209 | n = 174, 0.305 | 0.246 |
| Chemotherapy | n = 187, 0.107 | n = 123, 0.163 | n = 59, suppressed | 0.136 |

## Against the attribution rules fixed in advance

| Cause | Result | Attributed? |
| --- | --- | --- |
| AIPW machinery | bias −0.003 (0.005), away from 0 | no |
| Shrinkage (ridge 0.01 vs 2) | +0.002 | no |
| Form (interaction 128 vs 1e6) | +0.004 | no |
| Misfit (doubly robust correction) | +0.028; corrected estimate 0.0051 from AIPW-pv | **at the threshold, not attributed by 0.0001** |
| Censoring | descriptive, mechanically confounded by death | not testable here |

## What this changes

- **The fair test of the seeing agent needs a different world.** msk1-v3's
  conditional contrast is off by about 0.02 in the direction that rewards the
  blind agent.
- **A natural next world.** Keep msk1-v3's covariate effects and survival curves,
  and shift the chemotherapy arm's baseline hazard by one scalar, so that its
  g-formula contrast equals the doubly robust estimate. Then check calibration
  again.
- **The agent's AIPW diagnostics are vindicated** where they can be checked. They
  recover the truth when the model holds, and their disagreement with the world on
  real data comes from the world.
- **Weighting alone should not be used as a check in this design.** It is biased by
  about −0.011 even where the model holds.

## What this does not establish

- Which contrast is closer to nature: all eight estimators share the same measured
  covariates, so none sees confounding beyond them.
- Whether covariate-dependent censoring biases the pseudo-value estimators on the
  real cohort. The simulated censoring depends on the arm only.

## Reproduce

```bash
PYTHONPATH=src:breast_patient_agent python3.11 -m real_data.gap --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/gap-v1 --replicates 40 --jobs 8
```
