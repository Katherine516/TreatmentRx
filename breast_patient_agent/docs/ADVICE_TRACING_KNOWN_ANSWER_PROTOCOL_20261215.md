# Does advice tracing find the right answer? Known-answer test

Written 15 December 2026, before any planted agent was valued. Simulation only. Every number is fictional and no clinical workflow changes.

## Why

Advice tracing says where an agent's benefit comes from: speaking at all, choosing when to speak, or choosing what to say. So far it has been used on one agent (Study E1), whose true strengths nobody knows. A method needs a test where the answer is known. Here we build agents with planted strengths and weaknesses and check that tracing reports them.

## The method

Care has four visits. At each visit with two possible treatments an agent may offer advice. The simulated clinician follows an offer with probability 0.90 and otherwise gives usual care. For an agent with offer rule G and action rule L, and a declared reference action rule S, value four systems and usual care U exactly:

| | Agent's action L | Reference action S |
| --- | --- | --- |
| Agent's timing G | GL (the agent) | GS |
| Random timing R | RL | RS |

R offers advice at random, at the rate the agent itself reaches at that visit: expected offers divided by expected two-option visits under GL. Each system follows its own later histories.

**Two skill effects**, judged on the agent's own terms:

- **Timing skill** = GL - RL. Does the agent pick moments when *its* advice helps more than average?
- **Action skill** = GL - GS. At the moments it picks, is its action better than the reference?

**An account that adds up.** GL - U = speaking + timing share + action share, where

- speaking = RS - U, the reference action at random moments and the agent's rate;
- timing share = average of (GL - RL) and (GS - RS);
- action share = average of (GL - GS) and (RL - RS).

The two skill effects share GL and must never be added. The shares may be. Their disagreement, the interaction GL - GS - RL + RS, is always reported.

## Worlds

1. **S1**, the paper's main patient world.
2. **Three late-report worlds** chosen by the world screen's own second-round rule (smallest, median and largest gain of the best policy over "intensify if active"). They were picked by that rule for another study, not for this one. Unlike S1, they leave at least 0.02 of room for better actions.

The reference action S is "intensify if reported disease is active" in every world.

## Planted agents

Let D be the exact expected gain from intensifying at a history when usual care follows. The evaluator knows D. No real agent could.

- **Action:** *reference* (S); *good* (intensify exactly when D > 0); *bad* (the opposite of good).
- **Timing:** *blind* (offer with probability 0.25 at every two-option visit); *good* (offer at the 25% of two-option histories, per visit and weighted by how often usual care reaches them, where the agent's own action gains most over usual care); *bad* (the 25% where it gains least).

All nine combinations, in four worlds: 36 agents.

D looks one visit ahead and assumes usual care afterwards, while the agents act at all four visits and change later histories. The planted skill therefore does not guarantee the sign of any contrast in advance. That is what makes the sign checks a test.

## What must hold

| | Check | Where |
| --- | --- | --- |
| K1 | Blind timing gives timing skill 0, and the reference action gives action skill 0, to 1e-10 | All worlds |
| K2 | The account adds up to GL - U, to 1e-10 | All agents |
| K3 | Good timing gives timing skill > 0 and bad timing < 0, with each of the three actions | All worlds (24 signs) |
| K4 | Good action gives action skill > 0 and bad action < 0, with each of the three timings | All worlds (24 signs) |
| K5 | Mixing skill in at 0, 25, 50, 75 and 100% gives a timing skill (reference action) and an action skill (blind timing) that never fall | All worlds |
| K6 | Two agents with the **same** gain over usual care are told apart: one has timing skill only, the other action skill only, each at least 0.001 | Late-report worlds |
| K7 | An older, separate recursive evaluator gives the same five values for two agents, to 1e-9 | S1 |

For K6 the first agent is good timing with the reference action. The second is blind timing with the good action, its offer rate set by bisection so that both gain the same over usual care.

The method passes only if all seven hold. A failure is reported as a failure, with the agent and world named.

## Predictions, not part of the pass

- **In S1 the good action's skill stays below 0.001 with blind timing.** S1 leaves little room for better actions. If so, Study E1's inconclusive action result says little about whether the agent can choose actions, and the paper must say so.
- Good timing of a bad action gives a positive timing skill and a negative action skill. The skill effects are relative to the agent's own action, so this is correct and not a contradiction.

## Then: the account for the real agent

The same account is computed from the 100 stored Study E1 records, without refitting: mean and 95% paired interval across fits for speaking, timing share, action share and the interaction, on benefit, function and advanced disease, and by patient group. This is **post hoc** and descriptive. It replaces none of E1's prespecified results. E1 differs in one way: its agent may speak only where its support and calibration checks pass, so its "speaking" part is limited to those visits.

## Limits fixed in advance

A pass shows that tracing attributes benefit correctly when policies can be valued exactly. It does not show that it would work on real records, where policies must be estimated. It says nothing about clinical benefit.
