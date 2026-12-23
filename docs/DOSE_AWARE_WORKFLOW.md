# Dose-aware policy learning: implementation and release boundaries

This is an **opt-in synthetic research profile**, not an upgrade of the existing
RA class-level model into a clinically validated dose recommender. The existing
`/recommend` service retains its original class-level models. No real cohort has
been supplied. Fictional A/B and their doses must never be used as prescriptions.

## Run and inspect

```bash
PYTHONPATH=src python3 -m treatmentrx.cli regimens --patients 360 --bootstrap 20 --output artifacts/dose_case_study.html
```

The default runs patient-grouped nested validation, then freezes policy weights,
reports separate outcome-calibration diagnostics and evaluates a locked final
test. It writes an English HTML case study, a JSON evaluation/decision trace, and
a checksummed `.model.json` containing fitted parameters and preprocessing. All
stored rows are synthetic. `--skip-nested --bootstrap 0` is a smoke-test mode, not
a validated substitute for the default run. Repeatedly examining different seeds
or final-test results to redesign the procedure would invalidate that test's
untouched status; a subsequent confirmatory study needs a new locked cohort.

```python
from treatmentrx.estimation.regimen_study import load_bundle, example_patient
from treatmentrx.orchestrator import TreatmentRxOrchestrator

study = load_bundle("artifacts/dose_case_study.model.json")
result = TreatmentRxOrchestrator().run_regimen_research(study, example_patient(), stage=0)
assert result["recommended_action"] is None  # research candidate is a separate field
```

Loading the JSON does not retrain or execute serialized code. The checksum detects
accidental changes; it is not a security signature or clinical approval. The
loader checks dimensions, model identities, action menu, protocol and disjoint
patient partitions. Do not load patient data into this synthetic artifact.

