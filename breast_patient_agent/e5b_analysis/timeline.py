"""Public MIMIC-IV Demo linkage check. No export of patient records or values."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
from statistics import median
import subprocess

URL = "https://physionet.org/files/mimic-iv-demo/2.2/hosp/"
TABLES = ("d_labitems", "labevents", "poe", "emar")


def fetch(table):
    return subprocess.check_output(
        ["curl", "-fsSL", "--retry", "2", "--max-time", "120", URL + table + ".csv.gz"]
    )


def rows(blob):
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
        yield from csv.DictReader(io.TextIOWrapper(stream, encoding="utf8"))


def audit(labs, orders, events):
    """Times are proxies. Restrict all links to one admission and patient."""
    reports, given = defaultdict(list), defaultdict(list)
    counts = Counter()
    for r in labs:
        if r["itemid"] != "50912":
            continue
        counts["lab_rows"] += 1
        if not all(r[k] for k in ("subject_id", "hadm_id", "charttime", "storetime")):
            counts["lab_missing_key_or_time"] += 1
            continue
        assessed, stored = (
            datetime.fromisoformat(r[k]) for k in ("charttime", "storetime")
        )
        if stored < assessed:
            counts["lab_reversed_times"] += 1
            continue
        reports[r["subject_id"], r["hadm_id"]].append((assessed, stored))
    for r in events:
        if r["event_txt"] == "Administered" and all(
            r[k] for k in ("subject_id", "hadm_id", "poe_id", "charttime")
        ):
            given[r["subject_id"], r["hadm_id"], r["poe_id"]].append(
                datetime.fromisoformat(r["charttime"])
            )
    seen = set()
    ages, delays, lags = [], [], []
    for r in orders:
        if r["order_type"] != "Medications" or r["transaction_type"] != "New":
            continue
        counts["new_medication_orders"] += 1
        key = r["subject_id"], r["hadm_id"], r["poe_id"]
        if not all(key) or not r["ordertime"]:
            counts["order_missing_key_or_time"] += 1
            continue
        if key in seen:
            raise ValueError("Duplicate new order")
        seen.add(key)
        t = datetime.fromisoformat(r["ordertime"])
        # Strictly earlier storage avoids ambiguity at equal timestamps.
        available = max(((a, s) for a, s in reports[key[:2]] if s < t), default=None)
        receipt = min((x for x in given[key] if x >= t), default=None)
        if any(x < t for x in given[key]):
            counts["orders_with_earlier_administration"] += 1
        if available:
            a, s = available
            ages.append((t - a).total_seconds() / 60)
            lags.append((s - a).total_seconds() / 60)
        if receipt:
            delays.append((receipt - t).total_seconds() / 60)
        if available and receipt:
            counts["both_links"] += 1
    return dict(
        counts=dict(counts),
        orders_in_scope=len(seen),
        orders_with_prior_lab=len(ages),
        orders_with_administration=len(delays),
        median_minutes={
            k: median(v) if v else None
            for k, v in (
                ("lab_age", ages),
                ("lab_to_storage", lags),
                ("order_to_administration", delays),
            )
        },
    )


def run():
    with ThreadPoolExecutor(4) as pool:
        data = dict(zip(TABLES, pool.map(fetch, TABLES)))
    if not any(
        (r["itemid"], r["label"], r["fluid"]) == ("50912", "Creatinine", "Blood")
        for r in rows(data["d_labitems"])
    ):
        raise ValueError("Unexpected laboratory dictionary")
    return dict(
        source=URL,
        doi="10.13026/dp1f-ex47",
        use="Hospital linkage test only. No oncology calibration.",
        hashes={k: hashlib.sha256(v).hexdigest() for k, v in data.items()},
        **audit(*(rows(data[k]) for k in TABLES[1:])),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = run()
    with args.output.open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
