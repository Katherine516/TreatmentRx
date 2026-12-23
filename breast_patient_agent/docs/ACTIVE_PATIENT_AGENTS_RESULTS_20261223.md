# Active patient agents: results (2026-12-23)

Exploratory development evidence. Nothing here is a clinical claim. The question,
the behaviour model and every assumed parameter are fixed in
[the protocol](ACTIVE_PATIENT_AGENTS_PROTOCOL_20261222.md), committed before this
run (095b495).

**The question.** In HR+/HER2- metastatic breast cancer after a first CDK4/6
inhibitor: chemotherapy or endocrine-based therapy next? The cohort is 698
MSK-CHORD patients (369 chemotherapy). The outcome is RMST to 24 months. The agent
is the `real_data` four-learner combination with TreatmentRx's `DecisionLayer`,
unchanged. The world is MSK1-B: MSK1-v2 plus fitted patient behaviour.

**The run.**
- Command: `active_patients.study --replicates 40 --jobs 8`.
- Output: `artifacts/msk-chord-20261222/active-patients-v1/` (git-ignored, with
  its source copied in).
- Wall time 61 minutes on a heavily loaded machine.
- The uncommitted `real_data` and `agent_loop` sources had the same checksum at
  the start and the end of the run.
- Counts under 11 are shown as `<11`. Where one count in a row is suppressed, its
  complement is suppressed too.

## Summary

1. **The patient agents reproduce what they were fitted to.**
   - Simulated line exits match observed ones within 2 points.
   - Overall survival at month 24 runs 3–4 points low in both arms, because
     calibration matches RMST24, not survival at month 24.
   - Missed follow-up is over-simulated: 0.109 vs 0.088 endocrine, 0.065 vs
     0.041 chemotherapy.
2. **Non-adherence to advice scales the agent's value; it changes nothing else.**
   - With the deviation multiplier kappa at 1, following discordant advice with
     probability rho multiplies every policy's gain over usual care by exactly
     rho. This is an identity (§4), and the tables confirm it: rho 0.5 halves the
     oracle gain, every regret and the system's gain.
   - So adherence cannot change the ranking of learners, the gate verdict, or
     abstention, which the agent decides before it meets the patient.
   - kappa up to 3 costs at most 5% of the gain. The never-start probability pi
     (0 to 0.13) changes nothing measurable.
3. **The gate (combination beats every single learner) fails in every
   configuration**, adherence setting and cohort size. This includes the 4x
   cohort and the heterogeneous world.
   - The rule selector loses to the core learner and the tabular learner.
   - It beats history and full. At n = 698 it beats the CV-chosen single learner
     by 0.0010 (SE 0.0004).
4. **Abstention is high and does not depend on adherence.**
   - At n = 698, the gated system recommends to 7.6% of patients. Of the rest,
     74% get EQUIPOISE, 6% REVIEW and 12.5% BLOCKED.
   - BLOCKED is whole replicates in which the causal gate failed.
   - The system captures 12% of the oracle's gain over usual care. At 4x the
     cohort it recommends to 28% and captures 42%.
5. **Training on non-persistent patients: intention to treat is the target to
   keep.**
   - In MSK1-B the per-protocol and ITT contrasts differ by at most 0.002, so the
     target choice is about variance, not about what is estimated.
   - The IPCW per-protocol target doubles to quadruples regret. Its outcomes fail
     Layer 3's calibration check, so every patient goes to REVIEW: in the world
     and on the real cohort alike.
   - Naive per-protocol (artificial censoring at deviation) is close to ITT at
     persistence 1. It falls to no recommendations at persistence 4.

## Phase A: the patient agents alone

**Line exits within 24 months, usual care.** Simulated: 20,000 patients.

| Exit | Endocrine observed (n = 329) | share | simulated | Chemotherapy observed (n = 369) | share | simulated |
| --- | --- | --- | --- | --- | --- | --- |
| progression end | 177 | .538 | .537 | 199 | .539 | .520 |
| stop early (before progression) | 37 | .112 | .103 | 52 | .141 | .139 |
| switch | 41 | .125 | .127 | 57 | .154 | .152 |
| on the line at death, censoring or month 24 | 74 | .225 | .233 | 61 | .165 | .190 |
| any pause | <11 | – | .019 | 13 | .035 | .019 |
| any missed follow-up (gap > 90 days) | 29 | .088 | .109 | 15 | .041 | .065 |

**Overall survival** (Kaplan–Meier, observed / simulated):

| Month | Endocrine | Chemotherapy |
| --- | --- | --- |
| 6 | .916 / .926 | .795 / .812 |
| 12 | .809 / .808 | .640 / .643 |
| 18 | .713 / .697 | .505 / .484 |
| 24 | .587 / .556 | .371 / .329 |

**Fitted behaviour hazard ratios** (Poisson on split time; ridge as in the
protocol):

