# Study E4 · Treatment selection under uncertain patient states

12 December 2026. Development study on synthetic patients only. No clinical threshold, independent confirmation or serving change. Preserve E1 and previous follow-up artifacts. The launch manifest hashes this document and all simulation and estimation inputs.

## Question and proposed decisions

Can an estimator of current disease and an explicit progression and function check improve decisions compared with simple advice on delayed reports? The main comparison is H minus A in S3. Evaluate the whole pathway even if every local check passes. No policy can qualify on B24 alone.

- The proposed research limits are zero added advanced disease probability and at most 0.05 lost function units on the 0–3 scale. The latter is an illustrative small tolerance, with zero loss shown as a stricter sensitivity. These assumptions need independent review before any new confirmation.
- Report paired mean differences and two-sided 95% t intervals over 20 independent cohort seeds. The development screen requires the upper progression bound at or below zero, the lower function bound at or above −0.05, and the lower B24 bound above zero. Flag any mean B24 loss of at least 0.01 in either level of age band, comorbidity, fitness, hidden susceptibility or recovery. Such a flag blocks advancement. Also report the estimated population share of the 256 joint classes with loss at least 0.01, treating sparse sample estimates as descriptive. No threshold implies clinical safety.
- All further comparisons are exploratory. Report point estimates, uncertainty and sensitivity checks. No formal multiple-comparison claim. A development pass permits planning, not automatic confirmation.

## Data and policies

For each of 20 paired seeds use 1,000 independent usual-care training patients per world and 10,000 other assessment patients per world, paired across policies and worlds via common random numbers. Seed 41212000 + 1000 times block index 0–19 for training, plus 1 for assessment. Never pool worlds as independent evidence. Use four decisions at 0, 6, 12 and 18 months, terminal B24 at 24, noisy training endpoints, 90% clinician acceptance and full receipt for primary analyses. Every eligible visit gets an offer. Advanced disease is absorbing, known immediately and has one feasible action. No hidden trait enters a policy.

S1 is the original timely control. S5 uses the previous high-susceptibility stress test with timely reports. S3 uses the same S1 transition distribution with a variable report age. Each 180-day interval has at most one disease transition on a uniformly random day. At each return visit, report ages 0, 7, 30, 90 and 180 days have equal probability. Ten percent of reports are independently absent and fall back to the prior visit. The initial state and current function are available. The report reflects disease on its assessment date and is released by the decision. Each decision-day disease assessment is separately reconciled the following day, usable at the next visit. This is hypothetical. It distinguishes stale information from a hidden outcome. Fixed-age runs without missing reports compare A and C with the same fitted filter across ages. Do not interpret the synthetic lag mixture as hospital data.

| Arm | Policy |
|---|---|
| A | Simple action from the latest available report |
| B | Existing LS-11 adapter using the reported state and persona |
| C | Simple action on inferred state, intensify if active probability exceeds 0.5 |
| D | LS-11 on inferred state with history alone |
| E | LS-11 on inferred state plus visible persona |
| F | Same learner using known model probabilities and observable history |
| G | Simple advice and usual fallback with timely observations |
| H | E with a learned progression and function check, fallback to A |

Use the original library and loss weight fitting. Replace active indicator and relapse features with the active probability and its interaction with a prior controlled report. No extra observation fields for the action learner. When observations are timely A, C and G coincide and B, E and F coincide. Reuse identical fits. Train the pooled transition table from the first two reconciled training intervals with half-count smoothing, using leave-one-patient-out counts for fitted training rows inside each outer training split. Exclude the entire held-out fold from the estimator. The Bayesian update conditions on report age, reported disease, prior reconciled state, actual receipt and the advanced signal. F integrates over hidden sensitivity using known transition probabilities. The learned filter knows the assumed observation process. Compare a logistic baseline as a state predictor only.

H uses two terminal outcomes fitted jointly with 48 extremely randomized trees per stage, minimum leaf 12, backward under future simple advice. Veto changes projecting higher advanced probability or function loss over 0.05 versus the simple order. This is a local, estimated check. Evaluate H against A on held-out trajectories. In S3 assess A and H separately under F1–F3 choice scenarios without refitting. Use actual receipt in transitions and updated histories. Orders and receipt are separately logged.

## Outputs and checks

B24 is function/3 multiplied by 1, 0.5 or 0 in controlled, active or advanced disease. Report each component, advice and receipt, disagreements, veto frequency, class and subgroup losses. Evaluate filter accuracy, Brier score, mean predicted and observed active share, mean Bernoulli variance and ten-bin calibration error on the same non-advanced A histories after entry. Report stale cases separately. The evaluator measures absolute treatment contrast and regret of each recommendation against a privileged optimal continuation conditional on true state and trait, with full receipt. These are diagnostic per-offer comparisons. Hold preference analysis separate. Use development results to choose the next move.

Check the original S1 paths, the one-visit delay limit, report chronology, exposure, treatment feasibility, posterior identities, patient-level splits, study seeds and record hashes. Record failed blocks. A rerun must preserve seeds and input identity. No failed block may be silently replaced.
