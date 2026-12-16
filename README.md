# TreatmentRx

## Research review · 15 December 2026

[Study E5q](breast_patient_agent/docs/STUDY_E5Q_RESULTS_20261215.md)
traced early gains and later displacement on 1,440 archived synthetic
policy paths. The [recovery and month-6 analysis](breast_patient_agent/docs/STUDY_E5Q_EARLY_RESULTS_20261215.md)
compares who lost later access and how changing the training data affected
priority. Keep the original allocation for research and hold fresh cohorts.

[Study E5p](breast_patient_agent/docs/STUDY_E5P_DEVELOPMENT_RESULTS_20261215.md)
tested month-6 priority and four transfers of 100 reassessment slots.
Removing early slots increased simulated progression by month 12 in both
recovery groups. No schedule met the net target in both services.

[Study E5o](breast_patient_agent/docs/STUDY_E5O_DEVELOPMENT_RESULTS_20261214.md)
halved month-18 forecast error on fixed protected assignments. The larger
training fit and wider search together improved simulated outcomes, but
neither service reached the 0.001 net target. This motivated E5p.

The [Study E5n solver evaluation](breast_patient_agent/docs/STUDY_E5N_DEVELOPMENT_RESULTS_20261213.md)
found feasible protected schedules at all three visits on 40 archived
synthetic cohorts. Neither rule reached the required 24-month net gain in
both services, so the 20 new cohorts remain unused. E5o investigated the
forecast and search questions raised by this result.

The [Study E5m function-based access experiment](breast_patient_agent/docs/STUDY_E5M_DEVELOPMENT_RESULTS_20261213.md)
reduced simulated progression in both recovery groups versus oldest first.
It missed the net benefit threshold and lost benefit compared with E5h.
These findings motivated E5n's search under the same protections.

The [Study E5l reassessment experiment](breast_patient_agent/docs/STUDY_E5L_DEVELOPMENT_RESULTS_20261213.md)
found that scheduling at all three visits contributed to the slow-recovery
access gap. In 20 fresh synthetic cohorts, switching month 6 to oldest first
improved reach but increased overall progression relative to E5h. Slow-group
progression remained above oldest first in both services. Keep confirmation
on hold and test whether observable function can guide access protections.

The [Study E5k repeated-trajectory experiment](breast_patient_agent/docs/STUDY_E5K_DEVELOPMENT_RESULTS_20261213.md)
found that repeating 20 futures per cohort narrowed the E5i–E5j discrepancy.
Both month-6 changes reduced average simulated progression relative to E5h.
An exploratory analysis found lower reach and more advanced outcomes among
agents with a hidden slow-recovery trait under E5h and E5j versus oldest first.
Investigate this difference before changing the allocator or confirming a policy.

The [Study E5j midpoint experiment](breast_patient_agent/docs/STUDY_E5J_DEVELOPMENT_RESULTS_20261213.md)
passed its month-6 feasibility replay. Across 20 fresh synthetic cohorts, the
midpoint showed no clear progression benefit over E5h and reduced mean function
and net benefit. Keep confirmation on hold and test forecast reliability using
repeated downstream simulations of the same queues.

The [Study E5i factorial experiment](breast_patient_agent/docs/STUDY_E5I_DEVELOPMENT_RESULTS_20261213.md)
showed the largest progression reduction at month 6. Switching only that visit
from E5h to E5d yielded 61 fewer advanced outcomes and 117 more sustained
declines in 200,000 simulated patients. No schedule passed every criterion.
Keep oldest reports first and test partial month-6 protection in replay.

The [Study E5h report](breast_patient_agent/docs/STUDY_E5H_DEVELOPMENT_RESULTS_20261213.md)
shows 94 fewer sustained declines than full E5f in 200,000 paired simulated
histories. The protected policy cleared the base net benefit threshold but
missed progression requirements. Keep oldest reports first as the research
reference and isolate when E5d gains its progression advantage.

The [Study E5g timing experiment](breast_patient_agent/docs/STUDY_E5G_DEVELOPMENT_RESULTS_20261212.md)
found that switching to E5f at month 12 increased sustained functional decline
by 3.95 per 10,000 simulated patients on average. The month-6 effect was
uncertain. Joint protection missed the full decision rule. Keep oldest reports
first as the reference and test a more focused month-12 policy.

The [Study E5f results](breast_patient_agent/docs/STUDY_E5F_DEVELOPMENT_RESULTS_20261212.md)
show that broader search resolved 198 of 207 early E5e fallbacks on archived
queues. On new simulated patients, E5f cleared the net benefit threshold but
missed the progression and sustained-decline requirements. Keep oldest reports
first as the research reference and test whether E5d's disease control and
E5e's protection against functional decline can be preserved together.

The [Study E5e comparison](breast_patient_agent/docs/STUDY_E5E_DEVELOPMENT_RESULTS_20261212.md)
found fewer sustained functional declines than E5c and E5d in all 20 paired
synthetic cohorts. Advanced disease was more frequent than under either policy.
Retain oldest reports first as the research reference and investigate allocation
constraints at the first two return visits.

The [Study E5d development comparison](breast_patient_agent/docs/STUDY_E5D_DEVELOPMENT_RESULTS_20261212.md)
preserved reassessment access across age, comorbidity and fitness groups. E5d reached
more simulated patients than E5c at the same workload, with lower average net benefit.
Progression and sustained functional decline remain unresolved. Keep oldest reports
first as the research reference.

The [E5b decision memo](breast_patient_agent/docs/STUDY_E5B_DECISIONS_20261212.md)
and [E5c development results](breast_patient_agent/docs/STUDY_E5C_DEVELOPMENT_RESULTS_20261212.md)
cover the function requirement, single-site workflow and minimum worthwhile gain.
The new policy improved mean simulated function and net benefit but missed the
progression criterion. Keep oldest reports first as the research reference.

The [Study E5b comparison](breast_patient_agent/docs/STUDY_E5B_DEVELOPMENT_RESULTS_20261212.md)
found less simulated advanced disease under a progression constraint than under
oldest reports first. Only the half-request budget also showed a clear net gain.
Mean function fell slightly at both budgets. The [workflow audit](breast_patient_agent/docs/E5B_WORKFLOW_DATA_20261212.md)
identifies the oncology timestamps needed before confirmation.

The [Study E5 development study](breast_patient_agent/docs/STUDY_E5_DEVELOPMENT_RESULTS_20261212.md)
compares reassessment strategies at matched workloads. Prioritizing estimated benefit
outperformed random allocation at one request per patient. Prioritizing the oldest
reports produced less simulated advanced disease than the benefit-based strategy.

The [Study E4 development results](breast_patient_agent/docs/STUDY_E4_DEVELOPMENT_RESULTS_20261212.md)
show why improved disease-state prediction did not ensure better treatment choices.
The guarded policy missed its progression limit. Timely information was the strongest
comparator under the synthetic delay assumptions.

The [exploratory follow-up](breast_patient_agent/docs/FOLLOWUP_RESULTS_20261212.md)
compares advice timing at matched workloads, tests six observation and tolerance scenarios,
and separates action learning from simulated patient choice.

The [100-cohort Study E1 confirmation](breast_patient_agent/docs/STUDY_E1_CONFIRMATION_RESULTS_20261212.md)
found a benefit from timing learned advice in S1. Evidence for learned action selection was inconclusive.
The simple rule offered at every two-option visit remained the highest-scoring practical comparator.

The [project review](docs/TREATMENTRX_PROJECT_REVIEW_20261212.md) summarizes the December results and limitations.
The [Study E1 development pilot](breast_patient_agent/docs/STUDY_E1_DEVELOPMENT_PILOT_20261212.md)
separates treatment selection from recommendation timing across 20 simulated training cohorts.
The [data audit](breast_patient_agent/docs/REAL_DATA_SOURCES_20261212.md) identifies which breast cancer records could inform later simulations.

## Earlier research checkpoint (2026-10-25)

The learned Stack-11 study is complete: 1,680 datasets, four of eight hypotheses
passed, original statistical gate failed, and two unresolved numerical flags.
See [results and status-reporting correction](docs/TERMINAL_STACK_LEARNING_RESULTS_20261023.md).
The [sharing-target clarification](docs/SHARING_TARGET_CLARIFICATION_20261023.md)
distinguishes shared immediate effects from shared continuation-value contrasts.
A separate [matched-policy diagnostic](docs/TERMINAL_STACK_DIAGNOSTIC_PROTOCOL_20261023.md)
measures validation-score error and full-refit shifts without changing the learner
library, selection rule, serving behavior or completed studies.
Its [eight-cohort results](docs/TERMINAL_STACK_DIAGNOSTIC_RESULTS_20261023.md)
suggest score error is the larger issue, but retain an inconclusive status because
two cohorts miss the prespecified evaluation-precision budget.

A new [precision and fixed-policy score-audit protocol](docs/TERMINAL_SCORE_AUDIT_PROTOCOL_20261023.md)
keeps those studies frozen: 32,000 assessment particles, independently audited
scores, retained policy/FQE checkpoints, and a conditional fixed-bank noise
experiment. It changes no learner or serving rule.
The [completed results](docs/TERMINAL_SCORE_AUDIT_RESULTS_20261023.md) pass all
eight assessment budgets (maximum paired MCSE 0.000989). After a documented
process interruption, the unfinished audit was recovered separately using the
same frozen fits and seeds. Independent score error is smaller in all four
worlds; a smaller candidate bank reduces optimism but also loses test value in
three worlds. Next: matched-role scoring and one regularized FQE comparison,
not another policy-library expansion. All 14576 files pinned before recovery
remain unchanged. This is a qualified development diagnostic, not superiority
or clinical validation.

## Active application focus: breast cancer (research preparation)

The [longitudinal breast-data search](docs/BREAST_LONGITUDINAL_DATA_CATALOG_20261020.md)
identifies GENIE BPC, MSK-CHORD, specific trial products and other resources with
links/access limitations. The [released-field audit](docs/BREAST_SOURCE_FIELD_AUDIT_20261020.md)
maps GENIE and MSK-CHORD fields to eligibility, treatment, outcome and timing requirements.
The 18 retired brain/CNS acquisition files and their cleanup archive were
permanently deleted at the user's request; their checksum receipt remains.
Future downloads default to breast only.

The [breast-focused implementation protocol](docs/BREAST_FOCUS_PROTOCOL_20261020.md)
and [source feasibility matrix](docs/BREAST_DATA_FEASIBILITY_20261020.md) narrow new
application work to one breast-cancer decision. The clinical population, actions,
endpoint and cohort access still require review. A research-only decision-record
audit and a fictional one-decision policy fixture are implemented; neither is a
trained breast-cancer model. RA serving and all prior evaluations remain intact.
The generic terminal research track below remains a methods benchmark.

The [breast-focus engineering screen](docs/BREAST_FOCUS_IMPLEMENTATION_RESULTS_20261020.md)
completed 80 fictional datasets without failures. Voting matched selected-single
in 78/80; one weak-support refit lost value. This establishes neither ensemble
superiority nor breast-cancer efficacy. Clinical fitting remains blocked on the
reviewed question, suitable data and governance.

## Current primary research track: terminal-outcome policy ensembles

The [2026-10-17 protocol](docs/TERMINAL_ENSEMBLE_PROTOCOL_20261017.md) studies
four treatment decisions at months 0/6/12/18 to maximize a continuous benefit
biomarker at month 24, initially without missingness or death. Seven Q learners
(shared, unshared, partially pooled, nonlinear and random forest) feed a weighted
vote learned from patient-level out-of-fold sequential policy value. Its exact
optimal-value reference is separate from training; independent rollout compares
the fitted ensemble with each learner, selecting one learner, equal voting and
fixed strategies. It is a research policy, not the clinical serving path.
The [completed pilot](docs/TERMINAL_ENSEMBLE_PILOT_RESULTS_20261017.md) finishes
120 datasets without failed fits but does not demonstrate an advantage over
selecting one learner. The frozen independent evaluation completed 240 datasets
without failures and met its numerical/precision checks, but did not establish
ensemble superiority over selecting one learner. Its [results](docs/TERMINAL_ENSEMBLE_INDEPENDENT_RESULTS_20261017.md)
retain all six scenarios; the
[implementation record](docs/TERMINAL_ENSEMBLE_IMPLEMENTATION_20261017.md) links
its live status and verification evidence.

The separate [ensemble revision protocol](docs/TERMINAL_ENSEMBLE_REVISION_PROTOCOL_20261017.md)
preserves that frozen evaluation. It adds simulation-only headroom diagnostics,
repeat-cross-fitted stability regularization, and honest backward vote/contrast
learning under common continuation policies. These are research comparisons,
not serving changes or established improvements. Each revision study records its
own source snapshot, patient-level audits and disjoint seeds.
The [revision evaluation](docs/TERMINAL_ENSEMBLE_REVISION_RESULTS_20261017.md)
reports all 224 revision datasets completed without failures, including the
160-dataset independent screen. All 1,375 regression tests passed. Regularized
global voting does not establish superiority over selecting one learner.
Backward contrast gains +0.0932 benefit units (MCSE 0.0131) in the stage-specialist
world, with losses in the other seven worlds. This motivated a controlled study
of continuation regression and sample allocation, followed by selection among
complete global and stage-adaptive policies.

Those priorities are implemented in the separate
[mechanism and nested-selection study](docs/TERMINAL_MECHANISM_IMPLEMENTATION_20261018.md).
It adds matched-core controls, a richer continuation nuisance, rotated honest
splits and outer validation of entire candidate procedures. Its
[completed results](docs/TERMINAL_MECHANISM_RESULTS_20261018.md) cover 32 mechanism,
16 development and 80 independent datasets, with zero recorded fit failures;
all 1,393 regression tests passed. A reference-only precision repair preserved
all learned-policy values. Rotation gains +0.1092 (MCSE 0.0198) over selected-single
in stage specialists, while the primary selector gains +0.0502 (0.0232) and does
not establish consistent superiority. Selection stability, not more nonlinear
terms alone, is the next priority. Existing studies and serving remain unchanged.

