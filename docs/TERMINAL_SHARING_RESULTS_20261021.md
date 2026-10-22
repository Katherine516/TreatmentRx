# When does sharing a treatment effect across stages help? Development results

Date: 2026-10-21. Protocol: [TERMINAL_SHARING_PROTOCOL_20261021.md](TERMINAL_SHARING_PROTOCOL_20261021.md),
committed as `48889bd` before any outcome was generated. Research only:
synthetic benefit units, development evidence, no serving, clinical or
breast-cancer claim.

## Completion and integrity

- **320/320 datasets complete, zero failures**: kappa {0, .25, .5, 1} x
  omitted {0, .6} x N {300, 1000}, 20 per cell.
- Every value is exact finite-state recursion; MCSEs below are
  between-dataset only. All fitted models' choices on their own training rows
  matched their value tables (**0 mismatches** across 3,520 fitted models).
- Artifact root `artifacts/terminal-sharing-dev-v1/`; source identity
  `a5671449…67aa`; summary SHA-256 `0e6da317…7dcb`. Run time about 5 minutes
  with 8 workers.

## Predictions: 4 of 8 held

| | Prediction | Result |
| --- | --- | --- |
| P1 | No heterogeneity: least pooling no better than sharing | **Held** |
| P2 | kappa = 1, N = 1000: least pooling beats sharing | **Held** |
| P3 | An interior penalty is the best fixed choice somewhere at kappa .25/.5 | **Held** (lam 100, 30, 3, 1) |
| P4 | kappa = 1, N = 1000: CV closes at least half the gap to hindsight | **Held** (99%) |
| P5 | One-SE rule harms no more often than CV argmax wherever kappa <= .25 | **Failed** in 1 of 8 cells |
| P6 | The omitted modifier moves CV's contrast with sharing by < .02 | **Failed**: up to +.12 |
| P7 | Clear contrasts keep their sign in the shifted population | **Failed** in 1 cell, to about zero |
| P8 | The selected CV score overstates its fold policies in every cell | **Failed** in 3 of 16 cells |

## The phase diagram

Regret is the exact optimal value minus the policy's exact value (lower is
better). "CV - shared" is the paired mean contrast with sharing (positive
favors CV), with MCSE.

| kappa | omitted | N | Shared | Least pooled | Stage (backward) | CV argmax | CV one-SE | Hindsight lam | CV - shared |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 300 | **.007** | .028 | .028 | .014 | .007 | .006 | -.007 (.002) |
| 0 | 0 | 1000 | **.003** | .011 | .010 | .006 | .005 | .003 | -.003 (.001) |
| .25 | 0 | 300 | .020 | .036 | .035 | .025 | **.019** | .014 | -.004 (.003) |
| .25 | 0 | 1000 | .011 | **.007** | **.007** | .009 | .011 | .005 | +.003 (.001) |
| .5 | 0 | 300 | .075 | **.028** | **.028** | .041 | .062 | .024 | +.034 (.006) |
| .5 | 0 | 1000 | .064 | **.010** | **.010** | .015 | .036 | .008 | +.049 (.004) |
| 1 | 0 | 300 | .347 | **.027** | **.026** | .051 | .144 | .025 | +.296 (.008) |
| 1 | 0 | 1000 | .342 | **.007** | **.007** | .008 | .026 | .005 | +.334 (.003) |
| 0 | .6 | 300 | .170 | .170 | .170 | .166 | .162 | .149 | +.004 (.008) |
| 0 | .6 | 1000 | .167 | .165 | .166 | .162 | .164 | .154 | +.005 (.005) |
| .25 | .6 | 300 | .185 | .195 | .193 | .186 | .184 | .160 | -.001 (.008) |
| .25 | .6 | 1000 | .181 | .152 | .152 | .153 | .167 | .142 | +.028 (.006) |
| .5 | .6 | 300 | .266 | .195 | .193 | .216 | .245 | .181 | +.050 (.014) |
| .5 | .6 | 1000 | .258 | .163 | .163 | .162 | .188 | .153 | +.096 (.005) |
| 1 | .6 | 300 | .592 | .162 | .161 | .174 | .230 | .161 | +.418 (.016) |
| 1 | .6 | 1000 | .561 | .122 | .122 | .132 | .148 | .121 | +.429 (.010) |

### What the diagram says

