# How the two-part ensemble result will be reported in the paper

Written 2026-12-08 at 08:43, with 499 of 1,295 datasets complete, no
`summary.json`, and no record opened by the session that wrote this. It adds
nothing to the frozen [protocol](TERMINAL_LOSS_STACK_PROTOCOL_20261116.md): the
gate, tests and integrity rules are unchanged. It fixes only what the paper may
say about each outcome.

**Approval.** The project owner chose "system first" as the paper's main claim on
2026-12-08, after seeing this table. Later the same day,
before any result existed, they asked for these rules to be committed.

| Outcome | What the paper says |
| --- | --- |
| Both methods pass | The combination beats each fixed learner on average over the eight worlds, and beats the CV-chosen learner under the revised criterion |
| Only Stack-11 passes | The same claim, for Stack-11 only. The loss-fitted weights did not pass |
| Stack-11 fails | The revised criterion failed. LS-11 is descriptive |
| Integrity fails | Inconclusive; no claim either way |

Rules that hold whatever the outcome:

1. The first study's failure (4 of 8 hypotheses) stays in the abstract. The
   revised criterion is easier and was written after that result.
2. A Stack-11 pass is described as a replication. From the first study's means
   and SDs, its chance of passing Part 2 was about 0.997 before this run.
3. "Smoother weights fix the noisy score" may be claimed only if LS-11 beats
   Stack-11 directly: an eight-world mean difference more than two standard
   errors above zero. Passing the gate does not show it.
4. Equal weights are reported beside both methods. They are not in the gate. In
   the first study, learned weights beat them by 0.011 (SE 0.0007) on average and
   lost to them in three worlds.

**Which weights Study E would carry into the loop:** LS-11 if it passes and meets
rule 3; otherwise Stack-11. Equal weights are always included.
