# TreatmentRx agent and patient agents: architecture and workflow

Date: 2026-11-14. Status: design decided and first implementation built (`agent_loop/`); research-only; every world number fictional. Nothing here opens the breast workflow or reaches TreatmentRx serving.

## 1. The question

Thousands of patient agents move through a treatment pathway. At each visit the TreatmentRx agent sees what a care record would show and says what it would do. A clinician decides, the patient responds, and the agent learns from what happened. How should these pieces be connected so that:
- the agent never sees hidden truth;
- every comparison is fair;
- the whole system, not just the model, can be valued;
- the same machinery works for today's fictional worlds and for the calibrated K and C worlds of the evidence plan?

## 2. Actors

| Actor | Knows | Does | Lives in |
| --- | --- | --- | --- |
| **Patient agent** | Its own hidden traits, persona, disease and function state | Responds to the treatment it actually receives; reports an outcome with measurement error | `patient_agents` (environment) |
| **Clinician** | The care record, and the agent's recommendation when assisted | Prescribes; follows or overrides the agent by a declared acceptance model | `agent_loop.clinicians` |
| **TreatmentRx agent** | Only protocol messages: observed records and its own feedback store | Six layers: intake, estimation, decision, safety, rendering, feedback | `agent_loop.treatmentrx_agent` |
| **Evaluator (oracle)** | Everything, including hidden traits and noise-free outcomes | Values policies and the whole system exactly or by paired Monte Carlo | `agent_loop.exact`, `agent_loop.workflow` |

The evaluator is the only component that touches truth, and nothing it computes flows back to the agent.

## 3. Decisions

**D1. One protocol, three packages, one dependency direction.**
- Components exchange four JSON-serializable messages: `Observation`, `Recommendation`, `Order` and `Outcome` (protocol `agent-loop-protocol-v1`, Section 4).
- `patient_agents` keeps its rule: from TreatmentRx it imports only the seeded streams and the standard-library linear algebra.
- `treatmentrx` imports nothing from either sub-project package.
- The new `agent_loop` package is the only place that imports both. Any component can be replaced, for example by a calibrated world or a process across a pipe, without touching the others.

**D2. The TreatmentRx agent's Layer 3 is TreatmentRx's own code.** Breast is registered closed, and the serving layers are built around the RA record and cohort. So the loop does not call `TreatmentRxOrchestrator.run()`, and it registers no disease. Each of the six layers is accounted for:

| Layer | In the loop | Why |
| --- | --- | --- |
| 1 Data | Protocol intake: field allowlist, hidden-field denylist, range checks, history features | TreatmentRx's FHIR adapter reads RA observation codes |
| 2 Estimation | A sequential learner library and a cross-validated weighted combination, each with contrast standard errors | Serving estimators are fitted to the RA cohort. This is the professor's gate object |
| 3 Decision | **`treatmentrx.decision.DecisionLayer.assess_contrasts`**, unchanged: simultaneous candidate set (`simultaneous_alpha`), `ContrastTest.robustly_distinguishable` with the sandwich-inflation guard, the care-goal minimum-benefit bar on the smallest lower bound, OOD and calibration REVIEW | One decision rule for serving and research, as that method's docstring requires. A copy would be the parallel path CLAUDE.md warns against |
| 4 Safety | Declared hard rules for the fictional world. Arms are removed before comparison, and a removed leader is BLOCKED without substitution | TreatmentRx's safety library is RA-specific |
| 5 Agent | A deterministic one-line card per recommendation | No LLM; nothing to paraphrase |
| 6 Feedback | Stores every message; supplies training trajectories with logged propensities; never gates Layer 5 | Same contract as TreatmentRx's Layer 6 |

Promoting any of this into `src/treatmentrx` needs the breast gates (`docs/BREAST_FOCUS_PROTOCOL_20261020.md`) and is out of scope.

**D3. The clinician is explicit, and every order carries its exact propensity.**
- Usual care is a declared, confounded policy of the observed record, with a positivity floor.
- In assisted care, a RECOMMEND is accepted with probability `a` (default 0.9); otherwise the clinician falls back to usual care.
- EQUIPOISE, REVIEW and BLOCKED fall back to usual care, or, in the learning-loop option, EQUIPOISE is randomized 50:50 (exploration only where the agent itself declares equipoise).

