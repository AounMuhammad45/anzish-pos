"""Main application window coordinating login, RBAC, crash protection, backup scheduler, and all views."""

from __future__ import annotations

import atexit
from tkinter import messagebox

import customtkinter as ctk

from audit.service import AuditService
from audit.view import AuditLogView
from backup.scheduler import BackupScheduler
from backup.service import BackupService
from backup.view import BackupRecoveryView
from config.settings import BUSINESS
from database.connection import DatabaseManager, get_db_manager
from database.models import User
from database.seed import initialize_database
from modules.billing.history_view import SalesHistoryView
from modules.billing.service import BillingService
from modules.billing.view import BillingView
from modules.categories.service import CategoryService
from modules.categories.view import CategoriesView
from modules.customers.service import CustomerService
from modules.customers.view import CustomersView
from modules.dashboard.service import DashboardService
from modules.dashboard.view import DashboardView
from modules.expenses.service import ExpenseService
from modules.expenses.view import ExpensesView
from modules.inventory.adjustment_service import StockAdjustmentService
from modules.inventory.adjustment_view import StockAdjustmentsView
from modules.inventory.service import InventoryService
from modules.inventory.view import InventoryView
from modules.products.label_generator import LabelGenerator
from modules.products.service import ProductService
from modules.products.view import ProductsView
from modules.purchases.service import PurchaseService
from modules.purchases.view import PurchasesView
from modules.receipts.service import ReceiptService
from modules.reports.export_service import ExportService
from modules.reports.service import ReportsService
from modules.reports.view import ReportsView
from modules.sales_returns.service import SalesReturnService
from modules.sales_returns.view import SalesReturnsView
from modules.scanner.scanner_service import ScannerService
from modules.settings.service import SettingsService
from modules.settings.view import SettingsView
from modules.suppliers.service import SupplierService
from modules.suppliers.view import SuppliersView
from recovery.crash_handler import (
    SessionShutdownGuard,
    configure_logging,
    install_global_exception_handlers,
)
from recovery.service import IntegrityMonitor, RestoreService
from security.service import AuthService, has_permission, normalize_role
from security.view import ChangePasswordDialog, LoginFrame, UserManagementView
from ui.header import Header
from ui.sidebar import Sidebar
from ui.theme import Theme, configure_ctk_appearance


