# Tracing a second agent: eleven learners with a rule for staying silent

Written 15 December 2026, before any cohort of this study was generated. Simulation only. Every number is fictional and no clinical workflow changes.

## Why

Advice tracing has been applied to one learned agent, in S1, where there is little room for better actions. This study applies it to a second agent in worlds that have room. It asks where the eleven-learner agent's gain comes from: speaking, timing or action.

**Known beforehand.** In a 20-cohort pilot (`WORLD_SCREEN_RESULTS_20261215.md`) the eleven-learner combination, LS-11, beat "intensify if active" in three late-report worlds by 0.0075, 0.0339 and 0.0641. It spoke at every two-option visit. An agent that always speaks has no timing: random timing at its own rate is the same policy, so its timing skill is zero by definition, and its whole lead over the rule is action skill. Only an agent that can stay silent has timing to trace.

## The agent

- **Learning.** LS-11 exactly as in the pilot: `followup/stack.py`, 1,000 usual-care patients, the same folds, weights and refit.
- **Silence.** The rule TreatmentRx already uses, unchanged in form. The agent speaks only if all of these hold:
  1. its held-out calibration error for the last visit is at most 0.05, over patients who had a choice there;
  2. at least 10 training records match the visit, reported disease, function and recent fall;
  3. the lower end of the 95% interval for its preferred treatment is above 0.02.
- **Interval.** The basic bootstrap: 100 resamples of whole patients, all eleven learners refitted each time, weights held fixed.
- **Clinician.** Follows an offer with probability 0.90, otherwise usual care.

A cohort in which the agent never speaks stays in the analysis with all its contrasts at zero.

## Design

- **Worlds.** Late A, B and C, the three late-report worlds of the pilot and the known-answer test. S1 is added for reference, so that the two agents can be compared in one world.
- **Cohorts.** 30 fresh cohorts in each late-report world and 20 in S1. The seeds are new. No pilot cohort is used. The numbers were set by computing time: each cohort needs about 100 refits of eleven learners. There is no interim look and no extension.
- **Tracing.** The frozen code of the known-answer test, with "intensify if reported disease is active" as the reference action. Random timing may speak at every two-option visit, at the agent's own rate per visit. In Study E1 random timing was limited to visits that passed the support and calibration checks, so the two traces differ slightly in this respect.
- **Two versions.** The agent with its silence rule (primary) and the same fitted agent speaking at every two-option visit (descriptive).

## Primary contrasts

Timing skill and action skill of the agent with silence, in each late-report world: six contrasts on benefit. Two-sided paired t intervals across cohorts with Bonferroni coverage 99.17% each (family error 0.05). Above zero supports skill. Below zero supports the opposite. Otherwise the result is inconclusive, never "no effect".

Everything else is descriptive, with 95% intervals: the additive account, function, advanced disease, offers, how often the agent disagrees with the rule when it speaks, the share of patients in classes losing at least 0.01, the always-speaking version and S1.

## Predictions

- E1. Action skill is above zero in Late B and Late C.
- E2. Timing skill is above zero in all three late-report worlds.
- E3. In Late B and Late C, speaking is less than half of the gain over usual care.
- E4. In S1, action skill is not above zero.
- E5. Silence lowers the share of patients in classes losing at least 0.01, in every world.

## Reporting rules

- Report advanced disease and function next to every benefit result.
- Do not say that the agent beats the best simple rule, every single learner, or the one-line rule offered at every visit unless the numbers here show it. Report the last comparison in every world.
- Any failed cohort is reported. More than one failed cohort in a world blocks the claims for that world.
- The worlds were chosen because they leave room over the reference rule. A positive result shows what tracing finds when there is something to find. It does not estimate how often that happens.

## Checks before launch

The fitting code must reproduce the stored pilot result for one cohort: same weights and the same value when the agent always speaks. The protocol, code, tests and every source it depends on are hashed before the first cohort, and the run uses a separate frozen copy.

A dry run of eight cohorts, with throwaway seeds and four resamples instead of 100, checked that the code runs from start to finish. Only its run times and the names of its output fields were read, never a value.
