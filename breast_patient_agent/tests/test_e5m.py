import unittest

import numpy as np
from e5k.experiment import COUNTS, SEEDS, SERVICES
from e5m.policy import bands, verify, window
from e5m.feasibility import passed, summarize, choose
from e5m.experiment import PROBES, fresh_case, repeat


class FunctionAccess(unittest.TestCase):
    def test_bands(self):
        np.testing.assert_array_equal(
            bands(np.array([2, 3, 2, 3, 2]), np.array([1, 2, 2, 3, 3])), [0, 0, 1, 2, 3]
        )
        with self.assertRaises(ValueError):
            bands(np.array([1]), np.array([2]))

    def test_guards(self):
        e = np.ones(4, bool)
        c = np.array([0, 0, 0, 0])
        b = np.array([1, 2, 1, 2])
        y = np.array([False, False, True, True])
        d = ~y
        x = np.zeros((4, 4))
        x[2] = [1, -1, 0, 0]
        x[3] = [1, 2, 0, 0]
        args = e, np.arange(4), 2, d.astype(float), x, c, b, 1
        _, p, rec = window(*args)
        self.assertTrue(np.array_equal(p["A"], y))
        self.assertEqual(rec["A"]["negative_bands"], 1)
        self.assertEqual(rec["B"]["negative_bands"], 0)
        with self.assertRaises(ValueError):
            verify("B", y, d, e, c, b, x, {})
        with self.assertRaises(ValueError):
            verify("A", y, d, e, c, np.array([1, 2, 1, 1]), x, {})
        with self.assertRaises(ValueError):
            verify("A", y, d, e, np.array([0, 0, 0, 1]), b, x, {})

    def test_fallback(self):
        e = np.ones(8, bool)
        d, p, rec = window(
            e,
            np.arange(8),
            4,
            np.ones(8),
            np.zeros((8, 4)),
            np.zeros(8, int),
            np.arange(8) % 4,
            1,
        )
        for r in ("A", "B"):
            self.assertTrue(np.array_equal(d, p[r]))
            self.assertEqual(rec[r]["fallback"], 1)

    def test_gate(self):
        self.assertTrue(passed(20, 0.1, 0.01))
        for args in [(19, 1, 1), (40, 0.099, 1), (40, 1, 0.009)]:
            self.assertFalse(passed(*args))
        rows = []
        for i in range(20):
            for s in SEEDS:
                for svc in SERVICES:
                    n = 10 if svc == "rolling" else 1
                    for t, k in enumerate(COUNTS):
                        for r in range(PROBES if t else 1):
                            for w in range(n):
                                for rule in ("A", "B", "H"):
                                    rows.append(
                                        dict(
                                            source=s,
                                            block=i,
                                            service=svc,
                                            month=(t + 1) * 6,
                                            rep=r,
                                            window=w,
                                            rule=rule,
                                            quota=k // n + int(w < k % n),
                                            moved=25,
                                            net=2.0,
                                            negative_bands=0,
                                            margin_moves=0,
                                        )
                                    )
        table = summarize(rows)
        self.assertEqual(choose(table), "B")
        for x in table:
            if x["rule"] == "B" and x["month"] == 12:
                x["passes"] = False
        self.assertEqual(choose(table), "A")
        self.assertIsNone(choose([]))
        with self.assertRaises(ValueError):
            summarize(rows[:-1])

    def test_repeat(self):
        case = fresh_case(95)
        for service in SERVICES:
            starts = {}
            a = repeat(case, 0, service, starts, "B")
            b = repeat(case, 1, service, starts, "B")
            self.assertNotEqual(a["stream"], b["stream"])
            for key in a["arms"]:
                self.assertEqual(a["arms"][key]["initial"], b["arms"][key]["initial"])
            self.assertEqual(a, repeat(case, 0, service, {}, "B"))
            for j, visit in enumerate(a["allocation"]):
                self.assertEqual(sum(r["quota"] for r in visit), COUNTS[j])
                self.assertTrue(
                    all(r["negative_bands"] == r["margin_moves"] == 0 for r in visit)
                )
