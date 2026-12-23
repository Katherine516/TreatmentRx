#!/usr/bin/env python3
"""Download an offline oncology exploration bundle, using public endpoints only.

This script is outside the TreatmentRx runtime. It requires Python 3.9+ and curl,
but no third-party Python packages, credentials, or clinical data uploads.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlencode

from archive_nonbreast_data import permanently_deleted_paths, resolve_file

PROJECTS = ("TCGA-BRCA",)
ALL_PROJECTS = ("TCGA-BRCA", "TCGA-GBM", "TCGA-LGG")
CASE_FIELDS = (
    "case_id", "submitter_id", "project.project_id", "primary_site", "disease_type",
    "demographic.age_at_index", "demographic.sex_at_birth", "demographic.race",
    "demographic.ethnicity", "demographic.vital_status", "demographic.days_to_death",
    "demographic.age_is_obfuscated", "diagnoses.diagnosis_id",
    "diagnoses.diagnosis_is_primary_disease", "diagnoses.age_at_diagnosis",
    "diagnoses.primary_diagnosis", "diagnoses.ajcc_pathologic_stage",
    "diagnoses.ajcc_clinical_stage", "diagnoses.tumor_grade", "diagnoses.who_cns_grade",
    "diagnoses.morphology", "diagnoses.tissue_or_organ_of_origin",
    "diagnoses.days_to_last_follow_up", "diagnoses.year_of_diagnosis",
)
SEER_PAGES = {
    "female_breast": "https://seer.cancer.gov/statfacts/html/breast.html",
    "brain_nervous_system_cancer": "https://seer.cancer.gov/statfacts/html/brain.html",
    "female_breast_subtypes": "https://seer.cancer.gov/statfacts/html/breast-subtypes.html",
}
CBTRUS_URL = "https://pmc.ncbi.nlm.nih.gov/articles/PMC11456825/"
AGE_BANDS = ("<20", "20-34", "35-44", "45-54", "55-64", "65-74", "75-84", ">84")
DOWNLOAD_CACHE = {}


def now():
    return datetime.now(timezone.utc).isoformat()


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_output(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def csv_output(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def fetch(url, destination):
    """Preserve downloaded bytes; reject HTTP failures and never overwrite a raw file."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        cached = DOWNLOAD_CACHE.get(str(destination.resolve()))
        if cached is None or sha256(destination) != cached["sha256"]:
            raise FileExistsError("Unverified raw download already exists: {}".format(destination))
        result = dict(cached)
        result.setdefault("requested_url", url)
        result["verified_cached_file"] = True
        return result
    with tempfile.TemporaryDirectory(prefix="treatmentrx-oncology-") as temp:
        body = Path(temp) / "body"
        headers = Path(temp) / "headers"
        result = subprocess.run(
            ["curl", "--location", "--fail", "--retry", "1", "--connect-timeout", "15",
             "--max-time", "45", "--silent", "--show-error", "--proto", "=https",
             "--proto-redir", "=https", "--dump-header", str(headers), "--output", str(body),
             "--write-out", "%{url_effective}\n%{http_code}\n%{content_type}", url],
            capture_output=True, text=True, timeout=105, check=False,
        )
        if result.returncode:
            raise RuntimeError("Download failed for {}: {}".format(url, result.stderr.strip()))
        metadata = result.stdout.splitlines()
        payload = body.read_bytes()
        if not payload:
            raise ValueError("Empty download: {}".format(url))
        with destination.open("xb") as handle:
            handle.write(payload)
        header_path = destination.with_suffix(destination.suffix + ".headers.txt")
        with header_path.open("xb") as handle:
            handle.write(headers.read_bytes())
    print("Downloaded {} ({} bytes)".format(destination.name, len(payload)), flush=True)
    return {
        "requested_url": url, "effective_url": metadata[0], "http_status": int(metadata[1]),
        "content_type": metadata[2] if len(metadata) > 2 else "", "retrieved_at_utc": now(),
        "bytes": len(payload), "sha256": sha256(destination),
    }


