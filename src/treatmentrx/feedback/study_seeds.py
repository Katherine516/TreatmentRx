"""Disjoint fixtures and prospective study streams; no serving dependencies."""
from __future__ import annotations

FIXTURE_BLOCKS = {"reuse_v1": 11000001, "reuse_v2": 11100001,
                  "reuse_v3": 11200001, "deployment": 11300001}
DEPLOYMENT_BLOCK = 205130091
# The old deployment block was reachable from smoke tests. The completed v3
# study is retained as development evidence, not retrospectively made fresh.
EXPOSED_DEPLOYMENT_BLOCK = 205110091


def validate_namespace(block, purpose):
    if type(block) is not int or purpose not in ("study", "fixture"):
        raise ValueError("An integer seed block and explicit study/fixture purpose are required")
    if purpose == "fixture" and not 10000000 <= block < 20000000:
        raise ValueError("Fixture blocks must be in the dedicated 10M-20M namespace")
    if purpose == "study" and block < 200000000:
        raise ValueError("Study blocks must not use the fixture namespace")
