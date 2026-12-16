from __future__ import annotations

from copy import deepcopy
import unittest

from e5c.experiment import block as prior_block, SEED as PRIOR
from e5d.experiment import block, SEED, MARGINAL, SCENARIOS
from e5d_analysis.audit import check
from e5d_analysis.report import screen


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.row = block(123)

    def test_record_and_comparator(self):
        check(self.row, 123)
        historical = prior_block(123 + (SEED - PRIOR) // 1000)
        self.assertEqual(historical["training_seed"], self.row["training_seed"])
        for name in SCENARIOS:
            for arm in ("J", "D"):
                old = historical["scenarios"][name][arm]
                new = self.row["scenarios"][name][arm]
                for key in (
                    "visits",
                    "queues",
                    "advanced",
                    "function",
                    "value",
                    "net",
                    "any_request",
                    "controlled",
                ):
                    self.assertEqual(old[key], new[key])

    def test_corrupt_access(self):
        for key in ("assigned", "floor"):
            bad = deepcopy(self.row)
            bad["scenarios"]["base"]["K"]["queues"][0][0]["cells"][0][key] += 10000
            with self.assertRaises(ValueError):
                check(bad, 123)

    def test_first_request_total(self):
        bad = deepcopy(self.row)
        bad["scenarios"]["rolling"]["K"]["groups"]["cell=000"]["any_request"] += 0.01
        with self.assertRaises(ValueError):
            check(bad, 123)


class Criteria(unittest.TestCase):
    def test_each_gate_can_block(self):
        stats = dict(
            value=dict(lower=0.002),
            net=dict(lower=0.0015),
            function=dict(lower=0),
            advanced=dict(upper=0),
        )
        groups = {
            g: dict(
                value=dict(estimate=0.002),
                advanced=dict(upper=0),
                request=dict(lower=-0.01),
                any_request=dict(lower=-0.01),
            )
            for g in MARGINAL
        }
        self.assertTrue(screen(stats, groups)["passes"])
        for metric, field, value in (
            ("request", "lower", -0.011),
            ("any_request", "lower", -0.011),
            ("advanced", "upper", 0.0001),
        ):
            changed = deepcopy(groups)
            changed["fit=0"][metric][field] = value
            self.assertFalse(screen(stats, changed)["passes"])
            self.assertTrue(screen(stats, changed)["e5c_pass"])
        groups["slow_recovery=1"]["advanced"]["upper"] = 0.1
        self.assertTrue(screen(stats, groups)["passes"])
        groups["slow_recovery=1"]["value"]["estimate"] = -0.01
        self.assertFalse(screen(stats, groups)["passes"])
