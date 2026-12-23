# msk1-v3: the patient-agent world refitted with disease tempo

Date: 2026-12-23. Plan:
[protocol Section 11](BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md#11-msk1-v3-2026-12-23-a-patient-agent-world-that-knows-disease-tempo),
written before msk1-v3 was fitted.
- Code: `breast_patient_agent/real_data/world_v3.py`.
- Output: `artifacts/msk-chord-20261222/msk1-v3/report.json` (git-ignored, with
  its source copied in).
- Run time 4.6 minutes.
- msk1-v2, refitted by the changed code, matches results-v2 exactly: average
  contrast −0.059, with 97% of patients over the bar.

**Exploratory. Not a treatment-effect claim and not clinical advice.** Aggregates
only.

## Summary

1. **Modelling disease tempo shrinks the world's endocrine advantage by a third.**
   - Average true contrast: −0.059 in msk1-v2, **−0.039** in msk1-v3 (about 0.9 of
     24 months).
   - Patients for whom endocrine is better by the 0.02 bar: 97% → 89%.
   - Chemotherapy is still better for no one.
   - Calibration is within 1 point in both arms, and the usual-care share is
     reproduced.
2. **With tempo modelled, a smaller hidden confounder is enough to flip the
   answer.**
   - In msk1-v3-U(1) (an extra hidden confounder with odds ratio = hazard ratio
     = 2.7), the average contrast is already +0.003.
   - In msk1-v2 the flip needed 3.3 (step 1).
3. **The deployed agent stays safe in msk1-v3, although it cannot see the
   proxies.**
   - At n = 698, the gated system beats usual care by +0.0034 (SE 0.0006), with
     0.13% of its recommendations wrong.
   - By the reading fixed in advance, the bias allowance is **adequate in msk1-v3**
     at both cohort sizes.
4. **Its interval is honest at the real cohort's size, but not at 4×.**
   - Inflated coverage of the true contrast is 92% at n = 698 and **84% at
     n = 2,800**.
   - The bias from the unseen proxies does not shrink with n, while the interval
     does.
5. **The professor's gate fails again**, at both sizes.
   - Core (n = 698) and tabular (n = 2,800) beat every combination.
   - The selection rule now picks equal weights in 19 of 40 cohorts (14 distinct
     vectors, against 23 in msk1-v2).

## The world

**Interaction penalty.** Held-out deviance per patient, 5-fold:

| Penalty | 2 | 8 | 32 | 128 | 512 | 1e6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mean deviance (SE) | 2.582 (.093) | 2.558 (.091) | 2.540 (.089) | **2.534** (.088) | 2.538 (.088) | 2.544 (.089) |

- The minimum is now at 128, where msk1-v2 fell steadily to 1e6.
- The one-SE rule still chooses 1e6, a common effect.
- With tempo modelled, there is a weak, non-significant hint of differences in
  effect between patients.

**Calibration.** Kaplan–Meier, observed / simulated:

| Month | Endocrine | Chemotherapy |
| --- | --- | --- |
| 6 | .916 / .916 | .795 / .796 |
| 12 | .809 / .811 | .640 / .648 |
| 18 | .713 / .718 | .505 / .512 |
| 24 | .587 / .590 | .371 / .373 |

The usual-care chemotherapy share is 0.535 simulated against 0.529 observed.

**Truth**, exact over the 698 rows:

| World | Average contrast | Chemo better | Over bar (\|contrast\| > 0.02) | Quartiles | Largest KM gap |
| --- | ---: | ---: | ---: | --- | ---: |
| msk1-v2 | −0.059 | 0% | 97% | −.077 / −.060 / −.042 | 0.9 pts |
| **msk1-v3** | **−0.039** | 0% | 89% | −.052 / −.039 / −.027 | 0.8 pts |
| msk1-v3-U(0.5) | −0.028 | 0% | 72% | −.037 / −.028 / −.019 | 0.9 pts |
| msk1-v3-U(1) | **+0.003** | 91% | 0% | +.002 / +.004 / +.005 | 1.7 pts |
| msk1-v3-U(1.5) | +0.047 | 100% | 87% | +.029 / +.049 / +.068 | **3.0 pts** |

msk1-v3-U(1.5) misses the 2-point calibration target, so treat it as a stress
point rather than a plausible world.

**Against the expectation fixed in advance.**
- −0.039 is inside the expected −0.04 to 0, but at its edge, not near the
  augmented AIPW value of −0.018.
- The world's model-based contrast is more negative than the AIPW one in both
  worlds: −0.059 against −0.048 in msk1-v2, −0.039 against −0.018 in msk1-v3.
- The gap grew from 0.011 to 0.021. The two estimators differ: one is a hazard
  model with a common effect, the other a doubly robust estimate on pseudo-values.
- This round does not explain the gap. Read msk1-v3 as an upper bound on the
  endocrine advantage that these covariates support, not as a point estimate.

## The two agents together in msk1-v3

There are 40 cohorts per row, with seeds as in results-v2. The agent is the
deployed one and sees only the 17 primary features, not P1–P5.

**Regret against the exact oracle** (mean, SE):

| | core | history | full | tabular | uniform | rule | CV single | system gate off | system gate on | usual care |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| n = 698 | **.0025** (.0005) | .0069 | .0074 | .0031 | .0036 | .0036 | .0049 | .0169 | .0199 | .0233 |
| n = 2,800 | .0010 | .0044 | .0052 | **.0008** (.0002) | .0015 | .0015 | .0019 | .0093 | .0159 | .0233 |

**The professor's gate.** The rule must beat each learner by more than 2 SE.

| | rule − core | rule − history | rule − full | rule − tabular | rule − CV single | Passes? |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| n = 698 | −.0011 (.0004) | +.0033 (.0004) | +.0037 (.0005) | −.0005 (.0005) | +.0013 (.0004) | no |
| n = 2,800 | −.0005 (.0002) | +.0029 (.0003) | +.0037 (.0003) | −.0007 (.0002) | +.0004 (.0003) | no |

The combination beats the CV-chosen single learner by 3 SE at n = 698, but not
the best fixed learner.

**The assisted system against usual care:**

| | Gate off | Gate on | Recommended share, off / on | Wrong share, off / on |
| --- | ---: | ---: | --- | --- |
| n = 698 | +.0064 (.0009) | +.0034 (.0006) | 19.5% / 9.7% | 0.4% / 0.1% |
| n = 2,800 | +.0140 (.0005) | +.0074 (.0006) | 42.2% / 19.9% | 0.3% / 0.1% |

**Other quantities:**
- The cohort gate passed in 95% of cohorts at n = 698 and in all of them at
  n = 2,800.
- The bias allowance averaged 0.032 at both sizes.

**Interval coverage of the true contrast:**

| | Raw | Inflated by 1.25 | Median SE / error |
| --- | ---: | ---: | ---: |
| n = 698 | 84% | **92%** | 1.20 |
| n = 2,800 | 75% | **84%** | 0.89 |

**By the readings fixed in advance:**
- The allowance is *adequate in msk1-v3* at both sizes: wrong share at most 5%,
  and value at or above usual care.
- The interval is *honest in msk1-v3* at n = 698 (92%), but **not at n = 2,800**
  (84%).

## How to read this

- **Why the agent is safe despite being blind to the proxies.** In msk1-v3
  endocrine is still truly better for everyone. The confounding the agent cannot
  see pushes its estimate further in the right direction, so it is overconfident
  but rarely wrong. That shows up as lost coverage, not as wrong recommendations.
  If the hidden part pointed the other way, the same blindness would cause harm,
  as it did in MSK1-U(1.5).
- **Coverage falling with n is the signature of unadjusted bias.** It argues for
  giving the agent P1–P5 before any larger data set, such as GENIE BPC, is used.
- **The tipping point moved.** With tempo in the world, an extra hidden confounder
  of odds ratio = hazard ratio of about 2.7 already removes the difference. The
  real-data question is closer to equipoise than msk1-v2 suggested.
- **msk1-v3 should replace msk1-v2** as the primary world for further joint
  studies. msk1-v2 overstates the effect the joint studies are built on.

## Not done this round

- An agent that also sees P1–P5. This was planned as the next comparison.
- MSK1-U joint studies on top of msk1-v3. Only the worlds' truth is reported.
- An explanation of why the world and AIPW contrasts differ by 0.021.

## Reproduce

```bash
PYTHONPATH=src:breast_patient_agent python3.11 -m real_data.world_v3 --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/msk1-v3 --replicates 40 --jobs 8
```