The [selection-stability follow-up](docs/TERMINAL_SELECTION_RESULTS_20261018.md)
now separates validation-score error from full-cohort refitting using exact
retained fold policies and an independent score audit. Its 16-cohort diagnostic
and separately frozen 24-cohort independent comparison completed on 2026-10-19
without failures. Consensus reduces harmful policy switches from 4/24 to 2/24;
stage-specialist mean gain is +0.0849 versus -0.0447 for the matched original
selector. The two-SE rule avoids observed losses but rejects a useful gain.
Three cohorts per world do not establish superiority; large backward-refit
shifts remain a priority. All 1,408 regression tests passed.
The prior 162 source/protocol files and 1,090 pinned artifacts remain unchanged;
the two new modules are research-only additions, not serving changes.

The [backward-stability and score-precision screen](docs/TERMINAL_STABILITY_PRECISION_RESULTS_20261019.md)
adds independently seeded three-fit backward aggregation and regularized
fixed-policy continuation scoring. All 8 diagnostic and 16 independent cohorts
completed with passing checks. In the independent screen, observed seed/size
absolute value changes fall 38.5%/64.1%, but negative refit-change magnitude
barely improves. Richer scoring reduces aggregate contrast RMSE 25.4%, yet all
scorers make the same selections (3/16 switches, all negative gains). The
aggregate's mean gain over selected-single is -0.00055: superiority is not
established. All 1,424 tests pass and all 2,176 pinned historical artifacts are
unchanged. Next: full-patient honest scoring and persistent-role refit controls;
no default or serving promotion.

The [repeated-crossfit and persistent-role follow-up](docs/TERMINAL_CROSSFIT_ROLES_RESULTS_20261019.md)
integrates those candidates into two honest three-fold scoring repeats over all
1,000 patients, with a matched patient-ID-based internal-role ablation. It keeps
validation-score error separate from full-refit changes and measures signed
value losses and common-history action flips. All 16 fresh cohorts pass numerical
and audit checks, but the primary selector retains selected-single in all 16.
Scoring precision improves; persistent roles do not improve adverse value-change
magnitude. No superiority or default promotion follows. A post-screen guard
refuses confirmation sizing from the zero-gain pilot; all 1,442 current regression
tests pass. Six completed study stores (2,884 files) remain unchanged.

The [stage-score and outer-fold diagnosis](docs/TERMINAL_STAGE_FOLD_RESULTS_20261020.md)
implements the next priorities with exact score decomposition, own-policy
conditional controls and a fresh paired three-versus-five-fold screen. All four
development cohorts pass whole-policy numerical/audit checks, but five folds
are not uniformly better; mean selected gains are +0.02259 / -0.00296 in this
small two-world screen. Earlier conditional controls still have precision
warnings. All 1,461 tests pass and 3,229 historical files remain unchanged.
No defaults or serving behavior change. Profiling and confirmation-planning
requirements are recorded in the report; stronger conclusions need more precise
diagnostics and a separately frozen broader pilot.

The core still has no required third-party dependencies. This opt-in experiment
uses the pinned `terminal-research` extra:

```bash
python3 -m pip install -e '.[terminal-research]'
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_study --help
```

Use an isolated environment for installation. Run long studies from their frozen
source snapshot. Do not repeat completed runs to recover saved results. A pilot
is development evidence, not confirmation. The [real-data checklist](docs/TERMINAL_REAL_DATA_FEASIBILITY.md)
lists the separate data and scientific reviews still required.

Historical RA and other research results below retain their original targets;
they do not establish terminal-ensemble superiority or clinical validity.

## Estimand containment and exact-reference laboratory

The current RA path excludes immediate dWOLS from intermediate sequential Q
scores and intervals. Estimator-owned score targets now guard outcome, horizon,
information, actions and continuation; matching request metadata is insufficient.
`PolicyScoreEnsemble` uses heuristic weights, not Bayesian model probabilities.
The [exact-target protocol](docs/EXACT_TARGET_VALIDATION_PROTOCOL.md) adds a
two-stage rational reference, compatible observed-data baselines, locked
independent evaluation, failed-fit accounting and explicit fallback value.
It does not validate the legacy RA/survival references or open a clinical gate.
See the [real-data feasibility protocol](docs/REAL_DATA_FEASIBILITY_PROTOCOL.md)
for required human reviews before clinical expansion.
The [completed revision evaluation](docs/ESTIMAND_REVISION_EVALUATION_20261007.md)
reports 1,055 passing tests, 300 independent finite-world datasets and a fresh
800-patient RA diagnostic. Exact-world results do not validate the legacy RA
service; its intermediate-stage reference containment remains inadequate.

## Historical RA diagnostic priority (2026-10-08)

The new [conditional integration study and six-layer state report](docs/AGENT_LAYER_STATE_CONDITIONAL_INTEGRATION_20261008.md)
evaluates learned reward and successor distributions under the same frozen policy.
Stage-1 contrast RMSE fell 63.7% (complete follow-up) and 66.2% (retained benefit),
but operational family coverage was 85.5% and 82.5%. Sparse history cells and
shared terminal-fit convergence failures remain explicit inference blockers.
See the [prospective protocol](docs/CONDITIONAL_INTEGRATION_PROTOCOL_20261008.md).

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.integrated_continuation_study --output-dir artifacts/conditional-integration-new-run
```

Completed results are already saved; a new run is development and is not a
replacement for the archived source snapshot or reserved confirmation study.

The [matched-continuation protocol](docs/MATCHED_CONTINUATION_PROTOCOL_20261008.md)
evaluates conditional treatment contrasts under a Q policy learned on a separate
cohort and frozen by fingerprint. It compares linear and bounded terminal
regressions, repeats the full backward fit in patient bootstraps, records every
failed attempt and retains resumable raw results. Both dropout targets remain
visible. Run:

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.matched_continuation_study --output-dir artifacts/matched-continuation-v1
```

The completed [results and layer evaluation](docs/MATCHED_CONTINUATION_RESULTS_20261008.md)
show better bounded terminal estimates but unresolved earlier-stage coverage;
confirmation remains on hold.

The [priority bridge protocol](docs/PRIORITY_BRIDGE_PROTOCOL_20261007.md)
adds an explicit frozen-continuation mode to the actual Q engine, a finite-world
Q/dWOLS bridge, paired one-SE selection, optional switching-boundary continuation
terms, and new support/missingness stress screens. These options are research
experiments, not promoted serving defaults. The executable precision planner
separates small screens from a powered independent confirmation study.
The [completed priority evaluation](docs/PRIORITY_IMPLEMENTATION_RESULTS_20261008.md)
reports 1,084 passing tests, the actual-model bridge, and the independent
support/precision screen. One-SE selection reduced abstention costs in supported
worlds but did not repair informative-loss undercoverage; boundary augmentation
showed only tiny first-stage changes. Neither was promoted to a serving default.

The corrected full-pipeline development assessment found 74% all-pair coverage,
not validated 95% inference. The [stage-specific target diagnostic](docs/TARGET_ALIGNMENT_DIAGNOSTIC.md)
compares individual members, fixed/learned weights, and a conditional frozen
continuation control without changing clinical gates. Historical fixed-probe
figures below are not full-pipeline coverage claims. See the
[baseline manifest](docs/PRIORITY_BASELINE_20261003.json) and
[oncology review decision sheet](docs/ONCOLOGY_REVIEW_DECISION_SHEET.md).
The [completed diagnostic results](docs/TARGET_ALIGNMENT_RESULTS.md) show nearly
identical equal/learned-weight decisions and persistent nonterminal reference
bias at both cohort sizes.

The user has now selected total patient benefit as the direction for a separate
synthetic research profile. The [patient benefit protocol](docs/PATIENT_BENEFIT_PROTOCOL.md)
implements a three-stage target, separate clinical and observation processes,
frozen feasible continuation, aligned outcome models, observed-data contrast
selection, and stochastic reference evaluation. This is not clinical approval
or a replacement for the RA service. Clinical release remains disabled.
The [completed development results](docs/PATIENT_BENEFIT_RESULTS.md) retain
observational support failures and show persistent first-stage error. Target
alignment is implemented; calibrated treatment-effect inference is not claimed.

The [assignment and continuation revision](docs/BENEFIT_STABILITY_PROTOCOL.md)
adds observed-label development selection of assignment features and ridge,
an independent calibration audit, and cross-fitted augmentation of missing
continuation values. Run
`PYTHONPATH=src python3 -m treatmentrx.feedback.benefit_stability` for the paired
three-method development screen. Neither this experiment nor its bootstrap
intervals authorize clinical recommendations.
The [paired revision results](docs/BENEFIT_STABILITY_RESULTS.md) show lower
first-stage error with augmentation, but observational assignment/bootstrap
stability remains unresolved. A favorable independent probability audit is
not a certificate of support for later refits.

## Dose-aware research profile

The opt-in dose workflow now includes 16 algorithm/feature specifications,
exact dose actions, safety-constrained learning, patient-grouped policy selection,
locked-test evaluation and an executable HTML case study. It is synthetic only;
the existing class-level RA service is not silently replaced. See
[implementation and remaining validation gates](docs/DOSE_AWARE_WORKFLOW.md).

The next milestone adds a separately split, frozen-continuation uncertainty
study with seven synthetic stress scenarios, simultaneous dose contrasts, and
explicit coverage, error and abstention measurements. See the
[study design](docs/UNCERTAINTY_VALIDATION.md) and
[measured results](docs/UNCERTAINTY_VALIDATION_RESULTS.md). Its experimental inference does
not unlock the dose-serving review gate or authorize clinical use.

The [v2 inference revision](docs/UNCERTAINTY_REVISION_V2.md) compares fixed
linear, nonlinear and measured-modifier inference bases on fresh paired
datasets and quantifies dose-specific counts and local overlap across a
sample-size/prescribing-frequency grid. This remains synthetic research.
The [completed v2 results](docs/UNCERTAINTY_REVISION_V2_RESULTS.md) show improved
modifier handling but remaining undercoverage and dose-level support limits.

The [v3 validation protocol](docs/UNCERTAINTY_V3.md) adds development-only
selection between lean and expanded modifier models, a stress-scenario
sample-size study, an overlap-screen audit, and a larger locked assessment.
The [completed v3 results](docs/UNCERTAINTY_V3_RESULTS.md) show that the
prespecified research criteria fail, principally from first-stage contrast
bias and weak dose support; clinical authorization remains disabled.

The [continuation-value redesign](docs/SEQUENTIAL_VALUE_REDESIGN.md) adds
cross-fitted corrected continuation targets and first-stage spline/modifier
models, selected by held-out sequential-value loss. Policy learning, model
selection, inference and final evaluation use separate patient partitions.
Run `PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_revision`
for its paired development diagnostic; it does not establish clinical readiness.
The [development results](docs/SEQUENTIAL_VALUE_RESULTS.md) report a small
modifier-error improvement, no consistent overall accuracy gain, and substantial
nuisance-fit/overlap failures at smaller sample sizes.

The [stabilization revision](docs/SEQUENTIAL_STABILITY.md) adds a 14-term
modifier-interaction candidate and partial pooling of terminal dose regressions.
`PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_stability` compares
these changes with the previous procedure on fresh paired synthetic datasets.
The [completed ablation](docs/SEQUENTIAL_STABILITY_RESULTS.md) found no increase
in usable inference; propensity estimation and conditional first-stage coverage
remain development priorities.

The [assignment/profile revision](docs/ASSIGNMENT_PROFILE_CHECKS.md) selects
assignment regularization and probability scaling on development labels, then
checks local first-stage contrasts using a separate audit partition. Lack of
precision or support forces review; passing is not proof of pointwise coverage.
Run `PYTHONPATH=src python3 -m treatmentrx.feedback.assignment_profiles`
for a fresh paired development comparison. No clinical gate is changed.
The [completed results](docs/ASSIGNMENT_PROFILE_RESULTS.md) show better selection
availability in two small cells, unchanged family coverage, and insufficient
local audit support for every first-stage profile.

The [dose-contrast selection and error-decomposition revision](docs/CONTRAST_SELECTION.md)
adds an opt-in `selected_contrast` research selector and simulator-only
transition/terminal/residual error accounting. Run
`PYTHONPATH=src python3 -m treatmentrx.feedback.contrast_revision` for the
fresh paired comparison; independent audits and clinical gates are preserved.
The [completed contrast-selection results](docs/CONTRAST_SELECTION_RESULTS.md)
show identical selections in this fresh small study; the error decomposition
points to residual-function estimation as the next development priority.

The [prospective audit-sizing and switching-boundary revision](docs/AUDIT_SIZING_AND_BOUNDARIES.md)
adds explicit correct/biased simulation controls for independent audit size,
followed by a learned-transition continuation candidate. Run
`PYTHONPATH=src python3 -m treatmentrx.feedback.profile_audit_sizing` first, then
`PYTHONPATH=src python3 -m treatmentrx.feedback.switching_revision`.
The second command requires a completed sizing report; audit outcomes never
select its outcome models, and clinical authorization remains disabled.
The [completed sizing and boundary results](docs/AUDIT_SIZING_AND_BOUNDARY_RESULTS.md)
selected 61,440 as the smallest tested control-qualified additional audit size
in two synthetic scenarios. The augmented library substantially improved
modifier-scenario contrasts, while selection alignment, local bias and rare-dose
support remain unresolved; this is not a real-cohort sample-size prescription.

```bash
PYTHONPATH=src python3 -m treatmentrx.cli regimens --output artifacts/dose_case_study.html
```

A research-stage clinical decision-support agent for **sequential** treatment
decisions in rheumatoid arthritis. It estimates the value of each next-step
therapy from a patient's longitudinal history, reports how confident it is,
enforces safety in code, and explains itself from the model rather than around
it.

The [latest six-layer review](docs/CLAUDE_CHANGE_REVIEW.md) covers safety-lab
provenance, the current lower-bound decision rule, subgroup abstention, and the
[draft email to the biostatistics professor](docs/PROFESSOR_EMAIL.md).

**Research scaffolding, not a medical device.** Nothing here is clinically
validated, and the synthetic cohort is a test fixture, not evidence.

The current research decision rule first checks composite-action feasibility,
then requires the smallest simultaneous lower confidence bound against every
feasible alternative to exceed the care-goal minimum-benefit threshold. It does
not silently replace an infeasible top-scored arm. Missing contrasts, failed
outcome calibration, and the current out-of-support screen route to review;
hard safety failures block. On the baseline simulated site this stricter rule
abstains for 90% of cases (108/120 in `cli audit`, after correcting synthetic
requests to use observed decision points within the fitted horizon). The thresholds and the
support screen are not clinically validated. Historical experiments below
describe the decision rule in force when each was measured; rerun their CLI
commands before treating any older rate as current.

