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
