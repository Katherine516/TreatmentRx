from __future__ import annotations

import unittest

from agent_loop import clinicians, exact, learners, protocol, rules
from agent_loop.environment import Cohort, Oracle
from agent_loop.treatmentrx_agent import TreatmentRxResearchAgent
from agent_loop.workflow import learn_from, run_cohort
from patient_agents import sequential as seq
from treatmentrx.decision import DecisionLayer

WORLD = seq.World("S1")
USUAL = clinicians.UsualCare()


def usual_run(label, n, seed=7):
    cohort = Cohort(WORLD, label, seed, n)
    return run_cohort(cohort, {p.patient_id: "usual" for p in cohort.patients}, USUAL)


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.obs = Cohort(WORLD, "protocol", 1, 3).observations()[0]

    def test_emitted_observations_pass_intake(self):
        protocol.check_observation(self.obs, seq.ACTIONS)

    def test_hidden_truth_is_rejected_anywhere(self):
        for path in (("traits",), ("persona", "sensitivity"), ("history", 0, "b24_true")):
            message = protocol.observation(self.obs["patient"], 0, 0, self.obs["persona"], self.obs["history"], [])
            target = message
            for step in path[:-1]:
                target = target[step]
            target[path[-1]] = "x"
            with self.assertRaises(protocol.ProtocolError, msg=str(path)):
                protocol.check_observation(message, seq.ACTIONS)

    def test_unexpected_fields_are_errors_not_dropped(self):
        message = dict(self.obs, note="free text")
        with self.assertRaises(protocol.ProtocolError):
            protocol.check_observation(message, seq.ACTIONS)

    def test_an_action_is_named_exactly_when_recommending(self):
        rec = protocol.recommendation("P", 0, "equipoise", "standard", "standard", ["standard"], {}, None, {},
                                      "", "", {})
        with self.assertRaises(protocol.ProtocolError):
            protocol.check_recommendation(rec)


class EnvironmentTests(unittest.TestCase):
    def test_same_draws_as_the_engine_sampler(self):
        cohort = Cohort(WORLD, "crn", 3, 25)
        while not cohort.done:
            orders = {}
            for o in cohort.observations():
                inf = dict(persona=tuple(o["persona"].items()), truth=None,
                           states=tuple((protocol.DISEASE.index(h["disease"]), h["function"]) for h in o["history"]),
                           actions=tuple(x["action"] for x in o["orders"]))
                orders[o["patient"]] = protocol.order(o["patient"], o["decision"], seq.SIMPLE.act(inf), "usual_care", 1.0)
            cohort.apply(orders)
        oracle = Oracle(cohort)
        for i, p in enumerate(cohort.patients):
            trace = seq.simulate_patient(WORLD, seq.SIMPLE, cohort.seed, i)
            self.assertEqual(oracle.history(p.patient_id), (trace.states, trace.actions))
            self.assertAlmostEqual(cohort.outcomes()[i]["b24"], trace.b24, places=12)

    def test_cohorts_are_reproducible_and_labels_differ(self):
        a, b, c = Cohort(WORLD, "x", 1, 30), Cohort(WORLD, "x", 1, 30), Cohort(WORLD, "y", 1, 30)
        self.assertEqual(a.observations(), b.observations())
        self.assertNotEqual(a.observations(), c.observations())

    def test_usual_care_value_matches_its_exact_value(self):
        run = usual_run("mc", 3000)
        oracle = Oracle(run.cohort)
        values = [oracle.true_b24(pid) for pid in run.outcomes]
        mean = sum(values) / len(values)
        sd = (sum((v - mean) ** 2 for v in values) / (len(values) - 1)) ** .5
        truth = exact.value(WORLD, exact.UsualCarePolicy(USUAL))
        self.assertLess(abs(mean - truth), 4 * sd / len(values) ** .5)


