# Does the agent know when to stay silent? Study D: results

Run finished 2026-12-08 at 23:30, from frozen commit 9397b1f.
[Protocol](BREAST_PATIENT_AGENT_ABSTENTION_PROTOCOL_20261208.md); wording rules fixed
before the run: [reading](BREAST_PATIENT_AGENT_ABSTENTION_READING_20261208.md).
Source: `artifacts/agent-loop-abstention-v1/summary.json`, SHA-256
`b4bd26aeedda16b25487bca0f49de41cf765732c34f38ca260f6ba7abff3b7d1` (its `sha256`
field, `e502f3bf…f8ae`, is the frozen source identity, not the file's hash). World S1;
every value is exact and fictional. Nothing here is a clinical claim.

**Integrity passed.** 1,160 of 1,160 cohorts completed (1,000 with the present usual
care, 160 with good or poor usual care); none failed. Tests 1, 2 and 4 were
recomputed from the records with separate code and agree.

## Tests, in fixed order

| Test | Result | Verdict |
| --- | --- | --- |
| 1. Fewer cohorts below usual care under A than F (N 300 and 500) | 20 vs 267 of 800; discordant 3 vs 250; p = 1.9e-70 | Passed |
| 2. Fewer cohorts below usual care under A than R | 20 vs 187 of 800; discordant 2 vs 169; p = 4.9e-48 | Passed |
| 3. Bootstrap harms a smaller share than the sandwich | 0.55% vs 0.53%; p = 0.55 (reverse 0.45) | Failed, no clear difference |
| 4. F gains more than A at N = 4,000 | +0.0113 (SE 0.0003) | Not tested (testing stopped at 3); descriptive |

## Arms by training size

| N | Cohorts | Below usual care A / F / R | Share materially harmed A / F / R | Gain over usual care A / F / R |
| ---: | ---: | --- | --- | --- |
| 300 | 400 | 19 / 180 / 117 | 0.88% / 30.8% / 1.01% | +0.0026 / -0.0010 / +0.0005 |
| 500 | 400 | 1 / 87 / 70 | 0.21% / 16.9% / 0.77% | +0.0052 / +0.0115 / +0.0022 |
| 1,000 | 100 | 0 / 1 / 1 | 0.05% / 3.2% / 0.13% | +0.0091 / +0.0257 / +0.0064 |
| 4,000 | 100 | 0 / 0 / 0 | 0% / 0.02% / 0.00% | +0.0217 / +0.0330 / +0.0190 |

Usual care 0.5990; best same-information policy 0.6394; "intensify iff active" 0.6366.

## Reading, under the rules fixed before the run

N = 300 and 500 pooled equally; differences paired by cohort.

- **Rule 1 met.** Share harmed: A 0.55%, F 23.9% (difference -0.233, SE 0.009). The
  paper may say that **staying silent prevents most of the harm**.
- **Rule 2 met, narrowly.** A harms a smaller share than R: -0.0035 (SE 0.0016),
  2.2 SE. Not separated at N = 300 alone (-0.0013, SE 0.0023). The paper says random
  silence prevents almost as much harm.
- **Rule 3 met.** Gain A minus R: +0.0026 (SE 0.0001). **Choosing when to stay
  silent keeps more of the benefit.**
- **Rule 4.** F has the highest mean gain from N = 500 up, so silence is a trade-off.

The sentence planned in the protocol, "the agent's choice of moment does the work",
is not used.

## Predictions

- **D1** partly: tests 1 and 2 passed; test 4 was not reached, though F exceeded A.
- **D2** held: R fell below usual care in 187 cohorts, 181 of them also below under F.
- **D3** failed in direction: the bootstrap harmed slightly more than the sandwich.
- **D4** held: against good usual care, A's gain at N = 500 was 0.0023, 0.44 of its
  gain against the present rule.

## Descriptive

- **Other intervals** (N 300 and 500 pooled): HC3 sandwich harmed 0.37%,
  percentile bootstrap 0.46% (variant, same draws). None was tested.
- **Threshold and acceptance** (first 100 cohorts per size, no refit): at N = 300, the
  0.02 threshold kept every cohort at or above usual care at all four acceptance rates;
  thresholds 0, 0.01 and 0.04 let 1 or 2 fall below. Harm rose with acceptance.
- **Removed questions** (N = 300): without "can it judge?" harm 1.02%; without the
  threshold 1.63%, against 0.88%.
- **Who:** under A, every trait group gained on average at N = 300 and 500. Under F
  at N = 300, low sensitivity, low susceptibility and fast recovery lost on average.
- **Good usual care** (N = 500, 40 cohorts): A below usual care in 5, harmed 3.1%
  (worst cohort 56%); F 31 and 43%; R 30 and 7.7%.
- **Poor usual care:** every arm helped; at N = 500, F +0.079, A +0.018.

## Not established

One fictional world, four simple learners, one acceptance model and three usual-care
rules. Nothing about real clinicians, clinically meaningful benefit, or the
eleven-learner agent. A simple rule beats every system in S1.