```bash
PYTHONPATH=src python3 -m treatmentrx.cli demo
```

```bash
PYTHONPATH=src python3 -m treatmentrx.cli evaluate
```

```bash
PYTHONPATH=src python3 -m treatmentrx.cli inference
```

```bash
PYTHONPATH=src python3 -m treatmentrx.cli audit
```

```bash
PYTHONPATH=src python3 -m treatmentrx.cli power
```

```bash
PYTHONPATH=src python3 -m treatmentrx.cli subgroups
```

```bash
PYTHONPATH=src python3 -m treatmentrx.cli transfer
```

```bash
PYTHONPATH=src python3 -m treatmentrx.cli serve
```

The service exposes `GET /capabilities`. By default it lists only
`breast_cancer`, registered closed: a breast record receives a typed 422
response listing the gates still open, and any other diagnosis, RA included, is
unsupported. Nothing is scored by another disease's model as a fallback.
`serve --legacy-ra` serves the legacy RA reference workflow instead.

It also exposes `GET /biomarkers`, `POST /trial/precision`, and
`POST /trial/power`. These are deliberately separate from `/recommend`:
the precision route estimates a complete-case randomized contrast, not a
verified ITT effect, and cannot publish an individualized recommendation. No
frozen biomarker artifact is registered by default; callers cannot certify one
by setting a request flag.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

```python
from treatmentrx import TreatmentRxOrchestrator
from treatmentrx.demo_data import sample_ra_bundle

# The default agent targets breast cancer only and refuses this RA record;
# the legacy reference workflow scores it.
recommendation = TreatmentRxOrchestrator.legacy_ra().run(sample_ra_bundle())
```

Pure Python 3.9, zero third-party dependencies.

**What to feed it:** [`docs/INPUT_DATA.md`](docs/INPUT_DATA.md) — the FHIR subset
the adapter reads, the observation codes with their units and plausible ranges,
which six of them actually reach the estimators, what gets a record rejected, and
the separate and much larger contract a *training* cohort has to satisfy.

**What must happen before clinical use:**
[`docs/VALIDATION_PROTOCOL.md`](docs/VALIDATION_PROTOCOL.md) records the draft
estimand, real-data, independent-test, shadow-study, and biomarker gates. It is
not a signed protocol or evidence of clinical readiness.