class ClinicianTests(unittest.TestCase):
    def test_orders_carry_their_exact_propensity_and_respect_rules(self):
        run = usual_run("clin", 300)
        for pid, orders in run.orders.items():
            for o, obs in zip(orders, run.observations[pid]):
                p = USUAL.probabilities(obs)
                self.assertAlmostEqual(sum(p.values()), 1.0)
                self.assertAlmostEqual(o["propensity"], p[o["action"]])
                self.assertIn(o["action"], rules.feasible(obs)[0])

    def test_assisted_care_mixture(self):
        obs = Cohort(WORLD, "mix", 2, 1).observations()[0]
        assisted = clinicians.AssistedCare(USUAL, acceptance=.8)
        rec = protocol.recommendation(obs["patient"], 0, "recommend", "intensified", "intensified",
                                      ["intensified"], {}, None, {}, "", "", {})
        base = USUAL.probabilities(obs)
        p = assisted.probabilities(obs, rec)
        self.assertAlmostEqual(p["intensified"], .8 + .2 * base["intensified"])
        followed = assisted.order(obs, rec, u_accept=.1, u_choice=.99)
        self.assertEqual((followed["action"], followed["source"]), ("intensified", "followed"))
        fallback = assisted.order(obs, rec, u_accept=.95, u_choice=.0)
        self.assertEqual((fallback["action"], fallback["source"]), ("standard", "usual_care"))
        self.assertAlmostEqual(fallback["propensity"], p["standard"])


class AgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.agent = TreatmentRxResearchAgent()
        learn_from(cls.agent, "train", usual_run("train", 600))
        cls.agent.refit()
        cls.observations = [o for r in (usual_run("probe", 120),) for obs in r.observations.values() for o in obs]

    def test_layer_three_is_treatmentrx_decision_layer(self):
        self.assertIsInstance(self.agent.decision_layer, DecisionLayer)

    def test_recommendations_obey_protocol_status_and_safety(self):
        threshold = None
        for obs in self.observations:
            rec = protocol.check_recommendation(self.agent.recommend(obs))
            allowed, removed = rules.feasible(obs)
            self.assertIn(rec["top_scored"], allowed)
            self.assertEqual(set(rec["removed"]), set(removed))
            if rec["status"] == "recommend":
                self.assertEqual(rec["action"], rec["top_scored"])
                self.assertTrue(rec["contrast"]["robustly_distinguishable"])
                threshold = self.agent.decision_layer.goal_thresholds.decide(
                    None, self.agent.care_goal, observed_gap=0.0, lower_bound=0.0).threshold
                self.assertGreater(rec["contrast"]["lower"], threshold)
            if len(allowed) == 1:
                self.assertNotEqual(rec["status"], "recommend", "no contrast, no recommendation")

    def test_intake_refuses_hidden_truth(self):
        leaked = dict(self.observations[0], truth="low")
        with self.assertRaises(protocol.ProtocolError):
            self.agent.recommend(leaked)

    def test_unsupported_histories_go_to_review(self):
        cells = {(o["decision"],) + learners.cell(o) for o in self.observations}
        rare = [o for o in self.observations if self.agent.fit.support.get((o["decision"],) + learners.cell(o), 0)
                < self.agent.min_support]
        for obs in rare:
            self.assertEqual(self.agent.recommend(obs)["status"], "review")
        self.assertTrue(cells)

    def test_refitting_the_same_store_is_deterministic(self):
        twin = TreatmentRxResearchAgent()
        twin.store.trajectories = list(self.agent.store.trajectories)
        twin.refit()
        self.assertEqual(twin.fit.combination.weights, self.agent.fit.combination.weights)
        for obs in self.observations[:40]:
            a, b = self.agent.recommend(obs), twin.recommend(obs)
            self.assertEqual((a["status"], a["top_scored"], a["q_values"]), (b["status"], b["top_scored"], b["q_values"]))

    def test_assisted_system_messages_agree_with_its_exact_value(self):
        """Decision D5: thousands of agents exchanging real messages match the exact system value."""
        assisted = clinicians.AssistedCare(USUAL, acceptance=.9)
        cohort = Cohort(WORLD, "system", 11, 2000)
        run = run_cohort(cohort, {p.patient_id: "assisted" for p in cohort.patients}, USUAL, self.agent, assisted)
        oracle = Oracle(cohort)
        values = [oracle.true_b24(pid) for pid in run.outcomes]
        mean = sum(values) / len(values)
        sd = (sum((v - mean) ** 2 for v in values) / (len(values) - 1)) ** .5
        truth = exact.value(WORLD, exact.SystemPolicy(self.agent, assisted))
        self.assertLess(abs(mean - truth), 4 * sd / len(values) ** .5)
        followed = sum(o["source"] == "followed" for orders in run.orders.values() for o in orders)
        self.assertGreater(followed, 0, "the system must actually act on some recommendations")

    def test_contrast_basis_reproduces_the_combination(self):
        weights = tuple((n, .25) for n in learners.LEARNERS)
        combination = learners.Combination(self.agent.fit.library, weights)
        basis = learners.ContrastBasis(self.agent.fit.library, weights)
        params = basis.params(self.agent.fit.library)
        for obs in self.observations[:200]:
            via_basis = sum(l * p for l, p in zip(basis.loading(obs), params))
            self.assertAlmostEqual(via_basis, combination.contrast(obs)[0], places=12)
            self.assertAlmostEqual(combination.difference(obs), combination.contrast(obs)[0], places=12)

    def test_bootstrap_agents_use_treatmentrx_procedure(self):
        from treatmentrx.estimation.inference import BootstrapDistribution
        for interval in ("bootstrap", "bootstrap_ordinary"):
            agent = TreatmentRxResearchAgent(interval=interval, replicates=8)
            agent.store.trajectories = list(self.agent.store.trajectories)
            agent.refit()
            distribution = agent.fit.bootstrap if interval == "bootstrap" else agent.fit.bootstrap_ordinary
            self.assertIsInstance(distribution, BootstrapDistribution)
            self.assertEqual(distribution.replicates, 8)
            if interval == "bootstrap_ordinary":
                self.assertEqual(distribution.m, distribution.n)
            else:
                self.assertLessEqual(distribution.m, distribution.n)
            for obs in self.observations[:60]:
                rec = protocol.check_recommendation(agent.recommend(obs))
                self.assertEqual(rec["agent"]["interval"], interval)
                if rec["contrast"] is not None:
                    self.assertLessEqual(rec["contrast"]["lower"], rec["contrast"]["upper"])

    def test_hc3_keeps_every_estimate_and_widens_every_interval(self):
        """HC3 only rescales residuals by 1/(1 - h) >= 1, so the meat, and every contrast variance, can only grow;
        with the same estimates and wider intervals the HC3 agent can only RECOMMEND where the sandwich does."""
        hc3 = TreatmentRxResearchAgent(interval="sandwich_hc3")
        hc3.store.trajectories = list(self.agent.store.trajectories)
        hc3.refit()
        self.assertEqual(hc3.fit.combination.weights, self.agent.fit.combination.weights)
        same = learners.with_sandwich(self.agent.fit, self.agent.store.trajectories, "hc3")
        widened = 0
        for obs in self.observations[:200]:
            for name in learners.LEARNERS:
                e0, s0 = self.agent.fit.library[name].contrast(obs)
                e3, s3 = hc3.fit.library[name].contrast(obs)
                self.assertAlmostEqual(e0, e3, places=12)
                self.assertGreaterEqual(s3, s0 - 1e-12)
                self.assertAlmostEqual(s3, same.library[name].contrast(obs)[1], places=12)
                widened += s3 > s0 + 1e-9
            a, b = self.agent.recommend(obs), hc3.recommend(obs)
            self.assertEqual(a["q_values"], b["q_values"])
            if b["status"] == "recommend":
                self.assertEqual((a["status"], a["action"]), ("recommend", b["action"]))
        self.assertGreater(widened, 0)

    def test_envelope_contains_both_intervals_and_speaks_only_where_both_do(self):
        from agent_loop.treatmentrx_agent import ENVELOPE_CAVEAT
        from treatmentrx.estimation.inference import SANDWICH_INFLATION, normal_critical_value
        envelope = TreatmentRxResearchAgent(interval="envelope", replicates=8)
        envelope.store.trajectories = list(self.agent.store.trajectories)
        envelope.refit()
        ordinary = TreatmentRxResearchAgent(interval="bootstrap_ordinary", replicates=8)
        ordinary.fit, ordinary.round = envelope.fit, envelope.round
        z = normal_critical_value(.05)
        spoke = 0
        for obs in self.observations:  # it speaks rarely: 4 of these 480 points
            difference, se, low, high, caveat, conservative = envelope.interval_for(obs, .05)
            self.assertEqual((caveat, conservative), (ENVELOPE_CAVEAT, True))
            s_diff, s_se = self.agent.fit.combination.contrast(obs)
            self.assertAlmostEqual(difference, s_diff, places=12)
            self.assertLessEqual(low, s_diff - SANDWICH_INFLATION * z * s_se + 1e-12)
            self.assertGreaterEqual(high, s_diff + SANDWICH_INFLATION * z * s_se - 1e-12)
            _, _, b_low, b_high, _, _ = ordinary.interval_for(obs, .05)
            self.assertLessEqual(low, b_low)
            self.assertGreaterEqual(high, b_high)
            rec = protocol.check_recommendation(envelope.recommend(obs))
            if rec["status"] == "recommend":
                spoke += 1
                for other in (self.agent, ordinary):
                    o = other.recommend(obs)
                    self.assertEqual((o["status"], o["action"]), ("recommend", rec["action"]))
        self.assertGreater(spoke, 0, "the envelope must still speak somewhere at N = 600")

    def test_combination_grid_contains_every_single_learner(self):
        singles = self.agent.fit.single_learner_cv
        self.assertEqual(set(singles), set(learners.LEARNERS))
        self.assertGreaterEqual(self.agent.fit.cv_values[self.agent.fit.combination.weights], max(singles.values()))


