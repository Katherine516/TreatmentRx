"""Quantity, role-adherence and boundary checks for the breast patient-agent demo.

These follow the plan's acceptance checks for the fixture and generator steps:
exact tables agree with an independent forward reference, sampled agents agree
with exact values within Monte Carlo error, each persona attribute does only
what its role declares, and nothing on the policy side sees hidden truth.
"""
from __future__ import annotations

from dataclasses import replace
import math
import statistics
import unittest

from patient_agents import engine, exports, narratives, persona as personas, policies
from patient_agents.world import TRAIT_CELLS, World, miss_probability, trait_distribution

SEED = 7


class PersonaTests(unittest.TestCase):
    def test_the_dependency_graph_defines_a_proper_distribution(self):
        dist = personas.distribution()
        self.assertEqual(len(dist), 96)
        self.assertAlmostEqual(sum(dist.values()), 1., places=12)

    def test_samples_follow_the_declared_tables(self):
        import random
        rng, n = random.Random(11), 6000
        draws = [personas.sample(rng) for _ in range(n)]
        older = [d for d in draws if d.age_band == "50_plus"]
        younger = [d for d in draws if d.age_band == "under_50"]
        for group, expected in ((older, .40), (younger, .15)):
            observed = sum(d.comorbidity == "some" for d in group)/len(group)
            self.assertLess(abs(observed - expected), 4*math.sqrt(expected*(1 - expected)/len(group)))

    def test_no_attribute_reaches_tumor_sensitivity(self):
        for persona in personas.distribution():
            dist = trait_distribution(persona)
            high = sum(p for t, p in dist.items() if t.sensitivity == "high")
            self.assertAlmostEqual(high, .5, places=12)


class ExactEngineTests(unittest.TestCase):
    def test_tables_match_the_independent_forward_reference(self):
        from patient_agents.demo import integrity
        for name in ("W1", "W2", "W3"):
            with self.subTest(world=name):
                self.assertLess(integrity(World(name)), 1e-12)

    def test_no_useful_personalization_in_w0(self):
        world = World("W0")
        best = engine.optimal_policy(world)
        self.assertEqual(set(best.table1.values()), {"continue"})
        self.assertEqual(set(best.table2.values()), {"standard"})
        self.assertAlmostEqual(engine.evaluate(world, best)["all"]["r24"],
                               engine.evaluate(world, policies.REFERENCE)["all"]["r24"], places=12)

    def test_benchmarks_are_ordered_in_w1(self):
        world = World("W1")
        best = engine.evaluate(world, engine.optimal_policy(world))["all"]["r24"]
        oracle = engine.evaluate(world, engine.optimal_policy(world, privileged=True))["all"]["r24"]
        for policy in policies.FIXED:
            self.assertLessEqual(engine.evaluate(world, policy)["all"]["r24"], best + 1e-12)
        self.assertLessEqual(best, oracle + 1e-12)
        self.assertGreater(best - engine.evaluate(world, policies.REFERENCE)["all"]["r24"], .01)

    def test_hiding_fitness_cannot_help(self):
        hidden = engine.evaluate(World("W4"), engine.optimal_policy(World("W4")))["all"]["r24"]
        seen = engine.evaluate(World("W1"), engine.optimal_policy(World("W1")))["all"]["r24"]
        self.assertLessEqual(hidden, seen + 1e-12)


class HeadroomWorldTests(unittest.TestCase):
    """The H worlds add two declared escalation mechanisms and nothing else."""

    def test_escalation_mechanisms_act_only_in_headroom_worlds(self):
        from patient_agents.world import Traits, escalation_decline, recurrence
        slow = Traits("low", "high", "slow")
        state = (2, 0, 0, 2, 0, "high")
        for name in ("W0", "W1", "W2", "W3", "W4"):
            self.assertEqual(escalation_decline(World(name), slow, state, "escalated", "adjuvant"), 0.)
        self.assertGreater(escalation_decline(World("H1"), slow, state, "escalated", "adjuvant"), 0.)
        self.assertEqual(escalation_decline(World("H1"), slow, state, "standard", "adjuvant"), 0.)
        for sensitivity, more in (("low", True), ("high", False)):
            traits = Traits(sensitivity, "low", "fast")
            gain = {w: recurrence(World(w), traits, state, "standard", "adjuvant")[1]
                    - recurrence(World(w), traits, state, "escalated", "adjuvant")[1] for w in ("W1", "H1")}
            self.assertEqual(gain["H1"] > gain["W1"], more)

    def test_headroom_tables_match_the_forward_reference(self):
        from patient_agents.demo import integrity
        self.assertLess(integrity(World("H1")), 1e-12)

    def test_information_orders_the_headroom_benchmarks(self):
        from patient_agents.persona import ATTRIBUTES
        value = lambda world, policy: engine.evaluate(world, policy)["all"]["r24"]
        blind = World("H1", conceal=tuple(ATTRIBUTES))
        values = [value(w, engine.optimal_policy(w)) for w in (blind, World("H4"), World("H1"))]
        values.append(value(World("H1"), engine.optimal_policy(World("H1"), privileged=True)))
        for less, more in zip(values, values[1:]):
            self.assertLessEqual(less, more + 1e-12)
        self.assertLessEqual(value(World("H1"), policies.SIMPLE), values[2])


