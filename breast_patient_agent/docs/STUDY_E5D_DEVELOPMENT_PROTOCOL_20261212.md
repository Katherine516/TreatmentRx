# E5d · Subgroup access and progression during reassessment

12 December 2026 · Synthetic development protocol recorded before launch

## Question and design

Can a reassessment policy preserve observable subgroup access and reduce progression without giving up the function and net benefit sought in [E5c](STUDY_E5C_DEVELOPMENT_RESULTS_20261212.md)? Keep E5c, including the missed progression endpoint, intact. This is a development comparison after seeing E5c. The historical 20 cohorts will not be pooled with the new cohorts.

Use 20 paired blocks indexed 0–19. Fit from 1,000 usual-care S3 histories at seed 81212000 + 1000 × index. Evaluate on 10,000 new patient agents at the next seed. Each strategy shares initial patients, physiological and service draws. E5c's simple treatment rule, receipt model, service charges, function forecast and D continuation stay fixed. Use 0.5 requests per starting patient, exactly 1,667 / 1,667 / 1,666 per cohort at months 6 / 12 / 18. Repeat the base, instant, no-hazard, slow, high-hazard and ten successive window scenarios. Split visit quotas equally across windows, giving earlier windows any remainder. No borrowing or later-window ranking. Hold the 1.0 capacity study closed.

## Four policies

- D uses oldest reports first with missingness priority. This remains the active reference.
- J reruns the unchanged E5c joint policy. K minus J measures change from the prior method on identical patients. Never infer that difference by subtracting independent studies.
- A is an access control. Within each window, determine whom D would select on A's current history. Preserve its exact slot counts within the intersections of observed age band (50+ or younger), comorbidity, baseline fitness and whether a previous request has been made. This preserves first requests as well as repeat requests. Use one common pair of E5c ranking weights across cells. Among the 91 choices, maximize total predicted net improvement over this D allocation subject to nonnegative total predicted progression reduction and function change. Fall back to D if none gives a positive net gain.
- K is the E5d candidate. Use the same slot counts, computed on K's history. Within each cell separately keep choices with positive predicted net gain and no predicted worsening of progression or function. Require at least 25% of the greatest progression reduction among these feasible choices, then maximize predicted net gain. This buffer is a development assumption to avoid near-zero predicted protection. Use D for cells with no feasible improvement. Break ranking ties using preassigned uniforms, keep the earliest weight pair on equal gains and use 1e−10 tolerance on queue totals.

All policies see released records and their own request history. Only A and K use the three baseline attributes for allocation. Activity, support, hidden susceptibility and recovery, evaluation outcomes and future reports are excluded from ranking. No clinical eligibility rule follows from these synthetic groups. Audit slot matching within each policy's current queue. D's actual later histories can differ. Independently check realized access against the complete D trajectory.

## Primary decision and comparisons

Base K minus D must pass every E5c criterion and the new subgroup checks. Compute unadjusted two-sided 95% paired t intervals across 20 independent cohort differences. Each block has equal weight, including within subgroups. Use the following development thresholds.

1. Advanced disease at month 24 upper bound ≤ 0, mean function lower bound ≥ 0, raw B24 lower bound > 0 and net B24 lower bound > 0.001. Net deducts 0.001 per request, 0.001 per extra visit and 0.0001 per waiting day. All ten original subgroup mean B24 differences must exceed −0.01.
2. For each of the six observed age, comorbidity and fitness levels, require the upper bound on month-24 advanced disease difference ≤ 0. Report all six, including small or unfavorable differences.
3. For each of those levels require lower bounds ≥ −0.01 for both mean request count per starting patient and probability of any request. These are exploratory tolerances of one request and one person reached per 100 starters, respectively. The local cell rule allows no slot shortfall at a given window. Report losses separately if later eligibility changes.

Report K minus J as the prespecified paired comparison with E5c, A minus D and K minus A as mechanism checks, and J minus D to check reproducibility. Secondary reporting includes ten subgroups plus eight observable intersections, mean function and deterioration from baseline at months 6, 12, 18 and 24, two consecutive visits below baseline, individual terminal function differences on paired draws, workload and fallback. Hidden groups and intersections are diagnostic. Stratified intervals are exploratory, overlap and have no multiplicity correction. The primary rule requires simultaneous passage of all gates. No outcome-dependent redesign, pooling, replacement of K by a secondary arm or confirmation.

## Feasibility and interpretation

The only workflow example available for this run is fictional. Keep E5c service assumptions and report sensitivity across all six scenarios. Revisit capacity and margins after a site-authorized timing audit and chronological validation. Keep D as research reference on failure. Even a pass would require workflow calibration, margin review and independent replication before considering confirmation. This experiment evaluates a synthetic queue and has no clinical serving path.
