from __future__ import annotations

from copy import deepcopy
import unittest
from unittest.mock import patch

from e5d.experiment import MARGINAL, SEED as PRIOR, block as previous
from e5e.experiment import SEED, SCENARIOS, block
from e5e_analysis.audit import check
from e5e_analysis.report import screen


class Audit(unittest.TestCase):
    def test_paired_controls_and_record(self):
        services = {name: SCENARIOS[name] for name in ("base", "rolling")}
        with patch.dict(SCENARIOS, services, clear=True):
            row = block(107)
            check(row, 107)
            old = previous(107 + (SEED - PRIOR) // 1000)
            self.assertEqual(row["training_seed"], old["training_seed"])
            for scenario, data in row["scenarios"].items():
                for arm in ("D", "J", "A", "K"):
                    for key, value in old["scenarios"][scenario][arm].items():
                        self.assertEqual(data[arm][key], value)
            bad = deepcopy(row)
            bad["scenarios"]["base"]["T"]["first_12"] += 1e-4
            with self.assertRaises(ValueError):
                check(bad, 107)
            bad = deepcopy(row)
            bad["scenarios"]["rolling"]["T"]["queues"][0][0]["cells"][0][
                "prevention"
            ] = -1.0
            with self.assertRaises(ValueError):
                check(bad, 107)
            bad = deepcopy(row)
            bad["scenarios"]["base"]["Z"]["queues"][0][0]["cells"][0]["target"] = 1.0
            with self.assertRaises(ValueError):
                check(bad, 107)

    def test_extra_gate(self):
        stats = dict(
            value=dict(lower=0.001),
            advanced=dict(upper=0.0),
            function=dict(lower=0.0),
            net=dict(lower=0.0011),
            persistent=dict(upper=0.0),
        )
        groups = {
            g: dict(
                value=dict(estimate=0.0),
                request=dict(lower=-0.01),
                any_request=dict(lower=-0.01),
                advanced=dict(upper=0.0),
            )
            for g in MARGINAL
        }
        self.assertTrue(screen(stats, groups)["passes"])
        stats["persistent"]["upper"] = 1e-8
        result = screen(stats, groups)
        self.assertTrue(result["e5d_pass"])
        self.assertFalse(result["passes"])
        stats["persistent"]["upper"] = -0.02
        groups["comorbid=1"]["advanced"]["upper"] = 0.0001
        self.assertFalse(screen(stats, groups)["passes"])
