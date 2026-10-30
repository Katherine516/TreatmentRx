# Breast patient-agent simulation

A sub-project of TreatmentRx: a **fictional** population of breast cancer patient
agents who differ in constitution and lifestyle, follow a multi-stage treatment
pathway, and either recover by 24 months or do not. It is a methods demo at the
plan's working defaults. Nothing here is clinical evidence, every parameter is
fictional, and nothing is registered as a disease workflow or reachable from
TreatmentRx serving.

## Contents

```text
breast_patient_agent/
  README.md
  docs/
    BREAST_PATIENT_AGENT_SIMULATION_PLAN_20261023.md      the plan, with the 2026-10-30 review
    BREAST_PATIENT_AGENT_PROFESSOR_CHECKLIST_20261026.md  decisions for the professor
  patient_agents/
    persona.py     persona attributes and their dependency graph
    world.py       worlds W0-W4, latent traits, transitions, observations, parameter ledger
    engine.py      exact policy values, best same-information policy, patient rollouts
    policies.py    comparator policies
    exports.py     what care records see versus the hidden truth
    narratives.py  deterministic patient stories
    demo.py        the runnable demo
    datasets.py    clinician (logging) policies and the observed records they produce
    learners.py    regularized backward Q-learning from those records
    learning.py    learning study: learned policies valued exactly against the benchmark
  tests/
    test_patient_agents.py
    test_learning.py
```

The package imports only the seeded random streams from TreatmentRx
(`treatmentrx.simulation.population.streams`); TreatmentRx imports nothing from it.
Python 3.9 standard library only.

## Run

From the repository root:

```bash
PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.demo --world W1
```

Options: `--world W0|W1|W2|W3|W4`, `--patients N`, `--seed N`, `--stories N`,
`--json PATH`, and `--ledger` to print every fictional parameter. A run takes
about 10 seconds.

```bash
PYTHONPATH=src:breast_patient_agent python3 -m unittest discover -s breast_patient_agent/tests
```

These 25 tests are separate from the main TreatmentRx suite. They check that the
exact values agree with an independent forward calculation, sampled patients
agree with the exact values, each persona attribute does only what its role
declares, policies never see hidden truth, training records hold only observed
fields with the clinician's true propensities, and a logging clinician's exact
value matches its samples.

## Learning from data

```bash
PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.learning --replicates 20 --jobs 8
```

Two fictional clinicians generate training records: one randomizes 50:50 at
each decision, the other follows a confounded standard of care using only what
it records, with every action kept at 10% or more. A ridge-penalized backward
Q-learner (penalty chosen by 5-fold CV, never by the benchmark) is fitted to each
training cohort, and the resulting policy is valued exactly, so regret against
the best same-information policy carries no evaluation noise. Options:
`--worlds`, `--clinicians`, `--replicates`, `--patients`, `--jobs`, `--json PATH`.

## What the demo shows

- Each patient has a persona (age band, comorbidity, fitness, activity habit,
  support, symptom-reporting style) that shapes toxicity susceptibility and
  recovery speed. Tumor sensitivity never depends on lifestyle.
- Two decisions: keep or lower treatment intensity after the first phase, then
  standard or escalated adjuvant treatment after surgery, informed by residual
  disease.
- The outcome is R24 (function at 24 months if disease-free, else 0) and whether
  each patient recovered.
- Six policies valued exactly: fixed reference, always lower, always escalate, a
  simple rule, the best policy with the same information, and a privileged
  oracle that sees hidden traits.

Status, open decisions and what is not yet built are in the plan's Section 10.
