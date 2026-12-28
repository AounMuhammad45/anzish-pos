"""Sales Returns & Refunds view allowing partial/full returns without deleting original bills."""

from __future__ import annotations

from tkinter import messagebox, ttk

import customtkinter as ctk

from config.settings import PAYMENT_METHODS, RETURN_CONDITIONS
from database.models import Sale
from modules.sales_returns.service import (
    ReturnableSaleItem,
    SalesReturnError,
    SalesReturnLineInput,
    SalesReturnService,
)
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr


class SalesReturnsView(ctk.CTkFrame):
    """Screen to look up a bill, process partial/full refunds, and view return history."""

    def __init__(
        self,
        master,
        sales_return_service: SalesReturnService,
        on_data_changed=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.sales_return_service = sales_return_service
        self.on_data_changed = on_data_changed

        self._active_sale: Sale | None = None
        self._returnable_items: list[ReturnableSaleItem] = []
        self._qty_entries: dict[int, ctk.CTkEntry] = {}
        self._cond_vars: dict[int, ctk.StringVar] = {}
        self._refund_method_var = ctk.StringVar(value="Cash")
        self._restore_stock_var = ctk.BooleanVar(value=True)

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=5)
        self.grid_columnconfigure(1, weight=6)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self,
            text="Sales Returns & Refunds",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        # Left Panel: Lookup Bill & Process Return
        left_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        left_card.grid(row=1, column=0, padx=(0, 8), sticky="nsew")
        left_card.grid_columnconfigure(0, weight=1)
        left_card.grid_rowconfigure(2, weight=1)

        lookup_row = ctk.CTkFrame(left_card, fg_color="transparent")
        lookup_row.grid(row=0, column=0, padx=14, pady=(14, 8), sticky="ew")
        lookup_row.grid_columnconfigure(0, weight=1)

        self.bill_entry = ctk.CTkEntry(
            lookup_row,
            height=36,
            corner_radius=10,
            placeholder_text="Enter Bill Number (e.g., ANZ-20261129-0001)...",
            border_color=Theme.BORDER_SOFT,
        )
        self.bill_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        self.bill_entry.bind("<Return>", lambda _e: self._find_sale())

        ctk.CTkButton(
            lookup_row,
            text="Find Bill",
            width=95,
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._find_sale,
        ).grid(row=0, column=1)

        self.sale_info_label = ctk.CTkLabel(
            left_card,
            text="Search a bill number to select products to return.",
            font=Theme.font(12, "bold"),
            text_color=Theme.TEXT_MUTED,
            justify="left",
        )
        self.sale_info_label.grid(row=1, column=0, padx=14, pady=(0, 8), sticky="w")

        self.items_scroll = ctk.CTkScrollableFrame(
            left_card, fg_color=Theme.SURFACE_ALT, corner_radius=10
        )
        self.items_scroll.grid(row=2, column=0, padx=14, pady=(0, 10), sticky="nsew")
        self.items_scroll.grid_columnconfigure(0, weight=1)

        # Return Policy & Refund Form
        form = ctk.CTkFrame(left_card, fg_color="transparent")
        form.grid(row=3, column=0, padx=14, pady=(0, 14), sticky="ew")
        form.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(form, text="Refund Method:", font=Theme.font(12, "bold")).grid(
            row=0, column=0, padx=(0, 8), pady=4, sticky="w"
        )
        ctk.CTkSegmentedButton(
            form,
            values=list(PAYMENT_METHODS),
            variable=self._refund_method_var,
            selected_color=Theme.ACCENT_DARK_PINK,
            selected_hover_color=Theme.ACCENT_HOVER,
            unselected_color=Theme.PRIMARY_SOFT_PINK,
            unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=1, pady=4, sticky="ew")

        ctk.CTkCheckBox(
            form,
            text="Restore stock for items in 'Good' condition",
            variable=self._restore_stock_var,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
        ).grid(row=1, column=0, columnspan=2, pady=6, sticky="w")

        ctk.CTkLabel(form, text="Reason *:", font=Theme.font(12, "bold")).grid(
            row=2, column=0, padx=(0, 8), pady=4, sticky="w"
        )
        self.reason_entry = ctk.CTkEntry(
            form,
            height=34,
            corner_radius=10,
            placeholder_text="e.g., Customer returned unopened item / wrong shade",
        )
        self.reason_entry.grid(row=2, column=1, pady=4, sticky="ew")

        self.refund_preview_label = ctk.CTkLabel(
            form,
            text="Estimated Refund: PKR 0.00",
            font=Theme.font(14, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        )
        self.refund_preview_label.grid(row=3, column=0, columnspan=2, pady=(8, 6), sticky="w")

        ctk.CTkButton(
            form,
            text="Process Sales Return & Refund",
            height=40,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._submit_return,
        ).grid(row=4, column=0, columnspan=2, pady=(4, 0), sticky="ew")

        # Right Panel: Sales Return History
        right_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        right_card.grid(row=1, column=1, padx=(8, 0), sticky="nsew")
        right_card.grid_columnconfigure(0, weight=1)
        right_card.grid_rowconfigure(1, weight=1)

        head_row = ctk.CTkFrame(right_card, fg_color="transparent")
        head_row.grid(row=0, column=0, padx=14, pady=(14, 8), sticky="ew")
        head_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            head_row,
            text="Sales Return History",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, sticky="w")

        self.search_hist_entry = ctk.CTkEntry(
            head_row,
            width=210,
            height=32,
            corner_radius=8,
            placeholder_text="Filter by return # or bill #...",
        )
        self.search_hist_entry.grid(row=0, column=1, sticky="e")
        self.search_hist_entry.bind("<KeyRelease>", lambda _e: self._load_history())

        wrap = ctk.CTkFrame(right_card, fg_color="transparent")
        wrap.grid(row=1, column=0, padx=14, pady=(0, 14), sticky="nsew")
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            wrap,
            columns=("ret_no", "date", "bill", "refund", "method", "reason"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("ret_no", "Return #", 120, "w"),
            ("date", "Date", 125, "center"),
            ("bill", "Original Bill #", 120, "w"),
            ("refund", "Refund (PKR)", 95, "e"),
            ("method", "Method", 70, "center"),
            ("reason", "Reason", 170, "w"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")

        scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)

    def refresh(self) -> None:
        self._load_history()

    def _find_sale(self) -> None:
        try:
            sale = self.sales_return_service.find_sale_by_bill_number(
                self.bill_entry.get()
            )
            returnable = self.sales_return_service.get_returnable_items(sale.id)
        except SalesReturnError as exc:
            messagebox.showerror("Bill Lookup", str(exc), parent=self)
            return

        self._active_sale = sale
        self._returnable_items = returnable
        cust_name = sale.customer.name if sale.customer else "Walk-in Customer"
        self.sale_info_label.configure(
            text=(
                f"Bill {sale.bill_number}  |  {cust_name}  |  "
                f"Total: {format_pkr(sale.grand_total_paisa)}  |  Status: {sale.status}"
            ),
            text_color=Theme.ACCENT_DARK_PINK,
        )
        self._render_returnable_items()

    def _render_returnable_items(self) -> None:
        for child in self.items_scroll.winfo_children():
            child.destroy()
        self._qty_entries.clear()
        self._cond_vars.clear()

        for idx, r_item in enumerate(self._returnable_items):
            si = r_item.sale_item
            row = ctk.CTkFrame(
                self.items_scroll,
                fg_color=Theme.SECONDARY_WHITE,
                corner_radius=10,
                border_width=1,
                border_color=Theme.BORDER_SOFT,
            )
            row.grid(row=idx, column=0, padx=4, pady=4, sticky="ew")
            row.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                row,
                text=(
                    f"{si.product_name}\n"
                    f"Sold: {r_item.sold_qty}  |  Returned: {r_item.already_returned_qty}  |  "
                    f"Returnable: {r_item.remaining_returnable_qty}  @  "
                    f"{format_pkr(r_item.effective_unit_refund_paisa)}"
                ),
                font=Theme.font(11),
                justify="left",
            ).grid(row=0, column=0, padx=10, pady=6, sticky="w")

            cond_var = ctk.StringVar(value="Good")
            self._cond_vars[si.id] = cond_var
            ctk.CTkOptionMenu(
                row,
                values=list(RETURN_CONDITIONS),
                variable=cond_var,
                width=95,
                height=30,
                corner_radius=8,
                fg_color=Theme.PRIMARY_SOFT_PINK,
                button_color=Theme.ACCENT_DARK_PINK,
                text_color=Theme.TEXT_DARK_GRAY,
            ).grid(row=0, column=1, padx=4, pady=6)

            qty_ent = ctk.CTkEntry(row, width=60, height=30, corner_radius=8)
            qty_ent.grid(row=0, column=2, padx=(4, 10), pady=6)
            qty_ent.insert(0, "0")
            if r_item.remaining_returnable_qty <= 0:
                qty_ent.configure(state="disabled")
            qty_ent.bind("<KeyRelease>", lambda _e: self._update_refund_preview())
            self._qty_entries[si.id] = qty_ent

        self._update_refund_preview()

    def _update_refund_preview(self) -> None:
        total_paisa = 0
        for r_item in self._returnable_items:
            ent = self._qty_entries.get(r_item.sale_item.id)
            if ent is None:
                continue
            try:
                q = int(ent.get().strip() or "0")
            except ValueError:
                q = 0
            if q > 0:
                total_paisa += q * r_item.effective_unit_refund_paisa
        self.refund_preview_label.configure(
            text=f"Estimated Refund: {format_pkr(total_paisa)}"
        )

    def _submit_return(self) -> None:
        if self._active_sale is None:
            messagebox.showwarning("No Bill Selected", "Find a bill first.", parent=self)
            return

        lines: list[SalesReturnLineInput] = []
        for si_id, ent in self._qty_entries.items():
            raw = ent.get().strip() or "0"
            try:
                q = int(raw)
            except ValueError:
                messagebox.showerror("Invalid Qty", "Return quantity must be a whole number.", parent=self)
                return
            if q > 0:
                lines.append(
                    SalesReturnLineInput(
                        sale_item_id=si_id,
                        quantity=q,
                        condition=self._cond_vars[si_id].get(),
                    )
                )

        try:
            sr = self.sales_return_service.create_sales_return(
                sale_id=self._active_sale.id,
                items=lines,
                reason=self.reason_entry.get(),
                refund_method=self._refund_method_var.get(),
                restore_stock=self._restore_stock_var.get(),
            )
        except SalesReturnError as exc:
            messagebox.showerror("Return Error", str(exc), parent=self)
            return

        messagebox.showinfo(
            "Refund Recorded",
            f"Return {sr.return_number} saved.\nRefund Amount: {format_pkr(sr.total_refund_paisa)}",
            parent=self,
        )
        self.reason_entry.delete(0, "end")
        self._find_sale()
        self._load_history()
        if self.on_data_changed:
            self.on_data_changed()

    def _load_history(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        for sr in self.sales_return_service.list_sales_returns(
            self.search_hist_entry.get()
        ):
            self.tree.insert(
                "",
                "end",
                values=(
                    sr.return_number,
                    sr.created_at.strftime("%Y-%m-%d %I:%M %p"),
                    sr.sale.bill_number if sr.sale else "-",
                    format_pkr(sr.total_refund_paisa, include_currency=False),
                    sr.refund_method,
                    sr.reason,
                ),
            )
