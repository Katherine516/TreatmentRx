# Why the non-randomized test asks for 4,762 datasets

15 December 2026. Exploratory, on the 320 completed development datasets. The stopped study, its protocol and its 2,500 cap are unchanged. [Protocol](TERMINAL_CONFOUNDING_PROTOCOL_20261207.md) · [Numbers](results/terminal_confounding_diagnosis.json)

**In short:** the size comes from a fragile comparator, not from the ensemble. Cross-validation sometimes picks a very poor single learner because one patient receives an enormous weight. Do not raise the cap. Re-plan the test with a steadier score, frozen in advance, on fresh datasets.

## What happens

1. Cross-validation scores a policy by weighting each patient by one over the product of four treatment probabilities, one per visit. Here those probabilities are estimated.
2. In nonlinear dataset 6, one patient's last probability was estimated at 0.051. The truth was 0.25. Their weight became about 2,300 instead of 237.
3. That single patient pulled the scores of all the good learners below zero. Cross-validation chose `q_pooled_Y`, with a true value of 0.456. The best learner was worth 1.467 and LS-11 scored 1.432.
4. This one dataset raises the spread in the nonlinear world from 0.030 to 0.153. The sizing rule then asks for 3,112 datasets in that world alone.

LS-11 is not exposed in the same way, because its loss uses one visit's probability at a time.

## Re-scoring all 320 datasets

Every dataset was refitted. The refit reproduced every recorded choice and score, and the 4,762. Only the score that picks the single learner was then changed.

| Score used to pick the learner | Datasets the plan would need | Average value lost against the best learner | Picks more than 0.2 below the best | LS-11's average lead over the pick |
| --- | ---: | ---: | ---: | ---: |
| As recorded (probabilities kept within 0.05 to 0.95) | 4,762 | 0.0253 | 5 | 0.030 |
| Kept within 0.10 to 0.90 | 1,765 | 0.0221 | 4 | 0.027 |
| Self-normalized weights | 1,328 | 0.0200 | 3 | 0.025 |
| True probabilities (never known in practice) | 883 | 0.0183 | 1 | 0.023 |

"Self-normalized" divides each visit's weights by their average, so one patient cannot dominate. It has nothing to tune.

## What this does and does not show

- **The repair is partial.** It fixed the worst dataset, changed the pick in 33 of 320, improved 17 and worsened 15, and created one new poor pick (region specialists 26). Its average improvement is 0.0053 (SE 0.0035), and 0.0022 without nonlinear dataset 6.
- **It makes the test harder for LS-11, and fairer.** Part of LS-11's lead came from a comparator that was breaking down.
- **1,328 is not a valid study size.** These same datasets suggested the repair. They also cover LS-11 only. The other combination, Stack-11, uses the same fragile score and was not re-evaluated.
- `dr_forest` was still trained with the recorded probabilities in every row.

## Recommendation

Write a second version of the study that uses self-normalized scores for both the CV-chosen learner and Stack-11. Keep the gate, the planning rule and the 2,500 cap. Run 320 fresh development datasets, then size the test from those. The first version stays reported as stopped at planning.

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_confounding_diagnosis
```
