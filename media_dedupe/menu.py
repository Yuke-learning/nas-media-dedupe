from __future__ import annotations

from pathlib import Path

from .config import ensure_workdirs, load_config
from .config_wizard import interactive_init
from .doctor import format_doctor_report, run_doctor
from .executor import execute_plan, restore_manifest
from .hasher import hash_candidates
from .planner import build_plan
from .reporter import format_plan_summary, latest_plan, summarize_plan
from .scanner import scan


DEFAULT_CONFIG = "dedupe.config.json"


def _prompt(label: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    return value or (default or "")


def _config_path() -> Path:
    return Path(_prompt("Config path", DEFAULT_CONFIG)).expanduser()


def _load_config_interactive():
    path = _config_path()
    config = load_config(path)
    ensure_workdirs(config)
    return path, config


def _latest_plan_interactive(config) -> Path | None:
    default = latest_plan(config.plans_dir)
    value = _prompt("Plan path", str(default) if default else None)
    if not value:
        print("No plan path provided.")
        return None
    return Path(value).expanduser().resolve()


def _confirm_execute(plan_path: Path) -> bool:
    phrase = f"EXECUTE {plan_path.name}"
    print()
    print("This will move duplicate candidates into quarantine.")
    print("It will not delete files, but original duplicate paths will disappear until restored.")
    value = _prompt(f"Type {phrase!r} to continue")
    return value == phrase


def run_menu() -> None:
    while True:
        print()
        print("NAS Media Dedupe")
        print()
        print("1. Init config")
        print("2. Doctor checks")
        print("3. Scan media library")
        print("4. Hash duplicate candidates")
        print("5. Build exact duplicate plan")
        print("6. Show latest plan summary")
        print("7. Execute dry-run")
        print("8. Execute quarantine move")
        print("9. Restore from manifest")
        print("0. Exit")
        print()
        choice = _prompt("Choose")

        try:
            if choice == "1":
                output = Path(_prompt("Output config", DEFAULT_CONFIG)).expanduser()
                interactive_init(output)
            elif choice == "2":
                _, config = _load_config_interactive()
                print(format_doctor_report(run_doctor(config)))
            elif choice == "3":
                _, config = _load_config_interactive()
                stats = scan(config)
                print(
                    f"scan complete: scan_id={stats.scan_id} files_seen={stats.files_seen} "
                    f"changed={stats.files_changed} errors={stats.errors}"
                )
            elif choice == "4":
                _, config = _load_config_interactive()
                stats = hash_candidates(config)
                print(
                    f"hash complete: candidates={stats.candidates} hashed={stats.hashed} "
                    f"errors={stats.errors}"
                )
            elif choice == "5":
                _, config = _load_config_interactive()
                stats = build_plan(config)
                print(
                    f"plan complete: path={stats.plan_path} groups={stats.groups} "
                    f"duplicate_files={stats.duplicate_files} duplicate_bytes={stats.duplicate_bytes}"
                )
            elif choice == "6":
                _, config = _load_config_interactive()
                plan_path = _latest_plan_interactive(config)
                if plan_path:
                    print(format_plan_summary(summarize_plan(plan_path)))
            elif choice == "7":
                _, config = _load_config_interactive()
                plan_path = _latest_plan_interactive(config)
                if plan_path:
                    stats = execute_plan(plan_path, dry_run=True)
                    print(
                        f"dry-run complete: manifest={stats.manifest_path} moved={stats.moved} "
                        f"skipped={stats.skipped} errors={stats.errors}"
                    )
            elif choice == "8":
                _, config = _load_config_interactive()
                plan_path = _latest_plan_interactive(config)
                if plan_path and _confirm_execute(plan_path):
                    stats = execute_plan(plan_path, dry_run=False)
                    print(
                        f"execute complete: manifest={stats.manifest_path} moved={stats.moved} "
                        f"skipped={stats.skipped} errors={stats.errors}"
                    )
                else:
                    print("Execute cancelled.")
            elif choice == "9":
                manifest = Path(_prompt("Manifest path")).expanduser().resolve()
                dry_run = _prompt("Dry-run? yes/no", "yes").lower() not in {"no", "n"}
                stats = restore_manifest(manifest, dry_run=dry_run)
                mode = "dry-run" if stats.dry_run else "restore"
                print(
                    f"{mode} complete: restored={stats.restored} skipped={stats.skipped} "
                    f"errors={stats.errors}"
                )
            elif choice == "0":
                return
            else:
                print("Unknown choice.")
        except KeyboardInterrupt:
            print()
            print("Cancelled.")
        except Exception as exc:  # noqa: BLE001 - menu should not crash to traceback for users
            print(f"Error: {exc}")

