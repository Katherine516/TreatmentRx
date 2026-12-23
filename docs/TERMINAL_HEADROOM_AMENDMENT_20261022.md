# Headroom screen: tie-break amendment

Date: 2026-10-22. Status: **post hoc amendment, written after the screen's
results were seen**. It changes only which family the next learned-weight study
targets. Every screen quantity, verdict, prediction and the GO/NO-GO rule are
unchanged. The frozen [protocol](TERMINAL_HEADROOM_PROTOCOL_20261021.md)
(SHA-256 `d568fc7a…4b66`, recorded by the run) and the stored results in
`artifacts/terminal-headroom-v1/` are not edited.

## The rule as written

The protocol's decision rule says:

> If several families qualify, the learned-weight study targets the qualifying
> global family with the largest minimum headroom across its GO worlds

## Why it picks Vote-7

The minimum is taken over each family's **own** GO worlds, and those sets have
different sizes. A family that qualifies in one world has that world's value as
its "minimum", so the rule rewards qualifying in fewer worlds.

| Global family | GO worlds | Minimum headroom over its own GO worlds | Minimum over the four worlds where any stack is GO |
| --- | ---: | ---: | ---: |
| Vote-7 | 1 (stage specialists) | **0.0835** | 0.0000 |
| Vote-11 | 3 | 0.0294 | 0.0080 |
| Stack-11 | 4 | 0.0216 | **0.0216** |
| Stack-7 | 4 | 0.0173 | 0.0173 |

The four worlds in the last column are nonlinear, complementary, stage
specialists and region specialists. Applied literally, the rule selects Vote-7,
the narrow GO that the protocol itself describes as signalling a niche method.
`summary.json` records `next_study_family: vote_7`, the rule as written; the code
that computed it is unchanged.

## Amended rule

Among qualifying global families, target the one that is GO in the most worlds;
break ties by the largest minimum headroom across those worlds.

Stack-11 and Stack-7 are both GO in four worlds; Stack-11's minimum is higher
(0.0216 against 0.0173), so **the learned-weight study targets Stack-11**.

The alternative repair, comparing every qualifying family on the same set of
worlds, also selects Stack-11 (last column above). Stack-11 is the protocol's
prespecified primary family and the single global weighting the professor's
design asks for. Stage-stack-11 is not targeted: it departs from one global
weighting, and the protocol already reserves that for a separately agreed
follow-up.

## What this does not change

- Headroom values, GO verdicts and the broad-GO count for every family.
- Prediction outcomes: P1, P3 and P6 failed and stay failed.
- The stored records, `summary.json`, the frozen source (`8689b14`) and the code.
  Anyone reading `summary.json` must apply this amendment by hand.
- The next study's own requirements: a new protocol, fresh seeds and sizing
  before any learned-weight outcome exists.

## Disclosure

This choice was made after seeing the results, so it could favor a family
because it looked good. Three things limit that risk: the amended choice is the
family the protocol named primary before any run, both reasonable repairs agree
on it, and the learned-weight study will be judged on its own prespecified
comparison with fresh seeds. Every report of the screen or the follow-up study
must cite this amendment.
