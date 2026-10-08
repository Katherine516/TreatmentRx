"""Population layer for simulated cohorts: seeded streams and demographic tables.

Research-only. Nothing on the serving path imports this package, and
`tests/test_baseline_pins.py` asserts that it stays that way. The default RA
cohort does not use it; attaching demographics to a generator is a later,
opt-in step (`docs/MULTI_DISEASE_SIMULATION_PLAN.md`, phase 3).
"""

from __future__ import annotations
