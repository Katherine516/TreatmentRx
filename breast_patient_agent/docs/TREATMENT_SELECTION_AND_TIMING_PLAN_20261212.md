# Study E1 · Which treatment to suggest and when to speak

12 December 2026 · Proposed experiment with working defaults selected · No study launched

[Project review](../../docs/TREATMENTRX_PROJECT_REVIEW_20261212.md) · [Study D results](BREAST_PATIENT_AGENT_ABSTENTION_RESULTS_20261208.md) · [Data audit](REAL_DATA_SOURCES_20261212.md)

## 1. Decision and scope

**Test the existing four-model agent first.** A simulated clinician can benefit from choosing better actions, from offering advice at more useful visits, or from both. Study D randomized the timing of learned advice. The December exploratory comparison changed timing and action together. E1 supplies the missing comparison by keeping TreatmentRx's decision to speak and replacing only the suggested action.

Timing means **whether advice is offered at an existing visit**. The study does not change appointment dates or when therapy starts. Selection means **which feasible action to suggest**. The clinician still chooses the order. The primary outcome is the value of offering a policy over four visits, including declined recommendations.

This is a simulation experiment. No real records are needed. E1 is a proposed subdivision of the next research step. E2 will test the eleven-learner adapter. Study F will introduce patient choice. Neither is active in E1.

| Decision | Selected default | Reason |
|---|---|---|
| Patient world | Freeze S1, decisions at 0, 6, 12 and 18 months, B24 at 24 | Preserve comparability and accept that the simple rule may win |
| Training | Independent histories under current usual care, one fitted agent per cohort | Isolate policy changes from changes in data collection or refitting |
| Main training size | 1,000 patients per fit | The exploratory comparison suggests a small difference here. Reserve 300, 500 and 4,000 for sensitivity analyses |
| Estimation | Existing four learners, existing weight grid, ordinary trajectory bootstrap with 100 draws per fit | A change in estimator or uncertainty procedure would introduce another factor |
| Decision | Existing induction goal, 0.02 threshold, support at least 10, calibration error at most 0.05 | Retain the current gate and read actual statuses from the agent |
| Clinician | 90% acceptance, otherwise usual care. No randomized resolution of equipoise | Same behavior in all arms |
| Patient | Full adherence, accurate reports, unchanged transition model and hidden traits | Separate clinician acceptance from future patient autonomy |
| Evaluation | Exact history tree plus an independent message-loop check | Avoid evaluation noise while testing actual software behavior |

## 2. Policies to compare

At history H, compute three separate quantities from information available at that visit.

- **Eligibility E(H).** Two actions are feasible and the fitted agent returns either `recommend` or `equipoise`. A missing fit, failed check, unsupported history, `review` or `blocked` never generates experimental advice. One feasible action follows the existing constraint. A malformed record fails the run.
- **Action S(H) or L(H).** S chooses intensified exactly when the current disease is active. L uses the agent's feasible `top_scored` option, even when the published action is null under equipoise. Use the existing tie rule. Do not substitute the simulator's other history-based heuristic for S.
- **Timing G(H), R or A.** G is one exactly when the unmodified research agent returns `recommend`. R is a prespecified random offer probability. A always speaks when eligible.

| Action | A · every eligible visit | R · random timing | G · TreatmentRx timing |
|---|---|---|---|
| S · disease-state rule | SA | SR | SG |
| L · learned leader | LA | LR | LG, current selective system |

Include three references. **U** follows usual care. **S-full** uses S at every two-option visit, including visits excluded only by model support or calibration, with the same clinician acceptance. It is an independent simulation-only rule and never overrides treatment feasibility. **O** is the exact best policy with the same observable information under perfect execution. O is an upper bound and is never a source of labels for fitting or timing.

The six cells share the same model-based eligibility boundary. This ensures SA and LA remain comparable even where an independent simple policy needs no model. Report S-full separately so restricting SA cannot make the learned method appear artificially strong. Study D's original forced and random arms used all two-option visits. Reproduce those definitions as regression checks, separate from the new cells.

Use [`IntensifyIfActive`](../../paper/patient_world_checks.py) as the specification for S. The existing [`sequential.SimpleRule`](../patient_agents/sequential.py) also checks whether function fell. Include an active-disease fixture after a fall in function to catch accidental substitution. Report the additional contrast V(S-full) − V(SA) to quantify how much the shared eligibility restriction costs the independent rule.

