# The TreatmentRx agent that sees disease tempo

Date: 2026-12-23. Plan:
[protocol Section 12](BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md#12-the-agent-that-sees-disease-tempo-2026-12-23),
written before the agent was fitted.
- Code: `breast_patient_agent/real_data/tempo_agent.py`, plus optional tempo
  columns in `agent.py`.
- Output: `artifacts/msk-chord-20261222/tempo-agent-v1/report.json` (git-ignored,
  with its source copied in).
- Run time 23 minutes.
- The blind agent's results reproduce the msk1-v3 run exactly, cohort for cohort.

**Exploratory. Not a treatment-effect claim and not clinical advice.** Aggregates
only. The deployed agent and serving are unchanged.

## Summary

1. **On the real cohort, the agent that sees tempo has nothing left to gain.**
   - Its nested value over usual care falls from +0.031 (SE 0.018) to
     **+0.0008 (SE 0.020)**.
   - Its AIPW contrast is −0.018 (SE 0.025), as it must be: the check holds
     exactly.
   - At the default gate (Γ = 1) it recommends to fewer than 11 patients.
2. **Its own learners disagree with its doubly robust estimate.**
   - The learners' mean contrast is about −0.062, against the AIPW's −0.018.
   - So the calibration part of the allowance rises to **0.044**, from 0.016.
   - The learners are outcome regressions, and they do not move with the tempo
     measures the way the weighting does. This is the same gap as between the
     msk1-v3 world (−0.039) and AIPW.
3. **In msk1-v3, seeing tempo makes the interval more honest but costs value.**
   By the readings fixed in advance:
   - **Repairs the interval: no, by a hair.** Inflated coverage is 95% at n = 698
     and **89%** at 2,800, against 92% and 84% for the blind agent. Paired gains are
     +2.9 pts (SE 1.2) and +4.7 pts (SE 1.7). The target was 90% at both sizes.
   - **Costs nothing in safety: yes.** Wrong share 1.2% and 0.06%, and the gated
     value is above usual care at both sizes.
   - **Helps patients: no.** Seeing minus blind gated value is −0.0021 (SE 0.0005)
     at n = 698 and **−0.0029 (SE 0.0004)** at 2,800. The seeing agent is higher in
     only 5 of 40 cohorts at n = 698 and 4 of 40 at 2,800.
4. **Why seeing loses value here.**
   - In msk1-v3 endocrine is truly better for everyone. The blind agent's bias
     happens to point the right way, so it recommends more (19.9% against 11.5% at
     n = 2,800) and gains more.
   - The seeing agent is less biased, so it stays silent more.
   - With 24 columns, the cohort gate also fails in 48% of cohorts at n = 698,
     against 5% for the blind agent. Those cohorts are blocked entirely.
5. **The professor's gate fails again**, and by more. The extra columns add
   variance to the history and full learners (regret up by 0.0014 to 0.0024),
   while core and tabular are unchanged.

## 1. The real cohort

| | Blind (results-v2) | Seeing tempo |
| --- | --- | --- |
| Rule weights | core .25, history .5, tabular .25 | core .25, full .5, tabular .25 |
| CV value: core / history / full / tabular | .740 / .748 / .748 / .753 | .716 / .723 / .714 / .734 |
| Nested value − observed (SE) | +0.031 (0.018) | **+0.0008 (0.020)** |
| AIPW contrast (SE) | −0.048 (0.025) | −0.018 (0.025) |
| Cohort gate | passed (ESS/n .77/.72, SMD .057) | passed (ESS/n .68/.72, SMD .074) |
| B_loo, largest group | 0.033 (CA15-3) | 0.014 (P1 CEA); CA15-3 now 0.009 |
| B_cal | 0.016 | **0.044** |
| Bias allowance | 0.033 | 0.044 |
| Recommend, gate off | 98 (almost all endocrine) | 77 (all endocrine) |
| Recommend, Γ = 0.5 / 1 / 2 | 52 / <11 / 0 | 13 / <11 / 0 |
| Equipoise at Γ = 1 | 651 | 644 (recommend and review together 54) |
| Positivity review | <11 | 24 |
| Bootstrap / sandwich SE, median | 0.88 | 0.83 |

**Reading the table:**
- The CV values are lower for the seeing agent. They are scored with the
  tempo-aware propensity, so the two columns are not directly comparable.
- The nested value against usual care is comparable, and it says the same thing:
  once tempo is in the adjustment, the observed data show no gain from following
  the agent.
- The history learner with tempo would give chemotherapy to 36% of patients, the
  combination to 14%.

## 2. Blind against seeing, in msk1-v3

There are 40 cohorts per size, and they are the same cohorts for both agents.
Differences are seeing minus blind, paired by cohort.

| | n = 698, blind | n = 698, seeing | n = 2,800, blind | n = 2,800, seeing |
| --- | ---: | ---: | ---: | ---: |
| Gated value − usual care | +.0034 (.0006) | +.0013 (.0004) | +.0074 (.0006) | +.0044 (.0004) |
| Recommended share (gate on) | 9.7% | 3.6% | 19.9% | 11.5% |
| Wrong share of recommended | 0.1% | 1.2% | 0.1% | 0.06% |
| Cohort gate passed | 95% | **52.5%** | 100% | 100% |
| Bias allowance | .032 | .030 | .032 | .034 |
| Inflated coverage | 92% | **95%** | 84% | **89%** |
| Regret: rule | .0036 | .0050 | .0015 | .0018 |
| Regret: core / tabular (best single) | .0025 / .0031 | .0025 / .0031 | .0010 / .0008 | .0010 / .0008 |

**Paired, seeing − blind (mean, SE, share of cohorts where seeing is higher):**

| | n = 698 | n = 2,800 |
| --- | --- | --- |
| Gated value | −.0021 (.0005), 12.5% | −.0029 (.0004), 10% |
| Recommended share | −.061 (.015) | −.084 (.013) |
| Inflated coverage | +.029 (.012) | +.047 (.017) |
| Regret: history | +.0024 (.0004) | +.0024 (.0002) |
| Regret: full | +.0014 (.0004) | +.0020 (.0002) |
| Regret: rule | +.0014 (.0005) | +.0004 (.0003) |

**The professor's gate (seeing agent).** It fails at both sizes. The rule loses
to core (−.0025 and −.0008) and to tabular (−.0019 and −.0011).

## How to read this

- **Seeing more is not automatically better for patients in this world.** In
  msk1-v3 the blind agent's confounding pushes it towards the treatment that is
  truly better there, so its bias is rewarded. In a world where the same blind
  spot pointed the other way, the result would reverse. The evaluation can only
  be as fair as the world.
- **The world itself sides with the outcome models.**
  - msk1-v3 is a hazard model, and its truth (−0.039) agrees with the agent's
    outcome-regression learners (about −0.06), not with the doubly robust estimate
    (−0.018).
  - That 0.02 gap now decides whether seeing tempo looks good or bad. It is no
    longer a footnote.
  - Before more agent changes, the next thing to establish is why a hazard model
    with the same covariates and the AIPW estimate disagree. Possible reasons:
    - outcome-model misspecification;
    - the common-effect assumption;
    - pseudo-value behaviour under arm-specific censoring.
- **Honesty and value trade off here.** The seeing agent's intervals cover
  better and its safety is unchanged. It speaks less, and when the blind agent's
  bias points the right way, speaking less costs value.
- **The deployed agent stays as it is.** Nothing here argues for promoting the
  seeing agent. Nothing argues for keeping the measures out either, once the world
  gap is understood.

## Not done

- MSK1-U joint studies on top of msk1-v3 for either agent.
- A world fitted to agree with the doubly robust contrast, which would be the fair
  test of the seeing agent.

## Reproduce

```bash
PYTHONPATH=src:breast_patient_agent python3.11 -m real_data.tempo_agent --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/tempo-agent-v1 --replicates 40 --jobs 8
```
