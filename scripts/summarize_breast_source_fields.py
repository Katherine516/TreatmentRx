"""Make a traceable field inventory from the acquired dictionaries and headers."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


def write(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = json.loads((root/"manifest.json").read_text())
    for entry in manifest["source_files"]:
        path = root/entry["file"]
        if path.stat().st_size != entry["bytes"] or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("Acquired source changed")
    fields = []
    for sheet in json.loads((root/"genie_synopsis_cells.json").read_text()):
        if sheet["sheet"] != "Variable Synopsis":
            continue
        for row in sheet["rows"][1:]:
            values = {re.sub(r"\d+$", "", key): value for key, value in row.items()}
            if values.get("B"):
                cell = next(key for key in row if key.startswith("B"))
                fields.append(dict(dataset=values.get("A"), variable=values["B"],
                                   label=values.get("C"), type=values.get("D"), values=values.get("E"),
                                   source_sheet=sheet["sheet"], source_cell=cell))
    headers = json.loads((root/"msk_field_headers.json").read_text())
    if any(r["status"] != "header_verified" or r["patient_rows_retained"] for r in headers):
        raise ValueError("Incomplete headers or unexpected retained patient records")
    if len({r["file"] for r in headers}) != len(headers):
        raise ValueError("Duplicate source files")
    def known(dataset, names):
        available = {r["variable"] for r in fields if r["dataset"] == dataset}
        if not set(names) <= available:
            raise ValueError("Curated mapping names fields absent from the actual synopsis: " + str(set(names)-available))
        return [r for r in fields if r["dataset"] == dataset and r["variable"] in names]
    mappings = {
        "genie_regimen": known("Cancer-directed regimen dataset", ["record_id", "cohort", "ca_seq", "regimen_number",
            "regimen_number_within_cancer", "regimen_drugs", "drugs_ct_yn", "drugs_dc_ynu", "dx_reg_start_int",
            "dx_reg_end_any_int", "dx_reg_end_all_int", "os_g_status", "tt_os_g_days", "pfs_i_g_status", "tt_pfs_i_g_days"]),
        "genie_tumor_marker": known("PRISSMM Tumor Marker level dataset", ["tm_type", "tm_num_result", "tm_result_units",
            "tm_spec_collect_int", "dx_tm_days", "tm_normal_range_lower", "tm_normal_range_upper"]),
        "genie_response": known("PRISSMM Imaging level dataset", ["image_scan_int", "dx_scan_days", "image_ca", "image_overall"]),
        "genie_medonc": known("PRISSMM Medical Oncologist Assessment level dataset", ["md_onc_visit_int", "dx_md_visit_days", "md_ca", "md_ca_status"]),
        "genie_subtype": known("Cancer diagnosis dataset", ["ca_bca_er", "ca_bca_pr", "ca_bca_her_summ", "bca_subtype", "stage_dx", "dx_to_dmets_days"]),
        "genie_ngs": known("Cancer panel test level dataset", ["cpt_genie_sample_id", "dob_cpt_report_days", "dx_cpt_rep_days", "cpt_report_post_death"]),
    }
    # Boundary-aware name/label search: 'AST' must not match 'last'. These are
    # absence screens, not proof of absent information in uninspected EHRs.
    absent = {}
    for concept, pattern in dict(dose=r"\b(dose|dosage)\b", performance=r"\b(ECOG|Karnofsky|performance status)\b",
                                 organ_function=r"\b(creatinine|bilirubin|alanine|aspartate|eGFR|hemoglobin)\b",
                                 toxicity=r"\b(toxicity|adverse event|CTCAE)\b").items():
        absent[concept] = [r for r in fields if re.search(pattern, r["variable"]+" "+(r["label"] or ""), re.I)]
    write(root/"genie_field_inventory.json", fields)
    write(root/"verified_field_mapping.json", mappings)
    write(root/"field_audit_summary.json", dict(
        field_entries=len(fields), unique_genie_field_names=len({r["variable"] for r in fields}),
        genie_datasets=dict(Counter(r["dataset"] for r in fields)),
        msk_files=len(headers), msk_timeline_files=sum(r["file"].startswith("data_timeline_") for r in headers),
        msk_source_commit=headers[0]["source_commit"],
        msk_field_counts={r["file"]: len(r["fields"]) for r in headers},
        genie_absence_screens=absent, row_level_missingness_audited=False,
        causal_identification_established=False, clinical_release=False))
    print(json.dumps(json.loads((root/"field_audit_summary.json").read_text()), indent=2))


if __name__ == "__main__":
    main()
