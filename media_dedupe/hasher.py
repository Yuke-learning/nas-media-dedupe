from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from .config import AppConfig
from . import db


CHUNK_SIZE = 8 * 1024 * 1024


@dataclass(frozen=True)
class HashStats:
    candidates: int
    hashed: int
    errors: int


def _new_hash(algo: str):
    if algo == "blake3":
        try:
            import blake3  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "blake3 is not installed. Use hash_algo=sha256 or install the fast-hash extra."
            ) from exc
        return blake3.blake3()
    if algo == "sha256":
        return hashlib.sha256()
    if algo == "md5":
        return hashlib.md5(usedforsecurity=False)
    raise ValueError(f"Unsupported hash algorithm: {algo}")


def hash_file(path: Path, algo: str) -> str:
    digest = _new_hash(algo)
    with path.open("rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def hash_candidates(config: AppConfig, limit: int | None = None) -> HashStats:
    conn = db.connect(config.db_path)
    db.init_db(conn)
    candidates = db.count_hash_candidates(
        conn,
        root=config.root,
        algo=config.hash_algo,
        min_size=config.min_duplicate_size,
    )
    hashed = 0
    errors = 0

    try:
        for row in db.iter_hash_candidates(
            conn,
            root=config.root,
            algo=config.hash_algo,
            min_size=config.min_duplicate_size,
            limit=limit,
        ):
            path = Path(row["path"])
            try:
                digest = hash_file(path, config.hash_algo)
                db.save_hash(conn, int(row["id"]), config.hash_algo, digest)
                hashed += 1
                db.chunked_commit(conn, hashed, every=100)
            except OSError:
                errors += 1
        conn.commit()
    finally:
        conn.close()

    return HashStats(candidates=candidates, hashed=hashed, errors=errors)

