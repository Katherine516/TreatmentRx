# MSK-CHORD: one-decision cohort and exploratory training of both agents

Date: 2026-12-22. Status: **draft, unreviewed by an oncologist or the professor**.
Research only; nothing here changes serving, the disease registry (breast stays
closed), or any completed study.

## 0. What changed and what this does not authorize

On 2026-12-08 the plan was "plan now, fit later, claim last". On 2026-12-22 the
user asked to go further: train the TreatmentRx research agent and the patient
agents on the downloaded MSK-CHORD release now. This protocol records how that is
done so the fit is reproducible and its limits are explicit.

- **Exploratory.** Every number produced under this protocol is development
  evidence about the agents' behaviour on real records. None is a treatment-effect
  claim, a recommendation, or clinical evidence.
- **Local only.** The licence is CC BY-NC-ND 4.0 and the GitHub repository is
  public. Raw files, the patient-level extract and any fitted parameters stay in
  git-ignored `artifacts/msk-chord-20261222/`. Only code and aggregate counts are
  tracked; cells under 11 patients are reported as "<11".
- **Outcome already seen.** The 2026-12-22 feasibility count reported crude deaths
  and follow-up by next-line class. No adjusted or comparative estimate had been
  computed before this protocol was written, but the rules below were not chosen
  blind to those crude counts.

## 1. Source

cBioPortal datahub `public/msk_chord_2024`, commit
`eb53cc4a9b69fac59e3fa8db9d5204b2d25ba73e` (Jee et al., Nature 2024, PMID
39506116). Local copy: 15 files with verified LFS checksums, listed in
`artifacts/msk-chord-20261222/manifest.json`. The mutation file could not be
retrieved (its LFS object returns 404, and the cBioPortal API sits behind a bot
check that was not bypassed), so **no genomic covariate** (for example ESR1 or
PIK3CA) is available. That is a known gap, because those results guide the choice
of some endocrine-based partners.

All timeline days are relative to the first sequenced sample. `OS_MONTHS` is
measured from the same origin.

## 2. Target trial being emulated

| Element | Draft choice | Reviewer question |
| --- | --- | --- |
| Eligibility | HR+/HER2- breast cancer (patient-level `HR`/`HER2` flags), a first CDK4/6 inhibitor course, metastatic evidence dated by CDK4/6 start + 30 days, and a next systemic line that started on or after sequencing day 0 | Are patient-level receptor flags acceptable without a decision-time assay? |
| Strategies | A = 1: next line contains chemotherapy. A = 0: next line is endocrine-based (with or without a targeted partner) and contains no chemotherapy | Should endocrine plus a continued CDK4/6 inhibitor be its own arm? |
| Time zero | Start day of the next line | Should it be CDK4/6 discontinuation instead, with a grace period? |
| Outcome | Restricted mean survival time to 24 months from time zero (RMST24), scaled to the fraction of 24 months alive | Is 24 months the right horizon? Is overall survival the right first endpoint? |
| Contrast | Difference in RMST24 fraction, chemotherapy minus endocrine-based | — |
| Follow-up end | Death, or last contact from `OS_MONTHS`/`OS_STATUS` | — |

### Line rules (unchanged from the 2026-12-22 count)

- CDK4/6 agents: palbociclib, ribociclib, abemaciclib, letrozole-ribociclib. Records
  less than 90 days apart form one course.
- Next line: the first systemic agent (chemotherapy, hormone, targeted, biologic,
  immunotherapy or investigational) other than CDK4/6 agents and ovarian
  suppression, starting more than 30 days after CDK4/6 start and no earlier than
  30 days before the course ends. Agents starting within 30 days of it define the
  line.
- Classification order: investigational, then chemotherapy, then antibody-drug
  conjugate, then endocrine-based, then other targeted. Only chemotherapy and
  endocrine-based lines enter the cohort.

### Why time zero must be on or after sequencing

Patients enter MSK-CHORD at sequencing. A next line that started before sequencing
was observed only because the patient lived long enough to be sequenced, which
biases survival upwards (delayed entry). Requiring the next line to start on or
after day 0 removes that bias for this question. It costs 121 of 819 patients.

