"""Settings view for shop info, inventory/expiry rules, billing, receipts, and backups."""

from __future__ import annotations

from tkinter import messagebox

import customtkinter as ctk

from config.settings import BUSINESS, RECEIPT_LAYOUTS
from modules.settings.service import SettingsError, SettingsService
from ui.theme import Theme


class SettingsView(ctk.CTkFrame):
    """Store operational and business configuration page."""

    def __init__(
        self,
        master,
        settings_service: SettingsService,
        on_settings_saved=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.settings_service = settings_service
        self.on_settings_saved = on_settings_saved

        self._expired_policy_var = ctk.StringVar(value="warn")
        self._receipt_layout_var = ctk.StringVar(value="80mm")
        self._customer_credit_var = ctk.BooleanVar(value=False)
        self._supplier_credit_var = ctk.BooleanVar(value=True)

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self,
            text="Store Settings & Business Configuration",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w", pady=(0, 12))

        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.grid(row=1, column=0, sticky="nsew")
        scroll.grid_columnconfigure(0, weight=1)
        scroll.grid_columnconfigure(1, weight=1)

        # Left Card: Business Profile + Inventory & Expiry Policy
        inv_card = ctk.CTkFrame(
            scroll,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        inv_card.grid(row=0, column=0, padx=(0, 8), pady=4, sticky="nsew")
        inv_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            inv_card,
            text="Business Info & Inventory Rules",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 8), sticky="w")

        ctk.CTkLabel(inv_card, text="Shop Name *", font=Theme.font(12, "bold")).grid(
            row=1, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.shop_name_entry = ctk.CTkEntry(inv_card, height=34, corner_radius=10)
        self.shop_name_entry.grid(row=2, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(inv_card, text="Shop Address *", font=Theme.font(12, "bold")).grid(
            row=3, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.shop_addr_entry = ctk.CTkEntry(inv_card, height=34, corner_radius=10)
        self.shop_addr_entry.grid(row=4, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(inv_card, text="Contact Number *", font=Theme.font(12, "bold")).grid(
            row=5, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.shop_contact_entry = ctk.CTkEntry(inv_card, height=34, corner_radius=10)
        self.shop_contact_entry.grid(row=6, column=0, padx=16, pady=(0, 10), sticky="ew")

        ctk.CTkLabel(
            inv_card,
            text="Expired Product Handling in POS Billing",
            font=Theme.font(12, "bold"),
        ).grid(row=7, column=0, padx=16, pady=(4, 4), sticky="w")

        ctk.CTkSegmentedButton(
            inv_card,
            values=["warn", "block"],
            variable=self._expired_policy_var,
            selected_color=Theme.ACCENT_DARK_PINK,
            selected_hover_color=Theme.ACCENT_HOVER,
            unselected_color=Theme.PRIMARY_SOFT_PINK,
            unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=8, column=0, padx=16, pady=(0, 4), sticky="ew")

        ctk.CTkLabel(
            inv_card,
            text="'warn' = prompt confirmation before adding; 'block' = disallow sale of expired stock.",
            font=Theme.font(11),
            text_color=Theme.TEXT_MUTED,
            wraplength=380,
            justify="left",
        ).grid(row=9, column=0, padx=16, pady=(0, 10), sticky="w")

        ctk.CTkLabel(
            inv_card,
            text="Default Minimum Stock Threshold (new products)",
            font=Theme.font(12, "bold"),
        ).grid(row=10, column=0, padx=16, pady=(2, 2), sticky="w")
        self.min_stock_entry = ctk.CTkEntry(inv_card, height=34, corner_radius=10)
        self.min_stock_entry.grid(row=11, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(
            inv_card,
            text="Expiry Warning Window (days)",
            font=Theme.font(12, "bold"),
        ).grid(row=12, column=0, padx=16, pady=(2, 2), sticky="w")
        self.expiry_days_entry = ctk.CTkEntry(inv_card, height=34, corner_radius=10)
        self.expiry_days_entry.grid(row=13, column=0, padx=16, pady=(0, 16), sticky="ew")

        # Right Card: Billing, Currency, Printer & Credit
        bill_card = ctk.CTkFrame(
            scroll,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        bill_card.grid(row=0, column=1, padx=(8, 0), pady=4, sticky="nsew")
        bill_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            bill_card,
            text="Billing, Printer, Currency & Credit",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 8), sticky="w")

        ctk.CTkLabel(bill_card, text="Currency Code *", font=Theme.font(12, "bold")).grid(
            row=1, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.currency_entry = ctk.CTkEntry(bill_card, height=34, corner_radius=10)
        self.currency_entry.grid(row=2, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(bill_card, text="Receipt Printer Name / Target", font=Theme.font(12, "bold")).grid(
            row=3, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.printer_entry = ctk.CTkEntry(bill_card, height=34, corner_radius=10)
        self.printer_entry.grid(row=4, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(
            bill_card,
            text="Default Receipt Paper Size",
            font=Theme.font(12, "bold"),
        ).grid(row=5, column=0, padx=16, pady=(4, 4), sticky="w")

        ctk.CTkSegmentedButton(
            bill_card,
            values=list(RECEIPT_LAYOUTS),
            variable=self._receipt_layout_var,
            selected_color=Theme.ACCENT_DARK_PINK,
            selected_hover_color=Theme.ACCENT_HOVER,
            unselected_color=Theme.PRIMARY_SOFT_PINK,
            unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=6, column=0, padx=16, pady=(0, 14), sticky="ew")

        ctk.CTkCheckBox(
            bill_card,
            text="Enable Customer Credit / Partial Payment in POS Billing",
            variable=self._customer_credit_var,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
        ).grid(row=7, column=0, padx=16, pady=(4, 10), sticky="w")

        ctk.CTkCheckBox(
            bill_card,
            text="Enable Supplier Credit Balances on Purchase Invoices",
            variable=self._supplier_credit_var,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
        ).grid(row=8, column=0, padx=16, pady=(4, 14), sticky="w")

        info_box = ctk.CTkFrame(
            bill_card,
            fg_color=Theme.SURFACE_ALT,
            corner_radius=10,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        info_box.grid(row=9, column=0, padx=16, pady=(4, 16), sticky="ew")

        ctk.CTkLabel(
            info_box,
            text=(
                "Tip: Backup schedule, retention, local/USB folders, and Cloud sync settings "
                "can be configured directly in Backup & Recovery."
            ),
            font=Theme.font(11),
            text_color=Theme.TEXT_DARK_GRAY,
            wraplength=380,
            justify="left",
        ).pack(padx=12, pady=10, anchor="w")

        btn_row = ctk.CTkFrame(scroll, fg_color="transparent")
        btn_row.grid(row=1, column=0, columnspan=2, pady=14, sticky="e")

        ctk.CTkButton(
            btn_row,
            text="Save Settings",
            width=170,
            height=42,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(14, "bold"),
            command=self._save,
        ).pack(side="right")

    def refresh(self) -> None:
        all_cfg = self.settings_service.get_all()
        self.shop_name_entry.delete(0, "end")
        self.shop_name_entry.insert(0, all_cfg.get("shop_name", BUSINESS.shop_name))
        self.shop_addr_entry.delete(0, "end")
        self.shop_addr_entry.insert(0, all_cfg.get("shop_address", BUSINESS.full_address))
        self.shop_contact_entry.delete(0, "end")
        self.shop_contact_entry.insert(0, all_cfg.get("shop_contact", BUSINESS.contact))
        self.currency_entry.delete(0, "end")
        self.currency_entry.insert(0, all_cfg.get("currency_code", BUSINESS.currency_code))
        self.printer_entry.delete(0, "end")
        self.printer_entry.insert(
            0, all_cfg.get("receipt_printer_name", "Default ESC/POS Spool")
        )

        self._expired_policy_var.set(all_cfg.get("expired_product_policy", "warn"))
        self._receipt_layout_var.set(all_cfg.get("default_receipt_layout", "80mm"))
        self._customer_credit_var.set(
            all_cfg.get("allow_customer_credit", "false").lower() == "true"
        )
        self._supplier_credit_var.set(
            all_cfg.get("allow_supplier_credit", "true").lower() == "true"
        )

        self.min_stock_entry.delete(0, "end")
        self.min_stock_entry.insert(0, all_cfg.get("default_min_stock_level", "5"))
        self.expiry_days_entry.delete(0, "end")
        self.expiry_days_entry.insert(0, all_cfg.get("expiry_alert_days", "30"))

    def _save(self) -> None:
        try:
            self.settings_service.update_settings(
                {
                    "shop_name": self.shop_name_entry.get(),
                    "shop_address": self.shop_addr_entry.get(),
                    "shop_contact": self.shop_contact_entry.get(),
                    "currency_code": self.currency_entry.get(),
                    "receipt_printer_name": self.printer_entry.get().strip() or "Default ESC/POS Spool",
                    "expired_product_policy": self._expired_policy_var.get(),
                    "default_min_stock_level": self.min_stock_entry.get(),
                    "expiry_alert_days": self.expiry_days_entry.get(),
                    "allow_customer_credit": "true"
                    if self._customer_credit_var.get()
                    else "false",
                    "allow_supplier_credit": "true"
                    if self._supplier_credit_var.get()
                    else "false",
                    "default_receipt_layout": self._receipt_layout_var.get(),
                }
            )
        except SettingsError as exc:
            messagebox.showerror("Settings Error", str(exc), parent=self)
            return

        messagebox.showinfo("Settings Saved", "Store settings updated successfully.", parent=self)
        if self.on_settings_saved:
            self.on_settings_saved()
