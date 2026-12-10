# TreatmentRx stage paper

Working draft in the Wiley `wiley-article` template, December 2026. Simulation
only; no clinical claim. Read [main.pdf](main.pdf); edit [main.tex](main.tex).

```bash
latexmk -pdf main.tex        # run inside paper/
```

## Still to be filled in by the authors

Names, affiliations, correspondence, funding, conflict of interest,
acknowledgements, the AI-assistance wording the journal requires, and a public
archive link. Placeholders are in square brackets.

## Where each number comes from

| Paper | Source |
| --- | --- |
| Patient world; Section 5.1, Table 4, "what it learned" in Section 5.2 | `patient_world_checks.py --agent` (deterministic); tuning rounds in `breast_patient_agent/docs/BREAST_PATIENT_AGENT_FOUR_DECISION_DRAFT_20261030.md` |
| A closed loop; Table 5, Figure 4 | `breast_patient_agent/docs/BREAST_PATIENT_AGENT_INTERACTION_ARCHITECTURE_20261114.md`, Section 6 (single full run) and Section 7; per-cohort values in `data/loop.dat` from a deterministic rerun |
| B intervals; Table 7 | Same document, Section 7b. The bootstrap-to-sandwich widths in the text are from Section 7a |
| C1 ceiling; Figure 5, Table 8 column 1 | `artifacts/terminal-headroom-v1/summary.json`; `docs/TERMINAL_HEADROOM_RESULTS_20261022.md` and its amendment |
| C2 learned weights; Figure 5, Table 8 | `artifacts/terminal-stack-learning-v1/summary.json`; `docs/TERMINAL_STACK_LEARNING_RESULTS_20261023.md`. The 12-39% is `realized_fraction_of_screen_headroom`, whose comparator is the learner truly best in each dataset. Mean weights are `groups[world].weights.mean_weight` |
| C3 audit; Table 9 | `docs/TERMINAL_SCORE_AUDIT_RESULTS_20261023.md` |
| C4 revised criterion; Table 10 | `artifacts/terminal-loss-stack-v1/summary.json` and its records; `docs/TERMINAL_LOSS_STACK_RESULTS_20261208.md`; wording rules in `docs/TERMINAL_LOSS_STACK_READING_20261208.md` |
| D abstention; Table 6, Sections 5.4 and 5.5 | `artifacts/agent-loop-abstention-v1/summary.json` and its records; `breast_patient_agent/docs/BREAST_PATIENT_AGENT_ABSTENTION_RESULTS_20261208.md`; wording rules in `..._ABSTENTION_READING_20261208.md` |
| Standard error of about 0.09, Section 5.6 | sqrt((0.25 x (2 + 4 + 8 + 16) + 1) / 1000): visit noise 0.5^2 times the squared matching weights, plus baseline variance 1 |
| Agent logic (Sections 2 and 3, Figures 1 to 3) | `src/treatmentrx/decision/`, `src/treatmentrx/estimation/inference.py` (intervals and the 1.25 factor), `breast_patient_agent/agent_loop/`, `breast_patient_agent/patient_agents/{persona,world,sequential}.py` |
| Factors 1.20 and 1.37, Section 2.5 | 1/0.83 and 1/0.73, Section 7b of the architecture document |
| Worked example; Table 2 | `worked_example.py` (deterministic) |
| Learner settings; Table 12 | `src/treatmentrx/estimation/terminal_{ensemble,headroom}.py`, `breast_patient_agent/agent_loop/learners.py` |
| Section 6, Appendix E | `docs/TERMINAL_LOSS_STACK_PROTOCOL_20261116.md`, `docs/TERMINAL_LOSS_STACK_READING_20261208.md`, `docs/TERMINAL_CONFOUNDING_PROTOCOL_20261207.md`, `breast_patient_agent/docs/BREAST_PATIENT_AGENT_EVIDENCE_AND_DATA_PLAN_20261112.md` |

Study letters changed on 2026-12-08, when the paper was reordered around the
system: the closed loop was B and is now A, the intervals were C and are now B,
and combining learners was A and is now C. The earlier version is in
`artifacts/paper-backups/2026-12-08-before-system-first/`.

The model-alone comparison ("model followed without abstention") is new to this
paper and post hoc. It is computed from `data/loop.dat`.

`build_data.py` writes `data/`. It pins the artifact hashes. Tables 6 and 10
is not built by it.
