# Breast virtual-population simulation: draft protocol

Date: 2026-10-21. Status: **draft for review, not frozen**. No code has been
written and no outcome generated. Four design decisions (D1-D4) are open and
recorded below as null. Research only: fictional mechanistic world, no disease
registration, no serving change, no clinical or efficacy claim. Extends
Priority 3 of the [breast protocol](BREAST_FOCUS_PROTOCOL_20261020.md) and
follows the contracts in the [simulation plan](MULTI_DISEASE_SIMULATION_PLAN.md).

## Question

> In a mechanistic world where personalization genuinely helps, how much of the
> attainable sequential value does TreatmentRx recover from observational
> cohorts of realistic size, do its intervals hold, where does it abstain, and
> how does it compare with learners that may query the simulator and with
> oracles that see hidden biology?

The study measures the engine, not breast cancer. A world built so that
personalization helps cannot show that personalization helps real patients.

## What each reference contributes

Checked on 2026-10-21 against the abstracts and the repository README; the full
texts have not been reviewed and must be before the protocol is frozen.

| Reference | What it is | Taken here | Not taken |
| --- | --- | --- | --- |
| De Carlo, Tosca, Fantozzi, Magni. *Clin Pharmacol Ther* 2024;115(4). doi:10.1002/cpt.3176 | 141 virtual patients from a published erdafitinib population PK-PD model; one Q-learning agent per patient over clinically plausible dose adjustments; >10% better than the approved phosphate-guided rule on each endpoint | Virtual patients as draws of individual parameters around population values; one marker carrying efficacy and toxicity; the label rule as a comparator; a restricted, plausible action set | A per-patient agent with known parameters as an attainable method. The same group names that assumption as unrealistic in its givinostat abstract and adds Bayesian updating |
| Gallagher, Strobl, Park, Spoendlin, Gatenby, Maini, Anderson. *Cancer Res* 2024;84(11):1929-41. doi:10.1158/0008-5472.CAN-23-2040 | Deep RL scheduling on a prostate-calibrated model of competing drug-sensitive and drug-resistant cells; more than doubles time to progression over current adaptive protocols; robust to monitoring schedule; reducible to a single tumor-burden threshold | Sensitive/resistant competition as the resistance mechanism; monitoring interval as a varied factor; the threshold rule as an interpretable comparator | Learning by querying the simulator, which TreatmentRx cannot do with real data |
| [MatrAIx-Persona-8B](https://github.com/MatrAIx-ai/MatrAIx-Persona-8B), MIT | Not an 8B model: a framework that runs persona agents on API-hosted LLMs, with a public 1M-persona dataset of 1,290 categorical dimensions (background, psychology, capability, behavior); no clinical dimensions are described; Python 3.12; "not a replacement for evidence from real people" | Optional Phase 7 communication testing on a small sample | Any clinical state, response, adherence, dropout or preference probability. Already excluded by the breast protocol and plan section 5.3 |

## Terms

- **World**: one fully specified generator configuration. It is what "group"
  means in this protocol. Clinical strata (for example de novo versus
  recurrent) are covariates inside a world, not separate worlds.
- **Superpopulation**: 1M or more virtual patients from one world. Used only
  to compute true values; never shown to a learner.
- **Training cohort**: a draw of realistic size under the clinician policy.
  The learner sees its observed export only.
- **Truth sidecar**: individual parameters, latent tumor state, exogenous
  draws, known assignment probabilities and exact or Monte Carlo values. Kept
  out of every fitting path.

## Open decisions

Each entry starts null. A record needs the decision, decider, date and the
evidence or reason. These do not substitute for the twelve clinical decisions
in [`breast_focus_protocol_v1.json`](../examples/breast_focus_protocol_v1.json);
D1(b) depends on several of them.

| ID | Question | Options | Draft default | Blocks |
| --- | --- | --- | --- | --- |
| D1 | How are actions and parameters labelled? | (a) fictional labels and invented parameters; (b) named drug classes with parameters from published population PK-PD models, after oncologist and biostatistician review | (a) for Phases 1-6 | Phase 2 |
| D2 | Which decisions are TreatmentRx stages? | (a) regimen and starting dose level at each of the first 2-3 line starts, cycle dosing by a fixed rule; (b) (a) plus one mid-line dose decision per line; (c) every cycle a stage | (a): the engine is qualified for at most four stages | Phases 1, 2, 5 |
| D3 | Which numerical dependencies are allowed? | (a) none, pure Python; (b) a pinned optional numpy extra for the simulator only, as for `terminal-research`; (c) (b) plus torch for a deep-RL benchmark | (a) | Phases 2, 4 |
| D4 | What is the placeholder endpoint and horizon? | (a) restricted mean overall survival to horizon H minus a fictional penalty per severe toxicity; (b) survival probability at H; (c) quality-weighted time alive to H | (a), H fixed at freeze | Phases 1, 3, 5 |

```text
D1 decision: null   decider: null   date: null   evidence: null
D2 decision: null   decider: null   date: null   evidence: null
D3 decision: null   decider: null   date: null   evidence: null
D4 decision: null   decider: null   date: null   evidence: null
```

Progression-free survival is not offered for D4: it ends at first progression,
so it cannot value any later-line decision.

## World specification (draft, fixed at freeze)

All quantities are fictional under D1(a). Names such as "myelosuppression-like"
describe a model's shape, not a validated clinical mechanism.

| Layer | Draft content |
| --- | --- |
| Population | Individual parameters `theta_i` (growth rates of sensitive and resistant cells, initial burden, resistant fraction, regimen-specific kill sensitivity, drug clearance, toxicity sensitivity, death-hazard scale) drawn log-normally around population values with a declared correlation. Baseline covariates are noisy proxies for parts of `theta_i`; the rest stays hidden. Each covariate has a declared role: prognostic, effect modifier, confounder or inert (plan section 4.3) |
| Tumor | `S' = r_S S (1 - (S+R)/K) - k_a(c) S`, `R' = r_R R (1 - (S+R)/K) - k'_a(c) R`. Regimens differ in which population they kill, so switching lines can help. Total burden `S + R` drives progression and death |
| Exposure and toxicity | Closed-form steady-state concentration `c = dose rate / CL_i`; kill rate `k_max c / (EC50 + c)`; a per-cycle toxicity marker falls with exposure and triggers holds and reductions by a fixed protocol rule; severe-toxicity probability rises with exposure. (Structural analogy only: neutrophil-guided CDK4/6 dose reduction in breast cancer, phosphate-guided erdafitinib dosing) |
| Actions | Fictional catalog: A (endocrine-like, one dose, low toxicity), B-full and B-reduced (targeted add-on, myelotoxic), C (cytotoxic-like), stop. Feasibility: no rechallenge after progression on a regimen; B-full infeasible after a severe toxicity on it. An empty feasible set returns review/stop, never a manufactured action |
| Clinician policy | Softmax over observed history with a positive floor on the feasible set; depends on covariates that also drive outcomes, so naive comparisons are confounded. Probabilities go to the sidecar; learners fit their own propensity unless a world is declared randomized |
| Observation | Labs each 28-day cycle; scans every 8-12 weeks with log-normal measurement error; progression declared at a 20% rise over the measured nadir and exported as an interval (last negative, first positive scan); missed visits; loss to follow-up as missing observation, never as death |
| Death and endpoint | Death hazard rising with burden and severe toxicity; death is absorbing with zero further reward. Endpoint per D4 |
| Export | Only information available before each decision, through the existing record and FHIR conventions. Progression triggers the next line decision |

Randomness uses [`streams.py`](../src/treatmentrx/simulation/population/streams.py):
one stream per (patient, layer, stage, event kind), exogenous draws keyed by
event rather than by action, so the same patient under two policies shares
every draw the policies do not change. That coupling is a simulation
assumption, not identified patient-level counterfactual evidence.

## Worlds

| World | Purpose |
| --- | --- |
| W0 null | Contrasts do not vary with covariates; checks for invented heterogeneity |
| W1 effect modification | Baseline world where personalization pays |
| W2 weak support | The clinician rarely gives some actions in some histories |
| W3 informative loss | Loss to follow-up rises with tumor burden |
| W4 wrong dynamics | Generator dynamics differ from every simulator-access candidate's assumption (for example a fitness cost of resistance) |
| W5 monitoring change | Scan interval differs between training and deployment |
| W6 site shift | Baseline distribution shifted at deployment; selection never sees it |

W0 and W1 form the development screen. W2-W6 follow only after it passes.

## Scale: what the millions are for

1. **True values.** Each comparator policy is rolled out on the same 1M
   patients per world with shared draws. Gate: the Monte Carlo SE of every
   primary contrast is at most one tenth of the smallest contrast of interest.
   Escalate to 10M where it is not met; report the SE either way.
2. **Training cohorts** of N in {500, 1000, 2000, 5000}, R replicates per
   (world, N), R fixed at freeze from pilot variance. Patient IDs are disjoint
   from the superpopulation. Each frozen policy is scored on the superpopulation,
   never on its own training patients.
3. **One N = 100,000 fit per world**, separating misspecification bias from
   sampling noise.

Training on millions would collapse every interval and remove the uncertainty
and abstention behavior the study exists to measure. Real breast cohorts in the
[data catalog](BREAST_LONGITUDINAL_DATA_CATALOG_20261020.md) are thousands at most.

## Comparator ladder

| Rung | Policy | Information | Attainable from real data? |
| --- | --- | --- | --- |
| 1 | Each fixed regimen; a guideline-like rule with fixed dose modification | Observed history | Yes, needs no data |
| 2 | **TreatmentRx learners**: Q-Pooled, dWOLS-Shared and terminal-library learners whose endpoint is compatible | Observed training cohort only | Yes |
| 3 | Simulator-access learning: tabular Q-learning on discretized observed state (a population agent, as De Carlo's QLpop) and a tumor-burden threshold search (Gallagher's interpretation) | Unlimited simulator queries, no `theta_i` | No |
| 4 | Same-information benchmark: best policy in a declared finite class over the learner's observed history, computed on the superpopulation; exactly optimal in the Phase 1 world | Truth, same history | No; it is the regret denominator |
| 5 | Privileged benchmark: rung 4 with `theta_i` added to the information set, on a 10,000-patient subsample or parameter archetypes | Hidden biology | No; ceiling only |

Gaps: 1 to 2 is realized personalization; 2 to 4 is the cost of learning from
finite data; 4 to 5 is the cost of hidden biology; 3 against 4 is the value of
knowing the model. Rung 3 uses the generator's own model, so it is graded
against its own homework except in W4. TreatmentRx learners never see the model.

TreatmentRx runs through its estimation and decision layers in batch, not
through HTTP or the per-patient orchestrator. Mapping the D4 endpoint onto the
engine's scale touches `q_values` and their clamping: read the corresponding
row of the invariant index in `CLAUDE.md` before writing that adapter.

## Quantities

Primary, per (world, N): regret of the frozen **recommend-or-fallback** policy
against rung 4, scored on the superpopulation. Where TreatmentRx abstains, the
patient receives the rung 1 guideline rule, as clinician-led usual care would.
The pure argmax policy is reported alongside.

Secondary:

- value gain over the best fixed rule;
- coverage of frozen-policy values and arm contrasts by 95% intervals;
- abstention rate, overall and by covariate stratum;
- harmful recommendations: recommended action worse than the fallback by more
  than a fictional margin, judged against rung 5 truth and against binned
  same-information truth;
- the gap decomposition above;
- between-replicate Monte Carlo SE for every summary. Failed fits remain in the
  planned denominator and are listed; no seed is replaced.

## Provisional predictions

Placeholders `delta` and the 50% share are fixed in the frozen study JSON
before any Phase 5 outcome exists. Failures are retained and reported.

- **P1** W0: recommend-or-fallback loses no more than `delta` to the best fixed
  rule at every N.
- **P2** W1: regret against rung 4 falls with N, and at N = 5000 TreatmentRx
  realizes at least half of the rung 1 to rung 4 gain.
- **P3** W1: frozen-policy value intervals cover the superpopulation value
  within Monte Carlo tolerance of 95%.
- **P4** W2: abstention rises in weakly supported histories, and the harmful
  recommendation rate exceeds W1's by no more than `delta`.
- **P5** W4: simulator-access learners lose more of their W1 value than
  TreatmentRx does.
- **P6** W1: the rung 4 to rung 5 gap is positive. If it is zero the world does
  not test personalization under hidden state and must be revised before Phase 5.

## Compute

Measured 2026-10-21 on the development Mac (Python 3.9.7, 16 cores):
`stream()` costs 38.7 microseconds per call; an RK4 solve of the two-population
model at daily steps over 24 months costs 5.13 ms per patient, about 85 minutes
per million patients per policy on one core, about 6 minutes on 16.

- Use weekly steps or a closed-form solution between decisions; Phase 2 checks
  step-size agreement on policy value.
- Draw several values from one stream per (patient, layer, stage, event kind).
- Store `theta_i` and seeds, not trajectories; regeneration is deterministic.
- Run with `--jobs`, detached, with Python 3.11 (bit-identical to 3.9; never
  3.12+, whose float `sum()` differs). MatrAIx needs 3.12, so it runs in a
  separate environment and is never imported.
- Under D3(a), rung 3 uses tabular Q-learning and threshold search in pure
  Python; deep RL needs D3(c).

## Phased plan

| Phase | Deliverable | Gate to proceed | Needs |
| --- | --- | --- | --- |
| 0 Freeze | This protocol frozen; study JSON in `examples/` with D1-D4 recorded, predictions, R, H, `delta`; seed namespace `breast-virtual-population-v1/...`; runner refuses to overwrite an output root | All four decisions recorded | D1-D4 |
| 1 Exact world | Finite version (parameter archetypes, discretized burden) with exact dynamic programming, in the style of [`exact_two_stage.py`](../src/treatmentrx/simulation/exact_two_stage.py) | Simulator estimates at 1M agree with exact values within 3 Monte Carlo SE for every comparator | D2, D4 |
| 2 Generator | `simulation/breast_virtual_population.py`, unregistered and pinned off the serving path by `tests/test_baseline_pins.py` | Tests pass: determinism, same patient at any cohort size, layer independence under passive observation changes, no future information in the export, step-size agreement | D1, D3 |
| 3 True values | Superpopulation values for every comparator; untreated natural-history summary reported as declared plausibility, not calibration | Monte Carlo SE gate met | Phase 2 |
| 4 Benchmarks | Rungs 1, 3, 4, 5 | Rung 4 reproduces Phase 1 exact values in the finite world | D3 |
| 5 TreatmentRx | Replicate cohorts in W0 and W1 (development), then a rerun with fresh seeds | Development results recorded before the rerun | Phases 3-4 |
| 6 Stress worlds | W2-W6 | Phase 5 complete | Phase 5 |
| 7 Communication (optional) | MatrAIx harness on a small sample: presentation only, frozen version and terms reviewed, human-rated rubrics, prompt-injection tests | Outputs never reach fitting, references, patient state or `CareGoal` | Review of terms |

Each completed phase gets a results document; completed outputs stay immutable.

## What this does not establish

- Anything about breast cancer, its biology or its treatments. Parameters are
  fictional under D1(a) and unvalidated under D1(b).
- A clinical recommendation. Breast cancer stays unregistered and
  `diseases.py` keeps failing closed. Serving is unchanged.
- Patient-level counterfactual truth for real people. Shared draws across
  policies are a simulation coupling.
- That simulator-access results (rung 3) carry over to learning from records.
- Any answer to the twelve open clinical decisions, or a substitute for an
  eligible longitudinal cohort.
- Evidence from MatrAIx outputs about any person's preferences, adherence or
  consent.

## Sources

- De Carlo A, Tosca EM, Fantozzi M, Magni P. Reinforcement learning and PK-PD
  models integration to personalize the adaptive dosing protocol of erdafitinib
  in patients with metastatic urothelial carcinoma. *Clin Pharmacol Ther*
  2024;115(4). [doi:10.1002/cpt.3176](https://doi.org/10.1002/cpt.3176).
  Givinostat abstract with the known-parameter limitation:
  [PAGE 2023](https://www.page-meeting.org/?p=8041).
- Gallagher K, Strobl MAR, Park DS, Spoendlin FC, Gatenby RA, Maini PK,
  Anderson ARA. Mathematical model-driven deep learning enables personalized
  adaptive therapy. *Cancer Res* 2024;84(11):1929-41.
  [doi:10.1158/0008-5472.CAN-23-2040](https://doi.org/10.1158/0008-5472.CAN-23-2040);
  figure-label [correction](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11733530/).
- MatrAIx: [repository](https://github.com/MatrAIx-ai/MatrAIx-Persona-8B),
  [technical report](https://arxiv.org/abs/2608.04205),
  [1M-persona release](https://huggingface.co/datasets/MatrAIx2026/MatrAIx_Persona_1M_Public_Release).
