"""Product management view with CRUD, search, filtering, and QR/Barcode labels."""

from __future__ import annotations

import os
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from PIL import Image

from database.models import Product
from modules.categories.service import CategoryService, CategorySummary
from modules.products.label_generator import LabelGenerator
from modules.products.service import ProductError, ProductInput, ProductService
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr, format_pkr_compact


class ProductFormDialog(ctk.CTkToplevel):
    """Modal dialog for creating or editing a product."""

    def __init__(
        self,
        master,
        product_service: ProductService,
        categories: list[CategorySummary],
        product: Product | None = None,
    ) -> None:
        super().__init__(master)
        self.product_service = product_service
        self.categories = categories
        self.product = product
        self.saved_product: Product | None = None

        self.title("Edit Product" if product else "Add New Product")
        self.geometry("620x660")
        self.minsize(560, 600)
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        self._cat_name_to_id = {c.name: c.id for c in categories}
        default_cat = (
            product.category.name
            if (product and product.category and product.category.name in self._cat_name_to_id)
            else categories[0].name
        )
        self._category_var = ctk.StringVar(value=default_cat)

        self._build_ui()
        if product is not None:
            self._populate(product)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        card = ctk.CTkScrollableFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        card.grid(row=0, column=0, padx=16, pady=(16, 10), sticky="nsew")
        card.grid_columnconfigure(0, weight=1)
        card.grid_columnconfigure(1, weight=1)

        header_text = (
            f"Edit Product ({self.product.product_code})"
            if self.product
            else "New Product Details"
        )
        ctk.CTkLabel(
            card,
            text=header_text,
            font=Theme.font(17, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, columnspan=2, padx=14, pady=(10, 14), sticky="w")

        # Product Name
        ctk.CTkLabel(card, text="Product Name *", font=Theme.font(12, "bold")).grid(
            row=1, column=0, padx=14, pady=(2, 4), sticky="w"
        )
        self.name_entry = ctk.CTkEntry(
            card, height=36, corner_radius=10, placeholder_text="e.g., Rose Glow Face Wash"
        )
        self.name_entry.grid(row=2, column=0, columnspan=2, padx=14, pady=(0, 10), sticky="ew")

        # Category & Brand
        ctk.CTkLabel(card, text="Category *", font=Theme.font(12, "bold")).grid(
            row=3, column=0, padx=14, pady=(2, 4), sticky="w"
        )
        ctk.CTkLabel(card, text="Brand", font=Theme.font(12, "bold")).grid(
            row=3, column=1, padx=14, pady=(2, 4), sticky="w"
        )

        self.cat_menu = ctk.CTkOptionMenu(
            card,
            values=list(self._cat_name_to_id.keys()),
            variable=self._category_var,
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
        )
        self.cat_menu.grid(row=4, column=0, padx=(14, 7), pady=(0, 10), sticky="ew")

        self.brand_entry = ctk.CTkEntry(
            card, height=36, corner_radius=10, placeholder_text="e.g., Garnier / Rivaj"
        )
        self.brand_entry.grid(row=4, column=1, padx=(7, 14), pady=(0, 10), sticky="ew")

        # Purchase Price & Sale Price
        ctk.CTkLabel(card, text="Purchase Price (PKR)", font=Theme.font(12, "bold")).grid(
            row=5, column=0, padx=14, pady=(2, 4), sticky="w"
        )
        ctk.CTkLabel(card, text="Sale Price (PKR) *", font=Theme.font(12, "bold")).grid(
            row=5, column=1, padx=14, pady=(2, 4), sticky="w"
        )

        self.purchase_entry = ctk.CTkEntry(
            card, height=36, corner_radius=10, placeholder_text="0"
        )
        self.purchase_entry.grid(row=6, column=0, padx=(14, 7), pady=(0, 10), sticky="ew")

        self.sale_entry = ctk.CTkEntry(
            card, height=36, corner_radius=10, placeholder_text="e.g., 450"
        )
        self.sale_entry.grid(row=6, column=1, padx=(7, 14), pady=(0, 10), sticky="ew")

        # Quantity, Min Stock Level & Expiry Date
        ctk.CTkLabel(card, text="Stock Quantity *", font=Theme.font(12, "bold")).grid(
            row=7, column=0, padx=14, pady=(2, 4), sticky="w"
        )
        ctk.CTkLabel(
            card, text="Minimum Stock Alert Level", font=Theme.font(12, "bold")
        ).grid(row=7, column=1, padx=14, pady=(2, 4), sticky="w")

        self.qty_entry = ctk.CTkEntry(
            card, height=36, corner_radius=10, placeholder_text="e.g., 25"
        )
        self.qty_entry.grid(row=8, column=0, padx=(14, 7), pady=(0, 10), sticky="ew")

        self.min_stock_entry = ctk.CTkEntry(
            card, height=36, corner_radius=10, placeholder_text="5"
        )
        self.min_stock_entry.grid(row=8, column=1, padx=(7, 14), pady=(0, 10), sticky="ew")
        self.min_stock_entry.insert(0, "5")

        ctk.CTkLabel(
            card, text="Expiry Date (optional, YYYY-MM-DD)", font=Theme.font(12, "bold")
        ).grid(row=9, column=0, padx=14, pady=(2, 4), sticky="w")
        self.expiry_entry = ctk.CTkEntry(
            card, height=36, corner_radius=10, placeholder_text="YYYY-MM-DD"
        )
        self.expiry_entry.grid(row=10, column=0, columnspan=2, padx=14, pady=(0, 10), sticky="ew")

        # Barcode with Auto-Generate
        ctk.CTkLabel(card, text="Barcode (optional)", font=Theme.font(12, "bold")).grid(
            row=11, column=0, padx=14, pady=(2, 4), sticky="w"
        )
        bc_row = ctk.CTkFrame(card, fg_color="transparent")
        bc_row.grid(row=12, column=0, columnspan=2, padx=14, pady=(0, 10), sticky="ew")
        bc_row.grid_columnconfigure(0, weight=1)

        self.barcode_entry = ctk.CTkEntry(
            bc_row, height=36, corner_radius=10, placeholder_text="Scan or click Auto"
        )
        self.barcode_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")

        ctk.CTkButton(
            bc_row,
            text="Auto Barcode",
            width=120,
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._auto_barcode,
        ).grid(row=0, column=1)

        # QR Code with Auto-Generate
        ctk.CTkLabel(card, text="QR Code (optional)", font=Theme.font(12, "bold")).grid(
            row=13, column=0, padx=14, pady=(2, 4), sticky="w"
        )
        qr_row = ctk.CTkFrame(card, fg_color="transparent")
        qr_row.grid(row=14, column=0, columnspan=2, padx=14, pady=(0, 10), sticky="ew")
        qr_row.grid_columnconfigure(0, weight=1)

        self.qr_entry = ctk.CTkEntry(
            qr_row,
            height=36,
            corner_radius=10,
            placeholder_text="Leave blank to auto-assign product code, or click Auto",
        )
        self.qr_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")

        ctk.CTkButton(
            qr_row,
            text="Auto QR",
            width=120,
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._auto_qr,
        ).grid(row=0, column=1)

        # Description
        ctk.CTkLabel(card, text="Product Description", font=Theme.font(12, "bold")).grid(
            row=15, column=0, padx=14, pady=(2, 4), sticky="w"
        )
        self.desc_box = ctk.CTkTextbox(
            card,
            height=80,
            corner_radius=10,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        self.desc_box.grid(row=16, column=0, columnspan=2, padx=14, pady=(0, 14), sticky="ew")

        # Footer Buttons
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=1, column=0, padx=16, pady=(4, 16), sticky="ew")

        ctk.CTkButton(
            footer,
            text="Cancel",
            height=40,
            width=110,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(13, "bold"),
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            footer,
            text="Update Product" if self.product else "Save Product",
            height=40,
            width=160,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._save,
        ).pack(side="right")

    def _populate(self, p: Product) -> None:
        self.name_entry.insert(0, p.name)
        if p.brand:
            self.brand_entry.insert(0, p.brand)
        self.purchase_entry.insert(0, format_pkr_compact(p.purchase_price_paisa))
        self.sale_entry.insert(0, format_pkr_compact(p.sale_price_paisa))
        self.qty_entry.insert(0, str(p.quantity))
        self.min_stock_entry.delete(0, "end")
        self.min_stock_entry.insert(0, str(p.min_stock_level))
        if p.expiry_date:
            self.expiry_entry.insert(0, p.expiry_date.strftime("%Y-%m-%d"))
        if p.barcode:
            self.barcode_entry.insert(0, p.barcode)
        if p.qr_code:
            self.qr_entry.insert(0, p.qr_code)
        if p.description:
            self.desc_box.insert("1.0", p.description)

    def _auto_barcode(self) -> None:
        code = self.product_service.generate_barcode_value(
            self.product.product_code if self.product else None
        )
        self.barcode_entry.delete(0, "end")
        self.barcode_entry.insert(0, code)

    def _auto_qr(self) -> None:
        code = self.product_service.generate_qr_value(
            self.product.product_code if self.product else None
        )
        self.qr_entry.delete(0, "end")
        self.qr_entry.insert(0, code)

    def _save(self) -> None:
        cat_id = self._cat_name_to_id[self._category_var.get()]
        purchase_raw = self.purchase_entry.get().strip() or "0"
        qty_raw = self.qty_entry.get().strip() or "0"
        min_stock_raw = self.min_stock_entry.get().strip() or "5"
        payload = ProductInput(
            name=self.name_entry.get(),
            category_id=cat_id,
            brand=self.brand_entry.get(),
            purchase_price=purchase_raw,
            sale_price=self.sale_entry.get(),
            quantity=qty_raw,
            min_stock_level=min_stock_raw,
            barcode=self.barcode_entry.get(),
            qr_code=self.qr_entry.get(),
            expiry_date=self.expiry_entry.get(),
            description=self.desc_box.get("1.0", "end").strip(),
        )
        try:
            if self.product is None:
                self.saved_product = self.product_service.create_product(payload)
            else:
                self.saved_product = self.product_service.update_product(
                    self.product.id, payload
                )
        except ProductError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self)
            return

        self.destroy()


