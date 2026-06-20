from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from .config import AppConfig


@dataclass(frozen=True)
class Check:
    level: str
    name: str
    message: str


@dataclass(frozen=True)
class DoctorReport:
    checks: list[Check]

    @property
    def failures(self) -> int:
        return sum(1 for check in self.checks if check.level == "FAIL")

    @property
    def warnings(self) -> int:
        return sum(1 for check in self.checks if check.level == "WARN")

    @property
    def ok(self) -> bool:
        return self.failures == 0


def _existing_parent(path: Path) -> Path:
    current = path
    while not current.exists() and current != current.parent:
        current = current.parent
    return current


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except (OSError, ValueError):
        return False


def run_doctor(config: AppConfig) -> DoctorReport:
    checks: list[Check] = []

    if sys.version_info >= (3, 11):
        checks.append(Check("PASS", "python", f"Python {sys.version.split()[0]}"))
    else:
        checks.append(Check("FAIL", "python", "Python 3.11 or newer is recommended"))

    if config.root.exists() and config.root.is_dir():
        checks.append(Check("PASS", "root", f"Root exists: {config.root}"))
    else:
        checks.append(Check("FAIL", "root", f"Root does not exist or is not a directory: {config.root}"))

    work_parent = _existing_parent(config.workdir)
    if work_parent.exists() and os.access(work_parent, os.W_OK):
        checks.append(Check("PASS", "workdir", f"Workdir parent is writable: {work_parent}"))
    else:
        checks.append(Check("FAIL", "workdir", f"Workdir parent is not writable: {work_parent}"))

    try:
        root_dev = config.root.stat().st_dev
        work_dev = work_parent.stat().st_dev
        if root_dev == work_dev:
            checks.append(Check("PASS", "same_volume", "Root and workdir are on the same filesystem"))
        else:
            checks.append(
                Check(
                    "WARN",
                    "same_volume",
                    "Root and workdir appear to be on different filesystems; execute may copy+delete instead of rename",
                )
            )
    except OSError as exc:
        checks.append(Check("WARN", "same_volume", f"Could not compare filesystem devices: {exc}"))

    if _is_relative_to(config.workdir, config.root):
        if config.workdir.name in config.exclude_dir_names:
            checks.append(Check("PASS", "exclude_workdir", "Workdir is inside root and excluded from scans"))
        else:
            checks.append(
                Check(
                    "FAIL",
                    "exclude_workdir",
                    f"Workdir is inside root but {config.workdir.name!r} is not excluded",
                )
            )
    else:
        checks.append(Check("PASS", "exclude_workdir", "Workdir is outside root"))

    if config.media_extensions:
        checks.append(Check("PASS", "extensions", f"{len(config.media_extensions)} media extensions configured"))
    else:
        checks.append(Check("FAIL", "extensions", "No media extensions configured"))

    if config.hash_algo == "sha256":
        checks.append(Check("PASS", "hash_algo", "Using sha256"))
    elif config.hash_algo == "blake3":
        checks.append(Check("WARN", "hash_algo", "blake3 requires optional package installation"))
    else:
        checks.append(Check("WARN", "hash_algo", f"Using {config.hash_algo}; sha256 is recommended"))

    if config.quarantine_dir.exists():
        checks.append(Check("PASS", "quarantine", f"Quarantine directory exists: {config.quarantine_dir}"))
    else:
        checks.append(Check("WARN", "quarantine", "Quarantine directory does not exist yet; commands will create it"))

    return DoctorReport(checks=checks)


def format_doctor_report(report: DoctorReport) -> str:
    lines = ["Doctor report", ""]
    for check in report.checks:
        lines.append(f"[{check.level}] {check.name}: {check.message}")
    lines.append("")
    lines.append(f"Summary: failures={report.failures} warnings={report.warnings}")
    return "\n".join(lines)