class AnzishPOSApp(ctk.CTk):
    """Root desktop window for Anzish Shopping Center POS."""

    def __init__(
        self,
        *,
        db_manager: DatabaseManager | None = None,
        initial_user: User | None = None,
    ) -> None:
        configure_ctk_appearance()
        super().__init__()

        self.logger = configure_logging()
        self.title(BUSINESS.app_title)
        self.geometry("1380x810")
        self.minsize(1140, 700)
        self.configure(fg_color=Theme.APP_BG)

        # Install crash & unhandled exception protection
        install_global_exception_handlers(
            self.logger,
            tk_root=self,
            on_ui_error=lambda title, msg: messagebox.showerror(title, msg, parent=self),
        )

        # Unclean shutdown detection
        self.shutdown_guard = SessionShutdownGuard()
        self._unclean_info = self.shutdown_guard.mark_session_start()

        # Check DB integrity before writing if DB already exists; initialize safely
        self.db = db_manager or get_db_manager()
        self.integrity_monitor = IntegrityMonitor(self.db)
        self._startup_notice: tuple[str, str] | None = None

        db_file = self.db.db_file_path
        if db_file is not None and db_file.exists() and db_file.stat().st_size > 0:
            diag = self.integrity_monitor.diagnose_live_database()
            if not diag.is_healthy:
                self._startup_notice = (
                    "error",
                    f"Database Integrity Alert: {diag.message}. "
                    "Sign in as Admin and open Backup & Recovery to restore a verified backup.",
                )
            else:
                initialize_database(self.db)
        else:
            initialize_database(self.db)

        if self._startup_notice is None and self._unclean_info is not None:
            self._startup_notice = (
                "warning",
                "Recovery Notice: The previous session ended unexpectedly (power loss or forced close). "
                "Database integrity verified OK; all committed records were preserved.",
            )

        # Domain & Phase 3 services
        self.audit_service = AuditService(self.db)
        self.auth_service = AuthService(self.db, self.audit_service)
        self.settings_service = SettingsService(self.db)
        self.backup_service = BackupService(
            self.db, self.settings_service, self.audit_service
        )
        self.restore_service = RestoreService(
            self.db, self.settings_service, self.audit_service
        )
        self.backup_scheduler = BackupScheduler(
            self.backup_service, on_event=self._on_backup_event
        )

        self.category_service = CategoryService(self.db)
        self.product_service = ProductService(self.db)
        self.inventory_service = InventoryService(self.db)
        self.adjustment_service = StockAdjustmentService(self.db)
        self.customer_service = CustomerService(self.db)
        self.supplier_service = SupplierService(self.db)
        self.purchase_service = PurchaseService(self.db)
        self.label_generator = LabelGenerator()
        self.scanner_service = ScannerService(self.product_service)
        self.billing_service = BillingService(self.db)
        self.sales_return_service = SalesReturnService(self.db)
        self.expense_service = ExpenseService(self.db)
        self.receipt_service = ReceiptService()
        self.reports_service = ReportsService(self.db)
        self.export_service = ExportService(self.db)
        self.dashboard_service = DashboardService(self.db)

        self.current_user: User | None = initial_user
        self._views: dict[str, ctk.CTkFrame] = {}
        self._workspace_built = False
        self._login_frame: LoginFrame | None = None
        self._cleaned_up = False

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        atexit.register(self._clean_shutdown_resources)

        if initial_user is not None:
            self._enter_workspace(initial_user)
        else:
            self._show_login_screen()

    def _on_backup_event(self, level: str, message: str) -> None:
        self.logger.info("Backup event [%s]: %s", level, message)
        try:
            self.after(0, self._refresh_header_backup_badge)
        except Exception:
            pass

    def _show_login_screen(self) -> None:
        self._clear_root_widgets()
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        self._login_frame = LoginFrame(
            self,
            auth_service=self.auth_service,
            on_login_success=self._enter_workspace,
            notice_banner=self._startup_notice,
        )
        self._login_frame.grid(row=0, column=0, sticky="nsew")

    def _clear_root_widgets(self) -> None:
        for child in list(self.winfo_children()):
            child.destroy()
        self._views.clear()
        self._workspace_built = False

    def _enter_workspace(self, user: User) -> None:
        self.current_user = user
        self._clear_root_widgets()
        self._build_workspace(user)
        self.backup_scheduler.start()
        self.show_view("dashboard")

        # Show startup recovery / integrity notice once inside workspace if applicable
        if self._startup_notice is not None:
            level, msg = self._startup_notice
            self._startup_notice = None
            if level == "error":
                self.after(150, lambda: messagebox.showerror("Database Alert", msg, parent=self))
            else:
                self.after(150, lambda: messagebox.showwarning("Unclean Shutdown Recovery", msg, parent=self))

    def _build_workspace(self, user: User) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)

        role_name = normalize_role(user.role)
        user_display = f"{user.full_name} ({role_name})"

        self.header = Header(
            self,
            user_display=user_display,
            on_change_password=self._open_change_password,
            on_logout=self._logout,
        )
        self.header.grid(row=0, column=0, columnspan=2, sticky="ew")

        allowed = self._allowed_nav_keys(user)
        self.sidebar = Sidebar(
            self, on_navigate=self.show_view, allowed_keys=allowed
        )
        self.sidebar.grid(row=1, column=0, sticky="ns")

        self.content_area = ctk.CTkFrame(self, fg_color="transparent")
        self.content_area.grid(row=1, column=1, padx=16, pady=14, sticky="nsew")
        self.content_area.grid_columnconfigure(0, weight=1)
        self.content_area.grid_rowconfigure(0, weight=1)

        # Always-permitted views (Dashboard & Billing & Sales History & Products search)
        self._views["dashboard"] = DashboardView(
            self.content_area,
            dashboard_service=self.dashboard_service,
            billing_service=self.billing_service,
            receipt_service=self.receipt_service,
            backup_service=self.backup_service,
            show_profits=has_permission(user, "view_profits"),
        )
        self._views["billing"] = BillingView(
            self.content_area,
            product_service=self.product_service,
            category_service=self.category_service,
            scanner_service=self.scanner_service,
            billing_service=self.billing_service,
            receipt_service=self.receipt_service,
            customer_service=self.customer_service,
            settings_service=self.settings_service,
            current_user_id=user.id,
            on_sale_completed=self._refresh_all_views,
        )
        self._views["products"] = ProductsView(
            self.content_area,
            product_service=self.product_service,
            category_service=self.category_service,
            label_generator=self.label_generator,
            can_manage=has_permission(user, "manage_products"),
            on_data_changed=self._on_products_changed,
        )
        self._views["sales_history"] = SalesHistoryView(
            self.content_area,
            billing_service=self.billing_service,
            receipt_service=self.receipt_service,
            export_service=self.export_service,
        )

        # Admin-only views
        if has_permission(user, "inventory"):
            self._views["inventory"] = InventoryView(
                self.content_area,
                inventory_service=self.inventory_service,
                category_service=self.category_service,
                export_service=self.export_service,
                on_data_changed=self._refresh_all_views,
            )
        if has_permission(user, "categories"):
            self._views["categories"] = CategoriesView(
                self.content_area,
                category_service=self.category_service,
                on_data_changed=self._refresh_all_views,
            )
        if has_permission(user, "customers"):
            self._views["customers"] = CustomersView(
                self.content_area,
                customer_service=self.customer_service,
                billing_service=self.billing_service,
                receipt_service=self.receipt_service,
                on_data_changed=self._refresh_all_views,
            )
        if has_permission(user, "suppliers"):
            self._views["suppliers"] = SuppliersView(
                self.content_area,
                supplier_service=self.supplier_service,
                on_data_changed=self._refresh_all_views,
            )
        if has_permission(user, "purchases"):
            self._views["purchases"] = PurchasesView(
                self.content_area,
                purchase_service=self.purchase_service,
                supplier_service=self.supplier_service,
                product_service=self.product_service,
                category_service=self.category_service,
                export_service=self.export_service,
                on_data_changed=self._on_purchases_changed,
            )
        if has_permission(user, "sales_returns"):
            self._views["sales_returns"] = SalesReturnsView(
                self.content_area,
                sales_return_service=self.sales_return_service,
                on_data_changed=self._on_sales_return_changed,
            )
        if has_permission(user, "stock_adjustments"):
            self._views["stock_adjustments"] = StockAdjustmentsView(
                self.content_area,
                product_service=self.product_service,
                adjustment_service=self.adjustment_service,
                export_service=self.export_service,
                on_data_changed=self._on_stock_adj_changed,
            )
        if has_permission(user, "expenses"):
            self._views["expenses"] = ExpensesView(
                self.content_area,
                expense_service=self.expense_service,
                export_service=self.export_service,
                on_data_changed=self._on_expenses_changed,
            )
        if has_permission(user, "reports"):
            self._views["reports"] = ReportsView(
                self.content_area,
                reports_service=self.reports_service,
                export_service=self.export_service,
            )
        if has_permission(user, "backup"):
            self._views["backup"] = BackupRecoveryView(
                self.content_area,
                backup_service=self.backup_service,
                restore_service=self.restore_service,
                integrity_monitor=self.integrity_monitor,
                settings_service=self.settings_service,
                current_user=user,
                on_restored=self._refresh_all_views,
            )
        if has_permission(user, "users"):
            self._views["users"] = UserManagementView(
                self.content_area,
                auth_service=self.auth_service,
                current_user=user,
            )
        if has_permission(user, "audit"):
            self._views["audit"] = AuditLogView(
                self.content_area,
                audit_service=self.audit_service,
            )
        if has_permission(user, "settings"):
            self._views["settings"] = SettingsView(
                self.content_area,
                settings_service=self.settings_service,
                on_settings_saved=self._on_settings_saved,
            )

        for view in self._views.values():
            view.grid(row=0, column=0, sticky="nsew")

        self._workspace_built = True
        self._sync_header_from_settings()
        self._refresh_header_backup_badge()

    @staticmethod
    def _allowed_nav_keys(user: User) -> list[str]:
        keys = []
        for nav_key, _label in Sidebar.NAV_ITEMS:
            if has_permission(user, nav_key):
                keys.append(nav_key)
        return keys

    def _sync_header_from_settings(self) -> None:
        if not self._workspace_built:
            return
        cfg = self.settings_service.get_all()
        self.header.set_shop_info(
            cfg.get("shop_name", BUSINESS.shop_name),
            cfg.get("shop_address", BUSINESS.full_address),
            cfg.get("shop_contact", BUSINESS.contact),
        )

    def _refresh_header_backup_badge(self) -> None:
        if not self._workspace_built:
            return
        try:
            health = self.backup_service.get_health_status()
            if health.warnings:
                self.header.set_backup_status("Backup: Attention Needed", ok=False)
            else:
                self.header.set_backup_status(f"Backup: {health.local_status}", ok=True)
        except Exception:
            pass

    def _on_products_changed(self) -> None:
        self.audit_service.log_action(
            user=self.current_user,
            action="PRODUCT_UPDATED",
            module="Products",
            description="Product catalog/pricing updated.",
        )
        self._refresh_all_views()

    def _on_purchases_changed(self) -> None:
        self.audit_service.log_action(
            user=self.current_user,
            action="PURCHASE_RECORDED",
            module="Purchases",
            description="Purchase invoice or purchase return recorded.",
        )
        self._refresh_all_views()

    def _on_sales_return_changed(self) -> None:
        self.audit_service.log_action(
            user=self.current_user,
            action="SALES_RETURN_RECORDED",
            module="Sales Returns",
            description="Customer sales return and refund processed.",
        )
        self._refresh_all_views()

    def _on_stock_adj_changed(self) -> None:
        self.audit_service.log_action(
            user=self.current_user,
            action="STOCK_ADJUSTED",
            module="Inventory",
            description="Manual stock adjustment recorded.",
        )
        self._refresh_all_views()

    def _on_expenses_changed(self) -> None:
        self.audit_service.log_action(
            user=self.current_user,
            action="EXPENSE_MODIFIED",
            module="Expenses",
            description="Shop expense created, updated, or deleted.",
        )
        self._refresh_all_views()

    def _on_settings_saved(self) -> None:
        self.audit_service.log_action(
            user=self.current_user,
            action="SETTINGS_UPDATED",
            module="Settings",
            description="Store configuration settings updated.",
        )
        self._sync_header_from_settings()
        self._refresh_all_views()

    def _refresh_all_views(self) -> None:
        for view in self._views.values():
            if hasattr(view, "refresh"):
                view.refresh()
        self._refresh_header_backup_badge()

    def show_view(self, key: str) -> None:
        if self.current_user is None or not has_permission(self.current_user, key):
            messagebox.showwarning(
                "Access Restricted",
                "You do not have permission to open this section.",
                parent=self,
            )
            return
        view = self._views.get(key)
        if view is None:
            return
        self.sidebar.set_active(key)
        if hasattr(view, "refresh"):
            view.refresh()
        view.tkraise()
        if key == "billing" and isinstance(view, BillingView):
            self.after(50, view.focus_scanner)

    def _open_change_password(self) -> None:
        if self.current_user is not None:
            ChangePasswordDialog(self, self.auth_service, self.current_user)

    def _logout(self) -> None:
        self.backup_scheduler.stop()
        self.auth_service.log_logout(self.current_user)
        self.current_user = None
        self._show_login_screen()

    def _clean_shutdown_resources(self) -> None:
        if self._cleaned_up:
            return
        self._cleaned_up = True
        try:
            self.backup_scheduler.stop()
        except Exception:
            pass
        try:
            self.db.safe_shutdown()
        except Exception:
            pass
        try:
            self.shutdown_guard.mark_session_clean_exit()
        except Exception:
            pass

    def _on_close(self) -> None:
        self._clean_shutdown_resources()
        self.destroy()