class ProductLabelDialog(ctk.CTkToplevel):
    """Generates, previews, and exports/prints product Barcode & QR Code labels."""

    def __init__(self, master, product: Product, label_gen: LabelGenerator) -> None:
        super().__init__(master)
        self.product = product
        self.label_gen = label_gen
        self._label_path: Path | None = None
        self._ctk_img: ctk.CTkImage | None = None

        self.title(f"Barcode & QR Label - {product.product_code}")
        self.geometry("620x440")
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

        ctk.CTkLabel(
            card,
            text=f"{self.product.name} ({self.product.product_code})",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).pack(padx=16, pady=(14, 4))

        ctk.CTkLabel(
            card,
            text=(
                f"Barcode: {self.product.barcode or self.product.product_code}   •   "
                f"QR: {self.product.qr_code or self.product.product_code}   •   "
                f"Price: {format_pkr(self.product.sale_price_paisa)}"
            ),
            font=Theme.font(12),
            text_color=Theme.TEXT_MUTED,
        ).pack(padx=16, pady=(0, 12))

        self._label_path = self.label_gen.generate_product_label_image(self.product)
        pil_img = Image.open(self._label_path)
        self._ctk_img = ctk.CTkImage(
            light_image=pil_img, dark_image=pil_img, size=(520, 240)
        )
        ctk.CTkLabel(card, text="", image=self._ctk_img).pack(pady=6)

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(12, 14))

        ctk.CTkButton(
            btn_row,
            text="Save & Print Label PDF",
            height=38,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._open_label_pdf,
        ).pack(side="left", expand=True, fill="x", padx=(0, 6))

        ctk.CTkButton(
            btn_row,
            text="Save PNG As...",
            height=38,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._save_png_as,
        ).pack(side="left", expand=True, fill="x", padx=6)

        ctk.CTkButton(
            btn_row,
            text="Close",
            height=38,
            width=90,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).pack(side="right", padx=(6, 0))

    def _open_label_pdf(self) -> None:
        pdf_path = self.label_gen.generate_product_label_pdf(self.product)
        if os.name == "nt":
            os.startfile(str(pdf_path))  # type: ignore[attr-defined]
        messagebox.showinfo(
            "Label Ready",
            f"Printable label PDF saved at:\n{pdf_path}",
            parent=self,
        )

    def _save_png_as(self) -> None:
        if self._label_path is None:
            return
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Save Product Label Image",
            initialfile=f"{self.product.product_code}_label.png",
            defaultextension=".png",
            filetypes=[("PNG Image", "*.png")],
        )
        if dest:
            Image.open(self._label_path).save(dest, format="PNG")
            messagebox.showinfo("Saved", f"Label image saved to:\n{dest}", parent=self)


