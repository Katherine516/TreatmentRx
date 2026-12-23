# Research status: notes by study

## Where personalizing can matter, and the non-randomized test's size, 2026-12-15

The [world screen](../breast_patient_agent/docs/WORLD_SCREEN_RESULTS_20261215.md)
valued the best possible policy exactly in 96 fictional worlds. None leaves 0.02
benefit beyond the best one-question rule chosen with full knowledge of the
world (largest 0.0195). In a pilot of three late-report worlds, LS-11 beat
"intensify if active" and a simple rule learned from the same records, but the
single learner `q_shared_Y` averaged 0.0022 higher, so the study stopped as
frozen. It does not establish that the combination beats every learner, beats
the best simple rule, or reduces advanced disease (higher in two of three).

The [diagnosis](TERMINAL_CONFOUNDING_DIAGNOSIS_20261215.md) traces the
non-randomized test's 4,762 datasets mainly to one patient's misestimated
treatment probability, which broke the cross-validated comparator. Keep the cap;
re-plan with self-normalized scores on fresh data. The repaired size, 1,328, is
post hoc and is not a study size.

The E5 reassessment-scheduling studies are closed; no confirmation is planned.

## Study E5q development, 2026-12-15

The [trajectory reconstruction](../breast_patient_agent/docs/STUDY_E5Q_RESULTS_20261215.md)
reused E5p's 40 cohorts under the original allocation and a shift of 100
slots from month 12 to month 6. In rolling service with oldest first at
month 6 and optimization thereafter, the primary 36 had 1.37 fewer advanced
cases per 10,000 at month 12. At month 24 the change was −0.50 [−1.20,
+0.20]. Displaced appointments accounted for much of the offset. The
[supplement](../breast_patient_agent/docs/STUDY_E5Q_EARLY_RESULTS_20261215.md)
traces service, orders and progression by recovery group and varies the
month-6 optimizer fit. Keep equal CW as a research reference, retain the
original thresholds and hold fresh confirmation.

## Study E5p development, 2026-12-15

The [priority and capacity replay](../breast_patient_agent/docs/STUDY_E5P_DEVELOPMENT_RESULTS_20261215.md)
used 40 archived synthetic cohorts with three paired futures. On the primary
36, oldest first at month 6 followed by protected optimization increased
month-24 progression by 1.04 per 10,000 in batch and 0.76 in rolling versus
optimization throughout. Moving 100 slots from month 12 to month 6 improved
rolling net benefit under the hybrid policy, with little change in batch.
No transfer excluded excess progression in both recovery groups at both
checkpoints. No schedule met the 0.001 net target in both services. Keep
the original split as a reference and study paired onset times, displaced
requests and rolling assignment stability before using fresh cohorts.

## Study E5o development, 2026-12-14

The [factorial replay](../breast_patient_agent/docs/STUDY_E5O_DEVELOPMENT_RESULTS_20261214.md)
used 40 archived synthetic cohorts. On the 36 outside the earlier solver
probe, an independent larger fit halved month-18 allocation forecast error.
The combined score and search changes improved net B24 over E5n NB in
both services. Gains over oldest first were 0.000640 in batch and
0.000321 in rolling, below the 0.001 target. Both recovery groups had
less progression than under oldest first. Compared with E5h, progression
fell in the slow-recovery group and rose in the other group. E5p tested
month-6 prioritization and small shifts in reassessment capacity.

## Study E5n development, 2026-12-13

The [grouped solver study](../breast_patient_agent/docs/STUDY_E5N_DEVELOPMENT_RESULTS_20261213.md)
replayed 40 archived cohorts. Both protected rules passed the activity
checks at months 6, 12 and 18 in batch and rolling services. In the 36
cohorts outside the earlier solver probe, the access rule gained 0.001099
in batch and 0.000560 in rolling over oldest first. Adding progression
protection by function band yielded 0.000404 and 0.000222. Neither passed
the [two-service value requirement](../breast_patient_agent/docs/e5n_replay/decision.json).
No fresh 20-cohort experiment was launched. Keep confirmation on hold.
Check forecast calibration at month 18 and test a combined search on
archived trajectories before considering new cohorts.

## Study E5m development, 2026-12-13

The [function-based access study](../breast_patient_agent/docs/STUDY_E5M_DEVELOPMENT_RESULTS_20261213.md)
tested two scheduling rules at months 6, 12 and 18. Preserving reassessment
counts by observed function and prior request (A) passed all six replay
settings. Adding per-category progression floors (B) passed only rolling
month 18. In 20 independent synthetic cohorts, A reduced progression in
both recovery groups compared with oldest first but missed the net B24
threshold. Against E5h, A improved slow-group access and progression but
increased progression in the other group and reduced net benefit. A separate
four-cohort solver diagnostic improved B in 113 of 132 windows. Keep oldest
first as the research reference and hold confirmation. Compare solvers
under identical protections on the larger archive next.

## Study E5l development, 2026-12-13

The [recovery and access study](../breast_patient_agent/docs/STUDY_E5L_DEVELOPMENT_RESULTS_20261213.md)
replayed 12 schedules on 40 archived synthetic cohorts. All three visits
contributed to higher progression in slow recovery under HHH versus DDD.
Months 12 and 18 accounted for 81% of the batch reach loss. The frozen
month-6 substitution DHH improved slow reach in 20 fresh cohorts by
0.286 percentage points in batch and 0.227 in rolling versus HHH. Slow
progression changed by −1.15 and −0.70 per 10,000, with the rolling interval
crossing zero. Other progression rose by 4.08 and 3.30. The cross-service
mechanism test failed. DHH also failed the additional protection check
versus DDD in both services. Retain DDD as reference, hold confirmation
and evaluate access by observable function level and change at all visits.

## Study E5k development, 2026-12-13

The [repeated-trajectory experiment](../breast_patient_agent/docs/STUDY_E5K_DEVELOPMENT_RESULTS_20261213.md)
replayed 20 paired futures on each of 40 archived E5i and E5j cohorts. In
batch service, the full switch and midpoint reduced advanced outcomes by 1.23
and 0.65 per 10,000 relative to E5h. The full switch added 5.62 sustained
declines per 10,000. The midpoint estimate was near zero, with poor forecast
ranking for this endpoint. Both reduced mean function and net benefit.
E5h and E5j passed the combined batch screen against oldest first. Neither
passed rolling. The exploratory slow-recovery subgroup showed lower reach
and more advanced outcomes with both. Retain oldest first, investigate
the subgroup difference and hold confirmation.

## Study E5j development, 2026-12-13

The [month-6 midpoint study](../breast_patient_agent/docs/STUDY_E5J_DEVELOPMENT_RESULTS_20261213.md)
recovered 39.2% of the available predicted progression improvement in batch
replay and 25.4% under rolling deadlines. On 200,000 fresh simulated histories,
E5j had three more advanced outcomes and 14 more sustained declines than E5h.
Both event differences were uncertain. Mean function and net benefit were
lower. E5i's full month-6 switch yielded six fewer advanced outcomes than
E5h in these cohorts, compared with 61 fewer in the original experiment.
Retain oldest first and assess forecast reliability before further optimization.

## Study E5i development, 2026-12-13

The [20-cohort factorial experiment](../breast_patient_agent/docs/STUDY_E5I_DEVELOPMENT_RESULTS_20261213.md)
found that switching from E5h to E5d at months 6, 12 and 18 reduced advanced
outcomes by an estimated 2.750, 1.300 and 0.125 per 10,000 starters respectively.
The month-18 interval included zero. Switching only month 6 yielded 61 fewer
advanced outcomes and 117 more sustained declines than E5h, with 23 more
advanced outcomes and 301 fewer sustained declines than E5d. No schedule
qualified. Keep oldest reports first and evaluate a partial month-6 progression
target while preserving E5h's predicted prevention of sustained decline.

## Study E5h development, 2026-12-13

The [protected month-12 study](../breast_patient_agent/docs/STUDY_E5H_DEVELOPMENT_RESULTS_20261213.md)
produced 94 fewer sustained declines than full E5f and 202 fewer than oldest
reports first. Changing the month-18 rule had little effect on this contrast.
Against E5d, H produced 459 fewer sustained declines and 68 more advanced
outcomes. Overall and observed-group progression missed the decision rule.
Hold confirmation and isolate the progression effect of each visit.

## Study E5g development, 2026-12-12

The [E5g study](../breast_patient_agent/docs/STUDY_E5G_DEVELOPMENT_RESULTS_20261212.md)
found full joint forecast protection feasible in 371/480 archived groups and
359/480 on fresh base-service histories. Switching from E5e to E5f at month
12 increased sustained decline by 3.95 per 10,000 on average across the two
month-6 strategies. The excess emerged at month 24. The joint policy lowered
net benefit versus E5f without a clear reduction in either event. No arm met
all requirements. Hold confirmation and test retaining E5e's forecast
protection against sustained decline at month 12 with E5f at month 6.

## Study E5f development, 2026-12-12

The [E5f replay and 20-cohort experiment](../breast_patient_agent/docs/STUDY_E5F_DEVELOPMENT_RESULTS_20261212.md)
found valid whole-patient assignments for 91 of 91 month-6 and 107 of 116
month-12 E5e fallbacks. Across 200,000 new simulated histories, E5f produced
360 fewer sustained declines and 78 more advanced outcomes than E5d. It
produced 159 more sustained declines than E5e. Net benefit cleared the base
threshold against oldest reports first. Overall progression, observed-group
progression and sustained decline missed their bounds. Hold confirmation
and test whether both protections can be retained on the same queues.

## Study E5e development, 2026-12-12

The [E5e development study](../breast_patient_agent/docs/STUDY_E5E_DEVELOPMENT_RESULTS_20261212.md)
isolated the E5d progression buffer and tested a separate policy for sustained
functional decline. On 200,000 simulated histories the new policy produced 443
fewer sustained declines and 116 more advanced outcomes than E5d. It missed the
overall and subgroup progression criteria and the net benefit requirement relative
to oldest reports first. Hold confirmation. Check feasibility of the early
allocations and validate the functional outcome against a real workflow.

## Study E5d development, 2026-12-12

The [paired 20-cohort E5d experiment](../breast_patient_agent/docs/STUDY_E5D_DEVELOPMENT_RESULTS_20261212.md)
reached 2,260 more simulated patients than E5c with the same 100,000 requests.
All six observed subgroup levels passed the access checks. Against oldest reports
first, overall progression, subgroup progression and minimum net benefit missed
their bounds. More patients experienced consecutive visits below starting function
despite a higher terminal mean. Keep oldest reports first as the research reference.
Review sustained decline and the site workflow before further development.

## Study E5c development, 2026-12-12

