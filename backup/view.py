"""Simple, shop-owner-friendly Backup, Verification, USB/Cloud, and Restore UI."""

from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable

import customtkinter as ctk

from backup.service import BackupError, BackupService
from config.settings import BACKUP_SCHEDULES, CLOUD_PROVIDERS
from database.models import BackupRecord, User
from modules.settings.service import SettingsError, SettingsService
from recovery.service import IntegrityMonitor, RecoveryError, RestoreService
from ui.theme import Theme, configure_treeview_style


class ScheduleConfigDialog(ctk.CTkToplevel):
    """Modal dialog for configuring automatic backup schedule and cloud/USB options."""

    def __init__(self, master, settings_service: SettingsService) -> None:
        super().__init__(master)
        self.settings_service = settings_service
        self.saved = False

        self.title("Configure Backup Schedule")
        self.geometry("480x460")
        self.resizable(False, False)
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        cfg = settings_service.get_all()
        self._enabled_var = ctk.BooleanVar(
            value=cfg.get("backup_enabled", "true").lower() == "true"
        )
        self._sched_var = ctk.StringVar(value=cfg.get("backup_schedule", "Every hour"))
        self._usb_var = ctk.BooleanVar(
            value=cfg.get("usb_backup_enabled", "false").lower() == "true"
        )
        self._cloud_var = ctk.BooleanVar(
            value=cfg.get("cloud_backup_enabled", "false").lower() == "true"
        )
        self._provider_var = ctk.StringVar(
            value=cfg.get("cloud_provider", "Not Configured")
        )

        card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text="Automatic Backup Schedule",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 10), sticky="w")

        ctk.CTkCheckBox(
            card,
            text="Enable Automatic Scheduled Backups (while app is open)",
            variable=self._enabled_var,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
        ).grid(row=1, column=0, padx=16, pady=(0, 10), sticky="w")

        ctk.CTkLabel(card, text="Backup Frequency:", font=Theme.font(12, "bold")).grid(
            row=2, column=0, padx=16, pady=(2, 4), sticky="w"
        )
        ctk.CTkOptionMenu(
            card,
            values=list(BACKUP_SCHEDULES),
            variable=self._sched_var,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=3, column=0, padx=16, pady=(0, 10), sticky="ew")

        ctk.CTkCheckBox(
            card,
            text="Also mirror scheduled backups to configured USB location",
            variable=self._usb_var,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
        ).grid(row=4, column=0, padx=16, pady=(2, 8), sticky="w")

        ctk.CTkCheckBox(
            card,
            text="Also upload verified backups to Cloud provider",
            variable=self._cloud_var,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
        ).grid(row=5, column=0, padx=16, pady=(2, 8), sticky="w")

        ctk.CTkLabel(card, text="Cloud Provider:", font=Theme.font(12, "bold")).grid(
            row=6, column=0, padx=16, pady=(2, 4), sticky="w"
        )
        ctk.CTkOptionMenu(
            card,
            values=list(CLOUD_PROVIDERS),
            variable=self._provider_var,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=7, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(
            card, text="Cloud Sync Folder (for OneDrive/Drive Desktop):", font=Theme.font(11, "bold")
        ).grid(row=8, column=0, padx=16, pady=(2, 2), sticky="w")
        sync_row = ctk.CTkFrame(card, fg_color="transparent")
        sync_row.grid(row=9, column=0, padx=16, pady=(0, 12), sticky="ew")
        sync_row.grid_columnconfigure(0, weight=1)

        self.sync_entry = ctk.CTkEntry(sync_row, height=32, corner_radius=8)
        self.sync_entry.grid(row=0, column=0, padx=(0, 6), sticky="ew")
        self.sync_entry.insert(0, cfg.get("cloud_sync_folder", ""))

        ctk.CTkButton(
            sync_row,
            text="Browse",
            width=75,
            height=32,
            corner_radius=8,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            command=self._browse_cloud_sync,
        ).grid(row=0, column=1)

        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.grid(row=10, column=0, padx=16, pady=(4, 14), sticky="ew")

        ctk.CTkButton(
            btns,
            text="Cancel",
            width=90,
            height=36,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btns,
            text="Save Schedule",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._save,
        ).pack(side="right")

    def _browse_cloud_sync(self) -> None:
        chosen = filedialog.askdirectory(parent=self, title="Select OneDrive / Google Drive Folder")
        if chosen:
            self.sync_entry.delete(0, "end")
            self.sync_entry.insert(0, chosen)

    def _save(self) -> None:
        try:
            self.settings_service.update_settings(
                {
                    "backup_enabled": "true" if self._enabled_var.get() else "false",
                    "backup_schedule": self._sched_var.get(),
                    "usb_backup_enabled": "true" if self._usb_var.get() else "false",
                    "cloud_backup_enabled": "true" if self._cloud_var.get() else "false",
                    "cloud_provider": self._provider_var.get(),
                    "cloud_sync_folder": self.sync_entry.get().strip(),
                }
            )
        except SettingsError as exc:
            messagebox.showerror("Settings Error", str(exc), parent=self)
            return
        self.saved = True
        self.destroy()


class RetentionConfigDialog(ctk.CTkToplevel):
    """Modal dialog for configuring Daily/Weekly/Monthly retention and warning threshold."""

    def __init__(self, master, settings_service: SettingsService) -> None:
        super().__init__(master)
        self.settings_service = settings_service
        self.saved = False

        self.title("Configure Backup Retention")
        self.geometry("430x380")
        self.resizable(False, False)
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        cfg = settings_service.get_all()
        card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text="Backup Retention Policy",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 10), sticky="w")

        fields = (
            ("Keep Daily Backups (days):", "daily_entry", cfg.get("retention_daily_days", "30")),
            ("Keep Weekly Backups (weeks):", "weekly_entry", cfg.get("retention_weekly_weeks", "12")),
            ("Keep Monthly Backups (months):", "monthly_entry", cfg.get("retention_monthly_months", "12")),
            ("Warn if no backup within (hours):", "warn_entry", cfg.get("backup_warning_hours", "24")),
        )
        row_i = 1
        for lbl, attr, val in fields:
            ctk.CTkLabel(card, text=lbl, font=Theme.font(12, "bold")).grid(
                row=row_i, column=0, padx=16, pady=(2, 2), sticky="w"
            )
            ent = ctk.CTkEntry(card, height=34, corner_radius=10)
            ent.grid(row=row_i + 1, column=0, padx=16, pady=(0, 8), sticky="ew")
            ent.insert(0, val)
            setattr(self, attr, ent)
            row_i += 2

        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.grid(row=row_i, column=0, padx=16, pady=(8, 12), sticky="ew")

        ctk.CTkButton(
            btns,
            text="Cancel",
            width=90,
            height=36,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btns,
            text="Save Retention",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._save,
        ).pack(side="right")

    def _save(self) -> None:
        try:
            self.settings_service.update_settings(
                {
                    "retention_daily_days": self.daily_entry.get(),
                    "retention_weekly_weeks": self.weekly_entry.get(),
                    "retention_monthly_months": self.monthly_entry.get(),
                    "backup_warning_hours": self.warn_entry.get(),
                }
            )
        except SettingsError as exc:
            messagebox.showerror("Invalid Value", str(exc), parent=self)
            return
        self.saved = True
        self.destroy()


