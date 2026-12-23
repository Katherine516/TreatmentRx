# E5c · Can reassessment preserve both disease control and function?

12 December 2026 · Synthetic development only · [Rationale](STUDY_E5B_DECISIONS_20261212.md)

Compare joint policy J with oldest reports first D at **0.5 requests per starting patient only**. Reproduce E5b P as a secondary benchmark. Keep the E5b simple treatment rule, clinician behavior, full receipt, common draws and S3 patient model unchanged. Use 20 new blocks with 1,000 usual-care training histories at seed 71212000 + 1000 × index (0–19) and 10,000 separate assessment histories at the next seed. Match requests at months 6, 12 and 18. Run base, instant, no hazard, slow, high hazard and ten sequential deadline windows as in E5b. Only base J minus D is primary.

## Policy before seeing results

Use E5b's two forecasts and training-only D continuation. Add a forecast for expected month-24 function under both request choices. Advanced disease is absorbing for disease only. Approximate subsequent function transitions there with the learned active-disease standard-order function kernel, including an advanced event during a wait. This is an extrapolation.

For each deadline window consider rankings by predicted net gain + a × progression reduction + b × function gain, with a in {0, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6, 8, 12, 16} and b in {0, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6}. Use the preassigned tie draw. Among these allocations choose the greatest total predicted net improvement over D that does not worsen either predicted progression or function on the same queue. Keep D on ties or infeasibility. Use a numerical tolerance of 1e−10 on queue totals. This finite search replaces P's reserve and hedge. It does not guarantee optimality or actual noninferiority. No truth or downstream outcomes enter allocation.

## Advancement decision

Compute paired two-sided 95% Student intervals on 20 independent cohort differences. Require advanced disease upper ≤ 0, function lower ≥ 0, raw B24 lower > 0, net B24 lower > 0.001 and each E5b subgroup mean raw difference > −0.01. Report sensitivity to the previous −0.05 function margin and net thresholds of 0, 0.0005 and 0.002. Show function gains and losses within matched paths, baseline deterioration, access, waiting events, reassignment and fallback. Report every service scenario without choosing a winner. Preserve D wherever any primary condition fails. No retuning, confirmation, efficacy inference or change to historical studies.

Illustrate cohort planning using paired development standard deviations, 95% intervals and a 90% joint target for the four interval criteria by allocating at most 2.5% type II error per endpoint. Use a noncentral t model. Mark endpoints at or beyond the wrong side of a target as unsupported. Separately retain subgroup screens, calibration, margin review and independent validation as prerequisites. No fixed confirmation cohort count follows from this exercise.