class Tables(HTMLParser):
    """Keep table cells and their spans so complex headers remain interpretable."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.table = None
        self.row = None
        self.cell = None
        self.caption = None
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table":
            self.depth += 1
            if self.depth == 1:
                self.table = {"id": attrs.get("id", ""), "caption": "", "rows": []}
        elif self.depth == 1 and tag == "tr":
            self.row = []
        elif self.depth == 1 and tag in ("td", "th"):
            self.cell = {"text": "", "tag": tag, "rowspan": attrs.get("rowspan", "1"),
                         "colspan": attrs.get("colspan", "1")}
        elif self.depth == 1 and tag == "caption":
            self.caption = ""
        elif tag == "br" and self.cell is not None:
            self.cell["text"] += " "

    def handle_data(self, data):
        if self.cell is not None:
            self.cell["text"] += data
        if self.caption is not None:
            self.caption += data

    def handle_endtag(self, tag):
        if self.depth == 1 and tag in ("td", "th") and self.cell is not None:
            self.cell["text"] = " ".join(self.cell["text"].split())
            if self.row is not None:
                self.row.append(self.cell)
            self.cell = None
        elif self.depth == 1 and tag == "tr" and self.row is not None:
            if self.row:
                self.table["rows"].append(self.row)
            self.row = None
        elif self.depth == 1 and tag == "caption" and self.caption is not None:
            self.table["caption"] = " ".join(self.caption.split())
            self.caption = None
        elif tag == "table" and self.depth:
            if self.depth == 1:
                self.tables.append(self.table)
                self.table = self.row = self.cell = self.caption = None
            self.depth -= 1


def parse_tables(path):
    parser = Tables()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser.tables


def age_band(age):
    if not isinstance(age, (int, float)) or isinstance(age, bool) or age < 0:
        return "unknown"
    for upper, label in zip((20, 35, 45, 55, 65, 75, 85), AGE_BANDS):
        if age < upper:
            return label
    return ">84"


def download_gdc(root, project, available_fields):
    absent = sorted(set(CASE_FIELDS) - available_fields)
    if absent:
        raise ValueError("GDC schema changed; review absent fields: {}".format(absent))
    hits, downloads, total = [], [], None
    offset = 0
    while total is None or offset < total:
        query = {
            "filters": json.dumps({"op": "in", "content": {
                "field": "project.project_id", "value": [project]}}, separators=(",", ":")),
            "fields": ",".join(CASE_FIELDS), "size": 1000, "from": offset,
            "sort": "case_id:asc", "format": "JSON",
        }
        path = root / "raw" / "gdc" / "{}_cases_{:05d}.json".format(project, offset)
        download = fetch("https://api.gdc.cancer.gov/cases?" + urlencode(query), path)
        response = json.loads(path.read_text(encoding="utf-8"))
        if response.get("warnings"):
            raise ValueError("GDC query warnings: {}".format(response["warnings"]))
        data = response["data"]
        pagination = data["pagination"]
        if total is not None and pagination["total"] != total:
            raise ValueError("GDC total changed during pagination")
        total = pagination["total"]
        batch = data["hits"]
        if not batch or len(batch) != pagination["count"]:
            raise ValueError("Empty or inconsistent GDC page")
        hits.extend(batch)
        download["path"] = str(path.relative_to(root))
        download["query"] = query
        downloads.append(download)
        offset += len(batch)
    identifiers = [case["case_id"] for case in hits]
    if len(hits) != total or len(set(identifiers)) != total:
        raise ValueError("Incomplete or duplicate GDC cases")
    if any(case.get("project", {}).get("project_id") != project for case in hits):
        raise ValueError("Unexpected project in GDC response")

    case_rows, diagnosis_rows = [], []
    sex_counts, joint = Counter(), Counter()
    for case in sorted(hits, key=lambda value: value["case_id"]):
        demographic = case.get("demographic") or {}
        diagnoses = case.get("diagnoses") or []
        age = demographic.get("age_at_index")
        band = age_band(age)
        sex = demographic.get("sex_at_birth") or "unknown"
        sex_counts[sex] += 1
        joint[(band, sex)] += 1
        case_rows.append({
            "project_id": project, "case_id": case["case_id"],
            "submitter_id": case.get("submitter_id", ""),
            "primary_site": case.get("primary_site", ""),
            "disease_type": case.get("disease_type", ""),
            "age_at_index_years": age, "age_band_at_index": band,
            "sex_at_birth": sex, "race": demographic.get("race", ""),
            "ethnicity": demographic.get("ethnicity", ""),
            "vital_status": demographic.get("vital_status", ""),
            "days_to_death": demographic.get("days_to_death"),
            "age_is_obfuscated": demographic.get("age_is_obfuscated"),
            "diagnosis_record_count": len(diagnoses),
        })
        for diagnosis in sorted(diagnoses, key=lambda value: value.get("diagnosis_id", "")):
            row = {"project_id": project, "case_id": case["case_id"]}
            for field in CASE_FIELDS:
                if field.startswith("diagnoses."):
                    name = field.split(".", 1)[1]
                    row[name] = diagnosis.get(name)
            diagnosis_rows.append(row)
    base = root / "derived" / ("tcga_" + project.removeprefix("TCGA-").lower())
    csv_output(base.with_name(base.name + "_cases.csv"), list(case_rows[0]), case_rows)
    if diagnosis_rows:
        csv_output(base.with_name(base.name + "_diagnoses.csv"), list(diagnosis_rows[0]), diagnosis_rows)
    aggregate = [{"project_id": project, "age_band_at_index": band, "sex_at_birth": sex,
                  "case_count": count, "cohort_proportion": count / total,
                  "population": "TCGA selected cohort; not a US population estimate"}
                 for (band, sex), count in sorted(joint.items())]
    csv_output(root / "derived" / (project.lower() + "_age_sex_counts.csv"), list(aggregate[0]), aggregate)
    return {
        "source": "NCI GDC public cases API", "project_id": project,
        "case_count": total, "diagnosis_record_count": len(diagnosis_rows),
        "sex_at_birth_counts": dict(sorted(sex_counts.items())),
        "missing_age_at_index_count": sum(row["age_band_at_index"] == "unknown" for row in case_rows),
        "missing_demographic_record_count": sum(not case.get("demographic") for case in hits),
        "age_definition": "demographic.age_at_index in years; no age imputation",
        "unit": "unique GDC case", "nationally_representative": False,
        "treatmentrx_training_ready": False, "downloads": downloads,
        "access_policy": "https://gdc.cancer.gov/access-data/data-access-policies",
    }


def download_seer(root, name, url):
    path = root / "raw" / "seer" / (name + ".html")
    download = fetch(url, path)
    tables = parse_tables(path)
    if not tables or "Cancer Stat Facts" not in path.read_text(encoding="utf-8"):
        raise ValueError("Unexpected SEER document")
    json_output(root / "derived" / ("seer_" + name + "_tables.json"), tables)
    extracted = []
    for table in tables:
        rows = table["rows"]
        if not rows:
            continue
        header = [cell["text"] for cell in rows[0]]
        if header not in (["Age Range", "Percent of New Cases"], ["Subtype", "Percent of Cases"]):
            continue
        category = "age_distribution" if header[0] == "Age Range" else "subtype_distribution"
        observations = []
        for row in rows[1:]:
            if len(row) != 2:
                raise ValueError("Unexpected distribution row")
            percent = float(row[1]["text"].rstrip("%"))
            if not 0 <= percent <= 100:
                raise ValueError("Invalid percentage")
            observations.append({"category": row[0]["text"], "reported_percent": percent})
        total = sum(row["reported_percent"] for row in observations)
        # One-decimal age percentages can differ slightly from 100 by rounding.
        # High-precision subtype percentages cannot be given that explanation.
        discrepancy = total - 100
        consistent = abs(discrepancy) <= (0.25 if category == "age_distribution" else 1e-6)
        for row in observations:
            row.update({"reported_proportion": row["reported_percent"] / 100,
                        "rounding_normalized_sampling_weight": row["reported_percent"] / total
                        if consistent else "",
                        "distribution_status": "usable_with_rounding_normalization" if consistent
                        else "source_percent_total_inconsistent; sampling_disabled",
                        "source_url": url, "source_table_id": table["id"],
                        "source_period": "2019-2023", "registry": "SEER 21",
                        "population": "female incident breast cancer" if name.startswith("female_breast")
                        else "incident brain and other nervous system cancer; both sexes",
                        "joint_age_sex_available": category == "age_distribution"
                        and name.startswith("female_breast")})
        if "2019&ndash;2023" not in path.read_text(encoding="utf-8"):
            raise ValueError("SEER period changed; review before labeling")
        csv_output(root / "derived" / ("seer_" + name + "_" + category + ".csv"),
                   list(observations[0]), observations)
        extracted.append({"kind": category, "rows": len(observations), "reported_percent_sum": total,
                          "sum_difference_percentage_points": discrepancy,
                          "sampling_weights_available": consistent,
                          "quality_warning": None if consistent else
                          "Source high-precision percentages do not sum to 100; preserved without repair"})
    if not extracted:
        raise ValueError("No usable SEER case distribution found")
    download["path"] = str(path.relative_to(root))
    return {"source": "NCI SEER Cancer Stat Facts", "name": name, "downloads": [download],
            "extracted_distributions": extracted, "table_count": len(tables),
            "limitations": ["Separate marginals do not identify a multivariable joint distribution",
                            "Age-adjusted rates are not sampling probabilities",
                            "Incident diagnosis age does not identify current treatment-decision age",
                            "Female breast statistics exclude male breast cancer"],
            "treatmentrx_training_ready": False}


def download_cbtrus(root):
    path = root / "raw" / "cbtrus" / "report_2024_diagnoses_2017_2021.html"
    download = fetch(CBTRUS_URL, path)
    text = path.read_text(encoding="utf-8")
    tables = parse_tables(path)
    if "CBTRUS Statistical Report" not in text or len(tables) < 10:
        raise ValueError("CBTRUS report download is not the expected full article")
    json_output(root / "derived" / "cbtrus_2024_tables.json", tables)
    cells = [{"table_index": i, "table_id": table["id"], "caption": table["caption"],
              "row_index": j, "cell_index": k, **cell}
             for i, table in enumerate(tables) for j, row in enumerate(table["rows"])
             for k, cell in enumerate(row)]
    csv_output(root / "derived" / "cbtrus_2024_table_cells.csv", list(cells[0]), cells)
    download["path"] = str(path.relative_to(root))
    return {"source": "CBTRUS 2024 report via PubMed Central", "publication_year": 2024,
            "diagnosis_period": "2017-2021; some molecular tables use 2018-2021",
            "unit": "registered primary brain/CNS tumor", "table_count": len(tables),
            "downloads": [download], "treatmentrx_training_ready": False,
            "limitations": ["Primary tumors, including non-malignant tumors; not brain metastases",
                            "Complex table headers and suppressed cells require interpretation",
                            "Counts, rates, age medians and percentages have different denominators",
                            "A newer 2025 report exists; this accessible older snapshot is labeled explicitly"],
            "newer_report_url": "https://doi.org/10.1093/neuonc/noaf194"}


def verify(root):
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest["status"] != "complete":
        raise ValueError("Snapshot is incomplete; review its errors")
    deleted = permanently_deleted_paths(root)
    for entry in manifest["files"]:
        if entry["path"] in deleted:
            if (root/entry["path"]).exists():
                raise ValueError("Permanently deleted data unexpectedly reappeared")
            continue
        path = resolve_file(root, entry["path"])
        if not path.is_file() or path.stat().st_size != entry["bytes"] or sha256(path) != entry["sha256"]:
            raise ValueError("File integrity failure: {}".format(path))
    projects = [item["project_id"] for item in manifest["datasets"] if item.get("project_id") and
                "derived/tcga_" + item["project_id"].removeprefix("TCGA-").lower() + "_cases.csv" not in deleted]
    for project in projects:
        info = next(item for item in manifest["datasets"] if item.get("project_id") == project)
        suffix = project.removeprefix("TCGA-").lower()
        with resolve_file(root, "derived/tcga_" + suffix + "_cases.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        if len(rows) != info["case_count"] or len({row["case_id"] for row in rows}) != len(rows):
            raise ValueError("Case count or uniqueness failure")
        with resolve_file(root, "derived/" + project.lower() + "_age_sex_counts.csv").open(newline="") as handle:
            joint = list(csv.DictReader(handle))
        if sum(int(row["case_count"]) for row in joint) != len(rows):
            raise ValueError("Joint distribution loses cases")
        if abs(sum(float(row["cohort_proportion"]) for row in joint) - 1) > 1e-10:
            raise ValueError("Joint distribution proportions do not sum to one")
        if sum(info["sex_at_birth_counts"].values()) != len(rows):
            raise ValueError("Sex totals inconsistent")
        observed = Counter((row["age_band_at_index"], row["sex_at_birth"]) for row in rows)
        stored = {(row["age_band_at_index"], row["sex_at_birth"]): int(row["case_count"]) for row in joint}
        if dict(observed) != stored:
            raise ValueError("Joint cells do not match the case records")
        with resolve_file(root, "derived/tcga_" + suffix + "_diagnoses.csv").open(newline="") as handle:
            diagnoses = list(csv.DictReader(handle))
        if len(diagnoses) != info["diagnosis_record_count"]:
            raise ValueError("Diagnosis export count is inconsistent")
        case_ids = {case["case_id"] for case in rows}
        if any(row["case_id"] not in case_ids for row in diagnoses):
            raise ValueError("Diagnosis export contains unknown cases")
    for info in manifest["datasets"]:
        for distribution in info.get("extracted_distributions", []):
            relative = "derived/seer_" + info["name"] + "_" + distribution["kind"] + ".csv"
            if relative in deleted:
                continue
            path = resolve_file(root, relative)
            with path.open(newline="") as handle:
                rows = list(csv.DictReader(handle))
            if len(rows) != distribution["rows"]:
                raise ValueError("SEER row count differs from manifest")
            if abs(sum(float(row["reported_percent"]) for row in rows)
                   - distribution["reported_percent_sum"]) > 1e-8:
                raise ValueError("SEER percentages differ from manifest")
            if distribution["sampling_weights_available"]:
                if abs(sum(float(row["rounding_normalized_sampling_weight"]) for row in rows) - 1) > 1e-10:
                    raise ValueError("SEER sampling weights do not sum to one")
            elif any(row["rounding_normalized_sampling_weight"] for row in rows):
                raise ValueError("Inconsistent source table has sampling weights")
    print("Verified {} retained files and {} TCGA cohorts; {} files explicitly permanently deleted (not verified).".format(
        len(manifest["files"])-len(deleted), len(projects), len(deleted)), flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-date", required=True, help="Snapshot folder label, YYYY-MM-DD")
    parser.add_argument("--verify", action="store_true", help="Check existing snapshot without network")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild owned extracts from verified raw files offline")
    parser.add_argument("--include-nonbreast", action="store_true", help="Explicitly include historical brain/CNS resources")
    args = parser.parse_args()
    datetime.strptime(args.snapshot_date, "%Y-%m-%d")
    root = Path(__file__).resolve().parents[1] / "data" / "public_oncology" / args.snapshot_date
    if args.verify and args.rebuild:
        parser.error("Choose either --verify or --rebuild")
    if args.verify:
        verify(root)
        return
    prior = None
    if args.rebuild:
        if (root / "retirement_manifest.json").exists():
            raise ValueError("Retired snapshot is immutable; choose a new snapshot for rebuilding")
        prior = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        known_downloads = {item["path"]: item for dataset in prior["datasets"]
                           for item in dataset.get("downloads", [])}
        for entry in prior["files"]:
            path = root / entry["path"]
            if sha256(path) != entry["sha256"]:
                raise ValueError("Existing file changed; refusing rebuild: {}".format(path))
            if entry["path"].startswith("raw/") and not entry["path"].endswith(".headers.txt"):
                metadata = known_downloads.get(entry["path"])
                if metadata is None:
                    headers = path.with_suffix(path.suffix + ".headers.txt").read_text()
                    codes = re.findall(r"^HTTP/\S+ (\d+)", headers, re.MULTILINE)
                    types = re.findall(r"^content-type:\s*(.+)$", headers, re.IGNORECASE | re.MULTILINE)
                    metadata = {**entry, "effective_url": None,
                                "http_status": int(codes[-1]), "content_type": types[-1].strip(),
                                "retrieved_at_utc": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
                                "retrieval_time_basis": "raw_file_mtime; response metadata absent in partial manifest"}
                DOWNLOAD_CACHE[str(path.resolve())] = metadata
    elif root.exists():
        raise FileExistsError("Snapshot already exists. Verify it or select a new snapshot date: {}".format(root))
    else:
        root.mkdir(parents=True)
    include_nonbreast = args.include_nonbreast or bool(prior and any(
        item.get("project_id") in ("TCGA-GBM", "TCGA-LGG") for item in prior["datasets"]))
    projects = ALL_PROJECTS if include_nonbreast else PROJECTS
    seer_pages = SEER_PAGES if include_nonbreast else {k: v for k, v in SEER_PAGES.items() if k != "brain_nervous_system_cancer"}
    manifest = {"schema_version": "public-oncology-download-v1", "snapshot_date": args.snapshot_date,
                "requested_disease_scope": "historical_multi_disease" if include_nonbreast else "breast_only",
                "started_at_utc": now(), "status": "in_progress", "datasets": [], "errors": [],
                "scope": "Public aggregate statistics and open TCGA clinical metadata for offline exploration",
                "integration": "No runtime, simulator, policy model or clinical recommendation changes",
                "access_pending": [
                    {"resource": "SEER/USCS registry-level age-by-sex-by-histology exports",
                     "status": "registration_required; not downloaded",
                     "url": "https://seer.cancer.gov/data/access.html"},
                ]}
    manifest["downloader_sha256"] = sha256(Path(__file__).resolve())
    if prior:
        manifest["original_download_started_at_utc"] = prior.get("original_download_started_at_utc", prior["started_at_utc"])
        manifest["rebuilt_at_utc"] = now()
    try:
        status_path = root / "raw" / "gdc" / "status_start.json"
        status_download = fetch("https://api.gdc.cancer.gov/status", status_path)
        status_download["path"] = str(status_path.relative_to(root))
        status = json.loads(status_path.read_text())
        manifest["gdc_release"] = status
        mapping_path = root / "raw" / "gdc" / "cases_mapping.json"
        mapping_download = fetch("https://api.gdc.cancer.gov/cases/_mapping", mapping_path)
        mapping_download["path"] = str(mapping_path.relative_to(root))
        available = set(json.loads(mapping_path.read_text())["fields"])
        manifest["datasets"].append({"source": "GDC release and field dictionary",
                                     "downloads": [status_download, mapping_download]})
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [(project, pool.submit(download_gdc, root, project, available)) for project in projects]
            jobs += [(name, pool.submit(download_seer, root, name, url)) for name, url in seer_pages.items()]
            if include_nonbreast:
                jobs.append(("cbtrus_2024", pool.submit(download_cbtrus, root)))
            for name, job in jobs:
                try:
                    manifest["datasets"].append(job.result())
                except Exception as exc:
                    manifest["errors"].append({"resource": name, "error": str(exc)})
        end_path = root / "raw" / "gdc" / "status_end.json"
        end_download = fetch("https://api.gdc.cancer.gov/status", end_path)
        end_download["path"] = str(end_path.relative_to(root))
        end_status = json.loads(end_path.read_text())
        manifest["datasets"].append({"source": "GDC release at completion", "downloads": [end_download]})
        if status.get("data_release") != end_status.get("data_release"):
            manifest["errors"].append({"resource": "gdc_release", "error": "Release changed during download"})
    except Exception as exc:
        manifest["errors"].append({"resource": "acquisition", "error": str(exc)})
    manifest["completed_at_utc"] = now()
    manifest["files"] = [{"path": str(path.relative_to(root)), "bytes": path.stat().st_size,
                           "sha256": sha256(path)} for path in sorted(root.rglob("*"))
                         if path.is_file() and path != root / "manifest.json"]
    manifest["status"] = "complete" if not manifest["errors"] else "partial"
    json_output(root / "manifest.json", manifest)
    if manifest["errors"]:
        raise RuntimeError("Partial download; retained files and manifest. Errors: {}".format(manifest["errors"]))
    verify(root)


if __name__ == "__main__":
    main()
