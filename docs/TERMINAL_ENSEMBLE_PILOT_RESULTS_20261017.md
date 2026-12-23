# Terminal-outcome ensemble: completed pilot

## Main finding

The implementation completes its numerical and execution checks, but the pilot
does **not** establish that learned voting improves on selecting one learner.
It avoids the poor equal-weight combinations in two worlds; that is not evidence
of a benefit beyond the strongest individual learner.

## Design and provenance

- 120 independent training datasets: 20 in each of six prespecified worlds.
- N=1,000 training patients, five patient-level folds, four treatment decisions.
- 4,000 independent intervention-rollout patients per fitted dataset, paired
  across methods using common exogenous draws. These are not extra training data.
- Seven candidate Q learners, 103 global voting-weight candidates, known uniform
  sequential treatment assignment, and terminal B24 as the sole endpoint.
- Frozen commit `947030d51c2ce1719f587d7bf49972cef44c230c`.
- All 120 workers complete; zero failed fits. All reference and oracle-dominance
  numerical checks pass. The stored checksums and summary were independently
  verified and re-summarized without rerunning fits.
- Source fingerprint: `14edf7dafa37c208404881d32a20dab4578dfb3768870318710a7dea9a6d00b7`.
- Summary file SHA-256: `2017efc183179e7f3ad05c3e0e2b89cc3bc4e89a6a144d9f9808663de9bea8c6`.
- Records: `artifacts/terminal_pilot_20261017/`; this is development, not final
  confirmation, disease validation or clinical evidence.

## Paired terminal-value differences

Positive differences favor learned voting. Parentheses contain the Monte Carlo
standard error across independently fitted datasets, not patient-level confidence
intervals. No multiplicity-adjusted superiority claim is made.

| World | Ensemble value | Versus selected single (MCSE) | Versus equal vote (MCSE) |
| --- | ---: | ---: | ---: |
| Shared effects | 1.00986 | +0.00117 (0.00125) | -0.01073 (0.00528) |
| Stage-varying effects | 1.27231 | -0.00173 (0.00265) | -0.00811 (0.00254) |
| Nonlinear effects | 1.45437 | 0.00000 (0.00000) | +0.93430 (0.00884) |
| Complementary effects | 0.69186 | -0.00584 (0.00605) | +0.50665 (0.02251) |
| Delayed consequences | 0.69871 | +0.00134 (0.00134) | -0.00581 (0.00394) |
| Near ties | 0.01083 | -0.00059 (0.00117) | -0.00372 (0.00186) |

The zero in the nonlinear world is a measured paired equality on all 20 fitted
datasets, not a claim of universal equivalence. Individual-learner comparisons,
oracle regrets, worst-dataset losses, weights, and support are in the full JSON.
Do not pool worlds into an unstated clinical population.

For additional context, the mean ensemble value minus the highest-mean individual
learner within each world is -0.01139 (shared), -0.01013 (stage-varying), 0.00000
(nonlinear), -0.00584 (complementary), -0.00581 (delayed) and -0.00929 (near ties).
That highest-mean learner is chosen retrospectively from the pilot; it is a
descriptive benchmark, not an implementable prospective selector or unbiased
selected-comparator inference.

## Interpretation

1. Outcome/horizon alignment, backward continuation, patient-disjoint fitting,
   and independent complete-policy evaluation now work in one executable profile.
2. Equal voting can combine good and badly misspecified learners and lose large
   amounts of value. Learned weights can avoid this failure.
3. The global weighted vote has not demonstrated an advantage over OOF selection
   of one learner. A larger candidate library or apparent OOF improvement alone
   would not establish that advantage.
4. Weight vectors need not identify unique policies, and global weights are not
   probabilities of benefit, causal importance, or patient-specific reliability.
5. These are restricted finite-state/affine-biomarker worlds. Their exact reference
   is a strength for correctness, not evidence of clinical realism.

The mean apparent OOF gain over the best single-learner OOF score was 0.01044
(shared), 0.02011 (stage-varying), 0 (nonlinear), 0.00553 (complementary), 0.00130
(delayed), and 0.03692 (near ties). These are optimized training criteria, not
performance estimates. Their failure to carry over to independent evaluation
motivates investigation of meta-learning variance/optimism; this comparison alone
does not isolate selection optimism from the effect of refitting on all patients.

## Ordered next execution

The prospective sizing rule requests 40 new datasets per world, 240 total, for
the independent evaluation. The minimum of 40 is binding in all six worlds;
the 0.02 paired-MCSE planning target is not a superiority power calculation.
The preview plan is saved in
`artifacts/terminal_implementation_20261017/confirmation_sizing_preview.json`.

The source-matched regression checks have passed, and the one-shot coordinator
has started this unchanged frozen method on the 240 independent datasets.
It verifies worker checksums and
recomputes the summary, retains failures, reports achieved precision, and does
not add datasets after inspecting independent results. Current execution status:
`artifacts/terminal_implementation_20261017/pipeline_status.json`.

After that independent comparison, the next development question is whether
regularized weighting or backward stage-specific weights improve on the selected
single learner. That requires a new development protocol and fresh evaluation;
these pilot results must not be repackaged as confirmation of a tuned revision.
Individual inference, dWOLS extension, observational assignment, dropout and
oncology remain separate later work. No real-data or clinical gate is opened.
