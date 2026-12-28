"""Financial Reports, Matplotlib Analytics Charts, and PDF/Excel Export Center."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from modules.reports.export_service import ExportError, ExportService, REPORT_TYPES
from modules.reports.service import PeriodReport, ReportsError, ReportsService
from ui.theme import Theme, configure_treeview_style
from utils.money import format_pkr, paisa_to_pkr
from utils.validators import ValidationError, parse_optional_date


class ReportsView(ctk.CTkFrame):
    """Comprehensive Daily, Weekly, Monthly, Custom Range, Analytics, and Export screen."""

    CHART_TYPES: tuple[str, ...] = (
        "Daily Sales Trend",
        "Weekly Sales Trend",
        "Monthly Sales Trend",
        "Best-Selling Products",
        "Best-Selling Categories",
        "Expense Distribution",
    )

    def __init__(
        self,
        master,
        reports_service: ReportsService,
        export_service: ExportService,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.reports_service = reports_service
        self.export_service = export_service

        self._period_var = ctk.StringVar(value="Monthly")
        self._chart_var = ctk.StringVar(value="Daily Sales Trend")
        self._export_type_var = ctk.StringVar(value=REPORT_TYPES[0])
        self._current_report: PeriodReport | None = None
        self._kpi_labels: dict[str, ctk.CTkLabel] = {}

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Business Reports & Analytics",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        # Period & Date Controls Bar
        ctrl = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        ctrl.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        ctrl.grid_columnconfigure(5, weight=1)

        ctk.CTkSegmentedButton(
            ctrl,
            values=["Daily", "Weekly", "Monthly", "Custom"],
            variable=self._period_var,
            selected_color=Theme.ACCENT_DARK_PINK,
            selected_hover_color=Theme.ACCENT_HOVER,
            unselected_color=Theme.PRIMARY_SOFT_PINK,
            unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._on_period_preset(),
        ).grid(row=0, column=0, padx=12, pady=10)

        ctk.CTkLabel(ctrl, text="From:", font=Theme.font(12, "bold")).grid(
            row=0, column=1, padx=(8, 4), pady=10
        )
        self.start_entry = ctk.CTkEntry(ctrl, width=105, height=34, corner_radius=8)
        self.start_entry.grid(row=0, column=2, padx=4, pady=10)

        ctk.CTkLabel(ctrl, text="To:", font=Theme.font(12, "bold")).grid(
            row=0, column=3, padx=(8, 4), pady=10
        )
        self.end_entry = ctk.CTkEntry(ctrl, width=105, height=34, corner_radius=8)
        self.end_entry.grid(row=0, column=4, padx=4, pady=10)

        ctk.CTkButton(
            ctrl,
            text="Generate Report",
            height=34,
            width=130,
            corner_radius=8,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._load_period_report,
        ).grid(row=0, column=5, padx=12, pady=10, sticky="e")

        # Main Tabs: Financial Summary | Analytics Charts | Export Center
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
        tabs.grid(row=2, column=0, sticky="nsew")

        summary_tab = tabs.add("Financial & Period Summary")
        charts_tab = tabs.add("Sales & Profit Analytics")
        export_tab = tabs.add("PDF & Excel Export Center")

        self._build_summary_tab(summary_tab)
        self._build_charts_tab(charts_tab)
        self._build_export_tab(export_tab)
        self._apply_preset_dates()

    def _build_summary_tab(self, parent) -> None:
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(2, weight=1)

        self.period_banner = ctk.CTkLabel(
            parent,
            text="",
            font=Theme.font(14, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        )
        self.period_banner.grid(row=0, column=0, padx=12, pady=(6, 8), sticky="w")

        # KPI Grid (2 rows x 6 cols)
        kpi_grid = ctk.CTkFrame(parent, fg_color="transparent")
        kpi_grid.grid(row=1, column=0, padx=8, pady=(0, 10), sticky="ew")
        for c in range(6):
            kpi_grid.grid_columnconfigure(c, weight=1, uniform="rep_kpi")

        metrics_spec = (
            ("bills", "Bills", 0, 0),
            ("items", "Net Items Sold", 0, 1),
            ("gross_rev", "Gross Revenue", 0, 2),
            ("discounts", "Discounts", 0, 3),
            ("returns", "Sales Returns", 0, 4),
            ("net_sales", "Net Sales", 0, 5),
            ("cogs", "Cost of Sold (COGS)", 1, 0),
            ("gross_profit", "Gross Profit", 1, 1),
            ("expenses", "Operating Expenses", 1, 2),
            ("net_profit", "Net Profit", 1, 3),
            ("purchases", "Purchases (Separate)", 1, 4),
            ("payments", "Payment Split (C/Card/O)", 1, 5),
        )
        for key, title, r, c in metrics_spec:
            box = ctk.CTkFrame(
                kpi_grid,
                fg_color=Theme.SURFACE_ALT,
                corner_radius=10,
                border_width=1,
                border_color=Theme.BORDER_SOFT,
            )
            box.grid(row=r, column=c, padx=4, pady=4, sticky="nsew")
            ctk.CTkLabel(
                box,
                text=title,
                font=Theme.font(10, "bold"),
                text_color=Theme.TEXT_MUTED,
            ).pack(padx=10, pady=(8, 2), anchor="w")
            val_lbl = ctk.CTkLabel(
                box,
                text="0",
                font=Theme.font(13, "bold"),
                text_color=Theme.ACCENT_DARK_PINK
                if key in ("net_profit", "gross_profit", "net_sales")
                else Theme.TEXT_DARK_GRAY,
            )
            val_lbl.pack(padx=10, pady=(0, 8), anchor="w")
            self._kpi_labels[key] = val_lbl

        # Bottom Split: Top Selling Products & Best Selling Categories
        split = ctk.CTkFrame(parent, fg_color="transparent")
        split.grid(row=2, column=0, padx=8, pady=(0, 8), sticky="nsew")
        split.grid_columnconfigure(0, weight=1)
        split.grid_columnconfigure(1, weight=1)
        split.grid_rowconfigure(0, weight=1)

        # Left: Top Products
        p_box = ctk.CTkFrame(split, fg_color="transparent")
        p_box.grid(row=0, column=0, padx=(0, 6), sticky="nsew")
        p_box.grid_columnconfigure(0, weight=1)
        p_box.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            p_box,
            text="Top Selling Products",
            font=Theme.font(13, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, pady=(0, 4), sticky="w")

        self.top_prod_tree = ttk.Treeview(
            p_box,
            columns=("name", "qty", "rev", "profit"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, t, w, a in (
            ("name", "Product", 180, "w"),
            ("qty", "Qty", 60, "center"),
            ("rev", "Net Sales", 100, "e"),
            ("profit", "Gross Profit", 100, "e"),
        ):
            self.top_prod_tree.heading(cid, text=t)
            self.top_prod_tree.column(cid, width=w, anchor=a)
        self.top_prod_tree.grid(row=1, column=0, sticky="nsew")

        # Right: Best Categories
        c_box = ctk.CTkFrame(split, fg_color="transparent")
        c_box.grid(row=0, column=1, padx=(6, 0), sticky="nsew")
        c_box.grid_columnconfigure(0, weight=1)
        c_box.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            c_box,
            text="Best-Selling Categories",
            font=Theme.font(13, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, pady=(0, 4), sticky="w")

        self.top_cat_tree = ttk.Treeview(
            c_box,
            columns=("cat", "qty", "rev"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, t, w, a in (
            ("cat", "Category", 180, "w"),
            ("qty", "Items Sold", 80, "center"),
            ("rev", "Net Sales", 110, "e"),
        ):
            self.top_cat_tree.heading(cid, text=t)
            self.top_cat_tree.column(cid, width=w, anchor=a)
        self.top_cat_tree.grid(row=1, column=0, sticky="nsew")

    def _build_charts_tab(self, parent) -> None:
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(1, weight=1)

        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.grid(row=0, column=0, padx=10, pady=(6, 6), sticky="ew")

        ctk.CTkLabel(
            bar, text="Chart View:", font=Theme.font(13, "bold")
        ).pack(side="left", padx=(0, 8))

        ctk.CTkOptionMenu(
            bar,
            values=list(self.CHART_TYPES),
            variable=self._chart_var,
            width=240,
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _v: self._render_chart(),
        ).pack(side="left")

        self.chart_body = ctk.CTkFrame(parent, fg_color="transparent")
        self.chart_body.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="nsew")
        self.chart_body.grid_columnconfigure(0, weight=1)
        self.chart_body.grid_rowconfigure(0, weight=1)

    def _build_export_tab(self, parent) -> None:
        parent.grid_columnconfigure(0, weight=1)

        card = ctk.CTkFrame(
            parent,
            fg_color=Theme.SURFACE_ALT,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        card.grid(row=0, column=0, padx=24, pady=24, sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text="Export Professional PDF & Excel (.xlsx) Reports",
            font=Theme.font(17, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=20, pady=(18, 6), sticky="w")

        ctk.CTkLabel(
            card,
            text=(
                "Uses the selected From / To date range above for Sales, Purchase, Expense, "
                "Profit, and Stock Adjustment reports.\nPDF exports include the full Anzish Shopping Center "
                "header, address, contact, data table, and summary."
            ),
            font=Theme.font(12),
            text_color=Theme.TEXT_MUTED,
            justify="left",
        ).grid(row=1, column=0, padx=20, pady=(0, 16), sticky="w")

        pick_row = ctk.CTkFrame(card, fg_color="transparent")
        pick_row.grid(row=2, column=0, padx=20, pady=(0, 18), sticky="ew")

        ctk.CTkLabel(
            pick_row, text="Select Report:", font=Theme.font(13, "bold")
        ).pack(side="left", padx=(0, 10))

        ctk.CTkOptionMenu(
            pick_row,
            values=list(REPORT_TYPES),
            variable=self._export_type_var,
            width=260,
            height=38,
            corner_radius=10,
            fg_color=Theme.SECONDARY_WHITE,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
        ).pack(side="left", padx=(0, 14))

        ctk.CTkButton(
            pick_row,
            text="Export PDF",
            width=130,
            height=38,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=lambda: self._do_export("pdf"),
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            pick_row,
            text="Export Excel (.xlsx)",
            width=160,
            height=38,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(13, "bold"),
            command=lambda: self._do_export("excel"),
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            pick_row,
            text="Export CSV",
            width=120,
            height=38,
            corner_radius=10,
            fg_color=Theme.SECONDARY_WHITE,
            hover_color=Theme.PRIMARY_SOFT_PINK,
            text_color=Theme.ACCENT_HOVER,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
            font=Theme.font(13, "bold"),
            command=lambda: self._do_export("csv"),
        ).pack(side="left")

    def _on_period_preset(self) -> None:
        self._apply_preset_dates()
        self._load_period_report()

    def _apply_preset_dates(self) -> None:
        today = date.today()
        preset = self._period_var.get()
        if preset == "Daily":
            s, e = today, today
        elif preset == "Weekly":
            s, e = today - timedelta(days=6), today
        elif preset == "Monthly":
            s, e = today.replace(day=1), today
        else:
            return
        self.start_entry.delete(0, "end")
        self.start_entry.insert(0, s.strftime("%Y-%m-%d"))
        self.end_entry.delete(0, "end")
        self.end_entry.insert(0, e.strftime("%Y-%m-%d"))

    def refresh(self) -> None:
        self._load_period_report()

    def _get_dates(self) -> tuple[date, date]:
        s_d = parse_optional_date(self.start_entry.get(), "From Date") or date.today().replace(day=1)
        e_d = parse_optional_date(self.end_entry.get(), "To Date") or date.today()
        return s_d, e_d

    def _load_period_report(self) -> None:
        try:
            s_d, e_d = self._get_dates()
            rep = self.reports_service.get_period_report(
                s_d, e_d, label=f"{self._period_var.get()} Report ({s_d:%Y-%m-%d} to {e_d:%Y-%m-%d})"
            )
        except (ValidationError, ReportsError) as exc:
            messagebox.showerror("Date Range Error", str(exc), parent=self)
            return

        self._current_report = rep
        self.period_banner.configure(text=rep.period_label)

        self._kpi_labels["bills"].configure(text=str(rep.number_of_bills))
        self._kpi_labels["items"].configure(text=str(rep.total_items_sold))
        self._kpi_labels["gross_rev"].configure(text=format_pkr(rep.gross_revenue_paisa))
        self._kpi_labels["discounts"].configure(text=format_pkr(rep.discounts_paisa))
        self._kpi_labels["returns"].configure(text=format_pkr(rep.returns_paisa))
        self._kpi_labels["net_sales"].configure(text=format_pkr(rep.net_sales_paisa))
        self._kpi_labels["cogs"].configure(
            text=format_pkr(rep.cost_of_sold_products_paisa)
        )
        self._kpi_labels["gross_profit"].configure(
            text=format_pkr(rep.gross_profit_paisa)
        )
        self._kpi_labels["expenses"].configure(text=format_pkr(rep.expenses_paisa))
        self._kpi_labels["net_profit"].configure(
            text=format_pkr(rep.net_profit_paisa),
            text_color=Theme.SUCCESS_FG if rep.net_profit_paisa >= 0 else Theme.DANGER_FG,
        )
        self._kpi_labels["purchases"].configure(
            text=f"{format_pkr(rep.purchase_totals_paisa)}\n(Paid: {format_pkr(rep.supplier_payments_paisa)})"
        )
        self._kpi_labels["payments"].configure(
            text=(
                f"C: {paisa_to_pkr(rep.cash_sales_paisa):,.0f} | "
                f"Cd: {paisa_to_pkr(rep.card_sales_paisa):,.0f} | "
                f"O: {paisa_to_pkr(rep.other_sales_paisa):,.0f}"
            )
        )

        for r in self.top_prod_tree.get_children():
            self.top_prod_tree.delete(r)
        for prod in rep.top_selling_products:
            self.top_prod_tree.insert(
                "",
                "end",
                values=(
                    prod.product_name,
                    prod.net_qty,
                    format_pkr(prod.net_revenue_paisa, include_currency=False),
                    format_pkr(prod.gross_profit_paisa, include_currency=False),
                ),
            )

        for r in self.top_cat_tree.get_children():
            self.top_cat_tree.delete(r)
        for cat in rep.best_selling_categories:
            self.top_cat_tree.insert(
                "",
                "end",
                values=(
                    cat.category_name,
                    cat.net_qty,
                    format_pkr(cat.net_revenue_paisa, include_currency=False),
                ),
            )

        self._render_chart()

    def _render_chart(self) -> None:
        for child in self.chart_body.winfo_children():
            child.destroy()

        chart_name = self._chart_var.get()
        labels: list[str] = []
        values: list[float] = []
        ylabel = "PKR"

        if chart_name == "Daily Sales Trend":
            pts = self.reports_service.get_daily_sales_trend(days=14)
            labels = [p.label for p in pts]
            values = [float(paisa_to_pkr(p.sales_paisa)) for p in pts]
        elif chart_name == "Weekly Sales Trend":
            pts = self.reports_service.get_weekly_sales_trend(weeks=8)
            labels = [p.label for p in pts]
            values = [float(paisa_to_pkr(p.sales_paisa)) for p in pts]
        elif chart_name == "Monthly Sales Trend":
            pts = self.reports_service.get_monthly_sales_trend(months=6)
            labels = [p.label for p in pts]
            values = [float(paisa_to_pkr(p.sales_paisa)) for p in pts]
        elif chart_name == "Best-Selling Products" and self._current_report:
            prods = self._current_report.top_selling_products[:8]
            labels = [p.product_name[:14] for p in prods]
            values = [float(paisa_to_pkr(p.net_revenue_paisa)) for p in prods]
        elif chart_name == "Best-Selling Categories" and self._current_report:
            cats = self._current_report.best_selling_categories[:8]
            labels = [c.category_name[:14] for c in cats]
            values = [float(paisa_to_pkr(c.net_revenue_paisa)) for c in cats]
        elif chart_name == "Expense Distribution" and self._current_report:
            exp_map = self._current_report.expense_by_category
            labels = list(exp_map.keys())
            values = [float(paisa_to_pkr(v)) for v in exp_map.values()]

        if not labels or all(v == 0 for v in values):
            empty = ctk.CTkFrame(
                self.chart_body,
                fg_color=Theme.SURFACE_ALT,
                corner_radius=12,
                border_width=1,
                border_color=Theme.BORDER_SOFT,
            )
            empty.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
            empty.grid_columnconfigure(0, weight=1)
            empty.grid_rowconfigure(0, weight=1)
            ctk.CTkLabel(
                empty,
                text=f"No database records available for '{chart_name}' in this period.",
                font=Theme.font(14, "bold"),
                text_color=Theme.TEXT_MUTED,
            ).grid(row=0, column=0)
            return

        fig = Figure(figsize=(8.0, 4.2), dpi=96, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)
        ax.set_facecolor("#FFFDFE")

        if chart_name == "Expense Distribution":
            palette = [
                "#C2185B",
                "#EC407A",
                "#F48FB1",
                "#AD1457",
                "#F06292",
                "#880E4F",
                "#F8BBD0",
                "#CE93D8",
            ]
            ax.pie(
                values,
                labels=labels,
                autopct="%1.1f%%",
                colors=palette[: len(labels)],
                textprops={"fontsize": 8.5, "color": "#2D2A32"},
            )
            ax.set_title(chart_name, color="#AD1457", fontsize=11, fontweight="bold")
        else:
            bars = ax.bar(labels, values, color="#D81B60", edgecolor="#AD1457", width=0.55)
            ax.set_title(chart_name, color="#AD1457", fontsize=11, fontweight="bold")
            ax.set_ylabel(ylabel, fontsize=9, color="#2D2A32")
            ax.tick_params(axis="x", labelsize=8, rotation=20 if len(labels) > 7 else 0)
            ax.tick_params(axis="y", labelsize=8)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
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
                    )

        fig.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=self.chart_body)
        canvas.draw()
        canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")

    def _do_export(self, fmt: str) -> None:
        rep_type = self._export_type_var.get()
        try:
            s_d, e_d = self._get_dates()
        except ValidationError as exc:
            messagebox.showerror("Date Range Error", str(exc), parent=self)
            return

        ext = ".pdf" if fmt == "pdf" else (".csv" if fmt == "csv" else ".xlsx")
        slug = rep_type.replace(" ", "_")
        dest = filedialog.asksaveasfilename(
            parent=self,
            title=f"Save {rep_type}",
            initialdir=str(self.export_service.output_dir),
            initialfile=f"{slug}_{date.today():%Y%m%d}{ext}",
            defaultextension=ext,
        )
        if not dest:
            return
        try:
            saved = self.export_service.export_report(
                rep_type,
                fmt,
                start_date=s_d,
                end_date=e_d,
                output_path=Path(dest),
            )
        except ExportError as exc:
            messagebox.showerror("Export Error", str(exc), parent=self)
            return
        messagebox.showinfo("Export Successful", f"{rep_type} saved to:\n{saved}", parent=self)