| Transition from on | Chemotherapy | ECOG 1 | ECOG 2+ | ECOG missing | Visceral | Prior chemotherapy |
| --- | --- | --- | --- | --- | --- | --- |
| progression end | 1.20 (by piece 0/3/6/12 mo: 1.25, 0.95, 1.44, 1.43) | 0.94 | 1.32 | 0.86 | 1.47 | 1.00 |
| stop early | 1.33 | 0.80 | 2.53 | 0.91 | 0.90 | 1.04 |
| switch | 1.30 | 1.40 | 1.20 | 0.90 | 1.40 | 0.90 |
| pause (one piece, ridge 20) | 1.31 | 1.08 | 1.03 | 0.90 | 1.11 | 1.06 |
| miss follow-up (one piece, ridge 20) | 0.88 | 0.84 | 1.13 | 1.31 | 0.75 | 0.94 |

**Return rates and death:**
- Return rates per month: paused → on 1.07; lost → on 0.61; stopped → next line
  0.089.
- Death after the line's progression end: HR 2.05 (used as phi).
- Off therapy before progression, descriptive: HR 1.79. This is confounded,
  because patients stop as they worsen, so it is not used. theta is assumed
  instead.
- Deaths within 24 months by state: after progression end 182; after a switch 66;
  on the line 53; stopped or other 25.
- Placebo check: at a fixed time on the line, 261 of 415 patients (0.63) had an
  NLP progression report in the surrounding window. Reports are dense, so "stopped
  before progression" is a strict definition.

## Phase B: the TreatmentRx agent alone, on the real cohort

| Target | Selected combination | Causal gate | AIPW contrast (SE) | Bias allowance | Status | Top arm chemotherapy | Mean model contrast |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ITT (pseudo-RMST24) | core .25, history .5, tabular .25 | passed | −0.048 (0.025) | 0.033 | equipoise 651; recommend and review suppressed | .176 | −0.064 |
| per protocol (IPCW at first deviation) | history .75, tabular .25 | passed | −0.197 (0.090) | 0.037 | review 698 | .039 | −0.212 |

236 patients deviated before month 24.

The per-protocol fit is not credible on real data. Its contrast is four times
the ITT one with nearly four times the SE. Deviation follows a worsening the
weights cannot see (protocol §6). Its outcomes also fail Layer 3's held-out
calibration check, so the system refuses every patient. The check's error is
0.12–0.15 per learner under per protocol, against 0.017–0.023 under ITT and a
`CALIBRATION_LIMIT` of 0.05. The refusal is the right behaviour, and the protocol committed in
advance to reporting this fit as exploratory.

**Transcript check.**
- 200 patients went through the protocol-message loop: 200 each of observation,
  recommendation, order and outcome, plus 632 `patient_action` messages. Every
  message passed the protocol checks, including the hidden-field denylist.
- The sampled mean RMST24 fraction was 0.701 (SE 0.024), against an exact
  system value of 0.711.

## Phase C: together

There are 40 replicate cohorts per configuration. Every policy is valued exactly
over the 698 real covariate rows. Values are fractions of 24 months, shown as
mean (Monte Carlo SE).

**Reading the columns:**
- *oracle − UC*: the most any advice could add over usual care.
- *regret*: oracle minus the policy.
- *system − UC*: the gated agent, which advises only on RECOMMEND.
- *gate margin*: the worst of (rule − single learner) mean − 2 SE over the four
  learners. The gate passes only if it is above 0.

### 1. Non-adherence to advice (main configuration, n = 698, ITT target)

The truth: chemotherapy is worse for every patient. The mean ITT contrast is
−0.059 and the per-protocol contrast is −0.058.

| Deployment (rho, kappa, pi) | oracle − UC | regret: rule | regret: best single (core) | gate margin | system − UC, gate on | system − UC, gate off |
| --- | --- | --- | --- | --- | --- | --- |
| perfect (1, 1, 0) | .0346 | .0058 (.0008) | .0035 (.0006) | −.0036 | .0041 (.0008) | .0096 (.0010) |
| default (.9, 1, .05) | .0313 | .0053 (.0007) | .0032 (.0006) | −.0033 | .0037 (.0007) | .0087 (.0009) |
| rho .75 | .0261 | .0044 (.0006) | .0027 (.0005) | −.0027 | .0031 (.0006) | .0072 (.0008) |
| rho .5 | .0174 | .0029 (.0004) | .0018 (.0003) | −.0018 | .0020 (.0004) | .0048 (.0005) |
| rho .25 | .0087 | .0015 (.0002) | .0009 (.0002) | −.0009 | .0010 (.0002) | .0024 (.0003) |
| rho 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| kappa 1.5 | .0308 | .0053 (.0007) | .0032 (.0006) | −.0033 | .0036 (.0007) | .0085 (.0009) |
| kappa 2 | .0304 | .0053 (.0007) | .0032 (.0006) | −.0033 | .0036 (.0007) | .0084 (.0009) |
| kappa 3 | .0298 | .0053 (.0007) | .0032 (.0006) | −.0033 | .0035 (.0007) | .0082 (.0009) |
| pi 0 | .0312 | .0052 (.0007) | .0032 (.0006) | −.0033 | .0037 (.0007) | .0086 (.0009) |
| pi .13 | .0314 | .0053 (.0007) | .0032 (.0006) | −.0033 | .0037 (.0007) | .0087 (.0009) |