## 3. Covariates (all dated on or before time zero)

| Covariate | Source | Handling |
| --- | --- | --- |
| ECOG | latest within 180 days before | 0, 1, 2+ or missing (its own level) |
| Visceral disease | dated NLP tumour sites: liver, lung, pleura, adrenal, intra-abdominal | any by time zero |
| Liver, CNS | same | separate indicators |
| CA15-3 | latest within 90 days before | log value; missing indicator |
| CDK4/6 course length | treatment timeline | months, capped at 36; a measure of endocrine sensitivity |
| Progression at the switch | NLP progression between course end − 60 and time zero + 14 days | indicator |
| De novo stage 4 | breast diagnosis record with derived stage 4 | indicator |
| Prior chemotherapy | any chemotherapy record before CDK4/6 start | indicator |
| Prior endocrine therapy | any hormone record more than 30 days before CDK4/6 start | indicator |
| Outside treatment | `PRIOR_MED_TO_MSK` | yes, no, unknown |
| Approximate age | `CURRENT_AGE_DEID` minus the follow-up after time zero | approximate; the field's exact reference date is not documented |

Excluded because they can contain later information: `STAGE_HIGHEST_RECORDED`,
patient-level site flags, `HISTORY_OF_PDL1`, and every `STYLE_COLOR` field. Race,
ethnicity and gender are reported descriptively and are not model inputs.

## 4. Outcome handling

Censoring is handled with jackknife pseudo-observations of RMST24 from the
Kaplan–Meier estimator: each patient gets a continuous value whose expectation
given covariates is the RMST24 under independent censoring. The pseudo-values
replace the B24 outcome the simulated agents use, so the learners need no
survival-specific code. The minimum-benefit bar of TreatmentRx's induction goal
(0.02 on this scale) is about half a month of survival in 24. This is a
provisional engineering mapping, not a clinical threshold.

## 5. Training the TreatmentRx research agent

One decision, the same structure as `agent_loop`: four learners with
`Q(h, a) = phi(h).b0 + a phi(h).b1`, ridge penalties chosen by 5-fold error, and
a weighted combination on the step-1/4 simplex chosen by cross-validated doubly
robust value.

| Learner | Features |
| --- | --- |
| core | ECOG, visceral, CA15-3 |
| history | core plus CDK4/6 course length, progression at the switch, prior chemotherapy and endocrine therapy, de novo |
| full | history plus liver, CNS, outside treatment, approximate age |
| tabular | cell means by (ECOG group, visceral, CDK4/6 course over 12 months) and arm, shrunk towards the core fit with weight 10 |

Unlike the simulation, the clinician's propensities are unknown. They are
estimated by a ridge logistic regression on the full feature set, cross-fitted
over the same five folds, and truncated at 0.05 and 0.95. Layer 3 is TreatmentRx's
`DecisionLayer.assess_contrasts`, unchanged. Overlap, effective sample size and the
propensity range are reported.

## 6. Training the patient agents

A data-calibrated patient-agent world, `MSK1`, built from the same extract:

- **Who the patients are.** A new patient draws a covariate vector from the real
  cohort's empirical distribution (resampling whole rows, so the correlations are
  real). The resampled rows stay local.
- **Usual care.** The usual-care clinician chooses chemotherapy with the fitted
  propensity model.
- **What happens to them.** Survival follows a piecewise-exponential model fitted
  by Poisson regression on split person-time. Baseline hazards change at 3, 6, 12
  and 18 months, and covariate effects are allowed to differ by arm. Each patient's
  exact RMST24 under each action is known by integrating the fitted survival curve,
  which gives the exact benchmark the simulated studies always had.
- **Calibration check.** Simulated Kaplan–Meier curves under usual care are
  compared with the observed ones by arm, and simulated arm medians are reported
  alongside the observed values.

A world fitted to observational data inherits its confounding. Its truth is the
fitted model's truth, not nature's. It is a realistic test bed for the agent,
not a measurement of what chemotherapy does.

## 7. Analyses

