# CLAUDE.md

TreatmentRx: a research-stage clinical decision-support framework with a legacy
RA prototype and a generic sequential-policy research engine. Breast cancer is
the only target: it is the only disease in the default registry, registered
closed, so a breast record is refused with its open gates and nothing is scored.
The RA workflow is the legacy reference, reachable only through
`TreatmentRxOrchestrator.legacy_ra()` or `serve --legacy-ra`.
See `docs/BREAST_FOCUS_PROTOCOL_20261020.md`. **Research scaffolding, not a
medical device.** Nothing here is clinically validated; the synthetic cohort is a
test fixture, not evidence.

## Project language

Keep project-authored documentation, Markdown files, reports, code comments, and
user-facing messages in English unless the user explicitly requests otherwise.
Preserve filenames, identifiers, numerical results, links, and source data when
translating prose; do not translate raw data or quoted source material in place.

## Commands

```bash
PYTHONPATH=src python3 -m unittest discover -s tests    # 1655 tests, optional research tests need terminal-research extras
PYTHONPATH=src python3 -m treatmentrx.cli demo          # one patient end to end
PYTHONPATH=src python3 -m treatmentrx.cli evaluate      # estimator scorecard
PYTHONPATH=src python3 -m treatmentrx.cli regimens      # synthetic dose-aware study + HTML case; research-only
PYTHONPATH=src python3 -m treatmentrx.cli stability     # k-fold + seed sweep (~10s)
PYTHONPATH=src python3 -m treatmentrx.cli inference     # sandwich vs bootstrap (~35s)
PYTHONPATH=src python3 -m treatmentrx.cli audit         # layer-by-layer evaluation (~5s)
PYTHONPATH=src python3 -m treatmentrx.cli coverage      # do the 95% intervals cover? (~76s)
PYTHONPATH=src python3 -m treatmentrx.cli coverage --candidate-set  # does the set hold the best arm? (~40s)
PYTHONPATH=src python3 -m treatmentrx.cli coverage --multiplicity   # what the all-pairs correction costs (~60s)
PYTHONPATH=src python3 -m treatmentrx.cli coverage --stages         # coverage at every stage, not only terminal (~40s)
PYTHONPATH=src python3 -m treatmentrx.cli misspecification  # estimator robustness (~15s)
PYTHONPATH=src python3 -m treatmentrx.cli misspecification --omitted-modifier  # blip basis too small (~4m)
PYTHONPATH=src python3 -m treatmentrx.cli misspecification --extra-modifier    # blip basis too big (~40s)
PYTHONPATH=src python3 -m treatmentrx.cli power          # data needed vs abstention (~85s, 4 cohort draws per size)
PYTHONPATH=src python3 -m treatmentrx.cli subgroups      # who does it abstain on? (~4s)
PYTHONPATH=src python3 -m treatmentrx.cli transfer       # fit at site A, score at site B (~50s)
PYTHONPATH=src python3 -m treatmentrx.cli specification  # is the blip basis missing a modifier? (~3s)
PYTHONPATH=src python3 -m treatmentrx.feedback.decision_surface   # what each decision rule costs (~4m)
PYTHONPATH=src python3 -m treatmentrx.feedback.ensemble_agreement  # do the two serving members converge? (~6m)
PYTHONPATH=src python3 -m treatmentrx.feedback.nuisance_headroom   # what could a better propensity buy? (~3m)
PYTHONPATH=src python3 -m treatmentrx.cli serve           # HTTP on 127.0.0.1:8371, stdlib only; breast target, closed
PYTHONPATH=src python3 -m treatmentrx.cli serve --legacy-ra  # the legacy RA reference workflow instead
```

```bash
curl -s localhost:8371/model | python3 -m json.tool          # what it was fit on, what it won't say
curl -s -XPOST localhost:8371/recommend -d @bundle.json      # a FHIR bundle in, a Recommendation out
```

