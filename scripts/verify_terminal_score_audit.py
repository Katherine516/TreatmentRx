"""Read-only reconstruction of a completed fixed-policy audit; never unpickles.

Run with the study's snapshot/src on PYTHONPATH and the pinned research
environment. No artifact or report is rewritten. Optional historical
verification streams all pinned files.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from treatmentrx.feedback import terminal_score_audit as audit


def verify(directory, historical=False):
    np = audit.backend()
    root = Path(directory).resolve()
    manifest = json.loads((root/"protocol.json").read_text())
    if audit.source_identity() != manifest["source"]:
        raise ValueError("Use this study's archived source on PYTHONPATH for reconstruction")
    summary = json.loads((root/"summary.json").read_text())
    precision = [json.loads(p.read_text()) for p in sorted((root/"cohorts").glob("*/precision.json"))]
    audits = [json.loads(p.read_text()) for p in sorted((root/"cohorts").glob("*/audit.json"))]
    if audit.summarize(precision, audits, manifest["config"]) != summary:
        raise ValueError("Saved summary does not reconstruct")
    checked = 0
    for p in precision:
        if p["status"] != "completed":
            continue
        out = root/"cohorts"/f"{p['world']}_{p['replicate']:03d}"
        a = json.loads((out/"audit.json").read_text())
        for filename, expected in (("frozen.pkl.gz", p["checkpoint_sha256"]),
                                   ("cv.npz", p["cv_sha256"]),
                                   ("assessment.npz", p["assessment_sha256"])):
            if audit.file_hash(out/filename) != expected:
                raise ValueError(f"Checksum mismatch: {out/filename}")
        with np.load(out/"cv.npz") as raw:
            cv_means = raw["scores"].mean(axis=(0, 1))
            if not np.allclose(cv_means, p["cv_means"], atol=1e-12, rtol=0):
                raise ValueError("Original CV scores do not reconstruct")
        with np.load(out/"assessment.npz") as raw:
            single = p["single"]
            assessed_panel = raw["folded"]
            gains = {k:raw[source][:, -1]-raw[source][:, single]
                     for k, source in (("fold", "folded"), ("full", "full"))}
            gains["refit"] = gains["full"]-gains["fold"]
            for k, values in gains.items():
                if audit.estimate(values) != p["assessment"][k]:
                    raise ValueError("Assessment values or precision do not reconstruct")
            relative = audit.decomposition(float(cv_means[p["selected"]]-cv_means[single]),
                                           float(gains["fold"].mean()), float(gains["full"].mean()))
            if relative != p["relative"]:
                raise ValueError("Score-error versus refit decomposition does not reconstruct")
        if a["status"] != "completed":
            continue
        if audit.file_hash(out/"audit.npz") != a["audit_sha256"]:
            raise ValueError("Audit checksum mismatch")
        with np.load(out/"audit.npz") as raw:
            scores, components = raw["scores"], raw["components"]
            if not np.allclose(scores[:, p["panel_indices"]], components.sum(axis=2), atol=1e-10, rtol=0):
                raise ValueError("Sequential DR expansion does not reconstruct")
            delta = components[:, -1]-components[:, p["single"]]
            cov = np.cov(delta, rowvar=False)
            if not np.allclose(cov, a["paired_component_covariance"], atol=1e-12, rtol=0):
                raise ValueError("Component covariance differs")
            if not math.isclose(float(cov.sum()), float(delta.sum(axis=1).var(ddof=1)), abs_tol=1e-10):
                raise ValueError("Total variance omits covariance")
            relative = audit.summary_error(scores[:, p["selected"]]-scores[:, single],
                                           assessed_panel[:, -1]-assessed_panel[:, single])
            if relative != a["relative"]:
                raise ValueError("Independent audit error or SE does not reconstruct")
            labels = p["names"]+["equal_stack", "selected_stack"]
            for j, label in enumerate(labels):
                panel = dict(dr=audit.summary_error(scores[:, p["panel_indices"][j]], assessed_panel[:, j]),
                             plugin=audit.summary_error(components[:, j, 0], assessed_panel[:, j]),
                             augmentation=audit.estimate(components[:, j, 1:].sum(axis=1)))
                if panel != a["panel"][label]:
                    raise ValueError("Panel plug-in, augmentation or DR calculation differs")
            if audit.noise_pairs(scores, len(p["names"]), manifest["config"]["audit_blocks"]) != a["noise"]:
                raise ValueError("Fixed-bank selection/test experiment differs")
        checked += 1
    result = dict(summary_reconstructed=True, raw_cohorts_verified=checked, study_status=summary["status"])
    if historical:
        before = json.loads((root/"preserved_before.json").read_text())
        changed = [p for p, h in before.items() if not Path(p).is_file() or audit.file_hash(p) != h]
        current = {str(p.resolve()) for p in root.parent.rglob("*")
                   if p.is_file() and "__pycache__" not in p.parts and root not in p.resolve().parents}
        added, removed = sorted(current-set(before)), sorted(set(before)-current)
        result["historical"] = dict(checked=len(before), changed=changed, added=added, removed=removed)
        if changed or added or removed:
            raise ValueError("Historical artifact content or inventory changed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    parser.add_argument("--historical", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.historical), indent=2))
