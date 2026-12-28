"""Category management view with add, edit, and safe delete/reassignment."""

from __future__ import annotations

from tkinter import messagebox, ttk

import customtkinter as ctk

from modules.categories.service import CategoryError, CategoryService, CategorySummary
from ui.theme import Theme, configure_treeview_style


class ReassignCategoryDialog(ctk.CTkToplevel):
    """Prompts user to select a target category before deleting an in-use category."""

    def __init__(
        self,
        master,
        source_category: CategorySummary,
        target_categories: list[CategorySummary],
    ) -> None:
        super().__init__(master)
        self.source_category = source_category
        self.target_categories = target_categories
        self.selected_target_id: int | None = None

        self.title("Reassign Products & Delete Category")
        self.geometry("440x240")
        self.resizable(False, False)
        self.configure(fg_color=Theme.APP_BG)
        self.transient(master)
        self.grab_set()

        self._name_to_id = {c.name: c.id for c in target_categories}
        self._choice_var = ctk.StringVar(value=target_categories[0].name)

        self._build_ui()

    def _build_ui(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)

        ctk.CTkLabel(
            card,
            text=f"'{self.source_category.name}' has {self.source_category.product_count} product(s).",
            font=Theme.font(14, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).pack(padx=16, pady=(16, 4), anchor="w")

        ctk.CTkLabel(
            card,
            text="Select a category to reassign those products to before deleting:",
            font=Theme.font(12),
            text_color=Theme.TEXT_MUTED,
            wraplength=380,
            justify="left",
        ).pack(padx=16, pady=(0, 12), anchor="w")

        ctk.CTkOptionMenu(
            card,
            values=list(self._name_to_id.keys()),
            variable=self._choice_var,
            fg_color=Theme.PRIMARY_SOFT_PINK,
            button_color=Theme.ACCENT_DARK_PINK,
            button_hover_color=Theme.ACCENT_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            height=36,
            corner_radius=10,
        ).pack(fill="x", padx=16, pady=(0, 18))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(0, 14))

        ctk.CTkButton(
            btn_row,
            text="Cancel",
            height=36,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btn_row,
            text="Reassign & Delete",
            height=36,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(12, "bold"),
            command=self._confirm,
        ).pack(side="right")

    def _confirm(self) -> None:
        self.selected_target_id = self._name_to_id[self._choice_var.get()]
        self.destroy()


