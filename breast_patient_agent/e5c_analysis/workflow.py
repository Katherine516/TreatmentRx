"""Single-site, one assessment type. Local timing audit, with no patient-level output."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import median

FIELDS = {
    "windows": "window,cutoff,slots",
    "reports": "patient,report,assessed,visible",
    "decisions": "patient,decision,window,arrival,deadline,urgency,decided,ordered,received,request_status,requested,repeated,released,extra_visits,reference_agrees",
}


def load(folder, table):
    with (folder / (table + ".csv")).open(newline="") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != FIELDS[table].split(","):
            raise ValueError("Invalid columns in " + table)
        for i, row in enumerate(rows, 2):
            if None in row or None in row.values():
                raise ValueError(f"Malformed {table} row {i}")
            yield {k: v.strip() for k, v in row.items()}


def number(row, key, optional=False):
    if optional and row[key] == "":
        return None
    if not row[key].isascii() or not row[key].isdigit():
        raise ValueError("Expected nonnegative integer for " + key)
    return int(row[key])


def distinct(seen, key):
    if not all(key) or key in seen:
        raise ValueError("Missing or duplicate identifier")
    seen.add(key)


def audit(folder):
    windows = {}
    seen = set()
    for r in load(folder, "windows"):
        distinct(seen, (r["window"],))
        windows[r["window"]] = number(r, "cutoff"), number(r, "slots")
    if not windows:
        raise ValueError("No service windows")
    reports = defaultdict(list)
    seen = set()
    for r in load(folder, "reports"):
        distinct(seen, (r["patient"], r["report"]))
        assessed = number(r, "assessed")
        visible = number(r, "visible", True)
        if visible is not None and visible < assessed:
            raise ValueError("Report released before assessment")
        reports[r["patient"]].append((assessed, visible))
    c = Counter()
    samples = defaultdict(list)
    arrivals = Counter()
    seen = set()
    for r in load(folder, "decisions"):
        patient, window = r["patient"], r["window"]
        distinct(seen, (patient, r["decision"]))
        if window not in windows or r["urgency"] not in (
            "urgent",
            "mandatory",
            "discretionary",
        ):
            raise ValueError("Unclassified window or urgency")
        cutoff, _ = windows[window]
        arrival, deadline, decision = [
            number(r, k) for k in ("arrival", "deadline", "decided")
        ]
        order, receipt, request, repeat, release, extra, agreement = [
            number(r, k, True)
            for k in (
                "ordered",
                "received",
                "requested",
                "repeated",
                "released",
                "extra_visits",
                "reference_agrees",
            )
        ]
        if (
            arrival > deadline
            or arrival > decision
            or (order is not None and order < decision)
            or (receipt is not None and (order is None or receipt < order))
        ):
            raise ValueError("Invalid decision, order or receipt chronology")
        status = r["request_status"]
        if status not in ("none", "failed", "pending", "complete", "unknown"):
            raise ValueError("Unknown request status code")
        if status in ("none", "unknown"):
            if any(v is not None for v in (request, repeat, release, extra, agreement)):
                raise ValueError("Unlinked repeat data")
        elif request is None or not arrival <= request <= decision:
            raise ValueError("Missing or ill-timed request")
        if repeat is not None and repeat < request:
            raise ValueError("Assessment before request")
        if (status == "complete") != (release is not None) or (
            release is not None and (repeat is None or release < repeat)
        ):
            raise ValueError("Invalid repeat availability")
        if agreement is not None and (agreement not in (0, 1) or status != "complete"):
            raise ValueError("Invalid reference comparison")
        c["decisions"] += 1
        c["decisions_after_deadline"] += decision > deadline
        c["orders"] += order is not None
        c["documented_receipts"] += receipt is not None
        if receipt is not None:
            samples["order_to_receipt"].append(receipt - order)
        if r["urgency"] != "discretionary":
            c["outside_discretionary_queue"] += 1
            continue
        c["discretionary"] += 1
        c["status_" + status] += 1
        if request is not None:
            c["known_requests"] += 1
            c["extra_visit_observed"] += extra is not None
            c["total_extra_visits"] += extra or 0
        if release is not None:
            samples["request_to_release"].append(release - request)
            c["completed_before_decision_and_deadline"] += release < min(
                deadline, decision
            )
            c["adjudicated"] += agreement is not None
            c["discordant"] += agreement == 0
        # Observable at the allocation cutoff. No receipt, result or decision
        # outcome can give a late arrival access to an earlier window.
        if (
            arrival > cutoff
            or cutoff >= deadline
            or decision <= cutoff
            or (request is not None and request < cutoff)
        ):
            c["off_window"] += 1
            continue
        arrivals[window] += 1
        available = [a for a, v in reports[patient] if v is not None and v < cutoff]
        if available:
            samples["visible_assessment_age"].append(cutoff - max(available))
        else:
            c["no_visible_report"] += 1
    if not c["decisions"]:
        raise ValueError("No decisions")
    for w, (_, slots) in windows.items():
        c["slots"] += slots
        c["in_window"] += arrivals[w]
        c["excess_demand"] += max(0, arrivals[w] - slots)
        c["unused_if_all_eligible"] += max(0, slots - arrivals[w])
    return dict(
        use="Descriptive workflow audit only",
        calibration_approved=False,
        windows=len(windows),
        counts=dict(c),
        minutes={k: dict(n=len(x), median=median(x)) for k, x in samples.items()},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.folder), indent=2, sort_keys=True))
