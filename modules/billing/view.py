"""POS Billing & Barcode/QR Scanning screen."""

from __future__ import annotations

from datetime import date
from tkinter import messagebox, ttk
import uuid

import customtkinter as ctk

from config.settings import PAYMENT_METHODS
from database.models import Product
from modules.billing.service import BillingCart, BillingError, BillingService
from modules.categories.service import CategoryService
from modules.customers.service import CustomerService
from modules.customers.view import CustomerFormDialog
from modules.products.service import ProductService
from modules.receipts.preview_dialog import ReceiptPreviewDialog
from modules.receipts.service import ReceiptService
from modules.scanner.scanner_service import ScannerError, ScannerService
from modules.settings.service import SettingsService
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr, format_pkr_compact


class BillingView(ctk.CTkFrame):
    """Two-pane POS Billing screen with USB scanner support, cart, customer, and bill summary."""

    def __init__(
        self,
        master,
        product_service: ProductService,
        category_service: CategoryService,
        scanner_service: ScannerService,
        billing_service: BillingService,
        receipt_service: ReceiptService,
        customer_service: CustomerService | None = None,
        settings_service: SettingsService | None = None,
        current_user_id: int | None = None,
        on_sale_completed=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.product_service = product_service
        self.category_service = category_service
        self.scanner_service = scanner_service
        self.billing_service = billing_service
        self.receipt_service = receipt_service
        self.customer_service = customer_service
        self.settings_service = settings_service
        self.current_user_id = current_user_id
        self.on_sale_completed = on_sale_completed

        self.cart = BillingCart()
        self._checkout_token = uuid.uuid4().hex
        self._products_by_id: dict[int, Product] = {}
        self._category_filter_map: dict[str, int | None] = {"All Categories": None}
        self._customer_map: dict[str, tuple[int, bool]] = {}
        self._cat_var = ctk.StringVar(value="All Categories")
        self._customer_var = ctk.StringVar(value="Walk-in Customer")
        self._payment_var = ctk.StringVar(value="Cash")

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=5, uniform="pos")
        self.grid_columnconfigure(1, weight=6, uniform="pos")
        self.grid_rowconfigure(1, weight=1)

        # Top Title + Scanner Strip
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        top_bar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="POS Billing Counter",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, padx=(0, 18), sticky="w")

        # Dedicated USB Barcode/QR Scan Input Bar
        scan_card = ctk.CTkFrame(
            top_bar,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1.5,
            border_color=Theme.ACCENT_DARK_PINK,
        )
        scan_card.grid(row=0, column=1, sticky="ew")
        scan_card.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            scan_card,
            text="SCAN BARCODE / QR:",
            font=Theme.font(12, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=(12, 8), pady=8)

        self.scan_entry = ctk.CTkEntry(
            scan_card,
            height=34,
            corner_radius=8,
            placeholder_text="Focus here for USB scanner or type code & press Enter...",
            border_color=Theme.BORDER_SOFT,
        )
        self.scan_entry.grid(row=0, column=1, padx=(0, 8), pady=8, sticky="ew")
        self.scan_entry.bind("<Return>", self._handle_scan_submit)

        ctk.CTkButton(
            scan_card,
            text="Add Scanned",
            width=110,
            height=34,
            corner_radius=8,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=lambda: self._handle_scan_submit(None),
        ).grid(row=0, column=2, padx=(0, 10), pady=8)

        self.scan_status_label = ctk.CTkLabel(
            top_bar,
            text="Scanner ready (USB keyboard-wedge mode)",
            font=Theme.font(11, "bold"),
            text_color=Theme.TEXT_MUTED,
        )
        self.scan_status_label.grid(row=1, column=1, padx=4, pady=(4, 0), sticky="w")

        # ================= LEFT SECTION: Product Search & List =================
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

        ctk.CTkLabel(
            left_card,
            text="Product Catalog",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=14, pady=(12, 6), sticky="w")

        # Search + Category Filter
        filter_row = ctk.CTkFrame(left_card, fg_color="transparent")
        filter_row.grid(row=1, column=0, padx=14, pady=(0, 8), sticky="ew")
        filter_row.grid_columnconfigure(0, weight=1)

        self.search_entry = ctk.CTkEntry(
            filter_row,
            height=36,
            corner_radius=10,
            placeholder_text="Manual search by name, brand, code...",
            border_color=Theme.BORDER_SOFT,
        )
        self.search_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._load_products())

        self.cat_menu = ctk.CTkOptionMenu(
            filter_row,
            values=["All Categories"],
            variable=self._cat_var,
            width=155,
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._load_products(),
        )
        self.cat_menu.grid(row=0, column=1)

        # Product Table
        tree_wrap = ctk.CTkFrame(left_card, fg_color="transparent")
        tree_wrap.grid(row=2, column=0, padx=14, pady=(0, 10), sticky="nsew")
        tree_wrap.grid_columnconfigure(0, weight=1)
        tree_wrap.grid_rowconfigure(0, weight=1)

        self.product_tree = ttk.Treeview(
            tree_wrap,
            columns=("name", "category", "price", "stock"),
            show="headings",
            style="Anzish.Treeview",
        )
        self.product_tree.heading("name", text="Product Name")
        self.product_tree.heading("category", text="Category")
        self.product_tree.heading("price", text="Price (PKR)")
        self.product_tree.heading("stock", text="Stock")
        self.product_tree.column("name", width=185, anchor="w")
        self.product_tree.column("category", width=105, anchor="w")
        self.product_tree.column("price", width=90, anchor="e")
        self.product_tree.column("stock", width=65, anchor="center")
        self.product_tree.grid(row=0, column=0, sticky="nsew")
        self.product_tree.bind("<Double-1>", lambda _e: self._add_selected_product())

        p_scroll = ttk.Scrollbar(
            tree_wrap, orient="vertical", command=self.product_tree.yview
        )
        p_scroll.grid(row=0, column=1, sticky="ns")
        self.product_tree.configure(yscrollcommand=p_scroll.set)

        add_bar = ctk.CTkFrame(left_card, fg_color="transparent")
        add_bar.grid(row=3, column=0, padx=14, pady=(0, 14), sticky="ew")
        add_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            add_bar,
            text="Tip: Double-click a product or click Add to Cart",
            font=Theme.font(11),
            text_color=Theme.TEXT_MUTED,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            add_bar,
            text="+ Add to Cart",
            height=38,
            width=140,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._add_selected_product,
        ).grid(row=0, column=1, sticky="e")

        # ================= RIGHT SECTION: Cart & Bill Summary =================
        right_col = ctk.CTkFrame(self, fg_color="transparent")
        right_col.grid(row=1, column=1, padx=(8, 0), sticky="nsew")
        right_col.grid_columnconfigure(0, weight=1)
        right_col.grid_rowconfigure(0, weight=1)

        # Cart Card
        cart_card = ctk.CTkFrame(
            right_col,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        cart_card.grid(row=0, column=0, pady=(0, 8), sticky="nsew")
        cart_card.grid_columnconfigure(0, weight=1)
        cart_card.grid_rowconfigure(1, weight=1)

        cart_head = ctk.CTkFrame(cart_card, fg_color="transparent")
        cart_head.grid(row=0, column=0, padx=14, pady=(12, 6), sticky="ew")
        cart_head.grid_columnconfigure(0, weight=1)

        self.cart_title_label = ctk.CTkLabel(
            cart_head,
            text="Shopping Cart (0 items)",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        )
        self.cart_title_label.grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            cart_head,
            text="Clear Cart",
            width=90,
            height=30,
            corner_radius=8,
            fg_color=Theme.DANGER_BG,
            hover_color="#FFCDD2",
            text_color=Theme.DANGER_FG,
            font=Theme.font(11, "bold"),
            command=self._clear_cart,
        ).grid(row=0, column=1, sticky="e")

        self.cart_scroll = ctk.CTkScrollableFrame(
            cart_card,
            fg_color=Theme.SURFACE_ALT,
            corner_radius=10,
        )
        self.cart_scroll.grid(row=1, column=0, padx=14, pady=(0, 12), sticky="nsew")
        self.cart_scroll.grid_columnconfigure(0, weight=1)

        # Bill Summary Card
        summary_card = ctk.CTkFrame(
            right_col,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        summary_card.grid(row=1, column=0, pady=(4, 0), sticky="ew")
        summary_card.grid_columnconfigure(1, weight=1)
        summary_card.grid_columnconfigure(3, weight=1)

        # Row 0: Customer Selector
        ctk.CTkLabel(summary_card, text="Customer:", font=Theme.font(13, "bold")).grid(
            row=0, column=0, padx=(14, 6), pady=(12, 4), sticky="w"
        )
        cust_box = ctk.CTkFrame(summary_card, fg_color="transparent")
        cust_box.grid(row=0, column=1, columnspan=3, padx=(6, 14), pady=(12, 4), sticky="ew")
        cust_box.grid_columnconfigure(0, weight=1)

        self.customer_menu = ctk.CTkOptionMenu(
            cust_box,
            values=["Walk-in Customer"],
            variable=self._customer_var,
            height=32,
            corner_radius=8,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
        )
        self.customer_menu.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkButton(
            cust_box,
            text="+ Customer",
            width=95,
            height=32,
            corner_radius=8,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(11, "bold"),
            command=self._quick_add_customer,
        ).grid(row=0, column=1)

        # Row 1: Subtotal & Discount
        ctk.CTkLabel(summary_card, text="Subtotal:", font=Theme.font(13, "bold")).grid(
            row=1, column=0, padx=(14, 6), pady=6, sticky="w"
        )
        self.subtotal_label = ctk.CTkLabel(
            summary_card,
            text="PKR 0.00",
            font=Theme.font(14, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        )
        self.subtotal_label.grid(row=1, column=1, padx=6, pady=6, sticky="w")

        ctk.CTkLabel(
            summary_card, text="Discount (PKR):", font=Theme.font(13, "bold")
        ).grid(row=1, column=2, padx=(10, 6), pady=6, sticky="w")

        self.discount_entry = ctk.CTkEntry(
            summary_card,
            height=34,
            corner_radius=8,
            placeholder_text="0",
            border_color=Theme.BORDER_SOFT,
        )
        self.discount_entry.grid(row=1, column=3, padx=(0, 14), pady=6, sticky="ew")
        self.discount_entry.insert(0, "0")
        self.discount_entry.bind("<KeyRelease>", lambda _e: self._update_totals_display())

        # Row 2: Payment Method & Amount Received
        ctk.CTkLabel(summary_card, text="Payment:", font=Theme.font(13, "bold")).grid(
            row=2, column=0, padx=(14, 6), pady=6, sticky="w"
        )
        self.payment_seg = ctk.CTkSegmentedButton(
            summary_card,
            values=list(PAYMENT_METHODS),
            variable=self._payment_var,
            selected_color=Theme.ACCENT_DARK_PINK,
            selected_hover_color=Theme.ACCENT_HOVER,
            unselected_color=Theme.PRIMARY_SOFT_PINK,
            unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            command=self._on_payment_method_change,
        )
        self.payment_seg.grid(row=2, column=1, padx=6, pady=6, sticky="ew")

        ctk.CTkLabel(
            summary_card, text="Received (PKR):", font=Theme.font(13, "bold")
        ).grid(row=2, column=2, padx=(10, 6), pady=6, sticky="w")

        self.received_entry = ctk.CTkEntry(
            summary_card,
            height=34,
            corner_radius=8,
            placeholder_text="0",
            border_color=Theme.BORDER_SOFT,
        )
        self.received_entry.grid(row=2, column=3, padx=(0, 14), pady=6, sticky="ew")
        self.received_entry.bind("<KeyRelease>", lambda _e: self._update_totals_display())

        # Row 3: Grand Total & Change Return
        total_banner = ctk.CTkFrame(
            summary_card,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            corner_radius=10,
        )
        total_banner.grid(
            row=3, column=0, columnspan=4, padx=14, pady=(8, 10), sticky="ew"
        )
        total_banner.grid_columnconfigure(1, weight=1)
        total_banner.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(
            total_banner,
            text="GRAND TOTAL:",
            font=Theme.font(14, "bold"),
            text_color=Theme.ACCENT_HOVER,
        ).grid(row=0, column=0, padx=(12, 6), pady=10, sticky="w")

        self.grand_total_label = ctk.CTkLabel(
            total_banner,
            text="PKR 0.00",
            font=Theme.font(18, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        )
        self.grand_total_label.grid(row=0, column=1, padx=6, pady=10, sticky="w")

        ctk.CTkLabel(
            total_banner,
            text="Change Return:",
            font=Theme.font(13, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=2, padx=(12, 6), pady=10, sticky="w")

        self.change_label = ctk.CTkLabel(
            total_banner,
            text="PKR 0.00",
            font=Theme.font(15, "bold"),
            text_color=Theme.SUCCESS_FG,
        )
        self.change_label.grid(row=0, column=3, padx=(0, 12), pady=10, sticky="e")

        # Row 4: Checkout Action Button
        ctk.CTkButton(
            summary_card,
            text="Complete Bill & Generate Receipt",
            height=44,
            corner_radius=12,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(15, "bold"),
            command=self._checkout,
        ).grid(row=4, column=0, columnspan=4, padx=14, pady=(0, 14), sticky="ew")

    def focus_scanner(self) -> None:
        """Place keyboard focus inside the dedicated scan input box."""
        self.scan_entry.focus_set()

    def refresh(self) -> None:
        categories = self.category_service.list_categories()
        self._category_filter_map = {"All Categories": None}
        for c in categories:
            self._category_filter_map[c.name] = c.id

        names = list(self._category_filter_map.keys())
        self.cat_menu.configure(values=names)
        if self._cat_var.get() not in self._category_filter_map:
            self._cat_var.set("All Categories")

        self._load_customers()
        self._load_products()
        self._render_cart()

    def _load_customers(self) -> None:
        self._customer_map.clear()
        if self.customer_service is None:
            self.customer_menu.configure(values=["Walk-in Customer"])
            self._customer_var.set("Walk-in Customer")
            return
        customers = self.customer_service.list_customers()
        labels = []
        default_lbl = "Walk-in Customer"
        for c in customers:
            lbl = (
                c.name
                if c.is_walk_in
                else f"{c.name} ({c.phone or c.customer_code})"
            )
            self._customer_map[lbl] = (c.id, c.is_walk_in)
            labels.append(lbl)
            if c.is_walk_in:
                default_lbl = lbl
        if labels:
            self.customer_menu.configure(values=labels)
            if self._customer_var.get() not in self._customer_map:
                self._customer_var.set(default_lbl)

    def _quick_add_customer(self) -> None:
        if self.customer_service is None:
            return
        dlg = CustomerFormDialog(self, self.customer_service)
        self.wait_window(dlg)
        if dlg.saved_customer is not None:
            self._load_customers()
            c = dlg.saved_customer
            lbl = f"{c.name} ({c.phone or c.customer_code})"
            if lbl in self._customer_map:
                self._customer_var.set(lbl)

    def _check_expiry_policy(self, product: Product) -> bool:
        """Check expired product policy ('warn' or 'block'). Returns True if allowed."""
        if product.expiry_date is None or product.expiry_date >= date.today():
            return True
        policy = (
            self.settings_service.get_expired_product_policy()
            if self.settings_service
            else "warn"
        )
        if policy == "block":
            messagebox.showerror(
                "Expired Product Blocked",
                f"'{product.name}' expired on {product.expiry_date:%Y-%m-%d} and cannot be sold "
                "under current store policy (see Settings).",
                parent=self,
            )
            return False
        return messagebox.askyesno(
            "Expired Product Warning",
            f"Warning: '{product.name}' expired on {product.expiry_date:%Y-%m-%d}.\n\n"
            "Do you still want to add it to the billing cart?",
            parent=self,
        )

    def _load_products(self) -> None:
        for row_id in self.product_tree.get_children():
            self.product_tree.delete(row_id)
        self._products_by_id.clear()

        query = self.search_entry.get().strip()
        cat_id = self._category_filter_map.get(self._cat_var.get())
        products = self.product_service.list_products(
            search_query=query, category_id=cat_id
        )
        for p in products:
            self._products_by_id[p.id] = p
            self.product_tree.insert(
                "",
                "end",
                iid=str(p.id),
                values=(
                    p.name,
                    p.category.name if p.category else "-",
                    format_pkr(p.sale_price_paisa, include_currency=False),
                    p.quantity,
                ),
            )

    def _handle_scan_submit(self, _event) -> None:
        raw_code = self.scan_entry.get()
        self.scan_entry.delete(0, "end")
        self.scan_entry.focus_set()

        if not raw_code.strip():
            return

        try:
            # First find product to know current cart qty for accurate stock check
            candidate = self.product_service.find_by_scan_code(raw_code.strip())
            current_qty = self.cart.get_quantity(candidate.id) if candidate else 0
            product = self.scanner_service.lookup_scanned_product(
                raw_code, current_cart_qty=current_qty
            )
            if not self._check_expiry_policy(product):
                return
            self.cart.add_product(product, qty=1)
        except (ScannerError, BillingError) as exc:
            self.scan_status_label.configure(
                text=f"Scan Error: {exc}", text_color=Theme.DANGER_FG
            )
            messagebox.showerror("Scan Error", str(exc), parent=self)
            return

        self.scan_status_label.configure(
            text=f"Added: {product.name} (Cart Qty: {self.cart.get_quantity(product.id)})",
            text_color=Theme.SUCCESS_FG,
        )
        self._render_cart()

    def _add_selected_product(self) -> None:
        sel = self.product_tree.selection()
        if not sel:
            messagebox.showinfo("Select Product", "Please select a product from the list.", parent=self)
            return
        product = self._products_by_id.get(int(sel[0]))
        if product is None:
            return
        try:
            fresh = self.product_service.get_product(product.id)
            if not self._check_expiry_policy(fresh):
                return
            self.cart.add_product(fresh, qty=1)
        except Exception as exc:
            messagebox.showerror("Stock Error", str(exc), parent=self)
            return
        self._render_cart()

    def _render_cart(self) -> None:
        for child in self.cart_scroll.winfo_children():
            child.destroy()

        items = self.cart.items
        self.cart_title_label.configure(
            text=f"Shopping Cart ({self.cart.total_units} unit(s))"
        )

        if not items:
            ctk.CTkLabel(
                self.cart_scroll,
                text="Cart is empty.\nScan a barcode/QR code or select a product on the left.",
                font=Theme.font(12),
                text_color=Theme.TEXT_MUTED,
                justify="center",
            ).pack(pady=40)
            self._update_totals_display()
            return

        for idx, item in enumerate(items):
            row = ctk.CTkFrame(
                self.cart_scroll,
                fg_color=Theme.SECONDARY_WHITE,
                corner_radius=10,
                border_width=1,
                border_color=Theme.BORDER_SOFT,
            )
            row.grid(row=idx, column=0, padx=4, pady=4, sticky="ew")
            row.grid_columnconfigure(0, weight=1)

            info = ctk.CTkFrame(row, fg_color="transparent")
            info.grid(row=0, column=0, padx=10, pady=8, sticky="w")

            ctk.CTkLabel(
                info,
                text=item.product_name,
                font=Theme.font(13, "bold"),
                text_color=Theme.TEXT_DARK_GRAY,
            ).pack(anchor="w")

            ctk.CTkLabel(
                info,
                text=(
                    f"{format_pkr(item.unit_price_paisa)} each   •   "
                    f"Stock: {item.available_stock}"
                ),
                font=Theme.font(11),
                text_color=Theme.TEXT_MUTED,
            ).pack(anchor="w")

            # Quantity Controls
            qty_box = ctk.CTkFrame(row, fg_color="transparent")
            qty_box.grid(row=0, column=1, padx=8, pady=8)

            ctk.CTkButton(
                qty_box,
                text="-",
                width=28,
                height=28,
                corner_radius=8,
                fg_color=Theme.PRIMARY_SOFT_PINK,
                hover_color=Theme.PRIMARY_PINK,
                text_color=Theme.ACCENT_HOVER,
                font=Theme.font(13, "bold"),
                command=lambda pid=item.product_id: self._change_qty(pid, -1),
            ).pack(side="left")

            ctk.CTkLabel(
                qty_box,
                text=str(item.quantity),
                width=34,
                font=Theme.font(13, "bold"),
                text_color=Theme.TEXT_DARK_GRAY,
            ).pack(side="left", padx=4)

            ctk.CTkButton(
                qty_box,
                text="+",
                width=28,
                height=28,
                corner_radius=8,
                fg_color=Theme.PRIMARY_SOFT_PINK,
                hover_color=Theme.PRIMARY_PINK,
                text_color=Theme.ACCENT_HOVER,
                font=Theme.font(13, "bold"),
                command=lambda pid=item.product_id: self._change_qty(pid, +1),
            ).pack(side="left")

            # Line Subtotal
            ctk.CTkLabel(
                row,
                text=format_pkr(item.line_total_paisa),
                width=105,
                anchor="e",
                font=Theme.font(13, "bold"),
                text_color=Theme.ACCENT_DARK_PINK,
            ).grid(row=0, column=2, padx=(4, 8), pady=8)

            # Remove button
            ctk.CTkButton(
                row,
                text="✕",
                width=28,
                height=28,
                corner_radius=8,
                fg_color=Theme.DANGER_BG,
                hover_color="#FFCDD2",
                text_color=Theme.DANGER_FG,
                font=Theme.font(12, "bold"),
                command=lambda pid=item.product_id: self._remove_item(pid),
            ).grid(row=0, column=3, padx=(0, 10), pady=8)

        self._update_totals_display()

    def _change_qty(self, product_id: int, delta: int) -> None:
        try:
            if delta > 0:
                self.cart.increment(product_id)
            else:
                self.cart.decrement(product_id)
        except BillingError as exc:
            messagebox.showerror("Stock Limit", str(exc), parent=self)
            return
        self._render_cart()

    def _remove_item(self, product_id: int) -> None:
        self.cart.remove_item(product_id)
        self._render_cart()

    def _clear_cart(self) -> None:
        if self.cart.is_empty:
            return
        if messagebox.askyesno("Clear Cart", "Remove all items from the current cart?", parent=self):
            self.cart.clear()
            self.discount_entry.delete(0, "end")
            self.discount_entry.insert(0, "0")
            self.received_entry.delete(0, "end")
            self._render_cart()

    def _on_payment_method_change(self, method: str) -> None:
        if method in ("Card", "Other") and not self.cart.is_empty:
            try:
                disc = self.discount_entry.get().strip() or "0"
                summary = self.cart.calculate_summary(
                    discount=disc, amount_received=0, require_sufficient_payment=False
                )
                self.received_entry.delete(0, "end")
                self.received_entry.insert(0, format_pkr_compact(summary.grand_total_paisa))
            except BillingError:
                pass
        self._update_totals_display()

    def _update_totals_display(self) -> None:
        self.subtotal_label.configure(text=format_pkr(self.cart.subtotal_paisa))
        disc_raw = self.discount_entry.get().strip() or "0"
        rec_raw = self.received_entry.get().strip() or "0"
        try:
            summary = self.cart.calculate_summary(
                discount=disc_raw,
                amount_received=rec_raw,
                require_sufficient_payment=False,
            )
            self.grand_total_label.configure(
                text=format_pkr(summary.grand_total_paisa)
            )
            self.change_label.configure(
                text=format_pkr(summary.change_return_paisa),
                text_color=Theme.SUCCESS_FG
                if summary.amount_received_paisa >= summary.grand_total_paisa
                else Theme.TEXT_MUTED,
            )
        except BillingError:
            self.grand_total_label.configure(text="Invalid Input")
            self.change_label.configure(text="PKR 0.00", text_color=Theme.DANGER_FG)

    def _checkout(self) -> None:
        if self.cart.is_empty:
            messagebox.showwarning("Empty Cart", "Add products to the cart before billing.", parent=self)
            return

        discount_raw = self.discount_entry.get().strip() or "0"
        received_raw = self.received_entry.get().strip()
        method = self._payment_var.get()

        cust_info = self._customer_map.get(self._customer_var.get())
        cust_id = cust_info[0] if cust_info else None
        is_walk_in = cust_info[1] if cust_info else True
        allow_credit = bool(
            self.settings_service
            and self.settings_service.get_bool("allow_customer_credit", False)
            and not is_walk_in
        )

        try:
            sale = self.billing_service.complete_sale(
                cart=self.cart,
                payment_method=method,
                discount=discount_raw,
                amount_received=received_raw if received_raw else None,
                user_id=self.current_user_id,
                customer_id=cust_id,
                allow_partial_payment=allow_credit,
                submission_token=self._checkout_token,
            )
        except BillingError as exc:
            messagebox.showerror("Billing Error", str(exc), parent=self)
            return
        except Exception as exc:
            messagebox.showerror(
                "Transaction Failed",
                f"Bill was rolled back due to an unexpected error:\n{exc}",
                parent=self,
            )
            return

        # Reset payment inputs & issue fresh submission token after successful transaction
        self._checkout_token = uuid.uuid4().hex
        self.discount_entry.delete(0, "end")
        self.discount_entry.insert(0, "0")
        self.received_entry.delete(0, "end")
        self.scan_status_label.configure(
            text=f"Completed Bill {sale.bill_number} ({format_pkr(sale.grand_total_paisa)})",
            text_color=Theme.SUCCESS_FG,
        )

        self.refresh()
        if self.on_sale_completed:
            self.on_sale_completed()

        ReceiptPreviewDialog(self, sale, self.receipt_service)
