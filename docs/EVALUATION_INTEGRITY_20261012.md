# Evaluation-integrity implementation and execution order

## Scope

Research only. Serving models, clinical gates, confirmation block 203010081,
and the email hold are unchanged. Both dropout targets remain visible; no
clinical interpretation is selected by this work.

## Execution checkpoint

- All **1,311 tests in 73 modules pass**, with ordinary fixture execution
  (no in-memory test rewriting). `demo` and the six-layer `audit` also pass.
  Logs: `artifacts/implementation_20261012/test_summary.json` and sibling files.
- The completed 200-worker stage-zero run was audited without any refits;
  see `POLICY_REUSE_STAGE_ZERO_RESULTS_20261012.md`.
- The revised 120-worker deployment comparison was launched detached with
  eight processes from frozen checkpoint
  `0cad12df6e91323b25e902c8ed6ee7133cb3dc2b`, in a dedicated managed worktree.
  The checkpoint used a temporary Git index; the main branch and index were
  not changed. No non-feedback package source changed from the review baseline.
- This is a launch record, **not a result claim**. Read
  `artifacts/implementation_20261012/deployment_status.json` for current
  running/completed/failed state. The wrapper writes final status and the
  summary checksum on completion, or an exception record on failure.
  Full output: `artifacts/deployment_pipeline_v2_20261012/`.
- Do not rerun or retune this study while it is active. Do not archive its
  worktree until completion. Subsequent diagnosis depends on its saved results;
  confirmation and serving promotion remain on hold.

## Implemented in priority order

1. Numerical qualification now requires every scheduled method-level audit and
   every declared assessment reference. Missing, negative, non-finite, or
   over-budget calculations make qualification inconclusive. Raw statistical
   predictions remain visible but cannot constitute qualification on their own.
2. Shared ingestion precedes candidate and serving evaluation. A downstream
   serving failure cannot delete candidate features. Worker failures remain in
   the denominator; failed attempts are not retried into success.
3. Statistical recommendation potential and operational decisions are separate.
   All-pair estimator coverage uses the full six-arm family. An additional
   research-only adapter reuses `DecisionLayer.assess_contrasts` and
   `SafetyLayer.apply`, with the same care-goal and feasibility rules. It does
   not invent a candidate calibration result or borrow the legacy result.
   Without candidate-owned held-out calibration its actions stay REVIEW or
   BLOCKED; stage 0 has no serving contract and is unavailable operationally.
   No explanation is generated from this private gate-audit handoff.
4. Recommendation counts include their denominators, abstentions, and errors
   among recommendations. Zero recommendations mean the conditional error rate
   is unmeasured. No iid patient-level binomial interval is fabricated: profiles
   within a fitted dataset are dependent. Cluster-aware error-rate inference is
   still required before a recommendation-safety claim.
5. Raw bootstrap contrasts and prediction failures are retained. The existing
   manifest binds protocol, source, and Python runtime. Future/process failures
   in the deployment driver are also retained as failed worker records.

## Seed ledger

| Block | Use | Status |
| --- | --- | --- |
| 203010081 | Independent confirmation | Protected; not run |
| 205090091 | Completed stage-zero reuse v3 | Development; also reachable by historical smoke tests |
| 205110091 | Original deployment draft | Exposed through old smoke tests; retired/protected |
| 205130091 | Revised deployment v2 | Reserved prospectively for the frozen v2 screen |
| 11000001, 11100001, 11200001 | Reuse v1/v2/v3 tests | Repeatable fixture blocks only |
| 11300001 | Deployment tests | Repeatable fixture block only |
| 13012001 through 18012001, spaced by 1,000,000 | Prior review diagnostics | Development fixtures, never confirmation |

The review range above identifies the six explicitly used review block starts,
not permission to reuse every integer between them. Prospective blocks reserve
20,000 seeds. The revised deployment protocol rejects the retired block and
enforces a separate fixture namespace (10M-20M). Its tests declare fixture
purpose explicitly and cannot accidentally request the default study block.
Other completed historical studies remain historical; this ledger does not
retroactively certify their independence.

## Execution order and remaining decisions

1. Validate implementation and serving regression tests.
2. Re-summarise the existing completed stage-zero store, check fingerprints,
   completeness, numerical budgets, and all prespecified criteria. Do not rerun
   200 fits merely because a tracked results document was missing.
3. Freeze the revised deployment screen and run on its reserved block. Record
   any failing numerical budget as inconclusive; do not tune paths or reference
   draws after looking at coverage and call the result prospective.
4. Investigate only the residual failures. Calibration, a stage-zero adapter,
   and matched complete-system continuation/fallback evaluation remain separate
   tasks; estimator coverage cannot establish those properties.
5. Before confirmation, resolve dropout semantics, the paper's target, frozen
   policy versus policy-learning uncertainty, and acceptable coverage and
   abstention. No thresholds are selected here and no email is sent.

The comparison does not isolate a pure algorithm effect: the candidate fits
N=800 while serving retains its training/selection split. Their intermediate
references follow their respective frozen policies, and the optimal-reference
comparison is descriptive, not a shared-policy causal superiority claim.