### Worked example

Suppose disease is active, function has fallen and the fitted model favors standard treatment. The simple rule would favor intensified treatment. These examples are fictional.

| Native output | LG | SG | LR and SR | LA and SA |
|---|---|---|---|---|
| Recommend standard | Offer standard | Offer intensified | Same random draw determines speech, with each arm's own action | Offer standard and intensified respectively |
| Equipoise | Silent | Silent | Offer only if the draw permits | Offer their respective actions |
| Review or blocked | Silent | Silent | Silent | Silent |

SG deliberately tests what happens when an alternative rule uses the model's opportunity to speak. A model interval favoring one action must never be displayed as support for the other. These substitutions occur inside the study harness only.

## 3. Separate the effects

Let V(X) be the population mean of true B24 for policy X, averaged over its own induced histories. Compute every difference **within the same training fit** before summarizing across fits.

| Question | Paired contrast | Interpretation |
|---|---|---|
| **Primary selection** | V(LG) − V(SG) | Change only the action mapping under the same learned gate |
| **Primary timing** | V(LG) − V(LR) | Change only the offer mechanism for the same learned leader |
| Selection at random times | V(LR) − V(SR) | Is learned action choice useful without targeting? |
| Timing with simple actions | V(SG) − V(SR) | Can the gate improve a simple rule? |
| Interaction | [V(LG) − V(SG)] − [V(LR) − V(SR)] | Does the advantage of learned actions depend on timing? |
| Unrestricted selection | V(LA) − V(SA) | Compare leaders without selective silence on common support |
| Cost of withholding advice | V(LA) − V(LG), V(SA) − V(SG) | Combine frequency and targeting effects explicitly |
| Practical benchmarks | V(LG) − V(U), V(LG) − V(S-full) | Is the full system competitive when opportunities are unrestricted? |

The two primary contrasts share LG and **must not be added**. For a breakdown of LG versus SR, use a path that adds exactly, such as (LG − SG) + (SG − SR). Show the alternative path through LR. If a single descriptive attribution is needed, average each factor's contribution across the two paths and report the interaction next to it.

### Match timing fairly

1. For each frozen fit, evaluate LG on the exact S1 tree. At visit t, divide the expected number of offers by the expected number of eligible visits under LG. Call this rate q[t]. Set q[t] to zero and flag the visit if the denominator is zero.
2. Freeze those four rates before evaluating random policies. Use the same q[t] in LR and SR. At an eligible visit draw independently of the current patient state, conditional on visit number. Couple the random draws across arms. Rates are evaluator-only controls, never a feature available to the agent.
3. This matches LG's fraction of eligible visits receiving advice at each stage in expectation for LR. Earlier actions can change who reaches each stage. Report visit-specific eligible mass, conditional offer rate, offers per starting patient and accepted offers. Do not claim identical patients, counts or total communication burden.
4. In a secondary check, calibrate a separate random rule to SG's own visit rates. Use it only for the within-S timing comparison. Also repeat Study D's single overall rate and a fixed rate of 0.25 per eligible visit. These distinguish targeting within visits from changing the distribution of offers across months.
5. If the total number of offers differs across policies, compare them at a common expected workload as a sensitivity check. For each selector, solve for a constant random offer probability matching its gated offers per starting patient by recomputing tree reach over a grid and refining bracketed roots. Choose the smallest valid root. Report unmatched cases and residual errors above 1e−6.

### Distinguish immediate decisions from downstream changes

Applying the same gate to two policies need not select the same people at later visits. The primary contrasts include these downstream effects. Add a second diagnostic on a **fixed distribution of histories** reached under U.

At each visit, hold history fixed, apply each offer/action combination once, and return to U for all later visits. Use exact conditional continuation values under U. For a fixed history, the expected gain is

```text
offer probability × 0.90 × [Q under usual continuation(H, suggested action) − V under usual care(H)]
```

Weight by the same usual-care history probabilities in all arms. Report monthly effects, leader disagreement, and the proportion of gated visits where actions differ. Distinguish no opportunities to disagree from no advantage when they disagree. Never sum these one-visit effects as an estimate of whole-policy value.

## 4. Engineering changes