Research studies are opt-in and never on the serving path. Each has a protocol
and results document in `docs/`; `docs/RESEARCH_STATUS.md` says what each does
not establish.

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.pipeline_validation     # refit the whole workflow; all-pair coverage against three references (~3m)
PYTHONPATH=src python3 -m treatmentrx.feedback.coverage_diagnosis      # one suspected cause of undercoverage per variant (~25m with 8 jobs)
PYTHONPATH=src python3 -m treatmentrx.feedback.matched_continuation_study --output-dir artifacts/matched-continuation-v1
# independent frozen-policy targets, bounded terminal models and durable bootstrap records
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_inference --output-dir artifacts/terminal-inference-v1
# terminal-stage interval diagnosis: oracle SD, B=40/80/400, t(B-1), sandwich (~25m with 12 jobs)
PYTHONPATH=src python3 -m treatmentrx.feedback.stage_inference --output-dir artifacts/stage-inference-v1
# stage-1 diagnosis, fixed frozen policy, B=200 t(199) vs oracle SD (~4h on 3.9; run detached)
PYTHONPATH=src python3 -m treatmentrx.feedback.support_sizing --output-dir artifacts/support-sizing-v1
# terminal coverage vs per-arm stage-2 support, five entry sizes (~70m)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.transport_calibration --output-dir artifacts/transport-v1
# auxiliary retention transport: constant, slope and arm-only source shifts; B=40 t(39)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.transport_diagnostic --output-dir artifacts/transport-diagnostic-v1
# size/power of the arm-level transport score test (source error carried) (~3m)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.arm_calibration --output-dir artifacts/arm-calibration-v1
# arm-aware calibration and a re-gated estimator, judged on contrast coverage (~1h)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.policy_variation --output-dir artifacts/policy-variation-v1
# stage-1 coverage across ten learned policies (~30m)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.stage_zero_inference --output-dir artifacts/stage-zero-v1
# stage-0 diagnosis: joint-path rule in every draw, B=40 t(39) vs oracle SD (~50m with compiled paths)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.policy_reuse --output-dir artifacts/policy-reuse-v1
# one cohort: policy on the same data, a random half, or an independent cohort (~2h)
# add --version policy-reuse-v2 for the N=800 stage-1 replication with the empty-cell fallback (~1.5h)
# or --version policy-reuse-v3 for stage-0 reuse, independent vs same_data, prior-TNF rule (~2h)
# Long studies: run with python3.11 (bit-identical to 3.9; never 3.12+, whose float sum()
# differs), detached from the session, from a worktree at the frozen commit.
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_sharing --output-dir artifacts/terminal-sharing-dev-v1 --jobs 8
# kappa x omitted-modifier x N phase diagram of stage pooling; exact values, no rollout error (~5m)
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_sharing_probe --output-dir artifacts/terminal-sharing-probe-v1 --jobs 8
# why misspecification enlarges sharing's cost (N=40,000 limits + fresh replication) and confirmation sizing
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_sharing_confirmation --output-dir artifacts/terminal-sharing-confirmation-v1 --jobs 12 --launch
# frozen 4,540-dataset confirmation; refuses unless the source matches the manifest and --launch is given
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_headroom --phase fixture --replicates 1 --output-dir artifacts/terminal-headroom-fixture --jobs 8
# can contrast stacking or an 11-learner library beat the best learner? simulator-chosen weights;
# the screen itself (protocol: docs/TERMINAL_HEADROOM_PROTOCOL_20261021.md) drops --phase/--replicates
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_stack --phase fixture --replicates 1 --output-dir artifacts/terminal-stack-fixture --jobs 8
# do CV-learned Stack-11 weights beat every single learner? the study (210/world, protocol
# docs/TERMINAL_STACK_LEARNING_PROTOCOL_20261022.md) drops --phase/--replicates; from a worktree add --inputs-root
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_loss_stack --phase fixture --replicates 1 --output-dir artifacts/terminal-loss-stack-fixture --jobs 8
# two-part gate (approved 2026-12-07): Stack-11, then LS-11, vs every fixed learner and the CV-chosen one;
# docs/TERMINAL_LOSS_STACK_PROTOCOL_20261116.md; the study (1,295 datasets) needs a matching manifest and --launch
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_confounding --phase development --output-dir artifacts/terminal-confounding-dev-v1 --jobs 8
# the same gate when treatment follows severity and its probabilities are estimated; then --freeze DEV_DIR;
# gate and stress need the manifest and --launch; docs/TERMINAL_CONFOUNDING_PROTOCOL_20261207.md
PYTHONPATH=src python3 -m treatmentrx.feedback.target_alignment        # stage-specific target diagnostics; feedback only
PYTHONPATH=src python3 -m treatmentrx.feedback.priority_study          # reference bridges, paired selection, support stress worlds, sizing
PYTHONPATH=src python3 -m treatmentrx.feedback.benefit_stability       # assignment stabilisation and augmented continuation
PYTHONPATH=src python3 -m treatmentrx.feedback.patient_benefit_study   # three-stage fictional patient-benefit world
PYTHONPATH=src python3 -m treatmentrx.feedback.oncology_readiness --profile breast_hr_positive_her2_negative_metastatic
#   draft oncology data contract; registers nothing
PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.demo --world W1
#   fictional patient-agent demo; a sub-project with its own tests and docs (breast_patient_agent/README.md)
PYTHONPATH=src python3 -m treatmentrx.feedback.contrast_revision       # dose-contrast selection
PYTHONPATH=src python3 -m treatmentrx.feedback.profile_audit_sizing    # prospective audit sizing
PYTHONPATH=src python3 -m treatmentrx.feedback.switching_revision      # boundary-aware continuation
PYTHONPATH=src python3 -m treatmentrx.feedback.assignment_profiles     # assignment ridge/temperature and profile checks
PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_stability    # partial-pooling stabilisation ablation
PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_revision     # continuation redesign diagnostic
PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_v3          # prespecified v3 uncertainty study
PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_revision    # v2 diagnostic comparison
PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_validation  # uncertainty milestone
```

## Current status

Research scaffolding; every clinical gate is closed. Dated per-study notes,
including those moved out of this file on 2026-10-21, are in
`docs/RESEARCH_STATUS.md`; the defect record is `docs/INVARIANTS.md`.

- **Primary question (2026-10-21).** When is sharing the treatment contrast
  across decision stages more reliable than estimating it per stage, and does a
  data-driven choice of how much to share keep its value under a wrong disease
  model and a shifted population? `feedback/terminal_sharing.py`, protocol and
  results in `docs/TERMINAL_SHARING_{PROTOCOL,RESULTS}_20261021.md`. The
  320-dataset development pilot finds a crossover that moves with N; CV
  partial pooling closes 58-99% of the gap beyond it, with a 15-20% chance of
  losing more than .02 at N = 300 below it. CV argmax is frozen as primary.
  The P6 probe (`docs/TERMINAL_SHARING_PROBE_RESULTS_20261021.md`, 6/6
  predictions) shows misspecification enlarges sharing's cost structurally,
  not through estimation; one cell (kappa .25, constant x*y, N 300) breaches
  the accepted loss rate. The confirmation is frozen
  (`docs/TERMINAL_SHARING_CONFIRMATION_PROTOCOL_20261022.md`, 4,540 datasets,
  that cell's H3 a prespecified likely failure at the unchanged .25 tolerance)
  but not launched.
- **Two-part ensemble gate passed (2026-12-08).** Stack-11, then LS-11, on 1,295
  randomized synthetic datasets; LS-11 also beats Stack-11 directly (+.0094, SE
  .0007). The gate is easier than the first study's, whose failure stands. See
  `docs/TERMINAL_LOSS_STACK_RESULTS_20261208.md`. Next: non-randomized treatment.
- **Stop refining terminal selectors.** The 2026-10-17 to 10-20 ensemble,
  selection, cross-fit and fold screens did not beat selecting one learner;
  stage-adaptive gains appeared only in the stage-specialist world. The
  2026-10-22 headroom screen (`docs/TERMINAL_HEADROOM_RESULTS_20261022.md`)
  shows Stack-11 headroom of .022-.060 in 4 of 8 worlds (Vote-11 also has
  headroom in three). The learned-weight study completed 1,680 datasets:
  4/8 hypotheses passed, the overall statistical gate failed, and two numerical
  flags remain. See `docs/TERMINAL_STACK_LEARNING_RESULTS_20261023.md`.
  Status reporting now separates statistical and integrity gates. The fresh
  matched-policy diagnostic is defined in
  `docs/TERMINAL_STACK_DIAGNOSTIC_PROTOCOL_20261023.md`; no selector is changed.
  Its eight-cohort results suggest score error dominates, but two cohorts miss
  the precision budget: `docs/TERMINAL_STACK_DIAGNOSTIC_RESULTS_20261023.md`.
  The follow-up is `feedback/terminal_score_audit.py`, protocol
  `docs/TERMINAL_SCORE_AUDIT_PROTOCOL_20261023.md`: fresh cohorts, 32,000
  assessment particles, then independent scoring with policies and FQE frozen.
  It does not change the learner library, selector or completed evaluations.
  Completed after separately recorded interruption recovery on 2026-10-25:
  all eight precision budgets pass; independent score error is smaller in all
  four worlds, while bank reduction also loses test value in three. See
  `docs/TERMINAL_SCORE_AUDIT_RESULTS_20261023.md`. Next: matched scoring roles
  and a fixed-policy regularized FQE comparison; no default was promoted.
- **Sharing semantics.** kappa=0 shares immediate increments, not necessarily
  terminal Q-contrasts. The fixed unnormalized penalty also changes relative
  strength with N. Read `docs/SHARING_TARGET_CLARIFICATION_20261023.md` before
  interpreting the frozen sharing confirmation; it remains unlaunched.
- **Breast focus is blocked on people, not code.** Breast is registered closed
  (2026-10-22): `diseases.breast_open_gates()` reads its open gates live from
  `examples/breast_focus_protocol_v1.json`, and no workflow implementation
  exists, so it cannot score. Twelve clinical choices, three reviewer records and
  an eligible longitudinal cohort are pending (`docs/BREAST_FOCUS_PROTOCOL_20261020.md`).
  The one-decision breast fixture is degenerate (78/80 identical policies).
- **Serving.** `Q-Pooled` and `dWOLS-Shared` are averaged only where they
  estimate the same thing, at the final visit; before it `Q-Pooled` decides
  alone (invariant 87). `RECOMMEND` needs a singleton simultaneous candidate
  set and a lower bound above the care-goal threshold.
- **The served intervals undercover at stage 1**, mostly because the blip basis
  cannot represent current ALT (invariants 87, 89; `docs/COVERAGE_DIAGNOSIS.md`).
  Frozen-policy inference is qualified at every stage at N=800 in the baseline
  world (`docs/STAGE_ZERO_INFERENCE_RESULTS_20261011.md`).
- **Abstention is high, not proof of safety.** Six clinical decisions block the
  next RA study (`docs/OPEN_CLINICAL_DECISIONS.md`). Professor email remains on hold.
- **Figures in `docs/INVARIANTS.md` are historical**: check the recorded protocol
  and artifact before quoting one; do not rerun completed experiments to recover
  their results. Long studies: python3.11 or 3.9, never 3.12+, detached, from a
  worktree at the frozen commit; completed artifact roots are immutable.

## Hard constraints

- **Python 3.9 runtime.** Every module starts with `from __future__ import
  annotations`; keep it. No `match`, no PEP 604 unions outside annotations, no
  `X | Y` in `isinstance`.
- **Zero third-party dependencies.** `dependencies = []` is deliberate. Linear
  algebra lives in `estimation/linalg.py`. Do not reach for numpy/scipy without
  the user asking — the constraint is what keeps the prototype auditable and
  installable anywhere.
  Exception explicitly authorized for the 2026-10-17 terminal research track:
  lazy numpy/sklearn imports in `estimation/terminal_ensemble.py` only, installed
  through the pinned optional `terminal-research` extra. The other `terminal_*`
  research modules use numpy through its `backend()`, so they need the extra
  too. The 2026-10-21 headroom screen adds one lazy sklearn import (its pinned
  boosting recipe) in `estimation/terminal_headroom.py`, since its protocol keeps
  the ensemble module frozen. None of them is imported by serving; tests retain
  the core boundary.
- **Determinism.** The cohort is seeded (`training.COHORT_SEED`) and models are
  fit lazily once per process. A given commit must always produce the same
  recommendation for the same patient. The only wall-clock value anywhere is the
  audit-event timestamp, and `test_orchestrator.py` enforces that.

## Input data

`docs/INPUT_DATA.md` specifies what a record must contain — the FHIR subset the
adapter reads, the observation codes with their units and plausible ranges, which
six of them actually reach the estimators, the rejection rules, and the separate
and much larger contract a *training* cohort has to satisfy. Read it before
changing `data/fhir.py`, `data/contract.py`, `data/units.py` or either basis in
`estimation/basis.py`; they have to agree and the doc is where that agreement is
written down.

Three things a real deployment must set or supply, each with a seam and a
measured default: the **endpoint** (`data/endpoints.py` — what a stage's outcome
*is*), the **units** (`data/units.py` — checked, converted, or rejected), and
the **propensity** (`estimation/propensity.py` — fitted, never the generator's).

A fourth has a seam and an *unmeasured* default, which is the difference worth
knowing: **how old a covariate may be** (`SAFETY_LAB_MAX_AGE_DAYS`). The other
three carry numbers this cohort produced; this one cannot, because every
simulated observation is drawn fresh at every visit. `docs/OPEN_CLINICAL_DECISIONS.md`
collects it with the three other parameters only a clinician can set.

## Layout

One package, six layers, one direction:

```text
treatmentrx/
  domain.py      clinical objects (PatientRecord, StageRecord, SafetyFlag, ...)
  contracts.py   the six layer handoffs (PatientState, RegimeEstimate, Decision,
                 SafeDecision, Recommendation, FeedbackReceipt)
  arms.py        the canonical treatment-arm vocabulary
  formulary.py   the molecules each arm may be prescribed as, and their hazards
  simulation/    the cohort with known blips, plus a FHIR exporter so
                 simulated patients re-enter through Layer 1;
                 `survival_cohort.py` is the same contract for a
                 time-to-event endpoint, with `estimation/survival_dwols.py`
                 the estimator scored against it; both wired to nothing yet;
                 `population/` holds seeded streams and versioned demographic
                 tables, research-only and kept off the serving path by
                 `tests/test_baseline_pins.py`
  data/          Layer 1  → PatientState
  estimation/    Layer 2  → RegimeEstimate[]
  decision/      Layer 3  → Decision
  safety/        Layer 4  → SafeDecision
  agent/         Layer 5  → Recommendation
  feedback/      Layer 6  → FeedbackReceipt, plus the opt-in research studies
                 above; `qualified_reference.py` is the integrated reference
                 the coverage studies score against
  orchestrator/  sequencing only, no clinical logic
  diseases.py    disease registry: breast is the closed default target, RA the
                 legacy reference; closed or unknown diagnoses fail closed
  service.py     HTTP transport only, no clinical logic
