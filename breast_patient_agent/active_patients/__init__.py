"""Active patient agents for the post-CDK4/6 decision (chemotherapy or endocrine-based), MSK-CHORD-calibrated.

A patient agent here acts at every stage after a next-line order: it starts the
ordered line or not, follows the physician agent's advice or keeps the arm usual
care would have given, and then continues, pauses, stops early, switches, misses
follow-up or ends the line at progression. Protocol:
`docs/ACTIVE_PATIENT_AGENTS_PROTOCOL_20261222.md`. Results:
`docs/ACTIVE_PATIENT_AGENTS_RESULTS_20261222.md`.

    assumptions  every parameter MSK-CHORD cannot identify: declared, sourced where a source exists, swept
    multistate   the behaviour state machine: exact state occupancy and RMST, and an exact sampler
    behaviour    episodes from the local release's treatment timeline; transition hazards fitted to them
    world        MSK1 plus behaviour: death hazards calibrated so observed behaviour reproduces MSK1 exactly
    loop         the joint loop over agent_loop's protocol messages, and its exact value
    study        phase A (patients alone), phase B (agent alone), phase C (together)

Depends on `real_data` (the MSK-CHORD package) for the cohort rules, the survival
helpers, the MSK1 world and the one-decision TreatmentRx agent, whose Layer 3 is
TreatmentRx's DecisionLayer unchanged. Research only: data stay in git-ignored
`artifacts/`, reports are aggregate with cells under 11 suppressed, and nothing
is a treatment-effect claim or touches serving or the disease registry.
"""
