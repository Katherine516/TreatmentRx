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
    BREAST_PATIENT_AGENT_FOUR_DECISION_DRAFT_20261030.md  draft four-decision world and its headroom rounds
    BREAST_PATIENT_AGENT_EVIDENCE_AND_DATA_PLAN_20261112.md  real-data references and the plan for calibrated agents
    BREAST_PATIENT_AGENT_EVIDENCE_MATRIX_20261113.md        Phase A evidence matrix (generated; do not edit)
    BREAST_PATIENT_AGENT_INTERACTION_ARCHITECTURE_20261114.md  how the TreatmentRx agent and patient agents interact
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
    sequential.py  draft four-decision world (visits 0/6/12/18, continuous B24)
    evidence/      Tier 1 public downloads, aggregate tables and the evidence matrix
  agent_loop/      the closed loop: protocol, environment, clinicians, research agent, workflow
    protocol.py           Observation, Recommendation, Order, Outcome; intake checks
    environment.py        a cohort of patient agents with common random numbers; the oracle
    rules.py              declared hard rules shared by usual care and the agent's Layer 4
    clinicians.py         usual care and assisted care, with exact propensities
    learners.py           Layer 2: learner library and cross-validated weighted combination
    treatmentrx_agent.py  six-layer research agent; Layer 3 is TreatmentRx's DecisionLayer
    exact.py              exact values of model policies, usual care and the assisted system
    workflow.py           phases P1-P5 and the command-line study
    replication.py        the development phase over many cohorts: the gate's distribution
    coverage.py           are the contrast intervals honest, and what does the interval do to patients
    abstention.py         Study D: does the agent know when to stay silent (frozen 2026-12-08)
  data/
    2026-11-13/    manifest.json (tracked), raw/ (git-ignored), derived/ aggregate tables (tracked)
  tests/
    test_patient_agents.py
    test_learning.py
    test_sequential.py
    test_evidence.py
    test_agent_loop.py
    test_abstention.py
```

`patient_agents` imports from TreatmentRx only its seeded random streams
(`treatmentrx.simulation.population.streams`) and its standard-library linear algebra
(`treatmentrx.estimation.linalg`). `agent_loop` is the one package that imports both
`patient_agents` and TreatmentRx's decision layer. TreatmentRx imports nothing from either,
and `tests/test_agent_loop.py` enforces all three rules. Python 3.9 standard library only.

## The loop: TreatmentRx agent and patient agents

```bash
PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.workflow --world S1
```

Thousands of patient agents exchange four protocol messages with the TreatmentRx research
agent and a clinician: observation, recommendation, order, outcome. The workflow runs five
phases on fresh cohorts: retrospective data under usual care, development, silent deployment,
a randomized in-silico trial with a usual-care twin for every patient, and learning rounds.
The agent's Layer 3 is TreatmentRx's own `DecisionLayer.assess_contrasts`, so its candidate
set, abstention and minimum-benefit rule are the serving rule. Nothing is registered as a
disease, and the breast workflow stays closed. Options: `--history`, `--shadow`, `--trial`,
`--rounds`, `--round-size`, `--acceptance`, `--equipoise usual|randomize`, `--care-goal`,
`--json PATH`, `--transcript DIR` (one JSONL transcript per cohort). Design:
`docs/BREAST_PATIENT_AGENT_INTERACTION_ARCHITECTURE_20261114.md`.

```bash
PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.replication --replicates 20 --sizes 1000 4000 --jobs 8
```

Repeats the development phase on independent cohorts and values everything exactly: the
gate, the cross-validation's optimism, the assisted system against usual care, and the
expected effect of the system for every patient class (the share expected to be harmed,
with chance removed).

```bash
PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.coverage --sizes 300 500 1000 4000 --replicates 20 --jobs 8
```

Measures the coverage of the agent's contrast intervals (`TreatmentRxResearchAgent(interval=...)`:
the sandwich, TreatmentRx's m-out-of-n bootstrap, or the ordinary bootstrap) against the exact Q*
and against the learners' own large-sample limit, and values the assisted system with each
interval. The full run takes about 94 minutes with 8 jobs. Its result, which kept the sandwich as
the default, is in Section 7a of the design doc. For each interval it also walks the system's tree and asks,
where the agent recommends: does the interval cover the limit, and is a wrong recommendation
the interval's failure or the learners' bias?

```bash
PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.coverage --seed 20261115 --sizes 300 500 1000 4000 --replicates 20 --jobs 8 --intervals sandwich sandwich_hc3 bootstrap_ordinary envelope
```

This is the fresh-seed test prespecified in Section 7b. It compares the sandwich with an HC3
sandwich, the ordinary bootstrap, and their envelope, which recommends only where both would.
Under the prespecified rule, the ordinary bootstrap became the agent's default (about 7.5 hours
with 8 jobs on a loaded machine). `workflow --interval sandwich` reproduces Section 6, and
`replication` pins the sandwich, which Section 7 was recorded with.

## Run

From the repository root:

```bash
PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.demo --world W1
```

Options: `--world W0|W1|W2|W3|W4|H1|H4`, `--patients N`, `--seed N`, `--stories N`,
`--json PATH`, and `--ledger` to print every fictional parameter. A run takes
about 10 seconds.

```bash
PYTHONPATH=src:breast_patient_agent python3 -m unittest discover -s breast_patient_agent/tests
```

These 92 tests are separate from the main TreatmentRx suite. They check that the
exact values agree with an independent forward calculation, sampled patients
agree with the exact values, each persona attribute does only what its role
declares, policies never see hidden truth, training records hold only observed
fields with the clinician's true propensities, and a logging clinician's exact
value matches its samples. The evidence tests check the survival and registry
parsers on hand-computed cases, that the tracked tables rebuild byte for byte from
the raw downloads (skipped when the raw files are absent), and that the matrix
document is current. The loop tests check that no message can carry hidden truth, that
patients draw the same histories as the engine's sampler, that orders carry exact
propensities, that the agent's Layer 3 is TreatmentRx's `DecisionLayer`, that the
message-passing system matches its exact value, that the agent never recommends
intensifying in the null world, and that the import boundaries hold.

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

H1 and H4 are headroom worlds: W1 plus two declared escalation mechanisms (help
for poor preoperative responders, lasting harm for susceptible or slow-recovering
patients), with fitness hidden in H4. They were tuned against four exact targets
fixed in advance, missed all four after the permitted three rounds, and are
therefore not used for the learner-combination gate; see the plan's Section 10.

## Draft four-decision world

```bash
PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.sequential
```

The professor's design on the same patients: decisions at months 0, 6, 12 and
18, a continuous benefit B24 at 24 months, no death or censoring. The best
same-information policy is solved exactly over the history tree. Its engine
passes every check, but the headroom targets were not met together in any of
three rounds; see `docs/BREAST_PATIENT_AGENT_FOUR_DECISION_DRAFT_20261030.md`.

## Real-data evidence (Tier 1)

```bash
PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.evidence.fetch           # download once
PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.evidence.fetch --verify  # offline hash check
PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.evidence.derive          # aggregate tables
PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.evidence.matrix          # regenerate the matrix
```

The 2026-11-13 snapshot holds METABRIC clinical files from the cBioPortal datahub
and the posted ClinicalTrials.gov results of KATHERINE (NCT01772472) and EA1131
(NCT02445391), about 1.2 MB in all. Raw files, including METABRIC's patient-level
records, stay local; only the manifest, the aggregate tables and the matrix are
tracked. Nothing from them is yet a simulator parameter. See Section 3.10 of the
evidence plan.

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
