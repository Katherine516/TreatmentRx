"""Print the worked patient in Table 2 of the paper (deterministic; world S1, fictional).

    PYTHONPATH=src:breast_patient_agent python3 paper/worked_example.py

The agent is trained on replicate 0 of Study A at N = 4,000. The patient was chosen
because the case shows a recommendation followed, one declined, and an abstention.
"""
from __future__ import annotations

from agent_loop import clinicians
from agent_loop.environment import Cohort, Oracle
from agent_loop.treatmentrx_agent import TreatmentRxResearchAgent
from agent_loop.workflow import learn_from, run_cohort
from patient_agents import sequential as seq
from treatmentrx.domain import CareGoal

SEED, PATIENT = 20261114, "P-00034"


def main():
    world, usual = seq.World("S1"), clinicians.UsualCare()
    past = Cohort(world, "replicate-4000-0", SEED, 4000)
    agent = TreatmentRxResearchAgent(care_goal=CareGoal.INDUCTION, interval="sandwich")
    learn_from(agent, "h", run_cohort(past, {p.patient_id: "usual" for p in past.patients}, usual))
    agent.refit()
    new = Cohort(world, "paper-example", SEED, 200)
    run = run_cohort(new, {p.patient_id: "assisted" for p in new.patients}, usual, agent,
                     clinicians.AssistedCare(usual, .9))
    oracle = Oracle(new)
    patient = next(p for p in new.patients if p.patient_id == PATIENT)
    print(patient.persona, oracle.traits(PATIENT))
    for rec, order, (d, f) in zip(run.recommendations[PATIENT], run.orders[PATIENT], patient.states):
        print("disease", d, "function", f, "|", rec["card"], "|", order["action"], order["source"],
              round(order["propensity"], 3))
    print("final state", patient.states[-1], "benefit", round(oracle.true_b24(PATIENT), 3),
          "measured", round(run.outcomes[PATIENT]["b24"], 3))


if __name__ == "__main__":
    main()
