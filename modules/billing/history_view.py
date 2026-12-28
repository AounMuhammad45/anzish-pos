"""Dedicated Sales History view (auditable, read-only bills with reprint & PDF)."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from config.settings import PAYMENT_METHODS
from database.models import Sale
from modules.billing.service import BillingService
from modules.receipts.preview_dialog import ReceiptPreviewDialog
from modules.receipts.service import ReceiptService
from modules.reports.export_service import ExportService
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr
from utils.validators import ValidationError, parse_optional_date


class SaleDetailsDialog(ctk.CTkToplevel):
    """Read-only detail modal showing bill items, discounts, customer, and returns."""

    def __init__(
        self,
        master,
        sale: Sale,
        receipt_service: ReceiptService,
    ) -> None:
        super().__init__(master)
        self.sale = sale
        self.receipt_service = receipt_service

        self.title(f"Bill Details - {sale.bill_number}")
        self.geometry("700x520")
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()
        configure_treeview_style(self)

        card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(1, weight=1)

        cust_name = sale.customer.name if sale.customer else "Walk-in Customer"
        ctk.CTkLabel(
            card,
            text=(
                f"Bill #{sale.bill_number}   |   Status: {sale.status}\n"
                f"Date: {sale.created_at:%Y-%m-%d %I:%M %p}   |   Customer: {cust_name}   |   Payment: {sale.payment_method}"
            ),
            font=Theme.font(13, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
            justify="left",
        ).grid(row=0, column=0, padx=14, pady=(12, 8), sticky="w")

        wrap = ctk.CTkFrame(card, fg_color="transparent")
        wrap.grid(row=1, column=0, padx=14, pady=(0, 8), sticky="nsew")
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)

        tree = ttk.Treeview(
            wrap,
            columns=("code", "name", "qty", "price", "total"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("code", "Code", 90, "w"),
            ("name", "Product Name", 250, "w"),
            ("qty", "Qty", 65, "center"),
            ("price", "Unit Price", 105, "e"),
            ("total", "Line Total", 115, "e"),
        ):
            tree.heading(cid, text=title)
            tree.column(cid, width=w, anchor=anc)
        tree.grid(row=0, column=0, sticky="nsew")

        for item in sale.items:
            tree.insert(
                "",
                "end",
                values=(
                    item.product_code,
                    item.product_name,
                    item.quantity,
                    format_pkr(item.unit_price_paisa, include_currency=False),
                    format_pkr(item.line_total_paisa, include_currency=False),
                ),
            )

        ctk.CTkLabel(
            card,
            text=(
                f"Subtotal: {format_pkr(sale.subtotal_paisa)}   |   "
                f"Discount: {format_pkr(sale.discount_paisa)}   |   "
                f"Grand Total: {format_pkr(sale.grand_total_paisa)}\n"
                f"Paid: {format_pkr(sale.amount_received_paisa)}   |   "
                f"Change: {format_pkr(sale.change_return_paisa)}   |   "
                f"Balance Due: {format_pkr(sale.balance_due_paisa)}"
            ),
            font=Theme.font(12, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
            justify="right",
        ).grid(row=2, column=0, padx=14, pady=(4, 8), sticky="e")

        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.grid(row=3, column=0, padx=14, pady=(0, 12), sticky="ew")

        ctk.CTkButton(
            btns,
            text="Reprint / Save PDF Receipt",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=lambda: ReceiptPreviewDialog(self, self.sale, self.receipt_service),
        ).pack(side="left")

        ctk.CTkButton(
            btns,
            text="Close",
            height=36,
            width=90,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).pack(side="right")


class SalesHistoryView(ctk.CTkFrame):
    """Completed sales history viewer with search, filters, details, and PDF/reprint."""

    def __init__(
        self,
        master,
        billing_service: BillingService,
        receipt_service: ReceiptService,
        export_service: ExportService,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.billing_service = billing_service
        self.receipt_service = receipt_service
        self.export_service = export_service

        self._sales_by_id: dict[int, Sale] = {}
        self._method_var = ctk.StringVar(value="All Methods")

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
            text="Sales History",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        exp_row = ctk.CTkFrame(top_bar, fg_color="transparent")
        exp_row.grid(row=0, column=1, sticky="e")

        ctk.CTkButton(
            exp_row,
            text="Export PDF",
            width=105,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=lambda: self._export("pdf"),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            exp_row,
            text="Export Excel",
            width=110,
            height=34,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=lambda: self._export("excel"),
        ).pack(side="left")

        # Search & Filters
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
            placeholder_text="Search by bill number or customer name/phone...",
            border_color=Theme.BORDER_SOFT,
        )
        self.search_entry.grid(row=0, column=0, padx=(12, 8), pady=10, sticky="ew")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._load_table())

        ctk.CTkOptionMenu(
            toolbar,
            values=["All Methods", *PAYMENT_METHODS],
            variable=self._method_var,
            width=145,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_table(),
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
            text="Apply",
            width=75,
            height=34,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._load_table,
        ).grid(row=0, column=4, padx=(4, 12), pady=10)

        # Table Card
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
        wrap.grid(row=0, column=0, padx=14, pady=(14, 8), sticky="nsew")
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)

        cols = (
            "bill",
            "date",
            "customer",
            "items",
            "subtotal",
            "discount",
            "total",
            "method",
            "paid",
            "status",
        )
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", style="Anzish.Treeview")
        for cid, title, w, anc in (
            ("bill", "Bill #", 125, "w"),
            ("date", "Date & Time", 130, "center"),
            ("customer", "Customer", 135, "w"),
            ("items", "Items", 55, "center"),
            ("subtotal", "Subtotal", 90, "e"),
            ("discount", "Discount", 80, "e"),
            ("total", "Grand Total", 95, "e"),
            ("method", "Payment", 75, "center"),
            ("paid", "Paid", 90, "e"),
            ("status", "Status", 110, "center"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda _e: self._view_details())

        v_scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        v_scroll.grid(row=0, column=1, sticky="ns")
        h_scroll = ttk.Scrollbar(wrap, orient="horizontal", command=self.tree.xview)
        h_scroll.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.grid(row=1, column=0, padx=14, pady=(4, 14), sticky="ew")

        ctk.CTkButton(
            actions,
            text="View Bill Details",
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._view_details,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions,
            text="Reprint / Save PDF Receipt",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._open_receipt,
        ).pack(side="left")

        self.summary_label = ctk.CTkLabel(
            actions,
            text="",
            font=Theme.font(12, "bold"),
            text_color=Theme.TEXT_MUTED,
        )
        self.summary_label.pack(side="right", padx=6)

    def refresh(self) -> None:
        self._load_table()

    def _parse_dates(self) -> tuple[date | None, date | None]:
        try:
            return (
                parse_optional_date(self.from_entry.get(), "From Date"),
                parse_optional_date(self.to_entry.get(), "To Date"),
            )
        except ValidationError as exc:
            messagebox.showerror("Date Error", str(exc), parent=self)
            return None, None

    def _load_table(self) -> None:
        s_d, e_d = self._parse_dates()
        for r in self.tree.get_children():
            self.tree.delete(r)
        self._sales_by_id.clear()

        sales = self.billing_service.list_sales(
            search_query=self.search_entry.get(),
            start_date=s_d,
            end_date=e_d,
            payment_method=self._method_var.get(),
        )
        total_paisa = 0
        for s in sales:
            self._sales_by_id[s.id] = s
            total_paisa += s.grand_total_paisa
            self.tree.insert(
                "",
                "end",
                iid=str(s.id),
                values=(
                    s.bill_number,
                    s.created_at.strftime("%Y-%m-%d %I:%M %p"),
                    s.customer.name if s.customer else "Walk-in Customer",
                    sum(i.quantity for i in s.items),
                    format_pkr(s.subtotal_paisa, include_currency=False),
                    format_pkr(s.discount_paisa, include_currency=False),
                    format_pkr(s.grand_total_paisa, include_currency=False),
                    s.payment_method,
                    format_pkr(s.amount_received_paisa, include_currency=False),
                    s.status,
                ),
            )
        self.summary_label.configure(
            text=f"{len(sales)} bill(s)  •  Total: {format_pkr(total_paisa)}"
        )

    def _get_selected_sale(self) -> Sale | None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select Bill", "Please select a bill first.", parent=self)
            return None
        return self.billing_service.get_sale_with_items(int(sel[0]))

    def _view_details(self) -> None:
        sale = self._get_selected_sale()
        if sale is not None:
            SaleDetailsDialog(self, sale, self.receipt_service)

    def _open_receipt(self) -> None:
        sale = self._get_selected_sale()
        if sale is not None:
            ReceiptPreviewDialog(self, sale, self.receipt_service)

    def _export(self, fmt: str) -> None:
        s_d, e_d = self._parse_dates()
        ext = ".pdf" if fmt == "pdf" else ".xlsx"
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Export Sales Report",
            initialdir=str(self.export_service.output_dir),
            initialfile=f"Sales_Report_{date.today():%Y%m%d}{ext}",
            defaultextension=ext,
        )
        if not dest:
            return
        saved = self.export_service.export_report(
            "Sales Report",
            fmt,
            start_date=s_d or date.today().replace(day=1),
            end_date=e_d or date.today(),
            output_path=Path(dest),
        )
        messagebox.showinfo("Export Complete", f"Saved to:\n{saved}", parent=self)
