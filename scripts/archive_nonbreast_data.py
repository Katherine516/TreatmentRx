"""Retire manifest-owned brain-tumor downloads to a recoverable external archive.

Only an explicit filename allowlist is eligible. Original acquisition manifests
remain unchanged. Copy and verify every byte before unlinking any source file.
The receipt supports offline verification and restoration of the original paths.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import tempfile


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def nonbreast(relative):
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or len(path.parts) < 2:
        return False
    if path.parts[:2] == ("raw", "cbtrus"):
        return True
    if path.parts[:2] == ("raw", "gdc"):
        return path.name.startswith(("TCGA-GBM_", "TCGA-LGG_"))
    if path.parts[:2] == ("raw", "seer"):
        return path.name.startswith("brain_nervous_system_cancer.html")
    if path.parts[0] == "derived":
        return path.name.startswith(("tcga_gbm_", "tcga_lgg_", "tcga-gbm_", "tcga-lgg_",
                                     "cbtrus_2024_", "seer_brain_nervous_system_cancer_"))
    return False


def resolve_file(root, relative):
    """Resolve a retained or deliberately retired file; never accept an omission."""
    root = Path(root).resolve()
    rel = PurePosixPath(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("Unsafe manifest path")
    local = root/relative
    if local.is_file():
        return local
    receipt = root/"retirement_manifest.json"
    if not receipt.is_file():
        raise FileNotFoundError(local)
    record = json.loads(receipt.read_text())
    if digest(root/"manifest.json") != record["original_manifest_sha256"]:
        raise ValueError("Acquisition manifest changed after retirement")
    entries = {entry["path"]: entry for entry in record["retired_files"]}
    if relative not in entries or not nonbreast(relative):
        raise FileNotFoundError(local)
    if record.get("status") == "permanently_deleted":
        raise FileNotFoundError("Permanently deleted by user request: " + relative)
    archive = Path(record["archive_root"]).resolve()
    path = archive/relative
    if not path.is_file() or path.is_symlink() or archive not in path.resolve().parents:
        raise ValueError("Invalid archive path")
    if digest(path) != entries[relative]["sha256"] or path.stat().st_size != entries[relative]["bytes"]:
        raise ValueError("Retired data archive checksum mismatch")
    return path


def retire(root, archive_parent, apply=False):
    root, archive_parent = Path(root).resolve(), Path(archive_parent).resolve()
    if root in archive_parent.parents or root == archive_parent:
        raise ValueError("Archive must be outside the data snapshot")
    receipt_path = root/"retirement_manifest.json"
    if receipt_path.exists():
        raise FileExistsError("Retirement receipt already exists")
    manifest_path = root/"manifest.json"
    manifest = json.loads(manifest_path.read_text())
    entries = [entry for entry in manifest["files"] if nonbreast(entry["path"])]
    if not entries:
        raise ValueError("No eligible non-breast files")
    # Verify the whole original snapshot before changing its inventory.
    for entry in manifest["files"]:
        path = root/entry["path"]
        if path.is_symlink() or root not in path.resolve().parents or not path.is_file() or \
                digest(path) != entry["sha256"] or path.stat().st_size != entry["bytes"]:
            raise ValueError("Original snapshot changed: " + entry["path"])
    plan = dict(schema_version="oncology-data-retirement-v1", reason="Breast-focused application scope",
                snapshot_root=str(root), original_manifest_sha256=digest(manifest_path),
                retired_files=entries, files=len(entries), bytes=sum(e["bytes"] for e in entries))
    if not apply:
        return dict(plan, applied=False)
    archive_parent.mkdir(parents=True, exist_ok=True)
    archive = Path(tempfile.mkdtemp(prefix="nonbreast-20261020-", dir=str(archive_parent)))
    plan["archive_root"] = str(archive)
    for entry in entries:
        destination = archive/entry["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root/entry["path"], destination)
        if digest(destination) != entry["sha256"]:
            raise ValueError("Archive verification failed; originals retained")
    for entry in entries:
        if digest(root/entry["path"]) != entry["sha256"]:
            raise ValueError("Source changed while archiving; originals retained")
    encoded = json.dumps(plan, indent=2, sort_keys=True) + "\n"
    with (archive/"retirement_manifest.json").open("x") as handle:
        handle.write(encoded)
    with receipt_path.open("x") as handle:
        handle.write(encoded)
    for entry in entries:
        (root/entry["path"]).unlink()
    return dict(plan, applied=True)


def restore(root):
    root = Path(root).resolve()
    receipt = json.loads((root/"retirement_manifest.json").read_text())
    if receipt.get("status") in ("permanently_deleted", "deletion_in_progress"):
        raise ValueError("The archive was permanently deleted; restoration is unavailable")
    for entry in receipt["retired_files"]:
        source = resolve_file(root, entry["path"])
        destination = root/entry["path"]
        if destination.exists():
            if digest(destination) != entry["sha256"]:
                raise ValueError("Refusing to overwrite restored/modified data")
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        if digest(destination) != entry["sha256"]:
            raise ValueError("Restore checksum mismatch")
    return dict(restored=len(receipt["retired_files"]), archive_retained=True)


def permanently_deleted_paths(root):
    """Validate deliberate omissions against the unchanged acquisition manifest."""
    root = Path(root).resolve()
    path = root/"retirement_manifest.json"
    if not path.exists():
        return frozenset()
    receipt = json.loads(path.read_text())
    if receipt.get("status") != "permanently_deleted":
        return frozenset()
    manifest_path = root/"manifest.json"
    if digest(manifest_path) != receipt["original_manifest_sha256"]:
        raise ValueError("Original acquisition manifest changed")
    original = {r["path"]: r for r in json.loads(manifest_path.read_text())["files"]}
    entries = receipt["retired_files"]
    if len({r["path"] for r in entries}) != len(entries) or len(entries) != receipt["files"]:
        raise ValueError("Invalid permanent-deletion inventory")
    for entry in entries:
        if not nonbreast(entry["path"]) or original.get(entry["path"]) != entry:
            raise ValueError("Permanent-deletion receipt does not match original non-breast data")
    return frozenset(r["path"] for r in entries)


def purge(root, expected_archive):
    """Unlink only validated manifest-owned files following explicit user intent."""
    root = Path(root).resolve()
    receipt_path = root/"retirement_manifest.json"
    receipt = json.loads(receipt_path.read_text())
    if receipt.get("status") == "permanently_deleted":
        raise ValueError("Archive already permanently deleted")
    archive = Path(receipt["archive_root"])
    if archive.is_symlink() or archive.resolve() != Path(expected_archive).resolve() or \
            not archive.name.startswith("nonbreast-20261020-") or archive.resolve() in root.parents or \
            root in archive.resolve().parents:
        raise ValueError("Archive target does not match the explicit retired directory")
    if digest(root/"manifest.json") != receipt["original_manifest_sha256"]:
        raise ValueError("Original acquisition manifest changed")
    entries = receipt["retired_files"]
    originals = {e["path"]: e for e in json.loads((root/"manifest.json").read_text())["files"]}
    if len({e["path"] for e in entries}) != len(entries) or len(entries) != receipt["files"]:
        raise ValueError("Invalid deletion inventory")
    expected_files = {archive/e["path"] for e in entries} | {archive/"retirement_manifest.json"}
    discovered = list(archive.rglob("*"))
    if any(p.is_symlink() for p in discovered) or {p for p in discovered if p.is_file()} != expected_files:
        raise ValueError("Unexpected archive contents; refusing permanent deletion")
    if json.loads((archive/"retirement_manifest.json").read_text()) != receipt:
        raise ValueError("Archive receipt differs from the project receipt")
    for entry in entries:
        if not nonbreast(entry["path"]) or originals.get(entry["path"]) != entry:
            raise ValueError("Deletion target is not an original non-breast acquisition file")
        for path in (archive/entry["path"], root/entry["path"]):
            if path.exists() and (path.is_symlink() or not path.is_file() or
                                  digest(path) != entry["sha256"] or path.stat().st_size != entry["bytes"]):
                raise ValueError("A deletion target was modified; refusing to remove it")
    def save(value):
        temporary = receipt_path.with_suffix(".purge.tmp")
        with temporary.open("x") as handle:
            json.dump(value, handle, indent=2, sort_keys=True)
            handle.write("\n")
        temporary.replace(receipt_path)
    receipt.update(status="deletion_in_progress", permanent_deletion_authorized_by="Explicit user request in this chat",
                   permanently_deleted_on="2026-10-20", restorable_from_cleanup_archive=False)
    save(receipt)
    for entry in entries:
        for path in (root/entry["path"], archive/entry["path"]):
            if path.exists():
                path.unlink()
    (archive/"retirement_manifest.json").unlink()
    for path in sorted((p for p in discovered if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        path.rmdir()
    archive.rmdir()
    receipt["status"] = "permanently_deleted"
    save(receipt)
    return dict(permanently_deleted_files=receipt["files"], bytes=receipt["bytes"],
                archive_removed=not archive.exists(), retained_checksum_receipt=str(receipt_path),
                restorable_from_cleanup_archive=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--archive-parent", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--restore", action="store_true")
    parser.add_argument("--purge", action="store_true", help="Permanently delete the explicitly named archive")
    parser.add_argument("--archive-root", type=Path, help="Exact archive directory required for --purge")
    args = parser.parse_args()
    if args.purge:
        if args.restore or args.apply or args.archive_root is None:
            parser.error("--purge requires --archive-root and cannot be combined with restore/apply")
        result = purge(args.snapshot, args.archive_root)
    elif args.restore:
        if args.apply:
            parser.error("Choose retirement or restoration")
        result = restore(args.snapshot)
    else:
        if args.archive_parent is None:
            parser.error("--archive-parent required for retirement planning")
        result = retire(args.snapshot, args.archive_parent, args.apply)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