**Rule minus each learner at the default** (mean (SE), share of replicates won):

| Comparator | core | history | full | tabular | CV-chosen single |
| --- | --- | --- | --- | --- | --- |
| n = 698 | −.0021 (.0006), .18 | +.0030 (.0005), .90 | +.0042 (.0005), .93 | −.0013 (.0007), .25 | +.0010 (.0004), .45 |
| n = 2,792 | −.0007 (.0003), .30 | +.0032 (.0003), .95 | +.0037 (.0002), 1.0 | −.0011 (.0003), .25 | +.0004 (.0003), .43 |

**Abstention.** It is the same for every deployment setting, because the agent
never sees rho, kappa or pi.

| System | Recommend | Equipoise | Review | Blocked | Wrong among recommended (ITT truth) |
| --- | --- | --- | --- | --- | --- |
| n = 698, gate on | .076 (.015) | .741 (.047) | .057 (.004) | .125 (.053) | .031 (.023) |
| n = 698, gate off | .195 (.023) | .770 (.023) | .035 (.002) | 0 | .032 (.017) |
| n = 2,792, gate on | .281 (.023) | .696 (.023) | .023 (.002) | 0 | .001 (.001) |
| n = 2,792, gate off | .485 (.026) | .513 (.026) | .002 (.001) | 0 | .004 (.003) |

At 4x the cohort, the oracle gain over usual care is unchanged (.0313 at the
default). The gated system reaches .0132 (.0009) and the ungated one .0205
(.0008). The rule's regret falls to .0020, but tabular is still better (.0009).
The causal gate passed in 87.5% of n = 698 replicates and in all n = 2,792
replicates.

### 2. Persistence in the data, and the training target

Each row is n = 698, default deployment.
- *Persistence scale* multiplies all fitted deviation hazards in the training
  data and in deployment.
- *PP-IPCW*: censored at the first deviation, inverse-probability weighted.
- *PP-naive*: Kaplan–Meier pseudo-values with the same artificial censoring.

| Scale | Target | regret: rule | regret: CV single | gate margin | system − UC | recommend | review | combination prefers chemo | model contrast | ITT / PP truth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | ITT | .0053 (.0007) | .0055 (.0009) | −.0023 | .0027 (.0005) | .060 | .100 | .147 | −.075 (.004) | −.0582 / −.0582 |
| 1 | ITT | .0053 (.0007) | .0062 (.0008) | −.0033 | .0037 (.0007) | .076 | .057 | .143 | −.078 (.005) | −.0590 / −.0582 |
| 1 | PP-IPCW | .0121 (.0018) | .0130 (.0019) | −.0043 | 0 | 0 | .875 | .254 | −.088 (.012) | |
| 1 | PP-naive | .0049 (.0009) | .0060 (.0010) | −.0029 | .0028 (.0007) | .057 | .173 | .125 | −.078 (.005) | |
| 2 | ITT | .0042 (.0006) | .0049 (.0007) | −.0025 | .0040 (.0007) | .088 | .080 | .116 | −.083 (.004) | −.0594 / −.0582 |
| 2 | PP-IPCW | .0180 (.0022) | .0174 (.0022) | −.0033 | 0 | 0 | .900 | .358 | −.074 (.022) | |
| 2 | PP-naive | .0047 (.0008) | .0053 (.0008) | −.0019 | .0009 (.0004) | .020 | .502 | .115 | −.085 (.005) | |
| 4 | ITT | .0053 (.0008) | .0062 (.0010) | −.0038 | .0045 (.0008) | .095 | .121 | .141 | −.085 (.005) | −.0599 / −.0582 |
| 4 | PP-IPCW | .0232 (.0025) | .0241 (.0026) | −.0014 | 0 | 0 | .900 | .429 | −.055 (.058) | |
| 4 | PP-naive | .0078 (.0015) | .0080 (.0016) | −.0053 | 0 | 0 | .877 | .170 | −.091 (.008) | |

The remaining status is BLOCKED (causal gate failed): .100 at scales 0, 2 and 4,
and .125 at scale 1. The scale-1 rows are the main replicates refitted to the
three targets.

