from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEFAULT_MEDIA_EXTENSIONS = [
    ".jpg",
    ".jpeg",
    ".png",
    ".heic",
    ".webp",
    ".gif",
    ".mp4",
    ".mov",
    ".mkv",
    ".avi",
    ".m4v",
    ".3gp",
]

DEFAULT_EXCLUDE_DIR_NAMES = [
    "#recycle",
    "@Recycle",
    ".media_dedupe",
    "duplicate_quarantine",
    "quarantine",
    ".Trash-1000",
]

DEFAULT_LOW_PRIORITY_DIR_NAMES = [
    "phone_backup",
    "wechat_export",
    "old_disk_backup",
    "backup",
    "bak",
    "tmp",
    "temp",
]

DEFAULT_CANONICAL_DIR_NAMES = [
    "2020",
    "2021",
    "2022",
    "2023",
    "2024",
    "2025",
    "2026",
]


def build_config(
    *,
    root: Path,
    workdir: Path | None = None,
    hash_algo: str = "sha256",
) -> dict[str, Any]:
    root = root.expanduser().resolve()
    if workdir is None:
        workdir = root.parent / ".media_dedupe"
    workdir = workdir.expanduser().resolve()

    priority_dirs = [
        root / "2020",
        root / "2021",
        root / "2022",
        root / "2023",
        root / "2024",
        root / "2025",
        root / "2026",
        root,
    ]

    return {
        "root": str(root),
        "workdir": str(workdir),
        "hash_algo": hash_algo,
        "media_extensions": DEFAULT_MEDIA_EXTENSIONS,
        "exclude_dir_names": DEFAULT_EXCLUDE_DIR_NAMES,
        "keep_priority_dirs": [str(path) for path in priority_dirs],
        "low_priority_dir_names": DEFAULT_LOW_PRIORITY_DIR_NAMES,
        "canonical_dir_names": DEFAULT_CANONICAL_DIR_NAMES,
        "min_duplicate_size": 1,
    }


def write_config(path: Path, data: dict[str, Any], *, force: bool = False) -> Path:
    path = path.expanduser().resolve()
    if path.exists() and not force:
        raise FileExistsError(f"Config already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def prompt_text(label: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    if value:
        return value
    if default is not None:
        return default
    return ""


def interactive_init(output: Path) -> Path:
    print("Create a NAS Media Dedupe config")
    print()
    root_raw = prompt_text("Media root directory", "/vol3/1000/Photos")
    root = Path(root_raw).expanduser()
    workdir_default = str(root.parent / ".media_dedupe")
    workdir_raw = prompt_text("Work directory", workdir_default)
    hash_algo = prompt_text("Hash algorithm", "sha256").lower()
    force = prompt_text("Overwrite existing config? yes/no", "no").lower() in {"yes", "y"}

    data = build_config(root=root, workdir=Path(workdir_raw), hash_algo=hash_algo)
    path = write_config(output, data, force=force)
    print(f"Config written: {path}")
    return path

