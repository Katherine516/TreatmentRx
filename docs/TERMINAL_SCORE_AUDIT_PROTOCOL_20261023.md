# Fixed-policy scoring audit and assessment precision

Date: 2026-10-23. Prospective development protocol, written before this run.
Version: `terminal-score-audit-v1`. No clinical claim, promotion or confirmation.

## Priority 1: qualify assessment precision

- Four scenarios: shared, delayed, complementary, stage_specialists; two fresh
  training cohorts per scenario, N=1000. This is an eight-cohort mechanism screen.
- Keep the eleven learners, original 854-vector Stack bank, two repeats of five
  patient folds, FQE basis/ridge, and original CV selection unchanged.
- New SHA-256 seed namespace, separate training, fitting, folding, weights,
  assessment-chunk and audit streams. No old evaluation is resumed or replaced.
- Retain the original selected Stack and selected single indices, all fold fits,
  full fits, and policy-specific FQE coefficients before evaluation. Freeze them
  to a compressed local checkpoint with a checksum. Never load external pickles.
- Assess a fixed panel: the eleven vertices, equal Stack, and CV-selected Stack.
  Selected single is one of the vertices. Use 32,000 independent common particles
  in sixteen independently seeded chunks of 2000, with the original stochastic
  transition tree. Chunking changes neither the target nor independence.
- F is the weighted mixture over complete fold policies, R the full-cohort
  policy value, and S the original CV score. Verify S-R=(S-F)-(R-F).
- For Stack-minus-selected-single, require paired assessment MCSE <=0.002 for
  F, R and R-F in every cohort. Report the original 3-MCSE oracle flag and use
  the prospectively declared 6-MCSE numerical screen. Verify direct versus
  vectorized evaluation on a chunk, and oracle expectation against exact truth.
- No adaptive particle addition, seed replacement, or threshold change. Failed
  precision leaves the joint diagnostic inconclusive, even if other patterns hold.

## Priority 2: audit scores with all policies and nuisances fixed

After every precision task finishes, score 8000 fresh randomized observed
trajectories per successful cohort. These patients are disjoint from every
training and CV patient and from assessment particles. No fitting, weight update,
candidate deletion or new policy selection enters the primary audit.

Fit FQE once per retained fold before freezing. First verify that its scores on
the original held-out patients reconstruct the original Stack bank scores to
1e-10. Audit the same 854 policies on independent patients, averaging the ten
fold-policy scores patient-wise. Repeated folds are not independent patients.
The full-refit policies are used only for the precision/refit comparison; the
audit deliberately targets the fold-policy mixture actually scored during CV.

For each fixed panel policy retain the baseline FQE plug-in and four cumulative
importance-weighted residual corrections. Their sum must equal sequential DR:

`DR = Vhat_0 + sum_t W_0:t (Vhat_(t+1) - Qhat_t(actual))`, with `Vhat_4=B24`.

Report original CV error, independent DR error, plug-in error, augmentation,
stage-specific means, and the full 5x5 covariance matrix of the paired
Stack-minus-single contributions. Compute audit SE across the 8000 independent
patients after fold averaging; reconstruct total variance including covariance.
Report conditional error relative to the independently assessed F, with combined
SE sqrt(audit_SE^2 + assessment_MCSE^2). These are diagnostics, not validated
post-selection confidence intervals or coverage measurements across fits.

Known randomization is 0.5 at every decision. With frozen policies/nuisances and
independent audit trajectories, sequential augmentation is unbiased even if FQE
is misspecified. Therefore a plug-in discrepancy is not automatically DR bias.
Residual corrections may repair it while increasing variance. Relevant primary
reference: [Jiang and Li, ICML 2016](https://proceedings.mlr.press/v48/jiang16.html).

### Secondary fixed-bank noise experiment

Partition the 8000 audit patients into eight disjoint blocks of 1000. For four
disjoint pairs (0,1), (2,3), (4,5), (6,7), use the first block to select a Stack
weight vector and a single learner from the already frozen bank; evaluate their
score difference on the second block. Repeat with a prespecified reduced bank
(eleven vertices plus equal weights). Save the selected indices, training-block
gain, independent test-block gain and their difference. This is a conditional
ranking-noise experiment, NOT a new deployable selector or an evaluation of
retraining the learning algorithm. Each second block is independent of the
selection in its own pair. Four pairs are too few to establish an optimal bank.

Save complete-path ESS per fold for the fixed panel, labeling it path support,
not DR effective sample size. Save all 854 patient-wise audit scores, original CV
scores, panel component arrays, independent assessment outcomes, raw hashes,
seed roles, selected indices and fit provenance. Audit large discrepancies rather
than suppressing them. No audit precision threshold is retroactively imposed;
report its attained SE and the sample size implied by a 0.002 planning target.

## Predictions and interpretation gates

Prespecified descriptive predictions (not hypothesis tests):

1. All eight cohorts meet the assessment MCSE budget at 32,000 particles.
2. Mean absolute relative-gain error of independent DR scores is smaller than
   original CV error in at least three of four scenarios.
3. Mean selection-block minus test-block gain is larger for the 854-vector bank
   than the twelve-vector bank in at least three scenarios.

Record predictions even when they fail. Missing or failed records, corrupted
checkpoints, numerical failures, or assessment precision failures prohibit a
qualified diagnostic. Eight cohorts do not establish calibrated inference,
superiority, clinical safety, or a population-wide mechanism.

## Execution and preservation

Archive package source, this protocol, environment and configuration before
launch in a new root; execute from that snapshot on Python 3.9 with the pinned
research extras and one BLAS thread per worker. Refuse an existing output root.
Checkpoint the two phases separately and never replace a failed cohort. Hash
every pre-existing artifact before and after, and check inventory outside the new
root. Use a maximum of four workers and chunk assessment to control memory.
Local frozen models enable a separately authorized evaluation-only study later;
they do not authorize extending this protocol after seeing its results.

No serving changes, oncology fitting, email, sharing confirmation, or retrospective
repair of completed evaluations is authorized by this diagnostic.