```

`breast_patient_agent/` is a self-contained sub-project (the fictional patient-agent
simulation: its `patient_agents` package, tests and plan). It imports only the
seeded streams from this package, and nothing here imports it.

There was previously a second package (`precisionrx_agent`) implementing the same
agent. It is gone. If you are tempted to add a parallel path, don't — the fork
produced a real clinical divergence, and the notes below are the scar tissue.

## Invariants — do not break these silently

The record itself, one defect per entry with the measurement that found it, is
`docs/INVARIANTS.md`. It is long on purpose and it is not loaded here; read the
entries a row below points to before changing that component.

### Where to look first

The invariants in `docs/INVARIANTS.md` are one defect each, in the order each was found. That is
the right order for the record and the wrong one for a reader about to change
something — `q_values` alone appears in **seventeen** entries, spread from 5 to 87.
So this is the other index: the thing you are touching, and every invariant that
has already gone wrong on it. Read the row before the diff, not after.

| touching | read |
| --- | --- |
| `q_values`, and anything that ranks from them | 5, 9, 32, 40, 45, 46, 53, 54, 55, 56, 58, 68, 71, 73, 79, 85, 87 |
| `recommended_arm` / `top_scored_arm` | 2, 5, 36, 46, 48, 59, 79 |
| what the card decomposes | 32, 54, 56, 57, 58, 60, 71 |
| standard errors and the covariance | 38, 58, 65, 66, 68, 74, 82 |
| `linalg` | 23, 38, 66, 67, 68, 72, 74, 77 |
| the serving ensemble | 16, 18, 19, 42, 46, 53, 56, 71, 82, 87 |
| the candidate set and the abstention rate | 21, 22, 24, 32, 55, 77, 84, 87 |
| the arm and molecule vocabularies | 3, 62, 63 |
| Layer 1 ingestion and the contract | 6, 13, 51, 64, 85 |
| policy value and off-policy evaluation | 30, 39, 41, 42, 43, 83, 86 |
| the validation gate | 14, 25, 41, 79, 80 |
| the blip basis | 57, 68, 72, 89 |
| the safety layer | 1, 35, 54, 61, 70, 81 |
| `cli audit` and the layer sections | 2, 33, 36, 62, 65, 66, 69 |
It reaches **64 of 89**. The rest are one-offs — a single
component, found once, unlikely to be what you are holding — and they are not
listed here because a row of one is not an index, it is a search result.
`tests/test_docs.py` derives this table from the invariant bodies and fails when
it goes stale, which is the only thing that makes an index worth having.

## Conventions

- Docstrings explain *why* a method was chosen and what it does not guarantee —
  match that register. Comments earn their place by explaining a clinical or
  statistical reason, not by restating the code.
- Dataclasses are `frozen=True`; construct new ones with `replace()` or
  `StageRecord(**(record.__dict__ | {...}))` rather than mutating.
- Tests assert on quantities (parameter recovery, policy value, calibration,
  standard errors), not on plumbing. When behaviour changes, prefer making a test
  data-driven over hard-coding the new answer.
- Anything that refits from scratch (stability, bootstrap) is a CLI command, not
  something on the inference path.
