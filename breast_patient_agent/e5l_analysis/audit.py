"""Reconcile every group and visit on the stored paired trajectories."""

from __future__ import annotations

from e4_analysis.report import verify
from e5k.experiment import COUNTS, MARGINAL, REPS, SEEDS, TEST
from e5k.run import label, read
from e5l.experiment import ARMS, CONTROLS, NEW
from e5l.run import inputs, tasks
from selection_timing.snapshots import digest, sha

VISITS = ("6", "12", "18")
GROUPS = {"slow": "slow_recovery=1", "other": "slow_recovery=0"}


def close(x, y):
    verify(abs(x - y) < 1e-10, "Inconsistent totals")


def flow(x, n, prior, rule):
    verify(
        all(v >= 0 for v in x.values()) and x["prior"] == prior,
        "Counts or request history",
    )
    q = x["request"]
    verify(
        q
        == x["first"] + x["repeat"]
        == x["failed"] + x["complete"] + x["wait_event"]
        == x["local"] + x["added"] - x["removed"]
        == x["requested_missing"] + x["requested_recent"] + x["requested_old_observed"]
        and x["local"] == x["local_first"] + x["local_repeat"]
        and x["first"] <= n - prior
        and x["repeat"] <= prior
        and x["order_change"] <= x["updated"] <= x["complete"]
        and x["correct"] <= x["complete"]
        and x["wait_event"] <= x["onset"]
        and 0 < q <= x["eligible"] <= n
        and 0 < x["local"] <= x["eligible"]
        and x["age_sum"] <= 180 * q
        and (rule != "D" or x["added"] == x["removed"] == 0),
        "Visit accounting",
    )


def check_draw(draw, slow, selected, old=None):
    arms = draw["arms"]
    verify(
        set(arms) == set(ARMS if not selected else ("DDD", "HHH", selected)),
        "Incomplete arm set",
    )
    prefixes = {}
    n = {"slow": slow, "other": TEST - slow}
    for a, item in arms.items():
        summary = item["summary"]
        sub = item["groups"]
        verify(set(sub) == set(MARGINAL), "Marginal levels")
        if old and a in CONTROLS:
            ctrl = old["results"][CONTROLS[a]]
            verify(
                all(summary[k] == ctrl[k] for k in summary) and sub == ctrl["groups"],
                "Archived totals",
            )
        prior = {"slow": 0, "other": 0}
        for t, m in enumerate(VISITS):
            row = item["visits"][m]
            verify(row == prefixes.setdefault(a[: t + 1], row), "Changed prefix")
            for k in ("request", "local"):
                verify(sum(x[k] for x in row.values()) == COUNTS[t], "Window quota")
            for g in GROUPS:
                x = row[g]
                flow(x, n[g], prior[g], a[t])
                prior[g] += x["first"]
                d = (
                    arms[a[:t] + "D" + a[t + 1 :]]["visits"][m][g]
                    if not selected
                    else None
                )
                if d:
                    verify(
                        d["eligible"] == x["eligible"]
                        and d["request"] == x["local"]
                        and d["first"] == x["local_first"]
                        and d["age_sum"] == x["local_age_sum"],
                        "Different local D",
                    )
        for g, key in GROUPS.items():
            close(prior[g] / n[g], sub[key]["any_request"])
            close(
                sum(item["visits"][m][g]["request"] for m in VISITS) / n[g],
                sub[key]["request"],
            )
        for k in ("value", "advanced", "persistent", "any_request"):
            close(
                sum(n[g] * sub[key][k] for g, key in GROUPS.items()) / TEST, summary[k]
            )
        onset = sum(
            x["onset"] for visit in item["visits"].values() for x in visit.values()
        )
        close(summary["onset_6"] + onset / TEST, summary["advanced"])
        close(summary["onset_6"], arms["DDD"]["summary"]["onset_6"])
    if selected:
        t = selected.index("D")
        for g in GROUPS:
            x = arms["HHH"]["visits"][VISITS[t]][g]
            d = arms[selected]["visits"][VISITS[t]][g]
            verify(
                x["eligible"] == d["eligible"]
                and x["local"] == d["request"]
                and x["local_first"] == d["first"],
                "Fresh substitution",
            )


def load(raw, archives):
    launch = read(raw / "launch.json")
    end = read(raw / "completed.json")
    selected = launch["inputs"]["selected"]
    fresh = selected is not None
    verify(
        launch["inputs"] == inputs(archives, fresh)
        and launch["identity"] == end["identity"] == digest(launch["inputs"])
        and end["launch_sha"] == sha(raw / "launch.json"),
        "Changed inputs",
    )
    expected = {label(*t) + ".json" for t in tasks(fresh)}
    verify(
        expected
        == set(end["records"])
        == {f.name for f in (raw / "blocks").glob("*.json")},
        "Files",
    )
    paired = {}
    seen = set()
    rows = []
    for source, i, service in tasks(fresh):
        key = label(source, i, service)
        path = raw / "blocks" / (key + ".json")
        row = read(path)
        seed = (NEW if fresh else SEEDS[source]) + i * 1000
        verify(
            sha(path) == end["records"][path.name]
            and row["identity"] == end["identity"]
            and (
                row["source"],
                row["block"],
                row["service"],
                row["key"],
                row["seed"],
                row["selected"],
            )
            == (source, i, service, key, seed, selected)
            and 0 < row["slow"] < TEST
            and len(row["draws"]) == REPS
            and row["checksum"] == digest(row["draws"]),
            "Block mismatch",
        )
        old = (
            None
            if fresh
            else read(archives / "study-e5k-dev-v1" / "blocks" / path.name)
        )
        for rep, draw in enumerate(row["draws"]):
            prior = old["draws"][rep] if old else None
            verify(
                rep == draw["rep"] and (not old or prior["stream"] == draw["stream"]),
                "Stream identity",
            )
            ident = seed, rep
            if ident not in paired:
                verify(draw["stream"] not in seen, "Reused random draw")
                seen.add(draw["stream"])
                paired[ident] = draw["stream"], row["slow"]
            verify(paired[ident] == (draw["stream"], row["slow"]), "Unpaired services")
            check_draw(draw, row["slow"], selected, prior)
        rows.append(row)
    return rows, launch, end
