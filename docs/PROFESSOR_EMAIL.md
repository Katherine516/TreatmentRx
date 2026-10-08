# Draft email for statistical review of TreatmentRx

This is an unsent email draft followed by a comprehensive review checklist.
Replace the recipient and signature before sending. Clinical endpoints, benefit
thresholds, dosing and safety also require appropriate clinical and patient input.

## Email draft

Subject: Request for biostatistical review of TreatmentRx and its next validation protocol

Dear Professor [Last Name],

I would appreciate your review of TreatmentRx, our research prototype for
sequential treatment recommendations. Your earlier suggestions about a broader
model library, explicit medication–dose actions, and a concrete patient example
have guided the development. These changes have been explored using synthetic
data; we do not yet have a real cohort or clinical validation.

There are two distinct workflows: the RA class-level serving prototype and an
opt-in, dose-aware two-stage research workflow using fictional medications.
The dose-aware research results should not be interpreted as validation of the
RA serving system.

Could you review the attached checklist, particularly these five decisions?

1. **Endpoint and estimand:** What outcome, horizon and benefit–harm scale should
   we use, and should our target be a treatment contrast under a fixed
   continuation policy or the value of the complete agent-plus-clinician policy?
2. **Recommendation rule:** We currently require simultaneous lower confidence
   bounds on benefit to exceed an illustrative threshold. What hypothesis,
   multiplicity family and acceptable abstention rate should the next protocol
   prespecify? Should the output be one treatment or an acceptable option set?
3. **Selection and inference:** Are the model library, nested patient-level
   selection, continuation-value estimation and uncertainty procedures
   appropriate for the sequential target, especially near switching boundaries?
4. **Data requirements:** What dose-specific overlap, effective sample size and
   precision requirements should determine whether an action is supported, and
   how should we size development, independent audit and final validation cohorts?
5. **Validation priorities:** Which bias, coverage, subgroup and missing-outcome
   evaluations must pass before a real-data study or prospective silent evaluation?

In one recorded synthetic serving run, 211 of 240 patients received abstentions.
The mean simultaneous half-width was approximately 0.0507, compared with an
illustrative benefit threshold of 0.02. This motivates reviewing the evidence
rule, but it does not establish a clinical MCID or justify weakening error
control. Likewise, perfect treatment ranking among selected recommendations in
a limited synthetic sensitivity sweep is not evidence of clinical reliability.

If possible, please mark each checklist item as acceptable, requiring revision,
or requiring further evidence, and identify the highest-priority next study.
Endpoint, MCID and safety decisions will also need clinical collaborators;
I am asking for your statistical judgment on how to formulate and evaluate them.

Thank you for your guidance.

Best regards,
[Your Name]

## Complete review checklist

1. **Intended use and population.** Define eligibility, decision times, stages,
   horizons, intended users, usual-care comparator and research-only boundaries.
2. **Outcome and utility.** Replace the free-text keyword endpoint with an
   approved measurement definition; specify direction, units, timing, cumulative
   reward and benefit–harm trade-offs. Establish meaningful benefit thresholds
   with clinical and patient input, not synthetic standard deviations.
3. **Causal estimand.** Distinguish conditional action value under a fixed future
   policy, optimal sequential regime value and the value of the actual
   agent-plus-human workflow, including abstention and fallback care.
4. **Treatment and dose definitions.** Review medication, dose, unit, route,
   formulation, frequency and duration; distinguish prescribed, dispensed,
   administered and taken treatment. Specify combinations, titration, stopping
   and adherence beyond the current discrete doses.
5. **Causal identification.** Review the causal diagram, mandatory adjustment,
   time-varying confounding, consistency, positivity and sensitivity to
   unmeasured confounding. Tailoring-feature selection must not silently remove
   required adjustment variables.
6. **Longitudinal data validity.** Audit decision-time availability, leakage,
   laboratory timestamps, measurement error and missing covariates. The current
   90-day lab-age warning is illustrative, not an approved safety rule; missing
   source dates must not be mistaken for dated observations.
7. **Intercurrent events and missing outcomes.** Prespecify switching, rescue,
   discontinuation, toxicity, death, loss to follow-up and censoring strategies.
   Complete-case analyses do not automatically identify the desired target.
   Trial evaluation needs the randomized denominator and a missingness plan.
