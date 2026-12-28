"""Entry point for ANZISH SHOPPING CENTER - POS Software (Final Phase 3)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure package root is on sys.path regardless of working directory
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from audit.service import AuditService  # noqa: E402
from backup.service import BackupService  # noqa: E402
from database.seed import initialize_database  # noqa: E402
from modules.settings.service import SettingsService  # noqa: E402
from recovery.crash_handler import configure_logging  # noqa: E402
from ui.app import AnzishPOSApp  # noqa: E402


def _run_headless_backup() -> int:
    """Create a verified scheduled backup cleanly without launching the GUI."""
    logger = configure_logging()
    db = initialize_database()
    try:
        settings = SettingsService(db)
        audit = AuditService(db)
        backup_svc = BackupService(db, settings, audit)
        use_usb = settings.get_bool("usb_backup_enabled", False)
        use_cloud = settings.get_bool("cloud_backup_enabled", False)
        rec, usb_res, cloud_res = backup_svc.create_backup(
            "Daily",
            skip_if_unchanged=True,
            also_usb=use_usb,
            also_cloud=use_cloud,
        )
        backup_svc.apply_retention_policy()
        if rec is not None:
            logger.info("Scheduled Windows backup created: %s", rec.file_path)
            print(f"BACKUP_OK: {rec.file_path}")
        else:
            print("BACKUP_SKIPPED: Database unchanged since last verified backup.")
        if usb_res is not None:
            print(f"USB_BACKUP: {usb_res.message}")
        if cloud_res is not None:
            print(f"CLOUD_BACKUP: {cloud_res.message}")
        return 0
    except Exception as exc:
        logger.error("Headless scheduled backup failed: %s", exc)
        print(f"BACKUP_ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.safe_shutdown()


def main() -> None:
    """Launch the Anzish Shopping Center POS desktop application or CLI backup task."""
    parser = argparse.ArgumentParser(description="Anzish Shopping Center POS")
    parser.add_argument(
        "--backup-only",
        action="store_true",
        help="Run a verified database backup without opening the GUI.",
    )
    args, _unknown = parser.parse_known_args()

    if args.backup_only:
        raise SystemExit(_run_headless_backup())

    app = AnzishPOSApp()
    app.mainloop()


if __name__ == "__main__":
    main()
