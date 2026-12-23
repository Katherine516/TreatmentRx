# Advice tracing: known-answer test and the account for TreatmentRx

15 December 2026 · Simulation only · Every number is fictional

[Protocol](ADVICE_TRACING_KNOWN_ANSWER_PROTOCOL_20261215.md) · [Hashes fixed before the run](advice_tracing/known_answer_manifest.json) · [All planted agents](advice_tracing/known_answer.json) · [Account for the E1 agent](advice_tracing/e1_account.json)

## Verdict

**The method passed all seven checks.** It found the planted timing and action skill in every case: 24 of 24 timing signs and 24 of 24 action signs, across four patient worlds. Skill that was not planted came out as zero. In each late-report world it told apart two agents with the same gain over usual care, one good at timing and one good at actions.

Some of this is true by construction. K1 and K2 are identities that check the code. K3 to K6 could have failed, because skill was planted one visit at a time while agents act at four visits that affect each other.

## Two agents, the same gain, different reasons

| World | Gain of each | Timing agent: speaking / timing / action | Action agent: speaking / timing / action |
| --- | ---: | --- | --- |
| Late reports, smallest room | 0.0120 | 0.0023 / 0.0097 / 0 | 0.0027 / 0 / 0.0093 |
| Late reports, median room | 0.0141 | 0.0014 / 0.0126 / 0 | 0.0013 / 0 / 0.0128 |
| Late reports, largest room | 0.0209 | 0.0015 / 0.0194 / 0 | 0.0016 / 0 / 0.0193 |

## Predictions

- **Held.** In S1 an agent that always names the better action gains only 0.0007 over the simple rule when it speaks at random at a quarter of visits. S1 has little action skill to find, so Study E1's inconclusive action result says little about whether the agent can choose actions.
- **Held.** Good timing of a bad action gives a positive timing skill and a negative action skill in all four worlds.

## Where TreatmentRx's gain comes from (post hoc, 100 E1 cohorts)

| Outcome | Gain over usual care | Speaking | Timing | Action |
| --- | ---: | ---: | ---: | ---: |
| Benefit (0 to 1) | +0.0094 | +0.0087 (0.0079 to 0.0095) | +0.0014 (0.0012 to 0.0017) | -0.0007 (-0.0009 to -0.0005) |
| Function (0 to 3) | +0.0267 | +0.0051 (0.0046 to 0.0056) | +0.0164 (0.0140 to 0.0188) | +0.0052 (0.0041 to 0.0063) |
| Advanced disease (points) | -0.24 | -0.95 (-1.03 to -0.86) | +0.42 (0.32 to 0.51) | +0.29 (0.24 to 0.34) |

- **Most of the gain needs no learned agent.** Offering "intensify if active" at random moments, as often as the agent speaks, gives 92% of it.
- **Timing trades disease control for function.** It raises function and also raises advanced disease.
- **Timing helps patients who are easily harmed.** Its share is +0.0039 in patients highly susceptible to toxicity and +0.00004 (-0.0004 to +0.0004) in the others.
- **Learned actions cause the harm that appears.** The share of patients in groups losing at least 0.01 is 0.19% with learned actions at random moments, 0.002% with the agent's own timing, and 0% with the simple action either way.
- **Interaction.** +0.0014 (0.0010 to 0.0018), as large as the timing share. About two thirds of the timing skill is specific to the learned action, as expected if the agent stays silent where its own advice is poor.

## Limits

- Post hoc for TreatmentRx. The intervals cover variation between training cohorts in one fixed world.
- Every value is exact because the worlds are finite and simulated. Nothing here shows the method would work with values estimated from real records.
- The shares depend on the reference action. Another reference would give another split.
- Planted agents use the true treatment effects. They test the method, not anything that could be deployed.