class BackupRecoveryView(ctk.CTkFrame):
    """Backup, verification, USB/Cloud sync, and safe verified database restore screen."""

    def __init__(
        self,
        master,
        backup_service: BackupService,
        restore_service: RestoreService,
        integrity_monitor: IntegrityMonitor,
        settings_service: SettingsService,
        current_user: User,
        on_restored: Callable[[], None] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.backup_service = backup_service
        self.restore_service = restore_service
        self.integrity_monitor = integrity_monitor
        self.settings_service = settings_service
        self.current_user = current_user
        self.on_restored = on_restored

        self._records_by_id: dict[int, BackupRecord] = {}
        self._filter_type_var = ctk.StringVar(value="All")
        self._filter_target_var = ctk.StringVar(value="All")
        self._status_labels: dict[str, ctk.CTkLabel] = {}

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        # Header
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Backup & Data Recovery Center",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            top_bar,
            text="Check DB Integrity",
            width=145,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._check_integrity,
        ).grid(row=0, column=1, sticky="e")

        # Status Cards Grid (2 rows x 3 cols)
        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        for c in range(3):
            cards.grid_columnconfigure(c, weight=1, uniform="bkp_card")

        card_defs = (
            ("last_backup", "Last Backup", 0, 0),
            ("backup_verified", "Backup Verified / Size", 0, 1),
            ("local_backup", "Local Backup Location", 0, 2),
            ("usb_backup", "USB Backup", 1, 0),
            ("cloud_backup", "Cloud Backup", 1, 1),
            ("schedule", "Backup Schedule", 1, 2),
        )
        for key, title, r, c in card_defs:
            box = ctk.CTkFrame(
                cards,
                fg_color=Theme.SECONDARY_WHITE,
                corner_radius=12,
                border_width=1,
                border_color=Theme.BORDER_SOFT,
            )
            box.grid(row=r, column=c, padx=4, pady=4, sticky="nsew")
            ctk.CTkLabel(
                box,
                text=title,
                font=Theme.font(11, "bold"),
                text_color=Theme.TEXT_MUTED,
            ).pack(padx=12, pady=(8, 2), anchor="w")
            lbl = ctk.CTkLabel(
                box,
                text="-",
                font=Theme.font(12, "bold"),
                text_color=Theme.ACCENT_DARK_PINK
                if key in ("last_backup", "backup_verified")
                else Theme.TEXT_DARK_GRAY,
                wraplength=320,
                justify="left",
            )
            lbl.pack(padx=12, pady=(0, 8), anchor="w")
            self._status_labels[key] = lbl

        # Action Buttons Strip (2 clean rows)
        btn_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        btn_card.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        row1 = ctk.CTkFrame(btn_card, fg_color="transparent")
        row1.pack(fill="x", padx=12, pady=(10, 4))

        ctk.CTkButton(
            row1,
            text="Backup Now",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._backup_now,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            row1,
            text="Restore Backup",
            height=36,
            corner_radius=10,
            fg_color=Theme.WARNING_BG,
            hover_color="#FFE082",
            text_color=Theme.WARNING_FG,
            font=Theme.font(12, "bold"),
            command=self._restore_backup,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            row1,
            text="Verify Backup",
            height=36,
            corner_radius=10,
            fg_color=Theme.SUCCESS_BG,
            hover_color="#C8E6C9",
            text_color=Theme.SUCCESS_FG,
            font=Theme.font(12, "bold"),
            command=self._verify_backup,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            row1,
            text="Open Backup Folder",
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._open_backup_folder,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            row1,
            text="Export Database Backup",
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._export_backup_copy,
        ).pack(side="left", padx=4)

        row2 = ctk.CTkFrame(btn_card, fg_color="transparent")
        row2.pack(fill="x", padx=12, pady=(4, 10))

        ctk.CTkButton(
            row2,
            text="Select Backup Location",
            height=32,
            corner_radius=8,
            fg_color=Theme.SURFACE_ALT,
            hover_color=Theme.PRIMARY_SOFT_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(11, "bold"),
            command=self._select_local_location,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            row2,
            text="Select USB Location",
            height=32,
            corner_radius=8,
            fg_color=Theme.SURFACE_ALT,
            hover_color=Theme.PRIMARY_SOFT_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(11, "bold"),
            command=self._select_usb_location,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            row2,
            text="USB Backup Now",
            height=32,
            corner_radius=8,
            fg_color=Theme.SURFACE_ALT,
            hover_color=Theme.PRIMARY_SOFT_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(11, "bold"),
            command=self._usb_backup_now,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            row2,
            text="Cloud Upload Now",
            height=32,
            corner_radius=8,
            fg_color=Theme.SURFACE_ALT,
            hover_color=Theme.PRIMARY_SOFT_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(11, "bold"),
            command=self._cloud_upload_now,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            row2,
            text="Configure Backup Schedule",
            height=32,
            corner_radius=8,
            fg_color=Theme.SURFACE_ALT,
            hover_color=Theme.PRIMARY_SOFT_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(11, "bold"),
            command=self._open_schedule_dialog,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            row2,
            text="Configure Retention",
            height=32,
            corner_radius=8,
            fg_color=Theme.SURFACE_ALT,
            hover_color=Theme.PRIMARY_SOFT_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(11, "bold"),
            command=self._open_retention_dialog,
        ).pack(side="left", padx=4)

        # History Card
        hist_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        hist_card.grid(row=3, column=0, sticky="nsew")
        hist_card.grid_columnconfigure(0, weight=1)
        hist_card.grid_rowconfigure(1, weight=1)

        filt_bar = ctk.CTkFrame(hist_card, fg_color="transparent")
        filt_bar.grid(row=0, column=0, padx=14, pady=(10, 6), sticky="ew")
        filt_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            filt_bar,
            text="Backup History",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkOptionMenu(
            filt_bar,
            values=["All", "Daily", "Weekly", "Monthly", "Manual", "Before_Update", "Before_Restore", "USB", "Cloud"],
            variable=self._filter_type_var,
            width=145,
            height=30,
            corner_radius=8,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_history(),
        ).grid(row=0, column=1, padx=6)

        ctk.CTkOptionMenu(
            filt_bar,
            values=["All", "Local", "USB", "Cloud"],
            variable=self._filter_target_var,
            width=110,
            height=30,
            corner_radius=8,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_history(),
        ).grid(row=0, column=2)

        wrap = ctk.CTkFrame(hist_card, fg_color="transparent")
        wrap.grid(row=1, column=0, padx=14, pady=(0, 12), sticky="nsew")
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            wrap,
            columns=("date", "time", "type", "location", "size", "verified", "result"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("date", "Date", 90, "center"),
            ("time", "Time", 80, "center"),
            ("type", "Backup Type", 110, "center"),
            ("location", "Location", 340, "w"),
            ("size", "Size", 85, "e"),
            ("verified", "Verification Status", 120, "center"),
            ("result", "Result", 85, "center"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")

        scr = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        scr.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scr.set)

    def refresh(self) -> None:
        health = self.backup_service.get_health_status()
        last = health.last_verified_backup
        if last is not None:
            self._status_labels["last_backup"].configure(
                text=f"{last.backup_date:%Y-%m-%d} at {last.backup_time} ({last.backup_type})"
            )
            kb = max(1, last.file_size_bytes // 1024)
            self._status_labels["backup_verified"].configure(
                text=f"{last.verification_status}  •  {kb:,} KB  •  {last.filename}"
            )
        else:
            self._status_labels["last_backup"].configure(text="No verified backup yet")
            self._status_labels["backup_verified"].configure(text="Action needed: click Backup Now")

        self._status_labels["local_backup"].configure(
            text=f"{self.backup_service.get_backup_root()} ({health.free_disk_mb:,} MB free)"
        )
        usb_dir = self.settings_service.get("usb_backup_dir", "")
        self._status_labels["usb_backup"].configure(
            text=f"{health.usb_status}" + (f" [{usb_dir}]" if usb_dir else "")
        )
        self._status_labels["cloud_backup"].configure(text=health.cloud_status)
        self._status_labels["schedule"].configure(text=health.schedule_label)
        self._load_history()

    def _load_history(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        self._records_by_id.clear()
        records = self.backup_service.list_history(
            backup_type=self._filter_type_var.get(),
            storage_target=self._filter_target_var.get(),
        )
        for rec in records:
            self._records_by_id[rec.id] = rec
            kb = f"{rec.file_size_bytes / 1024:,.1f} KB" if rec.file_size_bytes else "-"
            self.tree.insert(
                "",
                "end",
                iid=str(rec.id),
                values=(
                    rec.backup_date.strftime("%Y-%m-%d"),
                    rec.backup_time,
                    rec.backup_type,
                    rec.file_path,
                    kb,
                    rec.verification_status,
                    rec.result,
                ),
            )

    def _backup_now(self) -> None:
        use_usb = self.settings_service.get_bool("usb_backup_enabled", False)
        use_cloud = self.settings_service.get_bool("cloud_backup_enabled", False)
        try:
            rec, usb_res, cloud_res = self.backup_service.create_backup(
                "Manual",
                is_protected=True,
                actor=self.current_user,
                also_usb=use_usb,
                also_cloud=use_cloud,
            )
        except BackupError as exc:
            messagebox.showerror("Backup Failed", str(exc), parent=self)
            self.refresh()
            return

        lines = [f"Local verified backup saved:\n{rec.filename if rec else ''}"]
        if usb_res is not None:
            lines.append(f"USB: {usb_res.message}")
        if cloud_res is not None:
            lines.append(f"Cloud: {cloud_res.message}")
        self.refresh()
        messagebox.showinfo("Backup Complete", "\n\n".join(lines), parent=self)

    def _usb_backup_now(self) -> None:
        try:
            rec, usb_res, _ = self.backup_service.create_backup(
                "Manual", is_protected=True, actor=self.current_user, also_usb=True
            )
        except BackupError as exc:
            messagebox.showerror("Backup Failed", str(exc), parent=self)
            return
        self.refresh()
        if usb_res and usb_res.success:
            messagebox.showinfo("USB Backup Complete", usb_res.message, parent=self)
        else:
            messagebox.showwarning(
                "USB Backup Warning",
                usb_res.message if usb_res else "USB backup did not run.",
                parent=self,
            )

    def _cloud_upload_now(self) -> None:
        last = self.backup_service.get_last_verified_backup(storage_target="Local")
        if last is None or not Path(last.file_path).exists():
            rec, _, _ = self.backup_service.create_backup(
                "Manual", is_protected=True, actor=self.current_user
            )
            backup_path = Path(rec.file_path) if rec else None
        else:
            backup_path = Path(last.file_path)

        if backup_path is None:
            return
        provider = self.backup_service.cloud_manager.build_provider(
            self.settings_service.get("cloud_provider", "Not Configured"),
            sync_folder=self.settings_service.get("cloud_sync_folder", ""),
            credentials_path=self.settings_service.get("cloud_credentials_path", ""),
        )
        res = self.backup_service.cloud_manager.upload_verified_backup(
            backup_path, provider
        )
        self.backup_service._record_history(
            backup_type="Cloud",
            filename=backup_path.name,
            file_path=Path(res.remote_path_or_id or provider.provider_name),
            storage_target="Cloud",
            file_size_bytes=res.file_size_bytes,
            sha256_hash=res.sha256_hash,
            verification_status="Verified" if res.success else "Failed",
            result="Success" if res.success else "Failed",
            error_message=None if res.success else res.message,
        )
        self.refresh()
        if res.success:
            messagebox.showinfo("Cloud Backup", res.message, parent=self)
        else:
            messagebox.showwarning("Cloud Backup", res.message, parent=self)

    def _verify_backup(self) -> None:
        sel = self.tree.selection()
        if sel and int(sel[0]) in self._records_by_id:
            target = Path(self._records_by_id[int(sel[0])].file_path)
        else:
            chosen = filedialog.askopenfilename(
                parent=self,
                title="Select Backup File to Verify",
                initialdir=str(self.backup_service.get_backup_root()),
                filetypes=[("SQLite Backup", "*.db")],
            )
            if not chosen:
                return
            target = Path(chosen)

        ok, msg = self.backup_service.verify_existing_backup(target)
        self.refresh()
        if ok:
            messagebox.showinfo("Backup Verified", msg, parent=self)
        else:
            messagebox.showerror("Verification Failed", msg, parent=self)

    def _restore_backup(self) -> None:
        sel = self.tree.selection()
        if sel and int(sel[0]) in self._records_by_id:
            rec = self._records_by_id[int(sel[0])]
            candidate = Path(rec.file_path)
            stamp = f"{rec.backup_date:%Y-%m-%d} {rec.backup_time}"
        else:
            chosen = filedialog.askopenfilename(
                parent=self,
                title="Select Verified Backup to Restore",
                initialdir=str(self.backup_service.get_backup_root()),
                filetypes=[("SQLite Backup", "*.db")],
            )
            if not chosen:
                return
            candidate = Path(chosen)
            if candidate.exists():
                stamp = datetime.fromtimestamp(candidate.stat().st_mtime).strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            else:
                stamp = "Unknown"

        confirmed = messagebox.askyesno(
            "Confirm Database Restore",
            f"Restore database from:\n{candidate.name}\nBackup Date/Time: {stamp}\n\n"
            "A safety backup of your current database will be created automatically "
            "before restoring. Continue?",
            parent=self,
        )
        if not confirmed:
            return

        try:
            res = self.restore_service.restore_from_backup(
                candidate, actor=self.current_user
            )
        except RecoveryError as exc:
            messagebox.showerror("Restore Failed", str(exc), parent=self)
            return

        self.refresh()
        if self.on_restored:
            self.on_restored()
        messagebox.showinfo("Restore Complete", res.message, parent=self)

    def _open_backup_folder(self) -> None:
        root = self.backup_service.get_backup_root()
        if os.name == "nt":
            os.startfile(str(root))  # type: ignore[attr-defined]
        else:
            messagebox.showinfo("Backup Folder", str(root), parent=self)

    def _select_local_location(self) -> None:
        chosen = filedialog.askdirectory(
            parent=self,
            title="Select Local Backup Folder",
            initialdir=str(self.backup_service.get_backup_root()),
        )
        if not chosen:
            return
        self.settings_service.update_settings({"local_backup_dir": chosen})
        self.backup_service.get_backup_root()
        self.refresh()
        messagebox.showinfo("Updated", f"Local backup folder set to:\n{chosen}", parent=self)

    def _select_usb_location(self) -> None:
        chosen = filedialog.askdirectory(parent=self, title="Select USB Backup Drive/Folder")
        if not chosen:
            return
        self.settings_service.update_settings({"usb_backup_dir": chosen})
        self.refresh()
        messagebox.showinfo("Updated", f"USB backup location set to:\n{chosen}", parent=self)

    def _export_backup_copy(self) -> None:
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Export Verified Database Backup",
            initialfile=f"Anzish_Export_{datetime.now():%Y-%m-%d_%H-%M-%S}.db",
            defaultextension=".db",
            filetypes=[("SQLite Database Backup", "*.db")],
        )
        if not dest:
            return
        try:
            rec, _, _ = self.backup_service.create_backup(
                "Manual",
                actor=self.current_user,
                custom_output_path=Path(dest),
            )
        except BackupError as exc:
            messagebox.showerror("Export Failed", str(exc), parent=self)
            return
        self.refresh()
        messagebox.showinfo(
            "Exported", f"Verified database backup exported to:\n{rec.file_path}", parent=self
        )

    def _open_schedule_dialog(self) -> None:
        dlg = ScheduleConfigDialog(self, self.settings_service)
        self.wait_window(dlg)
        if dlg.saved:
            self.refresh()

    def _open_retention_dialog(self) -> None:
        dlg = RetentionConfigDialog(self, self.settings_service)
        self.wait_window(dlg)
        if dlg.saved:
            self.refresh()

    def _check_integrity(self) -> None:
        diag = self.integrity_monitor.diagnose_live_database()
        if diag.is_healthy:
            messagebox.showinfo("Database Healthy", diag.message, parent=self)
        else:
            messagebox.showerror(
                "Database Integrity Warning",
                f"{diag.message}\n\n{diag.recommended_action or ''}",
                parent=self,
            )
