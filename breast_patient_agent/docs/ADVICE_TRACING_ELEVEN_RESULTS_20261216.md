# Results: tracing the eleven-learner agent

16 December 2026. Simulation only. Every number is fictional and no clinical workflow changes. [Protocol](ADVICE_TRACING_ELEVEN_PROTOCOL_20261215.md) · [Numbers](advice_tracing/eleven.json) · [Manifest](advice_tracing/eleven_manifest.json)

## In short

**The second agent has real timing and action skill in all three late-report worlds.** In S1 almost all of its gain comes from speaking at all, as it did for TreatmentRx. So the method gives different answers where the truth differs.

**Its silence rule is expensive.** Silence removes most of the harm, but also gives up 66% to 77% of the gain in the late-report worlds.

All 110 cohorts completed. All five predictions held. These are simulated worlds chosen because they leave room for better actions, so the results do not say how often an agent would have such skill.

## Primary results

The agent with its silence rule, 30 fresh cohorts per world, mean benefit (0 to 1). Intervals have 99.17% coverage each, for a family error of 0.05 over six contrasts.

| World | Timing skill | Action skill |
| --- | --- | --- |
| Late A | +0.0016 (0.0010 to 0.0021) | +0.0012 (0.0005 to 0.0018) |
| Late B | +0.0028 (0.0018 to 0.0037) | +0.0067 (0.0046 to 0.0089) |
| Late C | +0.0094 (0.0071 to 0.0118) | +0.0216 (0.0171 to 0.0262) |

All six are above zero. Timing skill and action skill share the agent's own value and must not be added.

## Where the gain over usual care comes from

These three parts add up. Descriptive.

| World | Gain | Speaking | Timing | Action | Speaking's part of the gain | Interaction |
| --- | --- | --- | --- | --- | --- | --- |
| S1 (20 cohorts) | +0.0120 | +0.0113 | +0.0011 | -0.0004 | 95% | +0.0009 |
| Late A | +0.0029 | +0.0009 | +0.0011 | +0.0008 | 32% | +0.0008 |
| Late B | +0.0095 | +0.0013 | +0.0021 | +0.0061 | 14% | +0.0013 |
| Late C | +0.0248 | +0.0016 | +0.0055 | +0.0177 | 6% | +0.0079 |

- **Speaking counts for little in the late-report worlds partly because the reference rule is weak there.** The rule acts on a report that is one visit old. A better reference would leave less to the agent.
- **In Late C the split depends on the order of the swaps.** The action part is 0.0138 at random moments and 0.0216 at the agent's own moments.
- **The agent disagrees with the rule when it matters.** Its offers differ from the rule in 15%, 21% and 29% of cases in Late A, B and C, against 0.4% in S1.
- **In S1 the action skill is inconclusive:** -0.00001 (95% interval -0.00005 to +0.00003).

## What silence costs and what it prevents

| World | Version | Offers per patient | Gain over usual care | Advanced disease vs usual care (points) | Patients in classes losing at least 0.01 |
| --- | --- | --- | --- | --- | --- |
| S1 | With silence | 1.25 | +0.0120 | -0.52 | 0.05% |
| | Always speaks | 3.85 | +0.0275 | -2.52 | 3.7% |
| | One-line rule, every visit | 3.88 | +0.0339 | -4.02 | 0% |
| Late A | With silence | 0.28 | +0.0029 | +0.06 | 0.6% |
| | Always speaks | 3.75 | +0.0123 | -0.31 | 25.0% |
| | One-line rule, every visit | 3.78 | +0.0088 | -2.44 | 0% |
| Late B | With silence | 0.59 | +0.0095 | -0.05 | 2.2% |
| | Always speaks | 3.73 | +0.0380 | -1.72 | 13.6% |
| | One-line rule, every visit | 3.74 | +0.0051 | -2.07 | 0% |
| Late C | With silence | 0.81 | +0.0248 | -0.45 | 2.3% |
| | Always speaks | 3.75 | +0.0726 | -3.21 | 20.4% |
| | One-line rule, every visit | 3.74 | +0.0058 | -2.01 | 21.6% |

- **Against the one-line rule at every visit,** the agent with silence scores higher in Late B (+0.0044, 95% interval 0.0028 to 0.0060) and Late C (+0.0190, 0.0158 to 0.0221). It scores lower in Late A (-0.0059) and S1 (-0.0219), in every cohort.
- **It always leaves more advanced disease than that rule:** +3.5, +2.5, +2.0 and +1.6 points in S1, Late A, B and C. Part of this is simply that the rule speaks far more often.
- **When it always speaks,** the agent's lead over the rule is clear in Late B (+0.0329) and Late C (+0.0668). It is not clear in Late A (+0.0035, -0.0001 to +0.0072), and in S1 the agent does worse (-0.0064).
- **Below usual care:** no cohort with silence. Without it, 2 of 30 in Late A and 1 of 20 in S1.

## Function and disease

Timing again raised function and, in most worlds, advanced disease.

| World | Timing skill, function (0 to 3) | Timing skill, advanced disease (points) |
| --- | --- | --- |
| S1 | +0.017 (0.007 to 0.028) | +0.45 (0.01 to 0.89) |
| Late A | +0.007 (0.004 to 0.009) | +0.04 (-0.03 to +0.11) |
| Late B | +0.017 (0.014 to 0.021) | +0.20 (0.05 to 0.35) |
| Late C | +0.039 (0.036 to 0.043) | +0.34 (0.20 to 0.49) |

## Predictions

| | Prediction | Held |
| --- | --- | --- |
| E1 | Action skill above zero in Late B and C | Yes |
| E2 | Timing skill above zero in all late-report worlds | Yes |
| E3 | Speaking is less than half of the gain in Late B and C | Yes |
| E4 | No action skill above zero in S1 | Yes |
| E5 | Silence lowers the loss share in every world | Yes |

E1 and E3 were likely from the start, because the pilot had shown that this combination beats the rule in these worlds.

## Limits

- The worlds were chosen for their room over the reference rule.
- The interval holds the learner weights fixed, so it is somewhat too narrow.
- Random timing here may speak at every two-option visit. In Study E1 it was limited to visits that passed the support and calibration checks.
- The study does not show that eleven learners are better than one. The pilot found a single learner slightly ahead.
- Values are exact because the worlds are simulated. Nothing here shows that the trace works on real records.

## Checks

The records match the frozen manifest. The shares add up in all 110 cohorts. One cohort was refitted from scratch and matched its stored record exactly. The fitting code also reproduces a stored pilot cohort.

For one S1 cohort, the older separate evaluator gave the same four values to within 1e-13. The first attempt did not match. That evaluator had been set up for planted agents, which ignore the tumor marker, so it looked up only patients without one. In S1 the marker carries no information, but the learned agent still reacts to it. Averaging over patients with and without the marker gave the match.

## What follows

The silence rule is the weakest part of this agent. Its bar was set for TreatmentRx and not for this agent. A less cautious rule is worth testing, on fresh cohorts and with the loss share as the limit. The trade-off seen here must not be used to pick the new bar and test it on the same cohorts.
