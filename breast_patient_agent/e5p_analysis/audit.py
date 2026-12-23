"""Window, outcome and archive reconciliation for E5p."""

from collections import defaultdict
from e5k.run import read, label
from e5k.experiment import TEST, SEEDS
from e5l.run import tasks
from e5p.run import inputs, FAMILIES, AUDIT, OLD
from e5p.policy import QUOTAS, ARMS, seeds
from selection_timing.snapshots import sha, digest


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def close(x, y):
    require(abs(x - y) < 1e-9, f"{x} != {y}")


def check_outcomes(result, n, quota):
    require(0 < n < TEST, "Group denominators")
    for k, x in result.items():
        if not k.startswith(("slow_", "other_")):
            close(
                x, (n * result["slow_" + k] + (TEST - n) * result["other_" + k]) / TEST
            )
    for p in ("", "slow_", "other_"):

        def get(k):
            return result[p + k]

        close(get("any_request"), sum(get(f"first_{m}") for m in (6, 12, 18)))
        close(get("request"), sum(get(f"request_{m}") for m in (6, 12, 18)))
        close(get("repeat_6"), 0)
        require(
            0
            <= get("onset_6")
            <= get("advanced_12")
            <= get("advanced_18")
            <= get("advanced")
            <= 1,
            "Progression history",
        )
        require(
            0 <= get("repeated") <= get("any_request") <= 1
            and 0 <= get("persistent") <= 1,
            "Reach",
        )
        for m, k in zip((6, 12, 18), quota):
            close(get(f"request_{m}"), get(f"first_{m}") + get(f"repeat_{m}"))
            if not p:
                close(get(f"request_{m}") * TEST, k)
    close(result["request"], 0.5)


def check_windows(z, nwin, quota):
    expected = {
        (a, t * 6, j)
        for a in ("CW", "DCW")
        for t in (1, 2, 3)
        if t != 1 or (a == "CW" and z["rep"] == 0)
        for j in range(nwin)
    }
    require(
        len(expected) == len(z["windows"])
        and expected == {(r["policy"], r["month"], r["window"]) for r in z["windows"]},
        "Window coverage",
    )
    for r in z["windows"]:
        k, b = divmod(quota[r["month"] // 6 - 1], nwin)
        require(
            r["quota"] == k + (r["window"] < b)
            and r["arm"] == "CW"
            and 0 <= r["moved"] <= r["quota"],
            "Quota",
        )
        require(
            r["margin_moves"] == r["negative_bands"] == 0
            and min(r["band" + str(j)] for j in range(4)) >= -1e-10,
            "Bands",
        )
        close(sum(r["band" + str(j)] for j in range(4)), r["reduction"])
        require(
            min(r[k] for k in ("net", "function", "reduction", "prevention")) >= -2e-9
            and r["restricted"] - 1e-9 <= r["net"] <= r["upper"] + 1e-7,
            "Bounds",
        )
        close(r["net"], r["cw_corrected"])
        close(r["original"], r["cw_local"])


def collect(archives, raw):
    start = read(raw / "launch.json")
    end = read(raw / "completed.json")
    identity = digest(start["inputs"])
    require(
        start["inputs"] == inputs(archives)
        and start["identity"] == identity == end["identity"]
        and sha(raw / "launch.json") == end["launch"],
        "Lock",
    )
    expected = {label(*x) + "-" + f + ".json" for x in tasks(False) for f in FAMILIES}
    require(
        expected
        == set(end["records"])
        == {p.name for p in (raw / "blocks").glob("*.json")},
        "Replay files",
    )
    records = defaultdict(list)
    old = read(AUDIT)["completed"]["records"]
    streams = {}
    denominators = {}
    for s, i, v in tasks(False):
        stem = label(s, i, v)
        prior = archives / OLD / "blocks" / (stem + ".json")
        require(sha(prior) == old[prior.name], "E5o source")
        original = read(prior)
        headers = dict(source=s, block=i, service=v)
        first = {}
        for f, vectors in FAMILIES.items():
            file = raw / "blocks" / (stem + "-" + f + ".json")
            data = read(file)
            n = data["slow"]
            require(
                sha(file) == end["records"][file.name]
                and digest(data["items"]) == data["checksum"]
                and data["identity"] == identity,
                "Checksum",
            )
            require(
                (s, i, v, SEEDS[s] + i * 1000)
                == tuple(data[k] for k in ("source", "block", "service", "seed"))
                and data["refits"] == list(seeds(s, i))
                and denominators.setdefault((s, i), n) == n,
                "Cohort",
            )
            require(
                [(z["vector"], z["rep"]) for z in data["items"]]
                == [(a, r) for a in vectors for r in range(3)],
                "Design",
            )
            for z in data["items"]:
                vec, rep = z["vector"], z["rep"]
                quota = QUOTAS[vec]
                ref = original["draws"][rep]
                require(
                    z["stream"]
                    == ref["stream"]
                    == streams.setdefault((s, i, rep), z["stream"]),
                    "Common draws",
                )
                tags = dict(**headers, vector=vec, rep=rep)
                check_windows(z, 10 if v == "rolling" else 1, quota)
                records["windows"].extend(dict(**tags, **r) for r in z["windows"])
                for a in ARMS:
                    outcome = z["outcomes"][a]
                    require(
                        first.setdefault((a, quota[0]), outcome["first"])
                        == outcome["first"],
                        "First requests",
                    )
                    values = outcome["values"]
                    check_outcomes(values, n, quota)
                    close(values["onset_6"], ref["results"]["DDD"]["onset_6"])
                    if vec == "equal" and a != "DCW":
                        for k, x in ref["results"][a].items():
                            if k in values:
                                close(x, values[k])
                    if a == "DCW":
                        require(outcome["first"] == first["DDD", quota[0]], "D prefix")
                        for prefix in ("", "slow_", "other_"):
                            close(
                                values[prefix + "advanced_12"],
                                z["outcomes"]["DDD"]["values"][prefix + "advanced_12"],
                            )
                    records["results"].append(dict(**tags, policy=a, slow=n, **values))
                if vec == "equal":
                    records["ow"].append(
                        dict(**tags, policy="OW", slow=n, **ref["results"]["OW"])
                    )
    require(
        len(set(streams.values())) == 120 and len(denominators) == 40, "Distinct seeds"
    )
    return records
