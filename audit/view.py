"""Read-only Audit Log viewer for Admin security & compliance monitoring."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from audit.service import AuditService
from ui.theme import Theme, configure_treeview_style
from utils.validators import ValidationError, parse_optional_date


class AuditLogView(ctk.CTkFrame):
    """Immutable audit log browser with search, module/date filter, and CSV export."""

    MODULES: tuple[str, ...] = (
        "All Modules",
        "Security",
        "Users",
        "Products",
        "Inventory",
        "Purchases",
        "Sales Returns",
        "Expenses",
        "Backup",
        "Recovery",
        "Settings",
    )

    def __init__(self, master, audit_service: AuditService, **kwargs) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.audit_service = audit_service
        self._module_var = ctk.StringVar(value="All Modules")

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="System Audit Log (Read-Only)",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            top_bar,
            text="Export CSV",
            width=110,
            height=34,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._export_csv,
        ).grid(row=0, column=1, sticky="e")

        toolbar = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        toolbar.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            toolbar,
            height=34,
            corner_radius=10,
            placeholder_text="Search by user, action, or description...",
            border_color=Theme.BORDER_SOFT,
        )
        self.search_entry.grid(row=0, column=0, padx=(12, 8), pady=10, sticky="ew")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._load_logs())

        ctk.CTkOptionMenu(
            toolbar,
            values=list(self.MODULES),
            variable=self._module_var,
            width=155,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_logs(),
        ).grid(row=0, column=1, padx=6, pady=10)

        self.from_entry = ctk.CTkEntry(
            toolbar, width=110, height=34, corner_radius=10, placeholder_text="From YYYY-MM-DD"
        )
        self.from_entry.grid(row=0, column=2, padx=4, pady=10)

        self.to_entry = ctk.CTkEntry(
            toolbar, width=110, height=34, corner_radius=10, placeholder_text="To YYYY-MM-DD"
        )
        self.to_entry.grid(row=0, column=3, padx=4, pady=10)

        ctk.CTkButton(
            toolbar,
            text="Filter",
            width=75,
            height=34,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._load_logs,
        ).grid(row=0, column=4, padx=(4, 12), pady=10)

        card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        card.grid(row=2, column=0, sticky="nsew")
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(0, weight=1)

        wrap = ctk.CTkFrame(card, fg_color="transparent")
        wrap.grid(row=0, column=0, padx=14, pady=14, sticky="nsew")
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            wrap,
            columns=("date", "time", "user", "role", "module", "action", "desc"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("date", "Date", 90, "center"),
            ("time", "Time", 85, "center"),
            ("user", "User", 95, "w"),
            ("role", "Role", 75, "center"),
            ("module", "Module", 105, "w"),
            ("action", "Action", 135, "w"),
            ("desc", "Description", 360, "w"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")

        v_scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        v_scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=v_scroll.set)

    def refresh(self) -> None:
        self._load_logs()

    def _get_filtered_logs(self):
        try:
            s_d = parse_optional_date(self.from_entry.get(), "From Date")
            e_d = parse_optional_date(self.to_entry.get(), "To Date")
        except ValidationError as exc:
            messagebox.showerror("Date Error", str(exc), parent=self)
            return []
        return self.audit_service.list_logs(
            search_query=self.search_entry.get(),
            module=self._module_var.get(),
            start_date=s_d,
            end_date=e_d,
        )

    def _load_logs(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        for log in self._get_filtered_logs():
            self.tree.insert(
                "",
                "end",
                values=(
                    log.created_at.strftime("%Y-%m-%d"),
                    log.created_at.strftime("%I:%M:%S %p"),
                    log.username,
                    log.user_role,
                    log.module,
                    log.action,
                    log.description,
                ),
            )

    def _export_csv(self) -> None:
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Export Audit Logs CSV",
            initialfile=f"Audit_Logs_{date.today():%Y%m%d}.csv",
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
        )
        if not dest:
            return
        logs = self._get_filtered_logs()
        with Path(dest).open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(["Date", "Time", "User", "Role", "Module", "Action", "Description"])
            for l in logs:
                w.writerow(
                    [
                        l.created_at.strftime("%Y-%m-%d"),
                        l.created_at.strftime("%H:%M:%S"),
                        l.username,
                        l.user_role,
                        l.module,
                        l.action,
                        l.description,
                    ]
                )
        messagebox.showinfo("Exported", f"Audit logs exported to:\n{dest}", parent=self)
