import tkinter as tk
from tkinter import ttk, messagebox

import customtkinter as ctk

from api_client import ApiClient


class CollectionManagementPanel(ctk.CTkFrame):
    def __init__(self, parent, api_client: ApiClient, **kwargs):
        super().__init__(parent, **kwargs)
        self.api_client = api_client
        self.current_collection_id = None
        self.all_products = []
        self.filtered_products = []
        self.product_map = {}
        self.selected_products = []
        self.collections_cache = {}

        self.configure(fg_color="#f3f4f6")

        header_frame = ctk.CTkFrame(self, fg_color="#f3f4f6")
        header_frame.pack(fill="x", padx=20, pady=(16, 6))
        ctk.CTkLabel(
            header_frame,
            text="Gerenciamento de Coleções",
            font=("Helvetica", 18, "bold"),
            text_color="#111827",
        ).pack(side="left")

        status_frame = ctk.CTkFrame(self, fg_color="white")
        status_frame.pack(fill="x", padx=20, pady=(0, 8))
        status_frame.columnconfigure(0, weight=1)
        status_frame.columnconfigure(1, weight=1)
        self.collection_status_label = ctk.CTkLabel(
            status_frame,
            text="Modo: nova coleção",
            text_color="#6b7280",
        )
        self.collection_status_label.grid(row=0, column=0, sticky="w", padx=10, pady=(8, 2))
        self.collections_count_label = ctk.CTkLabel(
            status_frame,
            text="Coleções cadastradas: 0",
            text_color="#111827",
        )
        self.collections_count_label.grid(row=0, column=1, sticky="e", padx=10, pady=(8, 2))
        self.linked_count_label = ctk.CTkLabel(
            status_frame,
            text="Produtos vinculados: 0",
            text_color="#111827",
        )
        self.linked_count_label.grid(row=1, column=0, sticky="w", padx=10, pady=(0, 8))
        self.collections_hint_label = ctk.CTkLabel(
            status_frame,
            text="Dica: clique em uma coleção para editar",
            text_color="#6b7280",
        )
        self.collections_hint_label.grid(row=1, column=1, sticky="e", padx=10, pady=(0, 8))

        input_frame = ctk.CTkFrame(self, fg_color="white")
        input_frame.pack(fill="x", padx=20, pady=(0, 8))
        input_frame.columnconfigure(1, weight=1)
        ctk.CTkLabel(
            input_frame,
            text="Dados da coleção",
            font=("Helvetica", 12, "bold"),
            text_color="#111827",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=5, pady=(10, 4))

        ctk.CTkLabel(
            input_frame,
            text="Título da Coleção",
            font=("Helvetica", 12, "bold"),
            text_color="#111827",
        ).grid(row=1, column=0, padx=5, pady=6, sticky="w")
        self.title_entry = ctk.CTkEntry(input_frame)
        self.title_entry.grid(row=1, column=1, padx=5, pady=6, sticky="ew")

        ctk.CTkLabel(
            input_frame,
            text="Subtítulo",
            font=("Helvetica", 12, "bold"),
            text_color="#111827",
        ).grid(row=2, column=0, padx=5, pady=6, sticky="w")
        self.subtitle_entry = ctk.CTkEntry(input_frame)
        self.subtitle_entry.grid(row=2, column=1, padx=5, pady=6, sticky="ew")

        products_frame = ctk.CTkFrame(self, fg_color="white")
        products_frame.pack(fill="x", padx=20, pady=(0, 8))
        products_frame.columnconfigure(0, weight=1)
        products_frame.columnconfigure(1, weight=1)
        ctk.CTkLabel(
            products_frame,
            text="Produtos da coleção",
            font=("Helvetica", 12, "bold"),
            text_color="#111827",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(10, 4))

        left_panel = ctk.CTkFrame(products_frame, fg_color="white")
        left_panel.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(0, 10))
        right_panel = ctk.CTkFrame(products_frame, fg_color="white")
        right_panel.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(0, 10))

        ctk.CTkLabel(left_panel, text="Produtos disponíveis", text_color="#111827").pack(anchor="w")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self._refresh_available_products)
        self.search_entry = ctk.CTkEntry(
            left_panel,
            textvariable=self.search_var,
            placeholder_text="Buscar produto...",
        )
        self.search_entry.pack(fill="x", pady=(4, 6))

        self.available_products_listbox = tk.Listbox(left_panel, height=9, exportselection=False)
        self.available_products_listbox.pack(fill="both", expand=True)
        self.available_products_listbox.bind(
            "<Double-Button-1>", lambda _e: self.add_product_to_collection()
        )
        ctk.CTkButton(
            left_panel,
            text="Adicionar à coleção",
            command=self.add_product_to_collection,
            fg_color="#2563eb",
            text_color="white",
        ).pack(pady=(6, 0))

        self.linked_header_label = ctk.CTkLabel(
            right_panel, text="Produtos vinculados (0)", text_color="#111827"
        )
        self.linked_header_label.pack(anchor="w")
        self.products_tree = ttk.Treeview(
            right_panel,
            columns=("id", "name"),
            show="headings",
            height=8,
            style="Collections.Treeview",
        )
        self.products_tree.heading("id", text="ID")
        self.products_tree.heading("name", text="Nome do Produto")
        self.products_tree.column("id", width=80, anchor="w")
        self.products_tree.column("name", width=260, anchor="w")
        self.products_tree.pack(fill="both", expand=True, pady=(4, 6))
        self.products_tree.bind(
            "<Double-Button-1>", lambda _e: self.remove_selected_product()
        )
        ctk.CTkButton(
            right_panel,
            text="Remover selecionado",
            command=self.remove_selected_product,
            fg_color="#6b7280",
            text_color="white",
        ).pack()

        buttons_frame = ctk.CTkFrame(self, fg_color="white")
        buttons_frame.pack(fill="x", padx=20, pady=(0, 8))
        self.add_button = ctk.CTkButton(
            buttons_frame,
            text="Adicionar Nova",
            command=self.add_collection,
            fg_color="#2563eb",
            text_color="white",
        )
        self.add_button.pack(side="left", padx=5, ipadx=5, ipady=2)
        self.save_button = ctk.CTkButton(
            buttons_frame,
            text="Salvar Alterações",
            command=self.save_collection_changes,
            fg_color="#16a34a",
            text_color="white",
            state="disabled",
        )
        self.save_button.pack(side="left", padx=5, ipadx=5, ipady=2)
        self.delete_button = ctk.CTkButton(
            buttons_frame,
            text="Excluir Selecionada",
            command=self.delete_selected_collection,
            fg_color="#dc2626",
            text_color="white",
            state="disabled",
        )
        self.delete_button.pack(side="left", padx=5, ipadx=5, ipady=2)
        self.clear_button = ctk.CTkButton(
            buttons_frame,
            text="Limpar Campos",
            command=self.clear_fields,
            fg_color="#6b7280",
            text_color="white",
        )
        self.clear_button.pack(side="left", padx=5, ipadx=5, ipady=2)

        tree_frame = ctk.CTkFrame(self, fg_color="white")
        tree_frame.pack(fill="both", expand=True, padx=20, pady=(0, 12))
        self.collections_header_label = ctk.CTkLabel(
            tree_frame,
            text="Coleções cadastradas (0)",
            font=("Helvetica", 12, "bold"),
            text_color="#111827",
        )
        self.collections_header_label.pack(anchor="w", padx=10, pady=(10, 4))
        tree_container = ctk.CTkFrame(tree_frame, fg_color="white")
        tree_container.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        tree_scroll = ttk.Scrollbar(tree_container)
        tree_scroll.pack(side="right", fill="y")
        self.collection_tree = ttk.Treeview(
            tree_container,
            columns=("id", "title", "subtitle", "count"),
            show="headings",
            yscrollcommand=tree_scroll.set,
            style="Collections.Treeview",
        )
        tree_scroll.config(command=self.collection_tree.yview)
        self.collection_tree.heading("id", text="ID")
        self.collection_tree.heading("title", text="Título")
        self.collection_tree.heading("subtitle", text="Subtítulo")
        self.collection_tree.heading("count", text="Produtos")
        self.collection_tree.column("id", width=90, anchor="w")
        self.collection_tree.column("title", width=220, anchor="w")
        self.collection_tree.column("subtitle", width=320, anchor="w")
        self.collection_tree.column("count", width=80, anchor="center")
        self.collection_tree.pack(fill="both", expand=True)
        self.collection_tree.bind("<<TreeviewSelect>>", self.on_collection_select)
        self.collections_empty_label = ctk.CTkLabel(
            tree_frame,
            text="Nenhuma coleção cadastrada ainda.",
            text_color="#6b7280",
        )
        self.collections_empty_label.pack(anchor="w", padx=10, pady=(0, 10))

        style = ttk.Style(self)
        style.configure(
            "Collections.Treeview",
            background="white",
            fieldbackground="white",
            foreground="#111827",
            rowheight=24,
        )
        style.map(
            "Collections.Treeview",
            background=[("selected", "#2563eb")],
            foreground=[("selected", "white")],
        )
        style.configure(
            "Collections.Treeview.Heading",
            background="#e5e7eb",
            foreground="#111827",
            font=("Helvetica", 10, "bold"),
        )

        self.load_products()
        self.load_collections()

    def load_products(self):
        products = self.api_client.get_products() or []
        self.all_products = sorted(products, key=lambda p: (p.get("name") or "").lower())
        self.product_map = {str(p.get("id")): (p.get("name") or "") for p in self.all_products}
        self._refresh_available_products()

    def _refresh_available_products(self, *_args):
        term = (self.search_var.get() or "").strip().lower()
        self.filtered_products = [
            p for p in self.all_products if term in (p.get("name") or "").lower()
        ]
        self.available_products_listbox.delete(0, tk.END)
        for product in self.filtered_products:
            label = f"{product.get('name', 'Sem nome')} [{product.get('id', '')}]"
            self.available_products_listbox.insert(tk.END, label)

    def add_product_to_collection(self):
        selected = self.available_products_listbox.curselection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione um produto para adicionar.")
            return
        product = self.filtered_products[selected[0]]
        product_id = str(product.get("id"))
        if any(p["id"] == product_id for p in self.selected_products):
            messagebox.showinfo("Info", "Este produto já está na coleção.")
            return
        self.selected_products.append({"id": product_id, "name": product.get("name", "")})
        self._refresh_selected_products()

    def remove_selected_product(self):
        selected = self.products_tree.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione um produto para remover.")
            return
        values = self.products_tree.item(selected[0], "values")
        product_id = str(values[0])
        self.selected_products = [p for p in self.selected_products if p["id"] != product_id]
        self._refresh_selected_products()

    def _refresh_selected_products(self):
        for item in self.products_tree.get_children():
            self.products_tree.delete(item)
        for product in self.selected_products:
            self.products_tree.insert("", "end", values=(product["id"], product["name"]))
        linked_count = len(self.selected_products)
        self.linked_header_label.configure(text=f"Produtos vinculados ({linked_count})")
        self.linked_count_label.configure(text=f"Produtos vinculados: {linked_count}")

    def load_collections(self):
        for item in self.collection_tree.get_children():
            self.collection_tree.delete(item)
        collections = self.api_client.get_collections() or []
        self.collections_cache = {c.get("id"): c for c in collections}
        for collection in collections:
            product_ids = collection.get("productIds") or []
            self.collection_tree.insert(
                "",
                "end",
                values=(
                    collection.get("id"),
                    collection.get("title", ""),
                    collection.get("subtitle", ""),
                    len(product_ids),
                ),
            )
        self._update_collections_count(len(collections))
        if collections:
            self.collections_empty_label.pack_forget()
        else:
            self.collections_empty_label.pack(anchor="w", padx=10, pady=(0, 10))
        self.clear_fields()

    def on_collection_select(self, _event=None):
        selected_item = self.collection_tree.selection()
        if not selected_item:
            self.clear_fields()
            return
        values = self.collection_tree.item(selected_item, "values")
        collection_id = values[0]
        collection_data = self.collections_cache.get(collection_id) or {}
        self.current_collection_id = collection_id

        self.title_entry.delete(0, tk.END)
        self.title_entry.insert(0, collection_data.get("title", ""))
        self.subtitle_entry.delete(0, tk.END)
        self.subtitle_entry.insert(0, collection_data.get("subtitle", ""))

        product_ids = [str(pid) for pid in (collection_data.get("productIds") or [])]
        self.selected_products = []
        for pid in product_ids:
            name = self.product_map.get(pid) or "Produto removido"
            self.selected_products.append({"id": pid, "name": name})
        self._refresh_selected_products()

        self.save_button.configure(state="normal")
        self.delete_button.configure(state="normal")
        self.add_button.configure(state="disabled")
        self._set_status(f"Editando: {collection_data.get('title', 'Coleção')}")

    def add_collection(self):
        title = self.title_entry.get().strip()
        if not title:
            messagebox.showerror("Erro", "O título da coleção é obrigatório.")
            return
        payload = {
            "title": title,
            "subtitle": self.subtitle_entry.get().strip(),
            "productIds": [p["id"] for p in self.selected_products],
        }
        new_collection = self.api_client.add_collection(payload)
        if new_collection and "error" not in new_collection:
            messagebox.showinfo("Sucesso", f"Coleção '{title}' adicionada com sucesso!")
            self.load_collections()
        else:
            messagebox.showerror("Erro", "Falha ao adicionar coleção.")

    def save_collection_changes(self):
        if not self.current_collection_id:
            return
        title = self.title_entry.get().strip()
        if not title:
            messagebox.showerror("Erro", "O título da coleção é obrigatório.")
            return
        payload = {
            "title": title,
            "subtitle": self.subtitle_entry.get().strip(),
            "productIds": [p["id"] for p in self.selected_products],
        }
        result = self.api_client.update_collection(self.current_collection_id, payload)
        if result:
            messagebox.showinfo("Sucesso", f"Coleção '{title}' atualizada com sucesso!")
            self.load_collections()
        else:
            messagebox.showerror("Erro", "Falha ao atualizar coleção.")

    def delete_selected_collection(self):
        if not self.current_collection_id:
            return
        collection_title = self.title_entry.get().strip()
        if messagebox.askyesno(
            "Confirmar Exclusão",
            f"Tem certeza que deseja excluir a coleção '{collection_title}'?",
        ):
            result = self.api_client.delete_collection(self.current_collection_id)
            if result:
                messagebox.showinfo(
                    "Sucesso", f"Coleção '{collection_title}' excluída com sucesso!"
                )
                self.load_collections()
            else:
                messagebox.showerror("Erro", "Falha ao excluir coleção.")

    def clear_fields(self):
        self.title_entry.delete(0, tk.END)
        self.subtitle_entry.delete(0, tk.END)
        self.current_collection_id = None
        self.selected_products = []
        self._refresh_selected_products()
        if self.collection_tree.selection():
            self.collection_tree.selection_remove(self.collection_tree.selection())
        self.save_button.configure(state="disabled")
        self.delete_button.configure(state="disabled")
        self.add_button.configure(state="normal")
        self.title_entry.focus()
        self._set_status("Modo: nova coleção")

    def _set_status(self, text):
        self.collection_status_label.configure(text=text)

    def _update_collections_count(self, count):
        self.collections_count_label.configure(text=f"Coleções cadastradas: {count}")
        self.collections_header_label.configure(text=f"Coleções cadastradas ({count})")
