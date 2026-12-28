"""Cosmetics-store soft-pink & white design theme, typography, and logo helper."""

from __future__ import annotations

from pathlib import Path
from tkinter import ttk

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont

from config.settings import IMAGES_DIR, ensure_directories


class Theme:
    """Color palette and typography constants for Anzish Shopping Center POS."""

    # Core Brand Colors
    PRIMARY_SOFT_PINK = "#FCE4EC"
    PRIMARY_PINK = "#F8BBD0"
    PRIMARY_PINK_HOVER = "#F48FB1"
    SECONDARY_WHITE = "#FFFFFF"
    APP_BG = "#FFF8FA"
    CARD_BG = "#FFFFFF"
    SURFACE_ALT = "#FFF0F5"

    ACCENT_DARK_PINK = "#C2185B"
    ACCENT_HOVER = "#AD1457"
    ACCENT_LIGHT = "#F8BBD0"

    TEXT_DARK_GRAY = "#2D2A32"
    TEXT_MUTED = "#6E6573"
    TEXT_ON_ACCENT = "#FFFFFF"

    BORDER_SOFT = "#F3C6D7"
    BORDER_SUBTLE = "#EFE5EA"

    # Semantic Status Colors
    SUCCESS_BG = "#E8F5E9"
    SUCCESS_FG = "#2E7D32"
    WARNING_BG = "#FFF8E1"
    WARNING_FG = "#B26A00"
    DANGER_BG = "#FFEBEE"
    DANGER_FG = "#C62828"

    # Fonts
    FONT_FAMILY = "Segoe UI"
    FONT_MONO = "Consolas"

    @classmethod
    def font(cls, size: int = 13, weight: str = "normal") -> ctk.CTkFont:
        return ctk.CTkFont(family=cls.FONT_FAMILY, size=size, weight=weight)

    @classmethod
    def mono_font(cls, size: int = 12) -> ctk.CTkFont:
        return ctk.CTkFont(family=cls.FONT_MONO, size=size)


def configure_ctk_appearance() -> None:
    """Set global CustomTkinter light mode and clean defaults."""
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")


def configure_treeview_style(widget) -> None:
    """Apply soft-pink and dark-pink styling to ttk.Treeview tables."""
    style = ttk.Style(widget)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    style.configure(
        "Anzish.Treeview",
        background=Theme.SECONDARY_WHITE,
        foreground=Theme.TEXT_DARK_GRAY,
        fieldbackground=Theme.SECONDARY_WHITE,
        rowheight=32,
        font=(Theme.FONT_FAMILY, 10),
        borderwidth=0,
    )
    style.configure(
        "Anzish.Treeview.Heading",
        background=Theme.PRIMARY_SOFT_PINK,
        foreground=Theme.ACCENT_HOVER,
        font=(Theme.FONT_FAMILY, 10, "bold"),
        relief="flat",
        padding=(8, 6),
    )
    style.map(
        "Anzish.Treeview",
        background=[("selected", Theme.PRIMARY_PINK)],
        foreground=[("selected", Theme.TEXT_DARK_GRAY)],
    )
    style.map(
        "Anzish.Treeview.Heading",
        background=[("active", Theme.PRIMARY_PINK)],
    )


def ensure_shop_logo() -> Path:
    """Create a crisp cosmetic-boutique placeholder logo PNG if one does not exist."""
    ensure_directories()
    logo_path = IMAGES_DIR / "anzish_logo.png"
    if logo_path.exists():
        return logo_path

    size = 160
    img = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)

    # Outer soft-pink ring & dark-pink inner circle
    draw.ellipse((4, 4, size - 4, size - 4), fill="#FCE4EC", outline="#C2185B", width=6)
    draw.ellipse((18, 18, size - 18, size - 18), fill="#C2185B")

    # Monogram 'A' + boutique sparkle
    try:
        font_big = ImageFont.truetype("segoeui.ttf", 72)
        font_small = ImageFont.truetype("segoeui.ttf", 18)
    except OSError:
        font_big = ImageFont.load_default()
        font_small = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), "A", font=font_big)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(
        ((size - tw) / 2 - bbox[0], (size - th) / 2 - bbox[1] - 8),
        "A",
        fill="#FFFFFF",
        font=font_big,
    )

    sub = "POS"
    sb = draw.textbbox((0, 0), sub, font=font_small)
    sw = sb[2] - sb[0]
    draw.text(((size - sw) / 2, size - 48), sub, fill="#FCE4EC", font=font_small)

    img.save(logo_path, format="PNG")
    return logo_path