class CategoriesView(ctk.CTkFrame):
    """Screen for viewing, adding, editing, and safely deleting product categories."""

    def __init__(
        self,
        master,
        category_service: CategoryService,
        on_data_changed=None,
        **kwargs,
    ) -> None:
        super().__init__(master, fg_color="transparent", **kwargs)
        self.category_service = category_service
        self.on_data_changed = on_data_changed

        self._categories_by_id: dict[int, CategorySummary] = {}
        self._editing_id: int | None = None

        configure_treeview_style(self)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=7)
        self.grid_columnconfigure(1, weight=4)
        self.grid_rowconfigure(1, weight=1)

        # Header
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        top_bar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_bar,
            text="Product Categories",
            font=Theme.font(22, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=0, column=0, sticky="w")

        # Left: Category List Table
        list_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        list_card.grid(row=1, column=0, padx=(0, 10), sticky="nsew")
        list_card.grid_columnconfigure(0, weight=1)
        list_card.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            list_card,
            text="All Categories",
            font=Theme.font(15, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        ).grid(row=0, column=0, padx=16, pady=(14, 8), sticky="w")

        tree_wrap = ctk.CTkFrame(list_card, fg_color="transparent")
        tree_wrap.grid(row=1, column=0, padx=14, pady=(0, 10), sticky="nsew")
        tree_wrap.grid_columnconfigure(0, weight=1)
        tree_wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            tree_wrap,
            columns=("id", "name", "description", "count"),
            show="headings",
            style="Anzish.Treeview",
        )
        self.tree.heading("id", text="ID")
        self.tree.heading("name", text="Category Name")
        self.tree.heading("description", text="Description")
        self.tree.heading("count", text="Products")
        self.tree.column("id", width=55, anchor="center")
        self.tree.column("name", width=180, anchor="w")
        self.tree.column("description", width=250, anchor="w")
        self.tree.column("count", width=85, anchor="center")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        scroll = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)

        table_actions = ctk.CTkFrame(list_card, fg_color="transparent")
        table_actions.grid(row=2, column=0, padx=14, pady=(0, 14), sticky="ew")

        ctk.CTkButton(
            table_actions,
            text="Edit Selected",
            height=36,
            corner_radius=10,
            fg_color=Theme.PRIMARY_PINK,
            hover_color=Theme.PRIMARY_PINK_HOVER,
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._load_selected_for_edit,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            table_actions,
            text="Delete Selected",
            height=36,
            corner_radius=10,
            fg_color=Theme.DANGER_BG,
            hover_color="#FFCDD2",
            text_color=Theme.DANGER_FG,
            font=Theme.font(12, "bold"),
            command=self._delete_selected,
        ).pack(side="left")

        # Right: Add / Edit Form Card
        form_card = ctk.CTkFrame(
            self,
            fg_color=Theme.SECONDARY_WHITE,
            corner_radius=14,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        form_card.grid(row=1, column=1, padx=(10, 0), sticky="nsew")
        form_card.grid_columnconfigure(0, weight=1)

        self.form_title = ctk.CTkLabel(
            form_card,
            text="Add New Category",
            font=Theme.font(16, "bold"),
            text_color=Theme.ACCENT_DARK_PINK,
        )
        self.form_title.grid(row=0, column=0, padx=18, pady=(16, 12), sticky="w")

        ctk.CTkLabel(
            form_card,
            text="Category Name *",
            font=Theme.font(12, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=1, column=0, padx=18, pady=(4, 4), sticky="w")

        self.name_entry = ctk.CTkEntry(
            form_card,
            height=38,
            corner_radius=10,
            placeholder_text="e.g., Hair Serums",
            border_color=Theme.BORDER_SOFT,
        )
        self.name_entry.grid(row=2, column=0, padx=18, pady=(0, 12), sticky="ew")

        ctk.CTkLabel(
            form_card,
            text="Description (optional)",
            font=Theme.font(12, "bold"),
            text_color=Theme.TEXT_DARK_GRAY,
        ).grid(row=3, column=0, padx=18, pady=(4, 4), sticky="w")

        self.desc_entry = ctk.CTkTextbox(
            form_card,
            height=90,
            corner_radius=10,
            border_width=1,
            border_color=Theme.BORDER_SOFT,
        )
        self.desc_entry.grid(row=4, column=0, padx=18, pady=(0, 16), sticky="ew")

        form_btns = ctk.CTkFrame(form_card, fg_color="transparent")
        form_btns.grid(row=5, column=0, padx=18, pady=(0, 16), sticky="ew")

        self.save_btn = ctk.CTkButton(
            form_btns,
            text="Save Category",
            height=40,
            corner_radius=10,
            fg_color=Theme.ACCENT_DARK_PINK,
            hover_color=Theme.ACCENT_HOVER,
            font=Theme.font(13, "bold"),
            command=self._save_category,
        )
        self.save_btn.pack(side="left", expand=True, fill="x", padx=(0, 6))

        ctk.CTkButton(
            form_btns,
            text="Clear",
            height=40,
            width=85,
            corner_radius=10,
            fg_color="#EDE7EA",
            hover_color="#DCD2D7",
            text_color=Theme.TEXT_DARK_GRAY,
            font=Theme.font(12, "bold"),
            command=self._reset_form,
        ).pack(side="right")

    def refresh(self) -> None:
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)
        self._categories_by_id.clear()

        categories = self.category_service.list_categories()
        for cat in categories:
            self._categories_by_id[cat.id] = cat
            self.tree.insert(
                "",
                "end",
                iid=str(cat.id),
                values=(cat.id, cat.name, cat.description or "-", cat.product_count),
            )

    def _on_select(self, _event) -> None:
        pass

    def _get_selected_category(self) -> CategorySummary | None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select Category", "Please select a category first.", parent=self)
            return None
        return self._categories_by_id.get(int(sel[0]))

    def _load_selected_for_edit(self) -> None:
        cat = self._get_selected_category()
        if cat is None:
            return
        self._editing_id = cat.id
        self.form_title.configure(text=f"Edit Category #{cat.id}")
        self.save_btn.configure(text="Update Category")
        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, cat.name)
        self.desc_entry.delete("1.0", "end")
        if cat.description:
            self.desc_entry.insert("1.0", cat.description)

    def _reset_form(self) -> None:
        self._editing_id = None
        self.form_title.configure(text="Add New Category")
        self.save_btn.configure(text="Save Category")
        self.name_entry.delete(0, "end")
        self.desc_entry.delete("1.0", "end")

    def _save_category(self) -> None:
        name = self.name_entry.get()
        desc = self.desc_entry.get("1.0", "end").strip()
        try:
            if self._editing_id is None:
                self.category_service.create_category(name=name, description=desc)
                messagebox.showinfo(
                    "Category Added", f"Category '{name.strip()}' has been created.", parent=self
                )
            else:
                self.category_service.update_category(
                    category_id=self._editing_id, name=name, description=desc
                )
                messagebox.showinfo(
                    "Category Updated", f"Category '{name.strip()}' has been updated.", parent=self
                )
        except CategoryError as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self)
            return

        self._reset_form()
        self.refresh()
        if self.on_data_changed:
            self.on_data_changed()

    def _delete_selected(self) -> None:
        cat = self._get_selected_category()
        if cat is None:
            return

        reassign_to_id: int | None = None
        if cat.product_count > 0:
            others = [c for c in self._categories_by_id.values() if c.id != cat.id]
            if not others:
                messagebox.showerror(
                    "Cannot Delete",
                    "This is the only category left and it has products assigned to it.",
                    parent=self,
                )
                return
            dlg = ReassignCategoryDialog(self, cat, others)
            self.wait_window(dlg)
            if dlg.selected_target_id is None:
                return
            reassign_to_id = dlg.selected_target_id
        else:
            confirmed = messagebox.askyesno(
                "Confirm Delete",
                f"Are you sure you want to delete category '{cat.name}'?",
                parent=self,
            )
            if not confirmed:
                return

        try:
            self.category_service.delete_category(cat.id, reassign_to_id=reassign_to_id)
        except CategoryError as exc:
            messagebox.showerror("Delete Error", str(exc), parent=self)
            return

        if self._editing_id == cat.id:
            self._reset_form()
        self.refresh()
        if self.on_data_changed:
            self.on_data_changed()
