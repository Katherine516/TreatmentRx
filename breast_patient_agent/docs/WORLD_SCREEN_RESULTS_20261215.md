# Where can personalizing matter? Results

15 December 2026. Fictional simulation only. [Protocol and amendment](WORLD_SCREEN_PROTOCOL_20261215.md) · [All 96 worlds](world_screen/screen.json) · [Pilot](world_screen/pilot.json)

**In short**

- No world out of 96 leaves room worth having beyond a good simple rule, when that rule is chosen with full knowledge of the world.
- With only 1,000 records to learn from, the eleven-learner combination (LS-11) beat the rule of thumb and a learned simple rule in all three late-report worlds.
- It did not beat every single learner, so the second round stopped after its pilot, as frozen. There was no confirmation, and these gains are development results.

## Part A: the exact screen

The best possible policy was compared with the best rule that uses reported disease, function and one yes/no question.

| Compared with | Largest gain | Worlds gaining at least 0.02 | Of those, neither endpoint materially worse |
| --- | ---: | ---: | ---: |
| Best one-question rule, full knowledge of the world | 0.0195 | 0 of 96 | 0 |
| "Intensify if active" | 0.0883 | 75 of 96 | 29 |

- The median gain over the one-question rule is 0.008. In S1 it is 0.0006.
- The rule of thumb is the weak point. The gap to it averages 0.048 when disease reports arrive a visit late and 0.025 when they are current.
- All 29 worlds in the last column have late reports. With current reports, every world that gains at least 0.02 over the rule of thumb breaches an endpoint limit.
- The grid was built to leave room. How many worlds qualify is not an estimate of anything clinical.

Reading: in this family of worlds, most of the value lies in *knowing* the right simple rule, not in using a complicated one. The task that remains for a learner is to find a near-best policy from limited records.

## Part B, second round: the pilot

Easier than the original Part B, and defined after the screen but before any learner was fitted. 20 cohorts of 1,000 patients per world, every policy valued exactly. All 80 fits completed, including 20 in S1 for reference.

| World (late reports) | A: smallest room | B: median | C: largest |
| --- | ---: | ---: | ---: |
| Marker accuracy | 75% | 90% | 90% |
| Best possible policy | 0.5644 | 0.5698 | 0.6057 |
| Best one-question rule, full knowledge | 0.5596 | 0.5654 | 0.5923 |
| **LS-11** | **0.5396** | **0.5445** | **0.5815** |
| Rule of thumb, "intensify if active" | 0.5321 | 0.5106 | 0.5175 |
| Usual care | 0.5234 | 0.5055 | 0.5116 |
| LS-11 minus rule of thumb (SE) | +0.0075 (0.0016) | +0.0339 (0.0017) | +0.0641 (0.0014) |
| LS-11 minus learned one-question rule (SE) | +0.0136 (0.0029) | +0.0160 (0.0028) | +0.0208 (0.0048) |
| LS-11 minus CV-chosen learner (SE) | +0.0062 (0.0015) | +0.0049 (0.0020) | +0.0020 (0.0018) |
| LS-11 minus `q_shared_Y` (SE) | -0.0011 (0.0012) | -0.0010 (0.0013) | -0.0046 (0.0009) |
| Cohorts where LS-11 beat the rule of thumb | 18 of 20 | 20 of 20 | 20 of 20 |
| Advanced disease, LS-11 minus rule of thumb | +2.1 points | +0.7 points | -1.4 points |
| Function, LS-11 minus rule of thumb | +1.6 points | +3.4 points | +4.2 points |

**Why it stopped.** The rule was to stop if any pilot mean was zero or negative. Averaged over the three worlds, LS-11 was 0.0022 below `q_shared_Y`. It was above the other ten learners, narrowly above `q_forest` (+0.0019) and `q_pooled_Y` (+0.0025).

**What this shows, as a development finding**

1. *The combination is a safe choice, not the best one.* `q_shared_Y` was the best learner in A and C and `q_forest` in B. Nobody knows that in advance. Cross-validation picked `q_shared_Y` in 3, 7 and 11 of 20 cohorts. LS-11 beat the cross-validated pick on average in all three worlds, though not clearly in C.
2. *A likely reason `q_shared_Y` wins.* It assumes treatment works the same way at every visit, and these worlds are built that way. This was not tested.
3. *Higher benefit is not uniformly better care.* In A and B, LS-11 gained mainly by preserving function while more patients reached advanced disease. In A the rise was 2.1 points. Only in C did both improve.
4. *Much of the room is still unused.* LS-11 stayed 0.011 to 0.021 below the best one-question rule.
5. *In S1, learning still loses to the rule of thumb:* -0.0067 (SE 0.0013), below it in all 20 cohorts.

## What may and may not be said

- May: "In a development pilot of three simulated worlds with late disease reports, the combination scored higher than the rule of thumb and than a simple rule learned from the same records."
- May not: that it beats the best simple rule, beats every single learner, reduces advanced disease, or was confirmed.

## Limits

One family of 96 fictional worlds. Three worlds and 20 cohorts each in the pilot. Treatment probabilities were known, one outcome was measured per patient, and patients took what was ordered. The abstention gate was left out on purpose. The learned one-question rule was chosen by contrast loss, so a better way of learning simple rules could narrow LS-11's lead over it.

## Decision needed before any confirmation

The professor's question, "does the ensemble beat individual learners?", has two readings that give different answers here:

- **Beat the learner one would have picked from the data.** LS-11 looks better, and a fresh confirmation would be reasonable.
- **Beat every learner, including the best in hindsight.** LS-11 does not in these worlds, and a larger study would not be expected to change that.

## Reproduce

```bash
export PYTHONPATH=src:breast_patient_agent
python3 -m unittest breast_patient_agent/tests/test_world_screen.py breast_patient_agent/tests/test_world_learners.py
python3 -m worldscreen.screen          # about 5 minutes
python3 -m worldscreen.study pilot     # 80 fits, resumes from artifacts/world-screen-v1
python3 -m worldscreen.study freeze    # stops, as reported above
```
