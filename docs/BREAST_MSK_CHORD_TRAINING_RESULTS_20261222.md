# MSK-CHORD: training both agents, and the v2 fixes decided by Fable

Date: 2026-12-22. Protocol: [BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md](BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md).
Exploratory development evidence on real records. **Not a treatment-effect claim
and not clinical advice.**
- Code is in `breast_patient_agent/real_data/`; tests are in
  `breast_patient_agent/tests/test_real_data.py`.
- Results, the patient-level extract and a copy of the run's source stay in the
  git-ignored `artifacts/msk-chord-20261222/`. Every number below is aggregate;
  counts under 11 are shown as "<11".

## Cohort

- **Who.** HR+/HER2- metastatic breast cancer, after a first CDK4/6 inhibitor,
  with a next line on or after sequencing.
- **Size.** 698 patients: 369 had chemotherapy next, 329 had endocrine-based
  therapy.
- **Outcome.** Restricted mean survival to 24 months (RMST24), as the fraction of
  24 months alive.
- **Raw survival.** RMST24 was 15.7 months on chemotherapy and 19.3 on
  endocrine-based therapy.
- **The arms differ in how sick patients were.** Chemotherapy patients had more
  visceral disease (87% vs 74%) and liver disease (63% vs 45%), a shorter CDK4/6
  course (median 5.5 vs 9.9 months), and more ECOG 2+.
- **ECOG is missing for half the cohort** (350 of 698).

## What changed between v1 and v2

| Round | Who decided | What |
| --- | --- | --- |
| v1 | protocol | Four learners and a weighted combination (argmax of 35 CV scores). TreatmentRx's DecisionLayer, with `diagnostics_passed=True` hard-coded. Patient-agent world MSK1, with per-arm covariate effects at ridge 2. |
| v2 | Fable (separate reviewer model), decided before any v2 number existed | D1 causal gate with bias allowance. D2 hidden-confounder worlds. D3 cross-validated heterogeneity penalty and per-arm censoring. D4 uniform-unless-clearly-better selection and nested value. D5 coverage and bootstrap check. D6 ECOG and censoring sensitivity. D7 subgroup tables. Plus bug fixes. Details: protocol Section 9. |

## 1. The TreatmentRx agent on the real cohort

| | v1 (gate off) | v2 gate on, Gamma 0.5 | **v2 gate on, Gamma 1** | v2 gate on, Gamma 2 |
| --- | ---: | ---: | ---: | ---: |
| Recommend | 98 | 52 | **<11** | 0 |
| Equipoise | 572 | 608 | 651 | 660 |
| Review | 28 | 38 | suppressed* | 38 |

\* Recommend and review together are 47 at Gamma 1. Review is suppressed only so that the
recommend count cannot be recovered by subtraction.

The v1 column is the v2 code with the gate turned off, which is how v1 behaved.
Recommendations are almost all for endocrine-based therapy.

**Causal diagnostics.**
- The cohort check passes:
  - ESS/n is 0.77 for endocrine and 0.72 for chemotherapy.
  - The largest weighted SMD is 0.057.
  - No propensity sits at the clip.
- Cross-fitted AIPW contrast, chemotherapy minus endocrine: **-0.048 (SE 0.025)**.
- **The bias allowance is B = 0.033.** It comes from dropping CA15-3: one covariate
  group moves the estimate by more than the 0.02 bar.
- B_cal is 0.016: the learners' mean contrast is more negative than the AIPW one.
- No recommendation that survives the gate has a lower bound at or below the bar
  after the allowance.

**Policy value.**
- The nested cross-fitted value of the selection procedure is 0.755 (SE 0.022).
  The maximum CV score was 0.759, so the nested value is lower, as expected.
- Against the observed usual-care value of 0.724, the gain is +0.031 (paired
  SE 0.018). That is not distinguishable from zero.

**Sensitivity analyses.**
- ECOG-available subset (n = 348): AIPW contrast -0.054 (SE 0.039).
- Arm-stratified pseudo-values: AIPW contrast -0.047 (SE 0.025).
- Both are within one SE of the primary.

**Intervals.** A 200-draw patient bootstrap gives a median SE of 0.88 times the
sandwich SE (quartiles 0.84 to 0.93). The sandwich is not too narrow here.

**Subgroups.** Status splits by approximate age band, smoking class and race show
no visible concentration. Nearly all patients are in equipoise in every subgroup.
Small cells are suppressed in the local report.

**Reading.**
- Without the gate, the agent recommended a treatment for 98 patients, almost all
  endocrine-based, on an average contrast that is under two SEs from zero.
- One measured covariate alone shifts that contrast by more than the action bar.
- With the gate, the agent says what the data support: mostly equipoise.

## 2. The patient agents (worlds fitted to the data)