1. **There is a crossover, and training size moves it.** With no heterogeneity,
   sharing has a quarter to a third of least pooling's regret. At kappa = .25
   the winner depends on N: sharing (or a heavily pooled lam) at N = 300,
   little pooling at N = 1000. From kappa = .5 up, little pooling wins at both
   sizes, and by kappa = 1 sharing's regret is 13-50 times larger. This is the
   bias-variance pattern the protocol predicted.
2. **Partial pooling is the best fixed choice near the crossover.** The best
   single lam per cell is interior at kappa = .25 (lam 30-100), at kappa = .5
   (lam 1-3), and at kappa = 0 with the omitted modifier (lam 10-300).
   Hindsight lam has the lowest regret in every cell, but it is not deployable.
3. **CV selection is mostly safe and mostly effective, but noisy.** CV closes
   58-99% of the sharing-to-hindsight gap wherever kappa >= .5. Where sharing
   is right (kappa <= .25), CV loses more than .02 to sharing in 15-20% of
   N = 300 datasets (worst -.036 without, -.088 with the omitted modifier) and
   almost never at N = 1000. Its chosen lam is spread over most of the grid in
   every cell, including kappa = 0.
4. **The one-SE rule trades in the expected direction.** It removes the losses
   at kappa <= .25 (0% loss beyond .02 in seven of eight such cells) but
   gives up gain under real heterogeneity: regret .144 versus .051 for CV at
   kappa = 1, N = 300. It loses more often than CV in one cell (kappa 0,
   omitted .6, N 1000: 10% versus 5%), which fails P5.
5. **The fitting-scheme confound is negligible here.** Backward stage-specific
   Q has the same regret as the least pooled joint fit in every cell (to .002).
   Sharing, not the fitting scheme, drives the differences.

### Robustness

- **A wrong disease model compounds the cost of sharing (P6 failed).** The
  omitted x*y modifier adds about .15 regret to every method; no dial member
  can represent it. It does not change the conclusion's direction, but when
  kappa > 0 it enlarges sharing's loss: at kappa = 1, shared regret rises .25
  versus .13 for least pooling. "Sharing helps under homogeneity" survives
  misspecification; "how much it costs under heterogeneity" does not.
- **New patients (P7 failed narrowly).** Frozen policies scored in the
  shifted population keep every large contrast's sign, and under the omitted
  modifier the advantage of less pooling grows (kappa = 1: +.42 to +.58 at
  N = 300). The one failure is kappa = .25, N = 1000: +.003 in training
  becomes -.0001 in the shifted population, a small effect that vanishes rather
  than reverses.

### Post-selection honesty (secondary)

The naive interval, the selected candidate's CV score plus or minus 1.96 SE,
held the fold-trained policies' exact value in 80-100% of datasets per cell.
The low cell (80%) is kappa = .25, N = 300, where mean optimism was +.17. The
average optimism is positive in 13 of 16 cells, so there is a winner's curse,
but it is not universal (P8 failed). The patient-level SE is wide because path
weights reach 16, which is why coverage looks adequate despite large optimism.
This is descriptive, not a calibrated interval.

## Relation to the earlier terminal screens

The earlier finding that stage-adaptive learning helps only in the
stage-specialist world is consistent with this diagram: most of those worlds
sit near kappa = 0 relative to the pooling question, where sharing is right and
adaptive methods pay variance. The new result is that the crossover is
measurable, moves with N, and that cross-validated partial pooling recovers
most of the available gain beyond it with a bounded, small-N-only loss tail
below it.

## What this does not establish

Twenty datasets per cell is development evidence. Prediction failures are
retained, not explained away. One heterogeneity shape, one omitted modifier
and one population shift were tested; other departure shapes, three actions,
observational assignment and dropout were not. No default, serving or clinical
change follows.

## Next steps

1. **Review the loss tolerance.** Decide whether a 15-20% chance of losing more
   than .02 at N = 300 when sharing is right is acceptable for the paper's
   claim. That choice decides between CV argmax and the one-SE rule as the
   primary. It is a scientific decision, not a tuning step.
2. **Probe the failed P6 mechanism** with a stage-varying omitted modifier and
   a second departure shape, on fresh seeds, before generalizing.
3. **Freeze one selector and size a confirmation** from these paired SDs (the
   largest is about .07 at kappa = 1, omitted .6, N = 300), with a fresh seed
   namespace and a frozen source hash.

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_sharing --output-dir artifacts/terminal-sharing-dev-v1 --jobs 8 --resume
# recomputes summary.json from saved records; refuses if source or protocol changed,
# so run it from a worktree at 48889bd (later commits change the source identity)
```
