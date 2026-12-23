"""Full-size implementation fixtures, never used to select the study method."""
from pathlib import Path
from treatmentrx.feedback.terminal_mechanism import run


if __name__ == "__main__":
    root = Path("artifacts/terminal_mechanism_fixture_20261018")
    base = dict(phase="fixture", n=1000, replicates=1, evaluation_n=3000,
                reference_draws=4096, reference_tolerance=.03,
                outer_folds=3, inner_folds=3, random_draws=32)
    for kind, world in (("mechanism", "complementary"), ("nested", "stage_specialists")):
        result = run(root/kind, dict(base, kind=kind, worlds=[world]), 1)
        print(kind, "complete", result["complete"], "qualified", result["numerical_pass"], flush=True)
        if not result["numerical_pass"]:
            raise RuntimeError("Implementation fixture failed; do not freeze")