Because each `Order` records the probability of the action actually given, every data set the loop produces supports off-policy evaluation. The human-in-the-loop system is also a stochastic policy of the observed history, so it can be valued exactly.

**D4. Common random numbers keyed by patient, visit and event, never by policy.** Persona, traits, initial state, each transition, the clinician's acceptance draw and the outcome noise each come from their own stream (`treatmentrx.simulation.population.streams`). The keys are the same as `sequential.simulate_patient`, so a patient run through the loop and through the engine under the same actions has the same history. Two systems compared on one cohort differ only through what they decided. The same patient's twin under usual care gives an individual counterfactual, and with it a measured harm rate.

**D5. Two valuations that must agree.**
- **Exact:** the world's engine walks the history tree, so any model policy, the clinician, or the assisted system is valued with no Monte Carlo error. This works while the world is enumerable (the W, H and S worlds).
- **Monte Carlo:** thousands of patient agents exchange real protocol messages, batched by visit. Their mean outcome must agree with the exact value within 4 MCSE; that is a guardrail on the plumbing.

For the calibrated K and C worlds, which cannot be enumerated, only the second applies, with a precision budget fixed in advance (evidence plan 3.6).

**D6. The workflow mirrors how a decision-support tool would actually be introduced** (Section 5). Each phase has its own fresh cohort, so nothing is evaluated on the patients it was fitted to.

**D7. Scale.** A cohort is a list of patient agents advanced one visit at a time. Messages are processed in batches per visit, and agent decisions are memoized on the features they depend on. Thousands of agents per phase run in seconds to minutes with the standard library. Exact system valuation visits about 220,000 history nodes in the S world.

**D8. Worlds are pluggable.** The environment interface is `start` / `observations` / `apply(orders)` / `outcomes`, plus an oracle. The S worlds implement it now; the calibrated K and C generator (evidence plan Phase B) will implement the same interface, with its own observation schema declared in the protocol.

**D9. Everything is auditable and deterministic.** Each message carries the protocol and agent versions and the model round, and can be written to a JSONL transcript. There is no wall-clock value anywhere, so the same seeds give the same transcript.

## 4. Protocol v1

| Message | Direction | Fields |
| --- | --- | --- |
| `Observation` | environment → agent, clinician | patient pseudonym, decision index and month, visible persona, observed history (month, disease, function at each visit so far), orders delivered so far |
| `Recommendation` | agent → clinician | status (`recommend`, `equipoise`, `review`, `blocked`), action or none, candidate set, Q-values, the decision contrast (difference, interval, alpha), removed arms with reasons, rationale, card, agent version and model round |
| `Order` | clinician → environment | action, source (`followed`, `usual_care`, `equipoise_randomized`), exact propensity |
| `Outcome` | environment → agent feedback | the B24 value as measured (true value plus noise) |

Intake rejects any field not on the allowlist, and rejects anywhere in a message any key naming a hidden quantity (`traits`, `sensitivity`, `susceptibility`, `recovery`, `truth`, `b24_true`). A test asserts that no observation the environment emits can carry one.

## 5. Workflow

