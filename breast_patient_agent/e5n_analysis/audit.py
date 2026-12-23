"""Check all E5n recorded windows, control accounting and pairing."""

from e4_analysis.report import verify
from e5k.experiment import REPS, TEST, COUNTS, MARGINAL
from e5k.run import read, label
from e5l.run import tasks
from e5l_analysis.audit import close, flow, GROUPS, VISITS
from e5n.experiment import NEW
from e5n.run import inputs
from .replay import valid
from selection_timing.snapshots import digest, sha


def check(draw, n, rule, service):
    arms = draw["arms"]
    verify(set(arms) == {"DDD", "HHH", "A", rule}, "Schedules")
    for name, item in arms.items():
        sub = item["groups"]
        verify(set(sub) == set(MARGINAL), "Marginal levels")
        prior = {g: 0 for g in GROUPS}
        for t, m in enumerate(VISITS):
            row = item["visits"][m]
            for key in ("request", "local"):
                verify(sum(v[key] for v in row.values()) == COUNTS[t], "Budget")
            for g, size in (("slow", n), ("other", TEST - n)):
                flow(row[g], size, prior[g], name[0])
                prior[g] += row[g]["first"]
                if t == 0:
                    ctrl = arms["DDD"]["visits"][m][g]
                    verify(
                        row[g]["eligible"] == ctrl["eligible"]
                        and row[g]["local"] == ctrl["request"],
                        "First list",
                    )
            if name != rule:
                continue
            logs = draw["allocation"][t]
            windows = 10 if service == "rolling" else 1
            verify(len(logs) == windows, "Windows")
            for j, w in enumerate(logs):
                valid(dict(w, rule=rule))
                k = COUNTS[t] // windows + int(j < COUNTS[t] % windows)
                verify(
                    w["quota"] == k
                    and 0 <= w["moved"] <= k <= w["eligible"]
                    and w["margin_moves"] == 0
                    and w["changed"] + w["fallback"] == w["flexible"]
                    and (w["moved"] > 0) == (w["changed"] > 0)
                    and min(
                        w[x] for x in ("net", "reduction", "function", "prevention")
                    )
                    >= -2e-9,
                    "Window constraints",
                )
                band = [w[f"band{b}"] for b in range(4)]
                close(sum(band), w["reduction"])
                verify(
                    sum(p < -1e-10 for p in band) == w["negative_bands"]
                    and (rule != "NB" or min(band) >= -1e-10),
                    "Band guard",
                )
            for a, b in (
                ("moved", "added"),
                ("moved", "removed"),
                ("eligible", "eligible"),
            ):
                verify(
                    sum(w[a] for w in logs) == sum(v[b] for v in row.values()),
                    "Visit accounting",
                )
        for g, size in (("slow", n), ("other", TEST - n)):
            s = sub[GROUPS[g]]
            visits = item["visits"].values()
            close(prior[g] / size, s["any_request"])
            close(sum(r[g]["request"] for r in visits) / size, s["request"])
            initial = s["advanced"] - sum(r[g]["onset"] for r in visits) / size
            ctrl = arms["DDD"]
            close(
                initial,
                ctrl["groups"][GROUPS[g]]["advanced"]
                - sum(r[g]["onset"] for r in ctrl["visits"].values()) / size,
            )
        for k in ("advanced", "persistent", "value", "any_request"):
            close(
                item["summary"][k],
                (sub[GROUPS["slow"]][k] * n + sub[GROUPS["other"]][k] * (TEST - n))
                / TEST,
            )
        onset = sum(x["onset"] for r in item["visits"].values() for x in r.values())
        close(item["summary"]["onset_6"] + onset / TEST, item["summary"]["advanced"])


def initial(draw):
    return [
        {k: v for k, v in z.items() if k != "seconds"} for z in draw["allocation"][0]
    ]


def load(raw, archives):
    launch = read(raw / "launch.json")
    end = read(raw / "completed.json")
    params = inputs(archives, True)
    rule = params["selected"]
    verify(
        launch["inputs"] == params
        and launch["identity"] == end["identity"] == digest(params)
        and sha(raw / "launch.json") == end["launch_sha"],
        "Study lock",
    )
    expected = {label(*task) + ".json" for task in tasks(True)}
    verify(
        expected
        == set(end["records"])
        == {p.name for p in (raw / "blocks").glob("*.json")},
        "Block inventory",
    )
    seen = set()
    paired = {}
    rows = []
    for src, i, svc in tasks(True):
        k = label(src, i, svc)
        p = raw / "blocks" / (k + ".json")
        r = read(p)
        verify(
            sha(p) == end["records"][p.name]
            and r["identity"] == end["identity"]
            and (
                r["key"],
                r["source"],
                r["block"],
                r["seed"],
                r["service"],
                r["selected"],
            )
            == (k, src, i, NEW + 1000 * i, svc, rule)
            and 0 < r["slow"] < TEST
            and len(r["draws"]) == REPS
            and digest(r["draws"]) == r["checksum"],
            "Block integrity",
        )
        for j, d in enumerate(r["draws"]):
            verify(
                d["rep"] == j
                and all(
                    x["initial"] == r["draws"][0]["arms"][a]["initial"]
                    for a, x in d["arms"].items()
                )
                and initial(d) == initial(r["draws"][0]),
                "Fixed initial decision",
            )
            if (i, j) not in paired:
                verify(d["stream"] not in seen, "Draw reuse")
                seen.add(d["stream"])
                paired[i, j] = (d["stream"], r["slow"])
            verify(paired[i, j] == (d["stream"], r["slow"]), "Service pairing")
            check(d, r["slow"], rule, svc)
        rows.append(r)
    return rows, launch, end
