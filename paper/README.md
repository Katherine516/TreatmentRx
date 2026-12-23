# TreatmentRx discussion draft • 15 December 2026

[Read the paper](main.pdf) · [Overleaf ZIP](TreatmentRx-Overleaf.zip) · [Numerical audit](review_20261215/checked_results.txt) · [Clinician discussion packet](../breast_patient_agent/docs/postoperative_v1/clinician_review.pdf)

The draft presents advice tracing, a method that divides a decision agent's benefit and harm among speaking, timing and action. The evidence is a known-answer test in four fictional patient worlds, Studies E1 and D in S1, then a trace of a second, eleven-learner agent in all four worlds. The clinical research protocol is pending review. No clinical action follows from these simulations.

## Share the manuscript

1. In Overleaf choose **New project → Existing project (.zip)** and select **TreatmentRx-Overleaf.zip** without unpacking it. See [Overleaf’s import guide](https://docs.overleaf.com/managing-projects-and-files/uploading-a-project).
2. Compile **main.tex** at the project root with **pdfLaTeX**. The project uses BibTeX. The Wiley class, bibliography style, references, figure assets and input data for the two editable plots are included.
3. Check the title page and references. Invite collaborators through the project’s Share control. Keep the research workspace and the local audit archive private.

The ZIP was tested by extraction into a clean directory. No Python, network access, simulation data or shell escape is needed on Overleaf. Its default uses vector PDFs for the two expensive plots. To edit them change `\liveplotsfalse` to `\liveplotstrue` in main.tex and edit the associated .tex or .dat file. A slower live build can exceed an account’s compile allowance. Refresh the PDFs locally after changing the plots. The E1 scatterplot is a PNG generated from fit-level results.

## Edit and verify locally

- [main.tex](main.tex) contains front matter, abstract and introduction. [authors.tex](authors.tex) contains the pending author fields.
- [Advice tracing](tracing.tex) defines the method. [build_tracing.py](build_tracing.py) writes its tables and account figure from stored results; run it before the builder if they change.
- [Methods](methods.tex), [results](results.tex), [discussion and disclosures](discussion.tex) and [exploratory work](extensions.tex) form the main paper. [Supporting material](supporting.tex) and [ensemble studies](ensemble.tex) follow the bibliography.
- From the project root, run `python3 paper/build_overleaf.py` with TeX Live and latexmk. Add `--refresh --check-live` to regenerate both plot PDFs and check both modes. The builder verifies the ZIP inventory and runs BibTeX via latexmk. It rejects undefined references, missing characters, overfull boxes and bibliography warnings before replacing the local PDF and ZIP.
- The [original review](review_20261215/REVIEW.md) examined the December 9 source at Git revision 0beaf20. Use that revision for the old paper and its table numbers.
- Names, affiliations, correspondence, funding, conflicts, contributor roles, AI disclosure and the public archive link need author verification before submission. There is no recorded clinical approval. The discussion draft has not been uploaded.

## Evidence and reproducibility

All commands below are relative to the repository root. Research code uses `PYTHONPATH=src:breast_patient_agent`. The research artifacts directory is local and ignored by Git.

| Material | Evidence and scope |
|---|---|
| S1 and workflow | [World checks](patient_world_checks.py), [worked example](worked_example.py), [architecture report](../breast_patient_agent/docs/BREAST_PATIENT_AGENT_INTERACTION_ARCHITECTURE_20261114.md) §§6–7b. Study A’s small-size and model-only comparisons were post hoc. |
| Study B | The fresh 80-cohort comparison was checked against §7b. The second raw file is missing. A future frozen reproduction would use 8807b83 and seed 20261115. |
| Study C | [Original headroom study](../docs/TERMINAL_HEADROOM_RESULTS_20261022.md), [weights](../docs/TERMINAL_STACK_LEARNING_RESULTS_20261023.md), [score audit](../docs/TERMINAL_SCORE_AUDIT_RESULTS_20261023.md), [revised criterion](../docs/TERMINAL_LOSS_STACK_RESULTS_20261208.md). [build_data.py](build_data.py) generates plot inputs from pinned summaries and optional replication records. |
| Advice tracing | [Protocol](../breast_patient_agent/docs/ADVICE_TRACING_KNOWN_ANSWER_PROTOCOL_20261215.md), [results](../breast_patient_agent/docs/ADVICE_TRACING_RESULTS_20261215.md). Seven prespecified checks on 36 planted agents. The account for the E1 agent is post hoc. |
| Second agent | [Protocol](../breast_patient_agent/docs/ADVICE_TRACING_ELEVEN_PROTOCOL_20261215.md), [results](../breast_patient_agent/docs/ADVICE_TRACING_ELEVEN_RESULTS_20261216.md). 110 cohorts, six prespecified primary contrasts. |
| Study D | [Results](../breast_patient_agent/docs/BREAST_PATIENT_AGENT_ABSTENTION_RESULTS_20261208.md), source 9397b1f. 1,000 main fits and 160 sensitivity fits. |
| Study E1 | [Protocol](../breast_patient_agent/docs/STUDY_E1_CONFIRMATION_PROTOCOL_20261212.md), [results](../breast_patient_agent/docs/STUDY_E1_CONFIRMATION_RESULTS_20261212.md), source 2a499dc. Separate 20-fit pilot and 100 confirmation fits. [Pilot threshold analysis](loss_sensitivity.py) reads the original pilot grids. [Class loss output](data/pilot_loss.csv) is separate from the confirmation. |
| Components and figure | Run `python3 paper/review_20261215/check_results.py --export` with SciPy, then `python3 paper/review_20261215/plot_tradeoff.py` with Matplotlib. Copy its e1_tradeoff.png to figures/. Component intervals and sign counts are descriptive. |
| Later exploratory work | [Timing and receipt](../breast_patient_agent/docs/FOLLOWUP_RESULTS_20261212.md), [delays](../breast_patient_agent/docs/STUDY_E4_DEVELOPMENT_RESULTS_20261212.md), [capacity](../breast_patient_agent/docs/STUDY_E5P_DEVELOPMENT_RESULTS_20261215.md), [replay and response](../breast_patient_agent/e5q/README.md) and [historical evidence supplement](../breast_patient_agent/docs/postoperative_v1/README.md). |

Run `python3 paper/build_audit.py` for a **separate local D/E1 audit archive**. It checks original source identities, D summary hash and E1 record digests. It reruns the report from the extracted files and compares the output. It includes frozen code, protocols, synthetic fit records, checksums and figure inputs for the main results. This is a record-level reproduction. It excludes pilot training grids, other studies, and package binaries. Review metadata and distribution permissions before any public release.