Keep the [Study D implementation](../agent_loop/abstention.py) and the [core decision layer](../../src/treatmentrx/decision/__init__.py) intact. Add research-only modules in a new experiment namespace. Study D hashes Python sources in multiple directories, so use its frozen commit for historical reproduction. Do not regenerate its manifest.

### TreatmentRx research agent

| Target | Change | Required behavior |
|---|---|---|
| [Research agent](../agent_loop/treatmentrx_agent.py) | Wrap `recommend()` with a read-only decision snapshot | Preserve feasible actions, native status, top action, support, calibration, interval and threshold. Verify LG reproduces native behavior |
| Proposed `selection_timing/policies.py` | Separate `eligible(snapshot)`, `select(observation, snapshot, rule)` and `offer_probability(snapshot, stage, mode, rates)` | Return a feasible candidate independently of the decision to speak. Never infer uncertainty for S from L |
| Proposed `selection_timing/runner.py` | Fit once, freeze weights and bootstrap draws, then evaluate all arms | No per-arm training, tuning, feedback updates or cache reuse across fits |
| [Protocol](../agent_loop/protocol.py) | Keep the existing four message schemas unchanged. Add a separate study trace | Store native recommendation and experimental offer separately. Never mutate the agent's card or turn experimental offers into serving output |

### Patient agents and simulated clinician

| Target | Change | Required behavior |
|---|---|---|
| [Patient environment](../agent_loop/environment.py) | Create a fresh twin cohort for each arm with identical base seed, population label and patient indices | Preserve baseline persona, hidden traits, initial state and transition draws. Apply each arm's actual order to its own evolving history |
| [Sequential world](../patient_agents/sequential.py) | Leave S1 dynamics, visits and B24 unchanged | No extra persona effects, autonomy, new disease rules or action-dependent observation changes |
| [Clinician](../agent_loop/clinicians.py) | Wrap usual care and acceptance logic in a study-only adapter | Use separate draws for offer, clinician acceptance and fallback action. Log whether advice was accepted even when usual care would choose the same action |
| [Workflow](../agent_loop/workflow.py) | Add a paired runner around the visit loop | Recompute observations and advice after each order. No replaying later states from a different policy |
| [Exact evaluator](../agent_loop/exact.py) | Add arm-specific reach, offers, conditional continuations and class-level outcomes | Hidden variables remain evaluator-only. Track all patients, including those who progress and no longer have two choices |

Use a distinct event key such as `communication / offer_e1` for random speech. Reuse existing acceptance, assignment and clinical keys. Never put the arm name in the underlying twin seed. Cache the native snapshot by fit and observation, not the random offer.

For either action a, let U(a|H) denote its usual-care probability, p the eligible offer probability and s the selected action. Log the **marginal** order probability before sampling the offer.

```text
P(order = a | H) = (1 − 0.90 p) U(a | H) + 0.90 p × 1[a = s]
```

If p is zero use U directly. When an offer is realized, the conditional probability given that offer differs from the marginal probability. Store both with explicit names. Use the marginal mixture for exact policy evaluation.

**Minimum trace.** Fit ID, policy ID, synthetic patient ID, visit, observation key, eligibility and reason, native status, two leaders, gated flag, offer probability, offer made, proposed action, accepted, ordered action, marginal and conditional propensities, actual exposure and subsequent observation. Store true class and B24 in a separate evaluation table. Do not copy privileged fields into training data. Log full traces only for fixtures, then retain aggregate counts and hashes.

## 5. Evaluation and statistical plan

### Execution sequence

1. **Unit fixtures.** Use deterministic examples with an action disagreement, equal leaders, a blocked history, an unsupported history, a declined offer and an absorbing state. Test each factor in isolation.
2. **Development pilot.** Use 20 fresh independent training cohorts at N = 1,000. Time the runner and estimate paired variation. Use a different seed namespace from D, the exploratory review and confirmation. Pilot means cannot determine which arms survive.
3. **Size the primary comparison.** Target a 0.001 B24 difference per primary contrast, an engineering resolution for this narrow S1 gap. Use 90% marginal power, two-sided family error 0.05 and Bonferroni planning for two comparisons. For each paired pilot SD s, calculate `ceil(((2.2414 + 1.2816) × 1.2 × s / 0.001)^2)`. Take the larger count with a floor of 100 fits and cap of 500. These are independent **training cohorts**, each containing 1,000 patients. If the estimate exceeds the cap, report infeasibility and a detectable effect at 500. Do not silently change the target or launch an underpowered confirmation.
4. **Freeze before confirmation.** Record source and dependency hashes, planned sizes, public configuration, training and evaluation seed namespaces, exclusions, metrics, signs, and reporting rules. Run fresh fits only after the pilot and verification requirements pass. Preserve pilot outputs separately.
5. **Secondary checks.** Use 40 independent fits per additional size (300, 500, 4,000) under current care and 40 each at N = 1,000 under the existing stronger and weaker care settings. Train under the corresponding care process. Revalue fixed fits at clinician acceptance 0.5, 0.7 and 1.0, recalibrating the rate controls. Keep these exploratory.