**Calibration (D3).** The cross-validated deviance falls steadily as the penalty
on arm-specific covariate effects rises (2.534 at penalty 2, 2.509 at 1e6).
- **The data do not support effect heterogeneity**, so msk1-v2 is a
  common-effect world.
- In it, endocrine-based therapy is better for every patient. The average effect
  is -0.059, about 1.4 months of the 24.
- v1's apparent heterogeneity (chemotherapy better for 12.6% of patients) was
  regression noise.
- Simulated Kaplan–Meier curves are within 0.9 points of the observed ones at 6,
  12, 18 and 24 months in both arms. The usual-care chemotherapy share is 0.535,
  against 0.529 observed.

**Hidden-confounder worlds (D2).** Each world reproduces what the data show, but
its truth differs:

| World | Largest KM gap | True average effect | Patients for whom chemo is better |
| --- | ---: | ---: | ---: |
| msk1-v2 (no hidden confounder) | 0.9 pts | -0.059 | 0% |
| MSK1-U(0.5) | 0.6 pts | -0.048 | 0% |
| MSK1-U(1) | 1.3 pts | -0.016 | 0% |
| MSK1-U(1.5) | **2.6 pts** | **+0.031** | **99%** |

At gamma 1.5, a hidden confounder of plausible size reverses the answer:
chemotherapy becomes better for almost everyone. The data cannot tell this world
from the others. Its calibration gap exceeds the 2-point target, mainly in the
tails, because matching each patient's RMST24 does not match the whole curve.

## 3. The two agents together: the gate and the assisted system

40 independent cohorts per row, each the size of the real cohort (698), seeds
from 20261223. Regret is against the exact oracle of each world.

**Is the learner combination better than every single learner?** It must beat
each one by more than 2 SE.

| World | best single (regret) | uniform | v1 argmax | v2 rule | passes? |
| --- | --- | ---: | ---: | ---: | --- |
| msk1-v2, N = 698 | core .0028 | .0043 | .0055 | .0053 | no |
| msk1-v2, N = 2,800 | tabular .0009 | .0015 | .0023 | .0021 | no |
| penalty 2 (v1-like heterogeneity) | core .0050 | .0053 | .0065 | .0064 | no |
| MSK1-U(0.5) | tabular .0023 | .0031 | .0035 | .0035 | no |
| MSK1-U(1) | tabular .0009 | .0012 | .0016 | .0015 | no |
| MSK1-U(1.5) | full .0260 | .0286 | .0279 | .0281 | no |

- **The gate fails in every world and with every selector.** The smallest
  learners (core, tabular) win when the truth is a common effect.
- The combination beats the CV-chosen single learner by little or nothing.
- The new rule did not stabilize the weights. It chose 23 different weight vectors
  in 40 cohorts (v1 argmax: 24). Fable's criterion was at most 10, so this part
  of D4 did not work.
- Fixed uniform weights had the lowest regret of the three selectors in every
  world except MSK1-U(1.5). It is still worse than the best single learner.

**The assisted system against usual care** (positive = better):

| World | gate off | gate on | wrong share of recommendations, off / on |
| --- | ---: | ---: | ---: |
| msk1-v2 | +.0096 (SE .0013) | +.0045 (.0008) | 0.7% / 0.1% |
| msk1-v2, N = 2,800 | +.0215 (.0008) | +.0108 (.0008) | 0.1% / 0.0% |
| penalty 2 | +.0114 (.0012) | +.0052 (.0009) | 2.6% / 1.9% |
| MSK1-U(0.5) | +.0078 (.0009) | +.0031 (.0007) | 2.6% / 0.9% |
| MSK1-U(1) | +.0030 (.0004) | +.0013 (.0003) | 0.8% / 0.6% |
| MSK1-U(1.5) | **-.0042 (.0006)** | **-.0018 (.0004)** | 92% / 91% |

- **Up to gamma 1, the gated system is safe and still better than usual care.**
  Wrong recommendations are at most 0.9%, against Fable's 5% limit. The gate
  costs about half the gain where no hidden confounder exists.
- **At gamma 1.5, both systems are worse than usual care.** The gate halves the
  harm but cannot prevent it. The allowance stays near 0.033 in every world,
  while the real bias there is about 0.09.
  - A leave-one-group-out allowance measures sensitivity to measured
    covariates. It cannot see a confounder that was never measured.
  - The cohort check still passed in 83% of these cohorts.
  - This is the allowance's limit, as Fable specified. It is not fixed in this
    round.

**Interval coverage of the true contrast** (sandwich, raw / 1.25x inflated):

| World | raw | inflated |
| --- | ---: | ---: |
| msk1-v2 | 90% | 96% |
| MSK1-U(1) | 72% | 84% |
| MSK1-U(1.5) | 48% | 63% |

