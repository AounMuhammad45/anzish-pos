# ANZISH SHOPPING CENTER – POS & Retail Business Management Software (Phase 1, Phase 2 & Phase 3)

Offline-first Windows Point of Sale (POS), Inventory, Purchasing, Customers, Suppliers, Expenses, Financial Reporting, Automatic Backup, Data Recovery, and Security Desktop Application built with Python 3, CustomTkinter, SQLite (WAL), and SQLAlchemy for **Anzish Shopping Center** (Cosmetics & General Store).

## Business Information
- **Shop Name:** Anzish Shopping Center
- **Address:** Block 57, Nizamabad, Norang Shah Road, Dera Ghazi Khan, Pakistan
- **Contact:** `03377907400`
- **Currency:** Pakistani Rupees (`PKR`)
- **Application Language:** English

---

## Implemented Modules (Phase 1 + Phase 2 + Phase 3)

1. **Authentication, User Roles & Password Security (`security/`)**
   - Login gate on startup (`LoginFrame`) supporting `Admin` and `Cashier` roles.
   - PBKDF2-HMAC-SHA256 salted password hashing (`260,000` iterations, 16-byte random salt via `security/password.py`).
   - Role-based access control (RBAC) restricting Cashiers to Billing, Products (read-only), Sales History, and Sales Returns while reserving Inventory, Adjustments, Purchases, Expenses, Customers, Suppliers, Reports, Backup & Recovery, Audit Logs, User Management, and Settings for Admins.
   - User Management view (`security/view.py`) with create/update/activate/deactivate, password change dialog, admin password reset, and last-active-Admin protection.
   - Default seeded administrator account: username `admin` / password `admin123` (change immediately after first login).
2. **Audit Log System (`audit/`)**
   - Append-only `audit_logs` table tracking login/logout events, failed logins, user changes, manual/scheduled backups, database restores, product/inventory changes, sales/refunds, purchases, and settings updates with sensitive secret redaction.
   - Read-only Audit Log viewer (`audit/view.py`) with user/action/entity/date filters and CSV export.
3. **Database Safety & Reliability (`database/connection.py`, `database/migrations.py`)**
   - SQLite `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=FULL`, `PRAGMA foreign_keys=ON`, and `PRAGMA busy_timeout=10000` for file-backed databases.
   - Thread-safe engine lock (`RLock`), WAL passive/truncate checkpoints, integrity checks (`PRAGMA integrity_check`), and atomic transaction helpers (`session_scope()`).
   - Automatic pre-migration safety backup (`Before_Update`) prior to applying idempotent Phase 2 and Phase 3 schema migrations (`apply_phase2_migrations()`, `apply_phase3_migrations()`).
4. **Automatic & Manual Backup System (`backup/`)**
   - Online SQLite hot backups via Python's `sqlite3.Connection.backup()` API into structured subfolders (`Daily/`, `Weekly/`, `Monthly/`, `Manual/`, `Before_Update/`, `Before_Restore/`).
   - Post-backup verification (`verify_backup_file`) checking file existence, SHA-256 digest, `PRAGMA integrity_check`, and core table readability.
   - Business-data fingerprint deduplication (`last_backup_fingerprint`) so scheduled backups skip unchanged idle periods without creating empty duplicate files.
   - Background `BackupScheduler` daemon honoring configurable intervals (`Off`, `Hourly`, `Every 4 Hours`, `Every 12 Hours`, `Daily`, `Weekly`, `Monthly`) and retention counts.
   - One-click **Backup to USB** with Windows removable-drive detection (`usb_backup.py`).
   - Optional **Cloud Backup** abstraction (`cloud_provider.py`): automatic sync to a local Google Drive / OneDrive Desktop sync folder, plus a Google Drive OAuth API adapter (`GoogleDriveAPIProvider`) when user OAuth client credentials are supplied.
   - CLI backup entrypoint (`AnzishPOS.exe --backup-only` or `python main.py --backup-only`) for headless scheduled backups.
5. **Data Recovery & Power-Failure Protection (`recovery/`)**
   - Safe verified restore (`RestoreService`): verifies the selected backup first, creates a `Before_Restore` snapshot of the current database, safely disposes active SQLite connections and WAL sidecar files, restores atomically, reinitializes the engine, and automatically rolls back on failure.
   - `SessionShutdownGuard` (`.session_active.json`) detects unclean shutdowns / power losses on next launch and prompts a non-intrusive status notice without deleting data.
   - Rotating logs (`logs/anzish_pos.log`, `logs/diagnostic_crash.log`) with sensitive credential/token redaction and friendly global Tkinter/Python exception dialogs.
6. **Dashboard, Billing, Inventory, Purchases, Customers, Suppliers, Expenses & Reports (`modules/`)**
   - **Dashboard (`modules/dashboard/`)**: Real-time KPI cards, role-filtered profit visibility, backup health status banner, multi-period Matplotlib charts, low-stock/expiry alerts, and recent sales.
   - **POS Billing (`modules/billing/`, `modules/scanner/`)**: USB barcode/QR scanning, `Walk-in Customer` or named customer selection, expired-product warnings/blocking, duplicate checkout token protection, atomic stock & cost snapshot commits, and thermal/A4 PDF receipts (`modules/receipts/`).
   - **Products & Categories (`modules/products/`, `modules/categories/`)**: Auto-generated product codes (`ANZ-00001`), printable QR/Code128 labels, read-only view for Cashiers, and 12 default categories.
   - **Advanced Inventory & Stock Adjustments (`modules/inventory/`)**: Configurable `min_stock_level`, expiry filters, chronological stock history, and mandatory-reason stock adjustments.
   - **Purchases & Returns (`modules/purchases/`)** and **Sales History & Returns (`modules/billing/history_view.py`, `modules/sales_returns/`)**.
   - **Customers (`modules/customers/`)**, **Suppliers (`modules/suppliers/`)**, **Expenses (`modules/expenses/`)**, and **Settings (`modules/settings/`)**.
   - **Reports & Exports (`modules/reports/`)**: Daily/Weekly/Monthly/Custom Date Range analytics across 13 report types exported to **PDF** (ReportLab), **Excel** (`.xlsx` via `openpyxl`), and **CSV**.

