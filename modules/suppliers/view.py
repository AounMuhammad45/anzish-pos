"""Supplier management view with CRUD, search, purchase history, and balances."""

from __future__ import annotations

from tkinter import messagebox, ttk

import customtkinter as ctk

from modules.suppliers.service import (
    SupplierError,
    SupplierInput,
    SupplierService,
    SupplierSummary,
)
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr


class SupplierFormDialog(ctk.CTkToplevel):
    """Modal dialog for adding or editing a supplier."""

    def __init__(
        self,
        master,
        supplier_service: SupplierService,
        supplier: SupplierSummary | None = None,
    ) -> None:
        super().__init__(master)
        self.supplier_service = supplier_service
        self.supplier = supplier
        self.saved_supplier = None

        self.title("Edit Supplier" if supplier else "Add New Supplier")
        self.geometry("480x510")
        self.resizable(False, False)
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        self._build_ui()
        if supplier is not None:
            self._populate(supplier)

    def _build_ui(self) -> None:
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
            text=f"Edit {self.supplier.supplier_code}" if self.supplier else "Supplier Details",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 10), sticky="w")

        fields = (
            ("Supplier Name *", "name_entry", ""),
            ("Company Name", "company_entry", ""),
            ("Phone Number", "phone_entry", "e.g., 03001234567"),
            ("Email", "email_entry", "e.g., vendor@company.com"),
            ("Address", "address_entry", ""),
            ("Notes", "notes_entry", ""),
        )
        row_idx = 1
        for label, attr, ph in fields:
            ctk.CTkLabel(card, text=label, font=Theme.font(12, "bold")).grid(
                row=row_idx, column=0, padx=16, pady=(2, 2), sticky="w"
            )
            entry = ctk.CTkEntry(card, height=34, corner_radius=10, placeholder_text=ph)
            entry.grid(row=row_idx + 1, column=0, padx=16, pady=(0, 8), sticky="ew")
            setattr(self, attr, entry)
            row_idx += 2

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.grid(row=row_idx, column=0, padx=16, pady=(6, 14), sticky="ew")

        ctk.CTkButton(
            btn_row,
            text="Cancel",
            height=38,
            width=95,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btn_row,
            text="Update" if self.supplier else "Save Supplier",
            height=38,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._save,
        ).pack(side="right")

    def _populate(self, s: SupplierSummary) -> None:
        self.name_entry.insert(0, s.name)
        if s.company_name:
            self.company_entry.insert(0, s.company_name)
        if s.phone:
            self.phone_entry.insert(0, s.phone)
        if s.email:
            self.email_entry.insert(0, s.email)
        if s.address:
            self.address_entry.insert(0, s.address)
        if s.notes:
            self.notes_entry.insert(0, s.notes)

    def _save(self) -> None:
        payload = SupplierInput(
            name=self.name_entry.get(),
            company_name=self.company_entry.get(),
            phone=self.phone_entry.get(),
            email=self.email_entry.get(),
            address=self.address_entry.get(),
            notes=self.notes_entry.get(),
        )
        try:
            if self.supplier is None:
                self.saved_supplier = self.supplier_service.create_supplier(payload)
            else:
                self.saved_supplier = self.supplier_service.update_supplier(
                    self.supplier.id, payload
                )
        except SupplierError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self)
            return
        self.destroy()


