# Professor email: three decisions (unsent draft)

**Unsent draft, written 2026-11-13 for the user to review and send.** No recipient
or sending account was selected. It supersedes the unsent note of 2026-10-22
(`PROFESSOR_NOTE_STACK_RESULTS_20261022.md`). Sources:
`artifacts/terminal-stack-learning-v1/summary.json`,
[Stack-11 results](TERMINAL_STACK_LEARNING_RESULTS_20261023.md),
[score audit](TERMINAL_SCORE_AUDIT_RESULTS_20261023.md),
[sharing clarification](SHARING_TARGET_CLARIFICATION_20261023.md),
[four-decision patient-agent draft](../breast_patient_agent/docs/BREAST_PATIENT_AGENT_FOUR_DECISION_DRAFT_20261030.md),
[evidence and data plan](../breast_patient_agent/docs/BREAST_PATIENT_AGENT_EVIDENCE_AND_DATA_PLAN_20261112.md),
[breast data catalog](BREAST_LONGITUDINAL_DATA_CATALOG_20261020.md).

The table in Decision 1 is a reanalysis of the completed study against a
comparator chosen after its results were seen. It is descriptive, which is why
the email proposes a fresh prespecified run.

---

Subject: TreatmentRx: three decisions needed (ensemble gate, simulation scope, real data)

Dear Professor [Last Name],

I would like your decision on three questions before I go further. Everything
below is fictional simulation, in synthetic benefit units at 24 months; nothing
is a clinical claim.

**Where things stand**

- The learned-weight ensemble (stacking eleven learners' estimated treatment
  effects, with weights learned by cross-validation from N = 1,000) was tested on
  1,680 simulated datasets, 210 in each of eight worlds. Against the best single
  learner in each world, identified after the run, it was better in the four
  worlds where the learners are complementary (+0.004 to +0.029) and 0.009-0.016
  short in the other four. The gate as written failed.
- A follow-up diagnosis found that the cross-validation scores used to choose the
  weights overstated the ensemble's gain by 0.01-0.10, while scoring the same
  policies on independent patients was accurate to within 0.003-0.007. Most of
  the gap between what stacking could achieve and what it learned comes from that
  noisy score; refitting the learners contributes little.
- The fictional breast patient-agent simulation runs (personas, two- and
  four-decision versions, exact policy values). In three tuning rounds the
  four-decision version did not produce the headroom the gate needs: once a
  patient's history is observed, the persona adds almost nothing.
- No real breast data has been requested yet, and no oncologist is involved.

**Decision 1: what the gate compares against**

When one learner in the library is exactly right for a world, a combination can
at best tie with it, and any choice made from data, including picking a single
learner by cross-validation, pays a small selection cost. So "beat the best
learner in every world" cannot be met in those worlds. Against the comparator a
practitioner would actually use, one learner chosen by cross-validation, the
completed study gives:

| World | Ensemble minus CV-chosen learner (MCSE) |
| --- | ---: |
| Complementary | +0.053 (0.003) |
| Region specialists | +0.040 (0.003) |
| Stage specialists | +0.021 (0.003) |
| Nonlinear | +0.010 (0.002) |
| Shared | +0.002 (0.001) |
| Near ties | +0.001 (0.0004) |
| Stage-varying | -0.0001 (0.001) |
| Delayed | -0.005 (0.001) |

I propose this gate: the ensemble is (i) never worse than the cross-validated
single learner by more than 0.01 in any world, and (ii) better in the worlds
where learners are complementary. The comparison with the hindsight-best learner
stays as a descriptive summary. Because I am proposing this framing after seeing
the results, it would be tested in one fresh, prespecified run with new seeds.
Do you agree with this gate and with the 0.01 margin? (The diagnosis also
suggests a less noisy way to learn the weights, fitting them to a smooth error
criterion instead of picking the best of 854 fixed weight vectors; I would test
that only after the gate is settled.)

**Decision 2: how realistic the patient simulation should be**

You advised keeping the simulation simple. A new plan proposes calibrating the
patient agents to published breast cancer evidence in two settings: HR-negative,
HER2-positive disease anchored to the KATHERINE trial, and triple-negative
disease anchored to CREATE-X, with both trials replicated inside the simulation.
That is several months of work and needs a breast oncologist. Calibration also
cannot settle the gate question on its own: published data fix average effects,
not which patients benefit, so the headroom would still rest on declared
assumptions.

The options are: (a) keep the method work on the existing simple benchmark and
keep the patient agents as a small fictional demonstration; (b) begin the
calibrated build with its first bounded step, an evidence table reviewed by an
oncologist; or (c) build it fully now. I recommend (a) for now, moving to (b)
once an oncologist is involved. Which do you prefer?

**Decision 3: the first step toward real data**

The method has not yet touched real treatment records. The strongest leads are
MSK-CHORD (public on cBioPortal; 5,368 breast patients in the original report)
and AACR GENIE BPC breast (1,130 patients with regimen start and stop dates but
no doses; it needs a Synapse account and acceptance of its terms). METABRIC is
public, but it records treatment only as received or not. I propose to use the
public data dictionaries to count how many patients have a usable sequence of
treatment decisions in one clearly defined setting, and, in parallel, to find a
breast oncologist to review the clinical question. Could you suggest an
oncologist or collaborator, and do you agree with starting from these public
sources?

**One item on hold.** A separate stage-sharing study is frozen but not launched.
A review found that its simulator shares the immediate treatment effect across
stages rather than the quantity the learners actually fit, and that its penalty
weakens as N grows. I will not run it unless you would like it as a secondary
study.

The protocols and results are in the project repository, and I can send any of
them.

Best regards,
[Your name]
