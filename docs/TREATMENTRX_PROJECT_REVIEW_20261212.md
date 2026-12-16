# TreatmentRx project review

12 December 2026 · Repository through `0beaf20` · Research simulations only

[Next experiment](../breast_patient_agent/docs/TREATMENT_SELECTION_AND_TIMING_PLAN_20261212.md) · [Real-data audit](../breast_patient_agent/docs/REAL_DATA_SOURCES_20261212.md) · [Stage paper](../paper/main.pdf)

## The finding to discuss with the professor

TreatmentRx can test a question that is hard to answer from routine records. When a clinician and an algorithm work together over several visits, how much does the system gain from **which action it selects**, and how much from **when it offers advice**?

The strongest evidence so far concerns deferring decisions. With little training data, selective advice substantially reduced the risk that a fitted system would underperform simulated usual care. A simple disease-state rule still achieved more average benefit when available at every opportunity. The next experiment will measure the two contributions separately, using the existing patient world before changing either the learner library or patient behavior.

## What has been built

```mermaid
flowchart LR
    P["Patient observes disease and function"] -->|"Visible history"| T["TreatmentRx estimates action values"]
    T --> G{"Enough evidence to advise?"}
    G -->|"Yes"| C["Clinician receives advice"]
    G -->|"No"| U["Usual care"]
    C -->|"Accept"| A["Treatment order"]
    C -->|"Decline"| U
    U --> A
    A --> X["Patient state changes"]
    X -->|"Next visit"| P
    X -->|"Month 24"| F["Outcome and completed record"]
    F -.->|"Between training rounds"| T
```

| Component | Current capability | Boundary |
|---|---|---|
| [Core framework](../src/treatmentrx/orchestrator/__init__.py) | Six layers cover intake, estimation, decision, safety, communication and feedback. | Rheumatoid arthritis remains a legacy reference. The [breast registry](../src/treatmentrx/diseases.py) refuses clinical use. |
| [Research agent](../breast_patient_agent/agent_loop/treatmentrx_agent.py) | Uses the core decision layer with a four-model combination, uncertainty intervals, minimum support, feasibility checks and a minimum benefit rule. | Its intake, learning, safety rules and feedback are specific to the simulator. |
| [Patient agents](../breast_patient_agent/agent_loop/environment.py) | Persistent individuals with a structured persona, hidden response traits and evolving disease and function. | The current loop assumes complete adherence and accurate visit observations. |
| [Interaction workflow](../breast_patient_agent/agent_loop/workflow.py) | Historical training, development, silent use, a simulated trial and learning across cohorts. | Claude's December experiments primarily evaluated the existing loop. They did not replace the agent or implement patient choice. |
| [Eleven-model research](TERMINAL_LOSS_STACK_RESULTS_20261208.md) | Tests several ways to select and combine treatment learners. | Separate synthetic benchmark. Its outcomes and effect sizes cannot be transferred to the patient loop. |

### What a patient represents

The [original plan](../breast_patient_agent/docs/BREAST_PATIENT_AGENT_SIMULATION_PLAN_20261023.md) follows non-metastatic breast cancer through treatment and recovery. Earlier W and H simulations modeled two decisions around surgery. The main [S1 world](../breast_patient_agent/patient_agents/sequential.py) instead uses abstract standard and intensified actions at months 0, 6, 12 and 18. Its transition probabilities are fictional.

Each patient has age, comorbidity, fitness, activity, social support and reporting style. Hidden tumor sensitivity, toxicity susceptibility and recovery speed affect future states. In S1, sensitivity is independent of persona. Age and comorbidity help predict susceptibility, and fitness and activity help predict recovery. Social support and reporting style have no active role in this loop. The clinician and agent see only the permitted history. The evaluator can calculate the expected value of a policy for each patient class.

At month 24, **B24** equals function on a 0–3 scale divided by three, multiplied by 1 for controlled disease, 0.5 for active disease or 0 for advanced disease. Training observes a noisy measurement. Evaluation uses the underlying expected score. B24 is neither a cure probability nor a validated clinical outcome. S1 omits death, loss to follow-up and much of the burden between visits.

## What the evidence supports

### 1. The agent can reduce downside by speaking selectively

[Study D](../breast_patient_agent/docs/BREAST_PATIENT_AGENT_ABSTENTION_RESULTS_20261208.md) completed 1,160 training cohorts. The table pools the 800 cohorts of 300 or 500 training patients under the main usual-care model. The simulated clinician followed 90% of advice.

| Advice policy | Fitted cohorts below usual care | Population share with material expected loss |
|---|---:|---:|
| Selective | 20/800 (2.5%) | 0.55% |
| Forced | 267/800 (33.4%) | 23.9% |
| Random timing at matched overall frequency | 187/800 (23.4%) | 0.89% |

