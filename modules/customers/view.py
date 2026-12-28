"""Customer management view with CRUD, search, purchase history, and balances."""

from __future__ import annotations

from tkinter import messagebox, ttk

import customtkinter as ctk

from modules.billing.service import BillingService
from modules.customers.service import (
    CustomerError,
    CustomerInput,
    CustomerService,
    CustomerSummary,
)
from modules.receipts.preview_dialog import ReceiptPreviewDialog
from modules.receipts.service import ReceiptService
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr


class CustomerFormDialog(ctk.CTkToplevel):
    """Modal dialog for adding or editing a customer."""

    def __init__(
        self,
        master,
        customer_service: CustomerService,
        customer: CustomerSummary | None = None,
    ) -> None:
        super().__init__(master)
        self.customer_service = customer_service
        self.customer = customer
        self.saved_customer = None

        self.title("Edit Customer" if customer else "Add New Customer")
        self.geometry("460x430")
        self.resizable(False, False)
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        self._build_ui()
        if customer is not None:
            self._populate(customer)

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
            text=f"Edit {self.customer.customer_code}" if self.customer else "Customer Details",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 10), sticky="w")

        ctk.CTkLabel(card, text="Customer Name *", font=Theme.font(12, "bold")).grid(
            row=1, column=0, padx=16, pady=(2, 4), sticky="w"
        )
        self.name_entry = ctk.CTkEntry(card, height=36, corner_radius=10)
        self.name_entry.grid(row=2, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(card, text="Phone Number", font=Theme.font(12, "bold")).grid(
            row=3, column=0, padx=16, pady=(2, 4), sticky="w"
        )
        self.phone_entry = ctk.CTkEntry(
            card, height=36, corner_radius=10, placeholder_text="e.g., 03001234567"
        )
        self.phone_entry.grid(row=4, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(card, text="Address", font=Theme.font(12, "bold")).grid(
            row=5, column=0, padx=16, pady=(2, 4), sticky="w"
        )
        self.address_entry = ctk.CTkEntry(card, height=36, corner_radius=10)
        self.address_entry.grid(row=6, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(card, text="Notes", font=Theme.font(12, "bold")).grid(
            row=7, column=0, padx=16, pady=(2, 4), sticky="w"
        )
        self.notes_entry = ctk.CTkEntry(card, height=36, corner_radius=10)
        self.notes_entry.grid(row=8, column=0, padx=16, pady=(0, 14), sticky="ew")

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.grid(row=9, column=0, padx=16, pady=(0, 14), sticky="ew")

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
            text="Update" if self.customer else "Save Customer",
            height=38,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._save,
        ).pack(side="right")

    def _populate(self, c: CustomerSummary) -> None:
        self.name_entry.insert(0, c.name)
        if c.is_walk_in:
            self.name_entry.configure(state="disabled")
        if c.phone:
            self.phone_entry.insert(0, c.phone)
        if c.address:
            self.address_entry.insert(0, c.address)
        if c.notes:
            self.notes_entry.insert(0, c.notes)

    def _save(self) -> None:
        name = (
            self.customer.name
            if (self.customer and self.customer.is_walk_in)
            else self.name_entry.get()
        )
        payload = CustomerInput(
            name=name,
            phone=self.phone_entry.get(),
            address=self.address_entry.get(),
            notes=self.notes_entry.get(),
        )
        try:
            if self.customer is None:
                self.saved_customer = self.customer_service.create_customer(payload)
            else:
                self.saved_customer = self.customer_service.update_customer(
                    self.customer.id, payload
                )
        except CustomerError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self)
            return
        self.destroy()


class CustomersView(ctk.CTkFrame):
    """Customer directory with purchase history and balance inspection."""

    def __init__(
        self,
        master,
        customer_service: CustomerService,
        billing_service: BillingService,
        receipt_service: ReceiptService,
        on_data_changed=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.customer_service = customer_service
        self.billing_service = billing_service
        self.receipt_service = receipt_service
        self.on_data_changed = on_data_changed

        self._customers_by_id: dict[int, CustomerSummary] = {}
        self._sale_id_by_row: dict[str, int] = {}

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=6)
        self.grid_columnconfigure(1, weight=5)
        self.grid_rowconfigure(1, weight=1)

        # Header
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Customer Management",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            top_bar,
            text="+ Add Customer",
            height=38,
            width=145,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._add_customer,
        ).grid(row=0, column=1, sticky="e")

        # Left: Search & Customer Table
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
            placeholder_text="Search customers by name, phone, code, or address...",
            border_color=Theme.BORDER_SOFT,
        )
        self.search_entry.grid(row=0, column=0, padx=14, pady=(14, 10), sticky="ew")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._load_customers())

        tree_wrap = ctk.CTkFrame(left_card, fg_color="transparent")
        tree_wrap.grid(row=1, column=0, padx=14, pady=(0, 8), sticky="nsew")
        tree_wrap.grid_columnconfigure(0, weight=1)
        tree_wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            tree_wrap,
            columns=("code", "name", "phone", "bills", "total", "balance"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("code", "ID", 85, "w"),
            ("name", "Customer Name", 160, "w"),
            ("phone", "Phone", 110, "w"),
            ("bills", "Bills", 55, "center"),
            ("total", "Total Purchased", 115, "e"),
            ("balance", "Balance Due", 100, "e"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._load_selected_profile())

        scroll = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)

        actions = ctk.CTkFrame(left_card, fg_color="transparent")
        actions.grid(row=2, column=0, padx=14, pady=(4, 14), sticky="ew")

        ctk.CTkButton(
            actions,
            text="Edit Customer",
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
            text="Delete Customer",
            height=34,
            corner_radius=10,
            fg_color=Theme.DANGER_BG,
            hover_color="#FFCDD2",
            text_color=Theme.DANGER_FG,
            font=Theme.font(12, "bold"),
            command=self._delete_selected,
        ).pack(side="left")

        # Right: Customer Profile & Purchase History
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
            text="Customer Profile & Purchase History",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 6), sticky="w")

        self.profile_box = ctk.CTkFrame(
            right_card,
            fg_color=Theme.SURFACE_ALT,
            corner_radius=10,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        self.profile_box.grid(row=1, column=0, padx=14, pady=(0, 10), sticky="ew")

        self.profile_label = ctk.CTkLabel(
            self.profile_box,
            text="Select a customer to view profile, total purchases, and previous bills.",
            font=Theme.font(12),
            text_color=Theme.TEXT_DARK_GRAY,
            justify="left",
            wraplength=420,
        )
        self.profile_label.pack(padx=12, pady=10, anchor="w")

        hist_wrap = ctk.CTkFrame(right_card, fg_color="transparent")
        hist_wrap.grid(row=2, column=0, padx=14, pady=(0, 8), sticky="nsew")
        hist_wrap.grid_columnconfigure(0, weight=1)
        hist_wrap.grid_rowconfigure(0, weight=1)

        self.bills_tree = ttk.Treeview(
            hist_wrap,
            columns=("bill", "date", "total", "paid", "due", "status"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("bill", "Bill #", 120, "w"),
            ("date", "Date", 95, "center"),
            ("total", "Total", 85, "e"),
            ("paid", "Paid", 85, "e"),
            ("due", "Due", 75, "e"),
            ("status", "Status", 95, "center"),
        ):
            self.bills_tree.heading(cid, text=title)
            self.bills_tree.column(cid, width=w, anchor=anc)
        self.bills_tree.grid(row=0, column=0, sticky="nsew")
        self.bills_tree.bind("<Double-1>", self._open_selected_bill)

        b_scroll = ttk.Scrollbar(hist_wrap, orient="vertical", command=self.bills_tree.yview)
        b_scroll.grid(row=0, column=1, sticky="ns")
        self.bills_tree.configure(yscrollcommand=b_scroll.set)

        ctk.CTkLabel(
            right_card,
            text="Tip: Double-click any bill to open & print its receipt",
            font=Theme.font(11),
            text_color=Theme.TEXT_MUTED,
        ).grid(row=3, column=0, padx=14, pady=(0, 12), sticky="w")

    def refresh(self) -> None:
        self._load_customers()

    def _load_customers(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        self._customers_by_id.clear()

        customers = self.customer_service.list_customers(self.search_entry.get())
        for c in customers:
            self._customers_by_id[c.id] = c
            self.tree.insert(
                "",
                "end",
                iid=str(c.id),
                values=(
                    c.customer_code,
                    c.name,
                    c.phone or "-",
                    c.bill_count,
                    format_pkr(c.total_purchased_paisa, include_currency=False),
                    format_pkr(c.outstanding_balance_paisa, include_currency=False),
                ),
            )

    def _get_selected(self) -> CustomerSummary | None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select Customer", "Please select a customer first.", parent=self)
            return None
        return self._customers_by_id.get(int(sel[0]))

    def _load_selected_profile(self) -> None:
        sel = self.tree.selection()
        for r in self.bills_tree.get_children():
            self.bills_tree.delete(r)
        self._sale_id_by_row.clear()
        if not sel:
            return
        prof = self.customer_service.get_customer_profile(int(sel[0]))
        s = prof.summary
        self.profile_label.configure(
            text=(
                f"{s.name} ({s.customer_code})  |  Added: {s.date_added:%Y-%m-%d}\n"
                f"Phone: {s.phone or '-'}   |   Address: {s.address or '-'}\n"
                f"Bills: {s.bill_count}   |   Total Purchased: {format_pkr(s.total_purchased_paisa)}   |   "
                f"Outstanding: {format_pkr(s.outstanding_balance_paisa)}"
            )
        )
        for sale in prof.sales:
            iid = self.bills_tree.insert(
                "",
                "end",
                values=(
                    sale.bill_number,
                    sale.created_at.strftime("%Y-%m-%d"),
                    format_pkr(sale.grand_total_paisa, include_currency=False),
                    format_pkr(sale.amount_received_paisa, include_currency=False),
                    format_pkr(sale.balance_due_paisa, include_currency=False),
                    sale.status,
                ),
            )
            self._sale_id_by_row[iid] = sale.id

    def _open_selected_bill(self, _event) -> None:
        sel = self.bills_tree.selection()
        if not sel:
            return
        sale_id = self._sale_id_by_row.get(sel[0])
        if sale_id is None:
            return
        sale = self.billing_service.get_sale_with_items(sale_id)
        ReceiptPreviewDialog(self, sale, self.receipt_service)

    def _add_customer(self) -> None:
        dlg = CustomerFormDialog(self, self.customer_service)
        self.wait_window(dlg)
        if dlg.saved_customer is not None:
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()

    def _edit_selected(self) -> None:
        cust = self._get_selected()
        if cust is None:
            return
        dlg = CustomerFormDialog(self, self.customer_service, customer=cust)
        self.wait_window(dlg)
        if dlg.saved_customer is not None:
            self.refresh()
            self._load_selected_profile()
            if self.on_data_changed:
                self.on_data_changed()

    def _delete_selected(self) -> None:
        cust = self._get_selected()
        if cust is None:
            return
        if not messagebox.askyesno(
            "Confirm Delete",
            f"Delete customer '{cust.name}' ({cust.customer_code})?",
            parent=self,
        ):
            return
        try:
            self.customer_service.delete_customer(cust.id)
        except CustomerError as exc:
            messagebox.showerror("Cannot Delete", str(exc), parent=self)
            return
        self.refresh()
        if self.on_data_changed:
            self.on_data_changed()
