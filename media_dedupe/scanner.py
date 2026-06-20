from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from .config import AppConfig
from . import db


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".gif"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".m4v", ".3gp"}


@dataclass(frozen=True)
class ScanStats:
    scan_id: int
    files_seen: int
    files_changed: int
    errors: int


def media_type_for_ext(ext: str) -> str:
    if ext in IMAGE_EXTENSIONS:
        return "image"
    if ext in VIDEO_EXTENSIONS:
        return "video"
    return "other"


def path_hash(path: Path) -> str:
    return hashlib.sha256(str(path).encode("utf-8", errors="surrogateescape")).hexdigest()


def should_skip_dir(path: Path, config: AppConfig) -> bool:
    return path.name in config.exclude_dir_names


def iter_media_files(config: AppConfig) -> Iterator[Path]:
    stack = [config.root]
    while stack:
        directory = stack.pop()
        try:
            with os.scandir(directory) as entries:
                dirs: list[Path] = []
                for entry in entries:
                    entry_path = Path(entry.path)
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            if not should_skip_dir(entry_path, config):
                                dirs.append(entry_path)
                        elif entry.is_file(follow_symlinks=False):
                            if entry_path.suffix.lower() in config.media_extensions:
                                yield entry_path
                    except OSError:
                        continue
                stack.extend(reversed(sorted(dirs)))
        except OSError:
            continue


def scan(config: AppConfig) -> ScanStats:
    if not config.root.exists():
        raise FileNotFoundError(f"Scan root does not exist: {config.root}")
    if not config.root.is_dir():
        raise NotADirectoryError(f"Scan root is not a directory: {config.root}")

    conn = db.connect(config.db_path)
    db.init_db(conn)
    scan_id = db.start_scan(conn, config.root)
    files_seen = 0
    files_changed = 0
    errors = 0

    try:
        for files_seen, file_path in enumerate(iter_media_files(config), start=1):
            try:
                stat = file_path.stat()
                rel_path = file_path.relative_to(config.root).as_posix()
                ext = file_path.suffix.lower()
                changed = db.upsert_file(
                    conn,
                    root=config.root,
                    path=file_path,
                    rel_path=rel_path,
                    path_hash=path_hash(file_path),
                    name=file_path.name,
                    ext=ext,
                    media_type=media_type_for_ext(ext),
                    size=stat.st_size,
                    dev=stat.st_dev,
                    inode=stat.st_ino,
                    mtime_ns=stat.st_mtime_ns,
                    ctime_ns=stat.st_ctime_ns,
                    mode=stat.st_mode,
                    scan_id=scan_id,
                )
                if changed:
                    files_changed += 1
                db.chunked_commit(conn, files_seen)
            except OSError:
                errors += 1
        conn.commit()
        db.finish_scan(conn, scan_id, config.root, files_seen)
    finally:
        conn.close()

    return ScanStats(
        scan_id=scan_id,
        files_seen=files_seen,
        files_changed=files_changed,
        errors=errors,
    )
