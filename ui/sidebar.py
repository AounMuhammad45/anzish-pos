"""Modern soft-pink scrollable sidebar navigation with role-based filtering."""

from __future__ import annotations

from typing import Callable, Iterable

import customtkinter as ctk

from config.settings import BUSINESS
from ui.theme import Theme


class Sidebar(ctk.CTkFrame):
    """Left vertical navigation panel with active view highlighting and RBAC visibility."""

    NAV_ITEMS: tuple[tuple[str, str], ...] = (
        ("dashboard", "  Dashboard"),
        ("billing", "  POS Billing"),
        ("products", "  Products"),
        ("inventory", "  Inventory"),
        ("categories", "  Categories"),
        ("customers", "  Customers"),
        ("suppliers", "  Suppliers"),
        ("purchases", "  Purchases"),
        ("sales_history", "  Sales History"),
        ("sales_returns", "  Sales Returns"),
        ("stock_adjustments", "  Stock Adjustments"),
        ("expenses", "  Expenses"),
        ("reports", "  Reports"),
        ("backup", "  Backup & Recovery"),
        ("users", "  Users & Security"),
        ("audit", "  Audit Log"),
        ("settings", "  Settings"),
    )

    def __init__(
        self,
        master,
        on_navigate: Callable[[str], None],
        allowed_keys: Iterable[str] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(
            master,
            width=225,
            corner_radius=0,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
            **kwargs,
        )
        self.grid_propagate(False)
        self.on_navigate = on_navigate
        self._allowed_keys: set[str] | None = (
            set(allowed_keys) if allowed_keys is not None else None
        )
        self._buttons: dict[str, ctk.CTkButton] = {}
        self._active_key: str = "dashboard"

        self._build_ui()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        brand_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        brand_card.grid(row=0, column=0, padx=14, pady=(14, 10), sticky="ew")

        ctk.CTkLabel(
            brand_card,
            text="ANZISH",
            font=Theme.font(18, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).pack(padx=12, pady=(10, 0), anchor="w")

        ctk.CTkLabel(
            brand_card,
            text="Cosmetics & General Store",
            font=Theme.font(11),
            text_color=Theme.TEXT_MUTED,
        ).pack(padx=12, pady=(0, 10), anchor="w")

        ctk.CTkLabel(
            self,
            text="NAVIGATION",
            font=Theme.font(10, "bold"),
            text_color=Theme.TEXT_MUTED,
        ).grid(row=1, column=0, padx=18, pady=(0, 4), sticky="w")

        self.nav_scroll = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            scrollbar_button_color=Theme.PRIMARY_PINK,
            scrollbar_button_hover_color=Theme.ACCENT_DARK_PINK,
        )
        self.nav_scroll.grid(row=2, column=0, padx=6, pady=2, sticky="nsew")
        self.nav_scroll.grid_columnconfigure(0, weight=1)

        for idx, (key, label) in enumerate(self.NAV_ITEMS):
            btn = ctk.CTkButton(
                self.nav_scroll,
                text=label,
                height=35,
                corner_radius=10,
                anchor="w",
                font=Theme.font(12, "bold"),
                command=lambda k=key: self.on_navigate(k),
            )
            self._buttons[key] = btn
            if self._allowed_keys is None or key in self._allowed_keys:
                btn.grid(row=idx, column=0, padx=6, pady=3, sticky="ew")

        footer = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        footer.grid(row=3, column=0, padx=14, pady=12, sticky="ew")

        ctk.CTkLabel(
            footer,
            text=f"Currency: {BUSINESS.currency_code}",
            font=Theme.font(11, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).pack(padx=12, pady=(8, 2), anchor="w")

        ctk.CTkLabel(
            footer,
            text="Offline-First  •  Protected",
            font=Theme.font(11),
            text_color=Theme.TEXT_MUTED,
        ).pack(padx=12, pady=(0, 8), anchor="w")

        self.set_active("dashboard")

    def set_allowed_keys(self, allowed_keys: Iterable[str]) -> None:
        self._allowed_keys = set(allowed_keys)
        for idx, (key, _label) in enumerate(self.NAV_ITEMS):
            btn = self._buttons[key]
            if key in self._allowed_keys:
                btn.grid(row=idx, column=0, padx=6, pady=3, sticky="ew")
            else:
                btn.grid_forget()

    def set_active(self, key: str) -> None:
        """Update visual styling to highlight the active navigation item."""
        self._active_key = key
        for btn_key, btn in self._buttons.items():
            if btn_key == key:
                btn.configure(
                    fg_color=Theme.ACCENT_DARK_PINK,
                    hover_color=Theme.ACCENT_HOVER,
                    text_color=Theme.TEXT_ON_ACCENT,
                )
            else:
                btn.configure(
                    fg_color=Theme.SECONDARY_WHITE,
                    hover_color=Theme.PRIMARY_PINK,
                    text_color=Theme.TEXT_DARK_GRAY,
                )