Three things a deployment supplies rather than inherits, each a seam with a
measured default: the **endpoint** (what a stage's outcome is), the **units**
(checked and converted, not assumed), and the **propensity** (fitted from the
data, never read off a generator).

Selecting a measured EULAR endpoint does **not** make the synthetic serving
model valid for that outcome. The current estimators reject measured or
fallback-derived history outcomes; a clinically meaningful endpoint requires a
new fit and external validation on matching real data.

## Architecture

Six layers, one direction. The order is load-bearing: safety runs before any
language is generated, and feedback runs last and cannot change the answer.

```text
FHIR bundle
  ↓  treatmentrx.diseases      resolve an explicit disease definition (fail closed)
  ↓  treatmentrx.scientific    pin dtr_research mode + a versioned estimand
  ↓  treatmentrx.data          Layer 1  → PatientState
  ↓  treatmentrx.estimation    Layer 2  → RegimeEstimate[]
  ↓  treatmentrx.decision      Layer 3  → Decision
  ↓  treatmentrx.safety        Layer 4  → SafeDecision
  ↓  treatmentrx.agent         Layer 5  → Recommendation
  ↓  treatmentrx.feedback      Layer 6  → FeedbackReceipt
```

| Layer | Does | Key modules |
| --- | --- | --- |
| **0 Simulation** | Multi-stage cohort with known blips, confounded assignment, informative dropout and irregular visits — plus a FHIR exporter so simulated patients re-enter through Layer 1 | `simulation/` |
| **1 Data** | FHIR ingestion, RA data contract, stage construction, irregular timing, switching/rescue capture, belief filtering over latent disease activity, competing risks, causal DAG identifiability, leakage guards | `data/` |
| **2 Estimation** | Four treatment-regime estimators over one arm menu, one scale, one training split; two of them serve | `estimation/` |
| **3 Decision** | Bayesian model averaging, four-type uncertainty, held-out calibration, competing-risk and belief adjustment, goal-conditioned thresholds, blip explainability, contrast testing | `decision/`, `estimation/inference.py` |
| **4 Safety** | Composite-action feasible set, hard clinical rules, delayed-toxicity detection | `safety/` |
| **5 Agent** | PHI-minimised context, episodic memory + guideline RAG, three explanation agents | `agent/` |
| **6 Feedback** | Policy-matching Hajek and descriptive holdout summaries, switching-aware OPE, validation ladder, override governance | `feedback/` |

The six-layer sequence is reusable across diseases, but its clinical contents are
not. `diseases.py` binds one disease to its contract, treatment vocabulary,
endpoint, DAG, model family, safety policy and knowledge base. Breast cancer is
the only target and is registered closed; it cannot score until its protocol,
data and safety gates are met and a workflow exists. RA is kept as the legacy
reference implementation (`DiseaseRegistry.legacy_ra()`).

## Scientific modes and biomarkers

Three typed modes prevent one analysis from borrowing another's claims:

- `dtr_research` is the only mode allowed to enter the patient recommendation
  workflow.
- `randomized_trial` compares an unadjusted continuous-outcome analysis with a
  frozen-prognostic-score-adjusted analysis.
- `biomarker_research` describes outcome prediction and carries no treatment
  authority.

Every estimator emitted by the serving path carries the same estimand
fingerprint; model averaging fails if fingerprints disagree. Frozen biomarker
artifacts fail closed on endpoint, horizon, reference treatment, disease, site,
platform, missing inputs, or post-decision feature timestamps. A prognostic
artifact is prohibited from claiming treatment-effect-modifier authority.

## The estimation layer

Four estimators are fit once per process on the same seeded training split and
scored on the same held-out split. **Two of them serve patients**
(`training.SERVING_ENSEMBLE`); the other two are the endpoints of the
shared-versus-stage-specific axis, kept as comparators for `stability`,
`misspecification` and `coverage`. Why only two serve is the subject of
"Only estimators that estimate the same quantity may be averaged" below.

| Method | What it is | Serves? |
| --- | --- | --- |
| **Q-Pooled** | A shared blip level plus per-stage deviations, only the deviations penalized. `pooling_ridge` interpolates between the two rows below | yes |
| **dWOLS-Shared** | Doubly-robust weighted blip regression, each arm fit one-vs-reference | yes |
| Q-Shared + Penalized | Ridge-penalized Q-learning, blip parameters shared across every stage, fit by backward induction on pseudo-outcomes | comparator |
| Stage-Specific Q-learning | Same machinery, an independent blip per stage | comparator |

The two serving estimators are kept different on purpose: Q-learning is an
outcome-model method and dWOLS is doubly robust, so they fail in different ways.
Averaging them is only *informative* because of that — and only *valid* because
they estimate the same quantity, which is the condition the shared-blip fit
fails.

`Q-Shared` and `Stage-Specific` were never two models so much as two settings of
one shrinkage parameter, which is what `Q-Pooled` makes explicit: `psi_{j,a} =
psibar_a + delta_{j,a}`, with only the per-stage deviations penalized, so
`pooling_ridge → ∞` recovers the shared fit and `→ 0` the stage-specific one. The
interior beats both ends — terminal parameter error 0.037 against 0.047 and
0.098, and lower total blip error than either at every curvature.

`RegimeEstimate.policy_value` is the estimator's **held-out IPW policy value** —
a model-level score, not a transform of its own Q-values — so model averaging
weights estimators by out-of-sample performance. Calibration is likewise measured
on held-out patients; a patient's own outcomes are never scored against
themselves.

### What the tests actually assert

`tests/test_estimators.py` and `tests/test_inference.py` check the statistics,
not the plumbing:

- every arm's blip function is recovered under confounded assignment;
- the adjusted estimate is closer to truth than the naive contrast;
- backward induction beats an otherwise-identical myopic fit on a generating
  process with a delayed hepatotoxicity cost, and stops prescribing the
  hepatotoxic arms at stage 1;
- every learned policy beats the clinician policy that produced the data, by
  both held-out IPW and oracle rollout;
- standard errors shrink with √n, and an arm compared against itself is never
  reported as distinguishable.

### The generating process

Three decision points per patient, six arms, and three mechanisms that make the
estimation problem real rather than decorative:

| Mechanism | What it breaks | What has to handle it |
| --- | --- | --- |
| Confounded assignment | Naive arm means | Propensity weighting (dWOLS) or outcome modelling (Q-learning) |
| Delayed hepatotoxicity | Myopic policies | Backward induction |
| Informative, arm-differential dropout | Complete-case analysis | Censored-row handling and IPCW |

Dropout depends on toxicity and on response, and burdensome infusion arms are
abandoned unless they are clearly working — so retention is *differentially*
response-dependent by arm. Trajectories end early, visit intervals shorten with
disease activity, and `simulation/fhir_export.py` renders any trajectory as an
ingestible bundle, so Layer 1's timing, switching and competing-risk machinery is
finally checked against patients whose truth is known by construction rather
than against one hand-written demo.

### Uncertainty is a standard error, not a heuristic

Confidence bands come from a cluster-robust (sandwich) covariance matrix,
clustered by patient because two stages from one trajectory are correlated. The
decision-relevant quantity is the **contrast** between the top arm and the
runner-up:

```text
Separation: rituximab over IL-6 inhibitor is +0.083
(SE 0.021, 95% CI [+0.041, +0.125]) — separable at this sample size.
```

Because the winning arm is selected from six candidates, the serving decision
does not treat that post-selection top-two interval as an ordinary pointwise
95% interval. It applies a Bonferroni family-wise correction over all 15
unordered arm pairs; the same simultaneous threshold governs both the action
decision and candidate-set exclusions.

The care goal sets the minimum difference worth acting on. A recommendation
requires every eligible comparator's simultaneous **lower** interval bound to
exceed that threshold. A point-estimated gap above the bar is not sufficient.

### Where the sandwich is not enough

The sandwich treats the pseudo-outcomes as fixed data when they are themselves
estimated, so it is optimistic wherever backward induction is involved — which
with a *shared* blip is every stage, since one parameter vector is fit jointly
from every stage's rows.

The repair is an m-out-of-n bootstrap, which re-runs the entire procedure per
replicate. The ordinary bootstrap is inconsistent here: the `max` in the
pseudo-outcome is not smooth where two arms are tied, so the resample size
adapts to the measured proportion of patients sitting near such a tie.

```bash
PYTHONPATH=src python3 -m treatmentrx.cli inference
```

```text
Q-Shared + Penalized      n=280  m=191  non-regularity 0.20
Stage-Specific Q-learning n=280  m=88   non-regularity 0.61

rituximab vs IL-6 inhibitor, stage 0
  sandwich  SE 0.0062  CI [0.0239, 0.0481]
  bootstrap SE 0.0074  CI [0.0218, 0.0505]     ratio 1.20
```

The sandwich understates the interval by about 20% here. It stays the default —
it is exact at a stage-specific terminal block, it costs nothing, and most
decisions are terminal — but `training.enable_bootstrap_inference()` switches
the contrast over when an interval has to be defensible.

### Do the intervals actually cover?

Everything above about uncertainty rests on one claim nothing was testing: that a
nominal 95% interval contains the truth 95% of the time. A standard error can
shrink correctly with sqrt(n), be reported on the right scale, and still miss.

```bash
PYTHONPATH=src python3 -m treatmentrx.cli coverage --bootstrap
```

The study sweeps a six-patient grid spanning both effect modifiers and the
disease-activity range, at n=280 — the size the deployed models are fit on — and
contrasts each patient on their own true top-two arms, which is the quantity
Layer 3 reports. It used to run at a single patient, and that patient turned out
to be the best case for two of the three methods.

| interval | pooled | demo patient | worst patient | SE / spread | bias |
| --- | --- | --- | --- | --- | --- |
| sandwich, stage-specific | 91% | 92% | 85% | 0.89 | −0.002 |
| sandwich, shared blip | 28% | 74% | 0% | 0.38 | **+0.083** |
| **decision rule, correlation bound** | **95%** | — | 93% | 1.04 | 0.000 |
| decision rule, joint bootstrap (200 reps) | 93% | — | 85% | 0.94 | +0.001 |

The stage-specific sandwich is the honest one, and its remaining shortfall is
width: it reports about 90% of the estimator's actual spread, an independent
confirmation of the ~1.2 ratio the bootstrap comparison found by a completely
different route.

The shared blip's 29% is not a defect. Its estimate lands inside the span of the
true contrast across the decision points a shared psi pools over, for five of six
patients: it targets a *value-to-go* contrast, and a hepatotoxic arm's delayed ALT
cost is 0.165 per following stage — several times larger than most single-visit
contrasts in the grid. Scored against the single-visit truth, what you measure is
the estimand gap.

The decision rule is the open defect, and the reason the two rows below the fold
matter. Its intervals are wide enough everywhere (SE/spread 1.12–1.52 per patient)
and coverage still falls to 45%, because the miss is *centring*: it averages one
estimator targeting value-to-go with two targeting the single visit. Measuring the
estimators' covariance instead of bounding it — which looked like a free win at
the single patient — left the bias untouched and dropped coverage to 53%. The
conservative bound was the only thing holding coverage up, which is not a good
reason to keep it and an excellent reason not to remove it first.

### Is the bound too conservative? No, and here is the sweep that settles it

With the centring fixed, the correlation bound covered 98% at SE/spread 1.27 —
conservative, and the obvious question was whether measuring the covariance
instead would buy back interval width without losing coverage. The honest test is
to vary the one thing a percentile interval is most sensitive to:

| joint bootstrap | pooled | worst patient | SE/spread | width |
| --- | --- | --- | --- | --- |
| 25 replicates | 87% | 75% | 0.96 | 0.0607 |
| 50 replicates | 91% | 80% | 0.96 | 0.0638 |
| 100 replicates | 92% | 80% | 0.95 | 0.0653 |
| 200 replicates | 93% | 85% | 0.94 | 0.0662 |
| *correlation bound, before the covariance fix* | *98%* | *96%* | *1.27* | *0.0759* |
| **correlation bound, deployed** | **95%** | **93%** | **1.04** | **0.0663** |

Coverage climbs with the draw count **and the interval widens as it does** —
the signature of a percentile estimate stabilising, not of the method changing.
SE/spread sits at ~0.95 throughout, so the standard error was always honest; a
2.5th quantile from 25 draws is essentially the minimum, and that was the whole
shortfall.

At 200 replicates it reaches 93% pooled, within Monte Carlo error of nominal, but
**85% at the worst patient against the bound's 96%**, for only 1.15x the
narrowness. Trading 11 points of worst-patient coverage for 15% of width was
already the wrong direction for a clinical output.

**Keeping the dWOLS cross-arm covariance then closed the question outright.** The
bound's width fell from 0.0759 to 0.0663 against the bootstrap's 0.0662 — the two
intervals are now the same width to three decimals — while the bound covers 95%
pooled and 93% at its worst patient against the bootstrap's 93% and 85%. There is
no trade left to weigh: the bound is better on coverage and costs nothing on
width. It stays, on measurement rather than caution.

This study also set `DEFAULT_BLIP_RIDGE`. At 1.0 the penalty cost 0.014 of bias
on an effect of 0.088 and three points of coverage while buying 6% of variance;
at 0 the 78-parameter stage-specific fit destabilises at the sample sizes the
bootstrap resamples to. 0.25 is the best worst-case parameter error at n=88, 120
and 250 alike.

### Which stage is that 95% measured at?

```bash
PYTHONPATH=src python3 -m treatmentrx.cli coverage --stages
```

The patient grid exists because coverage at one covariate point is not coverage.
The stage index is a second axis with exactly the same property — it moves the
estimand and its standard error — and every study in `feedback/coverage.py`
pinned it at the terminal block. Nine call sites computing `n_stages - 1`. The
argument that justified sweeping the first axis was never applied to the second.

The terminal block is also the *most flattering* stage to measure at, and not by
accident: there is no future left, so a value-to-go blip and a single-visit blip
are the same number, and the two serving estimators target the same quantity
exactly. Swept, at n=280 over 40 refits of the six-patient grid:

| stage | coverage | worst | SE/spread | SE/within | bias spread | served? |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | **77.5%** | 37.5% | **0.64** | **1.13** | **0.0171** | no |
| 1 | 96.7% | 95.0% | 1.07 | 1.19 | 0.0055 | yes |
| terminal | 95.0% | 92.5% | 1.04 | 1.05 | 0.0024 | yes |

Stage 1 is at nominal. Stage 0 is not, and it is fitted, consumed by backward
induction, and **never used to score anyone**: `DataLayer.build_patient_state`
appends the pending visit, so `stage_index` is at least 1 for every patient the
pipeline sees. `coverage.SERVED_STAGE_INDICES` records that, a test checks the
pipeline still obeys it, and the row is reported rather than dropped, because what
keeps stage 0 out of reach is Layer 1's stage bookkeeping and not anything
statistical.

**Stage 0 fails on centring, not width — and the first version of this section
said the opposite.** `se_to_sd_ratio` is measured about each patient's *truth*,
so a bias that differs between patients lands in its denominator: 0.64 reads as
an interval a third too narrow. Measured about their own means the same estimates
give **1.13**, so that interval is slightly *wide*. The individual biases run
**−0.031 to +0.015** against a sampling spread near 0.013 and differ in sign, so
the pooled −0.009 cancels them away. `se_to_within_sd_ratio` and
`bias_dispersion` now separate the two, and a test asserts the width ratio stays
above 1 at every stage — because widening cannot repair a centre, and the two
defects want opposite fixes.

The mechanism is the one that motivated *Only estimators that estimate the same
quantity may be averaged*, recurring at a stage nobody swept. The ensemble
averages dWOLS's single-visit blip with Q-Pooled's value-to-go over the remaining
horizon; those coincide **exactly** at a terminal block and nowhere else, so the
bias is about half their gap — predicted −0.029 for the two seronegative patients
against −0.027 and −0.031 measured. The horizon rescaling shrinks the gap toward
the terminal block without closing it. Each member is nearly unbiased for its
*own* estimand at every stage, which is exactly the problem.

**Two scale mistakes in one study, in opposite directions.** Scored against the
*undivided* value-to-go the sweep reads 0% at stage 0 and 13% at stage 1 — pure
arithmetic, since `sandwich_contrast` divides by the remaining horizon and the
truth has to carry the same division. That one made the defect look
catastrophic. Then reading `se_to_sd_ratio` as a width ratio made it look like
the wrong *kind* of defect. Measure the denominator before believing the
quotient.

### The interval has to describe the decision

Layer 3 decides on the model-averaged Q-values, so the interval has to be for the
*averaged* contrast. It previously reported the widest of the three estimators'
intervals, which was incoherent twice over — the difference came from one model
while the decision came from the ensemble, and which model supplied it moved with
the data.

Measured end to end, that rule covered **78%** against a nominal 95%, worse than
any of its own components. Centring on the averaged contrast and bounding its
variance by the weighted sum of the component standard errors removed the
selection variability (empirical spread 0.029 → 0.013).

### Only estimators that estimate the same quantity may be averaged

Centring on the average was necessary and not sufficient. Swept across the patient
grid the averaged interval covered **74%**, and the miss was not width — its SE ran
1.12–1.52x the actual spread everywhere. It was the centre.

A shared blip is one ψ standing in for three stages of delayed effect, so its
terminal contrast is a stage-pooled compromise. Measured against the true
value-to-go contrast it runs −0.075 at stage 0, +0.009 at stage 1 and **+0.067 at
the terminal stage**, where 91% of the patients the pipeline is asked about sit
(a property of the fixture — `simulated_bundles` exports whole trajectories, so a
patient always presents at their last visit) and where the true contrasts range
0.008–0.088. Averaging it with two stage-resolved estimators put the ensemble
between two parameters. No weighting scheme repairs that; model averaging assumes
the members estimate the same thing.

Dropping it from the serving ensemble took coverage **74% → 97%** pooled and
**45% → 95%** at the worst patient, with the width essentially unchanged
(0.081 → 0.077), and cost nothing on the decision: true rollout value 2.1467 →
2.1473, oracle-arm agreement 0.888 → 0.900. Replacing the stage-specific member
with the partially pooled one took it the rest of the way, to **98% pooled and
96% at the worst patient**.

Every figure in the two paragraphs above prices a change against the interval of
the day, and the interval has since changed: keeping the dWOLS cross-arm
covariance removed 13% of the width, so the deployed ensemble now reads **95.0%
pooled, 93% at the worst patient, SE/spread 1.04**. The comparisons are what
justified the two swaps and are left as measured; the absolute figure to quote is
the one in the coverage table.

The visible consequence is more abstention — equipoise went from 41 to **85 of
120** audit patients, by way of 77 when the biased contrast was dropped, 99 once
the all-pairs correction went in, and back down as the dWOLS cross-arm covariance
removed width that was an error rather than a margin. The old contrast was biased
*away* from zero, so it manufactured separation. Patients the agent now declines
to separate have a true top-two gap of 0.026 against 0.081 for those it
recommends; the old split was 0.019 against 0.054. It recommends about half as
often and is right about it more often.

### Ignoring a covariance you can compute is not conservatism

dWOLS fits every arm one-vs-reference, so any two arms share every reference-arm
row and move together — measured over 60 refits the correlation between two arms'
blip estimates runs **+0.20 to +0.51**. The contrast standard error added their
variances as if independent, and ran **1.24×** the estimator's actual sampling
spread. With the cross term it runs **0.95×**.

`ArmFit.cross_covariance` is the usual M-estimator sandwich with a cross meat
term, `A_a⁻¹ (Σᵢ s_a,i s_b,i′) A_b⁻¹`, summed over the clusters present in *both*
fits. A patient who received only one of the two arms scores zero in the other
fit, so the whole cross term comes from the shared reference rows — which is
exactly the mechanism that correlates them. It carries the same small-cluster
correction `sandwich_covariance` applies, as the geometric mean
`√(scale_a · scale_b)`; without that it fails to reduce to the variance when the
two fits coincide, and `Var(x − x)` came out at a small positive residual instead
of zero. A test pins that identity, and it is what caught the omission.

The effect is system-wide, and all of it is recovered width rather than loosened
standards:

| | before | after |
| --- | --- | --- |
| decision-rule coverage | 98% | **95.0%** (nominal) |
| SE / actual spread | 1.27 | **1.04** |
| abstention | 78% | **67%** |
| transfer-site coverage | 97–100% | **95–97%** |

An interval that is too wide for a reason you can remove is not erring on the
safe side; it is declining to answer questions the data can answer. Here it fed
straight into the abstention rate, which is a clinical output.

### A per-decision value is not the regime's value

`evaluate_policy` walks stage-rows independently: it keeps the rows where the
policy agreed with the arm actually given, and weights by *that stage's*
propensity. For a dynamic regime that is a **per-decision** quantity. A patient
who deviated at stage 1 still contributes their stage-2 row — from a history the
regime would never have produced — and a single-stage probability is not the
cumulative product the sequential estimand requires.

`sequential_policy_value` computes the regime's own value. Reporting both is the
point; the denominators differ by a factor of three:

| | value | 95% interval | matched rows | ESS | max weight |
| --- | --- | --- | --- | --- | --- |
| per-decision (`ipw_policy_value`) | 0.7405 | — | 88 | **75.5** | 14.7 |
| sequential (the regime) | 0.8263 | 0.765 – 0.867 | 44 | **14.6** | 94.3 |

Three facts a reader needs. The gap (**0.086**) is larger than the whole claimed
gain over the behaviour policy (0.066). The sequential effective sample falls
**below `MIN_OPE_EFFECTIVE_SAMPLE`**, so by this repo's own standard the regime's
value is *not identified* at n=280 — `identified` is a field, the scorecard says
so in a note rather than leaving it to be inferred from a small number, and the
SILENT rung of the validation ladder now blocks on it. And only **3 of 120**
holdout trajectories follow the regime to the end (34, then 7, then 3).

That is not a defect in the estimator. It is what a three-stage regime costs in an
observational cohort this size, and it was invisible because nothing computed it.
`ipw_policy_value` still drives the model-averaging weights and `best_score()`,
which is defensible for a per-decision comparison against a per-decision
behaviour value — but it must never be described as the value of the regime.

#### Augmenting it: the doubly-robust version

Five contributing trajectories is what pure inverse weighting costs over three
decisions with six arms — and it is fixable, because the fitted Q-functions the
agent already serves from can supply the value wherever a trajectory leaves the
regime's path. `sequential_dr_value` is the standard doubly-robust backward
recursion (Murphy 2001; Bang & Robins 2005; Jiang & Li 2016):

```text
V_{T+1} = 0
V_t     = Q(x_t, d(x_t)) + 1{a_t = d(x_t)} / π_t · (y_t + V_{t+1} − Q(x_t, a_t))
```

Where the observed arm matches the regime, the residual is inverse-weighted in;
where it does not, the indicator is zero and the trajectory contributes the
model's own `Q(x_t, d(x_t))`. Every trajectory contributes, and the cumulative
propensity product never appears as an explicit weight. Against a known truth of
**2.2938**:

| estimator | value | SE | 95% interval | trajectories | ESS |
| --- | --- | --- | --- | --- | --- |
| **sequential DR (AIPW)** | 2.3278 | 0.0673 | (2.196, 2.460) | **120** | **120** |
| sequential IPW (Hajek) | 2.2864 | 0.2345 | (1.713, 2.542) | **5** | **3.9** |

Both cover it. The DR interval is **3.1× narrower**, its heaviest trajectory
carries **1.5–1.7%** of the estimate against the IPW estimate's **16.7%** (the
same quantity, measured the same way — uniform over 120 trajectories would be
0.83%), and both serving estimators' DR values land within **0.07 and 0.52
standard errors** of their own oracle.

**Which truth, and this is the trap.** The augmenting Q-model is IPCW-weighted,
so it targets the value-to-go *had the patient stayed in care* — 2.2938.
`oracle_rollout_value`, the figure printed beside every other policy value, is
what a patient accrues once dropout is simulated: **2.1469**. The 0.147 between
them is retention, not error, and scoring the DR estimate against the smaller one
would charge it for a gap it is not estimating.
`training.oracle_uncensored_value` exists so the comparison is made against the
right one.

**It does not retire the IPW gate.** The DR estimate says the regime's value *is*
identified — under the outcome model. The IPW estimate is the only thing here
that could falsify that model, and at an effective sample of 14.6 it has no power
to. A doubly-robust estimate whose inverse-weighted check cannot fail is a
model-based estimate wearing a robustness label. So the validation ladder's
blocker now reads "not identified *without leaning on the outcome model*" and
names the DR value alongside, instead of reporting only what is unknown.

#### How wrong would the outcome model have to be?

A caveat a reader cannot act on is half a finding. `cli evaluate` reports
`outcome_model_sensitivity`: scale every estimated blip by `1 + γ`, leave the
treatment-free surface alone, hold the evaluated regime **fixed**, and ask when
the claimed advantage over the behaviour policy stops excluding zero.

| γ | DR value | gain over behaviour | separated? |
| --- | --- | --- | --- |
| +0.00 | 2.2742 | +0.3686 | yes |
| +0.25 | 2.1951 | +0.2895 | yes |
| +0.40 | 2.1476 | +0.2420 | yes |
| **+0.434** | — | — | **tipping point** |
| +0.50 | 2.1159 | +0.2103 | no |
| +1.00 | 1.9575 | +0.0519 | no |

**The claim survives the model over-stating every treatment effect by 43%.** The
tipping point is bisected, not read off that grid, so adding a row for legibility
cannot move it.

**Where it lands is the point.** A 50% proportional blip error is the same
magnitude as the estimand shift in the transfer table's 1.5× row — the row where
calibration rises to 0.051 against 0.002–0.006 everywhere else *while policy
value gets better*. The misspecification that would overturn this claim is one
the deployment monitor already detects, and it detects it through calibration
rather than value. That is the estimand-shift finding arrived at from the other
end, and it is the argument for which monitor to watch.

