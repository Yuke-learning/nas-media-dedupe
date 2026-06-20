from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from media_dedupe.cli import main
from media_dedupe.config import load_config
from media_dedupe.config_wizard import build_config, write_config
from media_dedupe.doctor import run_doctor


class PortableCliTest(unittest.TestCase):
    def test_init_doctor_and_summary_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "Photos"
            root.mkdir()
            config_path = base / "dedupe.config.json"

            main(
                [
                    "init",
                    "--output",
                    str(config_path),
                    "--root",
                    str(root),
                    "--force",
                ]
            )
            config = load_config(config_path)
            self.assertEqual(config.root, root.resolve())
            self.assertEqual(config.hash_algo, "sha256")

            output = io.StringIO()
            with redirect_stdout(output):
                main(["doctor", "--config", str(config_path)])
            self.assertIn("Doctor report", output.getvalue())

            plan_path = config.plans_dir / "exact_test.json"
            plan_path.parent.mkdir(parents=True)
            plan = {
                "plan_id": "exact_test",
                "root": str(root.resolve()),
                "summary": {"groups": 1, "duplicate_files": 1, "duplicate_bytes": 10},
                "groups": [
                    {
                        "keep": {
                            "path": str((root / "2021" / "a.jpg").resolve()),
                            "media_type": "image",
                        },
                        "delete_candidates": [
                            {
                                "path": str((root / "backup" / "a.jpg").resolve()),
                                "media_type": "image",
                            }
                        ],
                    }
                ],
            }
            plan_path.write_text(json.dumps(plan), encoding="utf-8")

            output = io.StringIO()
            with redirect_stdout(output):
                main(["summary", "--plan", str(plan_path)])
            text = output.getvalue()
            self.assertIn("Duplicate files: 1", text)
            self.assertIn("Top delete directories", text)

    def test_build_config_and_doctor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "Photos"
            root.mkdir()
            config_path = Path(tmp) / "config.json"
            write_config(config_path, build_config(root=root))
            report = run_doctor(load_config(config_path))
            self.assertEqual(report.failures, 0)


if __name__ == "__main__":
    unittest.main()

