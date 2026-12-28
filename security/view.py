"""Login screen, Change Password dialog, and Admin User Management view."""

from __future__ import annotations

from tkinter import messagebox, ttk
from typing import Callable

import customtkinter as ctk
from PIL import Image

from config.settings import BUSINESS, USER_ROLES
from database.models import User
from security.service import AuthError, AuthService, normalize_role
from ui.theme import Theme, configure_treeview_style, ensure_shop_logo


class LoginFrame(ctk.CTkFrame):
    """Full-window soft-pink login screen shown before entering the POS workspace."""

    def __init__(
        self,
        master,
        auth_service: AuthService,
        on_login_success: Callable[[User], None],
        notice_banner: tuple[str, str] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color=Theme.APP_BG, **kwargs)
        self.auth_service = auth_service
        self.on_login_success = on_login_success
        self.notice_banner = notice_banner
        self._logo_img: ctk.CTkImage | None = None

        self._build_ui()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        card = ctk.CTkFrame(
            self,
            width=430,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=18,
            border_width=1.5,
            border_color=Theme.BORDER_SOFT,
        )
        card.grid(row=0, column=0, padx=24, pady=24)
        card.grid_columnconfigure(0, weight=1)

        logo_path = ensure_shop_logo()
        pil_logo = Image.open(logo_path)
        self._logo_img = ctk.CTkImage(
            light_image=pil_logo, dark_image=pil_logo, size=(76, 76)
        )
        ctk.CTkLabel(card, text="", image=self._logo_img).grid(
            row=0, column=0, pady=(24, 8)
        )

        ctk.CTkLabel(
            card,
            text=BUSINESS.receipt_header_name,
            font=Theme.font(20, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=1, column=0, padx=28)

        ctk.CTkLabel(
            card,
            text="Sign in to access the POS & Management System",
            font=Theme.font(12),
            text_color=Theme.TEXT_MUTED,
        ).grid(row=2, column=0, padx=28, pady=(2, 14))

        row_cursor = 3
        if self.notice_banner:
            level, text = self.notice_banner
            bg = Theme.WARNING_BG if level == "warning" else Theme.DANGER_BG
            fg = Theme.WARNING_FG if level == "warning" else Theme.DANGER_FG
            banner = ctk.CTkFrame(card, fg_color=bg, corner_radius=10)
            banner.grid(row=row_cursor, column=0, padx=28, pady=(0, 12), sticky="ew")
            ctk.CTkLabel(
                banner,
                text=text,
                font=Theme.font(11, "bold"),
                text_color=fg,
                wraplength=350,
                justify="left",
            ).pack(padx=12, pady=8, anchor="w")
            row_cursor += 1

        ctk.CTkLabel(
            card, text="Username", font=Theme.font(12, "bold"), text_color=Theme.TEXT_DARK_GRAY
        ).grid(row=row_cursor, column=0, padx=28, pady=(2, 4), sticky="w")
        self.username_entry = ctk.CTkEntry(
            card,
            width=360,
            height=40,
            corner_radius=10,
            placeholder_text="Enter username (e.g., admin)",
            border_color=Theme.BORDER_SOFT,
        )
        self.username_entry.grid(row=row_cursor + 1, column=0, padx=28, pady=(0, 12))
        self.username_entry.insert(0, "admin")
        self.username_entry.bind("<Return>", lambda _e: self.password_entry.focus_set())

        ctk.CTkLabel(
            card, text="Password", font=Theme.font(12, "bold"), text_color=Theme.TEXT_DARK_GRAY
        ).grid(row=row_cursor + 2, column=0, padx=28, pady=(2, 4), sticky="w")
        self.password_entry = ctk.CTkEntry(
            card,
            width=360,
            height=40,
            corner_radius=10,
            show="*",
            placeholder_text="Enter password",
            border_color=Theme.BORDER_SOFT,
        )
        self.password_entry.grid(row=row_cursor + 3, column=0, padx=28, pady=(0, 10))
        self.password_entry.bind("<Return>", lambda _e: self._submit())

        self.error_label = ctk.CTkLabel(
            card,
            text="",
            font=Theme.font(11, "bold"),
            text_color=Theme.DANGER_FG,
        )
        self.error_label.grid(row=row_cursor + 4, column=0, padx=28, pady=(0, 6))

        ctk.CTkButton(
            card,
            text="Sign In",
            width=360,
            height=42,
            corner_radius=12,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(14, "bold"),
            command=self._submit,
        ).grid(row=row_cursor + 5, column=0, padx=28, pady=(4, 14))

        ctk.CTkLabel(
            card,
            text=f"{BUSINESS.address_line_1} {BUSINESS.address_line_2}  •  Tel: {BUSINESS.contact}",
            font=Theme.font(10),
            text_color=Theme.TEXT_MUTED,
        ).grid(row=row_cursor + 6, column=0, padx=28, pady=(0, 20))

        self.after(60, self.password_entry.focus_set)

    def _submit(self) -> None:
        try:
            user = self.auth_service.authenticate(
                self.username_entry.get(), self.password_entry.get()
            )
        except AuthError as exc:
            self.error_label.configure(text=str(exc))
            return
        self.error_label.configure(text="")
        self.on_login_success(user)


class ChangePasswordDialog(ctk.CTkToplevel):
    """Modal allowing the current user to update their own password securely."""

    def __init__(self, master, auth_service: AuthService, user: User) -> None:
        super().__init__(master)
        self.auth_service = auth_service
        self.user = user

        self.title("Change Password")
        self.geometry("420x340")
        self.resizable(False, False)
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text=f"Change Password ({user.username})",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 10), sticky="w")

        for row_idx, (lbl, attr) in enumerate(
            (
                ("Current Password *", "cur_entry"),
                ("New Password *", "new_entry"),
                ("Confirm New Password *", "confirm_entry"),
            )
        ):
            ctk.CTkLabel(card, text=lbl, font=Theme.font(12, "bold")).grid(
                row=1 + row_idx * 2, column=0, padx=16, pady=(2, 2), sticky="w"
            )
            ent = ctk.CTkEntry(card, height=34, corner_radius=10, show="*")
            ent.grid(row=2 + row_idx * 2, column=0, padx=16, pady=(0, 8), sticky="ew")
            setattr(self, attr, ent)

        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.grid(row=7, column=0, padx=16, pady=(8, 12), sticky="ew")

        ctk.CTkButton(
            btns,
            text="Cancel",
            width=90,
            height=36,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btns,
            text="Update Password",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._save,
        ).pack(side="right")

    def _save(self) -> None:
        if self.new_entry.get() != self.confirm_entry.get():
            messagebox.showerror(
                "Mismatch", "New password and confirmation do not match.", parent=self
            )
            return
        try:
            self.auth_service.change_password(
                self.user.id,
                current_password=self.cur_entry.get(),
                new_password=self.new_entry.get(),
            )
        except AuthError as exc:
            messagebox.showerror("Password Error", str(exc), parent=self)
            return
        messagebox.showinfo("Success", "Password updated successfully.", parent=self)
        self.destroy()


