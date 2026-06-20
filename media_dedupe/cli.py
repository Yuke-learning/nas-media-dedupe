from __future__ import annotations

import argparse
from pathlib import Path

from .config import ensure_workdirs, load_config
from .config_wizard import build_config, interactive_init, write_config
from .doctor import format_doctor_report, run_doctor
from .executor import execute_plan, restore_manifest
from .hasher import hash_candidates
from .menu import run_menu
from .planner import build_plan
from .reporter import format_plan_summary, latest_plan, summarize_plan
from .scanner import scan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="media-dedupe",
        description="Safe exact duplicate detection for NAS media directories.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("menu", help="Open the interactive menu.")

    init_parser = subparsers.add_parser("init", help="Create a config file.")
    init_parser.add_argument("--output", default="dedupe.config.json")
    init_parser.add_argument("--root")
    init_parser.add_argument("--workdir")
    init_parser.add_argument("--hash-algo", default="sha256")
    init_parser.add_argument("--force", action="store_true")

    doctor_parser = subparsers.add_parser("doctor", help="Check config and runtime safety.")
    doctor_parser.add_argument("--config", required=True)

    scan_parser = subparsers.add_parser("scan", help="Scan media files into SQLite.")
    scan_parser.add_argument("--config", required=True)

    hash_parser = subparsers.add_parser("hash", help="Hash same-size duplicate candidates.")
    hash_parser.add_argument("--config", required=True)
    hash_parser.add_argument("--limit", type=int)

    plan_parser = subparsers.add_parser("plan", help="Build a JSON duplicate review plan.")
    plan_parser.add_argument("--config", required=True)
    plan_parser.add_argument("--output")

    summary_parser = subparsers.add_parser("summary", help="Show a duplicate plan summary.")
    summary_parser.add_argument("--plan")
    summary_parser.add_argument("--config")

    execute_parser = subparsers.add_parser("execute", help="Move plan candidates to quarantine.")
    execute_parser.add_argument("--plan", required=True)
    execute_parser.add_argument("--dry-run", action="store_true")

    restore_parser = subparsers.add_parser("restore", help="Restore files from a manifest.")
    restore_parser.add_argument("--manifest", required=True)
    restore_parser.add_argument("--dry-run", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "menu":
        run_menu()
    elif args.command == "init":
        output = Path(args.output).expanduser().resolve()
        if args.root:
            data = build_config(
                root=Path(args.root),
                workdir=Path(args.workdir) if args.workdir else None,
                hash_algo=args.hash_algo,
            )
            path = write_config(output, data, force=args.force)
            print(f"config written: {path}")
        else:
            interactive_init(output)
    elif args.command == "doctor":
        config = load_config(args.config)
        report = run_doctor(config)
        print(format_doctor_report(report))
        if not report.ok:
            raise SystemExit(2)
    elif args.command == "scan":
        config = load_config(args.config)
        ensure_workdirs(config)
        stats = scan(config)
        print(
            f"scan complete: scan_id={stats.scan_id} "
            f"files_seen={stats.files_seen} changed={stats.files_changed} errors={stats.errors}"
        )
    elif args.command == "hash":
        config = load_config(args.config)
        ensure_workdirs(config)
        stats = hash_candidates(config, limit=args.limit)
        print(
            f"hash complete: candidates={stats.candidates} "
            f"hashed={stats.hashed} errors={stats.errors}"
        )
    elif args.command == "plan":
        config = load_config(args.config)
        ensure_workdirs(config)
        output = Path(args.output).expanduser().resolve() if args.output else None
        stats = build_plan(config, output=output)
        print(
            f"plan complete: path={stats.plan_path} groups={stats.groups} "
            f"duplicate_files={stats.duplicate_files} duplicate_bytes={stats.duplicate_bytes}"
        )
    elif args.command == "summary":
        if args.plan:
            plan_path = Path(args.plan).expanduser().resolve()
        elif args.config:
            config = load_config(args.config)
            plan_path = latest_plan(config.plans_dir)
            if plan_path is None:
                raise SystemExit("No plan found.")
        else:
            raise SystemExit("Provide --plan or --config.")
        print(format_plan_summary(summarize_plan(plan_path)))
    elif args.command == "execute":
        stats = execute_plan(Path(args.plan).expanduser().resolve(), dry_run=args.dry_run)
        mode = "dry-run" if stats.dry_run else "execute"
        print(
            f"{mode} complete: manifest={stats.manifest_path} "
            f"moved={stats.moved} skipped={stats.skipped} errors={stats.errors}"
        )
    elif args.command == "restore":
        stats = restore_manifest(Path(args.manifest).expanduser().resolve(), dry_run=args.dry_run)
        mode = "dry-run" if stats.dry_run else "restore"
        print(
            f"{mode} complete: restored={stats.restored} skipped={stats.skipped} errors={stats.errors}"
        )
    else:
        parser.error(f"Unknown command: {args.command}")
