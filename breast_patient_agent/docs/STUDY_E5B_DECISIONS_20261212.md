# E5b decision memo for the research meeting

12 December 2026 · Working recommendations for synthetic research · [Original results](STUDY_E5B_DEVELOPMENT_RESULTS_20261212.md)

## 1. How much loss of physical function is acceptable?

**My default is zero additional mean functional loss for advancement.** Keep oldest reports first (D) as reference at both capacities. Carry P forward as a comparator only at 0.5 and test a new policy with an explicit function constraint in a separate [E5c development protocol](STUDY_E5C_DEVELOPMENT_PROTOCOL_20261212.md).

At 0.5, P reduced the advanced-disease rate by 0.1155 percentage points but reduced mean function by 0.001525 on a simulated 0–3 scale (95% interval −0.002757 to −0.000293). At 1.0, the function difference was −0.003180 (−0.004459 to −0.001901). Both declines were small and both intervals excluded zero. The original E5b margin allowed up to 0.05 loss. Keep its recorded pass at 0.5 and failure at 1.0 intact. A stricter rule applied now is a new decision.

- **Keep −0.05.** This preserves continuity and permits trade-offs. We lack evidence that this particular allowance reflects patient priorities. A positive composite can coexist with declining function.
- **Use a zero lower confidence bound.** This is conservative and easy to audit. It demands strong evidence of preservation and in practice often requires a positive effect. A truly neutral policy will rarely clear it with noisy data. It does not protect every person.
- **Choose an anchored tolerance later.** This is preferable for a real study. Use a defined patient-reported measure, for example [PROMIS Physical Function](https://healthmeasures.net/wp-content/uploads/2026/05/PROMIS-Physical-Function-User-Manual-and-Scoring-Instructions_24Nov2025.pdf), measured before treatment and repeatedly thereafter. Record instrument version, date, missingness, toxicity and patient-rated changes. Agree with patients and clinicians how much deterioration is acceptable for a specified disease-control benefit. Do not equate a within-person change with an allowable between-policy mean loss or convert the simulator's scale directly. See the [FDA guidance on patient-reported outcomes in cancer trials](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/core-patient-reported-outcomes-cancer-clinical-trials).

Evaluate the whole distribution alongside the mean. Report how often a simulated person's function ends lower or higher than their paired D trajectory, deterioration from baseline and the subgroup signals. Those paired counterfactuals depend on shared random draws and cannot be observed jointly in real patients. The prior slow-recovery and comorbidity findings justify monitoring access and burden.

## 2. Which workflow should anchor the timing model?

**Start with one site's scheduled, nonurgent response reviews during neoadjuvant systemic therapy for stage II–III HR-negative/HER2-positive breast cancer.** This matches the [project's target population](REAL_DATA_SOURCES_20261212.md). Select one resource that can actually be scheduled, such as a repeat structured breast assessment before the next planned treatment decision. Confirm with the site whether a real capacity limit and discretion to repeat exist. If either is absent, this site cannot validate the queue assumption.

[ASCO's neoadjuvant guideline](https://ascopubs.org/doi/10.1200/JCO.20.03399) describes regular clinical response assessment and a role for imaging when progression is suspected or surgery is being planned. Do not construct a schedule of routine extra scans from this simulation. Exclude urgent or mandatory evaluations from the discretionary queue. Keep clinical examination and imaging as separate measurement types. The simulator's six-month visits and disease states have no established one-to-one clinical mapping.

A pre-infusion blood test would be easier to timestamp but would answer a different question about readiness for treatment. A surgical pathology review has a clear report and decision but fewer repeated allocation opportunities. The proposed workflow has a better chance of capturing repeat decisions. It also has harder-to-verify timestamps, clinician notes and selection effects. A narrow subtype reduces heterogeneity at the cost of sample size. Assess feasibility before expanding it.

Start with a retrospective audit that includes decisions with no report, no request, failed requests and no treatment receipt. Link assessment, first visibility, queue arrival, allocation cutoff, latest useful result, decision, order and actual receipt. Check denominator completeness with scheduling records. Preserve synchronized site time across patients. Verify a sample of anomalies and ordinary links against charts. Estimate turnaround, completion and extra visits descriptively. Use a later time period for replay. Error rates require a common reference assessment, and the causal effect of waiting needs a separate design. The [hospital demo](E5B_WORKFLOW_DATA_20261212.md) and the public I-SPY workbooks cannot supply those links.

## 3. Is the gain worth confirming?

**Do not launch confirmation yet.** Focus development on 0.5 requests per starting patient, with D as the active comparator. A request budget is divided across the cohort and follow-up visits. It is not a cap for an individual. There is no evidence here that reducing capacity improves care.

At 0.5, net B24 improved by 0.001167 [0.000660, 0.001674]. At 1.0 the estimate was 0.000286 [−0.000079, 0.000650]. The lower capacity cleared a zero hurdle. A meaningful magnitude remains undecided.

Use **+0.001 net B24 per starting patient as a provisional engineering hurdle** for new development. This is one synthetic request fee per starting patient, a transparent benchmark for the additional complexity of changing the queue. Both strategies use the same number of requests, so this benchmark does not represent measured incremental cost. It was chosen after E5b. There is no established clinical importance for this number. Show sensitivity at 0, 0.0005, 0.001 and 0.002. The E5b low-capacity interval clears the first two hurdles only. Estimate actual implementation costs, travel, time and patient preferences before fixing any confirmatory margin.

Require a lower 95% bound above the chosen net hurdle alongside the progression, function, raw B24 and subgroup checks. Increasing sample size narrows uncertainty but cannot repair an unfavorable expected effect. Size a new experiment only after calibration and after estimating the smallest plausible favorable effect and variance of each paired cohort contrast. Keep independent training and assessment seeds. The planning unit is a simulated cohort, never a clinical sample size.

## Decisions to take to the professor

- [ ] Endorse zero functional loss as an interim research screen or specify the evidence and patient involvement required to set a different margin.
- [ ] Identify the site, responsible clinical team, repeat assessment resource, discretionary eligibility and authorized source of synchronized timestamps.
- [ ] Agree on the minimum worthwhile gain, burden weights and confirmation objective before registering a new study. Leave 1.0 closed unless new evidence changes its rationale.

These are proposed defaults. No clinical sign-off, site access or external validation is implied.
