from __future__ import annotations

import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import AppConfig
from . import db


@dataclass(frozen=True)
class PlanStats:
    plan_path: Path
    groups: int
    duplicate_files: int
    duplicate_bytes: int


def utc_now_slug() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return f"{stamp}_{secrets.token_hex(3)}"


def is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def path_depth(rel_path: str) -> int:
    return len(Path(rel_path).parts)


def keeper_score(row: Any, config: AppConfig) -> tuple[int, int, int, int, int, str]:
    path = Path(row["path"])
    rel_parts = Path(row["rel_path"]).parts
    priority_score = 0
    for index, priority_dir in enumerate(config.keep_priority_dirs):
        if is_relative_to(path, priority_dir):
            priority_score = 10_000 - index
            break

    low_priority_penalty = -2_000 if any(
        part in config.low_priority_dir_names for part in rel_parts
    ) else 0
    canonical_score = 500 if any(
        part in config.canonical_dir_names for part in rel_parts
    ) else 0
    # Earlier mtime is a weak tie-breaker. Convert to a small positive score.
    mtime_score = -int(row["mtime_ns"] or 0) // 1_000_000_000
    shorter_path_score = -len(str(path))
    return (
        priority_score + low_priority_penalty + canonical_score,
        mtime_score,
        shorter_path_score,
        -path_depth(row["rel_path"]),
        -int(row["size"]),
        str(path),
    )


def choose_keeper(group: list[Any], config: AppConfig) -> Any:
    return max(group, key=lambda row: keeper_score(row, config))


def row_to_plan_item(row: Any) -> dict[str, Any]:
    return {
        "path": row["path"],
        "rel_path": row["rel_path"],
        "name": row["name"],
        "size": row["size"],
        "mtime_ns": row["mtime_ns"],
        "ctime_ns": row["ctime_ns"],
        "media_type": row["media_type"],
    }


def build_plan(config: AppConfig, output: Path | None = None) -> PlanStats:
    conn = db.connect(config.db_path)
    db.init_db(conn)
    plan_id = f"exact_{utc_now_slug()}"
    groups: list[dict[str, Any]] = []
    duplicate_files = 0
    duplicate_bytes = 0

    try:
        for index, group in enumerate(
            db.iter_exact_duplicate_groups(
                conn,
                root=config.root,
                algo=config.hash_algo,
                min_size=config.min_duplicate_size,
            ),
            start=1,
        ):
            keep = choose_keeper(group, config)
            delete_rows = [row for row in group if row["id"] != keep["id"]]
            duplicate_files += len(delete_rows)
            duplicate_bytes += sum(int(row["size"]) for row in delete_rows)
            groups.append(
                {
                    "group_id": f"exact_{index:06d}",
                    "type": "exact_hash",
                    "confidence": 1.0,
                    "hash_algo": config.hash_algo,
                    "hash": keep["hash"],
                    "size": keep["size"],
                    "keep": row_to_plan_item(keep),
                    "delete_candidates": [row_to_plan_item(row) for row in delete_rows],
                    "reason": {
                        "rule": "priority_dir_then_canonical_path_then_mtime_then_shorter_path",
                        "note": "same size and same full-file content hash",
                    },
                }
            )
    finally:
        conn.close()

    plan = {
        "plan_id": plan_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "root": str(config.root),
        "workdir": str(config.workdir),
        "mode": "exact",
        "summary": {
            "groups": len(groups),
            "duplicate_files": duplicate_files,
            "duplicate_bytes": duplicate_bytes,
        },
        "groups": groups,
    }

    if output is None:
        output = config.plans_dir / f"{plan_id}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)

    return PlanStats(
        plan_path=output,
        groups=len(groups),
        duplicate_files=duplicate_files,
        duplicate_bytes=duplicate_bytes,
    )
