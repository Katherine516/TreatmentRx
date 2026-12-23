# msk1-v3c: a world recalibrated to the doubly robust contrast

Date: 2026-12-23. Plan:
[protocol Section 14 and amendment 14.1](BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md#14-msk1-v3c-a-world-recalibrated-to-the-doubly-robust-contrast-2026-12-23),
written before these numbers were computed.
- Code: `breast_patient_agent/real_data/world_v3c.py`.
- Output: `artifacts/msk-chord-20261222/msk1-v3c/report.json`. The failed first
  launch is kept as `msk1-v3c-centred-failed/`, which holds only its source copy.
  Both are git-ignored.
- Run time 26 minutes.

**Exploratory. Not a treatment-effect claim and not clinical advice.** Aggregates
only.

## Summary

1. **The world as first planned could not be built.**
   - The centred propensity term saturates. The world's contrast peaks at about
     −0.029 and never reaches the target of −0.0178.
   - Amendment 14.1 replaced centring with a renormalization that holds the treated
     patients' mean chemotherapy RMST24 fixed. That form reaches the target at
     δ = 0.43.
2. **msk1-v3c is not adequate.** The rule fixed in advance needs both arms within 2
   points of the observed curves.
   - The endocrine arm is within 0.5 points.
   - The chemotherapy arm misses by **3.9 points**: 4.1 points high at 24 months,
     1.7 points low at 6 months.
   - Holding the treated patients' RMST fixed kept the area under their curve, but
     not its shape.
   - The constant-multiplier comparison misses by the same 3.9 points, as expected.
3. **Where msk1-v3c is true, the Section 13 picture reverses, as predicted.**
   - The agent's AIPW recovers the truth: bias −0.002 (Monte Carlo SE 0.004).
   - The world's own hazard-model g-formula, which lacks the new term, is biased by
     **−0.007** (MC SE 0.003), towards msk1-v3's −0.039.
   - So a hazard model that misfits where the weights look reproduces, in
     simulation, the disagreement seen on real data.
   - This part does not depend on adequacy. It concerns estimators inside a world
     whose truth is known, not that world's resemblance to the data.
4. **Blind against seeing: reported, not read**, per the adequacy rule. The
   professor's gate fails in every configuration.

**What this means.**
- Within this hazard-model family, a cohort contrast of −0.018 and the observed
  chemotherapy curve could not both be reached with one extra parameter.
- That is consistent with Section 13: the doubly robust estimate and a good fit to
  the observed curves pull the model in different directions.
- A world that satisfies both needs more structure. One example is a renormalization
  per hazard piece, which would hold the treated patients' curve at every cut
  instead of only its area.

## The world

| | msk1-v3c | Constant multiplier (comparison) |
| --- | ---: | ---: |
| δ | 0.428 | −0.116 (hazard ratio 0.891) |
| Scale k(δ) | −0.082 | none |
| Chemotherapy hazard multiplier at the 10th / 90th percentile of logit e | 0.48 / 1.49 | 0.89 everywhere |
| Mean multiplier among patients who received chemotherapy | 1.003 | 0.891 |
| Exact contrast | −0.0178 | −0.0178 |
| Share of patients for whom chemotherapy is better | 0.53 | 0.00 |
| Endocrine arm, maximum KM gap | 0.5 points | 0.5 points |
| Chemotherapy arm, maximum KM gap | **3.9 points** | **3.9 points** |
| Usual-care chemotherapy share (observed 0.529) | 0.535 | 0.535 |

Chemotherapy arm survival, observed against msk1-v3c:

| Months | 6 | 12 | 18 | 24 |
| --- | ---: | ---: | ---: | ---: |
| Observed | 0.795 | 0.640 | 0.505 | 0.371 |
| msk1-v3c | 0.778 | 0.643 | 0.523 | 0.410 |

msk1-v3c's policy values, in RMST24 fraction:

| Policy | Value |
| --- | ---: |
| Oracle | 0.763 |
| Usual care | 0.722 |
| All endocrine | 0.745 |
| All chemotherapy | 0.727 |

## Where msk1-v3c is true

These are 40 cohorts of 698 with the tempo adjustment set. Truth is −0.0178.

| Estimator | Bias (MC SE) | Biased here? |
| --- | ---: | --- |
| G-haz (the world's g-formula, refitted on each draw) | **−0.0069** (.0034) | **yes** |
| G-haz-cf | −0.0068 (.0034) | yes |
| A-haz | −0.0026 (.0039) | no |
| G-pv | −0.0031 (.0039) | no |
| AIPW-pv (the agent's estimator) | −0.0024 (.0042) | no |
| AIPW-pv-strat | −0.0032 (.0043) | no |
| IPW-pv | −0.0147 (.0045) | yes |
| IPW-KM | −0.0154 (.0045) | yes |

Readings fixed in Section 14:
- AIPW-pv recovers the truth, as expected.
- G-haz is biased towards msk1-v3's contrast, as expected. It goes about a third of
  the way from −0.018 to −0.039.
- Weighting alone is biased by about −0.015, as in Section 13.

## Blind against seeing (not read: the world is not adequate)

There are 40 cohorts per size, paired. "Gated value" is the gated system's value
minus usual care.

| | n = 698, blind | n = 698, seeing | n = 2,800, blind | n = 2,800, seeing |
| --- | ---: | ---: | ---: | ---: |
| Gated value | +0.0094 (.0011) | +0.0036 (.0008) | +0.0190 (.0005) | +0.0167 (.0005) |
| Seeing − blind, gated value | | −0.0058 (.0010) | | −0.0023 (.0003) |
| Recommended share, gate on | 11.5% | 5.0% | 24.2% | 22.9% |
| Wrong share of recommendations, gate on | 4.8% | 3.7% | 3.4% | **0.9%** |
| Causal gate passed | 95% | 52.5% | 100% | 100% |
| Bias allowance | 0.036 | 0.033 | 0.036 | 0.019 |
| Coverage, inflated interval | 88% | 92% | 77% | 88% |
| Seeing − blind regret, rule selector | | −0.0008 (.0003) | | −0.0020 (.0003) |
| Professor's gate (rule, argmax, uniform) | fails | fails | fails | fails |

Descriptively:
- Seeing learns better policies, with lower regret for every selector at 2,800.
- It makes far fewer wrong recommendations, and its intervals cover better.
- Yet its gated value is lower, at both sizes. This is not explained here.
- Had the world been adequate, the three Section 12 readings would have gone:
  - interval repaired: no, 88% at 2,800;
  - safety: yes;
  - helps patients: no.

## What this does not establish

- That the doubly robust contrast is the true one. All estimators share the same
  measured covariates.
- Anything about the agents from the joint results. The world failed the adequacy
  rule.

## Reproduce

```bash
PYTHONPATH=src:breast_patient_agent python3.11 -m real_data.world_v3c --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/msk1-v3c --replicates 40 --jobs 8
```