class AgentTests(unittest.TestCase):
    def test_sampled_agents_agree_with_exact_values(self):
        world, n = World("W3"), 1500
        exact = engine.evaluate(world, policies.SIMPLE)["all"]["r24"]
        values = [t.outcome["r24"] for t in engine.simulate_cohort(world, policies.SIMPLE, SEED, n)]
        se = statistics.stdev(values)/math.sqrt(n)
        self.assertLess(abs(statistics.mean(values) - exact), 4*se)

    def test_cohorts_are_reproducible_and_paired_across_policies(self):
        world = World("W1")
        a = engine.simulate_cohort(world, policies.REFERENCE, SEED, 30)
        b = engine.simulate_cohort(world, policies.REFERENCE, SEED, 30)
        c = engine.simulate_cohort(world, policies.ALWAYS_ESCALATE, SEED, 30)
        self.assertEqual([t.outcome for t in a], [t.outcome for t in b])
        for x, y in zip(a, c):
            self.assertEqual((x.persona, x.traits, x.states[:4]), (y.persona, y.traits, y.states[:4]))

    def test_support_is_inert_outside_the_adherence_world(self):
        world = World("W1")
        for i in range(40):
            base = engine.simulate_patient(world, policies.SIMPLE, SEED, i)
            flipped = replace(base.persona, support="limited" if base.persona.support == "good" else "good")
            other = engine.simulate_patient(world, policies.SIMPLE, SEED, i, persona=flipped, traits=base.traits)
            self.assertEqual((base.states, base.outcome), (other.states, other.outcome))

    def test_reporting_style_changes_only_what_is_reported(self):
        changed = 0
        for i in range(60):
            base = engine.simulate_patient(World("W2"), policies.REFERENCE, SEED, i)
            under = replace(base.persona, reporting="under")
            over = replace(base.persona, reporting="over")
            low = engine.simulate_patient(World("W2"), policies.REFERENCE, SEED, i, persona=under, traits=base.traits)
            high = engine.simulate_patient(World("W2"), policies.REFERENCE, SEED, i, persona=over, traits=base.traits)
            self.assertEqual(low.states, high.states)
            changed += low.observed != high.observed
            w1_low = engine.simulate_patient(World("W1"), policies.REFERENCE, SEED, i, persona=under, traits=base.traits)
            w1_high = engine.simulate_patient(World("W1"), policies.REFERENCE, SEED, i, persona=over, traits=base.traits)
            self.assertEqual(w1_low.observed, w1_high.observed)
        self.assertGreater(changed, 0)

    def test_adherence_only_matters_in_w3(self):
        persona = next(p for p in personas.distribution() if p.support == "limited" and p.fitness == "low")
        self.assertEqual(miss_probability(World("W1"), persona), 0.)
        self.assertGreater(miss_probability(World("W3"), persona), 0.)


class BoundaryTests(unittest.TestCase):
    def test_policies_see_no_hidden_truth(self):
        seen = []

        class Spy:
            name, privileged = "spy", False

            def first(self, info):
                seen.append(info)
                return "continue"

            def second(self, info):
                seen.append(info)
                return "standard"
        world = World("W4")
        for i in range(20):
            engine.simulate_patient(world, Spy(), SEED, i)
        for info in seen:
            self.assertIsNone(info["truth"])
            self.assertNotIn("fitness", dict(info["persona"]))
            self.assertNotIn("reporting", dict(info["persona"]))

    def test_observed_export_carries_no_latent_fields(self):
        trace = engine.simulate_patient(World("W4"), policies.SIMPLE, SEED, 3)
        observed = exports.observed_history(trace)
        for field in exports.LATENT_FIELDS:
            self.assertNotIn(field, observed)
        self.assertNotIn("fitness", observed["persona"])
        self.assertIn("fitness", exports.truth_sidecar(trace)["hidden_persona"])

    def test_stories_change_nothing_and_follow_the_record(self):
        for i in range(25):
            trace = engine.simulate_patient(World("W1"), policies.SIMPLE, SEED, i)
            before = (trace.states, trace.outcome, trace.decisions)
            text = narratives.story(trace)
            self.assertEqual(before, (trace.states, trace.outcome, trace.decisions))
            first = trace.decisions[0]
            if first["eligible"]:
                self.assertEqual("lowered treatment intensity" in text, first["action"] == "lower")
            self.assertEqual("full function: recovered" in text, bool(trace.outcome["recovered"]))

    def test_the_demo_runs_and_reports_fiction(self):
        from patient_agents.demo import render, run
        result = run("W0", 40, SEED, 2)
        self.assertTrue(result["fictional"])
        self.assertAlmostEqual(result["policies"][-2]["gain_vs_reference"], 0., places=12)
        self.assertIn("fictional", render(result))


if __name__ == "__main__":
    unittest.main()
