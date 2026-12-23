# msk1-v3p: the recalibrated world that holds both curves

Date: 2026-12-23. Plan:
[protocol Section 14 and amendment 14.2](BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md#142-amendment-renormalize-per-hazard-piece-msk1-v3p-2026-12-23),
written before these numbers were computed.
- Code: `breast_patient_agent/real_data/world_v3c.py --form piecewise`.
- Output: `artifacts/msk-chord-20261222/msk1-v3p/report.json` (git-ignored, with
  its source copied in).
- Run time 18 minutes.

**Exploratory. Not a treatment-effect claim and not clinical advice.** Aggregates
only.

## Summary

1. **msk1-v3p is adequate.** This is the first world that matches both observed
   curves and the doubly robust contrast together.
   - Both arms are within 2 points of the observed curves: endocrine 0.5,
     chemotherapy 0.7.
   - The usual-care chemotherapy share is 0.535, against 0.529 observed.
   - The agent's AIPW is not biased where msk1-v3p is true: −0.002, MC SE 0.004.
   - Its exact contrast is the doubly robust estimate, −0.0178.
2. **The disagreement from Section 13 is reproduced.** Where msk1-v3p is true, the
   hazard-model g-formula is biased by −0.007 (MC SE 0.003), towards msk1-v3's
   −0.039. The doubly robust estimators are not biased.
3. **The Section 12 readings, now read:**
   - **The measures repair the interval: not met.** Inflated coverage is 92% at
     n = 698 but 87% at 2,800. The threshold was at least 90% at both sizes.
   - **They cost nothing in safety: met.**
     - Wrong share of gated recommendations: 2.4% and 0.9%.
     - Gated value above usual care at both sizes.
   - **They help patients: not met.**
     - Seeing − blind gated value at 2,800 is **−0.0020** (SE 0.0003).
     - At 698 it is −0.0058 (SE 0.0011).
     - The blind agent delivers more.
4. **The professor's gate fails** for every selector, blind and seeing, at both
   sizes.
5. **Why seeing delivers less while being wrong less often.** This is the breakdown
   committed to in 14.2.
   - At n = 698 the cause is volume. With the tempo measures, the causal gate passes
     in only 52.5% of cohorts, against 95% blind. So seeing recommends to 5.6% of
     patients, against 11.9%.
   - At n = 2,800 the cause is *which* patients.
     - Both recommend to about a quarter of patients, with the same chance (0.77)
       that usual care would have given the other arm.
     - Seeing makes fewer endocrine recommendations (16% against 21%) and twice
       as many chemotherapy ones (8% against 4%).
     - Its recommendations carry less true benefit each: 0.095 against 0.101.
   - In msk1-v3p the patients for whom endocrine is better gain more than the
     patients for whom chemotherapy is better. The contrast quartiles are −0.058,
     +0.006 and +0.038.
   - So the blind agent's tilt towards endocrine finds the larger gains. Its extra
     errors (3.2% against 0.9%) cost less than those gains are worth.

**Reading.** In the fairest world built so far, the tempo measures make the agent
more *accurate*:
- lower regret for every learner and selector;
- a quarter of the wrong recommendations;
- better coverage.

They do not make the gated system more *valuable*. The gated value rewards the
magnitude of the benefits found, not their sign. Here the blind agent's lean
happens to point at the larger ones. Whether that is true of patients, or only of
this world's shape, is not settled by these data.

## The world

| | msk1-v3p |
| --- | ---: |
| δ | 0.500 |
| Scales k_j, pieces 0–3 to 18–24 months | −0.33, −0.17, −0.03, +0.10, +0.23 |
| Chemotherapy hazard multiplier at the 10th percentile of logit e, by piece | 0.31 to 0.53 |
| Chemotherapy hazard multiplier at the 90th percentile of logit e, by piece | 1.14 to 1.99 |
| Exact contrast | −0.0178 |
| Share of patients for whom chemotherapy is better | 0.53 |
| Contrast quartiles | −0.058, +0.006, +0.038 |

Its policy values:

| Policy | Value |
| --- | ---: |
| Oracle | 0.765 |
| Usual care | 0.721 |
| All endocrine | 0.745 |
| All chemotherapy | 0.727 |

Survival by arm and month:

| Arm, source | 6 | 12 | 18 | 24 |
| --- | ---: | ---: | ---: | ---: |
| Endocrine, observed | 0.916 | 0.809 | 0.713 | 0.587 |
| Endocrine, msk1-v3p | 0.916 | 0.811 | 0.718 | 0.590 |
| Chemotherapy, observed | 0.795 | 0.640 | 0.505 | 0.371 |
| Chemotherapy, msk1-v3p | 0.795 | 0.647 | 0.511 | 0.373 |

The scales rise with time. In the late pieces the term holds the treated patients'
curve by raising their hazard, and in the early pieces by lowering it. It is a
fitted correction, not a mechanism.

## Where msk1-v3p is true

These are 40 cohorts of 698 with the tempo adjustment set. Truth is −0.0178.

| Estimator | Bias (MC SE) | Biased here? |
| --- | ---: | --- |
| G-haz | **−0.0071** (.0033) | **yes** |
| G-haz-cf | −0.0069 (.0033) | yes |
| A-haz | −0.0020 (.0039) | no |
| G-pv | −0.0026 (.0038) | no |
| AIPW-pv | −0.0018 (.0041) | no |
| AIPW-pv-strat | −0.0028 (.0042) | no |
| IPW-pv | −0.0145 (.0044) | yes |
| IPW-KM | −0.0154 (.0044) | yes |

## Blind against seeing

There are 40 cohorts per size, paired. "Gated value" is the gated system's value
minus usual care.

| | n = 698, blind | n = 698, seeing | n = 2,800, blind | n = 2,800, seeing |
| --- | ---: | ---: | ---: | ---: |
| Gated value | +0.0100 (.0011) | +0.0042 (.0009) | +0.0206 (.0005) | +0.0186 (.0005) |
| Seeing − blind, gated value | | −0.0058 (.0011) | | **−0.0020 (.0003)** |
| Causal gate passed | 95% | 52.5% | 100% | 100% |
| Recommended share, gate on | 11.9% | 5.6% | 25.5% | 24.5% |
| — endocrine-based | 10.9% | 4.3% | 21.3% | 16.3% |
| — chemotherapy | 1.0% | 1.3% | 4.2% | 8.2% |
| Mean true benefit per recommendation | 0.105 | 0.100 | 0.101 | 0.095 |
| Chance usual care gives the other arm | 0.77 | 0.77 | 0.77 | 0.78 |
| Wrong share of recommendations, gate on | 5.2% | 2.4% | 3.2% | **0.9%** |
| Bias allowance | 0.036 | 0.031 | 0.036 | 0.020 |
| Coverage, nominal / inflated | 78% / 88% | 83% / 92% | 64% / 75% | 79% / 87% |
| Seeing − blind regret, rule selector | | −0.0011 (.0004) | | −0.0022 (.0003) |
| Professor's gate (rule, argmax, uniform) | fails | fails | fails | fails |

The two benefit rows at n = 698 average only over cohorts with any
recommendation: 37 blind, 20 seeing. A gain is the recommended share times the
mean of benefit × chance, so the three rows multiply out to the gated value.

## What changed from msk1-v3

| | msk1-v3 (Section 12) | msk1-v3p |
| --- | --- | --- |
| World's contrast | −0.039 (hazard model) | −0.018 (doubly robust) |
| Seeing − blind gated value, n = 2,800 | −0.0029 (.0004) | −0.0020 (.0003) |
| Seeing's inflated coverage, n = 2,800 | 89% | 87% |
| Wrong share, blind / seeing, n = 2,800 | 0.1% / 0.1% | 3.2% / 0.9% |
| Blind gated value, n = 2,800 | +0.0074 | +0.0206 |

Moving the world's truth to the doubly robust contrast narrowed the seeing agent's
deficit by about a third, but did not close it.
- msk1-v3p also has far more spread of effects between patients. The gated
  system's value roughly triples, and the blind agent's errors become visible
  (3.2%).
- The tempo measures remove most of those errors. The deficit is not only an
artifact of the misfit found in Section 13.

## What this does not establish

- That the doubly robust contrast, or msk1-v3p's spread of effects, is nature's.
  The spread came from a one-parameter correction along the propensity.
- That the blind agent would deliver more on real patients. Its advantage rests on
  this world putting the larger gains where blind already leans.
- Anything about clinical use. Breast remains closed.

## Reproduce

```bash
PYTHONPATH=src:breast_patient_agent python3.11 -m real_data.world_v3c --form piecewise --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/msk1-v3p --replicates 40 --jobs 8
```
