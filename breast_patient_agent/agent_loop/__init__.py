"""Closed-loop interaction of the TreatmentRx research agent with patient agents.

Design: `docs/BREAST_PATIENT_AGENT_INTERACTION_ARCHITECTURE_20261114.md`.

This package is the only place that imports both the patient-agent environment
(`patient_agents`) and TreatmentRx. Components talk through the four protocol
messages in `protocol`; the agent never receives hidden truth, and only the
evaluator (`exact`, the oracle in `environment`) reads it. Research-only: no
disease is registered, nothing here is reachable from TreatmentRx serving, and
every world number is fictional.

    protocol           Observation, Recommendation, Order, Outcome; intake checks
    environment        a cohort of patient agents advanced one visit at a time
    rules              declared hard rules shared by usual care and Layer 4
    clinicians         usual care and assisted care, each with exact propensities
    learners           Layer 2: sequential learner library and weighted combination
    treatmentrx_agent  the six-layer research agent; Layer 3 is TreatmentRx's own rule
    exact              exact valuation of model policies and of the assisted system
    workflow           phases P1-P5 and the command-line study
    replication        the development phase over many cohorts, valued exactly
    coverage           interval honesty against Q* and the large-sample limit
"""
