# What data TreatmentRx needs

The new opt-in [dose-aware research profile](DOSE_AWARE_WORKFLOW.md) is separate
from the class-level RA workflow described below. The FHIR adapter now also
preserves one exact fixed `dosageInstruction` (dose quantity, route and timing),
including its source and unresolved-dose reason, on treatment and stage records.
Dispensed/administered exposure records are retained separately on the patient.
They do not automatically become observed adherence or a clinical training
cohort. Complex, missing and free-text doses are not filled with default values.
The fictional-dose study uses generated longitudinal data only; its model feature
schema and action IDs must not be confused with those of the existing RA API.

Two different questions, and they have very different answers:

* **[Inference](#1-inference-one-patient)** — what one patient's record must
  contain for the agent to produce a recommendation. Small, and fully specified
  by the FHIR adapter and the data contract.
* **[Training](#2-training-a-cohort)** — what a cohort must contain for the
  estimators to be *fit* on real data instead of the simulator. Considerably
  more, and three of the requirements are not satisfiable by a claims extract.

Everything below is what the code actually reads today, not an aspiration.
Section 3 lists what is missing.

---

## 1. Inference: one patient

### 1.1 Transport

A FHIR R4-style `Bundle` dictionary, passed to
`TreatmentRxOrchestrator.run(bundle)`. `data/fhir.py` reads a deliberate subset
and ignores everything else, so extra resources are harmless.

Time remains integer days internally. Observations require explicit
`effectiveDay`/`day`, or a full timezone-aware `effectiveDateTime`,
`effectiveInstant`, or bounded `effectivePeriod`. Standard observation times
require a bundle-level `baselineDateTime` and `issued` or an explicit
`availableDay`. Missing dates never become day 0. Measurement offsets are
floored; availability offsets are rounded upward to the next day boundary,
because decisions are represented at the beginning of a day. This conservative
convention may withhold same-day results; finer time resolution needs a new
adapter. Partial dates, naive timestamps and contradictory dates are rejected.

The custom integer-day research format assumes same-day availability unless
`availableDay` is supplied. Medication and encounter dates still use the custom
day fields; this is not a general FHIR importer. Observation timing follows the
distinction between effective time and result availability in the
[FHIR R4 Observation specification](https://hl7.org/fhir/R4/observation.html).

### 1.2 Resources read

| Resource | Cardinality | Fields read |
| --- | --- | --- |
| `Patient` | exactly 1, required | `id`, `gender`, `birthDate` |
| `Condition` | ≥ 1, required | display, coding system/code, verificationStatus, clinicalStatus, recordedDate |
| `MedicationRequest` / `MedicationStatement` | ≥ 1, required | `medicationCodeableConcept.text`, `authoredOnDay`\|`startDay`, `dose`, `stopDay`, `response`, `discontinuationReason` |
| `MedicationDispense` / `MedicationAdministration` | 0+ | `medicationCodeableConcept.text`, `whenHandedOverDay`\|`effectiveDay`\|`day`, `daysSupply` |
| `Observation` | 0+ | code, valueQuantity/valueString/valueBoolean/valueInteger, unit, dataAbsentReason, status, measurement and availability times |
| `Encounter` | 0+ (≥ 2 to avoid a warning) | `period.startDay` \| `day` |
| `AllergyIntolerance` | 0+ | `code.text` |

`Patient.id` never leaves Layer 1 — everything downstream sees
`sha256(id)[:16]`.

The adapter enforces exactly one `Patient`. If a supported resource carries a
`subject` or `patient` reference, that reference must identify the same Patient;
a mixed-patient Bundle is rejected rather than merged.

Routing uses an exact normalized diagnosis allowlist, not substring NLP.
Explicitly refuted, entered-in-error, provisional, differential, unconfirmed or
unknown verification statuses cannot route a workflow. All Condition metadata
is retained, including excluded assertions. A missing verification status is
accepted with a warning only for legacy research compatibility; it is not
clinical confirmation. Inactive status alone is not a diagnosis negation.
Code-system mappings and mixed-disease request intent still require a future
clinical adapter. See [FHIR R4 Condition](https://hl7.org/fhir/R4/condition.html).

### 1.3 Line events versus concomitant medications

Not every `MedicationRequest` is a decision point. A medication that maps to no
arm *and* matches `arms.CONCOMITANT_TOKENS` — a steroid bridge, typically — is
recorded alongside the line rather than as one: it does not create a stage, and
it sets `rescue_therapy` on whichever stage window it falls inside.

The rule is conservative. A medication that maps to no arm and matches no
concomitant token stays in the line sequence and surfaces as `manual-review`, so
a biologic newer than `ARM_SYNONYMS` is flagged for a human rather than dropped.

### 1.4 The decision point is a medication event

This is the least obvious requirement. **Stages are built from treatment events,
one per `MedicationRequest`, and the visit you want a recommendation for must be
present as its own event.** The demo bundle ends with:

```json
{"resourceType": "MedicationRequest",
 "medicationCodeableConcept": {"text": "current decision point"},
 "authoredOnDay": 365,
 "response": "response unknown"}
```

Without that trailing open event there is no stage to decide at, and the agent
rejects the record rather than answering for the *previous* visit. The marker
must be open (no `stopDay`) and cannot carry a known response. `"current decision point"` maps to the
`continue-current` reference arm through `arms.ARM_SYNONYMS`.

### 1.5 Observation codes

Codes are normalised by lowercasing and replacing `-` and space with `_`, so
`anti-CCP`, `Anti CCP` and `anti_ccp` are the same field. Only these are read:

| Family | Accepted codes | Type | Plausible range |
| --- | --- | --- | --- |
| disease activity | `das28`, `cdai`, `sdai`, `tender_joint_count`, `swollen_joint_count`, `haq_di` | number | `das28` 0–10, `haq_di` 0–3 |
| inflammation | `crp`, `esr` | number | `crp` 0–500, `esr` 0–200 |
| serostatus | `anti_ccp`, `anti_ccp_positive`, `rheumatoid_factor`, `rf_positive` | boolean or number | — |
| safety labs | `egfr`, `alt`, `ast`, `pregnant`, `pregnancy` | number; `pregnant` boolean | `egfr` 0–200, `alt`/`ast` 0–5000 |

**Units are checked and converted** (`data/units.py`), with three outcomes:

| Reported unit | What happens |
| --- | --- |
| the canonical one, or a known equivalent (`mg/dL` for CRP) | converted, and the conversion recorded as an `info` issue |
| a known-incompatible one (`U/L` for CRP) | `DataContractError` — the number is not the quantity it claims to be |
| unrecognised, or absent | assumed canonical, modelled as given, flagged as a `warning` |

The conversion runs *before* the plausible-range check, because a range check on
a value in the wrong unit checks the wrong number: 60 mg/dL is 600 mg/L, outside
the CRP range, and read as mg/L it would have passed.

**A value outside its plausible range is an error, not an outlier.** It raises
`DataContractError` out of `build_patient_state`. A DAS28 of −5 is a corrupt
record, and quietly modelling it moves the recommendation with nothing to show.

**A measured zero is a value, not a missing one.** An eGFR of 0 is the most
extreme patient the range admits and is handled as such throughout.

Missing/null values and `dataAbsentReason` remain missing. A ranged numeric
observation with a missing or boolean value fails the data contract. A value
cannot coexist with `dataAbsentReason`. Explicit preliminary, registered,
cancelled or entered-in-error observations are not usable numeric results.
Nonfinite numeric values fail the plausible-range check. No missing ALT is
converted to a normal-looking zero.

**ALT and eGFR values must be available in the latest stage to show feasible treatment options.**
If either is missing, non-numeric, or non-finite in that stage, the
safety layer blocks the recommendation and reports the missing lab. Historical
values already carried into the latest stage can still pass: this prototype
does **not** enforce a maximum lab age. A clinically approved freshness window
is still required before real-world use.

### 1.6 What actually reaches the model

Of everything ingested, the fitted estimators condition on exactly six numbers,
taken from the **latest** stage:

```text
blip basis h(X)            intercept, das28_std, anti_ccp, prior_tnf
treatment-free basis f(X)  intercept, das28_std, crp_std, anti_ccp, prior_tnf, alt_excess
```

where `das28_std = (das28 − 5.5) / 1.5`, `crp_std = (crp − 30) / 25`, and
`alt_excess = max(alt − 40, 0) / 25`. `prior_tnf` is derived: 1.0 if any
*completed* stage used a TNF inhibitor (the open stage is excluded, since at the
decision point the patient has not yet been exposed to what is being decided).

`egfr` and `alt` additionally drive the Layer 4 safety filter. `haq_di`, `esr`,
`cdai`, `sdai` and the joint counts are ingested, contribute to the belief
filter and the data-contract family check, and **are not covariates in any
estimator**. Do not read a recommendation as having accounted for them.

Missing values fall back to deliberately mid-range defaults rather than extreme
ones — `das28` 5.0, `crp` 15.0, `anti_ccp` 0, `prior_tnf` 0, `egfr` 90,
`alt` 25 — and the data contract is what flags the absence.

### 1.7 Medication names

Free text, mapped to the six canonical arms by substring match in order
(`arms.ARM_SYNONYMS`); the first match wins, so combination therapy maps to the
advanced agent rather than its csDMARD anchor.

| Arm | Tokens |
| --- | --- |
| `continue-current` | current decision, continue |
| `TNF-inhibitor` | tnf, adalimumab, etanercept, infliximab, certolizumab, golimumab |
| `IL-6 inhibitor` | il-6, il6, tocilizumab, sarilumab |
| `JAK-inhibitor` | jak, tofacitinib, baricitinib, upadacitinib |
| `rituximab` | rituximab, abatacept |
| `methotrexate-optimization` | methotrexate, mtx, hydroxychloroquine, sulfasalazine, leflunomide |

Anything unmatched becomes `manual-review`, which is deliberately excluded from
the scoreable menu. Note that `abatacept` is mapped onto the rituximab arm: they
are pharmacologically distinct and this is a modelling shortcut, not a clinical
claim.

### 1.8 Rejection rules

`DataLayer.build_patient_state` raises rather than degrading:

| Severity | Condition | Effect |
| --- | --- | --- |
| **error** | no eligible exact RA diagnosis label | unsupported workflow or `DataContractError` |
| **error** | unknown observation time or unresolved standard timestamp | rejected before the data contract |
| **error** | missing/null/boolean ranged numeric observation | `DataContractError` |
| **error** | zero medication events | `DataContractError` |
| **error** | no completed treatment line followed by an explicit open current-decision event | `DataContractError` |
| **error** | multiple Patient resources or a resource referencing another patient | rejected before the data contract |
| **error** | medication `start_day`s not chronological | `DataContractError` |
| **error** | any observation outside `PLAUSIBLE_RANGES` | `DataContractError` |
| **error** | a feature traceable only to a post-decision observation | `LeakageError` |
| warning | fewer than 2 encounters | limits visit-intensity correction |
| warning | a required variable family absent | recorded in the contract report |
| warning | a ranged field recorded as a non-numeric string | estimators use a default, and you are told |
| warning | no medication maps to a configured arm | recorded in the contract report |
| safety block | ALT or eGFR absent/invalid in latest stage | no feasible action or treatment recommendation is published |

### 1.9 Minimum viable record

```text
1 Patient           id
1 Condition         eligible exact RA label and diagnosis verification metadata
2 MedicationRequest the prior line, plus the open decision point
2 Encounter         to avoid the visit-intensity warning
1 Observation       das28 at or before the decision day
1 Observation       ALT at or before the decision day
1 Observation       eGFR at or before the decision day
```

The safety layer blocks if either lab is absent from the current stage. Other
missing covariates may still use documented model defaults; such a record is
not thereby clinically validated.

---

## 2. Training: a cohort

Today the estimators are fit on `simulation/ra_cohort.py`. To fit them on real
data you must supply `list[CohortTrajectory]`, one per patient:

```python
CohortTrajectory(patient_index, stages, censored, censoring_reason)
CohortStage(stage, day, features, arm, propensity, outcome,
            uncensored_probability, interval_days, event)
```

### 2.1 Per decision point

| Field | Requirement |
| --- | --- |
| `features` | the six model covariates, already normalised — `das28`, `crp`, `anti_ccp`, `prior_tnf`, `egfr`, `alt` |
| `arm` | one of the six canonical arms, as *given* |
| `outcome` | the reward on a 0–1 scale, **at this visit** |
| `propensity` | P(this arm \| covariates) under the clinician policy that generated the data |
| `day`, `interval_days` | integer days; irregular spacing is expected and modelled |
| `event` | terminating event, or `"ongoing"` |
| `uncensored_probability` | simulation-only ground truth; leave at 1.0 on real data — `estimation/censoring.py` estimates it |

### 2.2 Structural requirements

* **Multiple decision points per patient.** Backward induction is the reason
  this system exists; a single-visit cohort reduces it to a regression. The
  cohort assumes 3 stages, and `n_stages` is read from the longest trajectory.
* **Positivity.** Every arm needs non-trivial probability for every covariate
  profile, or the inverse-probability weights diverge. Propensities are clipped
  at 0.02/0.98, which bounds the damage but does not identify the effect.
* **Variation in the arm actually given.** Blips are identified against
  `continue-current`; an arm nobody received has no blip.
* **Enough patients.** The fit is at n=280 trajectories, and the coverage study
  is run at that size. The stage-specific parameterisation carries 78 blip
  parameters and the pooled one 98, so n in the low hundreds is a floor, not a
  target.
* **Observed dropout.** Informative censoring is modelled and corrected; you
  need the trajectories that *ended*, not just the completers. Dropping them
  before ingestion reintroduces exactly the bias `use_ipcw` removes.

### 2.3 Propensity is fitted, not taken

`CohortStage.propensity` is what the *simulator* drew from — oracle knowledge no
deployment has. `estimation/propensity.py` fits the same quantity from the data
an analyst would hold: a multinomial logit over the blip basis, fit on the
training split by IRLS and applied to the holdout. **The deployed scores use the
fitted model**; the oracle column exists only to size the difference.

`cli evaluate` reports both. Swapping the generator's propensity for the fitted
one moves each estimator's held-out value by +0.006 to +0.011 — under a sixth of
its interval width, in the same direction for every estimator, so the ordering is
unchanged. Held-out calibration against the true propensities is 0.021 mean
absolute error.

That establishes the weaker and necessary claim: the evaluation does not *require*
the generating process. It is **not** a claim about unmeasured confounding, which
is where a propensity model actually fails and which a simulation whose
assignment depends only on recorded covariates cannot test. On real data the
assignment depends on things the record does not hold, and no amount of fitting
recovers those.

---

## 3. What is missing today

Ordered by how much it would change a recommendation. Units, the endpoint seam
and the fitted propensity used to head this list; they are §1.5, §3.1 and §2.3
above now.

1. **Choose an endpoint deliberately.** `data/endpoints.py` offers two:
   `ResponseTextEndpoint` (the keyword mapping, a placeholder) and
   `EULARResponseEndpoint` (the 1996 criteria, computed from the DAS28 change
   across the stage and the level attained). Pass one to `DataLayer`.

   The default is the *text* one, which is the surprising choice and is
   deliberate: `simulation/ra_cohort` draws a synthetic 0–1 response and then
   moves DAS28 by `3 * (outcome - 0.5)`, so an outcome of 0.55 improves DAS28 by
   0.15 — which EULAR correctly calls no response. Measured over 113 simulated
   stages the two agree on 24%, and EULAR sits further from the generator's own
   outcome (mean absolute difference 0.43) than the text mapping does (0.19).
   The scales are different by construction, and reconciling them would mean
   re-tuning the simulation to flatter an endpoint. **On real data, set
   `EULARResponseEndpoint` or your own.** Missing pre/post DAS28 now raises by
   default. Any text fallback must be requested explicitly and is marked
   `fallback:response_text` in each stage's `outcome_source`; open stages are
   marked `pending`. The current serving estimators reject measured and
   fallback-derived history endpoints: a real measured-outcome pathway needs a
   separately trained and validated model, not merely a new scoring function.

2. **Supply the dispensing records.** `MedicationDispense` and
   `MedicationAdministration` are now read (`whenHandedOverDay` / `effectiveDay`,
   `daysSupply`), and they are what make `realized` differ from `assigned` and
   adherence a measured proportion of days covered rather than a default of 1.0.
   Without them adherence is an assumption. Their presence alone does not
   identify ITT, per-protocol or as-treated effects. Current holdout outputs are
   policy-matching Hajek and descriptive summaries. A cross-arm substitution is flagged as a switch; a
   within-class one (etanercept against an adalimumab order) is not, because the
   arm is what the model reasons about.
3. **Four confounders are unadjusted.** `data/dag.py` derives the adjustment
   set from the edge list by the backdoor criterion and splits it by what the
   estimator bases carry: `age`, `gender`, `steroid_use` and
   `comorbidity_burden` end up in `unmodelled_confounders`, reported as a
   warning on every patient. The model's set does not satisfy the backdoor
   criterion and will not until those covariates are ingested and put in a
   basis.
4. **Comorbidity and CV risk.** The JAK boxed warning (MACE, VTE, malignancy)
   is in the knowledge base but nothing in the feasible set reads a
   cardiovascular history, because no such field is ingested.
5. **Concomitant medications are recognised by token, not by code.**
   `arms.CONCOMITANT_TOKENS` matches prednisone, methylprednisolone,
   dexamethasone and the rest by substring. A steroid recorded under a name the
   list does not carry becomes a treatment-line event and a phantom decision
   point. A real deployment maps these from RxNorm or ATC rather than free text.


## 4. What a first *live* cohort must supply

`training.deployment_readiness()` reports `live_data: False` and no code change
clears it honestly — a held-out split of the cohort the model was fit on is not
live data, however good the numbers on it look. This section is what would clear
it, and every figure here is read from the code rather than chosen, so
`tests/test_docs.py` can fail when the two part.

### 4.1 What "live" has to mean

Prospectively collected from the population the model would serve, with the
model's output **not** influencing the arm chosen. That last clause is the whole
point of the silent rung: once a recommendation can change a prescription, the
record stops being an observation of the behaviour policy and the propensity
model is estimating something else.

### 4.2 How large, and the honest answer is low thousands

The SILENT gate needs the **regime's own** value identified, not the
per-decision one — `MIN_OPE_EFFECTIVE_SAMPLE` is **30**. At the deployed
`COHORT_SIZE` of 400 trajectories (280 training, 120 evaluation) the regime
reaches an effective sample of **14.6**, and only 3 of 120 holdout trajectories
follow the regime to the end.

Two independent prices, both extrapolations beyond what has been measured:

* **~1,258 trajectories** to keep today's evaluation precision *and* add a final
  test whose regime value is identified (`cli power`, `final_test_feasibility`).
* **~9,945 trajectories, with draws spanning 5,197 to 18,445**, to bring
  abstention to 30% (`cli power`; the range is what redrawing the training
  cohort does, see invariant 78). This figure is extrapolated nine times beyond
  the largest size measured and moved six-fold when the minimum-benefit rule
  changed from a point gap to a simultaneous lower bound — read it as an order
  of magnitude, and re-run the command rather than quoting it.

They agree on the order of magnitude, which is the useful part: a first cohort
of a few hundred patients does not clear the statistical gate, however clean it
is.

### 4.3 What the SILENT gate actually reads

Seven keys, and each can close the gate alone:

| key | comes from |
| --- | --- |
| `ope_effective_sample_size` | the held-out split |
| `sequential_ope_effective_sample_size` | the held-out split — the binding one |
| `ope_improvement_lower` | the held-out split |
| `calibration_passed` | the held-out split |
| `blip_basis_unflagged` | the specification test, run on every fit |
| `independent_final_test` | a locked patient-disjoint set untouched by selection and calibration; absent in this build |
| `live_data` | **a fact about provenance, not a measurement** |

### 4.4 What shadow mode needs, and what a simulation cannot give

The SHADOW gate reads `safety_events` and `concordance`. Both are **built and
measured** — `cli audit` reports `safety_guarantee_violations` and
`retrospective_concordance` — and both are deliberately **withheld** from
`deployment_readiness()`, because what they measure is not what the gate means:

* `safety_events` means no patient was harmed while the model ran beside
  clinicians. What is measured is whether Layer 4's own guarantee held on
  simulated records.
* `concordance` means agreement with clinicians. The reference available here is
  the simulator's behaviour policy, which the agent is built to beat, so a
  `>= 0.5` bar against it would block a correct system.

A live cohort supplies the first directly (adverse events recorded against
patients the model was silently scoring) and the second directly (the arm a
clinician chose, against what the model would have said). Neither needs new
statistics — they need a deployment.

### 4.5 What must be ingested before the causal claim holds

Four confounders are in the DAG and in no estimator basis, so
`minimal_backdoor_set` reports them as unadjusted on every patient: **`age`,
`comorbidity_burden`, `gender`, `steroid_use`**. The adjustment set does not
satisfy the backdoor criterion until these are both *ingested* and *placed in a
basis* — ingesting them alone changes nothing. Demographics are also what a
fairness assessment would slice on, and nothing in this package computes one.

Dispensing records (§3.2) are another structural gap: without them adherence
is an assumption; causal adherence estimands require a separate protocol.

### 4.6 Every observation needs a date, and the simulator hides why

Carry-forward here is unbounded and deliberately so — a serostatus drawn once
and never repeated should be carried, not dropped. What that makes load-bearing
is the **measurement date**, which Layer 1 discarded until `feature_days` was
added: an ALT drawn 9,000 days before the decision satisfied the feasible set's
presence check and produced a clean recommendation with no flag (invariant 81).

Every simulated observation is written fresh at each visit, so on this cohort
every covariate reaching the latest stage is **0 days old** — min, median and
max over 60 patients. A real extract is not like that, so the requirement is
easy to overlook precisely because the fixture never exercises it:

* every `Observation` must carry an `effectiveDateTime` / `effectiveDay`. An
  observation with no date is not treated as current — `_stale_safety_labs`
  raises on unknown age exactly as it does on excessive age, because "we do not
  know when this was drawn" and "this was drawn too long ago" are different
  facts with different repairs, and neither may read as satisfied.
* `SAFETY_LAB_MAX_AGE_DAYS` (90) is an **illustrative placeholder**, not a
  measured constant. It cannot be derived from this cohort, since no bound in
  any plausible range fires on it. It needs a clinician's answer, and
  `BLOCK_ON_STALE_SAFETY_LAB` stays False until it has one.

See `docs/OPEN_CLINICAL_DECISIONS.md` §2.

### 4.7 The medication list has to reconstruct into stages

Layer 1 rebuilds the treatment history from dates and drug names, and
`stage_index` is what decides the remaining horizon `q_values` divides by
(invariant 9). Three ways a real extract corrupts that, two of which used to
be accepted silently (invariant 85):

* a **stop day before its start day** is refused. An impossible duration is
  invariant 13's case, like a DAS28 of -5.
* a **duplicated resource** is refused. Repeating one `MedicationRequest`
  reconstructed as an extra decision point, which moved the horizon and the
  stage block the blip was read from, with no diagnostic anywhere.
* **overlapping treatment lines** are *warned*, not refused. Combination and
  concomitant therapy overlap legitimately; only two *line* treatments running
  at once trouble a one-arm-per-stage regime. Whether a real extract should be
  refused for it is a clinical question, not a technical one.

Order does not matter — the adapter sorts — and a completed line with no stop
day is legitimate, since the builder derives the end from the next start. Both
are scored as controls so the refusal figures mean something.
