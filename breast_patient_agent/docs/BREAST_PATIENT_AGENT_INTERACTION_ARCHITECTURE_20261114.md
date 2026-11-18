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

Reproduce with `PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.workflow --world S1 --interval sandwich` (deterministic; about 15 minutes on a loaded machine). This run used the sandwich interval, the default until Section 7b. The defaults are 1,000 patients in P1, 2,000 each in P3 and P4, and two rounds of 1,000 in P5. Acceptance is 0.9, equipoise falls back to usual care, and the care goal is induction (minimum benefit 0.02). Exact mean B24: best same-information 0.6394, privileged oracle 0.6495, simple rule 0.6345, always standard 0.5706, usual care 0.5990.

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

## 7. Replication of the development phase (prespecified 2026-11-14, before running)

`agent_loop/replication.py`: 20 independent retrospective cohorts at each of N = 1,000 and 4,000, in world S1, under usual care. Each cohort is fitted and valued exactly, so the spread is the sampling distribution of the whole pipeline. The care goal is induction and acceptance is 0.9, as in the first run.

Measured per cohort:
- the gate (combination minus best single learner, exact);
- the cross-validation's optimism (its score for the chosen weights minus their exact value);
- whether it chose a single learner;
- the assisted system minus usual care;
- per patient class, the expected effect of the system over usual care, with chance removed. Reported as the share expected to be harmed at all, the share harmed by at least 0.01 (declared materiality), and the worst class;
- RECOMMENDs per patient and their agreement with the best same-information action.

Expectations written before running:
- The gate will rarely pass at either size. S1 missed its headroom targets, and doubly robust scores over four decisions are noisy.
- Optimism will be positive and shrink with N.
- The assisted system will not fall below usual care in more than 2 of 20 cohorts at either size, because the decision rule abstains where the model is unsure.

A system below usual care in more than 2 of 20 cohorts would be a finding against the decision rule's protection, and would be reported as such.

**Results (2026-11-14).** All three expectations held.