The [E5b decisions](../breast_patient_agent/docs/STUDY_E5B_DECISIONS_20261212.md)
led to [a separate 20-cohort low-capacity study](../breast_patient_agent/docs/STUDY_E5C_DEVELOPMENT_RESULTS_20261212.md).
Joint ranking improved function and net benefit relative to oldest reports first.
The advanced-disease difference was −0.0365 percentage points with a 95% interval
from −0.0783 to +0.0053. Retain oldest reports first as the research reference.
Investigate subgroup access and [audit the site workflow](../breast_patient_agent/e5c/README.md#local-workflow-timing-audit)
before planning confirmation. The original E5b decisions remain on record.

## Study E5b development, 2026-12-12

In [20 new paired synthetic cohorts](../breast_patient_agent/docs/STUDY_E5B_DEVELOPMENT_RESULTS_20261212.md),
the constrained reassessment policy reduced advanced disease relative to oldest
reports first by 0.1155 and 0.1195 percentage points at 0.5 and 1.0 requests per
starting patient. Only the 0.5 setting cleared all development criteria. Mean
function fell slightly at both settings. Retain the 1.0 failure, resolve the
functional margin and [calibrate the workflow](../breast_patient_agent/docs/E5B_WORKFLOW_DATA_20261212.md)
before independent confirmation. E4 and E5 remain completed studies.

## Study E5 development, 2026-12-12

The [E5 report](../breast_patient_agent/docs/STUDY_E5_DEVELOPMENT_RESULTS_20261212.md)
compares adaptive reassessment in 20 paired synthetic cohorts. At one request per starting
patient, prioritizing estimated benefit passed the development criteria against random
allocation and no reassessment. It increased advanced disease by 0.343 percentage points
against prioritizing the oldest reports. At half a request it also missed the progression
criterion against random allocation. Use oldest reports first as the active comparator
in a separately specified follow-up. E4 remains a completed result, including its
unsuccessful treatment-selection hypotheses.

## Study E4 development, 2026-12-12

The [E4 results](../breast_patient_agent/docs/STUDY_E4_DEVELOPMENT_RESULTS_20261212.md)
compare eight policies in 20 paired development cohorts per scenario. The learned
filter improved disease probabilities. Under variable delays, the guarded LS-11 policy
increased simulated advanced disease by 1.195 percentage points versus simple advice.
Prioritize an audit of assessment and release times before a prospective study of
targeted reassessment. No confirmation of this policy is recommended.

## Exploratory follow-up, 2026-12-12

The [development report](../breast_patient_agent/docs/FOLLOWUP_RESULTS_20261212.md)
compares timing rules on 20 archived development fits and examines what the agents can
learn with imperfect information. The delayed-report scenario exposed a conflict between
the composite endpoint and disease progression. The report includes a separate progression
check, an adapted LS-11 comparison and an isolated patient-choice experiment.
These results do not extend the E1 confirmation sample.

## Study E1 confirmation, 2026-12-12

The [confirmation report](../breast_patient_agent/docs/STUDY_E1_CONFIRMATION_RESULTS_20261212.md)
compares 100 fresh S1 fits with the separate 20-fit pilot. The estimated gain from timing learned advice was
+0.002130 B24 (97.5% interval 0.001654 to 0.002607). Switching to a learned action at the same gate yielded
−0.000022 (−0.000055 to +0.000012). All fits passed integrity checks, including a fit where calibration
prevented any advice. The unrestricted simple rule beat the selective agent in all 100 fits while offering
advice about four times as often. This is a simulation result under one observation and clinician model.

## Two-part ensemble gate, 2026-12-08

[Results](TERMINAL_LOSS_STACK_RESULTS_20261208.md): 1,295 of 1,295 datasets, no
failures, integrity passed. Stack-11 passed the two-part gate and LS-11, tested
second, also passed. Against the CV-chosen learner the eight-world mean gain is
+0.0158 (SE 0.0010) for Stack-11 and +0.0252 (SE 0.0009) for LS-11; LS-11 beats
Stack-11 directly by +0.0094 (SE 0.0007). Its penalty adds nothing over plain
nonnegative least squares. Predictions L4 and L5 failed. The gate is easier than
the first study's, was written after that study failed, and the failure stands.
Not established: non-randomized treatment, other worlds, or any clinical claim.

## Precision-qualified fixed-policy score audit, 2026-10-25

[The 2026-10-23 protocol's results](TERMINAL_SCORE_AUDIT_RESULTS_20261023.md)
are complete: eight fresh N=1000 cohorts, 32000 assessment particles and 8000
independent observed audit patients per cohort. All numerical checks and all
24 paired assessment precision checks pass (maximum MCSE 0.000989 versus 0.002).
The original process was interrupted after assessment but before any audit result
was saved. Recovery used the same frozen fits, source, environment and seeds in
a separate directory; it did not repeat assessments or replace failed results.
The interruption remains in the recovery ledger. Eight recovered audits completed
with zero recorded scientific failures; status is qualified development diagnosis,
not confirmation, calibrated coverage or clinical release.

Original CV relative-gain error exceeds the absolute refit shift in every cohort.
Independent DR mean absolute error is smaller in all four worlds (0.002853-0.007057
versus original CV 0.010353-0.104196). Different audit N and fold averaging prevent
attributing that entire reduction to selection optimism. One retained delayed
cohort has a paired standardized error of +2.804. Audit SE remains much larger
than reference MCSE in most cohorts; the final-stage correction has the largest
diagonal variance, with non-negligible cross-stage covariance.

The 854-vector bank is more optimistic than the 12-vector bank in every world,
but has greater independent test gain in three worlds. All three descriptive
predictions hold, but neither a smaller-bank default nor ensemble superiority
follows. Next: match independent scoring roles to CV, compare the existing
regularized spline FQE on fixed policies, then test one structured candidate bank
before a fresh full-procedure evaluation. No learner or serving recipe changed.

All 14576 files pinned before recovery remain unchanged, including the original
14356 historical files and completed assessment artifacts. All eight raw cohorts
and the summary reconstruct. Full regression passed 1609 tests before recovery;
the four added recovery tests and 23 documentation tests subsequently passed.
Current discovery is 1613 tests, not a claim of a second full-suite run.

## Matched-policy Stack-11 diagnostic, 2026-10-23

[Eight fresh cohorts](TERMINAL_STACK_DIAGNOSTIC_RESULTS_20261023.md) completed,
zero failures, all numerical checks passed. Mean absolute relative-gain score
error exceeds mean absolute refit shift in all four sampled worlds; refitting
improves Stack's own estimated value in all eight cohorts. These are two cohorts/world,
not confirmation. Both complementary-world cohorts miss the prespecified paired
MCSE budget (maximum 0.003406 versus 0.002), so the diagnostic remains formally
**inconclusive** despite all three descriptive predictions holding. Do not
relax the budget or rerun these seeds. Next: prospectively improve assessment
precision and diagnose score variance/bias before changing the policy learners.
All 14,152 pre-existing artifact files were preserved byte-for-byte.
Full regression passed all 1,599 tests with no skips (1,988.107 seconds);
200 focused regression tests also passed.

## Stack-11 completion and reporting clarification, 2026-10-23

The completed learned-weight study has 1,680/1,680 records, zero fit failures,
four rejected hypotheses of eight and a failed statistical gate. Two records
fail the three-MCSE stochastic reference check; all direct/vectorized checks
pass. Original artifacts and protocols remain unchanged. See
[the results](TERMINAL_STACK_LEARNING_RESULTS_20261023.md).

New reporting separates statistical hypotheses, completeness/numerical/comparator
integrity, and overall passed/failed/inconclusive status. Missing planned records
or unresolved numerical flags cannot produce an overall pass. A separate
[eight-cohort diagnostic](TERMINAL_STACK_DIAGNOSTIC_PROTOCOL_20261023.md)
separates matched-fold-policy score error from full-cohort refit shifts; it is
development work, not another confirmation or a new selector.

[Sharing terminology](SHARING_TARGET_CLARIFICATION_20261023.md) now explicitly
distinguishes immediate effects, continuation-value contrasts and imposed fitted
coefficient sharing. The frozen sharing confirmation has not been launched.

## Learner-combination headroom screen, 2026-10-22

See [the results](TERMINAL_HEADROOM_RESULTS_20261022.md), the
[protocol](TERMINAL_HEADROOM_PROTOCOL_20261021.md) and the dated
[tie-break amendment](TERMINAL_HEADROOM_AMENDMENT_20261022.md). In the
professor's simple B24 design at N = 1,000, 160/160 datasets completed with all
numerical checks passing. With weights chosen using simulator truth, stacking
eleven learners' treatment contrasts beats the best single learner by
0.022-0.060 in four of eight worlds; voting the original seven gains only in
stage specialists. Gradient-boosted Q alone also beats every original learner in
the three specialist worlds. Three of six predictions held (P1 narrowly failed).
The prespecified tie-break would have targeted Vote-7; the post hoc amendment
targets Stack-11. At the time of this screen, learned-weight gains were not
established; the subsequent completed study is summarized above. Neither study
establishes anything about breast cancer or real data.

## GENIE/MSK released-field audit and permanent cleanup, 2026-10-20

See [the field audit](BREAST_SOURCE_FIELD_AUDIT_20261020.md). GENIE's official
162-page guide and synopsis (872 entries, 839 distinct field names), plus 20
MSK-CHORD public file headers, were acquired and pinned under
`artifacts/breast_field_audit_20261020/`. No patient rows were retained or models
trained. MSK includes dated ECOG and serum markers, but global stage/metastatic
summaries can leak future information and OS starts at first sequencing.
GENIE's regimen numbers are not metastatic lines; supplied regimen PFS censors
at the next regimen. Neither inspected schema supplies administered doses.
Patient-level completeness, confounding sufficiency and eligible N remain open.
Next: a clinically reviewed landmark and row-level feasibility audit, not fitting.

The user's subsequent permanent-deletion request supersedes the recoverable
cleanup described below: all 18 retired files (4,235,309 bytes) and their cleanup
archive were deleted. The original manifest and deletion receipt remain;
restoration from that archive is unavailable. Fourteen archive/purge tests pass.
Offline verification checks 21 retained files and one TCGA cohort, explicitly
excluding the 18 intentional deletions. Prior evaluations remain unchanged.

## Longitudinal breast-data search and acquisition cleanup, 2026-10-20

Historical intermediate checkpoint; archive state superseded by the section above.

`BREAST_LONGITUDINAL_DATA_CATALOG_20261020.md` documents 24 cohort/study products
and four access portals, with overlap and ascertainment limitations. GENIE BPC
breast has 1,130 patients with therapy/response histories but explicitly lacks
dose information; its sequencing-age range is 18–56. MSK-CHORD and CALGB 40502
are additional high-priority schema leads. No cohort or access agreement was
obtained by this search.

Eighteen brain/CNS download files (4,235,309 bytes) were removed from the project
and preserved in a checksummed archive under `TreatmentRx-data-archive` beside
the repository. Breast files, shared GDC metadata, serving fixtures and study
artifacts remain. The original acquisition manifest is unchanged; the updated
verifier checks documented archive paths, and future downloads default to
breast only. Eight archive/restore tests verify lossless recovery, corruption
rejection and protection of unrelated data.
All eight pass, alongside 23 documentation and three serving baseline/import
tests. Offline acquisition verification passes for all 39 original files across
the retained snapshot and archive. No full regression rerun or model fitting.

## Breast-focused preparation and one-decision fixture, 2026-10-20

New application work is breast-focused; generic methods, RA serving and all
historical studies are preserved. The new protocol/checklist, source-feasibility
matrix and research-only record audit do not authorize clinical fitting. Twelve
clinical choices and three reviewer records remain unresolved; no eligible
longitudinal cohort has been supplied.

The explicitly fictional one-decision engineering screen completes 80/80
datasets without fit failures. Exact finite-state references and raw score
reconstruction pass. Voting equals selected-single in 78/80 datasets; mean
positive gain is only 0.0004375 in the effect-modification world. A weak-support
refit loses 0.1425 in one dataset (world mean -0.007125). Neither superiority nor
refit stability follows. Clinical efficacy parameters are not inferred from
SEER or TCGA. The four-stage continuation-reference warnings remain unresolved.
See `BREAST_FOCUS_IMPLEMENTATION_RESULTS_20261020.md` for limitations, artifacts,
verification and human-dependent next steps. No clinical release or confirmation.
All 1,489 tests across 82 files pass, with unchanged source/test hashes during
the suite. All 3,097 non-bytecode historical files across eight roots remain
unchanged; 80 raw study records reconstruct successfully.

## Stage-score diagnosis and outer-fold comparison, 2026-10-20

The ordered follow-up is implemented and evaluated in
`TERMINAL_STAGE_FOLD_RESULTS_20261020.md`. Optional traces reconstruct the
original spline score, with stage covariances and disagreement/path-support
audits. Own-frozen-policy conditional integration is tested against enumeration
and an analytic switching example; terminal conditional values are exact.

All four fresh development cohorts (two per shared/stage-specialist world)
complete without fit failures and pass whole-policy numerical checks and raw
reconstruction. Five folds improve shuffled-policy score RMSE but worsen
persistent-policy score RMSE in both worlds. The small-screen mean primary gain
is +0.02259 with three folds and -0.00296 with five; no superiority or new
default follows. Final-stage residuals have the largest diagonal variance in
15/16 contrasts. Exact terminal augmentation slightly reduces first-fold RMSE
without consistently reducing empirical SE. Earlier controls remain limited:
all eight design/cohort probes exceed their early conditional precision budget.

All 1,461 regression tests pass, no skips; all 3,229 files across seven completed
roots are unchanged. Profiling identifies repeated feature validation and
prediction costs; the conservative reference-output cache yields only one hit
per cohort. Next: verified bounded feature reuse, higher-precision/common-history
controls, then a reviewed objective/loss tradeoff and a fresh broader pilot.
No threshold tuning, serving change or automatic confirmation is authorized.

## Repeated cross-fitting and persistent roles, 2026-10-19

Implemented the next priorities in opt-in modules: every patient receives one
held-out sequential-value score per repeat, the three-fit backward aggregate is
refitted inside each outer training fold, and a matched persistent-role version
tests allocation-related instability. The primary rule is the fixed spline-score
consensus selector; no penalty tuning or serving promotion. Whole-policy score
errors and full-refit shifts are evaluated against distinct retained references.

The 16-cohort screen completes without fit failures; numerical checks and every
raw audit reconstruction pass. Spline contrast RMSE falls from 0.12412 to 0.06007
for shuffled aggregation and from 0.08673 to 0.03789 for persistent aggregation
when moving from one held-out fold to repeated full-patient scoring. The primary
selector nevertheless retains selected-single in all 16 cohorts. Persistent
roles reduce action flips from 11.40% to 7.91%, but negative value-change magnitude
increases slightly (0.00789 to 0.00949); no promotion is justified by stability.

The original screen passed all 1,441 tests. A separate post-screen fix rejects
degenerate pilot variance for confirmation sizing; the current 1,442-test suite
passes without skips. No fitted policies or completed records change. All six
completed study roots (2,884 files) are protected. Next: stage-resolved score
diagnosis, the outer-training/full-refit size gap, then a prospectively frozen
paper-level comparison; no threshold retuning on these results.
Results and limitations:
`TERMINAL_CROSSFIT_ROLES_RESULTS_20261019.md`.
Protocol: `TERMINAL_CROSSFIT_ROLES_PROTOCOL_20261019.md`.

## Backward stability and value-score precision, 2026-10-19

Implemented three-fit rich-backward policy aggregation and two regularized
fixed-policy continuation-scoring controls in isolated research modules. Eight
diagnostic and sixteen independent cohorts completed, zero failures, passing
numerical gates and reconstruction of all saved audits. Independent mean absolute
seed value change decreases from 0.04949 to 0.03042; absolute 667-to-1,000 change
from 0.08987 to 0.03227. The latter partly removes large positive recoveries from
poor smaller fits: negative-change magnitude barely decreases (0.01294 to
0.01261), with 8 rather than 4 negative changes. Value stability is not proof of
individual-action stability.

The richer nuisance basis reduces aggregate contrast RMSE from 0.12290 to
0.09172, while mean empirical SE falls only 3.8%. All scoring recipes make the
same independent selections: 13 anchors and 3 negative-value switches, mean gain
-0.00659. The aggregate itself averages -0.00055 versus selected-single, with
stage-specialist gain +0.11995 but losses in other worlds. These are two cohorts
per world, not confirmation of superiority. Neither research method is promoted.

Full regression: 1,424 tests passed. All 2,176 pinned files across four completed
historical study roots remain byte-identical; previous source and serving are
unchanged. Next priorities are full-patient honest scoring with the new
candidates, a persistent-patient-role refit ablation, then a larger frozen
comparison. Do not retune thresholds on these results. See
`TERMINAL_STABILITY_PRECISION_PROTOCOL_20261019.md` and
`TERMINAL_STABILITY_PRECISION_RESULTS_20261019.md`.

## Score error, refitting and selection stability, 2026-10-18

The new matched-policy diagnostic completed 16/16 cohorts with no failures and
passing numerical checks. Among seven departures from selected-single, mean
validation-gain error was +0.09184; mean absolute full-refit shift was 0.03690.
Fresh audit-score errors remain variable. This favors addressing score-based
selection first, but fixed backward candidates have similarly sized score and
refit errors; the latter must not be discarded. The separate 24-cohort screen
completed on 2026-10-19 without failures, with passing numerical checks and
reconstruction of all 40 study audits. Consensus reduces harmful switches from
4/24 to 2/24 and improves stage-specialist mean gain from -0.0447 to +0.0849.
The two-SE rule has zero observed losses but retains the anchor in 22/24 cohorts
and misses a useful +0.0740 gain. In the independent screen, original selected-
gain refit-shift RMSE exceeds score-error RMSE (0.05739 versus 0.04648); one rich
backward refit changes relative value by -0.23144. Thus stabilize the candidate
fits themselves and improve scoring precision before a larger frozen comparison.
Only three cohorts per world: no broad superiority or clinical release claim.
Full regression passed all 1,408 tests. Old independent stores and serving are
unchanged. Protocol and detailed results:
`TERMINAL_SELECTION_PROTOCOL_20261018.md`,
`TERMINAL_SELECTION_RESULTS_20261018.md`.

## Mechanism and complete-policy selection, 2026-10-18

The priorities from the completed revision review are implemented in separate
opt-in modules. Matched-core controls distinguish reduced training sample size
from backward adaptation. Richer continuation regression and an aggregate of
honest rotated splits are candidate procedures, not assumed improvements.
Three outer folds refit entire candidate pipelines before scoring; a regularized
selector and unpenalized control are assessed on separate simulated patients.

The source is frozen. The initial mechanism phase completed 32 fits with no fit
failures, but two conditional references exceeded the 0.03 MCSE threshold and
blocked later phases. The documented 16,384-draw precision repair passes all 32
datasets, with exact equality of learned-policy values and audit hashes. These
are matched repeated computations, not additional independent replications.
The 16 development and 80 independent runs then completed with zero recorded fit
failures and passing numerical checks. A process interruption was recovered from
72 saved independent records; only eight missing runs were resumed, and all 248
checkpointed files are unchanged. All phases pass checksum verification and
re-summarization; 105 focused tests and all 1,393 regression tests passed.

Role rotation has a positive paired mean difference over the single rich
backward fit in all eight worlds, but still loses against selected-single in
five worlds on average. In stage specialists it wins in 10/10 datasets and gains
+0.1092 (MCSE 0.0198); the primary selector gains +0.0502 (0.0232), with a
descriptive unadjusted 95% interval spanning zero. It chooses selected-single in
54/80 fits. Broad superiority is not established. The next priority is to
separate score error, selection optimism and outer-fold-to-full-refit instability
before introducing more model flexibility. The illustrative stage-specialist
confirmation requirement is 689 independent N=1,000 training datasets for a
0.01-unit difference, with uncertain pilot variance; the screen is not extended.
Results: `TERMINAL_MECHANISM_RESULTS_20261018.md`.
Implementation: `TERMINAL_MECHANISM_IMPLEMENTATION_20261018.md`.
No clinical release or real-data/oncology expansion is authorized by these results.

## Terminal ensemble revision, 2026-10-17

The v1 independent evaluation is protected in its frozen worktree. New opt-in
modules implement exact vote-policy deduplication and both tie rules, repeated
cross-fitting with paired-score regularization, simulation-only representation
and optimization diagnostics, and backward common-continuation voting/contrast
learners. The latter use disjoint outcome-fitting, anchor-selection and four
stage-selection blocks; their smaller fitting samples are an explicit efficiency
cost, not hidden cross-fitting. Eight scenarios retain all six v1 worlds.
The protocol is `TERMINAL_ENSEMBLE_REVISION_PROTOCOL_20261017.md`.
Implementation and tests do not establish a policy-value improvement. Results
must be read from the versioned study store and distinguished by phase.
Verified on 2026-10-18: development (32/32), sample-size sensitivity (32/32) and
independent evaluation (160/160) pass checksum, re-summarization,
source/environment/protocol and numerical checks, with zero failures. All 1,375
regression tests passed. `TERMINAL_ENSEMBLE_REVISION_RESULTS_20261017.md` records
the complete evidence. Primary regularized global voting does not establish
superiority over selected single. Backward contrast gains +0.09322 (MCSE 0.01314)
in stage specialists, winning in 19/20 datasets, but both backward methods lose
on average in each of the other seven worlds. The next priority is a paired
mechanism study with matched-core single-learner controls and a richer
continuation-nuisance ablation. Then tune regularization and sample allocation
within development and test honest selection among complete global/backward
procedures. Preserve all current stores; these results cannot independently
validate future methods they motivate.

## New primary track: terminal-outcome ensembles, 2026-10-17

The user selected a continuous 24-month benefit endpoint, four decisions, complete
follow-up, approximately 1,000 training participants and overall policy performance
as the main research question. The initial terminal ensemble is now implemented;
its protocol and execution boundaries are in
`TERMINAL_ENSEMBLE_IMPLEMENTATION_20261017.md` and
`TERMINAL_ENSEMBLE_PROTOCOL_20261017.md`. The 120-dataset pilot completes from
frozen commit `947030d` with no failed fits and passing numerical checks.
It does not clearly improve on OOF selection of one learner; see
`TERMINAL_ENSEMBLE_PILOT_RESULTS_20261017.md`. Independent evaluation is sized at
240 datasets and completed without failures. Numerical checks pass and the
maximum planned paired MCSE is 0.01578 against a 0.02 target. Independent
checksum verification and re-summarization agree. No consistent advantage over
selected-single learning is established. The report is
`artifacts/terminal_implementation_20261017/INDEPENDENT_RESULTS.md`.
Execution followed pilot verification and passing focused test reruns resolving
the full suite's sole cached-discovery count mismatch. This is a new research
target, not an upgrade of the RA serving path.
Historical retention/inference work below keeps its original scientific scope.

Moved verbatim from the "Current readiness boundary" section of `CLAUDE.md` on
2026-10-08, so that `CLAUDE.md` stays short enough to load in every session.
Each paragraph describes one opt-in research study, how to run it and what it
does not establish. The short current summary is in `CLAUDE.md`; the defect
record is in `docs/INVARIANTS.md`.

Figures here describe each study as it was last run. Check the recorded protocol,
code snapshot and saved output before quoting a number; do not rerun completed
experiments merely to recover their results.

## Whole-horizon checkpoint, 2026-10-12

### Recovered stage-zero results and evaluation-integrity repair

`POLICY_REUSE_STAGE_ZERO_RESULTS_20261012.md` reports the previously unreported
completed v3 store: 200 workers, no failed fits, all original predictions and
all corrected numerical gates pass. Same-data stage-zero coverage is 96.0%
complete / 96.5% retained; stage-one control is 94.25% / 95.25%. This is
development evidence: the first two dataset indices were also reachable from
historical smoke fixtures. The post-hoc exclusion sensitivity is recorded,
not presented as new confirmation.

`EVALUATION_INTEGRITY_20261012.md` describes mandatory numerical qualification,
independent shared ingestion, raw bootstrap retention, and separate statistical
versus operational action accounting. Candidate operational calibration is
absent and cannot be borrowed from serving. The revised deployment screen uses
a new block; its strongest possible verdict is an estimator-screen pass,
never complete-system qualification or clinical release. The historical
"untested stage-zero" notes below describe the earlier checkpoints.

### Single-cohort replication with an empty-cell fallback

`POLICY_REUSE_REPLICATION_RESULTS_20261012.md` (frozen `9d3c753`): N = 800,
stage 1 only, 100 datasets per design, B=40 t(39), with an empty (arm,
prior-TNF) transition cell now taking the same-prior pooled rate. All five
predictions are met and no draw failed. `same_data` covers 96.3% / 96.3%
against `independent` 95.8% / 95.7%; the paired difference is +0.4 ± 0.5 /
+0.6 ± 0.7 points, so v1's R2 shortfall does not replicate. Single-cohort reuse
is qualified at stage 1 in the baseline world. `split` now always has
intervals (95.2% / 96.6%), but they are 1.46-1.47x wider, contrast RMSE is
46-48% higher and it recommends 65 times against 291. A read-only replay shows
the only empty cell was (TNF-inhibitor, prior=1), where the pooled rate is
exactly the true 1.0. Without the fallback, about 6% of split datasets would
have lost their intervals. Untested: stage-0 reuse, other worlds, learners with
a selection step.

### Single-cohort policy-learning designs

`POLICY_REUSE_RESULTS_20261012.md` (frozen `78b3259`): one cohort of N = 800 or
1,600, with the policy learned on the same data, on a random half, or on an
independent cohort; 30 datasets per cell, B=40 t(39), stages 0 and 1. R1, R3,
R4 and R5 are met; R2 and R6 fail. Splitting at 800 yields no intervals in
5 of 30 datasets: a resample omits a rare arm/prior-TNF transition cell
(reproduced from recorded seeds). Where intervals exist they cover 95-98%.
At 1,600 splitting covers but costs 41-46% width and half the
recommendations. Same-data reuse covers 93.3-96.9%, -0.8 points versus
independent on average and -2.8 ± 1.3 in one cell. Post hoc, there is no
per-contrast bias difference. R6 (512 vs 4,096 paths) misses its 0.0005 bound by
0.00002, so stage-0 comparisons are not read as confirmatory.

### Stage-0 interval diagnosis

`STAGE_ZERO_INFERENCE_RESULTS_20261011.md` (frozen `5f4d14f`, Python 3.11):
step 1's frozen policy and panel, stage 0 by the 256-path joint rule in the
point fit and every bootstrap draw, 80 datasets x B=40, 400 oracle fits and
32,000-draw references. All 10 predictions are met. B=40 t(39) family coverage
is 97.0% (complete) and 96.8% (retained) against oracle 97.0% / 95.3%. SE
ratios are 1.00-1.01, bias is at most 0.16 SD, and the stage-1 control is
95.9% / 96.8%. The integration audit passes at 0.00079 against a 0.001 budget,
a 20% margin. With the earlier studies, all three decisions are qualified for
frozen policies at N=800 in the baseline world. Afterwards `CompiledJointPaths`
and a tighter frozen-policy loop made stage-0 evaluation about 2x faster, with
a frozen dataset's stored point estimate reproduced exactly. Untested:
uncertainty from learning the policy itself.

## Transport and policy checkpoint, 2026-10-11

### Arm-level transport diagnostic

`TRANSPORT_DIAGNOSTIC_RESULTS_20261010.md` (frozen `667ae13`): an efficient
score test of per-arm target corrections against the calibrated source, with
the source's estimation error carried (D Sigma D'). Over 6 worlds x 200
datasets, size is 4.0% in the no-shift, constant and slope worlds, and power is
9.0% / 43.0% / 99.5% at 0.25 / 0.5 / 1.0 log-odds arm shifts. D5 (>= 50% at
0.5) fails. Treating the source as known would have given 9-13% false alarms;
that was recomputed deterministically from the same seeds after the worker
omitted it, a disclosed deviation.

### Arm-aware calibration and gating

`ARM_CALIBRATION_RESULTS_20261011.md` (frozen `6dc08a7`, before the diagnostic
results were read): over 5 worlds x 40 datasets with B=40 t(39), arm-aware
calibration covers 94.5-96.5% everywhere, including the 1.0 arm shift where
slope-only calibration covers 36%. It cuts RMSE 12-20% versus target-only but
costs 12-15% versus slope-only when no arm shift exists (A3 fails). A gated
estimator re-run in every bootstrap draw covers 95-99% (A5 fails: misses do not
show as undercoverage), but its intervals are nearly target-only width.
Decide-once gating would cover 81.7% where the gate passed at a 0.5 shift.

### Policy variation

`POLICY_VARIATION_RESULTS_20261011.md` (frozen `654a3ed`): ten learned policies
x 20 datasets, step 1's panel. Pooled stage-1 coverage is 95.95% (complete) and
95.98% (retained); policy minimums are 95.3% / 93.8%, and the between-policy SD
is 0. All predictions are met. Policies agree with step 1's on only 70-97% of
stage-2 states, so the robustness is not a matter of near-identical policies.

## Inference checkpoint, 2026-10-10

### Stage-1 interval diagnosis

`STAGE_INFERENCE_RESULTS_20261010.md` (protocol `STAGE_INFERENCE_PROTOCOL_20261009.md`,
frozen `f8488c4`): one frozen Q policy, fixed 30-patient panel, 100 datasets x
B=200, 500 oracle fits, 32,000-draw references. All 12 predictions met. Stage-1
B=200 t(199) family coverage is 94.5% (complete) and 96.8% (retained) against
oracle-SD 95.9% / 95.0%. The terminal control covers 95.4%. Bias is at most 0.14
SD, and SE ratios are 0.98-1.01. B=40 + t(39) is within 0.6 points of B=200 + t
in all three cells, so development screens may use it. The earlier screens'
lower stage-1 figures are not explained by B noise alone. Per-dataset policy
learning, few datasets and N=400 remain candidates; between-policy variation
is untested. The run was interrupted twice by session teardown and resumed from
a frozen worktree; interrupted workers had written nothing.

### Terminal sizing in per-arm support

`SUPPORT_SIZING_RESULTS_20261010.md` (frozen `178c350`): five entry sizes x 150
datasets, B=200 t(199). S1 met (>= 94% from N=800, 93.7% at N=400); S2 and S3
narrowly failed. Coverage rises gently with minimum stage-2 arm support (93.1%
below 30, about 94% from 30 to 89, 96.4% at 90+), with no sharp threshold. The
rule-based statement of 45 is fragile. Pair-level misses stay about 1.7x nominal
until support reaches 90. Protocols should check `arm_support_by_stage`, not
assume support from entry N.

### Auxiliary retention transport beyond a constant offset

`TRANSPORT_CALIBRATION_RESULTS_20261010.md` (protocol
`TRANSPORT_CALIBRATION_PROTOCOL_20261010.md`, frozen `75c4a7f`, Python 3.11):
three source-only shift worlds x 40 datasets, B=40 t(39), with no failures.
Intercept calibration repairs the constant shift (probe 0.28x raw, value 0.63x,
coverage 74.9% to 95.7%). The new response-slope calibration partly repairs a
slope shift (value 0.89x intercept-only, coverage 88.7% to 94.3%; probe 0.76x
vs the predicted 0.67x). In the burden-arm negative control, calibrated
auxiliary contrast coverage collapses to 31-34% (target-only 97.0%), yet pooled
probe RMSE is lower than target-only's: T3 fails because the metric is blind to
arm-specific error, not because calibration repaired it. T1, T4, T5 and T6 are
met; T2 and T3 fail. Next: a prespecified arm-level transport diagnostic and
its power, then arm-aware calibration; learned-policy variation is still
untested.

### Speed

Measured: 2.45 s per stage-1 refit on Python 3.9 vs 1.51 s on 3.11 with
bit-identical output. B=40 + t replaces B=200 for screens (5x). The new
`shared_raw_q` evaluates candidates on one backbone in a single bit-identical
pass (2.5x on predictions with four candidates). 13 jobs oversubscribe this
8-core laptop. Long studies must run detached.

## Continuation checkpoint, 2026-10-09

### Terminal-stage interval diagnosis

`TERMINAL_INFERENCE_RESULTS_20261009.md` (protocol `TERMINAL_INFERENCE_PROTOCOL_20261009.md`)
isolates the correctly specified terminal regression: 400 datasets x B=400,
2,000 independent oracle fits, exact references, one failed draw in 160,000.
At N=800 the estimator is unbiased and normal (oracle-SD coverage 95.9%), and
the B=400 bootstrap SE matches the true spread (ratio 0.993, coverage 95.3%).
The v5/v6 rule (B=40, z) covers 92.5%, and t(39) restores 95.5%: **terminal
undercoverage at N=800 is bootstrap Monte Carlo noise.** At N=400 the SE is
right on average but varies across datasets (post-hoc CV 0.18), so B=400
covers 92.1% and t(39) 93.1%. That is a support/sample-size limit, not a B
problem. The fixed-weight sandwich undercovers at both sizes (93.7% / 87.5%).
Predictions: P1 and P3 met at both sizes; P2 and P4 met at N=800 only; P5
failed at both. B=40 noise also deflates every v5/v6 non-terminal coverage
figure by roughly 2-3 points; the larger stage-1 gaps remain unexplained.
Next whole-horizon study: prespecify t(B-1) with B >= 200 so that bootstrap
noise is removed before attributing stage-1 error. Nothing promoted.

### Stage-aware retention and target calibration

`STAGE_RETENTION_RESULTS_20261009.md` records the completed v6 follow-up:
24 fresh dataset sets, 192 point fits and 7,680 candidate bootstrap evaluations,
all completed. Explicit stage models, target-stage logit-offset calibration,
joint nested patient resampling and a separate stage-weight ablation are now
available in research modules. Source and target calibration are refitted on
every bootstrap draw. No hard grouping, clinical target choice or promotion.

In changed auxiliary follow-up, target N=800 calibration reduces stage-1 value
RMSE 32.4% and probe RMSE 73.6%; observed family coverage improves from 66.7%
to 95.8%. In stage shift, the main stage-intercept model instead worsens value
RMSE 9.3%; its 100% observed coverage accompanies wider intervals. The predicted
>=10% width penalty for calibration N=200 also fails (observed +0.47%), although
probability accuracy deteriorates. Both failed predictions are preserved.

The seven common-backbone candidates have identical terminal bootstrap values,
but terminal family coverage is only 83.3%, 91.7%, and 87.5% across worlds.
Next: terminal interval-tail/bootstrap stability diagnosis; event-aware retention
sizing and non-intercept transport stress; then stage-0 whole-horizon inference.
The inference gate remains unresolved. Scientific/clinical decisions and the
confirmation block remain pending; no email was sent.

The source/protocol was frozen at `32b6e13`. Post-run review corrected a
misleading `equally_spaced` window identifier: actual synthetic visit intervals
vary, and the targets remain stage-based. Original manifests are preserved,
the protocol has an erratum, and 96 unit-fixture action values agree exactly
across the metadata correction. No new numerical procedure was substituted into
the completed experiment. The earlier sections below are historical checkpoints.
All 1,243 tests pass on both the frozen implementation and the metadata-corrected
code; all six serving audit sections remain unchanged.

## Continuation checkpoint, 2026-10-08

### Retention robustness and stage-zero numerics

The next diagnostic priorities are complete; see
`docs/RETENTION_ROBUSTNESS_RESULTS_20261008.md`. Forty fresh datasets across five
worlds complete all 11,200 candidate bootstrap evaluations. Hard grouping fails
when its restriction is violated: stage-1 family coverage is 8.3% versus 95.8%
for full logistic. Stage-pooled full logistic covers 70.8% in a stage-shift world;
large auxiliary data with incompatible follow-up cover 79.2% despite lower RMSE
and narrower intervals. Two original predictions fail in magnitude and are
retained as failures. No model is promoted. Next: explicit stage conditioning,
then target-population auxiliary recalibration, with grouping kept out of
promotion and clinical decisions still pending.

`docs/STAGE_ZERO_NUMERICAL_RESULTS_20261008.md` records a joint-path numerical
candidate: all eight fresh and 12 selected historical refinement checks meet
the budget; the historical fitted contrasts reproduce exactly. This does not
establish statistical calibration, and finer support cells still contain only
three patients. Full regression exercised 1,224 tests; its lone stale-doc-count
failure was corrected and the 23 documentation tests rerun successfully.
All six serving audit sections remain unchanged; confirmation and email remain
on hold. The earlier results below are historical checkpoints, not current gates.

### Retention precision after reviewing Claude's diagnosis

`docs/RETENTION_PRECISION_REVIEW_RESULTS_20261008.md` records the latest review
and fresh 20-dataset comparison (protocol commit `9f72bad`). The review corrects
an insufficient-data logistic fallback and qualifies variance-only and
cross-study interpretations. All 11,200 candidate bootstrap evaluations finish;
shared backbones are refitted in each of 1,600 patient-bootstrap samples.
Synthetic grouping reduces stage-1 value RMSE 34.9% versus full logistic;
increasing independent retention data from 800 to 3,200 reduces it 28.3% and
narrows intervals 26.7%. Shrinkage helps modestly but misses its predicted 10%
gain. Grouped/large-cohort stage-1 coverage is 95%/93%; common terminal coverage
is 92%. The 1,213-test suite passes, but no serving or clinical gate advances.
Next are grouping/transport robustness and reviewed dropout/data definitions,
followed by local support and stage-0 precision. The email remains unsent.

### Stable likelihood and same-data ALT comparison

`docs/CONTINUATION_STABILITY_RESULTS_20261008.md` is the latest continuation
checkpoint. The opt-in solver resolves two historical EM failures without
changing their saved study outcomes. Each failed subgroup represented only one
independent patient; penalty sensitivity remains a substantive warning.
The fresh N=800 screen completes all 2,880 requested baseline bootstrap fits
and reduces stage-1 RMSE by 51.6% / 59.1% against bounded ALT-history regression.
Complete/retained operational family coverage is 95.0% / 81.7%; only twelve
independent triples were assessed. All 288 stress refits complete, but coarse
stage-0 numerical qualification fails. None of this authorizes promotion.
The full 1,194-test suite passes. Next: retained-benefit inference, local support,
then adequately resolved stage-0 evaluation. `CONFIRMATION_READINESS_20261008.md`
records what remains pending before confirmation or real-data acquisition.

### Conditional integration follow-up

`docs/AGENT_LAYER_STATE_CONDITIONAL_INTEGRATION_20261008.md` contains the new
conditional integration results and a current six-layer evaluation. The fresh
20-dataset-triple study (seed 202920081) reduced stage-1 contrast RMSE by 63.7%
for complete follow-up and 66.2% for retained benefit. Operational family coverage
was 85.5% and 82.5%; the complete target's 95% among available intervals must not
replace its operational denominator. Of 6,400 requested bootstrap fits, 6,388
completed. Sparse action-history cells and a shared terminal EM convergence issue
explain the recorded failures. All references met the numerical budget; one
complete-follow-up profile missed the separate quadrature-resolution budget.
The fixed source snapshot passed 1,174 tests, with additional current-checkout
compatibility checks for Claude's independently completed ALT-history changes.
No serving candidate or clinical gate changed. Confirmation remains unstarted.

### Latest matched-policy development screen

The next priorities are implemented and evaluated in
`docs/MATCHED_CONTINUATION_PROTOCOL_20261008.md` and
`docs/MATCHED_CONTINUATION_RESULTS_20261008.md`. A permanent fixed-policy
reference, durable worker/draw accounting and an observed-data bounded terminal
model now support a conditional-policy methods track. The independent 20-fit
screen completed all 8,000 candidate bootstrap refits. Terminal high-clamp RMSE
fell 38.4% versus the matched linear comparator, but bounded complete-follow-up
stage-1 family coverage remained 81.5%. The retained target's 95.0% coverage at
stage 1 accompanies much wider intervals and larger errors; it is not a reason
to choose that target. No candidate was promoted, no confirmation seeds were
inspected and no email was sent. All 1,162 regression tests passed; serving and
cohort pins remain unchanged. The next technical priority is the conditional
expectation of future value at stage 1, not oncology expansion.

### Earlier checkpoint (preserved)

The four logical checkpoint commits, external artifact archive, permanent
qualified reference and seven-variant coverage diagnosis were already complete
when work resumed. The diagnosis results had remained in scratch storage while
the results document still said pending. They are now preserved unchanged in
`docs/results/coverage_diagnosis_20261008.json` and interpreted in
`docs/COVERAGE_DIAGNOSIS.md`; no statistical experiment was repeated to fill the
report. The raw baseline rows reproduce its summary exactly.

The fresh diagnosis does not support promoting bootstrap, changing pooling or
declaring censoring weights the main stage-1 cause. Terminal bootstrap coverage
improved, but stage-1 complete-follow-up coverage barely changed (49.72% to
50.28%). High-clamp final-stage pairs had lower coverage. Most importantly, the
optimal-continuation reference and fitted-policy declaration still need a
matched-target decomposition before interval failure can be isolated. These
findings are development evidence, not confirmation or clinical validation.

Unblocked simulation scaffolding now includes fixed serving/cohort hashes,
an import quarantine, diagnosis-routing/comorbidity tests, a versioned JSON
table validator, independently keyed random streams and an illustrative joint
age/sex sampler with a sampling audit. Empty or statistically unassessable audits
do not pass; duplicate patient IDs and incompatible age units are refused.
The table is invented and explicitly software-testing-only. No demographic
confounding study, calibrated oncology population or oncology treatment fixture
was introduced. The existing comorbidity-routing behavior is recorded as an
open decision, not approved by its regression tests.

`CLAUDE.md` now holds rules, commands and the derived invariant index. The
historical record is retained in `INVARIANTS.md` (including new invariant 87),
and the older per-study notes below remain historical. The two email drafts are
consolidated in `PROFESSOR_DECISION_EMAIL_20261008.md`; sending is on hold at the
user's request. Endpoint, dropout, paper scope and acceptance thresholds remain
unresolved. A locked confirmation study must not be presented as completed.

Verification for this checkpoint:

- Full regression: **1,143 tests passed in 510.059 seconds** on Python 3.9;
  the default cohort and serving projection pins did not change.
- Population tests: 26 passed; documentation checks: 23 passed. These are
  components of the full suite, not additional independent validation studies.
- A 2,000-draw illustrative sampler smoke check (seed 202610081, version
  `illustrative-population-smoke-v1`) assessed all 14 cells: maximum absolute
  standardised residual 2.6245 versus diagnostic threshold 3.3840. This checks
  sampling from the invented table, not its population validity. JSON resource
  loading also passed from a ZIP-packaged source tree; a wheel build was not
  tested.
- All 39 public-oncology snapshot files and the three TCGA cohort counts passed
  offline verification. No data were redownloaded or relabeled as representative.
- The original `artifacts-20261008-9d7ddf7.tar.gz` checksum passed. Recovered
  scratch results, inherited-worktree backup, provenance and verification logs
  are retained in `artifacts/claude_continuation_20261008.6rgIdA/` (ignored by
  Git), with a supplemental archive in the sibling `TreatmentRx-archives/`
  directory named `continuation-20261008.tar.gz` and a SHA-256 sidecar.

## Notes by study

Estimator-owned score targets now exclude immediate dWOLS from intermediate
sequential RA scores and inference. Matching upstream metadata is insufficient.
`PolicyScoreEnsemble` is the canonical heuristic-weighting name; the old BMA
class and serialized keys are compatibility aliases, not Bayesian claims.
See `docs/EXACT_TARGET_VALIDATION_PROTOCOL.md` for the separate finite two-stage
reference laboratory and locked independent benchmark. Its exact reference,
compatible tabular/IPW baselines and fixed-fallback evaluation do not validate
the old RA/survival references or the three-stage benefit pipeline. Preserve
failed fits and bootstrap attempts, and distinguish conditional from operational
coverage. `docs/REAL_DATA_FEASIBILITY_PROTOCOL.md` is pending human review.
Clinical release remains disabled. Historical metrics below predate the
stage-specific exclusions and must not be relabeled as current validation.

The newer opt-in priority screens are documented in
`docs/PRIORITY_BRIDGE_PROTOCOL_20261007.md` and run through
`python3 -m treatmentrx.feedback.priority_study` with `PYTHONPATH=src`.
Actual Q now accepts an explicit frozen continuation callable plus identity;
the default greedy serving behavior is unchanged. The real-model finite bridge
rejects observation loss, separates dWOLS terminal-only estimates, and zeros
living prognostic/blip terms in the absorbing death state. Paired one-SE selection
and 44-term boundary-aware augmentation are research options, not validated
improvements. Preserve baseline candidates and failed attempts. The planned
large confirmation and human real-data reviews remain distinct release gates.

Assignment stabilization and augmented continuation are opt-in via
`PYTHONPATH=src python3 -m treatmentrx.feedback.benefit_stability`.
See `docs/BENEFIT_STABILITY_PROTOCOL.md`. Separate assignment-development
patients select the basis/ridge by observed-action log loss; a reserved audit
does not retune them. A two-fold original-patient split learns a bridge for
missing next-state value, then adds an observation-weighted residual. Bootstrap
duplicates retain their original fold identity. Policy and assignment
specification remain frozen, so uncertainty is conditional on both. Preserve
the baseline, raw support floor, failed attempts, and the distinction between
this augmentation identity and a global double-robustness or coverage claim.
The small default uses nine bootstrap draws as an execution screen only.
The completed screen is in `docs/BENEFIT_STABILITY_RESULTS.md`: selected
assignment specifications improved audit scores, but neither revised method
had a complete observational bootstrap. Augmentation reduced first-stage
error in the successful paired fits; it did not establish calibrated family
coverage. Do not treat the method label `stable_assignment` as a success flag.

The opt-in patient-benefit study runs with
`PYTHONPATH=src python3 -m treatmentrx.feedback.patient_benefit_study`.
See `docs/PATIENT_BENEFIT_PROTOCOL.md`. It defines a new fictional world with
three decision stages, not 90 calendar days. Observation loss does not terminate
clinical utility. Progression, serious toxicity, discontinuation, and absorbing
death are separate clinical events. Both outcome models estimate total remaining
utility under one independently learned, frozen, feasible myopic continuation
policy; it is not an optimal-policy value claim. Independent observed-data
contrast selection and conditional patient bootstrap never read simulator truth.
Stochastic references belong to feedback and carry separate Monte Carlo errors.
Failed fits/resamples remain in denominators; small development screens do not
establish coverage. Legacy RA serving and dose/oncology clinical gates are unchanged.
See `docs/PATIENT_BENEFIT_RESULTS.md` for the completed fresh-seed screen:
6/8 point fits completed, but only the four randomized fits had complete
bootstraps. Observational intervals were withheld. First-stage error remains;
post hoc oracle assignment checks are feedback diagnostics, not selection data.

Stage-specific target diagnostics run with
`PYTHONPATH=src python3 -m treatmentrx.feedback.target_alignment`.
See `docs/TARGET_ALIGNMENT_DIAGNOSTIC.md`. This is a feedback-only ablation,
not a replacement serving estimator. Legacy mean-transition oracle references
are not exact stochastic optimal values; retention and complete-followup
targets differ. Never select a target because it produces better coverage.
Preserve the distinction between the RA service and dose research StudyBundle.

October review remediation: missing values and observation dates no longer become
zero; explicit unconfirmed diagnosis assertions cannot route. The exact-label
research adapter retains condition verification metadata and supports standard
observation timestamps only with explicit baseline and availability. See
`docs/INPUT_DATA.md` for compatibility changes. Holdout summaries no longer use
ITT/PP/as-treated labels. The legacy aleatoric field describes completed-trajectory
SD, not conditional irreducible noise. Subgroup precision sensitivity reuses the
serving decision rule; coverage Monte Carlo SE clusters by independent fit.

`PYTHONPATH=src python3 -m treatmentrx.feedback.pipeline_validation` refits the
complete serving workflow in isolated subprocesses and checks all 15 unordered
pairs on independent simulated assessment patients. It is diagnostic, not a
release gate. `simulated_bundles` now withholds the last observed treatment when
constructing a decision request; full-history `trajectory_to_bundle` is unchanged
for ingestion audits. Histories beyond the fitted horizon are rejected rather
than clamped, so earlier serving figures based on post-terminal requests are
historical, not current measurements.

`PYTHONPATH=src python3 -m treatmentrx.feedback.oncology_readiness --profile breast_hr_positive_her2_negative_metastatic`
prints the draft data contract, or assesses an explicitly supplied JSON cohort
with `--input`. See `docs/ONCOLOGY_DATA_FEASIBILITY.md` and
`docs/ONCOLOGY_ESTIMAND_SAP_DRAFT.md`. Drafts never register oncology workflows;
the RA estimators reject mismatched target fingerprints even with identical arms.

Dose-contrast selection is opt-in with `selected_contrast` and
`PYTHONPATH=src python3 -m treatmentrx.feedback.contrast_revision`.
See `docs/CONTRAST_SELECTION.md`. Common training-only AIPW dose targets replace
value loss only in this mode; preserve the comparator objective and support
rules. Oracle error decomposition belongs exclusively to feedback after all
selection/auditing, never to estimator fitting or model selection. Its signed
components can cancel; their RMS values must not be added or treated as causal
attributions. Final-test histories used for diagnosis are consumed development
data, not a reusable confirmatory set.

Prospective audit sizing and boundary-aware continuation are opt-in research:
`PYTHONPATH=src python3 -m treatmentrx.feedback.profile_audit_sizing`, then
`PYTHONPATH=src python3 -m treatmentrx.feedback.switching_revision`.
See `docs/AUDIT_SIZING_AND_BOUNDARIES.md`. Oracle quantities belong only to
explicit sizing controls, never fitted-agent training. The new first-stage
candidate learns transitions and propagates the frozen continuation policy
through joint residual nodes. Its invariant-history assumptions are fictional-
profile restrictions. Preserve external audit separation, failed fits/resamples,
the raw support floor, and disabled clinical gates.

The assignment/profile diagnostic runs with
`PYTHONPATH=src python3 -m treatmentrx.feedback.assignment_profiles`.
See `docs/ASSIGNMENT_PROFILE_CHECKS.md`. Assignment ridge/temperature are selected
only on development assignment labels, then frozen through nuisance refits and
patient bootstraps. Independent profile-audit patients provide an approximate
neighborhood equivalence screen, not proof of pointwise calibration. Unsupported
or imprecise checks force first-stage review; no clinical gate changes.

The stabilization ablation runs with
`PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_stability`.
See `docs/SEQUENTIAL_STABILITY.md`. It compares the previous continuation
procedure with fixed partial-pooling/assignment regularization and a smaller
14-term modifier-interaction candidate. Data partitions, raw overlap thresholds
and clinical gates are retained; shrinkage adds possible bias and requires
independent evaluation before any calibration claim.

The continuation redesign runs with
`PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_revision`.
See `docs/SEQUENTIAL_VALUE_REDESIGN.md`. It separates policy learning from
sequential model selection, constructs cross-fitted corrected continuation
targets, and selects first-stage models on action-balanced sequential-value
loss. This is a new development diagnostic, not a replacement for the locked
v3 results or evidence of calibrated conditional inference.

The prespecified v3 run uses
`PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_v3`.
See `docs/UNCERTAINTY_V3.md` for development-only inference complexity
selection, the sample-size stress study, a simulated overlap-screen audit, and
the independent 200-dataset/499-bootstrap assessment. It is a synthetic study;
the dose-serving clinical gate remains disabled.

The v2 diagnostic comparison runs with
`PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_revision`.
See `docs/UNCERTAINTY_REVISION_V2.md`. It adds fixed nonlinear/modifier FQE
bases, paired fresh-seed evaluation and a dose-frequency/sample-size support
grid. Count-based cohort proxies are not clinical sample-size calculations.
No evaluation outcome can open the clinical gate.

The uncertainty milestone is now executable with
`PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_validation`.
See `docs/UNCERTAINTY_VALIDATION.md`. It uses honest development/inference/test
splits, frozen common-continuation FQE, seven exact-truth stress scenarios and
two provisional simultaneous-band methods. Research recommendations from this
experiment are distinct from clinical authorization. Neither a favorable smoke
run nor any report flag may enable clinical recommendations. Keep the finite
probe family, conditional selected-policy target and model-dependence explicit.

The opt-in `regimens` command implements the professor-driven dose/model-library
revision. See `docs/DOSE_AWARE_WORKFLOW.md` for architecture, statistical targets
and outstanding gates. It fits 16 uniquely identified algorithm/feature
variants on a separate fictional-dose cohort, selects complete policies with
patient-grouped validation, and exports an HTML case and frozen JSON models.
It does not replace the class-level RA service. Its research candidate is
separate from `recommended_action`, which remains null until valid simultaneous
post-selection effect inference and independent clinical validation exist.
Never interpret bootstrap selection frequencies or observed-outcome RMSE as
calibrated treatment-effect uncertainty. Never feed clinical FHIR data directly
to the fictional-dose profile or use its safety constants as prescribing rules.

`RECOMMEND` now requires a singleton simultaneous-confidence candidate set
**and** a smallest simultaneous lower bound clearing the care-goal threshold.
Of those two the second is what moved the rate: measured over 120 patients the
singleton rule alone would recommend 34, and the lower-bound bar takes it to
14. Their combination sets an effective point-gap bar of **~0.071** (the 0.02
threshold plus a 0.051 simultaneous half-width) against a population whose mean
true top-two gap is 0.044, which is why three heavily overlapping strata —
TNF-naive at 66% of the cohort, anti-CCP negative, and the top
disease-activity tertile, union 207 of 240 patients — read **exactly 100%**
abstention.

**The bar decomposes, and the obvious culprit is its smallest term.** At the
mean contrast SE of 0.01726 it is `0.0200` (the care-goal threshold) plus
`0.0338` (an ordinary pointwise 95% half-width) plus `0.0168` (what Bonferroni
adds on top). Ordinary sampling uncertainty at this cohort size dominates, not
the multiplicity correction — and dropping the all-pairs family entirely, which
invariant 32 argues against anyway, moves recommendations from 14/120 only to
21/120 even with the singleton requirement also waived. The lever is sample
size or the threshold, not the family. That is a decision rather than a defect,
written up in `docs/OPEN_CLINICAL_DECISIONS.md` §1 and as a sendable draft in
`docs/PROFESSOR_EMAIL.md`.

Missing ALT or eGFR blocks feasible actions; a *stale* or undated one warns
(invariant 81) — `StageRecord.feature_days` carries the measurement date, which
Layer 1 used to discard, and `SAFETY_LAB_MAX_AGE_DAYS` is an illustrative
placeholder that fires on 0 of 40 cohort patients because the simulator writes
every lab fresh. Measured EULAR scoring raises on
missing pre/post DAS28 unless an explicit, traceable fallback is supplied.
The current synthetic serving estimators reject measured or fallback-derived
history endpoints rather than silently treating them as the training scale.
The corrected-horizon synthetic audit gives 12 recommendations and 108 equipoise
decisions among 120 scored patients under the simultaneous-lower-bound minimum-benefit rule.
The SILENT gate also requires an untouched final test;
this build has none, no live data, and sequential IPW effective sample size
below its threshold. Historical figures in the change log below describe the
rules as they existed when each experiment was run; the current executable
measurements are `cli audit`, `cli power`, `cli subgroups`, and `cli transfer`.
The draft study protocol is in `docs/VALIDATION_PROTOCOL.md`.

## Status notes moved from CLAUDE.md on 2026-10-21

Verbatim, newest first, so `CLAUDE.md` stays a short current-state summary.

- **2026-10-20 breast-focused preparation.** New clinical application work is
  breast-focused, with no serving changes or breast disease registration. The
  review checklist, source matrix, research-only decision audit and fictional
  one-decision fixture are documented in `docs/BREAST_FOCUS_PROTOCOL_20261020.md`.
  All 80 development datasets complete; voting matches selected-single in 78/80,
  and one weak-support refit loses value. No efficacy or superiority claim.
  All 1,489 tests pass. Twelve clinical choices and three reviewer records are
  pending, and no eligible longitudinal cohort exists. Generic continuation
  precision remains unresolved. See `docs/BREAST_FOCUS_IMPLEMENTATION_RESULTS_20261020.md`.

- **2026-10-20 stage-score / outer-training-size diagnosis.** The ordered
  follow-up in `docs/TERMINAL_STAGE_FOLD_PROTOCOL_20261020.md` adds observational
  spline-score traces, own-policy conditional controls, exact terminal nuisance
  substitution, and a fresh paired K=3/K=5 screen. All four development cohorts
  complete with passing whole-policy reference/audit checks. Five folds are
  not uniformly better: mean selected gains are +0.02259 (K=3) / -0.00296 (K=5)
  in this small two-world screen. Early conditional-reference precision remains
  insufficient in all eight probes; no strong early-stage attribution or
  default promotion. All 1,461 tests pass; 3,229 files across seven prior roots
  remain unchanged. Next: bounded validated feature reuse, tighter conditional
  references, then reviewed objective/loss tradeoffs and a fresh broader pilot.
  See `docs/TERMINAL_STAGE_FOLD_RESULTS_20261020.md`. Serving is unchanged.

- **2026-10-19 repeated cross-fitting / persistent-role follow-up.** New opt-in
  modules score all patients honestly in two repeated three-fold splits and
  compare shuffled versus patient-ID-persistent internal backward-fit roles.
  Protocol: `docs/TERMINAL_CROSSFIT_ROLES_PROTOCOL_20261019.md`. All 16 cohorts
  complete without failed fits; numerical gates and raw reconstructions pass.
  Spline repeated-score RMSE falls to 0.06007/0.03789 for shuffled/persistent
  aggregates, but the primary selector retains selected-single in all 16.
  Persistent roles reduce action flips without reducing adverse value-change
  magnitude; no promotion. A separately recorded post-screen guard refuses
  sizing from the degenerate zero-gain pilot. All 1,442 current regression tests
  pass. Six completed study roots, 2,884 files, remain unchanged. Next: stage-
  resolved score diagnosis and a controlled outer-training-size-gap test.
  See `docs/TERMINAL_CROSSFIT_ROLES_RESULTS_20261019.md`. Serving is unchanged.

- **2026-10-19 backward stability and score precision.** Separate opt-in modules
  add three-fit backward policy aggregation and train-standardized, regularized
  fixed-policy continuation scoring. The new matched-size/seed screen is defined
  in `docs/TERMINAL_STABILITY_PRECISION_PROTOCOL_20261019.md`; its source and seed
  namespace are separate from all completed evaluations. No serving changes.
  All 8 diagnostic and 16 independent cohorts completed without failures; checks
  and raw-audit reconstructions pass. Observed seed/size absolute value changes
  fall 38.5%/64.1%, but negative size-change magnitude barely improves. Richer
  scoring reduces aggregate contrast RMSE 25.4%, without changing any independent
  selection: 3/16 switches, all negative gains, mean selected gain -0.00659.
  Aggregate mean gain over selected-single is -0.00055, not superiority.
  All 1,424 regression tests pass; 2,176 historical artifacts are unchanged.
  Results and next priorities: `docs/TERMINAL_STABILITY_PRECISION_RESULTS_20261019.md`.
  Next: honest full-patient scoring and a persistent-role refit ablation, not
  post hoc penalty tuning or default promotion.

- **2026-10-18 selection follow-up (completed 2026-10-19).** Exact outer-fold policies
  are now retained for separate score-error and full-refit diagnostics, with an
  independent randomized score audit and same-cohort seed sensitivity control.
  Repeated-patient scoring and a prespecified consensus selector are research
  candidates only. Protocol: `docs/TERMINAL_SELECTION_PROTOCOL_20261018.md`.
  Completed evaluations are immutable; new artifacts use a separate directory
  and seed namespace. All 16 diagnostic and 24 independent datasets completed
  without failures; numerical checks and all 40 raw-audit reconstructions pass.
  Consensus reduces harmful policy switches from 4/24 to 2/24 and improves the
  stage-specialist mean gain from -0.0447 to +0.0849, but still loses in two
  worlds. The two-SE rule has zero observed losses, with 22/24 anchor selections
  and a missed useful gain. Large backward-refit shifts remain. Full regression
  passed all 1,408 tests; no source or serving changes during evaluation.
  Results: `docs/TERMINAL_SELECTION_RESULTS_20261018.md`.
  No serving changes or superiority claim.

- **2026-10-18 mechanism and nested selection.** Matched-core controls, richer
  continuation nuisance regression, honest role rotation and nested selection
  among complete single/global/backward procedures are implemented. No serving
  changes. The initial reference precision gate blocked later phases; the
  separately recorded 16,384-draw repair passes all 32 mechanism datasets and
  preserves every policy value/audit hash. All phases are complete: 32 mechanism,
  16 development and 80 independent datasets, zero recorded fit failures. A
  stale-lock recovery resumed only eight missing runs and preserved all 72
  completed independent records. Checksums/re-summarization/source checks pass.
  All 105 focused tests and the full 1,393-test regression suite passed.
  Rotation gains +0.1092 (MCSE 0.0198) in stage specialists; the primary selector
  gains +0.0502 (0.0232), without established consistent superiority. Next:
  distinguish outer-score error from full-refit instability before adding models.
  See `docs/TERMINAL_MECHANISM_RESULTS_20261018.md` and the implementation record.

- **2026-10-17 ensemble revision.** The original independent evaluation remains
  frozen in its own worktree. Separate opt-in revision modules add exact vote
  deduplication, repeat-cross-fitted regularization, simulation-only headroom
  diagnostics and honest backward common-continuation vote/contrast learners.
  `docs/TERMINAL_ENSEMBLE_REVISION_PROTOCOL_20261017.md` fixes the primary method,
  data roles, fresh seed namespaces and staged evaluation. No serving changes.
  Verified on 2026-10-18: development 32/32, sensitivity 32/32 and independent
  160/160 complete with zero failures; source/environment/protocol and numerical
  checks pass. Full regression: 1,375 tests passed. Primary global voting does
  not establish superiority; backward contrast gains +0.0932 (MCSE 0.0131) in
  stage specialists but loses on average in the other seven worlds. Findings and
  controlled ablations: `docs/TERMINAL_ENSEMBLE_REVISION_RESULTS_20261017.md`.
  Preserve completed stores; future methods require fresh evaluation seeds.

- **2026-10-17 terminal-outcome research track.** Four decisions at months
  0/6/12/18, endpoint B24, no dropout/death, known sequential randomization.
  Seven candidate Q learners feed a global weighted vote trained on held-out
  sequential terminal value. Opt-in only; no serving imports or promotion.
  Protocol: `docs/TERMINAL_ENSEMBLE_PROTOCOL_20261017.md`. Run with
  `PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_study --help`.
  The optional `terminal-research` extra supplies pinned numerical/forest
  libraries; all core runtime dependencies remain empty. Historical notes below
  describe the separate RA studies, not the objective of this new track.
  The 120-dataset pilot completes without failures, but does not clearly beat
  selecting one learner. See `docs/TERMINAL_ENSEMBLE_PILOT_RESULTS_20261017.md`.
  The frozen independent evaluation completed 240/240 datasets, zero failures;
  numerical and planned precision checks pass, but superiority is not established.
  Results: `artifacts/terminal_implementation_20261017/INDEPENDENT_RESULTS.md`.

Research scaffolding; every clinical gate is closed. The per-study notes that
used to fill this section are in `docs/RESEARCH_STATUS.md`, and the defect record
is in `docs/INVARIANTS.md`.

- **2026-10-12 evaluation-integrity follow-up.** The completed 200-worker v3
  stage-zero store was recovered and independently re-summarised; same-data
  stage-zero coverage is 96.0% complete and 96.5% retained. Numerical checks
  pass. The old seed block was reachable from smoke fixtures, so this remains
  development evidence, not untouched confirmation. See
  `docs/POLICY_REUSE_STAGE_ZERO_RESULTS_20261012.md`.
  The v2 deployment screen now separates estimator potential from operational
  actions, requires complete numerical audits and reference precision, records
  raw bootstrap draws, and isolates serving errors from candidate ingestion.
  Candidate-owned held-out calibration is absent: operational actions remain
  REVIEW/BLOCKED, not borrowed from serving. Fixture seeds are separate;
  `docs/EVALUATION_INTEGRITY_20261012.md` records the fresh study block and scope.

- **Serving.** `Q-Pooled` and `dWOLS-Shared` are averaged only where they
  estimate the same thing, at the final visit. Before it, `Q-Pooled` decides
  alone and the exclusion is recorded on the audit event (invariant 87).
  `RECOMMEND` needs a singleton simultaneous candidate set and a smallest
  simultaneous lower bound above the care-goal threshold.
- **The served intervals undercover, and that is the open problem.** Refitting
  the whole workflow 20 times, the share of patients whose every arm-pair
  interval holds the reference is far below the nominal 95% for the family,
  at stage 1 especially, against either dropout target (invariant 87,
  `docs/COVERAGE_DIAGNOSIS.md`). Most of the serving model's stage-1 error
  tracks current ALT, which its blip basis cannot represent (invariant 89).
- **Abstention is high, not proof of safety**: the fresh 202810081 diagnostic
  block gives 117 recommendations among 800 assessments; 12 fail the legacy
  reference's minimum-benefit margin. This is not an integrated-target error
  rate or a measurement of clinician fallback.
- **Six decisions block the next study**, including what dropout means and what
  to do with comorbid problem lists: `docs/OPEN_CLINICAL_DECISIONS.md`.
- **Prior matched-policy research did not clear the inference gate.** The independent
  20-fit study completed 8,000 bootstrap refits. Bounded terminal regression
  reduced high-clamp RMSE by 38.4%, but complete-follow-up stage-1 family coverage
  remained 81.5%. See `docs/MATCHED_CONTINUATION_RESULTS_20261008.md`. The next
  focus at that checkpoint was conditional continuation regression; serving is unchanged and
  confirmation remains on hold. Professor email sending remains on hold too.
- **Conditional integration improves accuracy, with incomplete inference.** The
  new 20-fit screen reduced stage-1 RMSE by 63.7% / 66.2% for complete / retained
  targets, but operational family coverage was 85.5% / 82.5%. See
  `docs/AGENT_LAYER_STATE_CONDITIONAL_INTEGRATION_20261008.md`. Next: shared
  terminal EM convergence, action-history support and fresh calibration. Serving
  and clinical gates are unchanged; available-interval coverage is not the
  operational denominator.
- **Fresh paired stability screen completed.** The opt-in likelihood solver
  resolves both historical EM failures, but the affected cells contain only one
  independent patient and remain regularization-sensitive. At N=800, all 2,880
  baseline bootstrap fits complete; integrated stage-1 coverage is 95.0% complete
  and 81.7% retained. Coarse stage-0 stress integration misses its precision
  budget. See `docs/CONTINUATION_STABILITY_RESULTS_20261008.md`; next priority is
  retained-benefit inference and local identification, not serving promotion.
- **Retention estimation contributes to retained-benefit error.** A pre-registered fresh
  20-triple test: substituting true P(return) cuts retained stage-1 RMSE 45%,
  half-width 0.051 to 0.032, and doubles recommendations (15 to 32/100); a
  logistic link modestly improves accuracy and raises coverage with wider
  intervals. Oracle substitution removes bias and sampling error together; it
  does not isolate precision. Next: retention precision, judged on RMSE and width as well as coverage. See
  `docs/RETENTION_DIAGNOSIS_20261008.md`.
- **Retention precision follow-up completed.** Fresh 20-dataset comparison:
  synthetic grouping cuts stage-1 value RMSE 34.9% versus full logistic;
  independent retention N=3,200 versus N=800 cuts it 28.3% and narrows intervals
  26.7%. All 11,200 candidate bootstrap evaluations complete. Grouped/large-cohort
  stage-1 coverage is 95%/93%, while common terminal coverage is 92%; no release
  claim follows. See `docs/RETENTION_PRECISION_REVIEW_RESULTS_20261008.md`.
  Next: grouping/transport robustness, clinical dropout semantics, then local
  support and stage 0. Grouping is synthetic only; serving remains unchanged.
- **Figures in `docs/INVARIANTS.md` are historical**: each describes the rules
  when it was measured. Check its recorded protocol and artifact before quoting
  it; do not repeat completed experiments solely to recover their results.
- **Retention robustness is not established.** The five-world screen completes
  40 datasets and 11,200 candidate bootstrap evaluations. Hard grouping covers
  only 8.3% under violated grouping; stage-pooled full logistic covers 70.8%
  under stage shift. Incompatible auxiliary follow-up covers 79.2% despite
  precision gains. Joint-path stage-zero checks pass on eight fresh and 12
  historical target/profiles, but sparse cells remain. See
  `docs/RETENTION_ROBUSTNESS_RESULTS_20261008.md`. Next: stage conditioning and
  target-population auxiliary calibration; no hard-group promotion, serving
  change or confirmation. Clinical decisions and email remain on hold.
- **2026-10-09 stage/transport follow-up is complete.** New stage-aware models,
  target-logit calibration and separate observation-weight ablation complete
  24 datasets and 7,680 candidate bootstrap evaluations without failures. In
  changed auxiliary follow-up, target N=800 calibration reduces value RMSE
  32.4% and improves observed coverage from 66.7% to 95.8%. The stage model's
  accuracy prediction fails: stage-shift value RMSE worsens 9.3% despite wider
  intervals and greater coverage. Small-calibration width prediction also
  fails. Terminal family coverage remains 83.3–91.7% across worlds with the
  shared backbone. See `docs/STAGE_RETENTION_RESULTS_20261009.md`. Next:
  terminal interval-tail/bootstrap diagnosis, retention event-support and
  transport validation, then whole-horizon inference. No promotion. The frozen
  run's misleading equal-spacing identifier has a documented metadata erratum;
  the current identifier correctly states variable visit intervals.
- **Terminal undercoverage is diagnosed** (`docs/TERMINAL_INFERENCE_RESULTS_20261009.md`).
  At N=800 the terminal fit is unbiased and its B=400 bootstrap covers 95.3%;
  B=40 with z covers 92.5%, so the v5/v6 terminal gap is bootstrap Monte Carlo
  noise, fixed by t(B-1) (95.5%). At N=400 the SE itself varies too much
  (B=400 92.1%), plausibly thin stage-2 arm support (untested). Next: t(B-1), B >= 200 for
  whole-horizon inference before attributing stage-1 error. No promotion.
- **Stage-1 inference holds for one frozen policy once bootstrap noise is removed**
  (`docs/STAGE_INFERENCE_RESULTS_20261010.md`). N=800 baseline, 100 datasets,
  B=200 t(199): complete 94.5%, retained 96.8%, oracle 95.9% / 95.0%. All 12
  predictions met. B=40 + t(39) matches B=200 + t(199), so screens may use it.
  Untested: variation between learned policies. Terminal sizing
  (`docs/SUPPORT_SIZING_RESULTS_20261010.md`): no sharp threshold; ~45 per-arm
  stage-2 support keeps family coverage near 94%, ~90 for nominal pairs.
- **Auxiliary retention transport** (`docs/TRANSPORT_CALIBRATION_RESULTS_20261010.md`):
  intercept calibration repairs a constant source shift; a new response-slope
  term partly repairs a slope shift (coverage 88.7% to 94.3%). An arm-only
  source shift drops calibrated contrast coverage to 31-34% (target-only 97%)
  while pooled probe RMSE looks *better*. Pooled calibration cannot certify
  transport; next is an arm-level diagnostic. Target-only stays the default.
- **Transport gate and repair, and policy variation (2026-10-11).** An arm-level
  score test (source error carried) holds size at 4% and detects a 1.0 log-odds
  arm shift 99.5% of the time, but a 0.5 shift only 43%
  (`docs/TRANSPORT_DIAGNOSTIC_RESULTS_20261010.md`). Arm-aware calibration covers
  94.5-96.5% in every world with 12-20% lower RMSE than target-only; a re-gated
  estimator is valid but about as wide as target-only, and a decide-once gate is
  unsafe (`docs/ARM_CALIBRATION_RESULTS_20261011.md`). Stage-1 coverage holds
  across ten learned policies (96% pooled, between-policy SD 0;
  `docs/POLICY_VARIATION_RESULTS_20261011.md`).
- **Stage 0 is qualified too** (`docs/STAGE_ZERO_INFERENCE_RESULTS_20261011.md`):
  joint-path rule in every draw, 80 datasets, B=40 t(39): complete 97.0%,
  retained 96.8% (oracle 97.0% / 95.3%), SE ratio 1.00, all 10 predictions met.
  Every stage is now qualified for frozen policies at N=800 in the baseline
  world. Integration margin is ~20%.
- **Single-cohort reuse is qualified at stage 1** (`docs/POLICY_REUSE_RESULTS_20261012.md`,
  `docs/POLICY_REUSE_REPLICATION_RESULTS_20261012.md`). Learning the policy and
  estimating on the same N=800 cohort covers 96.3% for both targets over 100
  datasets, +0.4 ± 0.5 points versus an independent policy; v1's -2.8 did not
  replicate. An empty-cell fallback (exact here) rescues splitting, but split
  intervals are 1.5x wider and recommend 4.5x less often. Stage-0 reuse was
  untested at that checkpoint; the recovered v3 results are recorded above.
  The prior-TNF transition is deterministic by contract, so it need
  not be estimated.