### Endpoints and reporting

- **Primary.** Mean paired B24 differences for selection and timing. Compute uncertainty across independently trained fits, never across tree nodes, visits or patient classes. Use paired t intervals with 97.5% confidence per contrast for simultaneous Bonferroni coverage. Report paired standard errors, both signs and exact denominators. Show a paired cohort bootstrap sensitivity analysis with 5,000 resamples. A degenerate zero-variance result requires a structural check.
- **Downside.** Fraction of fits below U by more than 1e−9. Separately calculate the population weight of classes with expected B24 at least 0.01 below U, per fit. Report the mean, upper tail and worst class with its population weight. Use the same class definition and weights across arms. Compare against S-full as well as U.
- **Mechanism.** Offer rate, offers and accepted offers per patient, disagreement with the simple rule, probability of changing the actual order versus the coupled usual-care twin, disease control, advanced disease and mean function at 24 months. For comparable stages, include expected function declines along the trajectory. Retain absorbing branches for secondary outcomes even when their final B24 is zero.
- **Heterogeneity.** Prespecify baseline fitness, comorbidity and age groups. Inspect susceptibility and recovery only in the evaluator. Report population weights, subgroup means and loss shares. Treat these analyses as exploratory.
- **Reference gap.** Report the difference from O and the absolute value of U, S-full and each cell. Never divide by a near-zero possible gain. Separate uncertainty across trained fits from assumptions about the world.

### Verification before interpreting results

- At zero acceptance or zero offer probability every arm reproduces U. At offer probability one, SR and LR reproduce SA and LA on common support. Equal action mappings give zero selection effect. Equal offer mappings give zero timing effect.
- LG agrees with the original agent for every reachable decision on a fixture. No action outside the feasible set, no advice on review or blocked states in the factorial cells, no use of future data. The simple comparator checks disease alone.
- Check exact probability sums and the two decomposition identities to 1e−10. Confirm the S1 benchmarks to rounding. Validate the rate denominators and all no-eligible-visit cases.
- On three fresh fixture fits, independently simulate 10,000 paired patients per fit. Compare arm values and paired differences with exact values using a tolerance of four simulation standard errors plus 1e−6. Investigate discrepancies before release. Verify the same-arm twins match exactly.
- Save failures with seeds and reasons. Resume interrupted jobs with their original seeds. A failed fit invalidates its entire paired block. Do not replace hard cohorts. Unresolved integrity or missing-block failures prevent a confirmatory claim.

## 6. How the result changes the project

Report a primary contribution as supported only when its simultaneous interval is entirely positive. Flag estimates smaller than 0.001 as small at the chosen simulation resolution. A confidence interval crossing zero is inconclusive. Show any downside deterioration alongside the mean. These thresholds carry no clinical interpretation.

| Result | Next move |
|---|---|
| Only timing supported | Test whether a simpler gate plus S retains value. Check whether S-full already dominates |
| Only selection supported | Prioritize learning action contrasts and revisit the cost of conservative timing |
| Both supported | Test portability with LS-11 versus loss-selected single, equal weights and unpenalized combination under the same harness |
| Neither supported or very little disagreement | Publish the S1 limitation. Test a separately specified noisy-observation world and history versus history plus persona |
| Mean improves but subgroup loss grows | Describe the trade-off and hold any claim of overall superiority |
| S-full remains better without a workload constraint | Keep it as the practical S1 comparator. Require a justified reason for restricting advice frequency |

Deliver a table of all policies, a paired contrast plot with simultaneous intervals, a benefit-versus-offer-count plot, a subgroup loss table, an integrity report and a run manifest. Keep the negative controls and all failed hypotheses visible.