What this shows:
- **Non-persistence barely moves the truth.** The ITT contrast goes from −0.058
  (scale 0) to −0.060 (scale 4). Deviations occur in both arms, at similar rates,
  and often close to progression.
- **The agent's own contrast drifts further from the truth as non-persistence
  grows**: −0.075 to −0.085 against −0.058 to −0.060. It also recommends a little
  more (6.0% to 9.5%). It is overconfident in the right direction: almost no
  recommendation is wrong.
- **PP-IPCW is the worst target at every scale.** The weights' variance:
  - doubles to quadruples regret;
  - makes the combination prefer chemotherapy for 25–43% of patients;
  - sends every non-blocked patient to REVIEW, so the system never recommends.
    Calibration is the only one of Layer 3's REVIEW routes that applies to every
    patient at once, and it is the one that fails on the real cohort.
- **PP-naive is near ITT at scale 1.** It degrades as the censoring it imposes
  grows.

### 3. The effect of time off therapy (theta), and a heterogeneous world

n = 698, ITT target, default deployment.

| World | oracle − UC | regret: rule | regret: best single | gate margin | system − UC | recommend | blocked | ITT / PP truth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HR off 1.00 | .0312 | .0047 (.0006) | core .0029 (.0005) | −.0029 | .0046 (.0007) | .098 | .050 | −.0590 / −.0590 |
| HR off 1.25 | .0312 | .0052 (.0007) | core .0029 (.0005) | −.0032 | .0048 (.0008) | .104 | .075 | −.0590 / −.0586 |
| HR off 1.50 (main) | .0313 | .0053 (.0007) | core .0032 (.0006) | −.0033 | .0037 (.0007) | .076 | .125 | −.0590 / −.0582 |
| HR off 2.00 | .0313 | .0048 (.0006) | core .0029 (.0005) | −.0028 | .0038 (.0006) | .084 | .125 | −.0590 / −.0576 |
| heterogeneous (interaction penalty 2), HR off 1.5 | .0335 | .0058 (.0005) | core .0052 (.0005) | −.0012 | .0053 (.0009) | .101 | .075 | −.0580 / −.0572 |

Calibration fixes every patient's RMST24 under observed behaviour, so theta
cannot change the ITT truth. It moves the per-protocol truth by at most 0.0014.
Differences between these rows come from Monte Carlo variation, chiefly in how
many replicates the causal gate blocked. They are not an effect of theta.

In the heterogeneous world the gate comes closest to passing (margin −0.0012),
and the rule beats the CV-chosen single learner (+0.0011, SE 0.0004). Its
wrong-recommendation share is the highest in the study, .052 (.033).

## 4. Why adherence only scales value

Take a patient whose usual-care probability of the advised arm a is e, and let
R(·) be the executed RMST, including pi.
- Usual care gives e R(a) + (1 − e) R(other).
- Advice of a with kappa = 1 gives e R(a) + (1 − e)[rho R(a) + (1 − rho) R(other)].
- The gain from advice is therefore rho (1 − e) [R(a) − R(other)].

Pi enters both arms' R in the same way. So every policy's gain over usual care,
and every difference between two policies, is multiplied by rho. The gate's
mean − 2 SE changes sign at no rho, and the system's abstention is fixed before
the patient acts.

Adherence can therefore matter in only two ways:
1. through kappa, by changing how the patient behaves after accepting advice
   against their default. In MSK1-B that costs at most 5% of the gain, because
   deviation changes RMST24 little.
2. through an agent that learns from data collected under its own advice, so
   that adherence enters the training data. That was not done here.

## 5. What this does not establish

The protocol's §6 holds in full. In particular:
- rho, pi, kappa and theta are assumed and swept, never estimated. Their ranges
  rest on the published figures cited in `active_patients/assumptions.py` and the
  protocol.
- Behaviour depends only on baseline covariates and time on the line. That
  makes IPCW valid in the world but not on the real cohort.
- MSK1-B's truth is a fitted model of confounded data, in which chemotherapy is
  worse for every patient. A world with real heterogeneity in sign would test
  adherence differently. Only patients advised against their default contribute
  to any gain, and that would no longer always mean "advise endocrine".
- The results inherit the main study's agent and gate. The gate's failure here
  agrees with the second-round pilot (one single learner ahead), but it is not
  independent evidence for it.

## Reproduction

From the worktree, with `real_data` importable from the main checkout:

```bash
A=<main checkout>/artifacts/msk-chord-20261222
PYTHONPATH=src:breast_patient_agent:<main checkout>/breast_patient_agent \
  python3 -m active_patients.study --raw $A/raw --cohort $A/derived-v2/cohort.json \
  --out $A/active-patients-v1 --replicates 40 --jobs 8
```

Tests: from `breast_patient_agent/`, with the same paths,
`python3 -m unittest tests.test_active_patients` (22 tests, about 1 minute).
