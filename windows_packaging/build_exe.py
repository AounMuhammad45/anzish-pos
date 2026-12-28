"""Build script for packaging Anzish Shopping Center POS as a Windows executable via PyInstaller."""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
LOGO_PNG = ASSETS_DIR / "images" / "anzish_logo.png"
LOGO_ICO = ASSETS_DIR / "images" / "anzish_logo.ico"


def ensure_ico_icon() -> Path | None:
    """Convert anzish_logo.png to multi-resolution .ico for the Windows executable."""
    if not LOGO_PNG.exists():
        # Generate PNG first via ui.theme if missing
        sys.path.insert(0, str(PROJECT_ROOT))
        from ui.theme import ensure_shop_logo

        ensure_shop_logo()
    if not LOGO_PNG.exists():
        return None
    img = Image.open(LOGO_PNG).convert("RGBA")
    img.save(
        LOGO_ICO,
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return LOGO_ICO


def build_executable(*, onefile: bool = False, console: bool = False) -> int:
    icon_path = ensure_ico_icon()
    dist_dir = PROJECT_ROOT / "dist"
    work_dir = PROJECT_ROOT / "build"
    spec_dir = PROJECT_ROOT / "windows_packaging"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--console" if console else "--windowed",
        "--name",
        "AnzishPOS",
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        "--add-data",
        f"{ASSETS_DIR};assets",
        "--collect-all",
        "customtkinter",
        "--collect-all",
        "escpos",
        "--collect-all",
        "barcode",
        "--hidden-import",
        "PIL._tkinter_finder",
        "--hidden-import",
        "openpyxl",
        "--hidden-import",
        "reportlab",
        "--exclude-module",
        "torch",
        "--exclude-module",
        "transformers",
        "--exclude-module",
        "spacy",
        "--exclude-module",
        "streamlit",
        "--exclude-module",
        "scipy",
        "--exclude-module",
        "pandas",
        "--exclude-module",
        "sklearn",
        "--exclude-module",
        "nltk",
        "--exclude-module",
        "cv2",
        "--exclude-module",
        "fastapi",
        "--exclude-module",
        "uvicorn",
        "--exclude-module",
        "IPython",
        "--exclude-module",
        "ipykernel",
        "--exclude-module",
        "jupyter_client",
        "--exclude-module",
        "pytest",
    ]
    if onefile:
        cmd.append("--onefile")
    else:
        cmd.append("--onedir")

    if icon_path is not None and icon_path.exists():
        cmd.extend(["--icon", str(icon_path)])

    cmd.append(str(PROJECT_ROOT / "main.py"))

    print("Running PyInstaller build:")
    print(" ".join(cmd))
    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    return result.returncode


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build Windows executable for Anzish Shopping Center POS"
    )
    parser.add_argument(
        "--onefile",
        action="store_true",
        help="Bundle into a single .exe instead of fast-starting folder distribution",
    )
    parser.add_argument(
        "--console",
        action="store_true",
        help="Show console window (diagnostic builds only)",
    )
    args = parser.parse_args()
    raise SystemExit(build_executable(onefile=args.onefile, console=args.console))


if __name__ == "__main__":
    main()
