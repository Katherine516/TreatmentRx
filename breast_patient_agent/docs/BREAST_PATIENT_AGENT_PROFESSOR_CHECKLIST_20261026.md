# Patient-agent simulation: professor decision checklist

Date: 2026-10-26, revised 2026-10-30 to match the revised plan. For discussion; no professor decisions recorded yet.

**Proposal:** Start with a fictional methods study of non-metastatic breast cancer. Persistent patients differ in constitution and lifestyle through a structured persona (age band, comorbidity, fitness, activity, access and support, symptom-reporting style), whose attributes act only through declared roles; a null world and a hidden-attribute world are always included. Patients follow several treatment and recovery phases with two adaptive decisions. Structured state transitions determine events; no language model generates them, and narrative templates only describe the observed history.

Full defaults, trade-offs and data requirements: [simulation plan](BREAST_PATIENT_AGENT_SIMULATION_PLAN_20261023.md).

## Choices needing your input

| Done | Decision | Recommended default | Main trade-off / input needed |
| --- | --- | --- | --- |
| [ ] | Research aim — D1 | Fictional methods prototype first | Can start without patient records; cannot demonstrate real treatment benefit. Is this sufficient for the first research contribution? |
| [ ] | Patient setting — D2 | Adults, stage II–III, HR-negative/HER2-positive, no prior systemic therapy for this cancer | Narrow scope simplifies modeling but limits generalizability and later sample size. Confirm or replace the setting; identify a breast-oncology reviewer. |
| [ ] | Treatment decisions — D3–D4 | (1) After interval 2 of 6 abstract intervals, intensity 1.0 or 0.75; (2) after surgery, standard or escalated adjuvant, informed by residual disease. Shared safety rules | The smallest genuinely sequential problem, still exactly enumerable. Are these the right questions? Values and intervals are fictional, not clinical doses, cycles or regimens. |
| [ ] | Main outcome — D5 | Terminal 24-month recovery score R24 (function at 24 months if free of a disease event, else 0); report recovery status, function-weighted event-free time, disease events, toxicity and function separately | Matches your B24 framing and says who recovers, but ignores transient toxicity, so the time-based outcome stays as a secondary. Confirm, or prefer disease control with separate harm constraints. |
| [ ] | Persona roles — D13 | Each attribute is inert, prognostic, an effect modifier, an adherence driver or a reporting bias, varying by world; a hidden-fitness world tests unobserved differences | Makes constitution and lifestyle testable without inventing evidence. Which roles matter most? |
| [ ] | Learners — D9 | Simple rules, one regularized learner, and the existing learner library with Stack-11 through an adapter | Tests your ensemble gate on a breast-flavored population as well as the simple baseline. Confirm both emphases. |
| [ ] | Benefit and harm — D10 | Gain worth detecting: 0.01 on the R24 scale; evaluation Monte Carlo SE target: ≤0.001 | Engineering thresholds, not clinical thresholds. Confirm/change the gain; specify acceptable overall/subgroup losses and disease-control trade-offs. These losses have no accepted default yet. |
| [ ] | Clinical data route | Audit one linked source with a clinical collaborator in parallel | May improve future relevance but adds access work. Name a collaborator/source, or keep this phase methods-only without a calibration timetable. |

For each row, record **keep/change/defer, rationale, owner and date**. Deferred clinical context permits an unlabeled fictional fixture; unresolved endpoint or harm criteria prevent freezing the comparative study.

## Team defaults unless you want a different scope

- Eight trait combinations as the exact verification base; in study worlds, traits come from persona attributes through declared tables. No claim of real population prevalence.
- Core worlds have no death or loss to follow-up; those are extension worlds.
- Randomized 50:50 training assignment at each decision when both actions are feasible; complete observations first, then separate noise/delay/missingness experiments.
- Fixed reference, always-lower and always-escalate policies, simple observed rule and a same-information benchmark alongside the learners.
- Start with 20–50 traces, 1,000 training patients per replicate, 20 development replicates per core world and about 10,000 independent evaluation patients. Final sizes follow the pilot.
- Retain null/harmful results and failures. Persona effects are declared scenarios, never findings; narrative templates stay deterministic. Continuous traits are deferred.

## Data and readiness

**Fictional prototype:** no real patient dataset required. The team must still specify calendar timing, transition parameters, safety/fallback rules, observation models, function mapping, learner settings and verification tolerances.

**Later clinical calibration:** linked eligibility, actual administered exposure and modification reasons, dated response/toxicity/function, local/postoperative treatment, recurrence/death/follow-up, and treatment-choice context. Verify access, measurement timing, action support and independent validation; predictive fit alone does not establish effects of changing treatment.
