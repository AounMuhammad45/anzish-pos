"""Modal dialog for previewing, exporting PDF, and printing POS receipts."""

from __future__ import annotations

from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from config.settings import DEFAULT_RECEIPT_LAYOUT, RECEIPT_LAYOUTS
from database.models import Sale
from modules.receipts.service import ReceiptError, ReceiptService
from ui.theme import Theme


class ReceiptPreviewDialog(ctk.CTkToplevel):
    """Displays formatted receipt preview with PDF export and ESC/POS print actions."""

    def __init__(
        self,
        master,
        sale: Sale,
        receipt_service: ReceiptService,
    ) -> None:
        super().__init__(master)
        self.sale = sale
        self.receipt_service = receipt_service
        self.selected_layout = ctk.StringVar(value=DEFAULT_RECEIPT_LAYOUT)

        self.title(f"Receipt Preview - {sale.bill_number}")
        self.geometry("560x680")
        self.minsize(480, 560)
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        self._build_ui()
        self._refresh_preview()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Top Controls
        top_bar = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        top_bar.grid(row=0, column=0, padx=16, pady=(16, 10), sticky="ew")

        ctk.CTkLabel(
            top_bar,
            text=f"Bill #{self.sale.bill_number}",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).pack(side="left", padx=14, pady=12)

        layout_box = ctk.CTkFrame(top_bar, fg_color="transparent")
        layout_box.pack(side="right", padx=14, pady=8)

        ctk.CTkLabel(
            layout_box,
            text="Layout:",
            font=Theme.font(12, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkSegmentedButton(
            layout_box,
            values=list(RECEIPT_LAYOUTS),
            variable=self.selected_layout,
            selected_color=Theme.ACCENT_DARK_PINK,
            selected_hover_color=Theme.ACCENT_HOVER,
            unselected_color=Theme.PRIMARY_SOFT_PINK,
            unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
            command=lambda _val: self._refresh_preview(),
        ).pack(side="left")

        # Monospace Receipt Preview Box
        preview_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=12,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        preview_card.grid(row=1, column=0, padx=16, pady=6, sticky="nsew")
        preview_card.grid_columnconfigure(0, weight=1)
        preview_card.grid_rowconfigure(0, weight=1)

        self.preview_box = ctk.CTkTextbox(
            preview_card,
            font=Theme.mono_font(12),
            fg_color="#FFFDFE",
            text_color=Theme.TEXT_DARK_GRAY,
            corner_radius=10,
            wrap="none",
        )
        self.preview_box.grid(row=0, column=0, padx=12, pady=12, sticky="nsew")

        # Status Feedback Label
        self.status_label = ctk.CTkLabel(
            self,
            text="",
            font=Theme.font(12, "bold"),
            text_color=Theme.SUCCESS_FG,
        )
        self.status_label.grid(row=2, column=0, padx=16, pady=(2, 4), sticky="w")

        # Action Buttons
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.grid(row=3, column=0, padx=16, pady=(6, 16), sticky="ew")

        ctk.CTkButton(
            btn_row,
            text="Save PDF",
            height=40,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._save_pdf,
        ).pack(side="left", padx=(0, 8), expand=True, fill="x")

        ctk.CTkButton(
            btn_row,
            text="Open / Print PDF",
            height=40,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(13, "bold"),
            command=self._open_pdf,
        ).pack(side="left", padx=4, expand=True, fill="x")

        ctk.CTkButton(
            btn_row,
            text="ESC/POS Print",
            height=40,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._print_escpos,
        ).pack(side="left", padx=4, expand=True, fill="x")

        ctk.CTkButton(
            btn_row,
            text="Close",
            height=40,
            width=90,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(13, "bold"),
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

    def _refresh_preview(self) -> None:
        layout = self.selected_layout.get()
        text = self.receipt_service.format_text_receipt(self.sale, layout=layout)
        self.preview_box.configure(state="normal")
        self.preview_box.delete("1.0", "end")
        self.preview_box.insert("1.0", text)
        self.preview_box.configure(state="disabled")

    def _save_pdf(self) -> None:
        layout = self.selected_layout.get()
        default_name = f"{self.sale.bill_number}_{layout}.pdf"
        chosen = filedialog.asksaveasfilename(
            parent=self,
            title="Save Receipt PDF",
            initialdir=str(self.receipt_service.output_dir),
            initialfile=default_name,
            defaultextension=".pdf",
            filetypes=[("PDF Files", "*.pdf")],
        )
        if not chosen:
            return
        try:
            saved = self.receipt_service.generate_pdf_receipt(
                self.sale, layout=layout, output_path=Path(chosen)
            )
            self.status_label.configure(
                text=f"Saved PDF: {saved.name}", text_color=Theme.SUCCESS_FG
            )
        except Exception as exc:
            messagebox.showerror("PDF Error", str(exc), parent=self)

    def _open_pdf(self) -> None:
        layout = self.selected_layout.get()
        try:
            pdf_path = self.receipt_service.generate_pdf_receipt(
                self.sale, layout=layout
            )
            self.receipt_service.open_pdf_with_os(pdf_path)
            self.status_label.configure(
                text=f"Generated & opened {pdf_path.name}",
                text_color=Theme.SUCCESS_FG,
            )
        except Exception as exc:
            messagebox.showerror("Open PDF Error", str(exc), parent=self)

    def _print_escpos(self) -> None:
        layout = self.selected_layout.get()
        if layout == "A4":
            layout = "80mm"
        try:
            msg = self.receipt_service.print_escpos(self.sale, layout=layout)
            self.status_label.configure(text=msg, text_color=Theme.SUCCESS_FG)
        except ReceiptError as exc:
            messagebox.showerror("Printer Error", str(exc), parent=self)
        except Exception as exc:
            messagebox.showerror("Printer Error", str(exc), parent=self)
