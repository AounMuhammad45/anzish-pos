"""Upgraded Phase 2 Dashboard view with financial KPIs, multi-period charts, alerts, and recent bills."""

from __future__ import annotations

from tkinter import ttk

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from modules.billing.service import BillingService
from modules.dashboard.service import DashboardMetrics, DashboardService
from modules.receipts.preview_dialog import ReceiptPreviewDialog
from modules.receipts.service import ReceiptService
from modules.reports.service import TrendPoint
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr, paisa_to_pkr


class DashboardView(ctk.CTkFrame):
    """Main dashboard screen summarizing store financials, inventory alerts, and sales."""

    def __init__(
        self,
        master,
        dashboard_service: DashboardService,
        billing_service: BillingService,
        receipt_service: ReceiptService,
        backup_service=None,
        show_profits: bool = True,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.dashboard_service = dashboard_service
        self.billing_service = billing_service
        self.receipt_service = receipt_service
        self.backup_service = backup_service
        self.show_profits = show_profits

        self._chart_mode_var = ctk.StringVar(value="Daily")
        self._last_metrics: DashboardMetrics | None = None
        self._kpi_value_labels: dict[str, ctk.CTkLabel] = {}
        self._sale_id_by_row: dict[str, int] = {}

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Page Title Bar
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Business Dashboard",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        self.backup_status_banner = ctk.CTkLabel(
            top_bar,
            text="",
            font=Theme.font(11, "bold"),
            text_color=Theme.SUCCESS_FG,
        )
        self.backup_status_banner.grid(row=0, column=1, padx=12, sticky="e")

        ctk.CTkButton(
            top_bar,
            text="Refresh Data",
            width=125,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self.refresh,
        ).grid(row=0, column=2, sticky="e")

        # KPI Cards (2 rows x 6 cols)
        kpi_grid = ctk.CTkFrame(self, fg_color="transparent")
        kpi_grid.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for col in range(6):
            kpi_grid.grid_columnconfigure(col, weight=1, uniform="dash_kpi")

        cards_spec = (
            # Row 0: Financials & Bills
            ("today_sales", "Today's Sales", Theme.ACCENT_DARK_PINK, Theme.PRIMARY_SOFT_PINK, 0, 0),
            ("today_gross_profit", "Today's Gross Profit", Theme.SUCCESS_FG, Theme.SUCCESS_BG, 0, 1),
            ("today_expenses", "Today's Expenses", Theme.TEXT_DARK_GRAY, Theme.SECONDARY_WHITE, 0, 2),
            ("today_net_profit", "Today's Net Profit", Theme.ACCENT_DARK_PINK, Theme.SECONDARY_WHITE, 0, 3),
            ("today_bills", "Today's Bills", Theme.TEXT_DARK_GRAY, Theme.SECONDARY_WHITE, 0, 4),
            ("stock_value", "Total Stock Value", Theme.TEXT_DARK_GRAY, Theme.SECONDARY_WHITE, 0, 5),
            # Row 1: Inventory & Customers
            ("total_products", "Total Products", Theme.TEXT_DARK_GRAY, Theme.SECONDARY_WHITE, 1, 0),
            ("low_stock", "Low Stock", Theme.WARNING_FG, Theme.WARNING_BG, 1, 1),
            ("out_of_stock", "Out of Stock", Theme.DANGER_FG, Theme.DANGER_BG, 1, 2),
            ("expiring_soon", "Expiring Soon", Theme.WARNING_FG, Theme.WARNING_BG, 1, 3),
            ("expired_count", "Expired Items", Theme.DANGER_FG, Theme.DANGER_BG, 1, 4),
            ("total_customers", "Total Customers", Theme.ACCENT_HOVER, Theme.PRIMARY_SOFT_PINK, 1, 5),
        )

        for key, title, accent, bg, r, c in cards_spec:
            card = ctk.CTkFrame(
                kpi_grid,
                fg_color=bg,
                corner_radius=12,
                border_width=1,
                border_color=Theme.BORDER_SOFT,
            )
            card.grid(row=r, column=c, padx=4, pady=4, sticky="nsew")

            ctk.CTkLabel(
                card,
                text=title,
                font=Theme.font(10, "bold"),
                text_color=Theme.TEXT_MUTED,
            ).pack(padx=10, pady=(8, 2), anchor="w")

            val_lbl = ctk.CTkLabel(
                card,
                text="0",
                font=Theme.font(15, "bold"),
                text_color=accent,
            )
            val_lbl.pack(padx=10, pady=(0, 8), anchor="w")
            self._kpi_value_labels[key] = val_lbl

        # Bottom Split: Charts (Left) + Alerts & Recent Sales (Right)
        content_grid = ctk.CTkFrame(self, fg_color="transparent")
        content_grid.grid(row=2, column=0, sticky="nsew")
        content_grid.grid_columnconfigure(0, weight=5, uniform="dash_split")
        content_grid.grid_columnconfigure(1, weight=6, uniform="dash_split")
        content_grid.grid_rowconfigure(0, weight=1)

        # Left: Multi-Period Sales Chart Card
        chart_card = ctk.CTkFrame(
            content_grid,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        chart_card.grid(row=0, column=0, padx=(0, 8), sticky="nsew")
        chart_card.grid_columnconfigure(0, weight=1)
        chart_card.grid_rowconfigure(1, weight=1)

        chart_head = ctk.CTkFrame(chart_card, fg_color="transparent")
        chart_head.grid(row=0, column=0, padx=14, pady=(12, 6), sticky="ew")
        chart_head.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            chart_head,
            text="Sales Trend (PKR)",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkSegmentedButton(
            chart_head,
            values=["Daily", "Weekly", "Monthly"],
            variable=self._chart_mode_var,
            selected_color=Theme.ACCENT_DARK_PINK,
            selected_hover_color=Theme.ACCENT_HOVER,
            unselected_color=Theme.PRIMARY_SOFT_PINK,
            unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._render_active_chart(),
        ).grid(row=0, column=1, sticky="e")

        self.chart_body = ctk.CTkFrame(chart_card, fg_color="transparent")
        self.chart_body.grid(row=1, column=0, padx=10, pady=(0, 12), sticky="nsew")
        self.chart_body.grid_columnconfigure(0, weight=1)
        self.chart_body.grid_rowconfigure(0, weight=1)

        # Right: Stacked Alerts Tabs & Recent Sales
        right_col = ctk.CTkFrame(content_grid, fg_color="transparent")
        right_col.grid(row=0, column=1, padx=(8, 0), sticky="nsew")
        right_col.grid_columnconfigure(0, weight=1)
        right_col.grid_rowconfigure(0, weight=1)
        right_col.grid_rowconfigure(1, weight=1)

        # Alerts Tabview
        alerts_tabs = ctk.CTkTabview(
            right_col,
            fg_color=Theme.SECONDARY_WHITE,
            segmented_button_selected_color=Theme.ACCENT_DARK_PINK,
            segmented_button_selected_hover_color=Theme.ACCENT_HOVER,
            segmented_button_unselected_color=Theme.PRIMARY_SOFT_PINK,
            segmented_button_unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
            height=210,
        )
        alerts_tabs.grid(row=0, column=0, pady=(0, 6), sticky="nsew")

        self.low_tree = self._make_alert_tree(
            alerts_tabs.add("Low Stock"), ("code", "name", "qty", "min"), ("Code", "Product", "Stock", "Min")
        )
        self.oos_tree = self._make_alert_tree(
            alerts_tabs.add("Out of Stock"), ("code", "name", "cat", "min"), ("Code", "Product", "Category", "Min")
        )
        self.exp_soon_tree = self._make_alert_tree(
            alerts_tabs.add("Expiring Soon"), ("code", "name", "expiry", "qty"), ("Code", "Product", "Expiry Date", "Stock")
        )
        self.expired_tree = self._make_alert_tree(
            alerts_tabs.add("Expired"), ("code", "name", "expiry", "qty"), ("Code", "Product", "Expired On", "Stock")
        )

        # Recent Sales Table
        tx_card = ctk.CTkFrame(
            right_col,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        tx_card.grid(row=1, column=0, pady=(6, 0), sticky="nsew")
        tx_card.grid_columnconfigure(0, weight=1)
        tx_card.grid_rowconfigure(1, weight=1)

        tx_header = ctk.CTkFrame(tx_card, fg_color="transparent")
        tx_header.grid(row=0, column=0, padx=14, pady=(10, 4), sticky="ew")
        tx_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            tx_header,
            text="Recent Sales",
            font=Theme.font(14, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            tx_header,
            text="Double-click a bill to preview receipt",
            font=Theme.font(11),
            text_color=Theme.TEXT_MUTED,
        ).grid(row=0, column=1, sticky="e")

        tx_wrap = ctk.CTkFrame(tx_card, fg_color="transparent")
        tx_wrap.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="nsew")
        tx_wrap.grid_columnconfigure(0, weight=1)
        tx_wrap.grid_rowconfigure(0, weight=1)

        self.tx_tree = ttk.Treeview(
            tx_wrap,
            columns=("bill", "date", "customer", "method", "total"),
            show="headings",
            style="Anzish.Treeview",
            height=5,
        )
        for cid, title, w, anc in (
            ("bill", "Bill #", 120, "w"),
            ("date", "Date", 120, "w"),
            ("customer", "Customer", 115, "w"),
            ("method", "Payment", 70, "center"),
            ("total", "Total", 95, "e"),
        ):
            self.tx_tree.heading(cid, text=title)
            self.tx_tree.column(cid, width=w, anchor=anc)
        self.tx_tree.grid(row=0, column=0, sticky="nsew")
        self.tx_tree.bind("<Double-1>", self._on_tx_double_click)

        tx_scroll = ttk.Scrollbar(tx_wrap, orient="vertical", command=self.tx_tree.yview)
        tx_scroll.grid(row=0, column=1, sticky="ns")
        self.tx_tree.configure(yscrollcommand=tx_scroll.set)

    def _make_alert_tree(
        self, tab_parent, cols: tuple[str, ...], headings: tuple[str, ...]
    ) -> ttk.Treeview:
        tab_parent.grid_columnconfigure(0, weight=1)
        tab_parent.grid_rowconfigure(0, weight=1)
        tree = ttk.Treeview(
            tab_parent,
            columns=cols,
            show="headings",
            style="Anzish.Treeview",
            height=5,
        )
        widths = (85, 195, 95, 65)
        anchors = ("w", "w", "center", "center")
        for cid, h_text, w, anc in zip(cols, headings, widths, anchors):
            tree.heading(cid, text=h_text)
            tree.column(cid, width=w, anchor=anc)
        tree.grid(row=0, column=0, sticky="nsew")
        scr = ttk.Scrollbar(tab_parent, orient="vertical", command=tree.yview)
        scr.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=scr.set)
        return tree

    def refresh(self) -> None:
        metrics = self.dashboard_service.get_metrics()
        self._last_metrics = metrics

        self._kpi_value_labels["today_sales"].configure(
            text=format_pkr(metrics.todays_sales_paisa)
        )
        if self.show_profits:
            self._kpi_value_labels["today_gross_profit"].configure(
                text=format_pkr(metrics.todays_gross_profit_paisa)
            )
            self._kpi_value_labels["today_net_profit"].configure(
                text=format_pkr(metrics.todays_net_profit_paisa),
                text_color=Theme.SUCCESS_FG
                if metrics.todays_net_profit_paisa >= 0
                else Theme.DANGER_FG,
            )
        else:
            self._kpi_value_labels["today_gross_profit"].configure(text="Admin Only")
            self._kpi_value_labels["today_net_profit"].configure(
                text="Admin Only", text_color=Theme.TEXT_MUTED
            )
        self._kpi_value_labels["today_expenses"].configure(
            text=format_pkr(metrics.todays_expenses_paisa)
        )
        if self.backup_service is not None:
            health = self.backup_service.get_health_status()
            if health.warnings:
                self.backup_status_banner.configure(
                    text=f"Backup Notice: {health.warnings[0]}",
                    text_color=Theme.WARNING_FG,
                )
            else:
                self.backup_status_banner.configure(
                    text=f"Backup: {health.local_status}",
                    text_color=Theme.SUCCESS_FG,
                )
        self._kpi_value_labels["today_bills"].configure(text=str(metrics.todays_bills))
        self._kpi_value_labels["stock_value"].configure(
            text=format_pkr(metrics.total_stock_value_paisa)
        )
        self._kpi_value_labels["total_products"].configure(
            text=str(metrics.total_products)
        )
        self._kpi_value_labels["low_stock"].configure(
            text=str(len(metrics.low_stock_products))
        )
        self._kpi_value_labels["out_of_stock"].configure(
            text=str(len(metrics.out_of_stock_products))
        )
        self._kpi_value_labels["expiring_soon"].configure(
            text=str(len(metrics.expiring_products))
        )
        self._kpi_value_labels["expired_count"].configure(
            text=str(len(metrics.expired_products))
        )
        self._kpi_value_labels["total_customers"].configure(
            text=str(metrics.total_customers)
        )

        # Populate Alert Trees
        for t in (self.low_tree, self.oos_tree, self.exp_soon_tree, self.expired_tree):
            for r in t.get_children():
                t.delete(r)

        for p in metrics.low_stock_products:
            self.low_tree.insert(
                "", "end", values=(p.product_code, p.name, p.quantity, p.min_stock_level)
            )
        for p in metrics.out_of_stock_products:
            self.oos_tree.insert(
                "",
                "end",
                values=(
                    p.product_code,
                    p.name,
                    p.category.name if p.category else "-",
                    p.min_stock_level,
                ),
            )
        for p in metrics.expiring_products:
            self.exp_soon_tree.insert(
                "",
                "end",
                values=(
                    p.product_code,
                    p.name,
                    p.expiry_date.strftime("%Y-%m-%d") if p.expiry_date else "-",
                    p.quantity,
                ),
            )
        for p in metrics.expired_products:
            self.expired_tree.insert(
                "",
                "end",
                values=(
                    p.product_code,
                    p.name,
                    p.expiry_date.strftime("%Y-%m-%d") if p.expiry_date else "-",
                    p.quantity,
                ),
            )

        # Populate Recent Sales Tree
        for r in self.tx_tree.get_children():
            self.tx_tree.delete(r)
        self._sale_id_by_row.clear()
        for sale in metrics.recent_transactions:
            cust_name = sale.customer.name if sale.customer else "Walk-in Customer"
            iid = self.tx_tree.insert(
                "",
                "end",
                values=(
                    sale.bill_number,
                    sale.created_at.strftime("%Y-%m-%d %I:%M %p"),
                    cust_name,
                    sale.payment_method,
                    format_pkr(sale.grand_total_paisa),
                ),
            )
            self._sale_id_by_row[iid] = sale.id

        self._render_active_chart()

    def _render_active_chart(self) -> None:
        if self._last_metrics is None:
            return
        mode = self._chart_mode_var.get()
        if mode == "Weekly":
            series: list[TrendPoint] = self._last_metrics.weekly_trend
        elif mode == "Monthly":
            series = self._last_metrics.monthly_trend
        else:
            series = self._last_metrics.daily_trend

        for child in self.chart_body.winfo_children():
            child.destroy()

        if not series:
            empty_box = ctk.CTkFrame(
                self.chart_body,
                fg_color=Theme.SURFACE_ALT,
                corner_radius=12,
                border_width=1,
                border_color=Theme.BORDER_SOFT,
            )
            empty_box.grid(row=0, column=0, padx=8, pady=8, sticky="nsew")
            empty_box.grid_columnconfigure(0, weight=1)
            empty_box.grid_rowconfigure(0, weight=1)

            inner = ctk.CTkFrame(empty_box, fg_color="transparent")
            inner.grid(row=0, column=0)

            ctk.CTkLabel(
                inner,
                text="No Sales Recorded Yet",
                font=Theme.font(16, "bold"),
                text_color=Theme.ACCENT_DARK_PINK,
            ).pack(pady=(0, 6))

            ctk.CTkLabel(
                inner,
                text=(
                    f"Your live {mode.lower()} sales chart will appear here automatically\n"
                    "once you complete your first bill in POS Billing."
                ),
                font=Theme.font(12),
                text_color=Theme.TEXT_MUTED,
                justify="center",
            ).pack()
            return

        fig = Figure(figsize=(5.2, 3.6), dpi=96, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)
        ax.set_facecolor("#FFFDFE")

        labels = [pt.label for pt in series]
        values = [float(paisa_to_pkr(pt.sales_paisa)) for pt in series]

        bars = ax.bar(labels, values, color="#D81B60", width=0.52, edgecolor="#AD1457")
        ax.set_title(f"{mode} Net Sales (PKR)", fontsize=10, color="#AD1457", fontweight="bold")
        ax.set_ylabel("PKR", color="#2D2A32", fontsize=8.5)
        ax.tick_params(axis="x", labelsize=8, colors="#2D2A32")
        ax.tick_params(axis="y", labelsize=8, colors="#2D2A32")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#F3C6D7")
        ax.spines["bottom"].set_color("#F3C6D7")
        ax.grid(axis="y", linestyle="--", alpha=0.35, color="#F48FB1")

        for bar, val in zip(bars, values):
            if val > 0:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height(),
                    f"{val:,.0f}",
                    ha="center",
                    va="bottom",
                    fontsize=7.5,
                    color="#AD1457",
                    fontweight="bold",
                )

        fig.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=self.chart_body)
        canvas.draw()
        canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")

    def _on_tx_double_click(self, _event) -> None:
        selected = self.tx_tree.selection()
        if not selected:
            return
        sale_id = self._sale_id_by_row.get(selected[0])
        if sale_id is None:
            return
        sale = self.billing_service.get_sale_with_items(sale_id)
        ReceiptPreviewDialog(self, sale, self.receipt_service)