1. Cohort flow, covariate completeness and balance by arm (aggregate only).
2. The agent on the real cohort: each learner's CV doubly robust value, the
   chosen weights, the share of patients each policy assigns to chemotherapy, the
   recommend/review/abstain split, and propensity overlap.
3. Patient-agent calibration against the observed curves.
4. The professor's gate in `MSK1`: 40 replicate cohorts of the real cohort's size
   drawn under usual care. In each, the agent is fitted and the exact regret is
   computed for every single learner, the CV-chosen single learner and the
   combination.
5. A list of the problems found. These are discussed with a separate reviewer
   model (Fable), whose decisions are implemented and reported.

## 8. What this cannot establish

- Unmeasured confounding: reasons for the choice, symptoms, patient preference,
  visceral crisis, genomic results. ECOG is missing for many patients.
- Receptor status, progression and tumour sites come from flags or NLP, not adjudicated records.
- Lines were built by rules nobody clinical has reviewed.
- A single centre and no calendar dates, so practice change over time is invisible.
- `MSK1` results show how the agent behaves in a world shaped like these records,
  not whether its advice would help real patients.
- A next line's class is decided by any agent starting within 30 days of time
  zero. When the deciding agent started after time zero, classification uses a
  little future information (immortal time). In the v2 extract this applies to 11
  chemotherapy and 33 endocrine-based lines. It is reported, not corrected.

## 9. Round v2 (2026-12-22): decisions made by the reviewer model

The v1 problems are listed in `artifacts/msk-chord-20261222/results-v1/problems.md`
(local). A separate reviewer model (Fable) decided the changes below. They were
implemented as decided, before any v2 result was seen. Output:
`results-v2`, with a copy of the source. v1 is left untouched.

Fable's aggregate check on the v1 cohort set two thresholds:
- The cross-fitted AIPW contrast was -0.044 (SE 0.0265), against a crude -0.150.
- Dropping CA15-3 alone moved it by 0.032, which is more than the 0.02 bar.

**D1. Causal gate.** Layer 3 is unchanged; the gate acts only through its inputs.
- **Cohort check:** each arm's ESS/n is at least 0.50, the largest IPW-weighted
  standardized mean difference is at most 0.10, and at most 5% of propensities sit
  at the clip. If any of these fails, `diagnostics_passed` is false and every
  patient is BLOCKED.
- **Positivity:** a patient's propensity outside [0.10, 0.90] gives REVIEW.
- **Bias allowance:** B = Gamma x max(B_loo, B_cal). B_loo is the largest change
  in the AIPW contrast when one covariate group is dropped. B_cal is the gap
  between the model's mean contrast and the AIPW contrast. The leader's interval
  is moved by B towards the comparator. Gamma is 1, with 0.5 and 2 also reported.
- **Comparison:** `causal_gate=False` reproduces v1.

**D2. Hidden-confounder worlds MSK1-U(gamma), gamma 0.5, 1, 1.5.**
- U ~ Bernoulli(0.5) multiplies the odds of chemotherapy and every hazard by
  exp(gamma).
- The assignment intercept and the hazard scale are solved so the usual-care
  propensity, and the RMST24 of patients who received each arm, are unchanged.
- The truth under an intervention averages over U's marginal distribution.

**D3. Heterogeneity.**
- The penalty on the arm-interaction block is chosen from {2, 8, 32, 128, 512,
  1e6} by 5-fold held-out Poisson deviance, with a one-SE rule towards the larger
  penalty. This world is msk1-v2.
- Censoring is drawn per arm.
- Fixed-penalty sensitivity worlds: 2 and 1e6.

**D4. Selection.**
- The default is the uniform combination. The argmax replaces it only if it
  beats uniform by more than one paired SE.
- v1's argmax and fixed uniform are reported alongside on fresh seeds (base
  20261223).
- The gate passes only if mean minus 2 SE is above zero against every fixed
  learner.
- The real-data policy value is nested and cross-fitted.
- No further selector tuning follows this round.

**D5. Intervals.**
- In each world replicate: coverage of the true contrast by the sandwich interval,
  raw and inflated 1.25x.
