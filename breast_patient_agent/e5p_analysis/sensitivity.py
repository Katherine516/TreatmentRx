"""Quantify the influence of the single input that stalled the all-group solver."""

from argparse import ArgumentParser
from pathlib import Path
from e5k.run import read
from e5m.feasibility import write
from selection_timing.snapshots import sha, atomic, digest
from .audit import require
from .recovery import MATRIX


def compare(primary, alt, out):
    file = "e5j-02-rolling-earlier.json"
    paths = [f / "blocks" / file for f in (primary, alt)]
    a, b = map(read, paths)
    for z in (a, b):
        require(
            z["checksum"] == digest(z["items"])
            and z["identity"] == a["identity"]
            and len(z["items"]) == 6,
            "Cohort checksum",
        )
    changes = []
    diff = []
    for x, y in zip(a["items"], b["items"]):
        require(all(x[k] == y[k] for k in ("stream", "vector", "rep")), "Pair")
        for m, n in zip(x["windows"], y["windows"]):
            if any(m[k] != n[k] for k in m if k not in ("seconds", "wide_seconds")):
                require(
                    (x["vector"], x["rep"], m["month"], m["window"])
                    == ("12to6", 1, 18, 3),
                    "Unexpected change",
                )
                changes.append(
                    dict(
                        vector=x["vector"],
                        rep=x["rep"],
                        month=m["month"],
                        window=m["window"],
                        policy=m["policy"],
                        retry=m["wide"],
                        fallback=n["wide"],
                        gain=m["net"],
                        incumbent=n["net"],
                        moved=m["moved"],
                        fallback_moved=n["moved"],
                    )
                )
        for policy, record in x["outcomes"].items():
            right = y["outcomes"][policy]
            for k, val in record["values"].items():
                if val != right["values"][k]:
                    diff.append(
                        dict(policy=policy, key=k, delta=val - right["values"][k])
                    )
    require(
        sorted(r["policy"] for r in changes) == ["CW", "DCW"],
        "Expected paired recovery",
    )
    out.mkdir(exist_ok=False, parents=True)
    write(out / "windows.csv", changes)
    atomic(
        out / "audit.json",
        dict(
            source=sha(paths[0]),
            alternative=sha(paths[1]),
            matrix=MATRIX,
            code={
                f: sha(Path(__file__).with_name(f))
                for f in ("replay.py", "recovery.py", "sensitivity.py")
            },
            differences=diff,
            results=sha(out / "windows.csv"),
        ),
    )
    print("Changed outcome fields", len(diff))


if __name__ == "__main__":
    p = ArgumentParser()
    for k in ("primary", "alt", "out"):
        p.add_argument(k, type=Path)
    compare(**vars(p.parse_args()))
