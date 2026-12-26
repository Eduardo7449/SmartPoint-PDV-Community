import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
# A importação agora é do api_client, não mais do firestore_service
from api_client import ApiClient

import customtkinter as ctk

class CategoryManagementPanel(ctk.CTkFrame):
    # O construtor agora recebe 'api_client'
    def __init__(self, parent, api_client: ApiClient, **kwargs):
        super().__init__(parent, **kwargs)
        # A referência agora é para o api_client
        self.api_client = api_client
        self.parent_app = parent

        self.configure(fg_color="#f3f4f6")
        self.current_category_id = None

        # --- Interface Gráfica (sem grandes alterações) ---
        ctk.CTkLabel(self, text="Gerenciamento de Categorias", font=("Helvetica", 18, "bold"), text_color="#111827").pack(pady=20)

        input_frame = ctk.CTkFrame(self, fg_color="white")
        input_frame.pack(fill="x", padx=20, pady=(0, 4))
        ctk.CTkLabel(input_frame, text="Nome da Categoria", font=("Helvetica", 12, "bold"), text_color="#111827").grid(row=0, column=0, padx=5, pady=8, sticky="w")
        self.name_entry = ctk.CTkEntry(input_frame)
        self.name_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        input_frame.columnconfigure(1, weight=1)

        buttons_frame = ctk.CTkFrame(self, fg_color="white")
        buttons_frame.pack(fill="x", padx=20)
        self.add_button = ctk.CTkButton(buttons_frame, text="Adicionar Nova", command=self.add_category, fg_color="#2563eb", text_color="white")
        self.add_button.pack(side="left", padx=5, ipadx=5, ipady=2)
        self.save_button = ctk.CTkButton(buttons_frame, text="Salvar Alterações", command=self.save_category_changes, fg_color="#16a34a", text_color="white", state="disabled")
        self.save_button.pack(side="left", padx=5, ipadx=5, ipady=2)
        self.delete_button = ctk.CTkButton(buttons_frame, text="Excluir Selecionada", command=self.delete_selected_category, fg_color="#dc2626", text_color="white", state="disabled")
        self.delete_button.pack(side="left", padx=5, ipadx=5, ipady=2)
        self.clear_button = ctk.CTkButton(buttons_frame, text="Limpar Campos", command=self.clear_fields, fg_color="#6b7280", text_color="white")
        self.clear_button.pack(side="left", padx=5, ipadx=5, ipady=2)

        tree_frame = ctk.CTkFrame(self, fg_color="white")
        tree_frame.pack(fill="both", expand=True)
        self.tree_scroll = ttk.Scrollbar(tree_frame)
        self.tree_scroll.pack(side="right", fill="y")
        # Treeview de categorias sempre em modo claro (estilo dedicado)
        self.category_tree = ttk.Treeview(
            tree_frame,
            columns=("id", "name"),
            show="headings",
            yscrollcommand=self.tree_scroll.set,
            style="Categories.Treeview",
        )
        self.tree_scroll.config(command=self.category_tree.yview)
        self.category_tree.heading("id", text="ID")
        self.category_tree.heading("name", text="Nome da Categoria")
        self.category_tree.column("id", width=100, anchor="w")
        self.category_tree.column("name", width=300, anchor="w")
        self.category_tree.pack(fill="both", expand=True)
        self.category_tree.bind("<<TreeviewSelect>>", self.on_category_select)

        style = ttk.Style(self)
        # Estilo específico para manter a Treeview de categorias sempre clara,
        # independente do tema global (light/dark) do CustomTkinter.
        style.configure(
            "Categories.Treeview",
            background="white",
            fieldbackground="white",
            foreground="#111827",
            rowheight=24,
        )
        style.map(
            "Categories.Treeview",
            background=[("selected", "#2563eb")],
            foreground=[("selected", "white")],
        )
        style.configure(
            "Categories.Treeview.Heading",
            background="#e5e7eb",
            foreground="#111827",
            font=("Helvetica", 10, "bold"),
        )
        # Estilos legados de ttk.Button (não usados aqui, mas mantidos para compatibilidade)
        style.configure(
            "Accent.TButton",
            foreground="white",
            background="#007bff",
            font=("Arial", 10, "bold"),
        )
        style.map("Accent.TButton", background=[("active", "#0056b3")])
        style.configure(
            "Danger.TButton",
            foreground="white",
            background="#dc3545",
            font=("Arial", 10, "bold"),
        )
        style.map("Danger.TButton", background=[("active", "#c82333")])

        self.load_categories()

    def load_categories(self):
        """Carrega as categorias usando a chamada de API."""
        for item in self.category_tree.get_children():
            self.category_tree.delete(item)

        # A chamada agora é para o self.api_client
        categories = self.api_client.get_categories()
        if categories:
            for category in categories:
                self.category_tree.insert("", "end", values=(category["id"], category["name"]))
        self.clear_fields()

    def add_category(self):
        """Adiciona uma categoria usando a chamada de API."""
        name = self.name_entry.get().strip()
        if not name:
            messagebox.showerror("Erro", "O nome da categoria não pode estar vazio.")
            return

        category_data = {"name": name}
        # A chamada agora é para o self.api_client
        new_category = self.api_client.add_category(category_data)
        if new_category and "error" not in new_category:
            messagebox.showinfo("Sucesso", f"Categoria '{name}' adicionada com sucesso!")
            self.load_categories()
        else:
            messagebox.showerror("Erro", "Falha ao adicionar categoria.")

    def on_category_select(self, event=None):
        selected_item = self.category_tree.selection()
        if selected_item:
            item_values = self.category_tree.item(selected_item, "values")
            self.current_category_id = item_values[0]
            self.name_entry.delete(0, tk.END); self.name_entry.insert(0, item_values[1])
            self.save_button.configure(state="normal")
            self.delete_button.configure(state="normal")
            self.add_button.configure(state="disabled")
        else:
            self.clear_fields()

    def save_category_changes(self):
        """Salva as alterações de uma categoria usando a chamada de API."""
        if not self.current_category_id: return
        name = self.name_entry.get().strip()
        if not name:
            messagebox.showerror("Erro", "O nome da categoria não pode estar vazio.")
            return

        updated_data = {"name": name}
        # A chamada agora é para o self.api_client
        result = self.api_client.update_category(self.current_category_id, updated_data)
        if result:
            messagebox.showinfo("Sucesso", f"Categoria '{name}' atualizada com sucesso!")
            self.load_categories()
        else:
            messagebox.showerror("Erro", "Falha ao atualizar categoria.")

    def delete_selected_category(self):
        """Exclui uma categoria usando a chamada de API."""
        if not self.current_category_id: return

        category_name = self.name_entry.get()
        if messagebox.askyesno("Confirmar Exclusão", f"Tem certeza que deseja excluir a categoria '{category_name}'?"):
            # A chamada agora é para o self.api_client
            result = self.api_client.delete_category(self.current_category_id)
            if result:
                messagebox.showinfo("Sucesso", f"Categoria '{category_name}' excluída com sucesso!")
                self.load_categories()
            else:
                messagebox.showerror("Erro", "Falha ao excluir categoria.")

    def clear_fields(self):
        self.name_entry.delete(0, tk.END)
        self.current_category_id = None
        if self.category_tree.selection(): self.category_tree.selection_remove(self.category_tree.selection())
        self.save_button.configure(state="disabled")
        self.delete_button.configure(state="disabled")
        self.add_button.configure(state="normal")
        self.name_entry.focus()


if __name__ == '__main__':
    # Bloco de teste atualizado para usar um 'MockApiClient'
    class MockApiClient:
        def __init__(self):
            self.categories = [
                {"id": "cat1", "name": "Bebidas"}, {"id": "cat2", "name": "Lanches"}, {"id": "cat3", "name": "Sobremesas"}
            ]
            self.next_id = 4
        def get_categories(self): return self.categories
        def add_category(self, data):
            new_cat = {"id": f"cat{self.next_id}", **data}; self.categories.append(new_cat); self.next_id += 1; return new_cat
        def update_category(self, cat_id, data):
            for cat in self.categories:
                if cat["id"] == cat_id: cat.update(data); return True
            return False
        def delete_category(self, cat_id):
            initial_len = len(self.categories); self.categories = [c for c in self.categories if c["id"] != cat_id]; return len(self.categories) < initial_len

    ctk.set_appearance_mode("light")
    root = ctk.CTk()
    root.title("Teste Gerenciamento de Categorias (com Mock API)")
    root.geometry("700x500")

    mock_api = MockApiClient()
    panel = CategoryManagementPanel(root, mock_api)
    panel.pack(fill="both", expand=True)
    root.mainloop()