- On the real cohort: a 200-draw patient bootstrap, with pseudo-values recomputed
  and penalties and weights fixed. Reported as its SE ratio to the sandwich.

**D6. Sensitivity.** The ECOG-available subset is refitted. The AIPW contrast is
also computed with arm-stratified pseudo-values.

**D7. Subgroups.** Status splits by approximate age band, smoking class and race.
Categories under 11 are merged, and a lone small status cell is suppressed together
with a second one.

**Bug fixes in the same round.**
- A CDK4/6 stop on day 0 is no longer read as missing.
- The progression covariate is cut at time zero.
- In the reverse Kaplan–Meier, deaths leave the risk set before censoring at tied times.
- The tabular learner's prior-variance factor is now per arm.

Rejected, with Fable's reasons:
- **E-value:** a ratio-scale measure, while this outcome is a difference.
- **Coarser or stacked weights:** the noise is in the scores, not the grid.
- **Bootstrap inside Layer 3:** too slow; coverage in the worlds answers the same question.
- **Complete-case ECOG as primary:** it halves the cohort.
- **Adherence or preference personas:** not identifiable from these data. A separate session is studying active patient agents.

## 10. Step 1 (2026-12-23): where does the answer flip, and is confounding left over?

Written before any of these numbers was computed. Code: `real_data/sensitivity.py`.
Output: `artifacts/msk-chord-20261222/sensitivity-v1/` (git-ignored, source copied
in). Aggregates only; cells under 11 suppressed. Exploratory: nothing here is a
treatment-effect claim.

### 10.1 Tipping point

MSK1-U(γ) ties the hidden confounder's effect on treatment to its effect on death.
This round separates them. **MSK1-U(γ_A, γ_Y)**: U ~ Bernoulli(0.5), independent of
the covariates, multiplies the odds of chemotherapy by exp(γ_A) and every hazard by
exp(γ_Y). As before, the assignment intercept and hazard scale are solved per
patient, so the observed propensity and the observed RMST24 in each arm are
unchanged. γ_A = γ_Y = γ reproduces MSK1-U(γ) exactly (tested).

For each world, over the 698 real covariate rows, compute exactly:
- **Δ**: the mean true contrast, chemotherapy minus endocrine-based, as a fraction
  of 24 months;
- the share of patients with true contrast below −0.02, for whom endocrine-based
  therapy is better by at least the action bar.

Reported:
1. **On the diagonal** (γ_A = γ_Y), found by bisection to 0.001:
   - γ₀, where Δ = 0;
   - γ_bar, where Δ = −0.02.
2. **A grid** γ_A, γ_Y ∈ {0, 0.25, …, 3}. Δ is tabulated, with the zero and −0.02
   contours interpolated along each γ_A.
3. **Benchmarks from measured covariates.** For each binary covariate with a
   positive association with both chemotherapy and death:
   - its log odds ratio in the fitted propensity (ridge 1, full features);
   - its log hazard ratio in the msk1-v2 hazard model (main effect).

   Report Δ at the point (γ_A, γ_Y) equal to that covariate's pair, and at twice
   that pair. CDK4/6 course length enters as 12 months shorter. The comparison is
   approximate: U has prevalence 0.5 and is independent of the covariates, while
   these coefficients are conditional on the other covariates.

**Reading, fixed now.** The answer is called *robust to a hidden confounder as
strong as covariate k* if Δ stays below 0 at k's pair. It is *robust to twice k*
if Δ stays below 0 at twice k's pair. None of this says such a confounder exists.

### 10.2 Negative-control outcomes measured before time zero

These are proxies for how fast the disease was moving. None is in the adjustment
set, and none can be affected by the next line, because each is dated on or
before time zero.
- **P1.** log CEA, the latest value in the 90 days before time zero. Patients with
  a value only.
- **P2.** CA15-3 rise: log of the latest over the earliest value in the 180 days
  before time zero, requiring two values at least 30 days apart. Patients with
  such a pair only.
