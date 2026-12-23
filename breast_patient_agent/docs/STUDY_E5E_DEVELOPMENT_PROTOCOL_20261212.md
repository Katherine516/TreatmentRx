# Study E5e, part 2 · Protecting function over time

12 December 2026 · Development protocol set before the simulation

## Design

Use the cohorts, paired draws, scenarios and fixed quotas of the [buffer comparison](STUDY_E5E_BUFFER_PROTOCOL_20261212.md). Run T after its five controls in each block without using their outcomes. The primary contrast is **base T minus D**. Prespecify T minus K (E5d), T minus J (E5c) and T minus Z on the same patients. Also report every control versus D and the part 1 contrasts. Never subtract unpaired historical estimates. D remains the research reference on failure.

## Intervention

Define sustained decline as at least one pair of consecutive scheduled post-baseline visits with function strictly below that patient's initial level. Possible first completions are months 12, 18 or 24. Recovery does not undo an earlier event. This definition does not require uninterrupted decline between observations.

Estimate the probability of this event by a backward recursion for each baseline level. For a patient without an event yet, transition into the event if both the current and next function are below baseline. Otherwise continue with the next function and disease state. The continuation after month 24 is zero. Use E5c's learned transitions, report availability, action probabilities, waiting events, and estimated D continuation after the current decision. For advanced disease use the same learned active/standard function transition as E5c. The incremental prevention score is zero once an event is observed. Use released information only. No future outcomes, hidden susceptibility or recovery enter ranking.

T keeps K's access cells (observed age band, comorbidity, baseline fitness and prior request) and exact first/repeat slot counts of D on T's visible queue. Compute K's original 25% progression floor from the original 91 rankings. Add two sets of those rankings with 0.25 or 1.0 times the predicted reduction in sustained decline added to the score. These are exploratory search weights, not clinical utilities. Keep the original rankings first. Across these choices maximize net gain with positive predicted net gain, no predicted loss of terminal function, at least K's original predicted progression floor and no predicted increase in sustained decline per cell. Break ties by existing order and preassigned uniforms. Retain the D allocation if infeasible. Use 1e−10 tolerance. A fallback preserves the D baseline and may forgo a positive buffer. Count these separately. The local forecast is no guarantee of observed outcomes.

## Advancement

Require **all** E5d criteria plus an upper 95% bound ≤ 0 for the overall sustained-decline difference. The E5d criteria are overall advanced disease upper ≤ 0, mean terminal function lower ≥ 0, raw B24 lower > 0, net B24 lower > 0.001 and each of the ten original subgroup mean B24 differences > −0.01. For each of the six observed age, comorbidity and fitness levels require advanced disease upper ≤ 0 and lower bounds ≥ −0.01 for both requests per starter and fraction reached. Keep the 0.001 hurdle as a synthetic research convention. B24 is (1 − disease category / 2) × function / 3. Net deducts 0.001 per attempt, 0.001 per extra visit and 0.0001 per waiting day.

Report two-sided paired 95% t intervals over 20 equally weighted blocks. Check first-event timing, visit-level function, terminal differences, ten marginal groups, eight observed intersections, access, charges, fallback and sensitivity across services. Do not use latent groups to allocate slots. No multiplicity adjustment. The scenarios, follow-up visits and overlapping groups are dependent exploratory analyses. No policy substitution, retuning, new confirmation or claims of clinical validity.
