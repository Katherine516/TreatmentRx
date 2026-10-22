"""Acquire public release dictionaries and bounded file headers for field audit.

No credentials, agreements or patient-level extracts are needed. For MSK data
files, retain only comment metadata and the header, closing before patient rows.
The GENIE workbook/PDF are public data dictionaries, never patient workbooks.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

BASE = "https://www.aacr.org/wp-content/uploads/2025/12/"
SOURCES = {
    "genie_breast_overview.html": "https://aacrprojectgenie.org/data/bpc-brca-v1-0-public/",
    "genie_breast_guide.pdf": BASE+"GENIE-BPC-BrCa_v1.0-public-Analytic-Data-Guide.pdf",
    "genie_breast_synopsis.xlsx": BASE+"GENIE-BPC-BrCa_v1.0-public-Variable-Synopsis.xlsx",
    "msk_study.json": "https://www.cbioportal.org/api/studies/msk_chord_2024",
    "msk_clinical_attributes.json": "https://www.cbioportal.org/api/studies/msk_chord_2024/clinical-attributes",
    "msk_repository_listing.json": "https://api.github.com/repos/cBioPortal/datahub/contents/public/msk_chord_2024",
    "msk_repository_commit.json": "https://api.github.com/repos/cBioPortal/datahub/commits?path=public/msk_chord_2024&per_page=1",
}


def write_json(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def request(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={
        "User-Agent": "TreatmentRx-research-field-audit/1.0", "Accept": "*/*"}), timeout=45)


def fetch(root, name, url):
    try:
        with request(url) as response:
            content = response.read(12_000_001)
            if len(content) > 12_000_000:
                raise ValueError("Dictionary exceeds the acquisition size limit")
            meta = dict(url=url, effective_url=response.url, content_type=response.headers.get("Content-Type"),
                        bytes=len(content), sha256=hashlib.sha256(content).hexdigest(), status="downloaded")
        with (root/name).open("xb") as handle:
            handle.write(content)
        return dict(file=name, **meta)
    except Exception as error:
        return dict(file=name, url=url, status="unavailable", error=repr(error))


def read_xlsx(path):
    # Read-only OOXML extraction preserves source cell coordinates and full
    # dictionary rows without adding a dependency to the research application.
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    output = []
    with zipfile.ZipFile(path) as book:
        shared = []
        if "xl/sharedStrings.xml" in book.namelist():
            shared = ["".join(s.itertext()) for s in ET.fromstring(book.read("xl/sharedStrings.xml")).findall("m:si", ns)]
        relations = {r.attrib["Id"]: r.attrib["Target"] for r in
                     ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))}
        for sheet in ET.fromstring(book.read("xl/workbook.xml")).findall("m:sheets/m:sheet", ns):
            rel = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            target = relations[rel]
            target = target.lstrip("/") if target.startswith("/") else "xl/"+target
            rows = []
            for row in ET.fromstring(book.read(target)).findall("m:sheetData/m:row", ns):
                cells = {}
                for cell in row.findall("m:c", ns):
                    value = cell.find("m:v", ns)
                    if cell.attrib.get("t") == "s" and value is not None:
                        text = shared[int(value.text)]
                    elif cell.attrib.get("t") == "inlineStr":
                        text = "".join(cell.find("m:is", ns).itertext())
                    else:
                        text = value.text if value is not None else None
                    if text is not None:
                        cells[cell.attrib["r"]] = text
                if cells:
                    rows.append(cells)
            output.append(dict(sheet=sheet.attrib["name"], rows=rows))
    return output


def msk_header(root, commit, name):
    url = f"https://media.githubusercontent.com/media/cBioPortal/datahub/{commit}/public/msk_chord_2024/{name}"
    try:
        lines = []
        with request(url) as response:
            for _ in range(12):
                raw = response.readline(256_000)
                if not raw:
                    raise ValueError("No field header found")
                line = raw.decode("utf-8-sig").rstrip("\r\n")
                if line.startswith("version https://git-lfs") or line.lstrip().startswith("<"):
                    raise ValueError("Response is a pointer or HTML, not a released data header")
                if line.strip():
                    lines.append(line)
                if line.strip() and not line.startswith("#"):
                    break
            else:
                raise ValueError("Too many metadata lines before header")
        fields = lines[-1].split("\t")
        if "PATIENT_ID" not in fields or len(fields) < 2:
            raise ValueError("Unexpected cBioPortal field header")
        result = dict(file=name, url=url, source_commit=commit, status="header_verified", fields=fields,
                      metadata=lines[:-1], patient_rows_retained=0,
                      header_sha256=hashlib.sha256(("\n".join(lines)+"\n").encode()).hexdigest())
    except Exception as error:
        result = dict(file=name, url=url, source_commit=commit, status="unavailable", error=repr(error))
    write_json(root/(name+".header.json"), result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    with ThreadPoolExecutor(max_workers=4) as pool:
        downloads = list(pool.map(lambda pair: fetch(root, *pair), SOURCES.items()))
    write_json(root/"downloads.json", downloads)
    synopsis = root/"genie_breast_synopsis.xlsx"
    if synopsis.exists() and zipfile.is_zipfile(synopsis):
        write_json(root/"genie_synopsis_cells.json", read_xlsx(synopsis))
    guide = root/"genie_breast_guide.pdf"
    if guide.exists() and guide.read_bytes().startswith(b"%PDF"):
        from pypdf import PdfReader
        reader = PdfReader(guide)
        write_json(root/"genie_guide_pages.json", [dict(page=i+1, text=page.extract_text()) for i, page in enumerate(reader.pages)])
    listing, commit = root/"msk_repository_listing.json", root/"msk_repository_commit.json"
    headers = []
    if listing.exists() and commit.exists():
        entries = json.loads(listing.read_text())
        sha = json.loads(commit.read_text())[0]["sha"]
        names = [r["name"] for r in entries if r["name"].startswith(("data_clinical_", "data_timeline_"))]
        with ThreadPoolExecutor(max_workers=4) as pool:
            headers = list(pool.map(lambda name: msk_header(root, sha, name), names))
        write_json(root/"msk_field_headers.json", headers)
    write_json(root/"manifest.json", dict(audit_date="2026-10-20", retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
               source_files=[dict(file=p.name, bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                             for p in sorted(root.iterdir()) if p.is_file()],
               dictionaries_acquired=sum(r["status"] == "downloaded" for r in downloads),
               dictionaries_failed=[r for r in downloads if r["status"] != "downloaded"],
               msk_headers_verified=sum(r["status"] == "header_verified" for r in headers),
               msk_headers_failed=[r for r in headers if r["status"] != "header_verified"],
               patient_records_retained=0, clinical_release=False))
    print(json.dumps(dict(output=str(root), downloads=downloads,
                         msk_headers=[{k: v for k, v in r.items() if k not in ("metadata",)} for r in headers]), indent=2))


if __name__ == "__main__":
    main()