class ClassValueTests(unittest.TestCase):
    def test_class_values_sum_to_the_exact_value(self):
        values = exact.class_values(WORLD, seq.SIMPLE)
        self.assertAlmostEqual(exact.total(values), exact.value(WORLD, seq.SIMPLE), places=12)

    def test_a_policy_against_itself_has_no_effect(self):
        values = exact.class_values(WORLD, seq.SIMPLE)
        effect = exact.individual_effects(values, values)
        self.assertEqual((effect["mean"], effect["share_harmed"], effect["share_helped"]), (0.0, 0.0, 0.0))

    def test_intensifying_everyone_in_the_null_world_harms_every_class(self):
        world = seq.World("S0")
        always = exact.class_values(world, seq.FixedSequence(("intensified",) * seq.DECISIONS))
        never = exact.class_values(world, seq.REFERENCE)
        effect = exact.individual_effects(always, never)
        self.assertAlmostEqual(effect["share_harmed"], 1.0)
        self.assertEqual(effect["share_helped"], 0.0)
        self.assertLess(effect["worst_class"]["effect"], 0.0)


class OptimalQTests(unittest.TestCase):
    def test_exact_q_reproduces_the_best_policy_and_its_value(self):
        """The engine breaks ties on mass-weighted values with an absolute 1e-12 margin, so at histories of
        mass around 1e-8 it calls a per-patient difference of up to 2e-4 a tie (8 of 220,224 histories in S1,
        value effect about 1e-12). Agreement is therefore checked at a material per-patient margin."""
        q = exact.optimal_q(WORLD)
        best = seq.optimal_policy(WORLD)
        disagreements = 0
        for key, values in q.items():
            if abs(values["intensified"] - values["standard"]) > 1e-3:
                choice = "intensified" if values["intensified"] > values["standard"] else "standard"
                disagreements += choice != best.table[(key[0], None, key[1], key[2])]
        self.assertEqual(disagreements, 0)
        root = 0.0
        for key, classes in seq.groups(WORLD).items():
            for s0, likelihood in seq._starts(classes).items():
                root += sum(likelihood) * max(q[(key[0], (s0,), ())].values())
        self.assertAlmostEqual(root, exact.value(WORLD, best), places=12)


class BoundaryTests(unittest.TestCase):
    """The dependency direction of the design (decision D1)."""

    ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]

    def _imports(self, folder):
        import re
        found = {}
        for path in sorted(folder.rglob("*.py")):
            for line in path.read_text(encoding="utf-8").splitlines():
                m = re.match(r"\s*(?:from|import)\s+([\w.]+)", line)
                if m:
                    found.setdefault(m.group(1), set()).add(path.name)
        return found

    def test_patient_agents_import_only_streams_and_linalg_from_treatmentrx(self):
        allowed = {"treatmentrx.simulation.population.streams", "treatmentrx.estimation.linalg"}
        used = {m for m in self._imports(self.ROOT / "patient_agents") if m.split(".")[0] == "treatmentrx"}
        self.assertLessEqual(used, allowed)
        self.assertFalse(any(m.startswith("agent_loop") for m in self._imports(self.ROOT / "patient_agents")))

    def test_treatmentrx_imports_neither_sub_project_package(self):
        used = self._imports(self.ROOT.parent / "src" / "treatmentrx")
        self.assertFalse([m for m in used if m.split(".")[0] in ("patient_agents", "agent_loop")])


class NullWorldTests(unittest.TestCase):
    def test_agent_rarely_intensifies_where_intensifying_only_harms(self):
        world = seq.World("S0")
        cohort = Cohort(world, "null", 5, 600)
        run = run_cohort(cohort, {p.patient_id: "usual" for p in cohort.patients}, USUAL)
        agent = TreatmentRxResearchAgent()
        learn_from(agent, "null", run)
        agent.refit()
        probe = Cohort(world, "null-probe", 5, 200)
        recommended_intensified = 0
        for obs in probe.observations():
            rec = agent.recommend(obs)
            recommended_intensified += rec["action"] == "intensified"
        self.assertEqual(recommended_intensified, 0, "a RECOMMEND to intensify in the null world is an error")


if __name__ == "__main__":
    unittest.main()
