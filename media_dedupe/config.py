from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AppConfig:
    root: Path
    workdir: Path
    hash_algo: str
    media_extensions: frozenset[str]
    exclude_dir_names: frozenset[str]
    keep_priority_dirs: tuple[Path, ...]
    low_priority_dir_names: frozenset[str]
    canonical_dir_names: frozenset[str]
    min_duplicate_size: int = 1

    @property
    def db_path(self) -> Path:
        return self.workdir / "dedupe.sqlite"

    @property
    def plans_dir(self) -> Path:
        return self.workdir / "plans"

    @property
    def quarantine_dir(self) -> Path:
        return self.workdir / "quarantine"

    @property
    def logs_dir(self) -> Path:
        return self.workdir / "logs"


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path).expanduser()
    with config_path.open("r", encoding="utf-8") as f:
        raw: dict[str, Any] = json.load(f)

    root = Path(raw["root"]).expanduser().resolve()
    workdir = Path(raw["workdir"]).expanduser().resolve()
    extensions = {
        ext.lower() if ext.startswith(".") else f".{ext.lower()}"
        for ext in raw.get("media_extensions", [])
    }

    hash_algo = str(raw.get("hash_algo", "sha256")).lower()
    if hash_algo not in {"sha256", "blake3", "md5"}:
        raise ValueError(f"Unsupported hash algorithm: {hash_algo}")

    return AppConfig(
        root=root,
        workdir=workdir,
        hash_algo=hash_algo,
        media_extensions=frozenset(extensions),
        exclude_dir_names=frozenset(raw.get("exclude_dir_names", [])),
        keep_priority_dirs=tuple(
            Path(p).expanduser().resolve() for p in raw.get("keep_priority_dirs", [])
        ),
        low_priority_dir_names=frozenset(raw.get("low_priority_dir_names", [])),
        canonical_dir_names=frozenset(raw.get("canonical_dir_names", [])),
        min_duplicate_size=int(raw.get("min_duplicate_size", 1)),
    )


def ensure_workdirs(config: AppConfig) -> None:
    config.workdir.mkdir(parents=True, exist_ok=True)
    config.plans_dir.mkdir(parents=True, exist_ok=True)
    config.quarantine_dir.mkdir(parents=True, exist_ok=True)
    config.logs_dir.mkdir(parents=True, exist_ok=True)