---

## Backup & Data Storage Architecture

When running from source (`python main.py`), data is stored inside the project directory (`data/anzish_pos.db`, `logs/`, `Anzish_POS_Backups/`).  
When packaged as the frozen Windows executable (`AnzishPOS.exe`), persistent business data is stored **outside** the application installation directory so upgrades never overwrite live shop data (unless overridden via `ANZISH_POS_DATA_DIR`):

- **Database & Session Files:** `%LOCALAPPDATA%\AnzishShoppingCenterPOS\data\anzish_pos.db`
- **Diagnostic Logs:** `%LOCALAPPDATA%\AnzishShoppingCenterPOS\logs\`
- **Default Backup Root:** `%USERPROFILE%\Documents\Anzish_POS_Backups\`
  - `Daily/` — Automatic daily / interval backups
  - `Weekly/` — Automatic weekly backups
  - `Monthly/` — Automatic monthly backups
  - `Manual/` — User-triggered backups
  - `Before_Update/` — Automatic snapshots before schema migrations
  - `Before_Restore/` — Safety snapshot created before restoring a backup

---

## Restore Procedure

1. Sign in as **Admin** and navigate to **Backup & Recovery** in the sidebar.
2. Locate the desired backup in the verified backup history table (or click **Browse External Backup File...** to pick a `.db` file from a USB drive or external folder).
3. Click **Restore Selected Backup** and confirm the warning prompt.
4. The application automatically:
   - Verifies integrity (`PRAGMA integrity_check`) and core tables on the source backup.
   - Saves a `Before_Restore` snapshot of the current database.
   - Closes database connections, restores the verified database safely, reinitializes SQLAlchemy, and records an audit entry.
   - If restoration fails at any step, it rolls back using the `Before_Restore` snapshot.

> **Note on Hardware Failures:** SQLite WAL + local scheduled backups minimize data loss during power outages or software crashes, but cannot protect against physical drive failure unless copies exist on external storage. Always pair local backups with periodic **Backup to USB** and/or a synced **Cloud Sync Folder**.

---

## USB Backup & Optional Cloud Setup

### USB Backup
1. Insert a removable USB flash drive into Windows.
2. Open **Backup & Recovery** -> **Backup to USB** (or configure a USB path under **Settings**).
3. Select the detected removable drive; the application creates a verified backup copy in `<USB_DRIVE>\Anzish_POS_Backups\`.

### Cloud Backup
- **Sync Folder Mode (Recommended, Zero API Setup):** Install OneDrive Desktop or Google Drive for Desktop on Windows, then set the **Cloud Sync Folder** path in **Backup & Recovery** or **Settings** (e.g., `C:\Users\<User>\OneDrive\AnzishBackups`). Every verified backup can copy cleanly into that synced folder.
- **Google Drive OAuth API Mode (`GoogleDriveAPIProvider`):** Requires your own Google Cloud OAuth desktop `credentials.json` file (optional dependencies `google-api-python-client`, `google-auth-oauthlib`). If no credentials file is configured, the provider safely reports `Not Configured` rather than simulating uploads.

---

## Development Setup & Running from Source

```bash
cd anzish_pos
pip install -r requirements.txt
python main.py
```

Run headless CLI backup from source:

```bash
cd anzish_pos
python main.py --backup-only
```

---

## Windows Executable Build (`PyInstaller`)

Build the standalone `--windowed` Windows bundle (`dist\AnzishPOS\AnzishPOS.exe`):

```bash
cd anzish_pos
python windows_packaging/build_exe.py
```

Optional flags:
- `--onefile` — package into a single standalone `.exe` instead of `dist\AnzishPOS\` directory mode
- `--console` — keep a Windows console window attached for debugging

---

## Windows Installer Build (`Inno Setup 6`)

`windows_packaging/installer.iss` defines `AnzishPOS_Setup_v3.0.0.exe` (Desktop shortcut, Start Menu entry, optional Windows startup launch, and clean uninstaller that preserves `%LOCALAPPDATA%\AnzishShoppingCenterPOS` and `%USERPROFILE%\Documents\Anzish_POS_Backups`).

1. Build the PyInstaller bundle first:
   ```bash
   python windows_packaging/build_exe.py
   ```
2. Install [Inno Setup 6](https://jrsoftware.org/isinfo.php) on Windows and compile:
   ```cmd
   "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" windows_packaging\installer.iss
   ```
   *(Output is generated under `dist_installer\AnzishPOS_Setup_v3.0.0.exe`.)*

---

## Windows Task Scheduler Automatic Backup

To schedule an unattended daily Windows backup at 9:00 PM even when the POS window is closed, run PowerShell in `anzish_pos\`:

```powershell
powershell -ExecutionPolicy Bypass -File windows_packaging\schedule_windows_backup.ps1 -DailyTime "21:00"
```

Pass `-ExePath "C:\Path\To\AnzishPOS.exe"` if the executable is installed in a custom location.

---

## Running Automated Tests

```bash
cd anzish_pos
python -m pytest tests/ -v
```