| | N = 1,000 | N = 4,000 |
| --- | --- | --- |
| Gate: combination − best single (mean, SE; range) | −0.0142 (0.0047; −0.0790 to +0.0019) | −0.0017 (0.0007; −0.0116 to +0.0007) |
| Gate passes | 3/20 | 3/20 |
| Cross-validation chose a single learner | 6/20 | 6/20 |
| CV optimism (chosen weights' CV score − exact value) | +0.031 (0.008) | +0.010 (0.002) |
| Assisted system − usual care | +0.0074 (0.0009) | +0.0209 (0.0009) |
| Cohorts with the system below usual care | 0/20 | 0/20 |
| Share of patients expected to be harmed / by ≥ 0.01 | 2.4% / 0.06% | 0.2% / 0% |
| Share expected to be helped by ≥ 0.01 | 28% | 91% |
| RECOMMENDs per patient (of 4); share that are the best same-information action | 0.75; 98.6% | 2.22; 99.2% |
| Calibrated | 19/20 | 20/20 |

Readings:
1. **The gate fails in this world.** The weighted combination beats the best single learner in 3 of 20 cohorts at either size, and then by at most 0.002. On average it loses: 0.014 at N = 1,000 and 0.002 at N = 4,000. The best single learner is usually the simplest (markov in 15 and 12 cohorts). Cross-validation over-reads its own scores, by 0.031 and then 0.010. This is the noise TreatmentRx's score audit found, now in the four-decision loop. Together with S1's missed headroom targets, it says this world cannot test the professor's gate. A world with real headroom, and a scoring rule less noisy than four-stage doubly robust values, are both needed.
2. **At these sizes the decision rule protects patients.** The system never falls below usual care, and almost no patient class is expected to be harmed at all. The first run's "4.4% of assisted patients harmed" was realized outcomes: chance after the twins' treatments diverged, not harm by design.
3. **The system's gain grows with data.** It goes from +0.007 to +0.021, because the agent can speak more (0.75 to 2.2 RECOMMENDs per patient) without losing precision (about 99%). By N = 4,000 the gain is about 52% of the headroom above usual care: best same-information minus usual care is 0.040.
4. **Who gains most:** susceptible patients (+0.027 at N = 4,000) and those with sensitive tumors (+0.025). That is consistent with the agent mostly removing usual care's harmful intensification. The smallest gains are in low-sensitivity, low-susceptibility, fast-recovering patients, for whom usual care is already close to right.

**Post hoc, not prespecified: small cohorts.** A 300-patient check run while writing these results found the system *below* usual care: 0.5949 vs 0.5990. In that cohort 53% of patient classes were expected to be harmed (22% by ≥ 0.01), and only 53% of RECOMMENDs were the best action. The likely mechanism is the one Section 8 names: the sandwich intervals treat the backward pseudo-outcomes as fixed, so at small N they are too narrow for TreatmentRx's 1.25× inflation guard to cover. A 20-cohort replication at N = 300 and 500 followed:

| | N = 300 | N = 500 |
| --- | --- | --- |
| Gate (mean); passes | −0.0173; 0/20 | −0.0171; 1/20 |
| CV optimism | +0.085 (range up to +0.510) | +0.053 (up to +0.233) |
| Assisted system − usual care (mean) | +0.0025 | +0.0044 |
| Cohorts below usual care | 1/20 (−0.0004) | 1/20 (−0.0014) |
| RECOMMENDs per patient; share that are the best action | 0.32; 93.8% (worst cohort 31.9%) | 0.55; 97.9% (worst cohort 76.4%) |
| Share expected harmed by ≥ 0.01 (mean; worst cohort) | 0.2%; 4.0% | 1.6%; 32.9% |
| Calibrated | 15/20 | 20/20 |

Counting the first 300-patient check, 3 of 41 small cohorts gave a system below usual care. At every size from 300 to 4,000 the mean effect is positive and within the prespecified limit. The failures are small on average, but not for every patient: in the worst cohort at N = 500, a third of patient classes are expected to lose at least 0.01. In each failing cohort, the agent recommended with confidence the data did not support. So the protection is only as good as the interval, and the sandwich interval is known to be too narrow. The fix to test is a more honest interval (bootstrap over patients, or inflation set by measured coverage), judged against the same exact class-level harm. The decision rule itself should not be loosened. (Section 7a tested this. On average the guarded sandwich is not too narrow; the failures follow coverage collapsing at a single stage.)

## 7a. Is the interval honest? (prespecified 2026-11-14, before running)

`agent_loop/coverage.py`: 20 cohorts at each of N = 300, 500, 1,000 and 4,000 in S1, under usual care. Each cohort is fitted once. Three copies of the agent then differ only in Layer 2's contrast interval:
- the **sandwich** (today's default), which Layer 3's robust-separation check widens 1.25×;
- TreatmentRx's **m-out-of-n bootstrap** over whole trajectories (100 draws; m set by TreatmentRx's non-regularity rule), read by Layer 3 as already honest;
- the same bootstrap with **m = n** (ordinary).

Coverage of the 95% interval is measured at the decision points of 300 fresh usual-care patients per cohort, against two targets:
- **Q\***, the exact contrast if care continues optimally;
- **the limit**, the same learners with the same weights fitted on 20,000 patients.

A miss against the limit is width alone; a miss against Q* also includes the learners' bias, which no interval can remove. Each agent's assisted system is then valued exactly, per patient class.

**Choice rule, fixed now.** A bootstrap replaces the sandwich as the agent's default if, at every N:
1. its coverage of the limit is at least 0.90;
2. its system falls below usual care in no more cohorts than the sandwich's; and
3. its mean share of patients harmed by at least 0.01 is no larger than the sandwich's.

If both bootstraps qualify, the one with coverage closer to 0.95 wins. Otherwise the sandwich stays, and the shortfall is reported. Coverage of Q* is reported but does not decide.

**Results (2026-11-14; seed 20261114, 80 cohorts, 100 draws each, no failed draws; about 94 minutes with 8 jobs).** Neither bootstrap qualifies, so **the sandwich stays the default**. "With guard" is the sandwich after Layer 3's 1.25× widening, which is what the agent's sandwich decisions actually use. All figures are means over 20 cohorts.

| | N = 300 | N = 500 | N = 1,000 | N = 4,000 |
| --- | --- | --- | --- | --- |
| m-out-of-n resample size m; non-regularity | 76; 0.77 | 104; 0.79 | 384; 0.49 | 2,574; 0.17 |
| **Covers the limit:** sandwich / with guard | 90.0% / 95.5% | 92.0% / 96.1% | 92.3% / 97.0% | 94.6% / 98.8% |
| m-out-of-n / ordinary bootstrap | 82.0% / 92.8% | 85.9% / 93.1% | 86.9% / 92.6% | 92.4% / 91.8% |
| Lowest cohort, sandwich with guard | 69.9% | 84.8% | 82.0% | 88.7% |
| **Covers Q\*:** sandwich / with guard | 85.4% / 92.9% | 85.8% / 92.6% | 83.8% / 91.4% | 69.1% / 79.9% |
| m-out-of-n / ordinary bootstrap | 77.7% / 89.9% | 80.3% / 87.6% | 79.1% / 83.2% | 65.8% / 66.1% |
| Width: sandwich / m-out-of-n / ordinary | 0.201 / 0.179 / 0.221 | 0.160 / 0.145 / 0.169 | 0.121 / 0.109 / 0.117 | 0.067 / 0.062 / 0.063 |
| **System − usual care:** sandwich / m-out-of-n / ordinary | +0.0018 / +0.0033 / +0.0023 | +0.0043 / +0.0060 / +0.0040 | +0.0101 / +0.0128 / +0.0108 | +0.0217 / +0.0234 / +0.0224 |
| Cohorts below usual care | 1 / 2 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Mean share harmed by ≥ 0.01 | 2.06% / 2.41% / 0.17% | 0% / 0.60% / 0.11% | 0% / 0.01% / 0% | 0 / 0 / 0 |
| Worst cohort, share harmed by ≥ 0.01 | 35.9% / 35.9% / 3.1% | 0% / 12.0% / 2.2% | 0% / 0.2% / 0% | 0 / 0 / 0 |
| RECOMMENDs per patient | 0.26 / 0.44 / 0.22 | 0.46 / 0.64 / 0.39 | 1.04 / 1.30 / 1.07 | 2.36 / 2.45 / 2.35 |
| Share of RECOMMENDs that are the best action | 97.1% / 92.7% / 98.4% | 99.5% / 95.5% / 98.4% | 99.1% / 99.0% / 98.9% | 99.3% / 99.2% / 99.2% |

The rule, criterion by criterion:
- **m-out-of-n bootstrap:** it fails criterion 1 at N = 300, 500 and 1,000 (82.0%, 85.9% and 86.9%). It fails criterion 2 at N = 300 (2 cohorts against the sandwich's 1). It fails criterion 3 at N = 300, 500 and 1,000.
- **Ordinary bootstrap:** it meets criterion 1 at every N (91.8% to 93.1%) and criterion 2 at every N (no cohort below usual care). It fails criterion 3 at N = 500: 0.11% against the sandwich's 0%. The difference is one cohort, where 2.2% of patients are expected to lose at least 0.01 and the sandwich harms none.

Readings:
1. **On average, the sandwich as Layer 3 uses it is not too narrow.** With the guard it covers the learners' limit at 95.5% to 98.8%; without it, at 90% to 95%. Section 7 guessed the small-cohort failures came from intervals too narrow for the guard. On average, that guess is not supported.
2. **Harm is local, not average.** The worst cohort (N = 300, system below usual care, 35.9% of patients materially harmed) has 96.5% overall coverage with the guard. But at stage 1 the raw sandwich covers only 37%, and the combination there is the tabular learner alone. In the same cohort the ordinary bootstrap covers 95% and harms no one. Conversely, the cohort with the lowest overall coverage (69.9%) harmed no one, because its agent recommended nothing. What predicts harm is coverage where the agent speaks, not the average. Why the tabular sandwich collapses at one stage, for example small per-arm cell counts, is a hypothesis this study did not test.
3. **Every interval misses Q\* more as N grows.** Coverage of the limit rises with N, but coverage of Q* falls: with the guard, from 92.9% to 79.9%. The gap is the learners' bias, which stays as width shrinks, so no interval can remove it. At N = 4,000 the learners, not the interval, set the limit. Yet 99% of RECOMMENDs are still the best action, so the bias mostly changes magnitudes, not which arm is better.
4. **TreatmentRx's m-out-of-n bootstrap is not honest in this loop.** Non-regularity is high (77% to 79% of patients ambiguous at N ≤ 500), so m is only 76 to 104. Its intervals are narrower than the sandwich's (0.89× to 0.92×), and Layer 3 reads them as exact, so no guard applies. The result is more RECOMMENDs, lower precision (92.7% at N = 300) and more harm. It should not be used here.
5. **The ordinary bootstrap is the close call, and the rule as written decides it.** At N = 300 it removes the failure: mean harm falls from 2.06% to 0.17%, the worst cohort from 35.9% to 3.1%, and cohorts below usual care from 1 to 0. The costs are slightly fewer RECOMMENDs and one small harm at N = 500. Criterion 3 compares means without a tolerance, so that one cohort decided the outcome. The rule was fixed before running and is applied as written. Revisiting it honestly means a new prespecified test on fresh seeds, with any tolerance declared before running.

All three bootstraps hold the combination weights and ridge penalties at the full-sample fit, so none of them carries the uncertainty of choosing the weights.

## 7b. Where the agent speaks (diagnosis 2026-11-14, then a test prespecified before running)

**Diagnosis.** This uses the same 60 cohorts as Section 7a (N = 300, 500 and 1,000; seed 20261114) and the sandwich agent. The system's history tree is walked exactly. At every point where the agent RECOMMENDs, weighted by how often the assisted system reaches it, three questions are asked:
- Does the guarded interval cover the learners' limit?
- Is the recommendation materially wrong against Q* (by at least 0.01)?
- If it is wrong, does the limit have the right sign (the interval's failure) or the wrong sign (the learners' bias)?

| | N = 300 | N = 500 | N = 1,000 |
| --- | --- | --- | --- |
| Guarded coverage of the limit where the agent RECOMMENDs | **80.3%** | 96.0% | 94.6% |
| The same over all usual-care decision points (Section 7a) | 95.5% | 96.1% | 97.0% |
| Materially wrong RECOMMENDs | 3.68% | 0.11% | 0.60% |
| Share of those where the limit had the right sign (interval failure) | **96%** | 8% | 29% |

Readings:
1. **At N = 300, harm is selection on a too-narrow interval.** The agent speaks where the estimate looks far from zero relative to its standard error, which is also where the error is most likely large. So coverage where it speaks (80%) is well below the average (96%). In 96% of the wrong recommendations the limit was right and the interval failed to show it.
2. **At N = 300 the failures are single-learner fits.**
   - Tabular alone (2 cohorts): 63% coverage, 10.2% of RECOMMENDs materially wrong.
   - Persona alone (1 cohort): 64% coverage, 8.5% wrong.
   - The 15 mixed cohorts: 89% coverage, 0.03% wrong.

   A mixture is protected because its standard error is the weighted sum of its members', which is conservative. A vertex of the weight grid has no such protection.
3. **Cell size is not the driver.** The wrong recommendations sit in cells with 10 to 19 patients per arm, not in the smallest cells. A minimum-support rule would have to be far stricter than today's 10 records to catch them.
4. **From N = 500, the remaining wrong recommendations are mostly bias** (92% and 71%), which no interval can remove.

The two worst nodes were refitted on 100 fresh 300-patient cohorts with the cohort's own penalties held fixed:

| Worst node | Mean sandwich SE ÷ oracle SD | Corrected SE ÷ oracle SD | This cohort's error |
| --- | --- | --- | --- |
| persona, stage 2 | 0.83 (covers 89%) | HC3 (leverage-corrected): 0.99 (93%) | 2.2 oracle SD; 3.1 of its own SE |
| tabular, stage 1 | 0.73 (covers 81%) | arm-pooled cell variance: 0.68 (79%) | 2.8 oracle SD; 4.4 of its own SE |

At both nodes the sandwich is systematically too small, not just unlucky. With an SE that was right on average, neither interval would have excluded zero.
- In the tabular cell, none of the 12 standard-arm patients happened to progress to advanced disease. The arm's mean came out 0.21 too high and its SD 0.09 instead of 0.29, together.
- Recomputing that cell's pseudo-outcomes from the 20,000-patient stage-2 fit barely moves its means (0.753 to 0.759).
- What the tabular SE misses on average is the variability of the later-stage fits and of its own shrinkage. HC3 does not address that, and pooling the arms does not either.

**Test, prespecified now.** It reruns `agent_loop.coverage` on fresh cohorts with **seed 20261115**: 20 cohorts at each of N = 300, 500, 1,000 and 4,000, in world S1, otherwise as in Section 7a. Each cohort is fitted once. Four intervals are compared:
- **sandwich**: today's default and the control.
- **sandwich_hc3**: every ridge stage, including the tabular learner's markov base, uses the HC3 sandwich. Point estimates are unchanged, and Layer 3's guard still applies. It targets ridge vertices, not tabular ones.
- **bootstrap_ordinary**: as in Section 7a, with 100 draws.
- **envelope**: the union of the guarded sandwich interval and the ordinary bootstrap interval, passed to Layer 3 as already conservative. By construction the agent RECOMMENDs only where both would.

Measured as in Section 7a, plus the diagnosis above for each interval: coverage of the limit where the agent RECOMMENDs, and the split of materially wrong RECOMMENDs into interval failure and bias.

**Choice rule.** A challenger replaces the sandwich as the default if, at every N:
1. its mean share of patients harmed by at least 0.01 is no more than the sandwich's plus 0.0025. This tolerance is declared now, after Section 7a was decided by a 0.0011 difference. One cohort with 5% of patients harmed fits within it.
2. its system falls below usual care in no more cohorts than the sandwich's; and
3. its mean system minus usual care is at least the sandwich's minus 0.002, so that safety is not bought by staying silent.

If several qualify, the one with the lowest share harmed pooled over all 80 cohorts wins. Within 0.0005 of each other, the higher pooled system value decides. Otherwise the sandwich stays. Coverage is reported but does not decide, because the diagnosis shows the average does not predict harm.

Predictions, written before running:
1. At N = 300 the sandwich's coverage where it RECOMMENDs will again be below its all-point coverage, and its materially wrong RECOMMENDs will come mostly from single-learner cohorts.
2. HC3 raises coverage in ridge-vertex cohorts but not in tabular ones, and changes the system little at N ≥ 1,000.
3. The envelope will have the lowest mean share harmed at N = 300 and 500, and will lose no more than 0.002 of system value at any N.
4. At N ≥ 1,000, most materially wrong RECOMMENDs under every interval will be bias.

What it will not establish: it is one fictional world and a development screen, not a confirmation. Weight-selection uncertainty is still not carried by any interval.

**Results (2026-11-17; seed 20261115, 80 cohorts, 100 bootstrap draws each, no failed draws; run detached from a frozen copy of commit 8807b83, about 7.5 hours with 8 jobs on a loaded machine).** The ordinary bootstrap and the HC3 sandwich both qualify, and the envelope does not. On the tie-break, **the ordinary bootstrap replaces the sandwich as the agent's default.** All figures are means over 20 cohorts. The columns within each cell are sandwich / HC3 / ordinary bootstrap / envelope. The sandwich and HC3 coverages are with the guard, which is how Layer 3 uses them. The bootstrap and the envelope are read as exact, so they get no guard.

| | N = 300 | N = 500 | N = 1,000 | N = 4,000 |
| --- | --- | --- | --- | --- |
| **Mean share harmed by ≥ 0.01** | 1.63% / 1.17% / 0.89% / 0.53% | 1.43% / 1.43% / 0% / 0% | 0.10% / 0.06% / 0.17% / 0.06% | 0 / 0 / 0 / 0 |
| Worst cohort, share harmed | 17.2% / 13.6% / 12.1% / 5.9% | 28.7% / 28.7% / 0% / 0% | 2.0% / 1.2% / 3.4% / 1.2% | 0 / 0 / 0 / 0 |
| Cohorts below usual care | 2 / 2 / 1 / 2 | 1 / 1 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| **System − usual care** | +.0023 / +.0019 / +.0026 / +.0014 | +.0035 / +.0029 / +.0046 / +.0021 | +.0086 / +.0083 / +.0090 / +.0046 | +.0227 / +.0226 / +.0236 / +.0182 |
| RECOMMENDs per patient | 0.33 / 0.26 / 0.29 / 0.15 | 0.42 / 0.36 / 0.43 / 0.20 | 0.94 / 0.91 / 0.92 / 0.47 | 2.38 / 2.38 / 2.44 / 1.89 |
| Covers the limit, all points | 93.7% / 95.2% / 90.8% / 95.2% | 96.0% / 96.2% / 91.1% / 96.5% | 97.1% / 97.4% / 91.9% / 97.2% | 97.0% / 97.0% / 90.0% / 97.0% |
| Covers the limit where it RECOMMENDs | 80.3% / 84.0% / 69.3% / 71.5% | 89.5% / 88.9% / 80.6% / 88.7% | 95.8% / 95.9% / 88.9% / 92.3% | 98.4% / 98.4% / 91.1% / 98.2% |
| Materially wrong RECOMMENDs | 4.49% / 3.86% / 3.87% / 3.13% | 4.04% / 4.46% / 0.23% / 0% | 0.51% / 0.48% / 0.86% / 0.73% | 0.11% / 0.11% / 0.11% / 0.05% |
| Of those, interval failure | 100% / 100% / 100% / 100% | 96% / 99% / 80% / – | 87% / 87% / 86% / 83% | 1% / 1% / 3% / 1% |

The rule, criterion by criterion (the bounds are the sandwich's harm + 0.0025 and its value − 0.002):
- **HC3 sandwich:** it meets all three criteria at every N. Its tightest margin is criterion 2, which it meets with no slack at N = 300 and 500 (2 against 2 and 1 against 1 cohorts below usual care). One more such cohort would have disqualified it.
- **Ordinary bootstrap:** it meets all three at every N. Its only harm above the sandwich's is at N = 1,000 (0.17% against a bound of 0.35%), and its system value is higher at every N.
- **Envelope:** it fails criterion 3 at N = 1,000 (+0.0046 against a floor of +0.0066) and at N = 4,000 (+0.0182 against +0.0207).
- **Tie-break:** pooled share harmed over all 80 cohorts is 0.26% for the ordinary bootstrap and 0.67% for HC3 (0.79% for the sandwich). The difference is 0.0040, more than 0.0005, so the ordinary bootstrap wins.

Predictions:
1. **Holds, narrowly on its second half.** At N = 300 the sandwich covers the limit at 80.3% where it RECOMMENDs, against 93.7% at all points. Of its materially wrong RECOMMENDs, 55% come from the one persona-only cohort and 45% from mixed cohorts.
2. **Holds.**
   - At N = 300, HC3 raises raw all-point coverage in the ridge vertices: markov 84.3% to 94.5%, persona 68.8% to 74.1%. In the tabular vertex it does not move (86.8%).
   - At N ≥ 1,000 it changes system value by at most 0.0003.
   - Where the persona-only cohort RECOMMENDs, it does not help (30% to 29%).
3. **Fails.** The envelope has the lowest harm at N = 300 (0.53%) and ties the ordinary bootstrap at N = 500 (0%). But it loses 0.0041 of value at N = 1,000 and 0.0044 at N = 4,000, against the 0.002 predicted, because it halves the RECOMMENDs.
4. **Fails at N = 1,000, holds at N = 4,000.** Under every interval, 83% to 87% of the wrong RECOMMENDs at N = 1,000 are interval failures. At N = 4,000 the share is 1% to 3%. The diagnosis's seed gave 29% at N = 1,000, so the split at that N depends on the seed. The harm there is small (at most 0.17%).

Readings:
1. **The decision rests on few cohorts.**
   - Patients are harmed in 6 of the 80 cohorts.
   - Much of the ordinary bootstrap's advantage is one N = 500 mixed cohort, where the sandwich and HC3 harm 28.7% of patients and the bootstrap none. Without that cohort, pooled harm over the other 79 is still lower for the bootstrap: 0.27% against 0.44%.
   - Over both seeds, the bootstrap harms less at N = 300 (0.17% vs 2.06%, then 0.89% vs 1.63%). At N = 500 it has lost once (0.11% vs 0%) and won once (0% vs 1.43%).
   - This is a development screen that crossed a prespecified line, not a confirmation.
2. **The bootstrap protects patients without covering better.**
   - Its coverage of the limit is the lowest of the four: 90% to 92% at all points, and 69% to 91% where it RECOMMENDs.
   - Yet it harms fewer patients at N ≤ 500 and is never more than 0.0006 below usual care.
   - So coverage of the limit, even where the agent speaks, is not what decides harm here. Why the percentile interval's errors fall on less consequential points is not established by this study.
3. **A mixture is not protected after all.** Two of the three worst cohorts are mixed (17.2% at N = 300, 28.7% at N = 500). The diagnosis's reading 2 came from one seed and does not replicate. A conservative mixture SE does not stop selection on a too-narrow interval.
4. **HC3 is a small, consistent gain for ridge fits.** It is the fallback if the bootstrap's cost or behaviour becomes a problem.
5. **The envelope buys safety mostly by staying silent**, which is what criterion 3 was written to catch.

What changed in the code: `treatmentrx_agent.DEFAULT_INTERVAL = "bootstrap_ordinary"`, with 100 draws.
- Layer 3 reads this interval as exact, so no 1.25× guard applies, as in both tests.
- Sections 6 and 7 were recorded with the sandwich. `replication` pins it, and `workflow --interval sandwich` reproduces Section 6.
- A 100-draw refit costs tens of seconds more than the sandwich at N = 600: about 37 CPU-seconds on one cohort, measured independently. Only learners with weight are refitted, so the cost depends on the weights.
- The bootstrap still holds the combination weights and ridge penalties at the full-sample fit.

## 8. What this does not establish

- The S world is fictional and missed its headroom targets (four-decision draft), so a gate result here is a test of the loop, not evidence for the gate.
- A model-policy value is not a system value: the acceptance model and the usual-care policy are declared, not measured.
- The default interval is now the ordinary bootstrap (Section 7b).
  - It was chosen by its consequences for patients in one fictional world, over two seeds, with harm concentrated in a few cohorts.
  - It covers the learners' large-sample limit at only 90% to 92%, and Layer 3 applies no guard to it.
  - The sandwich, still available, treats backward pseudo-outcomes as fixed and relies on TreatmentRx's 1.25× guard. With the guard it covers the limit at 94% to 99% on average, but less where the agent speaks (80% at N = 300).
  - Coverage is measured in S1 only. Against Q*, every interval undercovers, because the learners are biased.
- No bootstrap here carries the uncertainty of choosing the combination weights or the ridge penalties.
- The care-goal thresholds are TreatmentRx's illustrative placeholders.

## 9. Next steps

Done 2026-11-14:
- replicated P2 across cohorts (Section 7), and replaced realized harm with exact expected harm per patient class;
- measured interval coverage against Q* and the learners' limit, and applied the prespecified choice rule (Section 7a). The sandwich stays the default.

Done 2026-11-14 to 11-17:
- diagnosed where the agent speaks, and ran the prespecified fresh-seed test of four intervals (Section 7b). The ordinary bootstrap is now the default.

In order of what the replication and coverage results say matters:
1. **Confirm the interval choice where harm lives, at N ≤ 500.** Harm appeared in 6 of 80 cohorts, so a confirmation needs many more small cohorts on a new seed, with the same class-level harm criterion. It should also ask why the bootstrap harms less while covering less, for example the size of the loss at its wrong RECOMMENDs.
2. **A world where the gate can be tested.** S1 has too little headroom above the best single learner. Either the calibrated K and C worlds (evidence plan Phase B), or a fictional world built to meet targets T1–T4, with targets fixed in advance as before.
3. **A less noisy scoring rule for the combination** than four-stage doubly robust values, for example fitted-Q evaluation with the policy frozen, as in TreatmentRx's score-audit follow-up.
4. Add TreatmentRx's terminal library (Stack-11) as Layer 2 members through an adapter, keeping its numpy extra off the core path.
