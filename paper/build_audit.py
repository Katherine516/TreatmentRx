"""Local-only reproducibility bundle for Studies D and E1. Keep outside Overleaf."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
SUB = "breast_patient_agent/"
DOC = SUB + "docs/"
D = "9397b1f21874d3c70bb8b41ee6509c1b878dedc2"
E = "2a499dcde41ff1a310463018d96d03044858557b"
A = "artifacts/agent-loop-abstention-v1/"
B = "artifacts/selection-timing-e1-confirm-v1/"
REVIEW = "paper/review_20261215/"


def sha(x):
    return hashlib.sha256(x).hexdigest()


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sources(z, study, commit, folders, docs):
    args = [
        "git",
        "archive",
        "--format=zip",
        commit,
        "pyproject.toml",
        *folders,
        *[DOC + s for s in docs],
    ]
    from io import BytesIO

    with ZipFile(BytesIO(subprocess.check_output(args, cwd=ROOT))) as git:
        data = {
            k: git.read(k)
            for k in git.namelist()
            if k.endswith((".py", ".toml", ".md", ".json"))
        }
    for name, x in data.items():
        z.writestr("frozen/" + study + "/" + name, x)
    return data


def build():
    dest = ROOT / "artifacts/TreatmentRx-DE1-audit.zip"
    with TemporaryDirectory() as work:
        tmp = Path(work) / dest.name
        with ZipFile(tmp, "w", compression=ZIP_DEFLATED) as z:
            folders = [SUB + "agent_loop", SUB + "patient_agents", "src/treatmentrx"]
            protocol = "BREAST_PATIENT_AGENT_ABSTENTION_PROTOCOL_20261208.md"
            d = sources(z, "D", D, folders, [protocol, "abstention_manifest.json"])
            h = hashlib.sha256()
            names = [
                k
                for f in folders
                for k in sorted(d)
                if k.startswith(f + "/") and k.endswith(".py")
            ]
            for k in names + [DOC + protocol]:
                h.update(k.encode() + b"\0" + d[k] + b"\0")
            check(
                h.hexdigest()
                == json.loads(d[DOC + "abstention_manifest.json"])["sha256"],
                "D identity",
            )
            check(
                sha((ROOT / A / "summary.json").read_bytes())
                == "b4bd26aeedda16b25487bca0f49de41cf765732c34f38ca260f6ba7abff3b7d1",
                "D report",
            )
            e = sources(
                z,
                "E1",
                E,
                folders + [SUB + "selection_timing"],
                [
                    "TREATMENT_SELECTION_AND_TIMING_PLAN_20261212.md",
                    "STUDY_E1_CONFIRMATION_PROTOCOL_20261212.md",
                    "e1_pilot/audit.json",
                    "e1_confirmation_manifest.json",
                ],
            )
            manifest = e[DOC + "e1_confirmation_manifest.json"]
            entry = json.loads(manifest)["inputs"]
            for k, x in entry["sources"].items():
                check(sha(e[SUB + "selection_timing/" + k + ".py"]) == x, k)
            for k, x in json.loads(e[DOC + "e1_pilot/audit.json"])["training"][
                "sources"
            ].items():
                check(sha(e[k]) == x, k)
            check(
                sha(e[DOC + "STUDY_E1_CONFIRMATION_PROTOCOL_20261212.md"])
                == entry["protocol"],
                "E1 protocol",
            )
            paths = [
                ROOT / REVIEW / k
                for k in (
                    "check_results.py",
                    "checked_results.txt",
                    "plot_tradeoff.py",
                    "e1_paired_changes.csv",
                    "e1_tradeoff.png",
                )
            ]
            for folder, n in ((A, 1160), (B, 100)):
                rr = sorted((ROOT / folder / "records").glob("*.json"))
                check(len(rr) == n, "Record count")
                if folder == B:
                    for p in rr:
                        item = json.loads(p.read_text())
                        r = item["record"]
                        check(
                            sha(json.dumps(r, sort_keys=True, allow_nan=False).encode())
                            == item["digest"]
                            and r["manifest"] == sha(manifest)
                            and r["label"] == p.stem
                            and r["seed"] == entry["labels"][p.stem],
                            p.name,
                        )
                paths.extend(rr + [ROOT / folder / "summary.json"])
            for pat in [
                "BREAST_PATIENT_AGENT_ABSTENTION*md",
                "STUDY_E1*md",
                "e1_confirmation/*",
                "e1_confirmation_manifest.json",
                "abstention_manifest.json",
            ]:
                paths.extend((ROOT / DOC).glob(pat))
            paths.extend(
                [
                    ROOT / A / "protocol.json",
                    ROOT / "paper/data/pilot_loss.csv",
                    ROOT / "paper/loss_sensitivity.py",
                ]
            )
            for p in paths:
                z.write(p, p.relative_to(ROOT))
            z.writestr(
                "README.md",
                f"""# Local audit • TreatmentRx Studies D and E1

Run python3 paper/review_20261215/check_results.py with SciPy at the extracted root to reproduce checked_results.txt from synthetic fit records. Use --export to write the E1 figure inputs. Run plot_tradeoff.py with NumPy and Matplotlib to draw the figure.

Frozen D source {D} and E1 source {E} are under frozen/. Each uses its own project root with PYTHONPATH=src:breast_patient_agent. The E1 manifest records interpreter and package versions. For D consult its pyproject and study protocol. Individual D records are checksummed at packaging time. The original D summary and source identity are independently pinned. The E1 records have original digests.

Scope covers the central D/E1 evidence, excluding pilot fitting grids, other studies and the Overleaf project. The supplemental pilot threshold CSV and analysis script require the local pilot grids for regeneration. Keep private until authors review source licenses, local metadata, documentation and publication permissions. No clinical use.
""",
            )
        with ZipFile(tmp) as z:
            digests = "".join(
                sha(z.read(k)) + "  " + k + "\n" for k in sorted(z.namelist())
            )
            z.extractall(work)
        with ZipFile(tmp, "a", compression=ZIP_DEFLATED) as z:
            z.writestr("SHA256SUMS", digests)
        result = subprocess.check_output(
            [sys.executable, REVIEW + "check_results.py"], cwd=work
        )
        check(
            result.strip()
            == (ROOT / REVIEW / "checked_results.txt").read_bytes().strip(),
            "Extracted numbers",
        )
        import shutil

        shutil.copyfile(tmp, dest)
        print(dest, sha(dest.read_bytes()))


if __name__ == "__main__":
    build()
