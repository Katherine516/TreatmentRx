# Where can personalizing matter? World screen and eleven-learner test

Written 15 December 2026, before the grid was computed and before any learner was fitted in a new world. Simulation only. Every number is fictional and no clinical workflow changes.

## Why

In Study E1 a one-line rule, "intensify if disease is active", beat the TreatmentRx agent in all 100 cohorts. The reason is the patient world, not only the agent: in S1 the best possible policy beats that rule by 0.003 benefit, so no learner could have shown a worthwhile gain. This study first finds out, exactly, which kinds of patient world leave room for personalized advice. Only then does it ask whether the eleven-learner combination can use that room.

Known beforehand: the room in S1 (0.003), and that delayed reports widen the room over the one-line rule to about 0.019 (Study E3). The other worlds below had not been computed.

## Part A: the exact screen

**Worlds.** All 96 combinations of six features. Each keeps S1's structure: visits at 0, 6, 12 and 18 months, disease controlled, active or advanced, function 0 to 3, and benefit B24 at 24 months.

| Feature | Levels |
| --- | --- |
| Tumor marker, read before the first visit | Right 50% (no marker), 75% or 90% of the time about whether the tumor resists standard care |
| Toxicity: chance that function falls under intensified care, susceptible / other patients | 50% / 30% (S1), or 80% / 10% |
| How well age and comorbidity predict susceptibility | S1 (15% to 70%), or strong (5% to 90%) |
| Benefit of intensifying in sensitive tumors | S1, or none |
| Relapse of a controlled resistant tumor under standard care | 30% (S1), or 60% |
| Disease reports | Current, or one visit late (advanced disease is always reported at once) |

**Care.** As in the patient loop: advice at every visit where two treatments are possible, followed with probability 0.90, otherwise usual care.

**Best policy.** The best possible policy given what TreatmentRx sees: the visible profile, the marker, and the whole reported history.

**Simple rule.** A strong one on purpose. It is the best of:
- every fixed table on reported disease and current function, the same at every visit, written separately for the two answers to one yes/no question about the patient (age, comorbidity, fitness, activity, support or marker);
- "intensify if active";
- "intensify if active, unless function has just fallen".

It is chosen with full knowledge of the world, which no real clinician has. Room beyond it needs several patient features or the history.

**A world qualifies** if the best policy, compared with that simple rule,
1. gains at least 0.02 benefit (the agent's own minimum worthwhile gain),
2. has at most 0.5 percentage points more advanced disease, and
3. loses at most 1 percentage point of function.

Benefit, advanced disease and function are reported separately for every world, qualifying or not.

**Worlds for Part B.** For each reporting delay: the qualifying world with the median gain (lower median) and the one with the largest gain. At most four. If none qualifies, Part B stops and that is the result. Any wider grid would be a labelled second round.

## Part B: the eleven learners

**Training.** Cohorts of 1,000 patients under usual care alone, one observed outcome each (noise SD 0.05), with known treatment probabilities. The eleven learners and LS-11, the method that passed the two-part gate, are the patient-loop versions in `followup/stack.py`, unchanged. They read current disease, function, a recent fall, the last treatment, relapse, the share of intensified visits, the visible profile and the marker.

**Policies.** Each learner and LS-11 advises at every two-option visit. The abstention gate is left out, so the comparison is only about what to advise. Every policy is then valued exactly on the world it was trained in: no evaluation sample.

**It passes only if all of these hold**, each one-sided at 0.05 with cohorts as the unit:
1. **Simple rule.** In every test world, LS-11 beats the simple rule above.
2. **Single learners.** Averaged over the test worlds, LS-11 beats each of the eleven learners.
3. **Chosen learner.** In every test world, LS-11 beats the single learner with the lowest cross-validated loss on the same data.

All must pass, so no multiplicity correction is needed. Also reported, with no pass or fail: the gain over "intensify if active", the share of the available room captured, advanced disease and function separately, how often LS-11 is more than 0.02 worse than the simple rule, and the equal-weight combination.

If LS-11 beats "intensify if active" but not the stronger simple rule, the report must say so in those words. It may not be described as beating simple care.

**Pilot.** 20 cohorts per test world. It stops the study if LS-11's mean gain is zero or negative for hypothesis 1 or 3 in any test world, or for hypothesis 2 against any learner.

**Sizing.** Half the pilot's mean gain, 1.1 times its SD, joint power 0.90 over hypotheses 1 and 3, 100 to 300 cohorts per world, the same number in each. Above 300 the study stops and the project owner decides. Pilot cohorts never enter the confirmation.

**Freeze.** Code, tests, seeds and sizes are committed before the confirmation runs. Failed cohorts stay in the denominator: any failure is reported, and more than 1% blocks the claim.

## Checks

- The screen must reproduce S1's best policy and the prespecified simple rule from the older recursive evaluator, and the E3 values for both reporting delays.
- The simple rules are valued twice, by the history tree and by a separate 72-state chain.
- Sampled training cohorts must agree with the exact value of usual care.

## Limits fixed in advance

A qualifying world shows that personalization could matter *if patients were like that*. It says nothing about whether real patients are. The features were chosen to leave room, so the share of worlds that qualify is not an estimate of anything clinical.

---

# Amendment 1: second round

Written 15 December 2026, after the screen was computed and **before any learner was fitted in any of these worlds**.

**What the screen showed.** No world qualifies (0 of 96). The largest room beyond the best one-question rule is 0.0195. Part B as written above therefore stops, and that is its result.

**Why a second round.** The simple rule in Part A was chosen with full knowledge of each world. No clinic has that; it would have to learn such a rule from the same records as everyone else. The second round asks the question a clinic faces: given the same 1,000 records, is the eleven-learner combination better than the rule of thumb, and better than a simple rule learned from those records?

This is an easier test than Part B's. A pass may not be described as beating the best simple rule, and the screen's negative result must be reported next to it.

**Worlds.** Same three conditions as before, with "intensify if active" as the comparison: gain of at least 0.02, advanced disease at most 0.5 points higher, function at most 1 point lower. This is already computed and leaves 29 worlds, all with late disease reports. Three are used: the smallest gain, the median and the largest. S1 is fitted as well, for reference only.

**Learned one-question rule.** From the same records and folds: a shared rule on reported disease and function, plus the answer to one yes/no question or none, with or without products of the terms. The question and form are those with the lowest cross-validated contrast loss. Same advice schedule as LS-11.

**It passes only if all of these hold**, each one-sided at 0.05:

1. In every test world, LS-11 beats "intensify if active".
2. In every test world, LS-11 beats the learned one-question rule.
3. Averaged over the three worlds, LS-11 beats each of the eleven learners.
4. In every test world, LS-11 beats the single learner with the lowest cross-validated loss.

**Unchanged:** training, learners, exact valuation, 20 pilot cohorts per world, the stop on a zero or negative pilot mean for any hypothesis, the sizing rule (now joint over hypotheses 1, 2 and 4), the limit of 300 cohorts per world, separate reporting of advanced disease and function, and the distance to the best simple rule of Part A.