Without hidden confounding the guarded interval is honest. With it, the interval
covers the biased quantity, not the truth.

## Against Fable's success criteria

| Decision | Result |
| --- | --- |
| D1 gate | **Works.** Real-data recommendations at Gamma 1 drop to <11. B = 0.033 (Fable expected at least 0.032). None survives at or below the bar. |
| D2 hidden confounding | **Works up to gamma 1.** Calibration within 2 points; gated system safe and better than usual care. **At gamma 1.5:** calibration 2.6 points, and the system is worse than usual care. Recorded as the allowance's limit. |
| D3 heterogeneity | **Works.** CV supports no heterogeneity; calibration within 1 point. |
| D4 selection | **Partly.** No worse than the v1 argmax, and the nested value is below the max. Not stabilized: 23 weight vectors, not at most 10. The professor's gate fails everywhere. |
| D5 intervals | **Works** without hidden confounding: 96% inflated coverage, bootstrap/sandwich ratio 0.88. |
| D6 sensitivity | **Works.** Both within one SE. |
| D7 subgroups | **Works.** No cell under 11 reported. |

## What this means

1. **The causal gate should stay.** It turned 98 confident recommendations on
   confounded data into near-silence. In the worlds it kept wrong recommendations
   under 1% up to a moderate hidden confounder.
2. **These data cannot rule out a reversal.** A hidden confounder of odds ratio
   about 4.5 (gamma 1.5) on both treatment choice and mortality flips the answer
   while matching everything observed. Only data on why chemotherapy was chosen
   (visceral crisis, symptoms, tempo) can narrow this. That is a question for the
   oncologist and the data custodian, not for more modelling.
3. **The professor's gate still fails on real-shaped data.** With a common effect,
   the simplest learner is best and combining costs a little. This matches the
   synthetic headroom screens: an ensemble helps only where learners err
   differently.
4. **Selector tuning stops here**, as Fable required.

## Follow-up (2026-12-23)

Step 1 found leftover confounding by disease tempo. With five tempo proxies added
to the adjustment, the contrast is −0.018 (SE 0.025). A hidden confounder with an
odds ratio and hazard ratio of about 3.3 would flip the average answer. See
[BREAST_MSK_CHORD_SENSITIVITY_RESULTS_20261223.md](BREAST_MSK_CHORD_SENSITIVITY_RESULTS_20261223.md).

The patient-agent world refitted with those proxies (msk1-v3) has an average
contrast of −0.039, against −0.059 in msk1-v2. In msk1-v3 the deployed agent stays
safe, but its interval undercovers at 4× the cohort. See
[BREAST_MSK_CHORD_MSK1_V3_RESULTS_20261223.md](BREAST_MSK_CHORD_MSK1_V3_RESULTS_20261223.md).

An agent that also sees the tempo measures has no nested gain over usual care on
the real cohort (+0.0008, SE 0.020). In msk1-v3 it covers better but gains less
than the blind agent. See
[BREAST_MSK_CHORD_TEMPO_AGENT_RESULTS_20261223.md](BREAST_MSK_CHORD_TEMPO_AGENT_RESULTS_20261223.md).

The world's contrast is more negative than the doubly robust estimates because
its hazard model misfits the real data where the weights look. In cohorts drawn
from the world itself, the agent's AIPW recovers the truth. See
[BREAST_MSK_CHORD_GAP_RESULTS_20261223.md](BREAST_MSK_CHORD_GAP_RESULTS_20261223.md).

A world recalibrated to the doubly robust contrast (msk1-v3c) reproduces that
disagreement in simulation. It misses the observed chemotherapy curve by 3.9
points, so its agent results are reported but not read. See
[BREAST_MSK_CHORD_MSK1_V3C_RESULTS_20261223.md](BREAST_MSK_CHORD_MSK1_V3C_RESULTS_20261223.md).

msk1-v3p renormalizes per hazard piece. It is the first adequate world with the
doubly robust contrast: both arms are within 0.7 points. In it the tempo measures
cut wrong recommendations from 3.2% to 0.9%, but the gated value is 0.002 lower
than blind, the interval is not repaired, and the professor's gate fails. See
[BREAST_MSK_CHORD_MSK1_V3P_RESULTS_20261223.md](BREAST_MSK_CHORD_MSK1_V3P_RESULTS_20261223.md).

## Reproduce

```bash
PYTHONPATH=src:breast_patient_agent python3 -m real_data.extract --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/derived-v2
PYTHONPATH=src:breast_patient_agent python3 -m real_data.study --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json --out artifacts/msk-chord-20261222/results-v2 --replicates 40 --jobs 8
```

The run took 37 minutes under heavy machine load. The penalty-1e6 sensitivity
world is identical to msk1-v2 here, because cross-validation chose 1e6.
