"""Post hoc predicted changes on identical archived T queues, stratified by grid fallback."""

import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(folder, old, replay):
    audit = json.loads((folder / "audit.json").read_text())
    archived = json.loads((folder.parent / "e5e/audit.json").read_text())
    if sha(old / "completed.json") != audit["replay_launch"]["predecessor_sha"]:
        raise ValueError("Incorrect predecessor")
    pairs = {}
    for name, h in audit["replay_completed"]["records"].items():
        path = replay / "blocks" / name
        key = name.replace("e5f-", "e5e-")
        prior = old / "blocks" / key
        if sha(path) != h or sha(prior) != archived["completed"]["records"][key]:
            raise ValueError("Changed source")
        cells = json.loads(path.read_text())["result"]["cells"]
        original = json.loads(prior.read_text())["result"]["scenarios"]["base"]["T"][
            "queues"
        ]
        for t, m in enumerate((6, 12)):
            grid = {x["cell"]: x for x in original[t][0]["cells"]}
            for r in cells:
                if r["month"] != m or "search" not in r:
                    continue
                g = grid[r["cell"]]
                if any(
                    r[k] != g[k] for k in ("quota", "ranking", "eligible", "target")
                ):
                    raise ValueError("Different queues")
                pairs.setdefault((m, g["ranking"] is None), []).append((r, g))
    table = []
    for (month, fallback), data in sorted(pairs.items()):
        for k in ("net", "reduction", "function", "prevention"):
            diffs = [r[k] - g[k] for r, g in data]
            table.append(
                dict(
                    month=month,
                    grid_fallback=fallback,
                    metric=k,
                    cells=len(data),
                    grid_total=sum(g[k] for _, g in data),
                    verified_total=sum(r[k] for r, _ in data),
                    difference=sum(diffs),
                    smaller=sum(x < -1e-10 for x in diffs),
                    larger=sum(x > 1e-10 for x in diffs),
                )
            )
    return table


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "old", "replay"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    table = compare(args.folder, args.old, args.replay)
    out = args.folder / "exploratory"
    out.mkdir(exist_ok=False)
    path = out / "tradeoffs.csv"
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    meta = dict(
        source=sha(args.folder / "audit.json"),
        prior=sha(args.folder.parent / "e5e/audit.json"),
        script=sha(Path(__file__)),
        table=sha(path),
    )
    (out / "audit.json").write_text(json.dumps(meta, indent=2) + "\n")