class SuppliersView(ctk.CTkFrame):
    """Supplier directory with purchase totals and payable balances."""

    def __init__(
        self,
        master,
        supplier_service: SupplierService,
        on_data_changed=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.supplier_service = supplier_service
        self.on_data_changed = on_data_changed
        self._suppliers_by_id: dict[int, SupplierSummary] = {}

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=6)
        self.grid_columnconfigure(1, weight=5)
        self.grid_rowconfigure(1, weight=1)

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Supplier Management",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            top_bar,
            text="+ Add Supplier",
            height=38,
            width=145,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._add_supplier,
        ).grid(row=0, column=1, sticky="e")

        # Left: Suppliers Table
        left_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        left_card.grid(row=1, column=0, padx=(0, 8), sticky="nsew")
        left_card.grid_columnconfigure(0, weight=1)
        left_card.grid_rowconfigure(1, weight=1)

        self.search_entry = ctk.CTkEntry(
            left_card,
            height=36,
            corner_radius=10,
            placeholder_text="Search suppliers by name, company, phone, or email...",
            border_color=Theme.BORDER_SOFT,
        )
        self.search_entry.grid(row=0, column=0, padx=14, pady=(14, 10), sticky="ew")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._load_suppliers())

        tree_wrap = ctk.CTkFrame(left_card, fg_color="transparent")
        tree_wrap.grid(row=1, column=0, padx=14, pady=(0, 8), sticky="nsew")
        tree_wrap.grid_columnconfigure(0, weight=1)
        tree_wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            tree_wrap,
            columns=("code", "name", "company", "phone", "total", "balance"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("code", "ID", 80, "w"),
            ("name", "Supplier Name", 140, "w"),
            ("company", "Company", 125, "w"),
            ("phone", "Phone", 105, "w"),
            ("total", "Purchases", 105, "e"),
            ("balance", "Balance Due", 100, "e"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._load_details())

        scroll = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)

        actions = ctk.CTkFrame(left_card, fg_color="transparent")
        actions.grid(row=2, column=0, padx=14, pady=(4, 14), sticky="ew")

        ctk.CTkButton(
            actions,
            text="Edit Supplier",
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._edit_selected,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions,
            text="Delete Supplier",
            height=34,
            corner_radius=10,
            fg_color=Theme.DANGER_BG,
            hover_color="#FFCDD2",
            text_color=Theme.DANGER_FG,
            font=Theme.font(12, "bold"),
            command=self._delete_selected,
        ).pack(side="left")

        # Right: Supplier Details & Purchase History
        right_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        right_card.grid(row=1, column=1, padx=(8, 0), sticky="nsew")
        right_card.grid_columnconfigure(0, weight=1)
        right_card.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            right_card,
            text="Supplier Profile & Purchase History",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 6), sticky="w")

        self.detail_box = ctk.CTkFrame(
            right_card,
            fg_color=Theme.SURFACE_ALT,
            corner_radius=10,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        self.detail_box.grid(row=1, column=0, padx=14, pady=(0, 10), sticky="ew")

        self.detail_label = ctk.CTkLabel(
            self.detail_box,
            text="Select a supplier to inspect contact details, purchase invoices, and balances.",
            font=Theme.font(12),
            text_color=Theme.TEXT_DARK_GRAY,
            justify="left",
            wraplength=420,
        )
        self.detail_label.pack(padx=12, pady=10, anchor="w")

        hist_wrap = ctk.CTkFrame(right_card, fg_color="transparent")
        hist_wrap.grid(row=2, column=0, padx=14, pady=(0, 14), sticky="nsew")
        hist_wrap.grid_columnconfigure(0, weight=1)
        hist_wrap.grid_rowconfigure(0, weight=1)

        self.pur_tree = ttk.Treeview(
            hist_wrap,
            columns=("inv", "date", "total", "paid", "bal"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("inv", "Invoice #", 125, "w"),
            ("date", "Date", 95, "center"),
            ("total", "Total", 95, "e"),
            ("paid", "Paid", 95, "e"),
            ("bal", "Remaining", 95, "e"),
        ):
            self.pur_tree.heading(cid, text=title)
            self.pur_tree.column(cid, width=w, anchor=anc)
        self.pur_tree.grid(row=0, column=0, sticky="nsew")

        p_scroll = ttk.Scrollbar(hist_wrap, orient="vertical", command=self.pur_tree.yview)
        p_scroll.grid(row=0, column=1, sticky="ns")
        self.pur_tree.configure(yscrollcommand=p_scroll.set)

    def refresh(self) -> None:
        self._load_suppliers()

    def _load_suppliers(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        self._suppliers_by_id.clear()

        for s in self.supplier_service.list_suppliers(self.search_entry.get()):
            self._suppliers_by_id[s.id] = s
            self.tree.insert(
                "",
                "end",
                iid=str(s.id),
                values=(
                    s.supplier_code,
                    s.name,
                    s.company_name or "-",
                    s.phone or "-",
                    format_pkr(s.total_purchases_paisa, include_currency=False),
                    format_pkr(s.outstanding_balance_paisa, include_currency=False),
                ),
            )

    def _get_selected(self) -> SupplierSummary | None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select Supplier", "Please select a supplier first.", parent=self)
            return None
        return self._suppliers_by_id.get(int(sel[0]))

    def _load_details(self) -> None:
        sel = self.tree.selection()
        for r in self.pur_tree.get_children():
            self.pur_tree.delete(r)
        if not sel:
            return
        details = self.supplier_service.get_supplier_details(int(sel[0]))
        s = details.summary
        self.detail_label.configure(
            text=(
                f"{s.name} ({s.supplier_code})  |  Company: {s.company_name or '-'}\n"
                f"Phone: {s.phone or '-'}  |  Email: {s.email or '-'}  |  Address: {s.address or '-'}\n"
                f"Invoices: {s.purchase_count}  |  Total: {format_pkr(s.total_purchases_paisa)}  |  "
                f"Paid: {format_pkr(s.total_paid_paisa)}  |  Due: {format_pkr(s.outstanding_balance_paisa)}"
            )
        )
        for pur in details.purchases:
            self.pur_tree.insert(
                "",
                "end",
                values=(
                    pur.invoice_number,
                    pur.purchase_date.strftime("%Y-%m-%d"),
                    format_pkr(pur.total_amount_paisa, include_currency=False),
                    format_pkr(pur.paid_amount_paisa, include_currency=False),
                    format_pkr(pur.remaining_balance_paisa, include_currency=False),
                ),
            )

    def _add_supplier(self) -> None:
        dlg = SupplierFormDialog(self, self.supplier_service)
        self.wait_window(dlg)
        if dlg.saved_supplier is not None:
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()

    def _edit_selected(self) -> None:
        sup = self._get_selected()
        if sup is None:
            return
        dlg = SupplierFormDialog(self, self.supplier_service, supplier=sup)
        self.wait_window(dlg)
        if dlg.saved_supplier is not None:
            self.refresh()
            self._load_details()
            if self.on_data_changed:
                self.on_data_changed()

    def _delete_selected(self) -> None:
        sup = self._get_selected()
        if sup is None:
            return
        if not messagebox.askyesno(
            "Confirm Delete",
            f"Delete supplier '{sup.name}' ({sup.supplier_code})?",
            parent=self,
        ):
            return
        try:
            self.supplier_service.delete_supplier(sup.id)
        except SupplierError as exc:
            messagebox.showerror("Cannot Delete", str(exc), parent=self)
            return
        self.refresh()
        if self.on_data_changed:
            self.on_data_changed()
