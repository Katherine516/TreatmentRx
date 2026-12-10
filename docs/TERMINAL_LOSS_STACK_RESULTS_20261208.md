# Two-part ensemble gate: results

Date: 2026-12-08. Frozen commit `8f4881c`,
[protocol](TERMINAL_LOSS_STACK_PROTOCOL_20261116.md),
[reading rules](TERMINAL_LOSS_STACK_READING_20261208.md).
Source: `artifacts/terminal-loss-stack-v1/`, summary SHA-256
`414234c9ba5754d0611d7c1c38c50b454ee6fb27f04d5431e64e7a7b9b6674b0`.
All differences are synthetic B24 benefit units, not clinical effect sizes.

## Verdict

**Stack-11 passed. LS-11 was then tested and also passed.** Integrity passed.

The gate is easier than "best in every world" and was written after the first
study, which failed its own gate (4 of 8 hypotheses). That failure stands. From
the first study's means and SDs, Stack-11's chance of passing Part 2 was about
0.997, so its pass is a replication.

## Integrity

- 1,295 of 1,295 datasets completed; no dataset or learner failures.
- Every direct-versus-vectorized check agrees.
- Two reference checks exceed 3 MCSE (10 allowed) and none exceeds 5:
  `nonlinear/82` (-3.06) and `complementary/35` (+3.16).
- The run was paused from about 10:15 on 2026-12-07 to 07:37 on 2026-12-08 and
  then continued in the same process. Recorded run times include the pause.
- Both parts were recomputed from the 1,295 records with separate code. The
  Part 1 means, the Part 2 p-values and both verdicts match the summary.

## Part 1: against each fixed learner, averaged over eight worlds

All 11 tests reject for both methods. The closest learner is `q_boost`: Stack-11
gains 0.0257 (SE 0.0008) over it and LS-11 gains 0.0350 (SE 0.0005).

## Part 2: against the learner chosen by cross-validation

Mean difference (MCSE). All 16 tests reject; the largest p-value is 0.0003
(Stack-11, stage-varying).

| World | Datasets | Must show | Stack-11 | LS-11 |
| --- | ---: | --- | ---: | ---: |
| Nonlinear | 396 | > 0 | +0.0087 (0.0014) | +0.0218 (0.0012) |
| Complementary | 100 | > 0 | +0.0581 (0.0054) | +0.0563 (0.0043) |
| Stage specialists | 253 | > 0 | +0.0138 (0.0023) | +0.0264 (0.0022) |
| Region specialists | 100 | > 0 | +0.0459 (0.0046) | +0.0644 (0.0045) |
| Shared | 100 | > -0.01 | +0.0050 (0.0020) | +0.0123 (0.0023) |
| Delayed | 146 | > -0.01 | -0.0037 (0.0014) | +0.0073 (0.0010) |
| Near ties | 100 | > -0.01 | +0.0020 (0.0007) | +0.0016 (0.0009) |
| Stage-varying | 100 | > -0.01 | -0.0035 (0.0019) | +0.0114 (0.0017) |
| **Eight-world mean** | 1,295 | | **+0.0158 (0.0010)** | **+0.0252 (0.0009)** |

## Reading rule 3: does LS-11 beat Stack-11 directly?

**Yes.** The eight-world mean difference is +0.0094 (SE 0.0007), about 14 standard
errors above zero, so the paper may say that fitting weights to the smoother
contrast loss helps. LS-11 is ahead in six worlds. In complementary (-0.0018,
MCSE 0.0037) and near ties (-0.0004, MCSE 0.0006) the two are not separated.

By the reading rules, Study E would carry LS-11, with equal weights included.

## Other comparisons (descriptive)

Shortfall from the optimal policy, averaged equally over the eight worlds:

| Method | Shortfall (SE) |
| --- | ---: |
| CV-chosen learner | 0.0503 (0.0012) |
| Equal weights | 0.0468 (0.0011) |
| Vote-11 | 0.0350 (0.0010) |
| Stack-11 | 0.0345 (0.0010) |
| LS-11 | 0.0251 (0.0008) |
| NNLS-11 (no penalty) | 0.0249 (0.0008) |

- **Equal weights.** LS-11 beats them by 0.0217 (SE 0.0009) on average and in
  every world except near ties (-0.0003, MCSE 0.0003). Stack-11 beats them by
  0.0123 (SE 0.0010) on average but loses in three worlds: shared, stage
  specialists and stage-varying.
- **Simple voting.** Stack-11 is not separated from Vote-11 (+0.0005, SE 0.0008).
  LS-11 beats Vote-11 by 0.0099 (SE 0.0007).
- **The penalty adds nothing.** LS-11 minus NNLS-11 is -0.0002 (SE 0.0001). The
  gain comes from the contrast loss, not from shrinking toward equal weights.
- **The best learner in hindsight.** LS-11 is ahead in the four complementary
  worlds (+0.014 to +0.033) and slightly behind in the other four (-0.0001 to
  -0.0078). It is not the best method in every world.
- **Loss tail.** LS-11 falls more than 0.02 below the CV-chosen learner in 0.9%
  of datasets (worlds weighted equally), against 8.1% for Stack-11. Its highest
  rate in a world is 4% (shared), and no dataset loses more than 0.05.

## Predictions

| | Held? | Detail |
| --- | --- | --- |
| L1, smaller loss tail where there is no room | Yes | |
| L2, no worse than Stack-11 where there is no room | Yes | |
| L3, keeps half of Stack-11's gain where there is room | Yes | |
| L4, less often near a single learner in every world | **No** | More often in delayed (12% vs 9%) and stage-varying (9% vs 4%); tied in near ties |
| L5, penalty chosen in most datasets in every world, and it helps the tail | **No** | Chosen in only 36% (delayed) and 32% (stage-varying) |

## What this does not establish

- **Nothing clinical.** The worlds are simulated, with two treatments, no death,
  dropout or missing visits, and effect sizes we invented.
- **Nothing about non-randomized treatment.** Assignment here is randomized with
  known probabilities. `TERMINAL_CONFOUNDING_PROTOCOL_20261207.md` tests that next.
- **Nothing beyond these eight worlds, equally weighted.** Part 1 averages over
  them, and a different mix could change the average.
- **No interval accounts for learning the weights.** These are comparisons of
  policy value, not patient-level uncertainty.

## Added while updating the paper (descriptive, same records)

- **Loss-chosen single learner.** In the four no-harm worlds it beats the CV-chosen
  learner by 0.0083 (SE 0.0008) and matches LS-11 (LS-11 minus it: -0.0002, SE
  0.0003). In the four GO worlds LS-11 beats it by 0.0414 (SE 0.0015).
- **The original criterion, applied post hoc.** Judged by the first study's rule
  (each world's best learner, Holm-adjusted), Stack-11 would meet 2 of 8
  hypotheses here and LS-11 all 8, narrowly in near ties (adjusted p = 0.042). This
  was not planned and needs confirmation.