The first measure counts fitted policies with a lower population mean. The second weights patient classes whose expected B24 falls by at least 0.01 versus usual care. Neither measures observed adverse events. Random silence prevented much of the loss. Choosing when to speak retained more benefit. Forced advice had the higher mean from training size 500 onward. Against stronger usual care, even selective advice underperformed in 5 of 40 cohorts at size 500.

The bootstrap did not establish superiority over the sandwich interval. Testing stopped there, making the later comparison at size 4,000 descriptive. Treat interval choice and uncertainty after selecting model weights as open questions.

### 2. The current world leaves little room for personalization

Usual care scores 0.5990. The rule “intensify exactly when disease is active” scores 0.6366 with perfect execution. The best policy using the same observable history scores 0.6394. The remaining gap is only 0.0028. Removing persona from the information available to the optimized policy costs about 0.0006 in S1. Frequent and accurate state observations may explain much of this small difference. It says little about the value of constitution under incomplete observation.

A post hoc check of existing Study D records applied the simple rule with the same 90% clinician acceptance as the agent. The randomly timed rule used each fit's overall advice rate. Values below are mean gains over current usual care.

| Training size | Simple at every two-option visit | Simple at matched overall rate | Selective learned | Learned minus matched simple |
|---:|---:|---:|---:|---:|
| 300 | 0.03385 | 0.00269 | 0.00261 | −0.00008 |
| 500 | 0.03385 | 0.00464 | 0.00517 | +0.00053 |
| 1,000 | 0.03385 | 0.00778 | 0.00907 | +0.00129 |
| 4,000 | 0.03385 | 0.01935 | 0.02172 | +0.00237 |

To reproduce the calculation, take each stored cohort's `rate` and use the [Study D tree](../breast_patient_agent/agent_loop/abstention.py) with the simple rule in place of the learned leader. Use acceptance times rate for the randomly timed arm and acceptance alone for full frequency. Recompute each history's probability and compare against the same usual-care tree. Local review outputs are in `tmp/review_20261212/` and are excluded from version control.

The last column changes both the action and its timing. It motivates the new design and cannot identify either contribution alone. A restriction on advice frequency needs practical justification before it can define success.

### 3. A better way to fit ensemble weights is promising

In the [December randomized benchmark](TERMINAL_LOSS_STACK_RESULTS_20261208.md), both Stack-11 and LS-11 passed a revised criterion on 1,295 datasets. The earlier four-of-eight result stands. Averaged equally across eight worlds, gains over the cross-validation-selected single learner were 0.0158 and 0.0252 respectively. LS-11 fits weights by minimizing error in treatment contrasts.

A later comparison with a single learner selected by the same loss found an LS-11 gain of 0.0414 in four complementary worlds and −0.0002 in the other four. Confirm this comparison prospectively. It separates the effect of changing the learning objective from the effect of combining learners. The unpenalized combination also deserves a control arm.

### 4. The nonrandomized study reached a stopping rule

All 320 development datasets completed. Applying the [sizing function](../src/treatmentrx/feedback/terminal_confounding.py) to the development and randomized summaries gives **4,762 datasets against a cap of 2,500**. The nonlinear setting accounts for 3,112. In its replicate 6 the selected single learner scored 0.4559 and LS-11 scored 1.4317 on that benchmark's scale. Audit the selection scores, overlap and influence of extreme records. Preserve the record and [original stop rule](TERMINAL_CONFOUNDING_PROTOCOL_20261207.md). Confirmation remains pending.

## Decisions adopted for the next stage

1. **Run the selection and timing experiment first.** Preserve S1 and the four-learner fit. Use fresh training cohorts, a shared feasibility boundary and an unrestricted simple comparator.
2. **Keep clinical scope separate.** Prioritize the planned stage II–III, HR-negative/HER2-positive non-metastatic simulation. The [main protocol](../examples/breast_focus_protocol_v1.json) still names a metastatic candidate with 12 unresolved decisions and three undocumented reviews. Neither pathway has clinical authorization.
3. **Test generalization in steps.** After the first comparison, add LS-11 and matched single-model controls, then test noisy observations and persona ablations. Keep S1 unchanged even if a simple rule wins.
4. **Introduce choice separately.** The [December manuscript](../paper/main.tex) proposes Study F. Begin with binary patient acceptance after the clinician's order. Separate prescribed and received treatment before modeling partial exposure, evolving trust or missed visits.
5. **Audit data in parallel.** Use public study tables for feasibility checks, seek a linked source for longitudinal function and toxicity, and defer image-based decision support. Report data coverage and calibration uncertainty separately from simulation results.

The December results support a methods paper about the value and cost of selective advice. A claim about better personalized breast cancer outcomes needs separate clinical evidence.