8. **Algorithm and feature library.** Review Q-learning variants, pooling,
   regularization, nonlinear terms, interactions and tailoring sets. Confirm
   that the expanded library addresses the earlier model-selection request and
   includes meaningful comparators without an uncontrolled search.
9. **Honest selection and ensembles.** Review nested patient-level resampling,
   site/time grouping, held-out sequential-value selection and frozen weights.
   Raw Q values from models with different continuation policies are not
   automatically estimates of the same target.
10. **First-stage continuation estimator.** Review cross-fitting, terminal and
    transition nuisance models, boundary-sensitive terms, residual correction
    and shrinkage. Select against the sequential target; distinguish diagnostic
    error decomposition from causal attribution.
11. **Uncertainty validity.** Specify whether uncertainty is conditional on a
    frozen policy or includes policy/model selection. Review whole-patient
    resampling, near-tie nonregularity and empirical coverage. Bootstrap
    selection frequencies are not probabilities of causal optimality.
12. **Multiplicity and post-selection inference.** Define the protected family
    across actions, stages and profiles. Compare all-pairs Bonferroni with
    justified alternatives, including selection-aware leader comparisons or
    joint max-statistic methods. Changing the family changes the error guarantee.
13. **Decision and abstention rule.** Specify the null hypothesis and whether
    evidence must establish benefit greater than a clinical threshold. Evaluate
    false recommendations, missed gains, option sets and fallback care.
    Comparing a lower bound with a threshold is not inherently double-counting;
    it represents a different evidentiary question.
14. **Dose-specific support and sample size.** Review action counts, propensity
    support, effective sample size, imbalance and covariate range. Set
    precision/power requirements by dose and stage; unsupported rare doses must
    remain visible failures in performance denominators.
15. **Independent profile audit.** Review neighborhood definitions, local bias
    tolerances, simultaneous tests and cohort sizing. The simulated
    61,440-patient audit calculation depends on its pilot assumptions; it is not
    a clinical sample-size recommendation. Separate audit precision from training
    needs and prohibit tuning on the final audit.
16. **Simulation adequacy.** Prespecify fresh seeds, independent training
    replications and sample-size grids. Include misspecification, near ties,
    rare doses, weak overlap, missingness and distribution shifts. Report failed
    fits, bias, coverage, regret and abstention with uncertainty and full denominators.
17. **Subgroup performance and fairness.** Prespecify clinical and demographic
    strata, minimum support and multiplicity. Distinguish genuine treatment
    similarity from poor precision or model bias; overlapping counts must not
    be added.
18. **Locked and prospective validation.** Separate development, calibration,
    audit and untouched final evaluation. Plan external/site/time validation,
    then silent evaluation of actual decisions and outcomes. Evaluate overall
    policy value and safety, not just accuracy among selected recommendations.
19. **Biomarkers and additional outcome modules.** If included, review spatial
    omics QC, batch effects, leakage and predictive treatment interactions
    rather than only prognostic associations. Survival objectives require
    censoring, competing-event and estimand definitions.
20. **Protocol and governance.** Approve a statistical analysis plan, frozen
    endpoints/models/seeds, reproducible lineage, failure and stopping criteria,
    and separation of exploratory from confirmatory claims. Identify clinical,
    pharmacy, patient, ethics and regulatory review beyond statistical review.

## Suggested review packet

Send this checklist and these documents with a code snapshot/version identifier:

- [Validation protocol](VALIDATION_PROTOCOL.md): target, identification,
  evidence gaps and prospective evaluation requirements.
- [Dose-aware workflow](DOSE_AWARE_WORKFLOW.md): actions, model library,
  sequential selection and research-workflow limitations.
- [Latest contrast-selection results](CONTRAST_SELECTION_RESULTS.md): completed
  synthetic evaluations, residual bias and unsupported-action findings.
- [Audit sizing and boundary results](AUDIT_SIZING_AND_BOUNDARY_RESULTS.md):
  audit assumptions, sizing experiment and boundary-model evidence.
- [Open clinical decisions](OPEN_CLINICAL_DECISIONS.md): endpoint, threshold,
  output/evidence preference and lab recency questions for clinical co-review.

The architecture HTML and illustrative case study can accompany this packet,
but should not replace the protocol, implementation snapshot and results.
Historical reports reflect their recorded runs; the results were not all rerun
on the latest code for this email.