Repeat the six-layer audit plus dose-workflow scenario checks:

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.workflow_run --study artifacts/workflow_run_dose_case.model.json --output artifacts/workflow_run_audit.json
```

The scenario checks cover both stages, low renal function, elevated toxicity,
out-of-distribution covariates, missing adjustment covariates, invalid stage
types, and frozen-artifact round trips. The source study must first be generated
with `regimens --output artifacts/workflow_run_dose_case.html` (optionally specify
a new seed). This audit is regression evidence, not external validation.

## Changes implemented, in dependency order

| Order | Layer | Implemented behavior |
|---|---|---|
| 1 | Scientific contract | Explicit synthetic population, two 90-day stages, cumulative continuous utility, action IDs, direction, horizon and intercurrent-event exclusions |
| 2 | Exposures | Versioned medication/dose/unit/formulation/route/frequency/duration/operation IDs; fixed FHIR dosage parsing; mg/g/ug normalization; unresolved-dose provenance |
| 3 | Data | Prescribed exposure survives treatment and stage records; dispensed/administered records retained separately; no inferred dose from class names; complete synthetic longitudinal dose cohort |
| 4 | Safety | High-dose eligibility checked before each model proposal, in Q-learning Bellman maxima, in sequential weighted-learning targets, in behavior-model likelihoods, and in the final decision menu |
| 5 | Features | Six mandatory synthetic adjustment covariates in every nuisance/propensity model; four optional tailoring bases; training-fold-only scaling; missing/nonfinite required features rejected |
| 6 | Models | Sixteen unique model specifications: shared Q, partially pooled Q, stage-specific Q, sequential generalized-overlap weighted learning, each crossed with clinical/demographic/history/nonlinear tailoring sets |
| 7 | Selection | Three-fold patient-grouped OOF sequential doubly robust policy evaluation; individual models, balanced voting and three fixed-regimen benchmarks; mean-minus-one-SE selection score; optional outer CV measuring the selection procedure |
| 8 | Uncertainty and support | Raw, unclipped propensities; structural feasibility masks; per-action local counts and training-range checks; patient bootstrap re-running preprocessing, selection and fitting; no unsupported confidence claims |
| 9 | Decision and audit | Frozen global policy weights, exact regimen proposals and scientific target in the trace; separate research candidate; strict minimum-benefit rule fails closed without validated simultaneous bounds |
| 10 | Example and artifact | Executable patient case with actual fitted proposals, HTML explanation, portable frozen model JSON and tamper-detection tests |

## Important statistical distinctions

### Model variation is not confounder selection

The **synthetic** adjustment set is activity, age, sex, prior response, renal
function and toxicity. Every nuisance/propensity design retains it. The four
tailoring sets vary treatment interactions only. `sex` is a binary simulated
covariate, not an assertion that clinical sex/gender can be represented that way.
Race is not modeled or inferred; real-data inclusion would require an explicit
causal and equity justification, never treatment as a biological proxy.

Training-fold means and scales are stored with each fitted model. New feature
sets require a new registry version and refitting. Model IDs include algorithm,
feature set, regularization and version. No dictionary entries collide merely
because two candidates are both “Q-shared.”

### Models imply different future policies

A model's raw Q-values describe its own safe greedy continuation. They are
continuous values-to-go, not response probabilities, and they are **not averaged**
with another model's coefficients or treated as a common-target contrast. The
balanced-vote candidate instead defines a complete deterministic policy. Its
actual decisions are evaluated with the same sequential DR recursion as every
other candidate. A frozen global choice selects either one candidate or that
voting policy. No per-patient performance weights are improvised at serving time.

Sequential DR uses an estimated stage-specific, safety-masked multinomial
behavior model and a named Q nuisance. This does not eliminate unmeasured
confounding; it is a synthetic implementation of the estimation procedure.
Per-patient scores and sequential importance-weight ESS are reported. Fold-score
SEs are descriptive because training folds overlap. The mean-minus-SE selection
score is a ranking heuristic, **not a post-selection confidence lower bound**.

The outcome nuisance is selected by a prespecified algorithm/feature ordering,
not dictionary insertion order, and its model ID is recorded. Calibration
diagnostics are also reported separately for every model. Candidate selection
requires converged propensity fits, no raw-propensity violations and aggregated
OOF sequential ESS of at least 10. This is a synthetic screening threshold, not
a validated sample-size requirement. If all candidates fail, the prespecified
reference benchmark is clearly flagged as unsupported. Locked-test ESS does not
feed back into selection. At prediction, failed selection support, nonconverged
propensities and inadequate locked-test ESS appear in the review reasons.

The sequential weighted learner uses generalized-overlap weights
`h(X)/p(A|X)`, where `h(X)=1/sum_a(1/p(a|X))` over feasible actions. It fits
backward pseudo-outcomes with separate stage coefficients; it is not the existing
pooled-immediate-outcome dWOLS class. Penalized finite-sample fits do not warrant
an exact double-robustness guarantee. Additional A-learning, survival, nonlinear
and continuous-dose learners are not implemented in this profile.

### Calibration and uncertainty are not interchangeable

Calibration data report terminal observed-action utility RMSE and bias. This is
not counterfactual effect calibration, simultaneous contrast coverage or
calibration of the selected policy's value. Patient bootstrap draws rerun the
development selection procedure and keep duplicate patient copies in the same
fold. Their selection frequencies describe instability, not the probability a
regimen is causally optimal. Ordinary bootstrap selection stability is not a
solution to nonregular Q-learning inference near treatment ties.

The requested rule remains: authorize a regimen only if its simultaneous lower
contrast bound exceeds the prespecified minimum benefit against **every feasible
alternative**, with acceptable safety, support and calibrated inference. The new
profile has no validated such bounds, so it returns `review`, never `recommend`.
The synthetic delta of 0.02 is illustrative, not a clinical MCID. Missing support
does not remove a comparator and thereby manufacture a recommendation. There is
no automatic medication substitution. If selection support fails for every OOF
policy, the fixed low-dose benchmark is retained for research reporting, flagged
`selection_support_passed: false`; it is not authorized as a clinical fallback.
Fixed-regimen comparison policies explicitly include a low-dose benchmark
fallback if their requested action is unsafe. Its requested/actual action and
reason are now reported, and policy evaluation counts fallback decisions. This
is not an unreported medication substitution in a clinical recommendation.

## Exposure boundary and remaining work

- FHIR accepts one exact fixed mass dose and an explicit route/frequency. PRN,
  tapers, ranges, mass/kg, mass/m2, infusion rates and complex schedules remain
  unresolved. Free-text legacy doses are retained but are not guessed.
- An exact catalog match additionally requires protocol-supplied duration and
  formulation. Combination matching and stop/titration strategies need separate
  schemas. “Continue current” cannot identify an action without the actual
  current regimen. The synthetic profile uses explicit fixed-regimen benchmarks,
  not an ambiguous continue-current label.
- Administrative medication statements, dispenses and administrations are not
  interchangeable with ingestion/adherence. Raw realized records are retained;
  a production order-to-administration reconciliation remains necessary. The
  adapter now attributes supply only through an explicit order reference or one
  unambiguous same-drug/time match. Unrelated or ambiguous supplies are retained
  separately, not assigned to every overlapping prescription. Days supplied
  still do not establish ingestion or adherence; overlapping fills and complex
  administration schedules require a validated exposure builder.
- FHIR structured exposures are preserved, but clinical FHIR data do **not** feed
  the fictional study automatically. A real longitudinal cohort adapter needs
  clinically approved drug identifiers, observation timestamps, study endpoints,
  censoring/intercurrent-event policies and action resolution. Current synthetic
  training rejects incomplete, censored, duplicate or invalid trajectories.
- Eligibility constants and complete follow-up belong only to the simulator.
  Clinical formulary limits, lab freshness, contraindications, renal/hepatic
  adjustments and longitudinal outcome validation require real protocols.

## Next release gates, not completed claims

1. Repeated simulation benchmarks: dose-response misspecification, delayed harm,
   omitted modifiers, rare doses, near ties, censoring and dataset shifts; compare
   regret, policy value, subgroup performance and release-rule error rates.
2. Develop common-continuation effect estimators and selection-aware simultaneous
   intervals. Compare split-sample and nonregularity-aware resampling, with
   coverage/false-recommendation rates measured before enabling the rule.
3. Extend model registry only when methods share declared estimands or are
   evaluated as separate complete policies; add protocol-defined continuation,
   combination and titration actions with support safeguards.
4. Obtain a de-identified dose-resolved clinical cohort and approved clinical
   action catalog; independently lock the analysis and external-validation plan.
5. Evaluate the entire deployable policy, including clinician-review outcomes and
   any approved fallback. Presently the research release policy reviews everyone;
   its clinical value is unknown, not equal to the candidate policy's DR value.
6. External and prospective shadow validation before any clinical deployment.

Method references: [FHIR R4 Dosage](https://hl7.org/fhir/R4/dosage.html),
[sequential doubly robust policy evaluation](https://proceedings.mlr.press/v48/jiang16.html).