class ProductsView(ctk.CTkFrame):
    """Product catalog and inventory management screen."""

    def __init__(
        self,
        master,
        product_service: ProductService,
        category_service: CategoryService,
        label_generator: LabelGenerator,
        can_manage: bool = True,
        on_data_changed=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.product_service = product_service
        self.category_service = category_service
        self.label_generator = label_generator
        self.can_manage = can_manage
        self.on_data_changed = on_data_changed

        self._products_by_id: dict[int, Product] = {}
        self._category_filter_map: dict[str, int | None] = {"All Categories": None}
        self._filter_var = ctk.StringVar(value="All Categories")

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header Row
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Product Management",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        if self.can_manage:
            ctk.CTkButton(
                top_bar,
                text="+ Add Product",
                height=38,
                width=145,
                corner_radius=10,
                fg_color=Theme.ACCENT_DARK_PINK,
                hover_color=Theme.ACCENT_HOVER,
                font=Theme.font(13, "bold"),
                command=self._add_product,
            ).grid(row=0, column=1, sticky="e")

        # Search & Filter Toolbar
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
            height=36,
            corner_radius=10,
            placeholder_text="Search by product name, brand, code, barcode, or QR code...",
            border_color=Theme.BORDER_SOFT,
        )
        self.search_entry.grid(row=0, column=0, padx=(12, 8), pady=10, sticky="ew")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._load_table())
        self.search_entry.bind("<Return>", lambda _e: self._load_table())

        self.filter_menu = ctk.CTkOptionMenu(
            toolbar,
            values=["All Categories"],
            variable=self._filter_var,
            width=190,
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _val: self._load_table(),
        )
        self.filter_menu.grid(row=0, column=1, padx=8, pady=10)

        ctk.CTkButton(
            toolbar,
            text="Clear Search",
            width=105,
            height=36,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._clear_filters,
        ).grid(row=0, column=2, padx=(4, 12), pady=10)

        # Table Card
        table_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        table_card.grid(row=2, column=0, sticky="nsew")
        table_card.grid_columnconfigure(0, weight=1)
        table_card.grid_rowconfigure(0, weight=1)

        tree_wrap = ctk.CTkFrame(table_card, fg_color="transparent")
        tree_wrap.grid(row=0, column=0, padx=14, pady=(14, 8), sticky="nsew")
        tree_wrap.grid_columnconfigure(0, weight=1)
        tree_wrap.grid_rowconfigure(0, weight=1)

        cols = (
            "code",
            "name",
            "category",
            "brand",
            "purchase",
            "sale",
            "qty",
            "min_stock",
            "barcode",
            "qr",
            "expiry",
            "added",
        )
        self.tree = ttk.Treeview(
            tree_wrap,
            columns=cols,
            show="headings",
            style="Anzish.Treeview",
        )
        headings = {
            "code": ("Code", 90, "w"),
            "name": ("Product Name", 180, "w"),
            "category": ("Category", 110, "w"),
            "brand": ("Brand", 95, "w"),
            "purchase": ("Cost (PKR)", 85, "e"),
            "sale": ("Price (PKR)", 90, "e"),
            "qty": ("Stock", 55, "center"),
            "min_stock": ("Min", 50, "center"),
            "barcode": ("Barcode", 110, "w"),
            "qr": ("QR Code", 110, "w"),
            "expiry": ("Expiry", 88, "center"),
            "added": ("Date Added", 90, "center"),
        }
        for col_id, (text, width, anchor) in headings.items():
            self.tree.heading(col_id, text=text)
            self.tree.column(col_id, width=width, anchor=anchor)

        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda _e: self._edit_selected())

        v_scroll = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        v_scroll.grid(row=0, column=1, sticky="ns")
        h_scroll = ttk.Scrollbar(tree_wrap, orient="horizontal", command=self.tree.xview)
        h_scroll.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        # Bottom Actions
        actions = ctk.CTkFrame(table_card, fg_color="transparent")
        actions.grid(row=1, column=0, padx=14, pady=(4, 14), sticky="ew")

        if self.can_manage:
            ctk.CTkButton(
                actions,
                text="Edit Product",
                height=36,
                corner_radius=10,
                fg_color=Theme.PRIMARY_PINK,
                hover_color=Theme.PRIMARY_PINK_HOVER,
                text_color=Theme.TEXT_DARK_GRAY,
                font=Theme.font(12, "bold"),
                command=self._edit_selected,
            ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions,
            text="QR & Barcode Label",
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._open_label_dialog,
        ).pack(side="left", padx=(0, 8))

        if self.can_manage:
            ctk.CTkButton(
                actions,
                text="Delete Product",
                height=36,
                corner_radius=10,
                fg_color=Theme.DANGER_BG,
                hover_color="#FFCDD2",
                text_color=Theme.DANGER_FG,
                font=Theme.font(12, "bold"),
                command=self._delete_selected,
            ).pack(side="left")

        self.count_label = ctk.CTkLabel(
            actions,
            text="0 products",
            font=Theme.font(12, "bold"),
            text_color=Theme.TEXT_MUTED,
        )
        self.count_label.pack(side="right", padx=6)

    def refresh(self) -> None:
        categories = self.category_service.list_categories()
        self._category_filter_map = {"All Categories": None}
        for c in categories:
            self._category_filter_map[c.name] = c.id

        current = self._filter_var.get()
        names = list(self._category_filter_map.keys())
        self.filter_menu.configure(values=names)
        if current not in self._category_filter_map:
            self._filter_var.set("All Categories")

        self._load_table()

    def _load_table(self) -> None:
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)
        self._products_by_id.clear()

        query = self.search_entry.get().strip()
        cat_id = self._category_filter_map.get(self._filter_var.get())
        products = self.product_service.list_products(
            search_query=query, category_id=cat_id
        )

        for p in products:
            self._products_by_id[p.id] = p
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
                    p.date_added.strftime("%Y-%m-%d"),
                ),
            )
        self.count_label.configure(text=f"{len(products)} product(s)")

    def _clear_filters(self) -> None:
        self.search_entry.delete(0, "end")
        self._filter_var.set("All Categories")
        self._load_table()

    def _get_selected_product(self) -> Product | None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select Product", "Please select a product first.", parent=self)
            return None
        return self._products_by_id.get(int(sel[0]))

    def _add_product(self) -> None:
        categories = self.category_service.list_categories()
        if not categories:
            messagebox.showerror(
                "No Categories", "Please create at least one category first.", parent=self
            )
            return
        dlg = ProductFormDialog(self, self.product_service, categories)
        self.wait_window(dlg)
        if dlg.saved_product is not None:
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()

    def _edit_selected(self) -> None:
        if not self.can_manage:
            return
        product = self._get_selected_product()
        if product is None:
            return
        categories = self.category_service.list_categories()
        fresh_product = self.product_service.get_product(product.id)
        dlg = ProductFormDialog(self, self.product_service, categories, product=fresh_product)
        self.wait_window(dlg)
        if dlg.saved_product is not None:
            self.refresh()
            if self.on_data_changed:
                self.on_data_changed()

    def _delete_selected(self) -> None:
        product = self._get_selected_product()
        if product is None:
            return
        confirmed = messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to delete '{product.name}' ({product.product_code})?",
            parent=self,
        )
        if not confirmed:
            return
        try:
            self.product_service.delete_product(product.id)
        except ProductError as exc:
            messagebox.showerror("Cannot Delete Product", str(exc), parent=self)
            return

        self.refresh()
        if self.on_data_changed:
            self.on_data_changed()

    def _open_label_dialog(self) -> None:
        product = self._get_selected_product()
        if product is None:
            return
        ProductLabelDialog(self, product, self.label_generator)