class UserManagementView(ctk.CTkFrame):
    """Admin screen for creating, editing, activating/deactivating, and resetting users."""

    def __init__(
        self,
        master,
        auth_service: AuthService,
        current_user: User,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.auth_service = auth_service
        self.current_user = current_user
        self._users_by_id: dict[int, User] = {}
        self._editing_id: int | None = None
        self._role_var = ctk.StringVar(value="Cashier")
        self._active_var = ctk.BooleanVar(value=True)

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=6)
        self.grid_columnconfigure(1, weight=4)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self,
            text="User Management & Access Security",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        # Left: Users Table
        list_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        list_card.grid(row=1, column=0, padx=(0, 8), sticky="nsew")
        list_card.grid_columnconfigure(0, weight=1)
        list_card.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            list_card,
            text="Registered Accounts",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=14, pady=(12, 8), sticky="w")

        wrap = ctk.CTkFrame(list_card, fg_color="transparent")
        wrap.grid(row=1, column=0, padx=14, pady=(0, 8), sticky="nsew")
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            wrap,
            columns=("id", "username", "full_name", "role", "status", "last_login"),
            show="headings",
            style="Anzish.Treeview",
        )
        for cid, title, w, anc in (
            ("id", "ID", 45, "center"),
            ("username", "Username", 110, "w"),
            ("full_name", "Full Name", 150, "w"),
            ("role", "Role", 80, "center"),
            ("status", "Status", 80, "center"),
            ("last_login", "Last Login", 130, "center"),
        ):
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=w, anchor=anc)
        self.tree.grid(row=0, column=0, sticky="nsew")

        scr = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        scr.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scr.set)

        actions = ctk.CTkFrame(list_card, fg_color="transparent")
        actions.grid(row=2, column=0, padx=14, pady=(4, 14), sticky="ew")

        ctk.CTkButton(
            actions,
            text="Edit User",
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._load_selected_for_edit,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            actions,
            text="Reset Password",
            height=34,
            corner_radius=10,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._reset_password,
        ).pack(side="left")

        # Right: Add / Edit User Form
        form_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        form_card.grid(row=1, column=1, padx=(8, 0), sticky="nsew")
        form_card.grid_columnconfigure(0, weight=1)

        self.form_title = ctk.CTkLabel(
            form_card,
            text="Add New User",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        )
        self.form_title.grid(row=0, column=0, padx=16, pady=(14, 10), sticky="w")

        ctk.CTkLabel(form_card, text="Username *", font=Theme.font(12, "bold")).grid(
            row=1, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.username_entry = ctk.CTkEntry(
            form_card, height=34, corner_radius=10, placeholder_text="e.g., cashier1"
        )
        self.username_entry.grid(row=2, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form_card, text="Full Name *", font=Theme.font(12, "bold")).grid(
            row=3, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        self.fullname_entry = ctk.CTkEntry(
            form_card, height=34, corner_radius=10, placeholder_text="e.g., Sara Ahmed"
        )
        self.fullname_entry.grid(row=4, column=0, padx=16, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(form_card, text="Role *", font=Theme.font(12, "bold")).grid(
            row=5, column=0, padx=16, pady=(2, 2), sticky="w"
        )
        ctk.CTkSegmentedButton(
            form_card,
            values=list(USER_ROLES),
            variable=self._role_var,
            selected_color=Theme.ACCENT_DARK_PINK,
            selected_hover_color=Theme.ACCENT_HOVER,
            unselected_color=Theme.PRIMARY_SOFT_PINK,
            unselected_hover_color=Theme.PRIMARY_PINK,
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=6, column=0, padx=16, pady=(0, 8), sticky="ew")

        self.pw_label = ctk.CTkLabel(
            form_card, text="Password * (min 4 chars)", font=Theme.font(12, "bold")
        )
        self.pw_label.grid(row=7, column=0, padx=16, pady=(2, 2), sticky="w")
        self.pw_entry = ctk.CTkEntry(form_card, height=34, corner_radius=10, show="*")
        self.pw_entry.grid(row=8, column=0, padx=16, pady=(0, 10), sticky="ew")

        ctk.CTkCheckBox(
            form_card,
            text="Account Active",
            variable=self._active_var,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
        ).grid(row=9, column=0, padx=16, pady=(2, 14), sticky="w")

        btns = ctk.CTkFrame(form_card, fg_color="transparent")
        btns.grid(row=10, column=0, padx=16, pady=(0, 14), sticky="ew")

        self.save_btn = ctk.CTkButton(
            btns,
            text="Create User",
            height=38,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._save,
        )
        self.save_btn.pack(side="left", expand=True, fill="x", padx=(0, 6))

        ctk.CTkButton(
            btns,
            text="Clear",
            height=38,
            width=80,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self._reset_form,
        ).pack(side="right")

    def refresh(self) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        self._users_by_id.clear()
        for u in self.auth_service.list_users():
            self._users_by_id[u.id] = u
            self.tree.insert(
                "",
                "end",
                iid=str(u.id),
                values=(
                    u.id,
                    u.username,
                    u.full_name,
                    normalize_role(u.role),
                    "Active" if u.is_active else "Disabled",
                    u.last_login_at.strftime("%Y-%m-%d %I:%M %p")
                    if u.last_login_at
                    else "Never",
                ),
            )

    def _get_selected(self) -> User | None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select User", "Please select a user first.", parent=self)
            return None
        return self._users_by_id.get(int(sel[0]))

    def _load_selected_for_edit(self) -> None:
        u = self._get_selected()
        if u is None:
            return
        self._editing_id = u.id
        self.form_title.configure(text=f"Edit User ({u.username})")
        self.save_btn.configure(text="Update User")
        self.username_entry.configure(state="normal")
        self.username_entry.delete(0, "end")
        self.username_entry.insert(0, u.username)
        self.username_entry.configure(state="disabled")
        self.fullname_entry.delete(0, "end")
        self.fullname_entry.insert(0, u.full_name)
        self._role_var.set(normalize_role(u.role))
        self._active_var.set(bool(u.is_active))
        self.pw_entry.delete(0, "end")
        self.pw_entry.configure(state="disabled")

    def _reset_form(self) -> None:
        self._editing_id = None
        self.form_title.configure(text="Add New User")
        self.save_btn.configure(text="Create User")
        self.username_entry.configure(state="normal")
        self.username_entry.delete(0, "end")
        self.fullname_entry.delete(0, "end")
        self._role_var.set("Cashier")
        self._active_var.set(True)
        self.pw_entry.configure(state="normal")
        self.pw_entry.delete(0, "end")

    def _save(self) -> None:
        try:
            if self._editing_id is None:
                self.auth_service.create_user(
                    username=self.username_entry.get(),
                    full_name=self.fullname_entry.get(),
                    role=self._role_var.get(),
                    password=self.pw_entry.get(),
                    actor=self.current_user,
                )
            else:
                self.auth_service.update_user(
                    self._editing_id,
                    full_name=self.fullname_entry.get(),
                    role=self._role_var.get(),
                    is_active=self._active_var.get(),
                    actor=self.current_user,
                )
        except AuthError as exc:
            messagebox.showerror("User Error", str(exc), parent=self)
            return

        self._reset_form()
        self.refresh()

    def _reset_password(self) -> None:
        u = self._get_selected()
        if u is None:
            return
        dlg = ctk.CTkInputDialog(
            text=f"Enter new password for '{u.username}' (min 4 characters):",
            title="Reset Password",
        )
        new_pw = dlg.get_input()
        if not new_pw:
            return
        try:
            self.auth_service.admin_reset_password(
                actor=self.current_user,
                target_user_id=u.id,
                new_password=new_pw,
            )
        except AuthError as exc:
            messagebox.showerror("Reset Error", str(exc), parent=self)
            return
        messagebox.showinfo("Password Reset", f"Password reset for '{u.username}'.", parent=self)
