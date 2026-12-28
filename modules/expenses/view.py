"""Shop expense management view with CRUD, filters, and PDF/Excel export."""

from __future__ import annotations

from datetime import date
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from config.settings import EXPENSE_CATEGORIES, PAYMENT_METHODS
from database.models import Expense
from modules.expenses.service import ExpenseError, ExpenseInput, ExpenseService
from modules.reports.export_service import ExportService
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr, format_pkr_compact
from utils.validators import ValidationError, parse_optional_date


class ExpensesView(ctk.CTkFrame):
    """Screen for recording, searching, filtering, and exporting shop expenses."""

    def __init__(
        self,
        master,
        expense_service: ExpenseService,
        export_service: ExportService,
        on_data_changed=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.expense_service = expense_service
        self.export_service = export_service
        self.on_data_changed = on_data_changed

        self._expenses_by_id: dict[int, Expense] = {}
        self._editing_id: int | None = None
        self._filter_cat_var = ctk.StringVar(value="All Categories")
        self._form_cat_var = ctk.StringVar(value=EXPENSE_CATEGORIES[0])
        self._form_method_var = ctk.StringVar(value="Cash")

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=7)
        self.grid_columnconfigure(1, weight=4)
        self.grid_rowconfigure(2, weight=1)

        # Header
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Expense Management",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        exp_btns = ctk.CTkFrame(top_bar, fg_color="transparent")
        exp_btns.grid(row=0, column=1, sticky="e")

        ctk.CTkButton(
            exp_btns,
            text="Export PDF",
            width=105,
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=lambda: self._export("pdf"),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            exp_btns,
            text="Export Excel",
            width=110,
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=lambda: self._export("excel"),
        ).pack(side="left")

        # Filter Toolbar
        toolbar = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        toolbar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        toolbar.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            toolbar,
            height=34,
            corner_radius=10,
            placeholder_text="Search expenses by title or description...",
            border_color=Theme.BORDER_SOFT,
        )
        self.search_entry.grid(row=0, column=0, padx=(12, 8), pady=10, sticky="ew")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._load_table())

        ctk.CTkOptionMenu(
            toolbar,
            values=["All Categories", *EXPENSE_CATEGORIES],
            variable=self._filter_cat_var,
            width=160,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_table(),
        ).grid(row=0, column=1, padx=6, pady=10)

        self.start_entry = ctk.CTkEntry(
            toolbar, width=110, height=34, corner_radius=10, placeholder_text="From YYYY-MM-DD"
        )
        self.start_entry.grid(row=0, column=2, padx=4, pady=10)

        self.end_entry = ctk.CTkEntry(
            toolbar, width=110, height=34, corner_radius=10, placeholder_text="To YYYY-MM-DD"
        )
        self.end_entry.grid(row=0, column=3, padx=4, pady=10)

        ctk.CTkButton(
            toolbar,
            text="Apply",
            width=75,
            height=34,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._load_table,
        ).grid(row=0, column=4, padx=(4, 12), pady=10)

        # Left: Expenses Table
        list_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        list_card.grid(row=2, column=0, padx=(0, 8), sticky="nsew")
        list_card.grid_columnconfigure(0, weight=1)
        list_card.grid_rowconfigure(1, weight=1)

        head_row = ctk.CTkFrame(list_card, fg_color="transparent")
        head_row.grid(row=0, column=0, padx=14, pady=(12, 6), sticky="ew")
        head_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            head_row,
            text="Expense History",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, sticky="w")

        self.total_label = ctk.CTkLabel(
            head_row,
            text="Total: PKR 0.00",
            font=Theme.font(14, "bold"),
            text_color=Theme.ACCENT_HOVER,
        )
        self.total_label.grid(row=0, column=1, sticky="e")

        tree_wrap = ctk.CTkFrame(list_card, fg_color="transparent")
        tree_wrap.grid(row=1, column=0, padx=14, pady=(0, 8), sticky="nsew")
        tree_wrap.grid_columnconfigure(0, weight=1)
        tree_wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            tree_wrap,
            columns=("id", "date", "title", "category", "amount", "method"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("id", "ID", 50, "center"),
            ("date", "Date", 95, "center"),
            ("title", "Title", 180, "w"),
            ("category", "Category", 120, "w"),
            ("amount", "Amount (PKR)", 105, "e"),
            ("method", "Method", 80, "center"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")

        scroll = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)

        actions = ctk.CTkFrame(list_card, fg_color="transparent")
        actions.grid(row=2, column=0, padx=14, pady=(4, 14), sticky="ew")

        ctk.CTkButton(
            actions,
            text="Edit Selected",
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._load_for_edit,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions,
            text="Delete Selected",
            height=34,
            corner_radius=10,
            fg_color=Theme.DANGER_BG,
            hover_color="#FFCDD2",
            text_color=Theme.DANGER_FG,
            font=Theme.font(12, "bold"),
            command=self._delete_selected,
        ).pack(side="left")

        # Right: Add / Edit Form
        form_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        form_card.grid(row=2, column=1, padx=(8, 0), sticky="nsew")
        form_card.grid_columnconfigure(0, weight=1)

        self.form_title = ctk.CTkLabel(
            form_card,
            text="Add Shop Expense",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        )
        self.form_title.grid(row=0, column=0, padx=16, pady=(14, 10), sticky="w")

        ctk.CTkLabel(form_card, text="Expense Title *", font=Theme.font(12, "bold")).grid(
            row=1, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.title_entry = ctk.CTkEntry(
            form_card, height=34, corner_radius=10, placeholder_text="e.g., Monthly Shop Rent"
        )
        self.title_entry.grid(row=2, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form_card, text="Category *", font=Theme.font(12, "bold")).grid(
            row=3, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        ctk.CTkOptionMenu(
            form_card,
            values=list(EXPENSE_CATEGORIES),
            variable=self._form_cat_var,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=4, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form_card, text="Amount (PKR) *", font=Theme.font(12, "bold")).grid(
            row=5, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.amount_entry = ctk.CTkEntry(
            form_card, height=34, corner_radius=10, placeholder_text="e.g., 15000"
        )
        self.amount_entry.grid(row=6, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form_card, text="Date (YYYY-MM-DD)", font=Theme.font(12, "bold")).grid(
            row=7, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.date_entry = ctk.CTkEntry(form_card, height=34, corner_radius=10)
        self.date_entry.grid(row=8, column=0, padx=16, pady=(0, 8), sticky="ew")
        self.date_entry.insert(0, date.today().strftime("%Y-%m-%d"))

        ctk.CTkLabel(form_card, text="Payment Method", font=Theme.font(12, "bold")).grid(
            row=9, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        ctk.CTkSegmentedButton(
            form_card,
            values=list(PAYMENT_METHODS),
            variable=self._form_method_var,
            selected_color=Theme.ACCENT_DARK_PINK,
            selected_hover_color=Theme.ACCENT_HOVER,
            unselected_color=Theme.PRIMARY_SOFT_PINK,
            unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=10, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form_card, text="Description (optional)", font=Theme.font(12, "bold")).grid(
            row=11, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.desc_box = ctk.CTkTextbox(
            form_card,
            height=70,
            corner_radius=10,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        self.desc_box.grid(row=12, column=0, padx=16, pady=(0, 12), sticky="ew")

        btns = ctk.CTkFrame(form_card, fg_color="transparent")
        btns.grid(row=13, column=0, padx=16, pady=(0, 14), sticky="ew")

        self.save_btn = ctk.CTkButton(
            btns,
            text="Save Expense",
            height=38,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._save,
        )
        self.save_btn.pack(side="left", expand=True, fill="x", padx=(0, 6))

        ctk.CTkButton(
            btns,
            text="Clear",
            height=38,
            width=80,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self._reset_form,
        ).pack(side="right")

    def refresh(self) -> None:
        self._load_table()

    def _parse_filter_dates(self) -> tuple[date | None, date | None]:
        try:
            s_d = parse_optional_date(self.start_entry.get(), "From Date")
            e_d = parse_optional_date(self.end_entry.get(), "To Date")
            return s_d, e_d
        except ValidationError as exc:
            messagebox.showerror("Date Error", str(exc), parent=self)
            return None, None

    def _load_table(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        self._expenses_by_id.clear()

        s_d, e_d = self._parse_filter_dates()
        expenses = self.expense_service.list_expenses(
            search_query=self.search_entry.get(),
            category=self._filter_cat_var.get(),
            start_date=s_d,
            end_date=e_d,
        )
        total_paisa = 0
        for e in expenses:
            self._expenses_by_id[e.id] = e
            total_paisa += e.amount_paisa
            self.tree.insert(
                "",
                "end",
                iid=str(e.id),
                values=(
                    e.id,
                    e.expense_date.strftime("%Y-%m-%d"),
                    e.title,
                    e.category,
                    format_pkr(e.amount_paisa, include_currency=False),
                    e.payment_method,
                ),
            )
        self.total_label.configure(text=f"Total: {format_pkr(total_paisa)}")

    def _load_for_edit(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select Expense", "Please select an expense first.", parent=self)
            return
        exp = self._expenses_by_id.get(int(sel[0]))
        if exp is None:
            return
        self._editing_id = exp.id
        self.form_title.configure(text=f"Edit Expense #{exp.id}")
        self.save_btn.configure(text="Update Expense")
        self.title_entry.delete(0, "end")
        self.title_entry.insert(0, exp.title)
        self._form_cat_var.set(exp.category)
        self.amount_entry.delete(0, "end")
        self.amount_entry.insert(0, format_pkr_compact(exp.amount_paisa))
        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, exp.expense_date.strftime("%Y-%m-%d"))
        self._form_method_var.set(exp.payment_method)
        self.desc_box.delete("1.0", "end")
        if exp.description:
            self.desc_box.insert("1.0", exp.description)

    def _reset_form(self) -> None:
        self._editing_id = None
        self.form_title.configure(text="Add Shop Expense")
        self.save_btn.configure(text="Save Expense")
        self.title_entry.delete(0, "end")
        self.amount_entry.delete(0, "end")
        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, date.today().strftime("%Y-%m-%d"))
        self._form_cat_var.set(EXPENSE_CATEGORIES[0])
        self._form_method_var.set("Cash")
        self.desc_box.delete("1.0", "end")

    def _save(self) -> None:
        payload = ExpenseInput(
            title=self.title_entry.get(),
            category=self._form_cat_var.get(),
            amount=self.amount_entry.get(),
            expense_date=self.date_entry.get(),
            payment_method=self._form_method_var.get(),
            description=self.desc_box.get("1.0", "end").strip(),
        )
        try:
            if self._editing_id is None:
                self.expense_service.create_expense(payload)
            else:
                self.expense_service.update_expense(self._editing_id, payload)
        except ExpenseError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self)
            return
        self._reset_form()
        self.refresh()
        if self.on_data_changed:
            self.on_data_changed()

    def _delete_selected(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select Expense", "Please select an expense first.", parent=self)
            return
        exp = self._expenses_by_id.get(int(sel[0]))
        if exp is None:
            return
        if not messagebox.askyesno(
            "Confirm Delete",
            f"Delete expense '{exp.title}' ({format_pkr(exp.amount_paisa)})?",
            parent=self,
        ):
            return
        self.expense_service.delete_expense(exp.id)
        if self._editing_id == exp.id:
            self._reset_form()
        self.refresh()
        if self.on_data_changed:
            self.on_data_changed()

    def _export(self, fmt: str) -> None:
        s_d, e_d = self._parse_filter_dates()
        ext = ".pdf" if fmt == "pdf" else ".xlsx"
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Export Expense Report",
            initialdir=str(self.export_service.output_dir),
            initialfile=f"Expense_Report_{date.today():%Y%m%d}{ext}",
            defaultextension=ext,
        )
        if not dest:
            return
        from pathlib import Path

        saved = self.export_service.export_report(
            "Expense Report",
            fmt,
            start_date=s_d or date.today().replace(day=1),
            end_date=e_d or date.today(),
            output_path=Path(dest),
        )
        messagebox.showinfo("Export Complete", f"Saved to:\n{saved}", parent=self)
