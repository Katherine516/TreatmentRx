# Decision rule question for the biostatistics professor

This is a draft to send for review. The numbers below come from the current
synthetic six-arm serving pathway (`cli subgroups`, 240 scored patients, seed
4242). They are a software diagnostic, not a clinical study or a proposed RA
minimum clinically important difference.

## Suggested message

> We need your judgment on the treatment decision target before changing the
> agent's inference rule. For the induction goal, it recommends an arm only if
> the lower simultaneous confidence bound for its benefit exceeds every
> feasible comparator by more than 0.02 outcome units. The 0.02 is an
> illustrative software threshold, not a clinically established MCID. Other
> care goals currently use illustrative thresholds of 0.05, 0.08, and 0.10.
>
> With six arms, the selected leader and its comparators come from the same
> estimates. The serving rule therefore uses a two-sided Bonferroni level of
> 0.05/15 for all 15 unordered arm pairs. In the current 240-patient synthetic
> subgroup run, mean contrast SE is 0.01726 and mean simultaneous half width
> is 0.05066. A contrast with this typical SE would need a point estimate above
> about 0.0707 to put its lower bound above the 0.02 induction threshold.
> A pointwise 95% interval at the same SE would have a half width of about
> 0.0338 and require a point estimate above about 0.0538. Thus Bonferroni
> adds about 0.0168 to the typical required estimate; ordinary uncertainty
> already contributes about 0.0338.
>
> In that same run, the anti-CCP-negative (90 patients), TNF-naive (158), and
> high-DAS28 (80) strata each abstain for 100% of their members. These strata
> overlap: their union is 207/240 patients, all of whom abstained. The pooled
> abstention rate is 211/240. Their mean true top-two gaps are 0.0338, 0.0384,
> and 0.0317 respectively in the synthetic generator. This suggests the high
> abstention reflects both the narrow underlying treatment gaps and the
> evidence threshold, not merely the multiplicity adjustment.
>
> What endpoint and time horizon should define a clinically meaningful benefit
> for each care goal, and what minimum benefit would patients and clinicians
> accept? Is the intended decision a single treatment recommendation only when
> it clears every feasible alternative, or should the agent report a set of
> plausible options for clinician choice? What family-level false recommendation
> risk, coverage, and subgroup abstention rates would be acceptable for that
> intended use? We can compare the current all-pairs Bonferroni bands with a
> prespecified joint max-statistic method under independent validation, while
> preserving the same error target. Which comparison and decision outcome would
> you want locked before seeing real clinical outcomes?

## Evidence and interpretation for the discussion

| Quantity | Current synthetic run |
| --- | ---: |
| Scored patients | 240 |
| Abstentions | 211 (87.92%) |
| Mean contrast SE | 0.01726 |
| Mean simultaneous half width | 0.05066 |
| Bonferroni critical value, 15 pairs | 2.9352 |
| Pointwise 95% critical value | 1.9600 |
| Illustrative induction threshold | 0.0200 |
| Typical lower-bound requirement | Point contrast > 0.0707 |
| Three 100%-abstaining strata, union | 207/240, counted once |

The `0.0707` calculation uses the mean SE and a symmetric interval as an
illustration. Actual patients have different SEs, care goals, feasible menus,
and comparator-specific bounds. The three subgroup counts must not be summed,
because membership overlaps. The three subgroup true gaps are simulator-only
diagnostics, unavailable for real patients.

The current multiplicity correction was chosen for a six-arm selected-leader
problem; simply replacing it with five unadjusted comparisons would change the
error guarantee. A joint max-statistic procedure is a research candidate to
validate prospectively, not an approved replacement. Endpoint, MCID, harms,
human role, error tolerance, and whether option sets are useful are clinical
and patient decisions. The agent currently lacks real cohort outcomes and
independent clinical validation, so no threshold or inference rule should be
promoted for care on these numbers.
