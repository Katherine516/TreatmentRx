# Original terminal ensemble: independent evaluation

Completed and independently verified on 2026-10-17. Research only.
This is the original v1 method, not the subsequent ensemble revision.

## Design and verification

- 240 independently generated training datasets: 40 per prespecified world.
- N=1,000 training patients, five patient-level folds, four decisions, B24 target.
- 4,000 separate evaluation patients per fit, paired exogenous draws across methods.
- Zero failed fits; all numerical reference/oracle-dominance checks pass.
- Maximum prespecified paired MCSE: 0.01578284, below the planning target 0.02.
- All 242 checksum entries verified; re-summarization matches the saved summary.
- Original frozen source and numerical environment match the manifest. The
  ongoing run was not modified while the revision was developed.

The precision criterion is not a superiority test or a clinical authorization.

## Results

Differences are ensemble minus comparator in synthetic terminal-benefit units.
Parentheses contain across-dataset Monte Carlo standard errors, not individual
confidence intervals. They include finite rollout noise.

| World | Ensemble value | Versus selected single | Versus equal vote |
| --- | ---: | ---: | ---: |
| Shared effects | 1.0007 | -0.00147 (0.00254) | -0.00889 (0.00260) |
| Stage-varying effects | 1.2570 | -0.00009 (0.00192) | -0.00807 (0.00137) |
| Nonlinear effects | 1.4689 | 0.00000 (0.00000) | +0.93933 (0.00852) |
| Complementary effects | 0.6895 | -0.00862 (0.00499) | +0.48578 (0.01381) |
| Delayed effects | 0.6961 | -0.00025 (0.00102) | -0.00543 (0.00274) |
| Near ties | 0.0107 | +0.00133 (0.00098) | -0.00153 (0.00105) |

The method strongly improves over indiscriminate equal voting in the two complex
effect scenarios, but does not establish consistent superiority over selecting
one learner by OOF value. Nonlinear-world differences against selected single
are identically zero in all 40 datasets. In the complementary world, the four
nonzero differences are all negative; the other 36 are zero. Do not average the
six worlds into a clinical population effect: their prevalence is unspecified.

## Interpretation and next work

This result supports excluding poor learners, not a claim that combining their
decisions improves on a good selected learner. It motivates separately measuring
the best available voting policy and the error in learning its weights, followed
by regularization and richer, carefully validated policy families. The revision
protocol and its fresh seed namespaces are in
`TERMINAL_ENSEMBLE_REVISION_PROTOCOL_20261017.md`. The present result cannot serve
as independent validation of methods subsequently motivated by it.

No serving changes, clinical release, real-data validation or paper-level
superiority claim follows. A real cohort and scientific/clinical feasibility
review are still absent.

## Provenance

- Frozen source: `14edf7dafa37c208404881d32a20dab4578dfb3768870318710a7dea9a6d00b7`
- Store: `artifacts/terminal_confirmation_20261017`
- Manifest SHA-256: `4d0017b8d2c8872dc9962850c7d9d658ede91e1715e8cc725d6761ba2b9620f5`
- Summary file SHA-256: `23a8bf8e5dbb0a718af87d5890f2024a8ef4f2fd870bb8042148ef8aa10c7cfb`
- Checksum inventory SHA-256: `05764289c51f39684a1eb5bba571006642a5601f4257b623788c4f7e78ca55ab`

Verification used the original frozen worktree and `verify_study`, not a refit or
a newly tuned estimator. All original artifacts remain intact.
