from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from media_dedupe.config import ensure_workdirs, load_config
from media_dedupe.executor import execute_plan, restore_manifest
from media_dedupe.hasher import hash_file
from media_dedupe.hasher import hash_candidates
from media_dedupe.planner import build_plan
from media_dedupe.scanner import scan


class ExactDuplicateFlowTest(unittest.TestCase):
    def write_config(self, base: Path) -> Path:
        root = base / "Photos"
        workdir = base / ".media_dedupe"
        config = {
            "root": str(root),
            "workdir": str(workdir),
            "hash_algo": "sha256",
            "media_extensions": [".jpg", ".mp4"],
            "exclude_dir_names": [".media_dedupe", "quarantine"],
            "keep_priority_dirs": [str(root / "2021"), str(root)],
            "low_priority_dir_names": ["phone_backup", "old_disk_backup"],
            "canonical_dir_names": ["2021"],
            "min_duplicate_size": 1,
        }
        config_path = base / "config.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        return config_path

    def test_exact_flow_execute_and_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Photos"
            canonical = root / "2021" / "trip"
            backup = root / "phone_backup" / "DCIM"
            canonical.mkdir(parents=True)
            backup.mkdir(parents=True)

            payload = b"same media content"
            keep_file = canonical / "IMG_0001.jpg"
            duplicate_file = backup / "IMG_0001.jpg"
            unique_file = backup / "unique.mp4"
            keep_file.write_bytes(payload)
            duplicate_file.write_bytes(payload)
            unique_file.write_bytes(b"not a duplicate")

            config_path = self.write_config(base)
            config = load_config(config_path)
            ensure_workdirs(config)

            scan_stats = scan(config)
            self.assertEqual(scan_stats.files_seen, 3)

            hash_stats = hash_candidates(config)
            self.assertEqual(hash_stats.hashed, 2)

            plan_stats = build_plan(config)
            self.assertEqual(plan_stats.groups, 1)
            self.assertEqual(plan_stats.duplicate_files, 1)

            plan = json.loads(plan_stats.plan_path.read_text(encoding="utf-8"))
            group = plan["groups"][0]
            self.assertEqual(group["keep"]["path"], str(keep_file.resolve()))
            self.assertEqual(
                group["delete_candidates"][0]["path"],
                str(duplicate_file.resolve()),
            )

            dry_run_stats = execute_plan(plan_stats.plan_path, dry_run=True)
            self.assertEqual(dry_run_stats.moved, 1)
            self.assertTrue(duplicate_file.exists())

            execute_stats = execute_plan(plan_stats.plan_path)
            self.assertEqual(execute_stats.moved, 1)
            self.assertTrue(keep_file.exists())
            self.assertFalse(duplicate_file.exists())
            self.assertTrue(execute_stats.manifest_path.exists())

            restore_stats = restore_manifest(execute_stats.manifest_path)
            self.assertEqual(restore_stats.restored, 1)
            self.assertTrue(duplicate_file.exists())

    def test_execute_skips_paths_outside_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Photos"
            outside = base / "outside.jpg"
            keep = root / "2021" / "keep.jpg"
            keep.parent.mkdir(parents=True)
            payload = b"same media content"
            keep.write_bytes(payload)
            outside.write_bytes(payload)

            config_path = self.write_config(base)
            config = load_config(config_path)
            ensure_workdirs(config)
            digest = hash_file(keep, "sha256")

            plan_path = config.plans_dir / "tampered.json"
            plan = {
                "plan_id": "tampered",
                "root": str(root.resolve()),
                "workdir": str(config.workdir),
                "groups": [
                    {
                        "group_id": "exact_000001",
                        "hash_algo": "sha256",
                        "hash": digest,
                        "size": len(payload),
                        "keep": {"path": str(keep.resolve())},
                        "delete_candidates": [{"path": str(outside.resolve())}],
                    }
                ],
            }
            plan_path.parent.mkdir(parents=True, exist_ok=True)
            plan_path.write_text(json.dumps(plan), encoding="utf-8")

            stats = execute_plan(plan_path)
            self.assertEqual(stats.moved, 0)
            self.assertEqual(stats.skipped, 1)
            self.assertTrue(outside.exists())


if __name__ == "__main__":
    unittest.main()
