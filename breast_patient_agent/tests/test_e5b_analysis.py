from __future__ import annotations

import unittest

from e5b_analysis.report import check_windows
from e5b_analysis.timeline import audit


class AuditTests(unittest.TestCase):
    def test_bad_queue(self):
        window = dict(
            window=0,
            quota=2,
            eligible=5,
            reserved=1,
            swaps=0,
            displaced=1,
            predicted_gain=0.2,
            target_gain=0.3,
        )
        check_windows([window], 2, 5, 1, "R")
        with self.assertRaises(ValueError):
            check_windows([window], 2, 5, 1, "P")
        with self.assertRaises(ValueError):
            check_windows([window], 3, 5, 1, "D")

    def setUp(self):
        self.key = dict(subject_id="x", hadm_id="a", poe_id="m")
        self.order = dict(
            **self.key,
            order_type="Medications",
            transaction_type="New",
            ordertime="2025-01-01 10:00",
        )
        self.lab = dict(
            **self.key,
            itemid="50912",
            charttime="2025-01-01 08:00",
            storetime="2025-01-01 09:00",
        )
        self.given = dict(
            **self.key, event_txt="Administered", charttime="2025-01-01 11:00"
        )

    def test_pending_and_out_of_order(self):
        pending = dict(
            self.lab, charttime="2025-01-01 09:30", storetime=self.order["ordertime"]
        )
        prior = dict(self.given, charttime="2025-01-01 09:59")
        result = audit([self.lab, pending], [self.order], [prior, self.given])
        self.assertEqual(result["counts"]["both_links"], 1)
        self.assertEqual(result["counts"]["orders_with_earlier_administration"], 1)
        self.assertEqual(result["median_minutes"]["lab_age"], 120.0)
        self.assertEqual(result["median_minutes"]["order_to_administration"], 60.0)

    def test_only_same_encounter_and_order(self):
        labs = [
            dict(self.lab, hadm_id="b"),
            dict(self.lab, storetime=""),
            dict(self.lab, subject_id="y"),
        ]
        events = [
            dict(self.given, poe_id="n"),
            dict(self.given, event_txt="Not Given"),
            dict(self.given, hadm_id="b"),
        ]
        result = audit(labs, [self.order], events)
        self.assertEqual(result["orders_in_scope"], 1)
        self.assertEqual(result["orders_with_administration"], 0)
        self.assertEqual(result["orders_with_prior_lab"], 0)

    def test_duplicate_orders(self):
        with self.assertRaises(ValueError):
            audit([], [self.order] * 2, [])
