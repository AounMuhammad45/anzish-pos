"""Stock Adjustment page for recording and auditing manual/damaged/expired/lost stock changes."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from config.settings import STOCK_ADJUSTMENT_TYPES
from database.models import Product
from modules.inventory.adjustment_service import (
    StockAdjustmentError,
    StockAdjustmentService,
)
from modules.products.service import ProductService
from modules.reports.export_service import ExportService
from ui.theme import Theme, configure_treeview_style


class StockAdjustmentsView(ctk.CTkFrame):
    """Screen to record stock adjustments with mandatory reasons and view permanent history."""

    def __init__(
        self,
        master,
        product_service: ProductService,
        adjustment_service: StockAdjustmentService,
        export_service: ExportService,
        on_data_changed=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.product_service = product_service
        self.adjustment_service = adjustment_service
        self.export_service = export_service
        self.on_data_changed = on_data_changed

        self._product_label_map: dict[str, Product] = {}
        self._prod_var = ctk.StringVar(value="")
        self._type_var = ctk.StringVar(value=STOCK_ADJUSTMENT_TYPES[0])
        self._filter_type_var = ctk.StringVar(value="All Types")

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=7)
        self.grid_columnconfigure(1, weight=4)
        self.grid_rowconfigure(1, weight=1)

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Stock Adjustments & Audit History",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            top_bar,
            text="Export Adjustment PDF",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._export_pdf,
        ).grid(row=0, column=1, sticky="e")

        # Left: Adjustment History Table
        hist_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        hist_card.grid(row=1, column=0, padx=(0, 8), sticky="nsew")
        hist_card.grid_columnconfigure(0, weight=1)
        hist_card.grid_rowconfigure(1, weight=1)

        filter_row = ctk.CTkFrame(hist_card, fg_color="transparent")
        filter_row.grid(row=0, column=0, padx=14, pady=(14, 10), sticky="ew")
        filter_row.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            filter_row,
            height=34,
            corner_radius=10,
            placeholder_text="Search adjustment history by product or reason...",
            border_color=Theme.BORDER_SOFT,
        )
        self.search_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._load_history())

        ctk.CTkOptionMenu(
            filter_row,
            values=["All Types", *STOCK_ADJUSTMENT_TYPES],
            variable=self._filter_type_var,
            width=175,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_history(),
        ).grid(row=0, column=1)

        wrap = ctk.CTkFrame(hist_card, fg_color="transparent")
        wrap.grid(row=1, column=0, padx=14, pady=(0, 14), sticky="nsew")
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            wrap,
            columns=("date", "product", "type", "prev", "qty", "new", "reason"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("date", "Date & Time", 130, "center"),
            ("product", "Product", 155, "w"),
            ("type", "Type", 125, "w"),
            ("prev", "Prev", 55, "center"),
            ("qty", "Change", 65, "center"),
            ("new", "New", 55, "center"),
            ("reason", "Reason", 190, "w"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")

        scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)

        # Right: Record Adjustment Form
        form_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        form_card.grid(row=1, column=1, padx=(8, 0), sticky="nsew")
        form_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            form_card,
            text="Record Stock Adjustment",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 10), sticky="w")

        ctk.CTkLabel(form_card, text="Product *", font=Theme.font(12, "bold")).grid(
            row=1, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.product_menu = ctk.CTkOptionMenu(
            form_card,
            values=["No products available"],
            variable=self._prod_var,
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._update_stock_hint(),
        )
        self.product_menu.grid(row=2, column=0, padx=16, pady=(0, 4), sticky="ew")

        self.stock_hint_label = ctk.CTkLabel(
            form_card,
            text="Current Stock: -",
            font=Theme.font(11, "bold"),
            text_color=Theme.TEXT_MUTED,
        )
        self.stock_hint_label.grid(row=3, column=0, padx=16, pady=(0, 10), sticky="w")

        ctk.CTkLabel(form_card, text="Adjustment Type *", font=Theme.font(12, "bold")).grid(
            row=4, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        ctk.CTkOptionMenu(
            form_card,
            values=list(STOCK_ADJUSTMENT_TYPES),
            variable=self._type_var,
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=5, column=0, padx=16, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(
            form_card,
            text="Quantity * (use +/- for Manual Correction, positive otherwise)",
            font=Theme.font(12, "bold"),
            wraplength=320,
            justify="left",
        ).grid(row=6, column=0, padx=16, pady=(2, 2), sticky="w")
        self.qty_entry = ctk.CTkEntry(
            form_card, height=36, corner_radius=10, placeholder_text="e.g., 5"
        )
        self.qty_entry.grid(row=7, column=0, padx=16, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(form_card, text="Reason * (mandatory)", font=Theme.font(12, "bold")).grid(
            row=8, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.reason_box = ctk.CTkTextbox(
            form_card,
            height=85,
            corner_radius=10,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        self.reason_box.grid(row=9, column=0, padx=16, pady=(0, 14), sticky="ew")

        ctk.CTkButton(
            form_card,
            text="Apply & Save Adjustment",
            height=40,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._submit,
        ).grid(row=10, column=0, padx=16, pady=(0, 16), sticky="ew")

    def refresh(self) -> None:
        products = self.product_service.list_products()
        self._product_label_map.clear()
        if not products:
            self.product_menu.configure(values=["No products available"])
            self._prod_var.set("No products available")
            self.stock_hint_label.configure(text="Current Stock: -")
        else:
            labels = []
            for p in products:
                lbl = f"{p.name} ({p.product_code})"
                self._product_label_map[lbl] = p
                labels.append(lbl)
            self.product_menu.configure(values=labels)
            if self._prod_var.get() not in self._product_label_map:
                self._prod_var.set(labels[0])
            self._update_stock_hint()

        self._load_history()

    def _update_stock_hint(self) -> None:
        p = self._product_label_map.get(self._prod_var.get())
        if p is not None:
            self.stock_hint_label.configure(text=f"Current Stock: {p.quantity} unit(s)")

    def _load_history(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        adjs = self.adjustment_service.list_adjustments(
            search_query=self.search_entry.get(),
            adjustment_type=self._filter_type_var.get(),
        )
        for a in adjs:
            sign = f"+{a.adjustment_qty}" if a.adjustment_qty > 0 else str(a.adjustment_qty)
            self.tree.insert(
                "",
                "end",
                values=(
                    a.created_at.strftime("%Y-%m-%d %I:%M %p"),
                    a.product.name if a.product else "-",
                    a.adjustment_type,
                    a.previous_stock,
                    sign,
                    a.new_stock,
                    a.reason,
                ),
            )

    def _submit(self) -> None:
        p = self._product_label_map.get(self._prod_var.get())
        if p is None:
            messagebox.showerror("No Product", "Please add a product first.", parent=self)
            return

        reason = self.reason_box.get("1.0", "end").strip()
        try:
            adj = self.adjustment_service.record_adjustment(
                product_id=p.id,
                adjustment_type=self._type_var.get(),
                quantity=self.qty_entry.get(),
                reason=reason,
            )
        except StockAdjustmentError as exc:
            messagebox.showerror("Adjustment Error", str(exc), parent=self)
            return

        self.qty_entry.delete(0, "end")
        self.reason_box.delete("1.0", "end")
        messagebox.showinfo(
            "Stock Adjusted",
            f"Updated '{p.name}': {adj.previous_stock} -> {adj.new_stock}.",
            parent=self,
        )
        self.refresh()
        if self.on_data_changed:
            self.on_data_changed()

    def _export_pdf(self) -> None:
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Export Stock Adjustment Report",
            initialdir=str(self.export_service.output_dir),
            initialfile=f"Stock_Adjustments_{date.today():%Y%m%d}.pdf",
            defaultextension=".pdf",
        )
        if not dest:
            return
        saved = self.export_service.export_report(
            "Stock Adjustment Report",
            "pdf",
            start_date=date.today().replace(day=1),
            end_date=date.today(),
            output_path=Path(dest),
        )
        messagebox.showinfo("Export Complete", f"Saved to:\n{saved}", parent=self)