- **P3.** A distant site first recorded in the 90 days before time zero.
- **P4.** A visceral site first recorded in the 90 days before time zero.
- **P5.** Radiation therapy starting in the 60 days before time zero, a proxy for
  symptomatic disease.

For each proxy, two quantities on the rows where it is defined:
- the raw standardized mean difference, chemotherapy minus endocrine;
- the cross-fitted AIPW "effect" of chemotherapy on the proxy under the primary
  adjustment set, divided by the pooled SD.

If adjustment were sufficient for this kind of confounding, the AIPW value would be
near 0.

**Reading, fixed now.** An adjusted standardized value whose absolute size exceeds
0.10 (the cohort gate's SMD limit) is a residual-confounding signal for that proxy.
No formal test across five proxies.

### 10.3 Proxy-augmented contrast

Add P1–P5 to the adjustment set. P1 and P2 are centred, with a missing indicator
each and 0 where missing. Recompute:
- the cross-fitted AIPW RMST24 contrast;
- the cohort gate (ESS, largest weighted SMD over all features, clipped share).

**Reading, fixed now.** If the contrast moves by more than B = 0.033, the bias
allowance understated confounding that is measurable with these proxies.

### 10.4 Laboratory proxies for visceral crisis

The release has only two laboratory files: CA15-3 and CEA. Liver-function tests
(bilirubin, transaminases), which would be the natural proxy for visceral crisis,
are not in it. This is recorded, not worked around.

### 10.5 What this does not establish

- A tipping point is a property of these worlds. It measures how strong an unmeasured
  cause would have to be. It does not say whether one exists.
- Passing the negative controls would not rule confounding out, because the proxies
  are imperfect. Failing them would show residual confounding, not its size.

## 11. msk1-v3 (2026-12-23): a patient-agent world that knows disease tempo

Written before msk1-v3 was fitted. Code: `real_data/world_v3.py`. Output:
`artifacts/msk-chord-20261222/msk1-v3/` (git-ignored, source copied in).
Aggregates only.

**Why.** Step 1 (Section 10) found that five tempo proxies, P1–P5, remain
imbalanced after adjustment. Adding them moves the contrast from −0.048 to
−0.018. msk1-v2 was fitted without them, so its "truth" carries that confounding:
endocrine-based therapy better by at least the bar for 97% of patients.

**The world.** msk1-v3 is msk1-v2 with seven extra columns, defined as in
Section 10.3, in both the hazard model and the usual-care propensity:
- P1 and P2 centred, each with a missing indicator and 0 where missing;
- P3, P4 and P5 as 0/1.

Everything else is unchanged:
- piecewise cuts;
- main-effect ridge 2;
- arm baselines unpenalized;
- the interaction penalty chosen from the same grid by 5-fold deviance with the
  one-SE rule;
- per-arm reverse-KM censoring.

A patient agent is still a whole real row, now carrying its proxies.

**Reported for the world:**
1. The deviance table and the chosen interaction penalty.
2. Calibration against the observed Kaplan–Meier curves at 6, 12, 18 and 24
   months, per arm (target: within 2 points), and the usual-care chemotherapy
   share.
3. The truth summary as for msk1-v2: average contrast, share with chemotherapy
   better, share with |contrast| > 0.02, quartiles, oracle, usual care.
4. The same summary for MSK1-U(γ) built on msk1-v3 at γ = 0.5, 1 and 1.5, so the
   invented confounder now sits on top of the measured one.

**Expectation, written now (not a gate).** The average contrast moves towards 0,
to somewhere between −0.04 and 0, near the augmented AIPW value of −0.018. Fewer
patients cross the bar than in msk1-v2's 97%.

**The joint study in msk1-v3.**
- The TreatmentRx agent is the deployed one, unchanged. It sees the 17 primary
  features and not P1–P5.
- So msk1-v3 is the first world whose hidden confounding comes from the data
  rather than being invented: what the negative controls found, made real.
- 40 cohorts of 698, seeds as in results-v2, plus 40 of 2,800.
- Reported exactly as in results-v2:
  - regret of every learner and selector;
  - the professor's gate;
  - the gated and ungated systems against usual care;
  - the share of recommendations that are wrong;
  - interval coverage of the true contrast.

**Reading, fixed now:**
- The bias allowance is called *adequate in msk1-v3* if the gated system's wrong
  share is at most 5% and its value is not below usual care (mean − 2 SE ≥ 0 is
  not required; mean ≥ 0 is).
- The interval is called *honest in msk1-v3* if inflated coverage is at least 90%.

**Not done this round:** an agent that also sees P1–P5. It would need the learners'
feature sets changed, and it is the natural next comparison.

## 12. The agent that sees disease tempo (2026-12-23)

Written before the agent with the measures was fitted. Code:
`real_data/agent.py` (optional tempo columns) and `real_data/tempo_agent.py`.
Output: `artifacts/msk-chord-20261222/tempo-agent-v1/` (git-ignored, source copied
in). Aggregates only.

**The change.**
- The seven tempo columns of Section 10.3 (P1 and P2 centred with missing
  indicators, P3–P5 as 0/1) are added at the end of the **history** and **full**
  learners' features.
- They are also added to everything built on the full features: the propensity,
  the AIPW nuisances, the balance check and positivity.
- **core** and **tabular** are unchanged. Core is the minimal set by design, and
  tabular's cells stay as they are.
- The bias allowance gains five leave-one-group-out groups, P1 to P5. P1 and P2 each
  drop their value and missing indicator together.
- An agent sees the measures only when a row carries them under the key `tempo`.
  The patient-agent worlds read their own columns and never that key, so a world's
  truth cannot change with what the agent sees.

**1. On the real cohort** (gate off; gate on at Γ = 0.5, 1, 2), reported as in
results-v2:
- status counts;
- the cohort gate;
- the AIPW contrast, which must equal Section 10.3's −0.018, a check;
- the bias allowance by group;
- nested value;
- the selected weights.

**2. Blind against seeing, in msk1-v3.**
- The same 40 cohorts per size (n = 698 and 2,800, seeds as in results-v2) are
  fitted twice: once by the deployed agent, which is blind to the measures, and
  once by the agent that sees them.
- The cohorts are identical, because the key does not touch the random stream.
- Differences are paired by cohort (mean, SE, share positive) for:
  - the gated system's value minus usual care;
  - its recommended share and wrong share;
  - the bias allowance;
  - inflated coverage of the true contrast;
  - the regret of the rule selector and of each learner.
- The professor's gate is reported for the seeing agent.

**Reading, fixed now:**
- **The measures repair the interval** if the seeing agent's inflated coverage is
  at least 90% at both sizes. The blind agent's was 92% and 84%.
- **They cost nothing in safety** if the seeing agent's wrong share is at most 5%
  and its gated value is at least usual care at both sizes.
- **They help patients** if seeing − blind gated value has mean − 2 SE > 0 at
  n = 2,800.

None of this changes the deployed agent or serving.

## 13. Why the world and the doubly robust estimate disagree (2026-12-23)

Written before any of these numbers was computed. Code: `real_data/gap.py`.
Output: `artifacts/msk-chord-20261222/gap-v1/` (git-ignored, source copied in).
Aggregates only.

**The gap.** The worlds' g-formula contrast is more negative than the cross-fitted
AIPW contrast on pseudo-values:
- primary set: −0.059 against −0.048;
- primary set plus tempo: −0.039 against −0.018.

Both estimate the same quantity, the mean over the cohort of the RMST24 contrast.
Their disagreement decides how the seeing agent is judged (Section 12).

**Estimators.** Each is computed on the real cohort, for both adjustment sets. All
cross-fitted pieces use the same folds, propensity ridge 10 and clip as the agent.
- **G-haz:** the world's g-formula, with the hazard model fitted on all rows.
- **G-haz-cf:** the same, cross-fitted.
- **A-haz:** AIPW with the cross-fitted hazard model as the outcome model, and
  pseudo-value residuals.
- **G-pv:** the g-formula of the AIPW's own linear outcome model on pseudo-values.
- **IPW-pv:** Hájek inverse-probability weighting of pseudo-values.
- **AIPW-pv:** the agent's estimator, with pooled pseudo-values.
- **AIPW-pv-strat:** the same, with arm-stratified pseudo-values.
- **IPW-KM:** Hájek-weighted Kaplan–Meier per arm, as an RMST24 difference. It uses
  no pseudo-values.

**World-form variants**, real cohort, G-haz only:
- main-effect ridge 0.01, 2 (primary) and 10;
- interaction penalty 128 (the deviance minimum in msk1-v3) against 1e6.

**Where the world is true.**
- Draw 40 cohorts of 698 from msk1-v2 and 40 from msk1-v3, under usual care and
  with per-arm censoring as fitted. Seeds start at 20261224.
- Apply every estimator with the matching adjustment set, refitting the hazard
  model on each draw at the world's own penalties.
- Truth is the world's exact contrast.

**Censoring.** On the real cohort, report the share censored before 24 months by
arm and by tertile of the msk1-v3 hazard model's predicted RMST24. Cells under 11
are suppressed.

**Readings, fixed now:**
- **R1.** In the simulated cohorts, an estimator is *biased here* if its mean minus
  the truth exceeds both 2 Monte Carlo SE and 0.005 in absolute value.
- **R2.** On the real cohort, the size and sign of each estimator relative to
  G-haz and AIPW-pv.
- **R3, shrinkage.** G-haz at ridge 0.01 minus ridge 2.
- **R4, form.** G-haz at interaction 128 minus 1e6.
- **R5, misfit.** A-haz minus G-haz-cf: the doubly robust correction to the hazard
  model.
- **Attribution.** The gap is *explained by* a cause if either:
  - fixing it moves G-haz to within 0.005 of AIPW-pv on the real cohort; or
  - for the AIPW machinery, R1 finds AIPW-pv biased, towards 0, by at least half
    the gap.

  Causes are reported in this order: AIPW machinery, shrinkage, form, misfit,
  censoring. More than one may contribute.

## 14. msk1-v3c: a world recalibrated to the doubly robust contrast (2026-12-23)

Written before msk1-v3c was built. Code: `real_data/world_v3c.py`. Output:
`artifacts/msk-chord-20261222/msk1-v3c/` (git-ignored, source copied in).
Aggregates only.

**Why.** Section 13 found that msk1-v3's hazard model misfits the real data where
the propensity weights look. Its g-formula contrast (−0.039) is about 0.02 more
negative than the doubly robust estimates, which recover the truth wherever the
model holds. That misfit rewards the blind agent (Section 12).

**Why not a plain baseline shift.**
- Multiplying every chemotherapy hazard by one constant also moves the observed
  chemotherapy curve, which depends on exactly those hazards. So it cannot keep the
  world calibrated.
- It is still built, as the *baseline* variant, for comparison. It is expected to
  miss the 2-point calibration target in the chemotherapy arm.

**The world.** msk1-v3c is msk1-v3 with one extra term on the chemotherapy log
hazard, along the propensity direction:

  log h_chemo(x) = log h_chemo,v3(x) + δ · (logit e(x) − c)

- e(x) is msk1-v3's usual-care propensity.
- c is the mean of logit e(x) over the patients who received chemotherapy.
- Centring at c leaves the treated patients' hazards nearly unchanged on average,
  so the observed chemotherapy curve is approximately preserved. Endocrine hazards
  are untouched, so that curve is exactly preserved.
- The term changes the counterfactual chemotherapy hazard most for patients unlikely
  to receive chemotherapy. That is where the doubly robust correction found the
  misfit.
- δ is solved by bisection so the world's exact contrast equals the cross-fitted
  AIPW estimate on the real cohort with tempo: **−0.0178** (Section 10.3).
- The baseline variant solves a constant multiplier to the same target.

**Reported for each world:**
- δ, and the implied hazard-ratio multipliers at the 10th and 90th percentiles of
  logit e(x);
- Kaplan–Meier calibration per arm at 6, 12, 18 and 24 months (target 2 points);
- the usual-care chemotherapy share;
- the truth summary, as in Section 11.

**Where msk1-v3c is true.** Draw 40 cohorts of 698, with seeds from 20261225, and
apply the Section 13 estimators with the tempo set.
- **Expectation, written now:** AIPW-pv and A-haz recover the truth. G-haz, which
  lacks the new term, is biased towards msk1-v3's −0.039. That is the real-data
  pattern reproduced.
- Biased is defined as in R1, Section 13.

**Blind against seeing, in msk1-v3c.** The same design as Section 12: 40 cohorts per
size, n = 698 and 2,800, seeds as in results-v2, paired by cohort.

**Readings, fixed now:**
- **msk1-v3c is adequate** if:
  - both arms are within 2 points of the observed curves;
  - the usual-care share is within 0.02;
  - AIPW-pv is not biased where it is true.
- The three Section 12 readings are applied unchanged in msk1-v3c:
  - the measures *repair the interval* (inflated coverage at least 90% at both
    sizes);
  - they *cost nothing in safety* (wrong share at most 5%, gated value at least
    usual care);
  - they *help patients* (seeing − blind gated value, mean − 2 SE > 0 at
    n = 2,800).
- If msk1-v3c is not adequate, the joint results are reported but not read.

### 14.1 Amendment: renormalize instead of centring (2026-12-23)

Written after the first launch failed, and before msk1-v3c's calibration, its
where-true check or any agent result was computed.

**What failed.**
- The centred term cannot reach the target.
- As δ grows, the world's contrast rises from −0.039 to a peak of about −0.029
  near δ = 1, then falls back. The multipliers for the extreme propensities
  saturate.
- The run stopped before writing a report.

**What was looked at before this amendment.** Only the world's exact contrast, on
a grid of δ, for three forms:
- the centred term, which peaks at −0.029;
- a one-sided term, which reaches the target;
- the renormalized term below, which reaches the target monotonically, near
  δ ≈ 0.45.

No calibration, no where-true check and no agent result was computed for any form.

**The amended world.**

  log h_chemo(x) = log h_chemo,v3(x) + k(δ) + δ · (logit e(x) − c)

- k(δ) is solved by bisection so that the mean exact chemotherapy RMST24 of the
  patients who received chemotherapy equals msk1-v3's.
- This targets the treated patients' outcome directly, instead of their mean log
  hazard, which is what centring held fixed.
- δ is then solved so that the cohort contrast equals −0.0178.
- Everything else in Section 14 is unchanged: the baseline variant, the readings,
  the seeds and the adequacy rule.

### 14.2 Amendment: renormalize per hazard piece, msk1-v3p (2026-12-23)

Written after msk1-v3c failed adequacy (its chemotherapy arm missed the observed
curve by 3.9 points), and before anything about the new world was computed.
Output: `artifacts/msk-chord-20261222/msk1-v3p/`.

**The world.**

  log h_chemo,j(x) = log h_chemo,v3,j(x) + k_j(δ) + δ · (logit e(x) − c)

- There is one scale k_j for each of the five hazard pieces: 0–3, 3–6, 6–12, 12–18
  and 18–24 months.
- The scales are solved in order, by bisection. Each makes the mean exact survival,
  at the end of its piece, of the patients who received chemotherapy equal to
  msk1-v3's.
- msk1-v3's chemotherapy curve was within 0.8 points of the observed one, so this
  holds the treated patients' curve at every cut, not only its area.
- δ is solved, as before, so that the cohort contrast equals −0.0178.
- If no δ in [−4, 4] reaches the target, that is reported and nothing further is
  run.

**Everything else in Section 14 is unchanged:**
- the adequacy rule: both arms within 2 points, share within 0.02, AIPW-pv not
  biased where true;
- the where-true check: 40 cohorts of 698, seeds from 20261225;
- blind against seeing at 698 and 2,800, with seeds as in results-v2;
- the three Section 12 readings, read only if msk1-v3p is adequate.

No constant-multiplier comparison is run; Section 14's already stands.

**Expectation, written now.** Both arms within 2 points. If seeing still delivers a
lower gated value than blind while making fewer wrong recommendations, report how
the recommendations differ: which patients each recommends to switch, and the
true contrast among them.
