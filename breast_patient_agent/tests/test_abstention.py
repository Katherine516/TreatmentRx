"""Study D: the flat valuation, the arms, the tests and the launch lock."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from agent_loop import abstention as d, clinicians, exact, learners
from agent_loop.coverage import agents_for
from agent_loop.environment import Cohort, Oracle
from agent_loop.workflow import run_cohort
from patient_agents import sequential as seq

WORLD = seq.World("S1")
FLIPS = 2000  # the study uses 100,000


class Arms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.agent = d.train("unit", "current", 800, 0)
        _, cls.agents = agents_for(cls.agent.fit, cls.agent.store.trajectories, d.INTERVALS, 20)
        cls.tree, cls.usual, cls.control = d.tree(), d.usual_policy("current"), d.usual_values("current")
        cls.result = d.measure(cls.agents, grid=True)
        cls.rows = d.readings(cls.agents[d.DEFAULT], cls.tree.observations)

    def assertSameClasses(self, a, b):
        self.assertEqual(set(a), set(b))
        for k in a:
            self.assertAlmostEqual(a[k][0], b[k][0], places=12)
            self.assertAlmostEqual(a[k][1], b[k][1], places=12)

    def test_flat_values_equal_the_engine(self):
        self.assertSameClasses(self.control, exact.class_values(WORLD, exact.UsualCarePolicy(clinicians.UsualCare())))
        agent = self.agents[d.DEFAULT]
        advice = [r["said"] for r in self.rows]
        self.assertTrue(any(advice), "the agent must speak somewhere for this to test anything")
        system = exact.SystemPolicy(agent, clinicians.AssistedCare(clinicians.UsualCare(), d.ACCEPTANCE))
        self.assertSameClasses(self.tree.values(d.assisted(advice, self.usual, d.ACCEPTANCE)),
                               exact.class_values(WORLD, system))

    def test_best_value_and_model_alone_equal_the_engine(self):
        self.assertAlmostEqual(self.tree.best, exact.value(WORLD, seq.optimal_policy(WORLD)), places=12)
        alone = exact.value(WORLD, exact.ModelPolicy(self.agent.fit.combination))
        self.assertAlmostEqual(self.result["arms"]["model_alone"]["minus_usual"], alone - exact.total(self.control), places=12)

    def test_random_silence_spans_usual_care_to_forced(self):
        leader = [r["leader"] for r in self.rows]
        self.assertEqual(d.assisted(leader, self.usual, 0.), list(self.usual))
        self.assertEqual(d.assisted([None] * len(leader), self.usual, .9), list(self.usual))
        self.assertGreater(self.result["rate"], 0)
        self.assertLess(self.result["rate"], 1)

    def test_forced_is_the_agent_when_it_always_speaks(self):
        rows = self.rows
        always = d.advise([dict(r, robust=True) for r in rows], float("-inf"), judge=False)
        self.assertEqual(always, [r["leader"] for r in rows])

    def test_bootstrap_makes_the_second_question_redundant(self):
        for r in self.rows:
            self.assertEqual(r["robust"], r["lower"] > 0)

    def test_design_cell_of_the_grid_is_the_abstaining_arm(self):
        cell = next(c for c in self.result["grid"] if (c["threshold"], c["acceptance"]) == (.02, .9))
        self.assertEqual(cell["minus_usual"], self.result["arms"]["abstain"]["minus_usual"])
        self.assertEqual(len(self.result["grid"]), 16)

    def test_subgroup_effects_average_to_the_total(self):
        arm = self.result["arms"]["forced"]
        for name in ("age", "comorbidity"):
            parts = [v for k, v in arm["by_persona"].items() if k.startswith(name)]
            self.assertTrue(parts)
            self.assertAlmostEqual(sum(v["share"] * v["mean_effect"] for v in parts), arm["minus_usual"], places=12)

    def test_forced_arm_matches_the_message_loop(self):
        """The forced agent run through real messages, against its flat value."""
        agent = self.agents[d.DEFAULT]

        class Forced:
            def recommend_batch(self, observations):
                out = []
                for o in observations:
                    rec = agent.recommend(o)
                    if len(rec["q_values"]) == 2:
                        rec = dict(rec, status="recommend", action=rec["top_scored"])
                    out.append(rec)
                return out

        usual = clinicians.UsualCare()
        cohort = Cohort(WORLD, "forced", 12, 2000)
        run = run_cohort(cohort, {p.patient_id: "assisted" for p in cohort.patients}, usual, Forced(),
                         clinicians.AssistedCare(usual, d.ACCEPTANCE))
        oracle = Oracle(cohort)
        values = [oracle.true_b24(pid) for pid in run.outcomes]
        mean = sum(values) / len(values)
        sd = (sum((v - mean) ** 2 for v in values) / (len(values) - 1)) ** .5
        truth = exact.total(self.control) + self.result["arms"]["forced"]["minus_usual"]
        self.assertLess(abs(mean - truth), 4 * sd / len(values) ** .5)


class Gate(unittest.TestCase):
    @staticmethod
    def record(n, abstain=.01, forced=-.01, rand=-.005, harm=0., sandwich=.01):
        arm = lambda v, h=0.: dict(minus_usual=v, harmed=h)
        return dict(status="completed", n=n, arms=dict(abstain=arm(abstain, harm), forced=arm(forced), random=arm(rand),
                                                      abstain_sandwich=arm(abstain, sandwich)))

    def cohorts(self, small=100, **kw):
        # Small differences in forced value keep the paired t-test's spread positive.
        return [self.record(n, **kw) for n in d.SMALL for _ in range(small // 2)] + [
            self.record(d.LARGE, forced=.03 + i * 1e-4) for i in range(20)]

    def verdicts(self, records):
        return [t["verdict"] for t in d.gate(records, FLIPS)["tests"]]

    def test_all_pass(self):
        self.assertEqual(self.verdicts(self.cohorts()), ["passed"] * 4)

    def test_order_is_fixed_and_stops(self):
        self.assertEqual(self.verdicts(self.cohorts(rand=.001)), ["passed", "failed", "descriptive", "descriptive"])
        self.assertEqual(self.verdicts(self.cohorts(forced=.02)), ["failed"] + ["descriptive"] * 3)

    def test_failures_count_against_the_claim(self):
        records = self.cohorts(small=300)
        lost = [dict(status="failed", n=300)] * 3
        result = d.gate(records + lost, FLIPS)
        self.assertTrue(result["integrity"])
        self.assertEqual(result["tests"][0]["only_ours"], 3)
        self.assertEqual(set(self.verdicts(records + lost * 2)), {"inconclusive"})

    def test_reversal_is_detected(self):
        third = d.gate(self.cohorts(harm=.02, sandwich=0.), FLIPS)["tests"][2]
        self.assertEqual(third["verdict"], "failed")
        self.assertLess(third["p_reverse"], .05)

    def test_p_values(self):
        self.assertAlmostEqual(d.mcnemar([False] * 5, [True] * 5)["p"], 1 / 32)
        self.assertEqual(d.mcnemar([True, False], [True, False])["p"], 1.)
        self.assertAlmostEqual(d.sign_flip([1.] * 5 + [0.] * 50)["p"], 1 / 32, delta=.003)
        self.assertEqual(d.sign_flip([0.] * 5)["p"], 1.)
        # t = 1.8331 is the 95th percentile with 9 degrees of freedom.
        base = [-1., 1.] * 5
        se = (10 / 9) ** .5 / 10 ** .5
        self.assertAlmostEqual(d.paired_t([b + 1.8331 * se for b in base])["p"], .05, places=4)


class Launch(unittest.TestCase):
    def test_study_needs_manifest_match_and_launch(self):
        with tempfile.TemporaryDirectory() as folder:
            manifest = Path(folder) / "manifest.json"
            with self.assertRaises(PermissionError):
                d.authorize("study", True, manifest)
            d.freeze(manifest)
            with self.assertRaises(FileExistsError):
                d.freeze(manifest)
            with self.assertRaises(PermissionError):
                d.authorize("study", False, manifest)
            d.authorize("study", True, manifest)
            manifest.write_text(json.dumps(dict(d.identity(), sha256="0")))
            with self.assertRaises(ValueError):
                d.authorize("study", True, manifest)

    def test_plan_matches_the_protocol(self):
        plan = d.tasks("study")
        self.assertEqual(len(plan), 1160)
        self.assertEqual(len(set(map(d._name, plan))), 1160)
        self.assertEqual(sum(t[0] == "current" and t[1] in d.SMALL for t in plan), 800)
        self.assertEqual(d.usual_policy("poor").count(.5), len(d.tree().observations))
        self.assertEqual({round(p, 9) for p in d.usual_policy("good")}, {.1, .9})
        self.assertEqual(learners.TREATED, "intensified")


if __name__ == "__main__":
    unittest.main()
