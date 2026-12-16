"""Small deterministic checks. No access to archived patients needed."""

import unittest
import numpy as np
import pandas as pd
from e5q import analysis as a
from e5q import response as r
from e5q import constraints
from e5q.refit import relaxed


class Mechanisms(unittest.TestCase):
    @staticmethod
    def sample(old, request):
        onset = np.array(old)
        advanced = np.arange(4)[:, None] >= onset
        states = np.vstack((np.zeros(len(old)), advanced * 8))
        return dict(
            states=states,
            request=request,
            onset=onset,
            intensified=request,
            metrics=dict(months=6 * onset, advanced=advanced[-1]),
        )

    def test_partition(self):
        req = np.zeros((3, 6), bool)
        req[0, :2] = True
        req[1, 2:5] = True
        x = self.sample([1, 4, 2, 3, 4, 0], req)
        y = self.sample([3, 2, 4, 1, 1, 0], np.zeros_like(req))
        d = a.paired_paths(x, y)
        self.assertEqual(d["earlier"].sum(), 1)
        self.assertEqual(d["later"].sum(), 1)
        self.assertEqual(d["only_transfer"].sum(), 2)
        self.assertEqual(d["only_equal"].sum(), 1)
        self.assertEqual(d["months"].sum(), -18)
        parts = list(a.mechanisms(x, y))
        self.assertEqual(sum(p["delta_24"] for p in parts), 1)
        self.assertEqual(sum(p["starters"] for p in parts), 5)
        self.assertEqual(sum(p["early_gain"] for p in parts), 1)
        self.assertEqual(sum(p["new_gain"] for p in parts), 1)
        self.assertEqual(sum(p["new_loss"] for p in parts), 1)
        y["states"][1, 0] = 8
        with self.assertRaises(ValueError):
            a.paired_paths(x, y)

    def test_cohort_unit(self):
        rows = pd.DataFrame(
            [
                dict(block=i, source=s, service="base", rep=j, val=i + 3 * j)
                for s in ("a", "b")
                for i in range(20)
                for j in range(3)
            ]
        )
        out = a.summarize(rows, ["service"], ["val"]).set_index("subset")
        self.assertEqual(out.loc["remaining", "n"], 36)
        self.assertEqual(out.loc["remaining", "estimate"], 13.5)
        self.assertEqual(out.loc["pilot", "n"], 4)
        with self.assertRaises(ValueError):
            a.summarize(rows.iloc[1:], ["service"], ["val"])

    def test_feasible_bound(self):
        truth = np.array([1.0, 4.0, -2.0, 9.0])
        self.assertEqual(
            relaxed(
                truth,
                np.array([1, 0, 1, 0], bool),
                np.array([1, 1, 1, 0], bool),
                np.array([0, 0, 1, 1]),
            ),
            3.0,
        )

    def test_reference_values_and_order(self):
        np.testing.assert_allclose(
            [r.natural(0)[-1], r.natural(0.9)[-1]],
            [0.598970419, 0.632825390],
            rtol=0,
            atol=1e-9,
        )
        df = pd.DataFrame(r.contrasts())
        self.assertEqual(len(df), 1024)
        x = df.query(
            "month==0 and initial_function==3 and disease=='active' and susceptibility=='high' and sensitivity=='high'"
        )
        q = x.query("horizon=='terminal' and metric=='benefit'").set_index("recovery")
        self.assertGreater(q.loc["fast", "delta"], 0)
        self.assertLess(q.loc["slow", "delta"], 0)
        for trait in r.TRAIT_CELLS:
            with self.assertRaises(ValueError):
                r.fixed(trait, (2, 3), "intensified", 1)

    def test_missing_guard(self):
        with self.assertRaises((ValueError, KeyError)):
            constraints.assess(
                pd.DataFrame(columns=["subset", "vector"]), pd.DataFrame()
            )
