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
  truth. Voting among the original seven learners had limited headroom, but
  Vote-11 qualified in three worlds. Stacking eleven learners' estimated
  treatment contrasts had headroom of 0.022-0.060 in four of eight worlds.
  This helps explain the limitations of the earlier, narrower ensembles.
- A learned-weight study (1,680 datasets, 210 per world) then learned the
  stacking weights from the 1,000 observed patients by repeated
  cross-validation. (A dated amendment, written after the screen, set stacking as
  the family to test.)

**The gate, as prespecified: failed, 4 of 8.** The comparator in each world was
the single learner with the best mean value there, picked after the run.

- Where combining has room, stacking was superior in all four worlds:
  +0.029 complementary, +0.018 region specialists, +0.004 stage specialists,
  +0.004 nonlinear, all significant after Holm adjustment.
- Where it has none, stacking fell 0.009-0.016 short and did not establish
  non-inferiority in any of the four worlds. Near ties had a mean within the
  0.01 margin but did not pass the test. The protocol required all eight.

**What remains to diagnose.** The comparator is selected in hindsight, and
CV-selected-single also loses value against it. That does not establish that
the entire shortfall is unavoidable selection cost: Stack-11 loses an additional
0.0045 against selected-single in the delayed world. Nor do small differences
establish equivalence. The recorded CV-score-minus-full-refit value mixes score
error and refitting changes; a fresh matched-fold-policy diagnostic separates
them. The original failed result stands.

**What the result does show.**

- The prespecified tests against the largest observed learner mean passed in
  four worlds. A formal claim against every learner needs review of the
  comparator selection and paired-test strategy.
- Across all eight worlds (descriptive), stacking's largest shortfall from each
  world's best learner is 0.016. The best single fixed learner overall falls
  short by up to 0.080, and every other learner by 0.12 or more.
- Against picking one learner by cross-validation (descriptive), stacking is
  ahead by 0.010-0.053 where combining has room; other differences range from
  -0.0045 to +0.0021. Equivalence was not tested.
- Caveats: weight learning kept only 12-39% of the screen's headroom; 12-28% of
  individual datasets lose more than 0.02 to the best learner; and two of the
  four gains are small (about 0.004).

**Three questions.**

1. Which meaning of "better than any individual algorithm" should the gate use:
   (a) in each world, against its best fixed learner, with a valid prespecified
   comparator/testing strategy; (b) against any single algorithm fixed in advance, across all worlds;
   or (c) against picking one learner from the data by cross-validation? I would
   propose (c) as the gate, with (b) as a supporting summary.
2. Is a shortfall of about 0.01 acceptable where one model is exactly right, and
   is 0.01 a sensible margin on this benefit scale?
3. What next: confirm under the revised criterion in a fresh prespecified study
   (new seeds, with this study as development evidence for sizing), first reduce
   the noise in weight learning, or begin planning the move to real data?

All of this is fictional simulation and makes no clinical claim. The protocols,
results and amendment are in the project repository.

Two records also exceeded the original three-MCSE stochastic reference check.
All direct/vectorized checks passed, but the numerical flags remain recorded and
need a documented disposition. This draft was clarified on 2026-10-23; it has
not been sent and no completed evaluation was changed.

Best regards,
[Your name]
