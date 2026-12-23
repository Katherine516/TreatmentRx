"""One historical decision, four aggregate cells. No individual treatment contrasts."""

import csv
import hashlib
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "k_v1.json"
OUT = HERE.parent / "docs/postoperative_v1"


def check(cfg):
    if (
        cfg["clinical_use"] is not False
        or cfg["status"] != "research_only_pending_review"
        or cfg["fit_month"] != 36
        or cfg["endpoint"] != "invasive_disease_free_survival"
        or cfg["time_origin"] != "randomization"
    ):
        raise ValueError("Historical research model only")
    data = cfg["reported_subgroup_km"]
    if set(data) != {"trastuzumab", "T-DM1"}:
        raise ValueError("Unexpected historical arms")
    for cells in data.values():
        if (
            set(cells) != {"HR_negative", "HR_positive"}
            or sum(x["n"] for x in cells.values()) != 743
        ):
            raise ValueError("Subgroup denominators")
        if not all(0 < x["s36"] < 1 and x["n"] > 0 for x in cells.values()):
            raise ValueError("Invalid survival")


def survival(s36, shape, months):
    if not (
        0 < s36 < 1
        and np.isfinite(shape)
        and shape > 0
        and np.all(np.asarray(months) >= 0)
    ):
        raise ValueError("Invalid curve")
    return np.exp(np.log(s36) * (np.asarray(months) / 36.0) ** shape)


def simulate(cfg):
    check(cfg)
    a = cfg["assumed"]
    times = a["months"]
    n = a["simulated_per_cell"]
    streams = np.random.SeedSequence(a["seed"]).spawn(4)
    for j, (arm, cells) in enumerate(sorted(cfg["reported_subgroup_km"].items())):
        for i, (group, cell) in enumerate(sorted(cells.items())):
            # Independent draws by arm and HR group. Reuse only across shape assumptions.
            draw = np.random.default_rng(streams[2 * j + i]).exponential(size=n)
            s36 = cell["s36"]
            for shape in a["weibull_shapes"]:
                s = survival(s36, shape, times)
                event_month = 36.0 * (draw / (-np.log(s36))) ** (1 / shape)
                for m, p in zip(times, s):
                    empirical = np.mean(event_month > m)
                    se = np.sqrt(p * (1 - p) / n)
                    if abs(empirical - p) > 6 * se:
                        raise ArithmeticError("Check sampling")
                    yield dict(
                        arm=arm,
                        group=group,
                        trial_n=cell["n"],
                        shape=shape,
                        month=m,
                        role="calibration" if m == 36 else "scenario",
                        idfs=p,
                        simulated=empirical,
                        mcse=se,
                    )


def compare(cfg, rows):
    for arm, obs in cfg["reported_all_hr_comparison_only"].items():
        for k in cfg["assumed"]["weibull_shapes"]:
            for time, target in obs.items():
                matched = [
                    z
                    for z in rows
                    if z["arm"] == arm and z["shape"] == k and z["month"] == int(time)
                ]
                if len(matched) != 2:
                    raise ValueError("Missing cells")
                mixture = sum(z["trial_n"] * z["idfs"] for z in matched) / 743
                yield dict(
                    arm=arm,
                    shape=k,
                    month=int(time),
                    weighted_idfs=mixture,
                    reported_all_hr=target,
                    error_pp=100 * (mixture - target),
                )


def write(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for row in rows:
            w.writerow(
                {k: round(v, 10) if isinstance(v, float) else v for k, v in row.items()}
            )


def main():
    cfg = json.loads(CONFIG.read_text())
    rows = list(simulate(cfg))
    summary = list(compare(cfg, rows))
    OUT.mkdir(exist_ok=True, parents=True)
    write(OUT / "scenarios.csv", rows)
    write(OUT / "overall_checks.csv", summary)
    files = [CONFIG, Path(__file__), OUT / "scenarios.csv", OUT / "overall_checks.csv"]
    (OUT / "audit.json").write_text(
        json.dumps(
            {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
            indent=2,
        )
        + "\n"
    )
    print(
        "Maximum absolute Monte Carlo error",
        max(abs(x["idfs"] - x["simulated"]) for x in rows),
    )


if __name__ == "__main__":
    main()
