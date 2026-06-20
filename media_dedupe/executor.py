from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .hasher import hash_file


@dataclass(frozen=True)
class ExecuteStats:
    manifest_path: Path
    moved: int
    skipped: int
    errors: int
    dry_run: bool


@dataclass(frozen=True)
class RestoreStats:
    restored: int
    skipped: int
    errors: int
    dry_run: bool


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def unique_destination(path: Path) -> Path:
    if not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    for index in range(1, 10_000):
        candidate = path.with_name(f"{stem}__dup{index}{suffix}")
        if not candidate.exists():
            return candidate
    raise FileExistsError(f"Unable to find available destination for {path}")


def is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except (OSError, ValueError):
        return False


def validate_candidate(path: Path, expected_size: int, hash_algo: str, expected_hash: str) -> str | None:
    if not path.exists():
        return "missing"
    if not path.is_file():
        return "not_file"
    stat = path.stat()
    if stat.st_size != expected_size:
        return "size_changed"
    digest = hash_file(path, hash_algo)
    if digest != expected_hash:
        return "hash_changed"
    return None


def validate_plan_path(path: Path, root: Path) -> str | None:
    if not is_relative_to(path, root):
        return "outside_root"
    return None


def execute_plan(plan_path: Path, dry_run: bool = False) -> ExecuteStats:
    plan = load_json(plan_path)
    plan_id = plan["plan_id"]
    workdir = Path(plan["workdir"])
    root = Path(plan["root"])
    quarantine_root = workdir / "quarantine" / plan_id
    manifest_path = quarantine_root / "manifest.json"
    moved: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for group in plan.get("groups", []):
        expected_hash = group["hash"]
        hash_algo = group["hash_algo"]
        expected_size = int(group["size"])
        keep_path = Path(group["keep"]["path"])
        keep_problem = (
            validate_plan_path(keep_path, root)
            or validate_candidate(keep_path, expected_size, hash_algo, expected_hash)
        )
        if keep_problem:
            for candidate in group.get("delete_candidates", []):
                skipped.append(
                    {
                        "path": str(candidate.get("path")),
                        "reason": f"keep_{keep_problem}",
                        "group_id": group["group_id"],
                    }
                )
            continue

        for candidate in group.get("delete_candidates", []):
            src = Path(candidate["path"])
            try:
                reason = (
                    validate_plan_path(src, root)
                    or validate_candidate(src, expected_size, hash_algo, expected_hash)
                )
                if reason:
                    skipped.append({"path": str(src), "reason": reason, "group_id": group["group_id"]})
                    continue

                try:
                    rel_path = src.relative_to(root)
                except ValueError:
                    rel_path = Path(src.name)
                dst = unique_destination(quarantine_root / rel_path)

                record = {
                    "group_id": group["group_id"],
                    "source_path": str(src),
                    "quarantine_path": str(dst),
                    "keep_path": group["keep"]["path"],
                    "size": expected_size,
                    "hash_algo": hash_algo,
                    "hash": expected_hash,
                }
                if dry_run:
                    moved.append(record)
                    continue

                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst))
                moved.append(record)
            except Exception as exc:  # noqa: BLE001 - keep manifest errors explicit
                errors.append(
                    {
                        "path": str(candidate.get("path")),
                        "group_id": group.get("group_id"),
                        "error": str(exc),
                    }
                )

    manifest = {
        "plan_id": plan_id,
        "plan_path": str(plan_path),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dry_run": dry_run,
        "root": str(root),
        "quarantine_root": str(quarantine_root),
        "moved": moved,
        "skipped": skipped,
        "errors": errors,
    }
    if not dry_run:
        write_json(manifest_path, manifest)
    else:
        manifest_path = plan_path.with_suffix(".dry-run-manifest.json")
        write_json(manifest_path, manifest)

    return ExecuteStats(
        manifest_path=manifest_path,
        moved=len(moved),
        skipped=len(skipped),
        errors=len(errors),
        dry_run=dry_run,
    )


def restore_manifest(manifest_path: Path, dry_run: bool = False) -> RestoreStats:
    manifest = load_json(manifest_path)
    restored = 0
    skipped = 0
    errors = 0

    for item in manifest.get("moved", []):
        src = Path(item["quarantine_path"])
        dst = Path(item["source_path"])
        try:
            if not src.exists():
                skipped += 1
                continue
            if dst.exists():
                skipped += 1
                continue
            if dry_run:
                restored += 1
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            restored += 1
        except Exception:
            errors += 1

    return RestoreStats(restored=restored, skipped=skipped, errors=errors, dry_run=dry_run)
