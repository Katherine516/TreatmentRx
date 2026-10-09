# TreatmentRx: consolidated professor decision draft

**Unsent. Sending is on hold at the user's request (2026-10-08).** This merges
the research idea and statistical-review requests in `PROFESSOR_EMAIL.md` and
`TREATMENTRX_PLAN_PROFESSOR_EMAIL.txt`; those earlier drafts and the comprehensive
review checklist are retained. No sending account or recipient was selected.

Subject: TreatmentRx: choosing the estimand and a focused methods-paper question

Dear Professor [Last Name],

I would appreciate your guidance on TreatmentRx, a synthetic-data research
prototype for dynamic treatment regimes. Building on your suggestions, it now
includes multiple learning specifications, explicit medication–dose actions in
a separate research workflow, uncertainty-based abstention, and auditable safety
checks. I hope to develop a focused methodological/simulation paper from this
work; no real cohort or clinical validation is available yet.

Our RA reference integrates stochastic outcomes rather than using only mean
transitions. An initial 20-refit study gave the following simultaneous coverage
across all 15 treatment pairs (nominal 95%):

| Stage | Legacy mean-path reference | Integrated retained-benefit target | Integrated complete-follow-up target |
| --- | ---: | ---: | ---: |
| Stage 1 (169 assessments) | 27.8% | 29.6% | 46.2% |
| Final stage (631 assessments) | 86.4% | 85.9% | 85.9% |

A separate 20-refit diagnosis found that bootstrap increased final-stage
complete-follow-up coverage from 90.1% to 95.2%, but stage 1 only from 49.7% to
50.3%. These are development results, not confirmation. At stage 1, we must also
separate fitted-policy evaluation from the optimal-continuation reference.

A pre-registered follow-up found one specific cause at stage 1. A hepatotoxic
treatment's delayed cost depends on the patient's current ALT, which the served
stage-1 model cannot represent, and its error tracks ALT (correlation 0.77).
Adding ALT as a stage-1 tailoring variable removed that error and raised stage-1
coverage by 6 to 7 points, to 89-94%, in a development screen. It is one
cause, not the whole gap, and the served model is unchanged.

Question 1 below now has a measured price. If dropout ends benefit, the model
must also estimate the probability of staying in care. In our N=800 simulation,
the fitted linear-retention analysis had median interval half-width 0.051 and
15 recommendations per 100 stage-1 assessments, versus 0.026 and 32 for the
complete-follow-up target. The true-retention diagnostic gave 0.032 and 32.
These are synthetic development findings, not clinical costs; the targets also
have different true treatment contrasts. The diagnostic removes both retention
bias and sampling error and does not establish that model shape is irrelevant.

A subsequent paired development screen found that a favorable **synthetic**
burden grouping reduced value-estimation RMSE by 35%, while increasing an
independent retention cohort from 800 to 3,200 reduced it by 28%. Neither is
clinically validated; whether any real grouping is defensible needs review.

Could you advise on three decisions?

1. Does dropout represent **missing follow-up** while benefit continues, or
   **the end of accrued benefit**? Which endpoint, horizon and continuation-policy
   target should define the analysis?
2. Which paper question is strongest: valid inference for a frozen continuation
   policy, or sequential policy learning and the value of the complete
   abstaining system with a specified fallback? I suggest resolving the former
   first rather than claiming both contributions at once.
3. What family-wise coverage, false-recommendation limit, subgroup requirements
   and abstention/fallback performance should the protocol require? The current
   benefit thresholds are illustrative, not clinically established MCIDs.

Population simulation would remain separate: demographic evidence informs
composition, not treatment effects, and communication profiles affect wording
only. Oncology expansion would follow a sound RA reference and an agreed protocol.

Thank you for your guidance.

Best regards,
[Your Name]

## Internal references, not part of the email

- Initial reference comparison: `OPEN_CLINICAL_DECISIONS.md`, section 5;
  training seed block 202710071, 20 refits, 800 assessments.
- Fresh diagnostic block: `COVERAGE_DIAGNOSIS.md` and
  `results/coverage_diagnosis_20261008.json`; seed block 202810081, 20 paired
  refits per variant, 177 stage-1 and 623 final-stage assessments per variant.
- The studies use different seeds and stage mixes; do not treat their difference
  as a paired intervention effect. Both are synthetic development studies.
- Stage-1 ALT mechanism: `ALT_HISTORY_TEST_20261008.md` and invariant 89;
  fresh block 203110081, predictions committed before the run (`645eaaf`).
- Retention cost: `RETENTION_DIAGNOSIS_20261008.md`; fresh block 203210081,
  predictions committed before the run (`1a7c8a8`).
- Retention precision: `RETENTION_PRECISION_REVIEW_RESULTS_20261008.md`; fresh
  block 203310081, protocol committed before the run (`9f72bad`).
- Detailed checklist: `PROFESSOR_EMAIL.md`. Current open decisions, including
  comorbidity routing: `OPEN_CLINICAL_DECISIONS.md`.
