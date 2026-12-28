"""Top header bar displaying logo, shop info, backup status, clock, user, and auth controls."""

from __future__ import annotations

from datetime import datetime
from typing import Callable

import customtkinter as ctk
from PIL import Image

from config.settings import BUSINESS
from ui.theme import Theme, ensure_shop_logo


class Header(ctk.CTkFrame):
    """Application top header with shop identity, live clock, backup status, and user actions."""

    def __init__(
        self,
        master,
        user_display: str = "Store Admin (Admin)",
        on_change_password: Callable[[], None] | None = None,
        on_logout: Callable[[], None] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(
            master,
            height=82,
            corner_radius=0,
            fg_color=Theme.SECONDARY_WHITE,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
            **kwargs,
        )
        self.grid_propagate(False)
        self.user_display = user_display
        self.on_change_password = on_change_password
        self.on_logout = on_logout
        self._logo_image: ctk.CTkImage | None = None
        self._clock_after_id: str | None = None

        self._build_ui()
        self._tick_clock()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(1, weight=1)

        logo_path = ensure_shop_logo()
        pil_logo = Image.open(logo_path)
        self._logo_image = ctk.CTkImage(
            light_image=pil_logo, dark_image=pil_logo, size=(52, 52)
        )

        logo_label = ctk.CTkLabel(self, text="", image=self._logo_image)
        logo_label.grid(row=0, column=0, padx=(18, 12), pady=12, sticky="w")

        title_box = ctk.CTkFrame(self, fg_color="transparent")
        title_box.grid(row=0, column=1, pady=10, sticky="w")

        self.shop_title_label = ctk.CTkLabel(
            title_box,
            text=BUSINESS.receipt_header_name,
            font=Theme.font(20, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        )
        self.shop_title_label.pack(anchor="w")

        self.shop_sub_label = ctk.CTkLabel(
            title_box,
            text=f"{BUSINESS.full_address}  |  Tel: {BUSINESS.contact}",
            font=Theme.font(11),
            text_color=Theme.TEXT_MUTED,
        )
        self.shop_sub_label.pack(anchor="w")

        # Right-side status badges (Date/Time + Backup Pill + User + Actions)
        right_box = ctk.CTkFrame(self, fg_color="transparent")
        right_box.grid(row=0, column=2, padx=16, pady=8, sticky="e")

        top_line = ctk.CTkFrame(right_box, fg_color="transparent")
        top_line.pack(anchor="e")

        self.backup_badge = ctk.CTkLabel(
            top_line,
            text="Backup: Checking...",
            font=Theme.font(10, "bold"),
            text_color=Theme.SUCCESS_FG,
            fg_color=Theme.SUCCESS_BG,
            corner_radius=8,
            padx=8,
            pady=2,
        )
        self.backup_badge.pack(side="left", padx=(0, 10))

        self.datetime_label = ctk.CTkLabel(
            top_line,
            text="",
            font=Theme.font(12, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        )
        self.datetime_label.pack(side="left")

        bottom_line = ctk.CTkFrame(right_box, fg_color="transparent")
        bottom_line.pack(anchor="e", pady=(5, 0))

        user_pill = ctk.CTkFrame(
            bottom_line,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            corner_radius=10,
        )
        user_pill.pack(side="left", padx=(0, 8))

        self.user_label = ctk.CTkLabel(
            user_pill,
            text=f"User: {self.user_display}",
            font=Theme.font(11, "bold"),
            text_color=Theme.ACCENT_HOVER,
        )
        self.user_label.pack(padx=10, pady=3)

        if self.on_change_password is not None:
            ctk.CTkButton(
                bottom_line,
                text="Password",
                width=78,
                height=26,
                corner_radius=8,
                fg_color=Theme.SURFACE_ALT,
                hover_color=Theme.PRIMARY_SOFT_PINK,
                text_color=Theme.TEXT_DARK_GRAY,
                font=Theme.font(11, "bold"),
                command=self.on_change_password,
            ).pack(side="left", padx=(0, 6))

        if self.on_logout is not None:
            ctk.CTkButton(
                bottom_line,
                text="Logout",
                width=70,
                height=26,
                corner_radius=8,
                fg_color=Theme.DANGER_BG,
                hover_color="#FFCDD2",
                text_color=Theme.DANGER_FG,
                font=Theme.font(11, "bold"),
                command=self.on_logout,
            ).pack(side="left")

    def _tick_clock(self) -> None:
        now = datetime.now()
        self.datetime_label.configure(
            text=now.strftime("%A, %d %b %Y   •   %I:%M:%S %p")
        )
        self._clock_after_id = self.after(1000, self._tick_clock)

    def set_user_display(self, user_display: str) -> None:
        self.user_display = user_display
        self.user_label.configure(text=f"User: {user_display}")

    def set_shop_info(self, shop_name: str, address: str, contact: str) -> None:
        self.shop_title_label.configure(text=shop_name.upper())
        self.shop_sub_label.configure(text=f"{address}  |  Tel: {contact}")

    def set_backup_status(self, text: str, *, ok: bool = True) -> None:
        self.backup_badge.configure(
            text=text,
            text_color=Theme.SUCCESS_FG if ok else Theme.WARNING_FG,
            fg_color=Theme.SUCCESS_BG if ok else Theme.WARNING_BG,
        )

    def destroy(self) -> None:
        if self._clock_after_id is not None:
            try:
                self.after_cancel(self._clock_after_id)
            except Exception:
                pass
            self._clock_after_id = None
        super().destroy()