| Phase | Cohort | What happens | Prespecified reading |
| --- | --- | --- | --- |
| **P1 Retrospective** | H, N = 1,000 | Usual care treats everyone; records and outcomes go to the feedback store | Data only |
| **P2 Development** | (H) | The agent fits its library and its weighted combination by cross-validated doubly robust value; calibration and support are checked | **The gate:** exact value of the combination's policy minus the best single learner's. Also each learner, usual care, the simple rule, best same-information and privileged oracle |
| **P3 Silent (shadow)** | S, N = 2,000 | Usual care decides; the agent recommends at every visit but nobody sees it | Status rates; agreement with usual care; agreement of RECOMMENDs with the best same-information action; exact value the system would have had |
| **P4 In-silico trial** | T, N = 2,000 | Patients randomized 1:1 to assisted care or usual care; each assisted patient also gets a CRN twin under usual care | Observed difference in mean B24 with its 95% interval, next to the exact system effect; individual harm rate (true B24 lower than the twin's) |
| **P5 Learning loop** | R1…Rk, N = 1,000 each | Assisted care treats each new cohort; its records (with mixture propensities) join the store; the agent refits | Exact system and model values by round |

Metrics are always split by status, so the agent's value is not credited for decisions the clinician made.

## 6. First run (S1, seed 20261114, one replicate)

Reproduce with `PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.workflow --world S1` (deterministic; about 15 minutes on a loaded machine). The defaults are 1,000 patients in P1, 2,000 each in P3 and P4, and two rounds of 1,000 in P5. Acceptance is 0.9, equipoise falls back to usual care, and the care goal is induction (minimum benefit 0.02). Exact mean B24: best same-information 0.6394, privileged oracle 0.6495, simple rule 0.6345, always standard 0.5706, usual care 0.5990.

| | Trajectories | Weights chosen | Combination, exact | Best single, exact | Gate | Assisted system, exact | System − usual care |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P2, round 0 | 1,000 | persona 1 | 0.5870 | markov 0.6379 | −0.0509 | 0.6070 | +0.0080 |
| P5, round 1 | 6,000 | history ¼, persona ½, tabular ¼ | 0.6347 | markov 0.6367 | −0.0020 | 0.6204 | +0.0214 |
| P5, round 2 | 7,000 | history ¼, persona ¾ | 0.6330 | markov 0.6367 | −0.0037 | 0.6195 | +0.0205 |

Readings:
1. **The machinery works.** Thousands of agents exchanged 83,004 protocol messages. The message-passing system agrees with its exact value (tested at 2,000 patients, within 4 MCSE). The trial's observed effect, +0.026 (95% interval −0.006 to +0.057), contains the exact effect, +0.008.
2. **The gate failed in every round.** The cross-validated weighted combination never beat the best single learner on exact value. At round 0 it chose the persona learner alone. That learner's cross-validated score was 0.682 ± 0.036, above the 0.639 that no same-information policy can exceed, while its exact value was 0.587. With four decisions and propensities down to 0.10, the doubly robust scores are too noisy to choose among 35 weightings; selection then rewards noise. This is the same "score error dominates" finding as TreatmentRx's terminal score audit, now reproduced in the loop. The S world also missed its headroom targets, so the gate had little to find.
3. **TreatmentRx's decision rule contained a bad model.** At round 0 the model, if followed everywhere, was worse than usual care (0.587 vs 0.599). The agent said RECOMMEND for only 0.75 of each patient's four decisions, and 90–92% of those RECOMMENDs were the best same-information action. So the assisted system still beat usual care (+0.008). This is the abstention rule doing its job, measured exactly.
4. **Most of the value is concordance.** Usual care already agreed with 79% of RECOMMENDs. The agent's effect comes from the remaining fifth.
5. **A safety signal to follow up.** In the trial, 4.4% of assisted patients ended with a lower true B24 than their usual-care twin and 3.1% with a higher one, though the mean effect was positive. These are *realized* outcomes: once two twins' actions differ, later draws diverge by chance. The expected individual effect per history, computable exactly, is the measure to report next.
6. **More data, more speech.** By round 2 (7,000 trajectories) the agent recommended at 56% of decisions, up from 20% in the silent phase at round 0, and the system's gain over usual care settled near +0.02.

One seed, one world: these are readings of the loop, not estimates with uncertainty. The next step is replication across seeds.

## 7. What this does not establish

- The S world is fictional and missed its headroom targets (four-decision draft), so a gate result here is a test of the loop, not evidence for the gate.
- A model-policy value is not a system value: the acceptance model and the usual-care policy are declared, not measured.
- The sandwich standard errors treat backward pseudo-outcomes as fixed, so they are too narrow. They are marked so that TreatmentRx's inflation guard applies, and their coverage has not been measured.
- The care-goal thresholds are TreatmentRx's illustrative placeholders.

## 8. Next steps this design enables

- Replicate P2 across cohorts to estimate the gate's distribution.
- Plug in the calibrated K and C generator when Phase B exists.
- Add TreatmentRx's terminal library (Stack-11) as Layer 2 members through an adapter, keeping its numpy extra off the core path.
- Measure interval coverage of the Layer 2 contrasts against the exact truth.
