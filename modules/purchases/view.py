"""Supplier purchase invoices and purchase return management views."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import uuid

import customtkinter as ctk

from config.settings import PAYMENT_METHODS
from database.models import Product, Purchase
from modules.categories.service import CategoryService
from modules.products.service import ProductService
from modules.products.view import ProductFormDialog
from modules.purchases.service import (
    PurchaseError,
    PurchaseLineInput,
    PurchaseReturnLineInput,
    PurchaseService,
)
from modules.receipts.service import ReceiptService
from modules.reports.export_service import ExportService
from modules.suppliers.service import SupplierService
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr, format_pkr_compact, pkr_to_paisa


class NewPurchaseDialog(ctk.CTkToplevel):
    """Modal dialog for creating a multi-item supplier purchase invoice."""

    def __init__(
        self,
        master,
        purchase_service: PurchaseService,
        supplier_service: SupplierService,
        product_service: ProductService,
        category_service: CategoryService,
    ) -> None:
        super().__init__(master)
        self.purchase_service = purchase_service
        self.supplier_service = supplier_service
        self.product_service = product_service
        self.category_service = category_service

        self.saved_purchase: Purchase | None = None
        self._submission_token = uuid.uuid4().hex
        self._supplier_map: dict[str, int] = {}
        self._product_map: dict[str, Product] = {}
        self._lines: list[tuple[Product, int, int]] = []  # (product, qty, unit_cost_paisa)

        self._sup_var = ctk.StringVar(value="")
        self._prod_var = ctk.StringVar(value="")
        self._pay_var = ctk.StringVar(value="Cash")

        self.title("New Supplier Purchase Invoice")
        self.geometry("820x660")
        self.minsize(740, 580)
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        configure_treeview_style(self)
        self._build_ui()
        self._load_dropdowns()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header Card: Supplier, Date, Invoice Ref
        top_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        top_card.grid(row=0, column=0, padx=16, pady=(14, 8), sticky="ew")
        top_card.grid_columnconfigure(0, weight=2)
        top_card.grid_columnconfigure(1, weight=1)
        top_card.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(top_card, text="Supplier *", font=Theme.font(12, "bold")).grid(
            row=0, column=0, padx=12, pady=(10, 2), sticky="w"
        )
        ctk.CTkLabel(top_card, text="Purchase Date (YYYY-MM-DD)", font=Theme.font(12, "bold")).grid(
            row=0, column=1, padx=8, pady=(10, 2), sticky="w"
        )
        ctk.CTkLabel(top_card, text="Invoice # (optional auto)", font=Theme.font(12, "bold")).grid(
            row=0, column=2, padx=(8, 12), pady=(10, 2), sticky="w"
        )

        self.sup_menu = ctk.CTkOptionMenu(
            top_card,
            values=["No suppliers"],
            variable=self._sup_var,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
        )
        self.sup_menu.grid(row=1, column=0, padx=12, pady=(0, 12), sticky="ew")

        self.date_entry = ctk.CTkEntry(top_card, height=34, corner_radius=10)
        self.date_entry.grid(row=1, column=1, padx=8, pady=(0, 12), sticky="ew")
        self.date_entry.insert(0, date.today().strftime("%Y-%m-%d"))

        self.inv_entry = ctk.CTkEntry(
            top_card, height=34, corner_radius=10, placeholder_text="Auto-generated"
        )
        self.inv_entry.grid(row=1, column=2, padx=(8, 12), pady=(0, 12), sticky="ew")

        # Add Product Line Card
        line_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        line_card.grid(row=1, column=0, padx=16, pady=4, sticky="ew")
        line_card.grid_columnconfigure(0, weight=3)

        ctk.CTkLabel(
            line_card, text="Select Product", font=Theme.font(12, "bold")
        ).grid(row=0, column=0, padx=12, pady=(10, 2), sticky="w")
        ctk.CTkLabel(line_card, text="Qty *", font=Theme.font(12, "bold")).grid(
            row=0, column=1, padx=6, pady=(10, 2), sticky="w"
        )
        ctk.CTkLabel(
            line_card, text="Unit Cost (PKR) *", font=Theme.font(12, "bold")
        ).grid(row=0, column=2, padx=6, pady=(10, 2), sticky="w")

        self.prod_menu = ctk.CTkOptionMenu(
            line_card,
            values=["No products"],
            variable=self._prod_var,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._prefill_cost(),
        )
        self.prod_menu.grid(row=1, column=0, padx=(12, 6), pady=(0, 12), sticky="ew")

        self.qty_entry = ctk.CTkEntry(line_card, width=80, height=34, corner_radius=10)
        self.qty_entry.grid(row=1, column=1, padx=6, pady=(0, 12))
        self.qty_entry.insert(0, "1")

        self.cost_entry = ctk.CTkEntry(line_card, width=110, height=34, corner_radius=10)
        self.cost_entry.grid(row=1, column=2, padx=6, pady=(0, 12))

        ctk.CTkButton(
            line_card,
            text="+ Add Line",
            width=95,
            height=34,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._add_line,
        ).grid(row=1, column=3, padx=6, pady=(0, 12))

        ctk.CTkButton(
            line_card,
            text="+ New Product",
            width=115,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._create_new_product,
        ).grid(row=1, column=4, padx=(4, 12), pady=(0, 12))

        # Lines Table
        tbl_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        tbl_card.grid(row=2, column=0, padx=16, pady=6, sticky="nsew")
        tbl_card.grid_columnconfigure(0, weight=1)
        tbl_card.grid_rowconfigure(0, weight=1)

        wrap = ctk.CTkFrame(tbl_card, fg_color="transparent")
        wrap.grid(row=0, column=0, padx=12, pady=(12, 6), sticky="nsew")
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            wrap,
            columns=("code", "name", "qty", "cost", "subtotal"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("code", "Code", 95, "w"),
            ("name", "Product Name", 280, "w"),
            ("qty", "Qty", 70, "center"),
            ("cost", "Unit Cost (PKR)", 120, "e"),
            ("subtotal", "Subtotal (PKR)", 130, "e"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")

        scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)

        ctk.CTkButton(
            tbl_card,
            text="Remove Selected Line",
            width=160,
            height=30,
            corner_radius=8,
            fg_color=Theme.DANGER_BG,
            hover_color="#FFCDD2",
            text_color=Theme.DANGER_FG,
            font=Theme.font(11, "bold"),
            command=self._remove_selected_line,
        ).grid(row=1, column=0, padx=12, pady=(0, 10), sticky="w")

        # Bottom Payment & Totals Card
        pay_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        pay_card.grid(row=3, column=0, padx=16, pady=(4, 14), sticky="ew")
        pay_card.grid_columnconfigure(1, weight=1)
        pay_card.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(pay_card, text="Payment Method:", font=Theme.font(12, "bold")).grid(
            row=0, column=0, padx=(12, 6), pady=(10, 6), sticky="w"
        )
        ctk.CTkSegmentedButton(
            pay_card,
            values=list(PAYMENT_METHODS),
            variable=self._pay_var,
            selected_color=Theme.ACCENT_DARK_PINK,
            selected_hover_color=Theme.ACCENT_HOVER,
            unselected_color=Theme.PRIMARY_SOFT_PINK,
            unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=1, padx=6, pady=(10, 6), sticky="ew")

        ctk.CTkLabel(pay_card, text="Paid Amount (PKR):", font=Theme.font(12, "bold")).grid(
            row=0, column=2, padx=(12, 6), pady=(10, 6), sticky="w"
        )
        self.paid_entry = ctk.CTkEntry(pay_card, height=34, corner_radius=10)
        self.paid_entry.grid(row=0, column=3, padx=(0, 12), pady=(10, 6), sticky="ew")
        self.paid_entry.insert(0, "0")
        self.paid_entry.bind("<KeyRelease>", lambda _e: self._update_totals())

        ctk.CTkLabel(pay_card, text="Notes:", font=Theme.font(12, "bold")).grid(
            row=1, column=0, padx=(12, 6), pady=6, sticky="w"
        )
        self.notes_entry = ctk.CTkEntry(
            pay_card, height=34, corner_radius=10, placeholder_text="Optional notes"
        )
        self.notes_entry.grid(row=1, column=1, padx=6, pady=6, sticky="ew")

        self.total_label = ctk.CTkLabel(
            pay_card,
            text="Total: PKR 0.00   |   Remaining: PKR 0.00",
            font=Theme.font(14, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        )
        self.total_label.grid(row=1, column=2, columnspan=2, padx=12, pady=6, sticky="e")

        btns = ctk.CTkFrame(pay_card, fg_color="transparent")
        btns.grid(row=2, column=0, columnspan=4, padx=12, pady=(4, 12), sticky="ew")

        ctk.CTkButton(
            btns,
            text="Cancel",
            height=38,
            width=100,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        self.save_btn = ctk.CTkButton(
            btns,
            text="Save Purchase & Update Stock",
            height=38,
            width=220,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._save_purchase,
        )
        self.save_btn.pack(side="right")

    def _load_dropdowns(self) -> None:
        suppliers = self.supplier_service.list_suppliers()
        self._supplier_map.clear()
        if not suppliers:
            self.sup_menu.configure(values=["No suppliers (add one first)"])
            self._sup_var.set("No suppliers (add one first)")
        else:
            labels = []
            for s in suppliers:
                lbl = f"{s.name} ({s.supplier_code})"
                self._supplier_map[lbl] = s.id
                labels.append(lbl)
            self.sup_menu.configure(values=labels)
            if self._sup_var.get() not in self._supplier_map:
                self._sup_var.set(labels[0])

        products = self.product_service.list_products()
        self._product_map.clear()
        if not products:
            self.prod_menu.configure(values=["No products"])
            self._prod_var.set("No products")
        else:
            p_labels = []
            for p in products:
                lbl = f"{p.name} ({p.product_code})"
                self._product_map[lbl] = p
                p_labels.append(lbl)
            self.prod_menu.configure(values=p_labels)
            if self._prod_var.get() not in self._product_map:
                self._prod_var.set(p_labels[0])
            self._prefill_cost()

    def _prefill_cost(self) -> None:
        p = self._product_map.get(self._prod_var.get())
        if p is not None:
            self.cost_entry.delete(0, "end")
            self.cost_entry.insert(0, format_pkr_compact(p.purchase_price_paisa))

    def _create_new_product(self) -> None:
        cats = self.category_service.list_categories()
        if not cats:
            messagebox.showerror("No Categories", "Create a category first.", parent=self)
            return
        dlg = ProductFormDialog(self, self.product_service, cats)
        self.wait_window(dlg)
        if dlg.saved_product is not None:
            self._load_dropdowns()
            new_lbl = f"{dlg.saved_product.name} ({dlg.saved_product.product_code})"
            if new_lbl in self._product_map:
                self._prod_var.set(new_lbl)
                self._prefill_cost()

    def _add_line(self) -> None:
        p = self._product_map.get(self._prod_var.get())
        if p is None:
            messagebox.showerror("Select Product", "Please select a product.", parent=self)
            return
        try:
            qty = int(self.qty_entry.get().strip())
            if qty <= 0:
                raise ValueError("Quantity must be greater than zero.")
            cost_paisa = pkr_to_paisa(self.cost_entry.get().strip() or "0", allow_zero=True)
        except Exception as exc:
            messagebox.showerror("Invalid Line", str(exc), parent=self)
            return

        self._lines.append((p, qty, cost_paisa))
        self._refresh_lines_table()
        # Auto-default paid amount to full total
        total_paisa = sum(q * c for _, q, c in self._lines)
        self.paid_entry.delete(0, "end")
        self.paid_entry.insert(0, format_pkr_compact(total_paisa))
        self._update_totals()

    def _remove_selected_line(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._lines):
            self._lines.pop(idx)
        self._refresh_lines_table()
        self._update_totals()

    def _refresh_lines_table(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        for idx, (p, qty, cost_paisa) in enumerate(self._lines):
            self.tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    p.product_code,
                    p.name,
                    qty,
                    format_pkr(cost_paisa, include_currency=False),
                    format_pkr(qty * cost_paisa, include_currency=False),
                ),
            )

    def _update_totals(self) -> None:
        total_paisa = sum(q * c for _, q, c in self._lines)
        try:
            paid_paisa = pkr_to_paisa(self.paid_entry.get().strip() or "0", allow_zero=True)
        except Exception:
            paid_paisa = 0
        rem = max(0, total_paisa - paid_paisa)
        self.total_label.configure(
            text=f"Total: {format_pkr(total_paisa)}   |   Remaining: {format_pkr(rem)}"
        )

    def _save_purchase(self) -> None:
        sup_id = self._supplier_map.get(self._sup_var.get())
        if sup_id is None:
            messagebox.showerror(
                "Supplier Required", "Please add and select a supplier first.", parent=self
            )
            return
        if not self._lines:
            messagebox.showerror(
                "No Items", "Add at least one product line to the purchase.", parent=self
            )
            return

        self.save_btn.configure(state="disabled")
        try:
            line_inputs = [
                PurchaseLineInput(
                    product_id=p.id,
                    quantity=qty,
                    unit_cost=format_pkr_compact(cost_paisa),
                )
                for p, qty, cost_paisa in self._lines
            ]
            self.saved_purchase = self.purchase_service.create_purchase(
                supplier_id=sup_id,
                items=line_inputs,
                paid_amount=self.paid_entry.get().strip() or "0",
                payment_method=self._pay_var.get(),
                purchase_date=self.date_entry.get().strip() or None,
                invoice_number=self.inv_entry.get().strip() or None,
                notes=self.notes_entry.get().strip() or None,
                submission_token=self._submission_token,
            )
        except PurchaseError as exc:
            self.save_btn.configure(state="normal")
            messagebox.showerror("Purchase Error", str(exc), parent=self)
            return
        except Exception as exc:
            self.save_btn.configure(state="normal")
            messagebox.showerror("Transaction Rolled Back", str(exc), parent=self)
            return

        self.destroy()


class PurchaseReturnDialog(ctk.CTkToplevel):
    """Modal dialog for returning purchased items back to supplier."""

    def __init__(
        self,
        master,
        purchase_service: PurchaseService,
        purchase_id: int,
    ) -> None:
        super().__init__(master)
        self.purchase_service = purchase_service
        self.purchase_id = purchase_id
        self.saved_return = None
        self._qty_entries: dict[int, ctk.CTkEntry] = {}

        self.purchase = purchase_service.get_purchase(purchase_id)
        self.returnable = purchase_service.get_returnable_items(purchase_id)

        self.title(f"Purchase Return - {self.purchase.invoice_number}")
        self.geometry("680x500")
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        self._build_ui()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        head.grid(row=0, column=0, padx=16, pady=(14, 8), sticky="ew")

        sup_name = self.purchase.supplier.name if self.purchase.supplier else "-"
        ctk.CTkLabel(
            head,
            text=f"Invoice: {self.purchase.invoice_number}   |   Supplier: {sup_name}",
            font=Theme.font(14, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).pack(padx=14, pady=12, anchor="w")

        scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        scroll.grid(row=1, column=0, padx=16, pady=4, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)

        for idx, r_item in enumerate(self.returnable):
            pi = r_item.purchase_item
            row = ctk.CTkFrame(
                scroll,
                fg_color=Theme.SURFACE_ALT,
                corner_radius=10,
                border_width=1,
                border_color=Theme.BORDER_SOFT,
            )
            row.grid(row=idx, column=0, padx=6, pady=5, sticky="ew")
            row.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                row,
                text=(
                    f"{pi.product_name}  ({pi.product_code})\n"
                    f"Purchased: {r_item.purchased_qty}  |  Returned: {r_item.already_returned_qty}  |  "
                    f"Returnable: {r_item.remaining_returnable_qty}  @  {format_pkr(pi.unit_cost_paisa)}"
                ),
                font=Theme.font(12),
                justify="left",
            ).grid(row=0, column=0, padx=12, pady=8, sticky="w")

            qty_ent = ctk.CTkEntry(row, width=75, height=32, corner_radius=8)
            qty_ent.grid(row=0, column=1, padx=12, pady=8)
            qty_ent.insert(0, "0")
            if r_item.remaining_returnable_qty <= 0:
                qty_ent.configure(state="disabled")
            self._qty_entries[pi.id] = qty_ent

        bottom = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        bottom.grid(row=2, column=0, padx=16, pady=(6, 14), sticky="ew")
        bottom.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            bottom, text="Return Reason * (mandatory)", font=Theme.font(12, "bold")
        ).grid(row=0, column=0, padx=12, pady=(10, 2), sticky="w")
        self.reason_entry = ctk.CTkEntry(
            bottom,
            height=34,
            corner_radius=10,
            placeholder_text="e.g., Damaged packaging / wrong shade delivered",
        )
        self.reason_entry.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="ew")

        btns = ctk.CTkFrame(bottom, fg_color="transparent")
        btns.grid(row=2, column=0, padx=12, pady=(0, 12), sticky="ew")

        ctk.CTkButton(
            btns,
            text="Cancel",
            height=36,
            width=95,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btns,
            text="Confirm Return & Deduct Stock",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._submit,
        ).pack(side="right")

    def _submit(self) -> None:
        lines: list[PurchaseReturnLineInput] = []
        for item_id, ent in self._qty_entries.items():
            raw = ent.get().strip() or "0"
            try:
                q = int(raw)
            except ValueError:
                messagebox.showerror("Invalid Qty", "Return quantity must be a whole number.", parent=self)
                return
            if q > 0:
                lines.append(PurchaseReturnLineInput(purchase_item_id=item_id, quantity=q))

        try:
            self.saved_return = self.purchase_service.create_purchase_return(
                purchase_id=self.purchase_id,
                items=lines,
                reason=self.reason_entry.get(),
            )
        except PurchaseError as exc:
            messagebox.showerror("Return Error", str(exc), parent=self)
            return

        messagebox.showinfo(
            "Purchase Return Saved",
            f"Return {self.saved_return.return_number} saved.\n"
            f"Return Value: {format_pkr(self.saved_return.total_return_paisa)}",
            parent=self,
        )
        self.destroy()


class PurchaseDetailDialog(ctk.CTkToplevel):
    """Read-only modal inspecting a purchase invoice and allowing PDF print/export."""

    def __init__(
        self, master, purchase_service: PurchaseService, purchase_id: int
    ) -> None:
        super().__init__(master)
        self.purchase_service = purchase_service
        self.purchase = purchase_service.get_purchase(purchase_id)

        self.title(f"Purchase Invoice - {self.purchase.invoice_number}")
        self.geometry("680x500")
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

        sup_name = self.purchase.supplier.name if self.purchase.supplier else "-"
        ctk.CTkLabel(
            card,
            text=(
                f"Invoice: {self.purchase.invoice_number}  |  Supplier: {sup_name}\n"
                f"Date: {self.purchase.purchase_date:%Y-%m-%d %I:%M %p}  |  Payment: {self.purchase.payment_method}"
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
            columns=("code", "name", "qty", "cost", "sub"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("code", "Code", 90, "w"),
            ("name", "Product", 240, "w"),
            ("qty", "Qty", 65, "center"),
            ("cost", "Unit Cost", 105, "e"),
            ("sub", "Subtotal", 115, "e"),
        ):
            tree.heading(cid, text=title)
            tree.column(cid, width=w, anchor=anc)
        tree.grid(row=0, column=0, sticky="nsew")

        for item in self.purchase.items:
            tree.insert(
                "",
                "end",
                values=(
                    item.product_code,
                    item.product_name,
                    item.quantity,
                    format_pkr(item.unit_cost_paisa, include_currency=False),
                    format_pkr(item.subtotal_paisa, include_currency=False),
                ),
            )

        ctk.CTkLabel(
            card,
            text=(
                f"Total: {format_pkr(self.purchase.total_amount_paisa)}   |   "
                f"Paid: {format_pkr(self.purchase.paid_amount_paisa)}   |   "
                f"Balance: {format_pkr(self.purchase.remaining_balance_paisa)}"
            ),
            font=Theme.font(13, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=2, column=0, padx=14, pady=(4, 8), sticky="e")

        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.grid(row=3, column=0, padx=14, pady=(0, 12), sticky="ew")

        ctk.CTkButton(
            btns,
            text="Save / Print PDF",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._open_pdf,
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

    def _open_pdf(self) -> None:
        pdf_path = self.purchase_service.generate_purchase_invoice_pdf(self.purchase.id)
        ReceiptService.open_pdf_with_os(pdf_path)


class PurchasesView(ctk.CTkFrame):
    """Supplier purchase invoices and purchase returns management screen."""

    def __init__(
        self,
        master,
        purchase_service: PurchaseService,
        supplier_service: SupplierService,
        product_service: ProductService,
        category_service: CategoryService,
        export_service: ExportService,
        on_data_changed=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.purchase_service = purchase_service
        self.supplier_service = supplier_service
        self.product_service = product_service
        self.category_service = category_service
        self.export_service = export_service
        self.on_data_changed = on_data_changed

        self._purchases_by_id: dict[int, Purchase] = {}
        self._sup_filter_map: dict[str, int | None] = {"All Suppliers": None}
        self._sup_var = ctk.StringVar(value="All Suppliers")

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Purchases & Purchase Returns",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        btns = ctk.CTkFrame(top_bar, fg_color="transparent")
        btns.grid(row=0, column=1, sticky="e")

        ctk.CTkButton(
            btns,
            text="Export Purchase PDF",
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=lambda: self._export("pdf"),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns,
            text="+ New Purchase Invoice",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._new_purchase,
        ).pack(side="left")

        tabs = ctk.CTkTabview(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            segmented_button_selected_color=Theme.ACCENT_DARK_PINK,
            segmented_button_selected_hover_color=Theme.ACCENT_HOVER,
            segmented_button_unselected_color=Theme.PRIMARY_SOFT_PINK,
            segmented_button_unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        tabs.grid(row=1, column=0, sticky="nsew")

        pur_tab = tabs.add("Purchase Invoices")
        ret_tab = tabs.add("Purchase Returns")

        # Tab 1: Purchase History
        pur_tab.grid_columnconfigure(0, weight=1)
        pur_tab.grid_rowconfigure(1, weight=1)

        toolbar = ctk.CTkFrame(pur_tab, fg_color=Theme.SURFACE_ALT, corner_radius=10)
        toolbar.grid(row=0, column=0, padx=10, pady=(8, 8), sticky="ew")
        toolbar.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            toolbar,
            height=34,
            corner_radius=10,
            placeholder_text="Search by invoice #, supplier, or notes...",
        )
        self.search_entry.grid(row=0, column=0, padx=(10, 6), pady=8, sticky="ew")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._load_purchases())

        self.sup_menu = ctk.CTkOptionMenu(
            toolbar,
            values=["All Suppliers"],
            variable=self._sup_var,
            width=175,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_purchases(),
        )
        self.sup_menu.grid(row=0, column=1, padx=6, pady=8)

        self.from_entry = ctk.CTkEntry(
            toolbar, width=110, height=34, corner_radius=10, placeholder_text="From YYYY-MM-DD"
        )
        self.from_entry.grid(row=0, column=2, padx=4, pady=8)

        self.to_entry = ctk.CTkEntry(
            toolbar, width=110, height=34, corner_radius=10, placeholder_text="To YYYY-MM-DD"
        )
        self.to_entry.grid(row=0, column=3, padx=4, pady=8)

        ctk.CTkButton(
            toolbar,
            text="Filter",
            width=70,
            height=34,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._load_purchases,
        ).grid(row=0, column=4, padx=(4, 10), pady=8)

        wrap1 = ctk.CTkFrame(pur_tab, fg_color="transparent")
        wrap1.grid(row=1, column=0, padx=10, pady=(0, 8), sticky="nsew")
        wrap1.grid_columnconfigure(0, weight=1)
        wrap1.grid_rowconfigure(0, weight=1)

        self.pur_tree = ttk.Treeview(
            wrap1,
            columns=("inv", "date", "supplier", "items", "total", "paid", "bal", "method"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("inv", "Invoice #", 130, "w"),
            ("date", "Date", 125, "center"),
            ("supplier", "Supplier", 160, "w"),
            ("items", "Items Qty", 75, "center"),
            ("total", "Total (PKR)", 105, "e"),
            ("paid", "Paid (PKR)", 105, "e"),
            ("bal", "Balance (PKR)", 105, "e"),
            ("method", "Method", 80, "center"),
        ):
            self.pur_tree.heading(cid, text=title)
            self.pur_tree.column(cid, width=w, anchor=anc)
        self.pur_tree.grid(row=0, column=0, sticky="nsew")
        self.pur_tree.bind("<Double-1>", lambda _e: self._view_invoice())

        s1 = ttk.Scrollbar(wrap1, orient="vertical", command=self.pur_tree.yview)
        s1.grid(row=0, column=1, sticky="ns")
        self.pur_tree.configure(yscrollcommand=s1.set)

        actions = ctk.CTkFrame(pur_tab, fg_color="transparent")
        actions.grid(row=2, column=0, padx=10, pady=(0, 10), sticky="ew")

        ctk.CTkButton(
            actions,
            text="View / Print Invoice",
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._view_invoice,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions,
            text="Return Items to Supplier",
            height=34,
            corner_radius=10,
            fg_color=Theme.WARNING_BG,
            hover_color="#FFE082",
            text_color=Theme.WARNING_FG,
            font=Theme.font(12, "bold"),
            command=self._return_selected,
        ).pack(side="left")

        # Tab 2: Purchase Returns
        ret_tab.grid_columnconfigure(0, weight=1)
        ret_tab.grid_rowconfigure(0, weight=1)

        wrap2 = ctk.CTkFrame(ret_tab, fg_color="transparent")
        wrap2.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        wrap2.grid_columnconfigure(0, weight=1)
        wrap2.grid_rowconfigure(0, weight=1)

        self.ret_tree = ttk.Treeview(
            wrap2,
            columns=("ret_no", "date", "invoice", "supplier", "amount", "reason"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("ret_no", "Return #", 130, "w"),
            ("date", "Date", 130, "center"),
            ("invoice", "Purchase Invoice", 130, "w"),
            ("supplier", "Supplier", 150, "w"),
            ("amount", "Return Amount", 110, "e"),
            ("reason", "Reason", 220, "w"),
        ):
            self.ret_tree.heading(cid, text=title)
            self.ret_tree.column(cid, width=w, anchor=anc)
        self.ret_tree.grid(row=0, column=0, sticky="nsew")

        s2 = ttk.Scrollbar(wrap2, orient="vertical", command=self.ret_tree.yview)
        s2.grid(row=0, column=1, sticky="ns")
        self.ret_tree.configure(yscrollcommand=s2.set)

    def refresh(self) -> None:
        sups = self.supplier_service.list_suppliers()
        self._sup_filter_map = {"All Suppliers": None}
        for s in sups:
            self._sup_filter_map[s.name] = s.id
        self.sup_menu.configure(values=list(self._sup_filter_map.keys()))
        if self._sup_var.get() not in self._sup_filter_map:
            self._sup_var.set("All Suppliers")
        self._load_purchases()
        self._load_returns()

    def _load_purchases(self) -> None:
        from utils.validators import ValidationError, parse_optional_date

        try:
            s_d = parse_optional_date(self.from_entry.get(), "From Date")
            e_d = parse_optional_date(self.to_entry.get(), "To Date")
        except ValidationError as exc:
            messagebox.showerror("Date Error", str(exc), parent=self)
            return

        for r in self.pur_tree.get_children():
            self.pur_tree.delete(r)
        self._purchases_by_id.clear()

        sup_id = self._sup_filter_map.get(self._sup_var.get())
        purchases = self.purchase_service.list_purchases(
            search_query=self.search_entry.get(),
            supplier_id=sup_id,
            start_date=s_d,
            end_date=e_d,
        )
        for p in purchases:
            self._purchases_by_id[p.id] = p
            self.pur_tree.insert(
                "",
                "end",
                iid=str(p.id),
                values=(
                    p.invoice_number,
                    p.purchase_date.strftime("%Y-%m-%d %I:%M %p"),
                    p.supplier.name if p.supplier else "-",
                    sum(i.quantity for i in p.items),
                    format_pkr(p.total_amount_paisa, include_currency=False),
                    format_pkr(p.paid_amount_paisa, include_currency=False),
                    format_pkr(p.remaining_balance_paisa, include_currency=False),
                    p.payment_method,
                ),
            )

    def _load_returns(self) -> None:
        for r in self.ret_tree.get_children():
            self.ret_tree.delete(r)
        for pr in self.purchase_service.list_purchase_returns():
            self.ret_tree.insert(
                "",
                "end",
                values=(
                    pr.return_number,
                    pr.created_at.strftime("%Y-%m-%d %I:%M %p"),
                    pr.purchase.invoice_number if pr.purchase else "-",
                    pr.supplier.name if pr.supplier else "-",
                    format_pkr(pr.total_return_paisa),
                    pr.reason,
                ),
            )

    def _new_purchase(self) -> None:
        dlg = NewPurchaseDialog(
            self,
            self.purchase_service,
            self.supplier_service,
            self.product_service,
            self.category_service,
        )
        self.wait_window(dlg)
        if dlg.saved_purchase is not None:
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()

    def _get_selected_purchase_id(self) -> int | None:
        sel = self.pur_tree.selection()
        if not sel:
            messagebox.showinfo(
                "Select Purchase", "Please select a purchase invoice first.", parent=self
            )
            return None
        return int(sel[0])

    def _view_invoice(self) -> None:
        pid = self._get_selected_purchase_id()
        if pid is None:
            return
        PurchaseDetailDialog(self, self.purchase_service, pid)

    def _return_selected(self) -> None:
        pid = self._get_selected_purchase_id()
        if pid is None:
            return
        dlg = PurchaseReturnDialog(self, self.purchase_service, pid)
        self.wait_window(dlg)
        if dlg.saved_return is not None:
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()

    def _export(self, fmt: str) -> None:
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Export Purchase Report",
            initialdir=str(self.export_service.output_dir),
            initialfile=f"Purchase_Report_{date.today():%Y%m%d}.pdf",
            defaultextension=".pdf",
        )
        if not dest:
            return
        saved = self.export_service.export_report(
            "Purchase Report",
            fmt,
            start_date=date.today().replace(day=1),
            end_date=date.today(),
            output_path=Path(dest),
        )
        messagebox.showinfo("Export Complete", f"Saved to:\n{saved}", parent=self)
