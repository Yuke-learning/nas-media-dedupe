from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PlanSummary:
    plan_path: Path
    plan_id: str
    root: str
    groups: int
    duplicate_files: int
    duplicate_bytes: int
    delete_media: Counter[str]
    delete_top_dirs: Counter[str]
    keep_top_dirs: Counter[str]
    group_sizes: Counter[int]
    outside_paths: int


def format_bytes(value: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    size = float(value)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{value} B"


def _top_dir(path: str, root: Path) -> str:
    try:
        rel = Path(path).resolve().relative_to(root.resolve())
        return rel.parts[0] if rel.parts else "."
    except (OSError, ValueError):
        return "<outside-root>"


def summarize_plan(plan_path: Path) -> PlanSummary:
    data: dict[str, Any] = json.loads(plan_path.read_text(encoding="utf-8"))
    root = Path(data["root"])
    delete_media: Counter[str] = Counter()
    delete_top_dirs: Counter[str] = Counter()
    keep_top_dirs: Counter[str] = Counter()
    group_sizes: Counter[int] = Counter()
    outside_paths = 0

    for group in data.get("groups", []):
        keep_path = group["keep"]["path"]
        keep_dir = _top_dir(keep_path, root)
        keep_top_dirs[keep_dir] += 1
        if keep_dir == "<outside-root>":
            outside_paths += 1

        delete_candidates = group.get("delete_candidates", [])
        group_sizes[len(delete_candidates) + 1] += 1
        for item in delete_candidates:
            delete_media[item.get("media_type", "unknown")] += 1
            delete_dir = _top_dir(item["path"], root)
            delete_top_dirs[delete_dir] += 1
            if delete_dir == "<outside-root>":
                outside_paths += 1

    summary = data.get("summary", {})
    return PlanSummary(
        plan_path=plan_path,
        plan_id=str(data.get("plan_id", "")),
        root=str(root),
        groups=int(summary.get("groups", 0)),
        duplicate_files=int(summary.get("duplicate_files", 0)),
        duplicate_bytes=int(summary.get("duplicate_bytes", 0)),
        delete_media=delete_media,
        delete_top_dirs=delete_top_dirs,
        keep_top_dirs=keep_top_dirs,
        group_sizes=group_sizes,
        outside_paths=outside_paths,
    )


def _format_counter(counter: Counter[Any], limit: int = 10) -> list[str]:
    if not counter:
        return ["  none"]
    return [f"  {key}: {value}" for key, value in counter.most_common(limit)]


def format_plan_summary(summary: PlanSummary) -> str:
    lines = [
        "Plan summary",
        "",
        f"Plan: {summary.plan_path}",
        f"Plan ID: {summary.plan_id}",
        f"Root: {summary.root}",
        f"Groups: {summary.groups}",
        f"Duplicate files: {summary.duplicate_files}",
        f"Duplicate bytes: {summary.duplicate_bytes} ({format_bytes(summary.duplicate_bytes)})",
        f"Outside-root paths: {summary.outside_paths}",
        "",
        "Delete media:",
        *_format_counter(summary.delete_media),
        "",
        "Top delete directories:",
        *_format_counter(summary.delete_top_dirs),
        "",
        "Top keep directories:",
        *_format_counter(summary.keep_top_dirs),
        "",
        "Group sizes:",
        *_format_counter(summary.group_sizes),
    ]
    return "\n".join(lines)


def latest_plan(plans_dir: Path) -> Path | None:
    plans = sorted(plans_dir.glob("exact_*.json"), key=lambda path: path.stat().st_mtime)
    plans = [path for path in plans if not path.name.endswith(".dry-run-manifest.json")]
    if not plans:
        return None
    return plans[-1]