Two caveats. The transfer row shifts the *truth* while the model stays put; γ
shifts the *model* while the truth stays put — both a 1.5× mismatch, but not the
same direction. And the benchmark (1.9056) is a simulation rollout on the
value-to-go scale; the per-decision behaviour value (0.674) is a different
quantity, and the 2.83 between them is a horizon, not an improvement.

**Every IPW number carries its weights.** `WeightDiagnostics` reports the maximum
weight, the mean, the share of mass in the heaviest row, and the share of rows
pinned to the propensity floor. A value of 0.74 at ESS 75 looks the same whether
the weights are flat or whether three rows carry a third of the mass, and the two
estimators differ exactly there: per-decision efficiency 0.86 with 3% of mass in
its heaviest row and positivity fine; sequential efficiency **0.33**, **16.7%** of
the mass in one row, 9% of rows at the floor, `positivity_ok` **false**.

### How much data buys how much confidence

```bash
PYTHONPATH=src python3 -m treatmentrx.cli power
```

The obvious next question — is abstaining on most patients a property of the
method or of the cohort? — has an answer. The same 240 reference patients are
scored after four independent ensemble refits at each training size; rates below
are means across those fits:

| train n | abstains | mean contrast SE | mean \|contrast\| | mean z |
| --- | --- | --- | --- | --- |
| 98 | 94% | 0.0249 | 0.044 | 1.77 |
| 196 | 86% | 0.0198 | 0.045 | 2.25 |
| **280 (deployed size)** | **84%** | 0.0171 | 0.042 | 2.46 |
| 560 | 70% | 0.0127 | 0.042 | 3.34 |
| 1120 | 61% | 0.0092 | 0.042 | 4.62 |

The contrast itself is flat across the sweep — the effect is not changing, the
precision is. The standard error shrinks at n^-0.41, and *that* did not move
when the decision rule did, which is how you can tell the exponent describes
the estimator and the rate describes the rule.

With simultaneous all-pairs inference and the lower-bound minimum-benefit rule,
the extrapolated estimate is about **9,945 training trajectories** to bring
abstention to 30% — against roughly 1,641 under the earlier point-gap rule. The
six-fold jump prices the rule change, not the method, and the figure is
extrapolated nine times past the largest size measured, so read it as an order
of magnitude. This is a synthetic planning exercise, not a real-study
sample-size calculation.

The mean is monotone, but individual draws vary: at train n=280 the four
abstention rates span roughly 75% to 89%. Scoring more reference patients does
not remove this fit-to-fit variation, because every patient at a given size
shares one fitted ensemble.

This study is also what caught a defect that had been invisible: `dwols.py` kept
its own module-level model cache, so `training.reset()` refit the Q-learning half
of the serving ensemble and left the dWOLS half at whatever cohort it first saw.
The two agreed on the default cohort, so nothing ever failed — but with half the
ensemble frozen the standard error appeared to shrink at n^-0.15, which reads
like a floor in the method rather than a stale object. One owner for every fit,
and the exponent is a regression test.

It also used to run on **60** scored patients, which was too small for a stable
headline abstention estimate. The reference evaluation now uses 240 patients and
must be regenerated whenever the decision rule or multiplicity correction
changes.

### Who does it abstain on?

```bash
PYTHONPATH=src python3 -m treatmentrx.cli subgroups
```

A pooled rate cannot see a subgroup, and this one hides a **35-point spread**
around a pooled 87.9%. Two things drive abstention and they mean opposite
things: the arms are genuinely close (*signal* — declining is correct), or the
standard error is large (*precision* — declining is a statement about the
training data). Stratifying on the non-intercept terms of `BLIP_BASIS`, the
covariates the true effect actually varies over, separates them:

| stratum | n | abstains | true gap | contrast SE | at pooled SE |
| --- | --- | --- | --- | --- | --- |
| anti-CCP negative | 90 | **100%** | 0.034 | 0.0179 | 97% |
| anti-CCP positive | 150 | 81% | 0.051 | 0.0169 | 74% |
| TNF naive | 158 | **100%** | 0.038 | 0.0166 | 98% |
| prior TNF exposure | 82 | **65%** | 0.056 | 0.0185 | 52% |
| das28 < 3.85 | 80 | 84% | 0.045 | 0.0168 | 78% |
| das28 3.85–5.89 | 80 | 80% | 0.056 | 0.0155 | 78% |
| das28 ≥ 5.89 | 80 | **100%** | 0.032 | 0.0195 | 92% |

**Three strata are at exactly 100%, and one of them is two-thirds of the
cohort.** TNF-naive patients (158 of 240) now receive no recommendation under
any circumstances, and `abstain_rate_at_pooled_se` of 98% says that is where
the bar sits rather than a precision artefact more data quickly fixes. That is
a consequence of the minimum-benefit rule applying the care-goal threshold to
the *simultaneous lower bound*: the effective point-gap bar is ~0.071 against a
mean true gap of 0.044. That bar is 0.0200 threshold + 0.0338 ordinary 95%
half-width + 0.0168 Bonferroni, so the multiplicity correction is its smallest
term and removing it would move recommendations only from 14/120 to 21/120. The
three strata overlap heavily — their union is 207 of 240 patients. It is a
design decision, not a defect, and it is the first open question in
`docs/OPEN_CLINICAL_DECISIONS.md`.

The last column holds each patient's own contrast and substitutes the pooled
standard error, so the gap between it and the abstention rate is the part that is
precision rather than signal.

**Abstention is earned in every stratum.** Within each cell, the patients
declined have closer arms than the patients recommended — `tests/test_subgroups.py`
asserts that cell by cell rather than pooled, because pooled can be true while a
subgroup has it backwards. The most-abstaining stratum on each axis is the one
with the smallest true gap.

**Precision is not evenly distributed.** In this reference run, low-activity and
prior-TNF strata carry about 2.5 and 2.4 percentage points of excess abstention
relative to pooled precision. Negative values in other strata mean their own
standard errors are smaller than the pooled substitution; they are not evidence
that uncertainty creates negative abstention.

**Seronegative patients are the case a deployment has to be told about.** 97%
abstention and *none* of it is precision. Rituximab's blip carries `+0.14 ×
anti_ccp`, so removing seropositivity removes the main thing separating the arms.
The agent is close to silent for 37% of this population and it is right to be.

This is a clinical-stratum analysis and deliberately **not** a fairness audit:
the synthetic cohort has no age, gender, steroid or comorbidity effect, so there
are no protected attributes to slice on. `ValidationLadder`'s `fairness_clean`
criterion remains unmet and unmeasured, and this does not claim to satisfy it.

The result errs wide rather than narrow, which is the safe direction — and it
must then be exempt from the sandwich-inflation guard, or the same correction is
charged twice.

That bound assumes the estimators are perfectly correlated. They are strongly
correlated but not perfectly, so in principle it costs interval width for
nothing. Refitting every member on the *same* resamples measures the covariance
instead of bounding it:

```python
from treatmentrx.estimation import training
training.enable_joint_inference()      # one refit per estimator per replicate
```

**It is off, and the sweep above is why.** An earlier reading here had the joint
bootstrap at 1.05 SE/spread and 0.056 width against the bound's 1.13 and 0.077 —
apparently calibrated and a third narrower, recovering six recommendations per
120 patients. Both halves of that were wrong for the same reason: the study was
running on the collapsed ensemble described under *Only estimators that estimate
the same quantity may be averaged*, so it was measuring dWOLS alone, whose
smaller parameter space gives a correspondingly narrower interval. Corrected, the
bootstrap is 1.15x narrower, not 1.43x — and since the dWOLS cross-arm covariance
has been kept the bound is the same width as the bootstrap while covering eight
points better at the worst patient.

Opt-in, because it costs a refit of each estimator per replicate, and because
nothing is left to buy. Without it the decision layer uses the bound, which is
now the better of the two on every axis measured.

### The assumption everything else rests on

```bash
PYTHONPATH=src python3 -m treatmentrx.cli misspecification --omitted-modifier
```

Every result above is conditional on the **blip basis** being right — on the true
effect modifiers being `anti_ccp` and `prior_tnf` and nothing else. `curvature`
tests a wrong *nuisance* surface, which is the failure double robustness exists
to survive. This tests a wrong *estimand*: the true effect also varies over
standardised CRP, which is in the treatment-free basis and deliberately not in
the blip basis, so an estimator can adjust for it as a confounder and still be
unable to represent it as an effect modifier.

| blip modifier | pooled coverage | worst patient | bias | max patient bias | SE / spread |
| --- | --- | --- | --- | --- | --- |
| 0 (correct) | 100% | 100% | +0.003 | 0.006 | 1.14 |
| 0.05 | 48% | 0% | −0.035 | 0.087 | 0.44 |
| 0.10 | 35% | 0% | −0.058 | 0.138 | 0.35 |
| 0.20 | 29% | 0% | −0.125 | 0.279 | 0.35 |

Coverage collapses and **SE/spread falls with it** — the interval does not widen
to absorb the damage, because a standard error computed under the wrong basis has
no way to see a bias in the estimand. There is no estimator-side defence and no
amount of data helps; what the ensemble converges to is the CRP-averaged
contrast, which is simply a different quantity from the patient's own.

This is the failure mode a real cohort will have, and it is the honest boundary
on everything else in this README. The defence is getting the basis right, which
is a clinical question, not a statistical one.

The study above compares against `true_blip` and so exists only in simulation.
The part that transfers is the specification test, which augments the blip block
with a named candidate and tests whether its coefficient is zero — a question an
analyst can ask of their own data. **It runs on every fit** (0.18s), and a flag
blocks the validation ladder, raises an uncertainty flag on every patient, and
puts a `CAVEAT` on the clinician card under the separation line it undercuts. It
deliberately does not change the recommendation: the fix is to add the covariate
and refit, and a diagnostic that silently alters behaviour is worse than a loud
one. `cli specification` shows the detail. Its error rates are measured: **0/30** false
positives on null cohorts, and 10/10 detection once the modifier reaches 0.05.

Getting there took two corrections that only measurement would have found. The
first version rejected on **33%** of null cohorts, because it corrected
multiplicity over arms while running covariates-times-arms tests and took the
sandwich at face value. And pointing it at ALT rejects on a cohort with no ALT
effect modification at all — ALT is *caused* by the previous arm (mean 62.2 after
a hepatotoxic one against 27.9 otherwise), so the test measures mediation rather
than modification. Candidates have to be pre-treatment, and `EXCLUDED_CANDIDATES`
records the one that is not.

### The near-flag, and why adding the term would be wrong

```bash
PYTHONPATH=src python3 -m treatmentrx.cli misspecification --extra-modifier
```

`das28_squared` tests at **max |z| = 3.367 against a 3.669 threshold** — 92% of
the way to firing, on the same covariate where `cli subgroups` finds 96%
abstention and the worst standard error in the cohort. That is not a coincidence,
and the mechanism is not noise: the estimators target the blip, which is linear in
`das28_std` by construction, but the quantity the *decision* uses is the
value-to-go contrast, and backward induction composes the blip with a `max` over
arms — curved even when the blip is not.

So the term was measured rather than argued about, at n=240 over three seeds:

| quantity | change |
| --- | --- |
| contrast interval width | **+13%** |
| pooled abstention | **+2.9 points** |
| top das28 tertile abstention | **−6.2 points**, on every seed |
| bottom das28 tertile abstention | **+13.7 points** |
| error on the four true parameters | −0.013 of 0.190, across twenty coefficients |

It does help the stratum the near-flag points at, consistently. It buys those six
points by paying fourteen in the bottom tertile and three pooled, and by widening
every interval in the system by 13% — while recovery of the parameters that
actually exist barely moves, so the gain is not better estimation. **The four-term
basis stays.**

This is the counterexample to the obvious misreading of `--omitted-modifier`: if
omitting a real modifier is unrecoverable, add every candidate. It is not free,
and this is the price.

### Which estimator, when policy value cannot decide?

`stability` reports that held-out policy value cannot separate them. That is
honest but leaves the choice unjustified, so there is a second axis: bend the
treatment-free surface past what their linear basis can represent, leaving the
blips untouched, and see which survives.

```bash
PYTHONPATH=src python3 -m treatmentrx.cli misspecification
```

| Estimator | Nuisance model right | Worst case | Degradation |
| --- | --- | --- | --- |
| dWOLS-Shared | **0.170** | 0.619 | 3.64× |
| Stage-Specific Q-learning | 0.285 | 0.626 | 2.19× |
| Q-Shared + Penalized | 0.578 | 0.943 | **1.63×** |

They trade off in exactly the direction their designs predict — dWOLS is doubly
robust and most accurate when the assumptions hold; the shared-blip fit is the
most stable when they do not. No estimator wins on both axes, which is the
justification for averaging them rather than picking one. Until now that was an
assertion.

### Is the estimator ranking real?

```bash
PYTHONPATH=src python3 -m treatmentrx.cli stability
```

Refits across k folds and across cohort seeds, then says plainly whether the
leader's advantage survives the spread. Today it does not:

> Q-Shared + Penalized leads dWOLS-Shared by only 0.0002 against a 0.0138
> combined standard error (winning 25% of resamples). The estimators are not
> distinguishable at this sample size; treat the scorecard ordering as arbitrary
> and keep averaging them.

That is why the model-averaging weights come out near-uniform. Sharpening them
would manufacture a ranking the data does not support.

### What abstention actually costs

`cli audit` used to report the decision layer as flawless — oracle-arm rate 1.0,
max regret 0.0. It wasn't. `recommended_arm` is `None` unless the agent commits,
so scoring only those rows had quietly changed the question from *how good is the
ranking* to *when it commits, is it right* — whose answer is trivially yes,
because it commits only when the gap is large. The denominator had gone 120 → 43
without a word, and the guarding assertion (`oracle_arm_rate > 0.7`) waved the
perfect score straight through.

Two questions, two names, both carrying `patients`:

| | n | oracle-arm rate | mean regret | max regret |
| --- | --- | --- | --- | --- |
| `when_it_commits` | 41 | 1.000 | 0.0000 | 0.0000 |
| `if_forced_to_commit` | 120 | **0.9250** | **0.0003** | **0.0101** |

Those numbers improved when the leader stopped being chosen by a display
quantity. `q_values` is clamped to `[0.01, 0.99]` and rounded to 3dp before
anything downstream sees it; a patient whose predicted response saturates the
ceiling had two arms collapse to 0.99, the argmax fell through to dictionary
order, and the contrast was then computed for the wrong pair — printing a
*negative* separation beside the recommendation. Six of 120 patients. Choosing
the leader once, from the unclamped value the estimators already rank on, took
oracle-arm agreement 0.9083 → 0.9250, mean regret 0.0011 → 0.0003 and **max
regret 0.0406 → 0.0101**, with the recommend/abstain split unchanged. The worst
mistakes were the artefact.

The second row is the interesting one, and it reframes the abstention story: the
agent declines on 71% of these patients, and its top-scored arm would have been
the oracle-optimal one **92.5%** of the time anyway. Its *ranking* is considerably
better than its own (deliberately conservative) intervals let it claim.

That does not argue for abstaining less — the intervals genuinely include zero.
It argues for saying what declining costs, which now depends on what the
clinician does next, over the 85 declined patients:

| the clinician takes | mean regret | max |
| --- | --- | --- |
| the model's own top arm | 0.0005 | 0.0101 |
| the worst arm in the candidate set | 0.0464 | 0.2142 |
| the worst arm on the whole menu | 0.2058 | 0.4093 |

Which is the retrospective case for the section above: handing back a bare
`equipoise` status, with nothing to choose from, was in regret terms roughly **4.3×
worse** than handing back the set. That ratio was 6× before the all-pairs
correction widened the set — a wider set is safer to be inside and less decisive
to choose within, and both halves of that show up here.

### What the agent says when it will not recommend

The most consequential measured fact about this agent is that it declines to name
one arm for **most** patients it sees — 67% at the baseline simulated transfer
site, 54–89% across sites, 97.8% for seronegative patients in `cli subgroups`.
That abstention is earned
(`cli subgroups` checks it stratum by stratum). But until recently it produced a
status and a paragraph, and the clinician, who still has to prescribe something,
got nothing to prescribe with.

`Decision.candidate_arms` is the leader plus every arm whose model-averaged
interval fails to exclude zero — the same `robustly_distinguishable` rule the
separation line reports, asked of every arm instead of only the runner-up:

```text
Cannot separate: IL-6 inhibitor, rituximab, methotrexate-optimization, JAK-inhibitor.
The data does not distinguish these from each other at this sample size; the other
2 arms on the menu were ruled out. This is not a recommendation — it is the
narrowest defensible set, and the choice within it should turn on tolerability,
route, comorbidity and patient preference rather than on these numbers.
```

| | |
| --- | --- |
| mean set among declined patients | **2.7 of 6 arms** |
| contains the truly optimal arm (40 refits × 6 patients) | **240/240**, mean size 1.97 |
| worst-case regret, whole menu → candidate set | **0.206 → 0.047 (−77%)** |
| same, replicated on the coverage grid | **−88%** |

**The level is simultaneous.** The leader and comparator are chosen from the very
estimates used for inference, so a pointwise 95% interval does not account for
that search. `inference.simultaneous_alpha` applies a Bonferroni family-wise
alpha over all 15 unordered pairs of six arms, which is what makes this an
all-pairs confidence set. That correction took abstention from 58% to 78%;
keeping the dWOLS cross-arm covariance then brought it back to 67%, by removing
width that was an error rather than a margin.

It has one definition on purpose. The coverage study briefly hard-coded 0.05
while the decision layer emitted at 0.05/15, and reported a mean set of 1.67 with
93% regret reduction for a rule nobody deployed. The numbers stayed entirely
plausible; they just described a different object.

```bash
PYTHONPATH=src python3 -m treatmentrx.cli coverage --candidate-set
```

The containment figure is replicated over *refits*, not read off the deployed fit
— on one fit every patient's set shares the same parameters. And 240/240 is not a
guarantee: at that draw count the miss rate is bounded near 1%. Read containment
carefully — it is a different property from the interval's nominal 95% and has a
naturally higher rate, because the set always holds the leader and the leader is
the true best arm about 91% of the time. Comparing the two directly was the error
in an earlier version of this paragraph, which also leaned on the interval
running 1.27× the actual spread; it runs 1.04 now.

**This is not a way to recommend more often.** The action bar is untouched, but
the current decision rule requires a singleton candidate set before it says
`RECOMMEND`. A multi-arm set is an abstention, and no arm inside it has been
recommended.

It also caught a contradiction on the card. `WHY_NOT_REASONS` is hard-coded
clinical prose hung on a model-derived gap, and it was printed for the top two
runners-up regardless of whether the model could separate them — so the card said
*"cannot separate these four"* and then explained why two of them were wrong.
It now reports only arms outside the set, and outside what the safety layer
removed — see *[The card blocks that did not know the set could be
non-empty](#the-card-blocks-that-did-not-know-the-set-could-be-non-empty)*.

### When a contraindication lands on an arm nobody recommended

`SafetyLayer` blocked whenever the top-scored arm was infeasible — reading that
field regardless of whether Layer 3 had actually recommended it. On an equipoise
decision it is only the argmax, and the layer has already said it cannot be told
apart from the rest of the candidate set. There was no recommendation for the
contraindication to strike down.

Measured over injected contraindications, **12 of 34 blocked cases were that**:
the patient was going to be told "these arms cannot be separated", one turned out
to be contraindicated, and the case escalated as though a recommendation had been
refused. Those now route to **review** carrying the survivors:

```text
MANUAL REVIEW — no arm was separated well enough to recommend, and
methotrexate-optimization, which scored highest, is not feasible for this
patient. Nothing has been substituted in its place.

