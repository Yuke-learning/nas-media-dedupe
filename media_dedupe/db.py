from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Iterable, Iterator


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS scans (
  id INTEGER PRIMARY KEY,
  root TEXT NOT NULL,
  started_at INTEGER NOT NULL,
  completed_at INTEGER,
  files_seen INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS files (
  id INTEGER PRIMARY KEY,
  root TEXT NOT NULL,
  path TEXT NOT NULL UNIQUE,
  rel_path TEXT NOT NULL,
  path_hash TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  ext TEXT NOT NULL,
  media_type TEXT NOT NULL,
  size INTEGER NOT NULL,
  dev INTEGER,
  inode INTEGER,
  mtime_ns INTEGER,
  ctime_ns INTEGER,
  mode INTEGER,
  exists_flag INTEGER DEFAULT 1,
  last_seen_scan_id INTEGER,
  scan_status TEXT DEFAULT 'ok',
  error TEXT,
  updated_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_files_root_exists ON files(root, exists_flag);
CREATE INDEX IF NOT EXISTS idx_files_size ON files(size);
CREATE INDEX IF NOT EXISTS idx_files_rel_path ON files(rel_path);

CREATE TABLE IF NOT EXISTS file_hashes (
  file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
  algo TEXT NOT NULL,
  hash TEXT NOT NULL,
  hashed_at INTEGER NOT NULL,
  PRIMARY KEY (file_id, algo)
);

CREATE INDEX IF NOT EXISTS idx_file_hashes_algo_hash ON file_hashes(algo, hash);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def start_scan(conn: sqlite3.Connection, root: Path) -> int:
    cur = conn.execute(
        "INSERT INTO scans(root, started_at) VALUES (?, ?)",
        (str(root), int(time.time())),
    )
    conn.commit()
    return int(cur.lastrowid)


def finish_scan(conn: sqlite3.Connection, scan_id: int, root: Path, files_seen: int) -> None:
    now = int(time.time())
    conn.execute(
        "UPDATE scans SET completed_at = ?, files_seen = ? WHERE id = ?",
        (now, files_seen, scan_id),
    )
    conn.execute(
        """
        UPDATE files
        SET exists_flag = 0, updated_at = ?
        WHERE root = ? AND last_seen_scan_id != ?
        """,
        (now, str(root), scan_id),
    )
    conn.commit()


def upsert_file(
    conn: sqlite3.Connection,
    *,
    root: Path,
    path: Path,
    rel_path: str,
    path_hash: str,
    name: str,
    ext: str,
    media_type: str,
    size: int,
    dev: int,
    inode: int,
    mtime_ns: int,
    ctime_ns: int,
    mode: int,
    scan_id: int,
) -> bool:
    now = int(time.time())
    existing = conn.execute(
        "SELECT id, size, dev, inode, mtime_ns FROM files WHERE path = ?",
        (str(path),),
    ).fetchone()
    changed = (
        existing is None
        or existing["size"] != size
        or existing["dev"] != dev
        or existing["inode"] != inode
        or existing["mtime_ns"] != mtime_ns
    )

    conn.execute(
        """
        INSERT INTO files(
          root, path, rel_path, path_hash, name, ext, media_type, size, dev,
          inode, mtime_ns, ctime_ns, mode, exists_flag, last_seen_scan_id,
          scan_status, error, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 'ok', NULL, ?)
        ON CONFLICT(path) DO UPDATE SET
          rel_path = excluded.rel_path,
          name = excluded.name,
          ext = excluded.ext,
          media_type = excluded.media_type,
          size = excluded.size,
          dev = excluded.dev,
          inode = excluded.inode,
          mtime_ns = excluded.mtime_ns,
          ctime_ns = excluded.ctime_ns,
          mode = excluded.mode,
          exists_flag = 1,
          last_seen_scan_id = excluded.last_seen_scan_id,
          scan_status = 'ok',
          error = NULL,
          updated_at = excluded.updated_at
        """,
        (
            str(root),
            str(path),
            rel_path,
            path_hash,
            name,
            ext,
            media_type,
            size,
            dev,
            inode,
            mtime_ns,
            ctime_ns,
            mode,
            scan_id,
            now,
        ),
    )
    if changed and existing is not None:
        conn.execute("DELETE FROM file_hashes WHERE file_id = ?", (existing["id"],))
    return changed


def iter_hash_candidates(
    conn: sqlite3.Connection,
    *,
    root: Path,
    algo: str,
    min_size: int,
    limit: int | None = None,
) -> Iterator[sqlite3.Row]:
    params: list[object] = [str(root), min_size, algo]
    limit_sql = ""
    if limit is not None:
        limit_sql = "LIMIT ?"
        params.append(limit)
    sql = f"""
      SELECT f.*
      FROM files f
      JOIN (
        SELECT size
        FROM files
        WHERE root = ? AND exists_flag = 1 AND size >= ?
        GROUP BY size
        HAVING COUNT(*) > 1
      ) s ON s.size = f.size
      LEFT JOIN file_hashes h ON h.file_id = f.id AND h.algo = ?
      WHERE f.exists_flag = 1 AND h.file_id IS NULL
      ORDER BY f.size DESC, f.path
      {limit_sql}
    """
    yield from conn.execute(sql, params)


def count_hash_candidates(
    conn: sqlite3.Connection,
    *,
    root: Path,
    algo: str,
    min_size: int,
) -> int:
    row = conn.execute(
        """
        SELECT COUNT(*) AS n
        FROM files f
        JOIN (
          SELECT size
          FROM files
          WHERE root = ? AND exists_flag = 1 AND size >= ?
          GROUP BY size
          HAVING COUNT(*) > 1
        ) s ON s.size = f.size
        LEFT JOIN file_hashes h ON h.file_id = f.id AND h.algo = ?
        WHERE f.exists_flag = 1 AND h.file_id IS NULL
        """,
        (str(root), min_size, algo),
    ).fetchone()
    return int(row["n"])


def save_hash(conn: sqlite3.Connection, file_id: int, algo: str, digest: str) -> None:
    conn.execute(
        """
        INSERT INTO file_hashes(file_id, algo, hash, hashed_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(file_id, algo) DO UPDATE SET
          hash = excluded.hash,
          hashed_at = excluded.hashed_at
        """,
        (file_id, algo, digest, int(time.time())),
    )


def iter_exact_duplicate_groups(
    conn: sqlite3.Connection,
    *,
    root: Path,
    algo: str,
    min_size: int,
) -> Iterator[list[sqlite3.Row]]:
    groups = conn.execute(
        """
        SELECT h.algo, h.hash, f.size, COUNT(*) AS n
        FROM file_hashes h
        JOIN files f ON f.id = h.file_id
        WHERE f.root = ? AND f.exists_flag = 1 AND h.algo = ? AND f.size >= ?
        GROUP BY h.algo, h.hash, f.size
        HAVING COUNT(*) > 1
        ORDER BY f.size DESC, h.hash
        """,
        (str(root), algo, min_size),
    ).fetchall()

    for group in groups:
        rows = conn.execute(
            """
            SELECT f.*, h.algo, h.hash
            FROM files f
            JOIN file_hashes h ON h.file_id = f.id
            WHERE f.root = ?
              AND f.exists_flag = 1
              AND h.algo = ?
              AND h.hash = ?
              AND f.size = ?
            ORDER BY f.path
            """,
            (str(root), group["algo"], group["hash"], group["size"]),
        ).fetchall()
        yield list(rows)


def count_files(conn: sqlite3.Connection, root: Path) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM files WHERE root = ? AND exists_flag = 1",
        (str(root),),
    ).fetchone()
    return int(row["n"])


def count_exact_groups(conn: sqlite3.Connection, root: Path, algo: str, min_size: int) -> int:
    row = conn.execute(
        """
        SELECT COUNT(*) AS n
        FROM (
          SELECT h.hash, f.size
          FROM file_hashes h
          JOIN files f ON f.id = h.file_id
          WHERE f.root = ? AND f.exists_flag = 1 AND h.algo = ? AND f.size >= ?
          GROUP BY h.hash, f.size
          HAVING COUNT(*) > 1
        )
        """,
        (str(root), algo, min_size),
    ).fetchone()
    return int(row["n"])


def chunked_commit(conn: sqlite3.Connection, index: int, every: int = 500) -> None:
    if index % every == 0:
        conn.commit()

