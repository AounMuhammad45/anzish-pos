"""Advanced Inventory Management view with status, expiry filters, updates, and stock history."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from database.models import Product
from modules.categories.service import CategoryService
from modules.inventory.service import InventoryError, InventoryItemView, InventoryService
from modules.reports.export_service import ExportService
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr, format_pkr_compact


class QuickUpdateInventoryDialog(ctk.CTkToplevel):
    """Modal dialog to update quantity, purchase/sale prices, and min stock threshold."""

    def __init__(
        self,
        master,
        inventory_service: InventoryService,
        product: Product,
    ) -> None:
        super().__init__(master)
        self.inventory_service = inventory_service
        self.product = product
        self.updated = False

        self.title(f"Update Inventory - {product.product_code}")
        self.geometry("440x430")
        self.resizable(False, False)
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        self._build_ui()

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
            text=f"{self.product.name} ({self.product.product_code})",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 10), sticky="w")

        fields = (
            ("Current Stock Quantity *", "qty_entry", str(self.product.quantity)),
            (
                "Minimum Stock Threshold *",
                "min_entry",
                str(self.product.min_stock_level),
            ),
            (
                "Purchase Price (PKR)",
                "cost_entry",
                format_pkr_compact(self.product.purchase_price_paisa),
            ),
            (
                "Sale Price (PKR) *",
                "sale_entry",
                format_pkr_compact(self.product.sale_price_paisa),
            ),
            (
                "Adjustment Reason (required if stock changes)",
                "reason_entry",
                "Inventory manual correction",
            ),
        )
        row_idx = 1
        for lbl, attr, val in fields:
            ctk.CTkLabel(card, text=lbl, font=Theme.font(12, "bold")).grid(
                row=row_idx, column=0, padx=16, pady=(2, 2), sticky="w"
            )
            entry = ctk.CTkEntry(card, height=34, corner_radius=10)
            entry.grid(row=row_idx + 1, column=0, padx=16, pady=(0, 8), sticky="ew")
            entry.insert(0, val)
            setattr(self, attr, entry)
            row_idx += 2

        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.grid(row=row_idx, column=0, padx=16, pady=(6, 14), sticky="ew")

        ctk.CTkButton(
            btns,
            text="Cancel",
            height=36,
            width=90,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btns,
            text="Save Update",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._save,
        ).pack(side="right")

    def _save(self) -> None:
        try:
            self.inventory_service.quick_update_inventory(
                self.product.id,
                quantity=self.qty_entry.get(),
                purchase_price=self.cost_entry.get() or "0",
                sale_price=self.sale_entry.get(),
                min_stock_level=self.min_entry.get(),
                reason=self.reason_entry.get(),
            )
        except InventoryError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self)
            return
        self.updated = True
        self.destroy()


class ProductStockHistoryDialog(ctk.CTkToplevel):
    """Displays chronological stock movement history for a single product."""

    def __init__(
        self,
        master,
        inventory_service: InventoryService,
        product: Product,
    ) -> None:
        super().__init__(master)
        self.title(f"Stock History - {product.name} ({product.product_code})")
        self.geometry("760x480")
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

        ctk.CTkLabel(
            card,
            text=f"{product.name}  |  Current Stock: {product.quantity}",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=14, pady=(12, 8), sticky="w")

        wrap = ctk.CTkFrame(card, fg_color="transparent")
        wrap.grid(row=1, column=0, padx=14, pady=(0, 12), sticky="nsew")
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)

        tree = ttk.Treeview(
            wrap,
            columns=("date", "type", "ref", "change", "details"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("date", "Date & Time", 140, "center"),
            ("type", "Movement", 130, "w"),
            ("ref", "Reference", 120, "w"),
            ("change", "Qty Change", 85, "center"),
            ("details", "Details", 240, "w"),
        ):
            tree.heading(cid, text=title)
            tree.column(cid, width=w, anchor=anc)
        tree.grid(row=0, column=0, sticky="nsew")

        scroll = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=scroll.set)

        entries = inventory_service.get_product_stock_history(product.id)
        for entry in entries:
            sign = f"+{entry.qty_change}" if entry.qty_change > 0 else str(entry.qty_change)
            tree.insert(
                "",
                "end",
                values=(
                    entry.timestamp.strftime("%Y-%m-%d %I:%M %p"),
                    entry.movement_type,
                    entry.reference,
                    sign,
                    entry.details,
                ),
            )

        ctk.CTkButton(
            card,
            text="Close",
            width=100,
            height=36,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).grid(row=2, column=0, padx=14, pady=(0, 12), sticky="e")


class InventoryView(ctk.CTkFrame):
    """Advanced inventory management screen with status, expiry filters, and history."""

    def __init__(
        self,
        master,
        inventory_service: InventoryService,
        category_service: CategoryService,
        export_service: ExportService,
        on_data_changed=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.inventory_service = inventory_service
        self.category_service = category_service
        self.export_service = export_service
        self.on_data_changed = on_data_changed

        self._items_by_id: dict[int, InventoryItemView] = {}
        self._cat_map: dict[str, int | None] = {"All Categories": None}
        self._cat_var = ctk.StringVar(value="All Categories")
        self._status_var = ctk.StringVar(value="All")
        self._expiry_var = ctk.StringVar(value="All")
        self._sort_var = ctk.StringVar(value="Name (A-Z)")

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Advanced Inventory & Expiry Tracking",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        exp_row = ctk.CTkFrame(top_bar, fg_color="transparent")
        exp_row.grid(row=0, column=1, sticky="e")

        ctk.CTkButton(
            exp_row,
            text="Export Inventory Excel",
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=lambda: self._export("Inventory Report", "excel"),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            exp_row,
            text="Export Expiry PDF",
            height=34,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=lambda: self._export("Expiry Report", "pdf"),
        ).pack(side="left")

        # Search & Filters Toolbar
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
            placeholder_text="Search by product name, barcode, QR code, or brand...",
            border_color=Theme.BORDER_SOFT,
        )
        self.search_entry.grid(row=0, column=0, padx=(12, 6), pady=10, sticky="ew")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._load_table())

        self.cat_menu = ctk.CTkOptionMenu(
            toolbar,
            values=["All Categories"],
            variable=self._cat_var,
            width=145,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_table(),
        )
        self.cat_menu.grid(row=0, column=1, padx=4, pady=10)

        ctk.CTkOptionMenu(
            toolbar,
            values=["All", "In Stock", "Low Stock", "Out of Stock", "Expiring Soon", "Expired"],
            variable=self._status_var,
            width=130,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_table(),
        ).grid(row=0, column=2, padx=4, pady=10)

        ctk.CTkOptionMenu(
            toolbar,
            values=["All", "Expired", "Within 30 Days", "Within 60 Days", "Within 90 Days", "No Expiry"],
            variable=self._expiry_var,
            width=140,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_table(),
        ).grid(row=0, column=3, padx=4, pady=10)

        ctk.CTkOptionMenu(
            toolbar,
            values=[
                "Name (A-Z)",
                "Stock (Low to High)",
                "Stock (High to Low)",
                "Expiry (Soonest)",
                "Sale Price (High to Low)",
            ],
            variable=self._sort_var,
            width=165,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_table(),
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
            "code",
            "name",
            "category",
            "brand",
            "cost",
            "sale",
            "stock",
            "min_lvl",
            "barcode",
            "qr",
            "expiry",
            "status",
        )
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", style="Anzish.Treeview")
        for cid, title, w, anc in (
            ("code", "Product ID", 85, "w"),
            ("name", "Product Name", 170, "w"),
            ("category", "Category", 105, "w"),
            ("brand", "Brand", 90, "w"),
            ("cost", "Purchase (PKR)", 95, "e"),
            ("sale", "Sale (PKR)", 90, "e"),
            ("stock", "Stock", 60, "center"),
            ("min_lvl", "Min Level", 70, "center"),
            ("barcode", "Barcode", 105, "w"),
            ("qr", "QR Code", 105, "w"),
            ("expiry", "Expiry Date", 88, "center"),
            ("status", "Stock Status", 105, "center"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda _e: self._open_quick_update())

        v_scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        v_scroll.grid(row=0, column=1, sticky="ns")
        h_scroll = ttk.Scrollbar(wrap, orient="horizontal", command=self.tree.xview)
        h_scroll.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.grid(row=1, column=0, padx=14, pady=(4, 14), sticky="ew")

        ctk.CTkButton(
            actions,
            text="Update Stock / Prices / Min Level",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._open_quick_update,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions,
            text="View Stock History",
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._open_history,
        ).pack(side="left", padx=(0, 8))

        self.summary_label = ctk.CTkLabel(
            actions,
            text="",
            font=Theme.font(12, "bold"),
            text_color=Theme.TEXT_MUTED,
        )
        self.summary_label.pack(side="right", padx=6)

    def refresh(self) -> None:
        categories = self.category_service.list_categories()
        self._cat_map = {"All Categories": None}
        for c in categories:
            self._cat_map[c.name] = c.id
        self.cat_menu.configure(values=list(self._cat_map.keys()))
        if self._cat_var.get() not in self._cat_map:
            self._cat_var.set("All Categories")
        self._load_table()

    def _load_table(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        self._items_by_id.clear()

        cat_id = self._cat_map.get(self._cat_var.get())
        items = self.inventory_service.list_inventory(
            search_query=self.search_entry.get(),
            category_id=cat_id,
            status_filter=self._status_var.get(),
            expiry_filter=self._expiry_var.get(),
            sort_by=self._sort_var.get(),
        )
        stock_val_paisa = 0
        for item in items:
            p = item.product
            self._items_by_id[p.id] = item
            stock_val_paisa += p.stock_value_paisa
            self.tree.insert(
                "",
                "end",
                iid=str(p.id),
                values=(
                    p.product_code,
                    p.name,
                    p.category.name if p.category else "-",
                    p.brand or "-",
                    format_pkr(p.purchase_price_paisa, include_currency=False),
                    format_pkr(p.sale_price_paisa, include_currency=False),
                    p.quantity,
                    p.min_stock_level,
                    p.barcode or "-",
                    p.qr_code or "-",
                    p.expiry_date.strftime("%Y-%m-%d") if p.expiry_date else "-",
                    item.stock_status,
                ),
            )
        self.summary_label.configure(
            text=f"{len(items)} item(s)  •  Stock Value: {format_pkr(stock_val_paisa)}"
        )

    def _get_selected(self) -> Product | None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select Product", "Please select a product first.", parent=self)
            return None
        item = self._items_by_id.get(int(sel[0]))
        return item.product if item else None

    def _open_quick_update(self) -> None:
        p = self._get_selected()
        if p is None:
            return
        dlg = QuickUpdateInventoryDialog(self, self.inventory_service, p)
        self.wait_window(dlg)
        if dlg.updated:
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()

    def _open_history(self) -> None:
        p = self._get_selected()
        if p is None:
            return
        ProductStockHistoryDialog(self, self.inventory_service, p)

    def _export(self, report_type: str, fmt: str) -> None:
        ext = ".pdf" if fmt == "pdf" else ".xlsx"
        dest = filedialog.asksaveasfilename(
            parent=self,
            title=f"Export {report_type}",
            initialdir=str(self.export_service.output_dir),
            initialfile=f"{report_type.replace(' ', '_')}_{date.today():%Y%m%d}{ext}",
            defaultextension=ext,
        )
        if not dest:
            return
        saved = self.export_service.export_report(
            report_type, fmt, output_path=Path(dest)
        )
        messagebox.showinfo("Export Complete", f"Saved to:\n{saved}", parent=self)
