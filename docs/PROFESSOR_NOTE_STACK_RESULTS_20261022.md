# TreatmentRx: note to the professor on the learned-weight ensemble study

**Unsent draft, written 2026-10-22 for the user to review and send.** No
recipient or sending account was selected. Sources:
[headroom results](TERMINAL_HEADROOM_RESULTS_20261022.md),
[tie-break amendment](TERMINAL_HEADROOM_AMENDMENT_20261022.md),
[learned-weight protocol](TERMINAL_STACK_LEARNING_PROTOCOL_20261022.md) and
`artifacts/terminal-stack-learning-v1/summary.json`.

---

Subject: Learned-weight ensemble results, and a question about the gate

Dear Professor [Last Name],

Following your direction (a simple world, a continuous benefit at 24 months,
N = 1,000, and one treatment from a weighted combination of learners judged
against every individual learner), here is where the work stands.

**What we ran.** Two prespecified simulation studies in eight fictional worlds,
each with decisions at months 0, 6, 12 and 18, no death or censoring, and known
randomization.

- A headroom screen (160 datasets) chose the weights using the simulator's
  truth. Voting on the learners' chosen actions had almost no room to beat the
  best single learner. Stacking eleven learners' estimated treatment effects did,
  by 0.022-0.060 in four of eight worlds. That explains why our earlier
  ensembles never beat the best learner.
- A learned-weight study (1,680 datasets, 210 per world) then learned the
  stacking weights from the 1,000 observed patients by repeated
  cross-validation. (A dated amendment, written after the screen, set stacking as
  the family to test.)

**The gate, as prespecified: failed, 4 of 8.** The comparator in each world was
the single learner with the best mean value there, picked after the run.

- Where combining has room, stacking was superior in all four worlds:
  +0.029 complementary, +0.018 region specialists, +0.004 stage specialists,
  +0.004 nonlinear, all significant after Holm adjustment.
- Where it has none, stacking fell 0.009-0.016 short, missing the 0.01
  non-inferiority margin in all four worlds. The protocol required all eight.

**Why those four worlds fail.** There the comparator is the learner known to be
best only in hindsight, and any method that chooses from the data pays for not
knowing it. Picking one learner by cross-validation loses just as much
(0.006-0.016), and stacking ties with it. The shortfall is the cost of not
knowing the true model, not a cost of stacking. I sized those tests assuming no
difference, which was my error in the design; the failed result stands.

**What the result does show.**

- For the first time, an ensemble with data-learned weights beat every
  individual learner in the worlds where combining can help.
- Across all eight worlds (descriptive), stacking's largest shortfall from each
  world's best learner is 0.016. The best single fixed learner overall falls
  short by up to 0.080, and every other learner by 0.12 or more.
- Against picking one learner by cross-validation (descriptive), stacking is
  ahead by 0.010-0.053 where combining has room and tied elsewhere.
- Caveats: weight learning kept only 12-39% of the screen's headroom; 12-28% of
  individual datasets lose more than 0.02 to the best learner; and two of the
  four gains are small (about 0.004).

**Three questions.**

1. Which meaning of "better than any individual algorithm" should the gate use:
   (a) in each world, against the learner known in hindsight to be best there,
   which we tested and which no data-driven method can pass where one model is
   right; (b) against any single algorithm fixed in advance, across all worlds;
   or (c) against picking one learner from the data by cross-validation? I would
   propose (c) as the gate, with (b) as a supporting summary.
2. Is a shortfall of about 0.01 acceptable where one model is exactly right, and
   is 0.01 a sensible margin on this benefit scale?
3. What next: confirm under the revised criterion in a fresh prespecified study
   (new seeds, with this study as development evidence for sizing), first reduce
   the noise in weight learning, or begin planning the move to real data?

All of this is fictional simulation and makes no clinical claim. The protocols,
results and amendment are in the project repository.

Best regards,
[Your name]
