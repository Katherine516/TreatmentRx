# Four-decision patient-agent world: draft

Date: 2026-10-30. Status: draft for discussion; fictional parameters; nothing frozen.

## Why

In the two-decision worlds even the privileged oracle gains only .044 over the fixed reference, and the headroom worlds H1/H4 missed all four of their targets (plan Section 10). The structural reasons are that escalation matters only for patients with residual disease, function has three levels, and one scan is a weak clue to sensitivity. This draft follows the professor's design instead: visits at 0, 6, 12, 18 and 24 months, a decision at each of the first four, a continuous benefit at 24 months, no death or censoring, and N of about 1,000. Every patient faces every decision.

## Design

**Patients.** The persona layer and latent traits are reused unchanged from the two-decision demo: six persona attributes drawn from the declared dependency graph; tumor sensitivity, toxicity susceptibility and recovery speed drawn from the persona by the same tables. Sensitivity still never depends on the persona.

**State.** Disease status `d` (0 controlled, 1 active; round 3 adds 2, advanced and absorbing) and function `f` on four levels (0-3). Both are observed exactly at each visit; in this draft only the traits are hidden.

**Decision.** At each of the four visits: `standard` or `intensified` systemic therapy for the next six months. Fictional and abstract: no drug, dose or regimen is implied.

**Six-month transition** given the current state, the action and the traits:
- Disease: a controlled tumor becomes active with a relapse probability; an active tumor comes under control with a control probability. Both depend on sensitivity and the action. Intensifying helps low-sensitivity tumors much more.
- Function: declines with a harm probability that depends on susceptibility and the action, plus a fixed extra while disease is active. Otherwise it recovers one level with probability set by recovery speed.

**Endpoint.** `B24 = (f24 / 3) x max(0, 1 - 0.5 d24)`, on 0-1 (advanced disease, added in round 3, scores 0), valued exactly. Sampled patients report it with Gaussian measurement noise (SD .05), so learners see a continuous biomarker as the professor proposed.

**Information.** A same-information policy sees the visible persona and the full observed history: every earlier state and action. Because states are observed exactly, the best same-information policy is solved exactly by backward recursion over the history tree, with one likelihood per hidden class at each node. The privileged oracle also sees the traits; a persona-blind benchmark sees only the observed history.

**Worlds.**
- S0: null. Intensifying changes nothing about disease and adds a small uniform harm, so always-standard is best for everyone.
- S1: all modifiers observed.
- S4: as S1 with fitness hidden.

**Comparators.** All 16 fixed sequences, the always-standard reference, and a simple observed rule: intensify while disease is active unless function fell since the last visit.

## Targets, fixed before any parameter is run

| | Target |
| --- | --- |
| T1 | S1: best same-information beats the simple rule by at least .020 |
| T2 | S1: best same-information beats every fixed sequence by at least .030 |
| T3 | Best same-information value in S1 minus that in S4 at least .010 |
| T4 | S1: best persona-blind policy at least .010 below best same-information |
| G1 | S0: the best same-information policy is always-standard, to rounding |
| G2 | Exact values agree with an independent forward propagation to 1e-12, and sampled cohorts with exact values within 4 MCSE |
| G3 | Feasibility: best same-information policy in under a minute; one policy valued in under two seconds |

At most three tuning rounds, each recorded below with its parameters and results. If T1–T4 are not met after round three, the shortfall is reported and the world is not used for the learner-combination gate.

## Results

Code: `patient_agents/sequential.py`; tests: `tests/test_sequential.py`. Reproduce the round-3 numbers with

```bash
PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.sequential
```

| Round | Change | T1 (≥.020) | T2 (≥.030) | T3 (≥.010) | T4 (≥.010) | Privileged − best |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Initial parameters: intensified harm .45 susceptible / .10 not; recovery .45 fast / .10 slow | .0133 | .0253 | .0002 | .0028 | .0196 |
| 2 | Intensified harm .50 / .30 for everyone (standard .05 / .02); recovery .60 fast / .05 slow | **.0262** | .0137 | .0007 | .0014 | .0048 |
| 3 | Round 2 plus progression of active disease to an absorbing advanced state: low sensitivity .25 standard / .08 intensified, high .08 / .03 | .0049 | **.0645** | .0003 | .0006 | .0101 |

**T1–T4 were not met together in any round, and T3 and T4 were never met.** The code stays at round 3. By the rule above, this world is not used for the learner-combination gate.

Guardrails all passed in every round:
- G1: in S0 the best policy is always-standard exactly.
- G2: exact values agree with the forward propagation to about 1e-14; sampled cohorts lie within 2 MCSE (z .28 and 1.94 at n = 4,000).
- G3: on an unloaded machine, about 9 s for the best policy and under 1 s to value one policy.

The engine works; the headroom does not.

## What the rounds show

1. **The persona is nearly redundant once the history is observed.** Personas predict only susceptibility and recovery; by design they never predict sensitivity. With function observed exactly every six months, the history reveals susceptibility and recovery within a visit or two. In all three rounds the persona-blind policy came within .003 of the best. T3 and T4 can never exceed the privileged gap, and the persona's share of that gap was small.
2. **T1 and T2 trade against each other, as in H1/H4.** When intensifying pays for most patients, the simple rule captures it (round 3). When it harms most, always-standard captures it (round 2). Headroom above both needs balanced heterogeneity, roughly half helped and half harmed, that the current observation does not show.
3. **Reversible damage lets the best policy wait.** Without progression, intensifying late was enough, so the privileged gap fell to .005 (round 2). Making disease progression irreversible restored the gap (round 3), but most of it is sensitivity, which the persona cannot predict.

## Options for discussion, not further tuning

- **Slower revelation.** Observe function with error or delay, as W2 does for scans and symptoms. The history would then reveal traits slowly, and the persona would matter for longer. This stays within the design rules.
- **A declared persona-to-tumor link.** For example, age band shifts the probability of a low-sensitivity tumor. This breaks the current rule that lifestyle never reaches the tumor. It is a modeling and clinical decision, not a tuning step.
- **Retarget the gate.** The professor's gate is that the combination beats every single learner. That needs headroom above the best single learner, not necessarily persona headroom. Round 2 met T1 (.026 above the simple rule). Choosing T1 alone, or round 2, now would be a post hoc change of target. It must be decided and labeled as such before any learner is run.
