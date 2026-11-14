"""Tier 1 evidence for calibrated patient agents: public downloads and the aggregate targets derived from them.

Plan: `docs/BREAST_PATIENT_AGENT_EVIDENCE_AND_DATA_PLAN_20261112.md`, Section 3.9.
`fetch` downloads public sources byte for byte into a dated snapshot and records
their hashes. `metabric` and `registry` derive aggregate tables from them. Raw
files, including METABRIC's patient-level records, stay out of Git (the
sub-project `.gitignore`); only the manifest and the aggregate tables are tracked.

Nothing here is imported by the simulation engine, and nothing becomes a
simulator parameter until it has been entered in the Phase A evidence matrix
with its source and interval.
"""