Only rituximab remains in contention. The data could not separate it from 1
other arm that the safety layer then removed, so it stands by elimination
rather than by evidence — it has not been recommended.

Removed from this set by the safety layer: methotrexate-optimization
(methotrexate/leflunomide contraindicated in pregnancy).
```

**Everything else still blocks, and that is the point.** A *recommended* arm
being infeasible blocks; an empty surviving set blocks. `BLOCKED` is the only
status that stops, and the bug the no-substitution rule exists for — a naming
mismatch silently removing an arm — must still halt rather than produce a tidy
list of alternatives. `recommended_arm` stays `None` through the review path, and
a test asserts it end to end: a name appearing there means something was
promoted, whatever the status says.

The allergy rule has the same argmax defect and was deliberately left alone. A
recorded allergy is the strongest contraindication here and blocking is its
fail-safe direction; the arm is removed from the feasible set either way, so no
patient is exposed. Moving two safety paths in one change is how a regression
gets in. That boundary is pinned by a test.

`cli audit` reports the four branches under `contraindication_routing`.

### Does any of it survive data it was not fit on?

```bash
PYTHONPATH=src python3 -m treatmentrx.cli transfer
```

Every other number here is measured on the process the estimators were built
against, and their blip basis *is* that process's basis. So: fit at site A, score
at site B. The shift is confined to things that leave the estimand alone — case
mix, prescribing habits, retention — because a bent estimand is already measured
by `--omitted-modifier` and nothing survives it. What is open is whether a
*correctly specified* pipeline still works when the population and the practice
change, which is the shift a real deployment meets.

| site | abstains | coverage | SE/spread | ECE | IPW | local practice | rollout gain |
| --- | --- | --- | --- | --- | --- | --- | --- |
| baseline (same process) | 67% | 97% | 1.11 | 0.004 | 0.734 | 0.639 | +0.386 |
| sicker, more seronegative | **89%** | 95% | 1.04 | 0.004 | 0.600 | 0.527 | +0.372 |
| milder, mostly seropositive | **54%** | 96% | 1.03 | 0.003 | 0.846 | 0.753 | +0.437 |
| TNF-first, rituximab-averse | 63% | 95% | 1.04 | 0.004 | 0.726 | 0.647 | +0.386 |
| heavy attrition | 73% | 97% | 1.10 | 0.005 | 0.748 | 0.669 | +0.469 |
| near-complete follow-up | 74% | 95% | 0.99 | 0.006 | 0.720 | 0.621 | +0.395 |
| combined: all three | 84% | 95% | 1.08 | 0.002 | 0.617 | 0.555 | +0.346 |
| **estimand shifted: blips 1.5×** | 69% | — | — | **0.051** | 0.824 | 0.695 | +0.538 |

**Three of the four headline claims transfer.** The policy beats local practice
at 7/7 estimand-preserving sites (+0.346 to +0.469) — including the site where
clinicians already prescribe TNF-first. Coverage holds at 95–97% — at nominal
now that the dWOLS cross-arm covariance is kept rather than dropped, where it
used to sit at 97–100% on an inflated interval — calibration holds at
0.002–0.006, and Layer 1 rejected **zero** records anywhere.

**Abstention does not.** It runs 57% to 89% against the 68% on the model card,
and the swing is driven by case mix in the direction that matters: the sicker,
more seronegative site is where the agent goes nearly silent. A deployment that
reads 68% as a property of the tool will be wrong by tens of points.

**The last row is the one to read twice.** Scaling every blip by 1.5 leaves the
*ordering* of arms intact, so the recommendation stays right and the policy value
stays good — the best rollout gain in the table — while every reported Q-value is
wrong by half. Calibration catches it at 13× the baseline error. **Policy value
cannot detect an estimand shift; calibration can.** A monitor watching value
alone is blind to exactly the failure that makes the clinician card meaningless.

Two things this is not. It is not live data — `live_data` stays False and the
validation ladder does not move. And the coverage column is replicated over
site-A *refits*, not read off the deployed fit: every patient's interval shares
one fit's parameters, so a single-fit patient fraction is a property of the draw
you took. Measured that way the baseline read 87% against the 95% `cli coverage`
reports for the same rule — the entire gap was the method of measurement.

## Serving it

```bash
PYTHONPATH=src python3 -m treatmentrx.cli serve
```

Three routes on `http.server` — no framework, so `dependencies = []` survives:

```text
GET  /health      is the process up, are the models fitted
GET  /model       the model card
POST /recommend   a FHIR bundle in, a Recommendation out
```

The service decides nothing. `tests/test_service.py` asserts the served answer
equals the orchestrator's for the same bundle, because a second decision path is
the failure this repo's notes open with. What it does add is the boundary: a
record the contract rejects comes back **422 with the failing fields**, not 500
and not a silent default; malformed JSON is 400; no traceback ever reaches the
caller, because a stack trace quotes field values and field values are PHI; the
access log records method, path and status and never a body. It binds to
loopback and warns if told not to — an unauthenticated decision-support endpoint
on `0.0.0.0` is a different class of mistake from a wrong standard error.

`GET /model` is the route that matters. A consumer holding one `equipoise`
response cannot see that the agent abstains on ~90% of patients in the current
240-patient subgroup diagnostic, so the card says it, alongside interval-coverage limitations, the four
confounders nothing adjusts for, that six covariates reach the estimators at all,
that there is no held-back final test partition, and that the selection between
the two serving estimators is a tie-break rather than a measurement
(`ranking_resolved: false`). The validation block is *asked*
of `ValidationLadder`, not asserted by the card:

```json
"validation": {
  "rung": "silent",
  "gate_passed": false,
  "blockers": [
    "the regime's own value is not identified: sequential OPE effective sample
     size 15 is below 30; 3 trajectories follow the regime to the end",
    "no independent final test: the current evaluation split also informed
     model selection and calibration",
    "no live data: the held-out estimate comes from the same generating process
     the model was fit on, so it cannot establish stability on live data"
  ]
}
```

The first blocker is new and it matters more than it looks. The gate used to read
`ope_effective_sample_size` — the *per-decision* one, 75.5, comfortably over the
threshold — while what advances a rung is a three-stage regime whose own value is
estimated at an effective sample of 14.6. So the only thing holding SILENT shut
was `live_data`, which is structural: flip it, as a first real cohort would, and
the gate would have opened on a regime whose value is not identified. Both
effective samples and the independent-final-test requirement are now gated; a
test strips `live_data` to check the other criteria can still close the gate.

**There is no held-back final test.** `training.evaluation_partition()` builds
the partition this build actually has and the card reports it: 280 training
trajectories, 120 evaluation, nothing else. That evaluation split does four jobs
— it sets the model-averaging weights, selects the serving estimator through
`best_score()`, supplies the calibration the validation ladder gates on, and is
the held-out policy value quoted on the card. Each is defensible alone; together
they mean nothing untouched remains to check the headline numbers against. The
Monte Carlo studies (`coverage`, `power`, `misspecification`) do draw fresh
cohorts, so the tuned constants are not fitted to this split — but fresh seeds do
not give back a test set. `EvaluationPartitionContract` used to be exported,
unit-tested and never constructed, which meant the package advertised a locked
final test that did not exist; `has_final_test` now says so.

**A three-way split is not the remedy at this cohort size**, and `cli power`
prices it rather than leaving it to intuition:

| held back | evaluation ESS | final-test ESS | identifies per-decision | identifies the regime |
| --- | --- | --- | --- | --- |
| none (today) | 73.0 / 14.0 | — | — | — |
| 25% | 52.7 / 10.5 | 20.4 / 5.4 | no | no |
| 40% | 42.9 / 8.2 | 30.3 / 6.2 | **yes** | no |
| 50% | 33.8 / 7.4 | 39.4 / 7.5 | **yes** | no |

The two quantities disagree, which is why both are reported. A final test that
identifies the *per-decision* value exists at 40–50% held back — bought by taking
the evaluation split from 73 to 43, and the per-decision value is not what the
agent deploys. For the **regime's own** value no split works: 5.4 to 7.5 against
a threshold of 30, so the confirmation would itself be unidentified. Keeping
today's evaluation precision *and* adding an identified final test needs roughly
**565** trajectories for the per-decision value and **1,258** for the regime's —
against 400 today, and alongside `cli power`'s 1,430 for 30% abstention. Two
different questions, the same answer about this cohort.

What it is not is production infrastructure: single-process, no TLS, no auth.
Those gaps are listed in `LIMITATIONS` and returned on `/health` rather than left
for a reader to infer.

## What is real vs. still a placeholder

**Real:** the four estimators, the synthetic cohort and its known blips,
informative-dropout handling and IPCW, held-out IPW policy evaluation — both
per-decision and sequential, each with a trajectory-clustered bootstrap interval
and its weight diagnostics — calibration, cluster-robust sandwich standard errors
including the dWOLS cross-arm covariance, m-out-of-n bootstrap intervals,
contrast tests, cross-validated stability, blip attributions, the
backward-induction oracle used for regret, the safety sweep, and the
specification test with measured false-positive rates.

**Layer 1's headline metric measured the predicate it used as truth.** Reading
every layer's audit side by side, Layer 1 was the only one whose metrics all sat
at their ceiling. Three are round-trip identities and honest; the fourth,
`switch_detection_recall`, asked whether any stage was flagged for a patient
whose arm changed — and `SwitchingCapture`'s third condition *is* "the arm
changed". It read 1.0 by construction, used `any()` so the wrong stage counted,
and excluded from its denominator every patient where a false positive could
appear.

The near-miss is worth recording. Per-stage precision against "the arm changed"
is 0.836 with 15 of 18 never-switching patients flagged — which reads as a badly
over-firing detector and is not. `switched` is the union of four conditions and
only one has ground truth here, so that precision measures the wrong thing. The
audit now reports what is knowable: the structural check *labelled as one*, the
share of the flag resting on unverifiable conditions (11%), and two dead seams as
explicit zeros — no stage has a dispensed name differing from the order, so
`SwitchingRecord.realized` only echoes `assigned`, and `adherence` takes one
distinct value across 153 stages. Both are properties of the fixture, not the
code.

**The randomized-trial module's 95% interval was an 86% one at small n.** It
computes HC2 standard errors — right for a randomized contrast — then took a
*normal* critical value while computing, reporting and ignoring the residual
degrees of freedom. Under the null its own simulator rejected at **0.101
unadjusted and 0.138 adjusted at n=8**, its accepted minimum, against a nominal
0.05 — and the adjusted fit was worse, because it spends a further degree of
freedom a normal quantile cannot see. With an exact Student-t critical value
(bisection on a regularized incomplete beta, written out because this package has
no dependencies) those become 0.053 and 0.064. `_required_sample_size` had the
same inconsistency from the other side and now plans with the critical value the
test actually uses.

**A biomarker field that could not take its other value.**
`PrognosticScore.within_validated_domain` was hard-coded `True` at the only place
a score is built, because categorical domain mismatches *raise* — so it restated
"you got a score at all" and any consumer branching on it wrote dead code. The
missing half was numeric: the domain said nothing about the range of feature
values the artifact was fit on, and a frozen linear score applied to a CRP of 400
when it was derived on 0–50 is extrapolating. `validated_ranges` supplies it, an
artifact declaring none leaves the question *unjudged* rather than asserting
safety, and `out_of_range_features` names the covariate instead of returning a
bare False.

**The causal DAG was checked against graphs with known answers.** It is what
licenses calling any of this causal, so it was tested against textbook cases
rather than the one it ships with. `satisfies_backdoor` gets all of them —
plain confounder, mediator (a descendant, correctly refused), **M-bias**
(`T ← U1 → M ← U2 → Y`, where the empty set is valid and `{M}` is not, because
conditioning on the collider *opens* a closed path), and a descendant of a
collider, which opens it the same way. Those last two are what separate a real
implementation from a plausible one.

`minimal_backdoor_set` was the one that did not hold up. It added candidates in
*alphabetical* order whenever the set so far did not yet block, never testing
whether the node helped — on a graph where `{Z}` blocks both paths it returned
`{W, Z}`. It was right where it is used, because every backdoor path in the RA
graph is a single confounder, and **the deployed adjustment set did not change**.
It matters anyway: `unmodelled_confounders` is derived from it and is what the
model card reports as unadjusted residual confounding, so a spurious entry claims
a failure that never happened. It now covers and then **prunes**, which is what
irreducible means.

**The leader was being re-derived from a display quantity in a fourth place.**
Three were fixed earlier; `GoalConditionedThresholds.decide` was missed. It
sorted `q_values` — clamped and rounded for display — and took the top-two
difference, so **every one of the nine patients whose response saturated the
ceiling had a Q-gap of exactly 0.0000**: arms the model distinguishes, printed on
the card as identical and failing the care-goal bar for an arithmetic reason. The
decision layer now builds the contrast first and hands the bar its own
difference, which also makes the two halves of the equipoise rule read one number
instead of two.

This one moves the rate, so the check matters: abstention fell 71% → 66% on the
audit fixture, and **all six recovered commitments are the oracle-optimal arm at
zero regret** (`when_it_commits` 35 → 41 patients, rate still 1.000, max regret
still 0.0000). The gap between the recommended and declined groups narrows from
3.2× to 2.6× while staying clearly separated — recovering suppressed decisions,
not lowering a bar.

### The card blocks that did not know the set could be non-empty

Found the way the blocked card was — rendering all four statuses side by side
rather than reading the code.

Historically, status was decided on the nearest contrast alone, so a
*lower-scoring* arm with a wider interval could survive the candidate set's
exclusion test while the nearest comparator failed it. **6 of 120 patients**
were then recommended with a two-arm set, creating contradictory cards. The
current rule instead declines whenever more than one arm remains.

The historical simulation showed that the two surviving arms could be tied at
the optimum. The previous rendering labelled the second arm `Not excluded:`;
the current rule instead abstains whenever that second arm remains. The
candidate set is still displayed for declined cases.

### The arm the recommendation was justified against

The residue of the block above, and the last place the clamped display dict
reached a clinical output. The comparator came from `_ranked()[1]` — the argmax
over the *clamped, rounded* non-leader `q_values` — so on a patient with three
arms at the 0.99 ceiling, **dictionary order chose the arm the recommendation was
justified against**. Five of 120 had a tied comparator; for four of them the arm
dictionary order picked was separable (+0.051) while the genuinely closest arm
was not (+0.018).

It is now the minimum of the contrasts the candidate set already computes — and
the pair is not built here at all, since computing the runner-up's interval twice
was how the separation line and the set could disagree about the same arms.

**It moves the rate, and every check says the right way:**

| | before | after |
| --- | --- | --- |
| status distribution | 41 / 79 | **37 / 83** |
| oracle-arm rate when it commits | 1.000 | 1.000 |
| max regret when it commits | 0.0000 | 0.0000 |
| `if_forced_to_commit` (the ranking) | 0.925 / 0.0003 / 0.0101 | unchanged |
| true gap, recommended | 0.0700 | **0.0775** |
| true gap, declined | 0.0273 | **0.0260** |

The separation between the two groups widens from 2.56× to 2.98×, and the four
patients it now declines are the ones whose alternative is **truly tied at the
optimum** — both arms worth 1.0000 — so abstaining costs no regret and the set
handed back holds two optimal arms. The ranking does not move a digit, so this is
recommending less often about larger gaps, not ranking differently.

The contrast alone does *not* make a recommendation mean "separated from every
arm": the smallest difference is not the smallest z. The current singleton
candidate-set gate supplies the missing all-arm check. The rates above are
historical measurements from before that gate, not current audit results.

### A number attributed to "the model", under a line naming two

`q_values` were averaged and psi was not — it could not be, since dWOLS's is a
single-visit blip and Q-Pooled's a stage psi from a value-to-go fit. So the
ensemble carried the **dominant member's** coefficients, and the card rendered
that decomposition directly under "model-averaged over 2 estimators (weights
Q-Pooled 0.50, dWOLS-Shared 0.50)". Which member is dominant turns on a weight
margin of **0.003**, while the two members' blips for the same patient differ by
up to **0.041** — the size of the contrast the decision reports.

The scales forbade averaging, so it was recorded and named instead:
*"+0.244 (dWOLS-Shared's blip, not the ensemble average)"*. The horizon repair
below removed that obstacle, and *[the margin stops
deciding](#the-margin-that-decided-which-model-the-card-described)* finishes it.

That is also what Layer 5's audit should have been measuring. It read 1.0 / 0.0 /
0 on every metric and two of the three could not have read anything else. The
attribution check tested its own arithmetic — both sides rounded to 4dp, residual
**5.6e-17** — and is now labelled a wiring check, with the real round-trip
against the fitted model asked separately; that one discriminates **261×**,
0.000158 against the member it names and 0.041182 against the other.

And the PHI guard scanned 30 cards for the patient hash while the only sections
carrying patient free text were empty for all of them, because they are fed from
episodic memory and the loop scores fresh patients — **0 of 30**, now measured
and printed rather than argued. The guard works: record one episodic item whose
text carries the hash and it fires. Three things make that a fix rather than the
look of one. There are **two** free-text routes, not one — `preference` renders
under *Recorded patient preferences:* and `outcome_summary` is interpolated into
*Continuity:*, while `override_reason` is stored and never rendered — and the
fixture fills both, so a route that stops rendering drops the denominator and
fails a test instead of quietly halving the scan. `cards_scanned` counts the
fixture card, because `leaks` is summed over it; a count and a denominator taken
over different populations is the defect being fixed, one level in. And the
identity's residual was printed as `round(…, 12)`, which renders 5.6e-17 as an
exact **0.0** — an identity the arithmetic does not have, and the one magnitude
that shows the check is a wiring check.

The obvious suspect turned out to be innocent, which is worth recording:
`history_summary` does **not** reach the card. Layer 1 builds it from the stage
list and it reaches Layer 5 through `provenance`, but its only consumer is the
retrieval query — the card renders `care_goal` and `top_tailoring_vars` from the
patient context and nothing else.

Two more blocks from the same pass. `WhyNotEntry.q_gap` was a difference of
clamped display values — the fifth place the leader's scale was re-derived — and
printed *"TNF-inhibitor (gap 0.000)"* one line under *"Separation: … over
TNF-inhibitor is +0.051 — separable at this sample size"*: 4 of 120 exactly
0.000 under a separable verdict, 29 disagreeing by up to 0.065. The decision
layer already holds a model-averaged interval against every arm, so it is handed
over and the two now agree by construction. And `_why_not` filtered on the
candidate set alone, so an arm **the safety layer removed** still collected a
model reason — *"why not JAK-inhibitor — organ-function / safety profile reduces
net benefit"* for an arm the same card reports as contraindicated in pregnancy,
on 79 of 240 cards.

### Why an arm was ruled out, from the model that ruled it out

`explainability.py` opens by calling its explanations "faithful, model-derived"
and saying Layer 5 "never invents them". The *gap* was — the previous change made
it the decision's own averaged contrast. The sentence beside it was not.

`WHY_NOT_REASONS` held one string per arm, so the explanation could not vary with
the patient while the number next to it varied correctly. It printed on **120 of
120** cards. One entry was worse than generic: `JAK-inhibitor` read *"organ-
function / safety profile reduces net benefit"* on **20 of 120** cards, and
`BLIP_BASIS` is `(intercept, das28_std, anti_ccp, prior_tnf)` — **no organ-
function term exists**. The card named a mechanism the model has no parameter
for. Restricting these entries to arms the safety layer had *not* removed
sharpened it: that safety-flavoured sentence printed only for patients whose
organ function had cleared every rule on the same card.

Every blip is one-vs-reference over `BLIP_BASIS`, so the leader-versus-arm
contrast is `(psi_leader − psi_arm) · h(X)` and splits term by term. The card now
prints that:

> Why not the alternatives: IL-6 inhibitor (gap 0.086) — anti-CCP status +0.136,
> partly offset by this arm's baseline effect −0.079; JAK-inhibitor (gap 0.108) —
> anti-CCP status +0.131, partly offset by this arm's baseline effect −0.068.

`BLIP_TERM_LANGUAGE` is keyed on the **covariate**, not the arm — the model picks
which term dominates and with what sign, and the map supplies only words. Over
120 patients and 600 entries the reason takes **19 to 55 distinct values per arm**
where the old table had exactly one, and all four terms get named (anti-CCP 41%,
baseline 32%, disease activity 18%, prior TNF 9%).

`q_gap` stays the averaged contrast, so it still matches the separation line; the
decomposition is one member's, so it reconstructs that gap to within the members'
disagreement — mean **0.0100**, max **0.0575**, against gaps reaching 0.306. For
the reference arm the two agree **exactly** (0.000000 over 120), because the gap
over continuing current therapy *is* the leader's blip, which the attribution
block already publishes.

**It also surfaced a latent scale defect, which the next section repairs.**

### A point estimate and its standard error on two different scales

`QLearningModel.blip_standard_error` divides by the remaining horizon and says so
— *"on the per-remaining-visit scale"*. `blip_parameters` does not, because it is
the value-to-go parameter the model estimates. Both are right. What was wrong is
that `coefficient_summary`, the audit-facing view that becomes
`RegimeEstimate.coefficients`, published the **undivided** blip — and the only
consumer of those psi keys is the explanation layer, which decomposes them into
the terms the card prints *under a gap taken from `q_values`*. Those are
value-to-go divided by the remaining horizon. Decomposition and gap would have
differed by exactly that horizon.

The division is exact rather than approximate, which is what makes it a repair:
`psi_a · h(X)` **is** `raw_q(a) − raw_q(reference)` by construction, so dividing
by the horizon gives precisely `q_values[a] − q_values[reference]`.

Forcing `attribution_source` onto Q-Pooled:

| | before | after |
| --- | --- | --- |
| worst residual, `stage_index` 1 | **0.1434** | **0.0560** |
| worst ratio to the gap, `stage_index` 1 | **3.49×** | **1.90×** |
| worst residual, terminal block | 0.0290 | 0.0290 |

What remains is the members' genuine disagreement — the same size the deployed
dWOLS path shows. The terminal block does not move because its horizon is 1,
which is also why this was invisible: it is the stage `build_patient_state` puts
almost every patient at.

**Nothing served changed**, asserted rather than assumed: cards, audit events and
why-not entries over 40 patients hash identically before and after, because
`attribution_source` is dWOLS-Shared throughout and a single-visit blip has no
horizon to divide by. Not rescaled, deliberately: `blip_parameters` (parameter
recovery compares it against the generating blips), `beta:` (the treatment-free
surface, which nothing reads), and `top_tailoring_variables` (ranks by
`|psi_k · h_k(X)|`, which a positive constant cannot reorder).

### The layer whose audit never looked at what the layer does

Layer 6's section reported the estimands, the rung, and two OPE tripwires.
`estimands_are_model_level` compared **one patient against one other**, so a
patient-dependent estimand had to disagree on exactly that pair to be caught. It
sweeps 60 now and reports `distinct_value_sets` beside the verdict.

What was missing is the separation the layer's own docstring opens with. Layer 6
keeps three tracks, and the rule is that **an abstention must not reach Track B**
— there is no policy action to evaluate, and the diagnostic top-scored arm must
never enter as though it were a recommendation. That is the same defect the
safety layer is built against, one layer down, and because the agent abstains on
most patients the denominator is large:

| | count |
| --- | --- |
| observational rows | 120 of 120 patients |
| OPE-track rows | **33**, against 33 recommendations |
| abstentions carrying `clinician-usual-care` | **87 of 87** |
| abstentions carrying the top-scored arm | **0** |

Both halves are counted separately, and the test injects both regressions to
prove each fails on its own: promoting the top-scored arm moves one counter to 19
while the other stays at 0, and smuggling abstentions onto Track B does the
reverse. One counter standing in for two properties is how a partial regression
passes unnoticed.

The rung now carries its **blockers** — `validation_rung: silent` beside
`retraining_allowed: false` said the gate was shut and nothing about why, while
`ValidationStatus.blockers` sat populated and unemitted. And three metrics here
are regression tripwires rather than measurements (`estimands_are_distinct`,
`ope_is_patient_level`, `ope_is_descriptive_only`); they are grouped and labelled,
because none has a denominator and none ever could.

One defect caught while writing the fix, which is the same defect one level in:
the first version scored `n` patients and then ran one more for the validation
status, appending a row to every track — **61** rows reported against a
denominator of **60**.

### The margin that decided which model the card described

Naming the dominant member was the right call while psi could not be averaged.
The horizon repair removed that obstacle — both members publish on the
per-remaining-visit scale now — and averaging turns out to be not merely possible
but the **right** quantity: `_pair_contrast` builds the gap the card prints as
exactly the BMA-weighted mean of the members' contrasts, so the decomposition
beside it should be the weighted mean of their blips.

| decomposition | mean residual vs the gap | max |
| --- | --- | --- |
| dominant member (before) | 0.00983 | **0.05590** |
| BMA-weighted (now) | 0.00005 | **0.00018** |

0.00018 is the 4dp coefficient rounding floor, and it holds at **both served
stages** — the two members coincide only at the terminal block, so an average
that worked there and nowhere else would not be this.

**It reaches three card-facing things.** The attribution block, the why-not
decomposition, and `top_tailoring_variables` — whose docstring calls itself
"exactly the decomposition `ModelExplainer` already reports", a claim that holds
only while both read the same psi. Over 120 patients the two members disagreed on
a printed driver magnitude by up to **0.147** (`anti_ccp` at −0.016 against
+0.131 — *opposite signs* on the card) and on the **order** of the drivers for
**11**.

`attribution_source` becomes `BMA Ensemble`, and the card's qualifier changes from
a caveat to a confirmation: *"(the weighted average of the estimators above)"*.
It is kept rather than dropped because the line above names two models and a
reader is owed which object they are reading.

The faithfulness check got stronger with it. It averages the *fitted* models the
same way, so it stays independent of the coefficients the estimate carries — and
where it used to discriminate 261× against the one other member, it now
discriminates **376× against Q-Pooled and 372× against dWOLS**. It says *this is
the ensemble*, not merely *this is not the other one*.

### The safety sweep scored which arms went, never why

Layer 4 was the one section whose perfect pair — recall **1.000**, precision
**1.000** over 20 labelled cases — turned out to be earned. The expectation sets
are hand-written literals declared independently of the implementation, and the
safe levels give precision a real denominator. What was missing is a different
question.

The renal, hepatic and teratogenic arm sets are **the same pair**, so all three
conditions remove the same two arms — and the sweep read `removed_arms` for its
keys while the values, which are the reasons, went unread. Injected:

| injected defect | recall | precision | reason rate |
| --- | --- | --- | --- |
| none | 1.000 | 1.000 | 1.000 |
| ALT branch fires, names the renal reason | **1.000** | **1.000** | **0.857** |
| every reason collapsed to one string | **1.000** | **1.000** | **0.000** |

The first produces a card reading *"JAK inhibitor unsafe with eGFR < 30"* for a
patient whose eGFR is **90** and whose ALT is **400** — a false explanation of
why an arm was withdrawn, on the layer whose whole claim is that it is code
rather than prose. Each case now carries the substring its removals must name,
and the test asserts both that the new check catches the crossed wire *and* that
recall and precision stay perfect through it.

### The arm vocabulary is one file; the molecule vocabulary was four

Every layer agrees on the six arm names. The layer below — *which molecules
belong to an arm, and which hazards they carry* — was declared in four places
with nothing comparing them:

| declares | count | for |
| --- | --- | --- |
| `arms.ARM_SYNONYMS` | 3 JAK molecules | reading a history |
| `estimation.actions.ARM_CANDIDATES` | **1 JAK molecule** | what may be proposed |
| `safety.feasible_set.JAK_DRUGS` | 3 JAK molecules | composite filter |
| `safety.rules.HEPATOTOXIC_TOKENS` | 6 mixed tokens | arm-level warning |

Two agreed and the third had fallen behind. An upadacitinib allergy removes the
whole JAK arm from a patient the agent would happily recognise as having taken
baricitinib. The two hepatic lists were not subsets of each other and still
classed every arm identically — agreement by curation, not by construction.

`formulary.py` is the single declaration now and the rest derive from it. Three
vocabularies stay deliberately distinct: *recognition* is broadest and must place
a drug the agent would never propose; *offer* is a curated subset;
*hazard* is matched by spellings rather than molecules — `mtx` exists because a
composite carries `combination="MTX"`. `offerable=False` makes "known,
hazard-classed, never proposed" a declared state instead of an accident.

**A dead list turned up on the way.** `HEPATOTOXIC_TOKENS` was molecule spellings
substring-matched against a **canonical arm name**, in both places that read it.
`tofacitinib`, `baricitinib`, `upadacitinib` and `leflunomide` could never match
in either — only `methotrexate` and `jak` did any work, so the list read as
though it broadened a safety rule and did not.

**Nothing served changed**, asserted rather than assumed: 25 cohort cards, every
safety path, the feasible composite sets and the whole safety audit hash
identically before and after.

What is new is that breadth is measured — `cli audit` reports
`formulary_breadth` and `GET /model` carries the version.

### The denominator was wrong before the number was

That measurement first read **1 of 5 arms** survives a single drug allergy.
Asking what it *should* be turned out to be two questions.

**Two of the five cannot be widened at all.** `methotrexate-optimization` and
`rituximab` are named after their only molecule; swapping it makes them a
different arm. The other three name a *class*, and a class has members. Scored
over all five, the figure reported three-fifths of a gap where two-fifths of it
did not exist. The distinction is derived from the arm name, so a new arm cannot
forget to declare it.

**On the other three the narrowness was curation.** `arms.py` already recognised
`tofacitinib`, `baricitinib` and `sarilumab`, and the hazard classes already
covered the JAK pair — the menu was the only place they were missing:

| | before | after |
| --- | --- | --- |
| IL-6 survives a tocilizumab allergy | no | **yes** |
| JAK survives an upadacitinib allergy | no | **yes** |
| composites offered (IL-6 / JAK) | 2 / 1 | **3 / 3** |
| widenable arms surviving | 1 of 3 | **3 of 3** |

**It changes feasibility and nothing else.** Statuses, recommendations, Q-values
and removals over 40 patients with no allergy hash identically before and after —
a wider menu cannot move a decision, because the arm-level Q-values never saw the
composites. The organ-function paths still take the *whole* widened arm:
pregnancy, ALT 400 and eGFR 12 each remove all three JAK composites with the
reason naming the condition. IL-6 correctly drops to two under pregnancy, the
MTX-combination going and the monotherapy surviving.

Deliberately still narrow: TNF gains nothing (it already survives),
and `hydroxychloroquine`, `sulfasalazine` and `abatacept` stay recognised and
unoffered — they map to an arm for *reading a history*, not as substitutes within
it. A test asserts the menu does not acquire them by being derived from the
recognition vocabulary.

**Deliberately simple, and labelled as such in-module:**
`HandcraftedFeatureEncoder` (nine clinical features normalised and tiled — not a
learned representation, and it does not claim to be),
`SemanticKnowledgeBase` (five hard-coded passages, not a real RAG index), and
`BLIP_TERM_LANGUAGE` (four clinical phrases, one per blip-basis term — all that
survives of `WHY_NOT_REASONS`; the reason itself is now the gap's own
decomposition, see *[Why an arm was ruled out, from the model that ruled it
out](#why-an-arm-was-ruled-out-from-the-model-that-ruled-it-out)*).

**The keyword index could not match its own vocabulary.** It split the query on
whitespace, and the arm names are hyphenated while the knowledge-base keys are
not — so `TNF-inhibitor` never matched `tnf inadequate response`. Four of six
arms retrieved **zero** passages for their own name. Behind that sat a second
defect: the query mixed the recommended arm with the patient's history, every
match scored one point, and ties fell back to insertion order — so the demo
patient, recommended rituximab, was cited TNF and methotrexate passages while
the rituximab passage sat unretrieved. `Recommendation.evidence` is a served
field and the card prints it under `Evidence:`. Tokenising on words and ranking
the *subject* above the surrounding history fixes both. It is still five
hard-coded passages; what changed is that the keyword index matches keywords.

**The E-value used to be on that list and is now real.** It claimed to say how
strong unmeasured confounding would have to be to overturn a recommendation, and
computed `q_values[0] / q_values[1]` — a ratio of two nearly-equal bounded means
— through the E-value formula. Over 60 patients it returned 1.000 to 1.617 with
11 under 1.1, and an E-value of 1.0 asserts that *no* confounding is needed. It
shipped inside the served `Recommendation` where nothing rendered it, so nothing
caught it. It now uses VanderWeele and Ding's continuous-outcome approximation on
the contrast the decision actually reports:

| status | n | E (point) | E (interval) | interval bound = 1.0 |
| --- | --- | --- | --- | --- |
| equipoise | 43 | 1.579 | **1.000** | 40/43 |
| recommend | 17 | 1.999 | 1.261 | 0/17 |

The second column is the one to quote — the bound on the confidence limit nearest
the null — and it is 1.0 exactly when the interval already contains zero, because
then nothing has to be explained away. So 1.0 now means something, and it lands
on the patients the agent declines rather than at random.

**Deleted rather than improved:** `SwitchingAwareOPE` used to publish an
`iptw_policy_value` — one patient's observed outcomes reweighted by `adherence ×
0.5^switched × 0.7^rescue`. Measuring the cohort ended it. Over 728 stage-rows,
`adherence` was identically 1.000 and rescue fired **zero** times, so two of the
three factors were dead and the whole weight collapsed to *double it if they
switched* — one invented constant, moving the published number by up to **0.112**
against outcomes near 0.64. And the estimand did not exist: IPTW recovers a
population policy value by correcting confounded assignment, so on a single
patient's three or four outcomes there is no counterfactual to recover. Fitting
the deviation model would have fixed the constant and left that untouched. It now
reports what it was standing in front of — the observed mean, the visit count, and
a plain tally of deviations — labelled descriptive, with no interval.

The value of this codebase is that a reader can tell the difference.

## Next build steps

Done: penalized Q-learning with backward induction; held-out IPW policy value;
sandwich standard errors and contrast-driven equipoise; cross-validated
stability; m-out-of-n bootstrap for the non-regular stages; a multi-stage cohort
with informative dropout and irregular visits, ingestible through Layer 1.

Also done: the visit-intensity model is fitted from the data (and measurably
does not help on this generating process, so it is off by default with the
numbers recorded beside the flag); the misspecified-nuisance arm of the
simulation; the joint bootstrap that measures the estimators' covariance instead
of bounding it; held-out policy values with bootstrap intervals, so an argmax
over three indistinguishable numbers is no longer mistaken for a ranking; a
backward-induction oracle to measure regret against; a coverage study that
sweeps a patient grid rather than one reference point; `Q-Pooled`, which turns
the shared-versus-stage-specific choice into a shrinkage parameter and beats both
endpoints; a power curve that prices abstention against cohort size; unit
validation with conversion; a fitted evaluation propensity replacing the
generator's; an explicit endpoint seam with EULAR response alongside the
free-text mapping; a specification test with measured false-positive rates that
runs on every fit; and an HTTP surface with a model card, on the standard
library, so `dependencies = []` still holds.

Performance, measured on the demo patient: a cold process pays **2.9s** to fit
the four estimators, fit the evaluation propensity, and bootstrap the held-out
values; each subsequent recommendation costs **~2ms**. The propensity fit is
about half of that cold cost and is what removes the generator from the
evaluation path. The oracle rollout benchmark is simulation-only
and computed on request, so it stays off the path of a process that just serves
a patient.

Next, in order:

1. **A versioned clinical knowledge base** keyed to `arms.py`, replacing the
   sample contraindication rules and the five hard-coded RAG passages. The
   composite action set is currently a literal in `estimation/actions.py`, and
   its breadth is load-bearing for whether a contraindication blocks a patient.
   `WHY_NOT_REASONS` used to be on this list as the one place Layer 5 asserted
   something the model did not produce; it is gone, replaced by the gap's own
   per-covariate decomposition.
2. **A learned state representation, if one is ever wanted.** The previous entry
   here offered three options for `GRUBaselineEncoder` — train it, shrink it, or
   drop the tail — and the tail is dropped. Once the out-of-distribution term
   that read `vector[:32]` was removed as unfirable, nothing read the vector at
   all, and its only surviving use was its own name and length in an audit line:
   177 µs per request, 29% of Layer 1, for a label. `build_patient_state` now
   costs 561 µs against 723 µs. Training a real encoder is still a coherent
   project; keeping an untrained one warm against that day was not.
3. **A clinician-facing view of the card.** The numbers are served
   (`cli serve`); what is not built is a reading surface for them. The
   interesting question there is not layout — it is whether an interface can
   make `equipoise` on half of patients read as the measured statement it is
   rather than as the tool failing.

Not on this list, deliberately: **more estimators**, and **a bigger cohort to
make the abstention rate look better**. `cli stability` cannot separate the ones
already here, and `cli power` shows the abstention rate is a statement about
sample size, not about the method.

## Research proposal

`docs/research_proposal.md` covers objectives, significance, architecture,
technical approach, and agent functions.
