import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, List, Optional

import customtkinter as ctk

class ModernDialog:
    """Diálogos personalizados com design moderno"""

    @staticmethod
    def ask_string(
        title: str,
        prompt: str,
        initial_value: str = "",
        parent: Optional[tk.Widget] = None,
    ) -> Optional[str]:
        # Descobre a janela pai (para comportamento de modal real)
        owner = None
        if parent is not None:
            try:
                owner = parent.winfo_toplevel()
            except Exception:
                owner = parent

        dialog = ctk.CTkToplevel(master=owner)
        dialog.title(title)
        dialog.resizable(False, False)
        dialog.configure(fg_color="#f8f9fa")

        width, height = 400, 200
        dialog.update_idletasks()
        if owner is not None:
            try:
                ow, oh = owner.winfo_width(), owner.winfo_height()
                ox, oy = owner.winfo_rootx(), owner.winfo_rooty()
                if ow > 0 and oh > 0:
                    x = ox + (ow - width) // 2
                    y = oy + (oh - height) // 2
                else:
                    x = (dialog.winfo_screenwidth() // 2) - (width // 2)
                    y = (dialog.winfo_screenheight() // 2) - (height // 2)
            except Exception:
                x = (dialog.winfo_screenwidth() // 2) - (width // 2)
                y = (dialog.winfo_screenheight() // 2) - (height // 2)
        else:
            x = (dialog.winfo_screenwidth() // 2) - (width // 2)
            y = (dialog.winfo_screenheight() // 2) - (height // 2)

        dialog.geometry(f"{width}x{height}+{x}+{y}")
        if owner is not None:
            try:
                dialog.transient(owner)
            except Exception:
                pass
        try:
            dialog.grab_set()
        except Exception:
            pass
        try:
            dialog.lift()
            dialog.focus_force()
        except Exception:
            pass

        result: Optional[str] = None

        # Frame principal
        main_frame = ctk.CTkFrame(dialog, fg_color="#f8f9fa")
        main_frame.pack(fill="both", expand=True, padx=30, pady=20)

        # Título
        title_label = ctk.CTkLabel(
            main_frame,
            text=title,
            font=("Segoe UI", 14, "bold"),
            text_color="#2c3e50",
        )
        title_label.pack(pady=(0, 15))

        # Prompt
        prompt_label = ctk.CTkLabel(
            main_frame,
            text=prompt,
            font=("Segoe UI", 10),
            text_color="#5a6c7d",
        )
        prompt_label.pack(pady=(0, 10))

        # Entry com estilo moderno
        entry_var = tk.StringVar(value=initial_value)
        entry = ctk.CTkEntry(
            main_frame,
            textvariable=entry_var,
            font=("Segoe UI", 11),
            width=260,
        )
        entry.pack(pady=(0, 20))
        entry.focus_set()
        entry.select_range(0, tk.END)

        # Botões
        button_frame = ctk.CTkFrame(main_frame, fg_color="#f8f9fa")
        button_frame.pack()

        def on_ok():
            nonlocal result
            result = entry_var.get().strip()
            dialog.destroy()

        def on_cancel():
            dialog.destroy()

        ok_btn = ctk.CTkButton(
            button_frame,
            text="OK",
            command=on_ok,
            fg_color="#3498db",
            hover_color="#2980b9",
            text_color="white",
            font=("Segoe UI", 9, "bold"),
            width=100,
        )
        ok_btn.pack(side="left", padx=(0, 10))

        cancel_btn = ctk.CTkButton(
            button_frame,
            text="Cancelar",
            command=on_cancel,
            fg_color="#95a5a6",
            hover_color="#7f8c8d",
            text_color="white",
            font=("Segoe UI", 9),
            width=100,
        )
        cancel_btn.pack(side="left")

        dialog.bind("<Return>", lambda e: on_ok())
        dialog.bind("<Escape>", lambda e: on_cancel())

        dialog.wait_window()
        return result if result else None

    @staticmethod
    def ask_float(
        title: str,
        prompt: str,
        initial_value: float = 0.0,
        min_value: float = 0,
        parent: Optional[tk.Widget] = None,
    ) -> Optional[float]:
        while True:
            result = ModernDialog.ask_string(
                title,
                f"{prompt} (mín: {min_value:.2f})",
                str(initial_value) if initial_value else "",
                parent=parent,
            )
            if result is None:
                return None
            try:
                value = float(result.replace(",", "."))
                if value >= min_value:
                    return value
                else:
                    messagebox.showerror("Erro", f"O valor deve ser maior ou igual a {min_value:.2f}")
            except ValueError:
                messagebox.showerror("Erro", "Por favor, digite um número válido")

class ModifierDialog(ctk.CTkToplevel):
    """Modal único para cadastrar/editar modificador (nome + preço)."""

    def __init__(
        self,
        parent: Optional[tk.Widget],
        title: str,
        initial_name: str = "",
        initial_price: Optional[float] = None,
        min_price: float = 0.0,
    ):
        owner = None
        if parent is not None:
            try:
                owner = parent.winfo_toplevel()
            except Exception:
                owner = parent

        super().__init__(master=owner)
        self._owner = owner
        # Evita flicker: cria oculto e só exibe após montar o layout
        try:
            self.withdraw()
        except Exception:
            pass

        self.title(title)
        try:
            self.resizable(False, False)
        except Exception:
            pass
        try:
            self.configure(fg_color="#f8f9fa")
        except Exception:
            pass

        self.result: Optional[Dict[str, float]] = None
        self._min_price = min_price

        # Tamanho um pouco maior para melhor uso, mas ainda compacto
        width, height = 530, 300
        try:
            self.update_idletasks()
        except Exception:
            pass
        if owner is not None:
            try:
                ow, oh = owner.winfo_width(), owner.winfo_height()
                ox, oy = owner.winfo_rootx(), owner.winfo_rooty()
                if ow > 0 and oh > 0:
                    x = ox + (ow - width) // 2
                    y = oy + (oh - height) // 2
                else:
                    x = (self.winfo_screenwidth() // 2) - (width // 2)
                    y = (self.winfo_screenheight() // 2) - (height // 2)
            except Exception:
                x = (self.winfo_screenwidth() // 2) - (width // 2)
                y = (self.winfo_screenheight() // 2) - (height // 2)
        else:
            x = (self.winfo_screenwidth() // 2) - (width // 2)
            y = (self.winfo_screenheight() // 2) - (height // 2)
        try:
            self.geometry(f"{width}x{height}+{int(x)}+{int(y)}")
        except Exception:
            pass

        # Conteúdo
        main = ctk.CTkFrame(self, fg_color="#f8f9fa")
        main.pack(fill="both", expand=True, padx=20, pady=20)

        title_label = ctk.CTkLabel(
            main,
            text=title,
            font=("Segoe UI", 16, "bold"),
            text_color="#2c3e50",
        )
        title_label.pack(anchor="w", pady=(0, 12))

        form = ctk.CTkFrame(main, fg_color="#ffffff")
        form.pack(fill="x", pady=(0, 12))

        # Nome
        name_label = ctk.CTkLabel(
            form,
            text="Nome do modificador",
            font=("Segoe UI", 11, "bold"),
            text_color="#111827",
        )
        name_label.grid(row=0, column=0, sticky="w", padx=12, pady=(10, 4))

        self.name_var = tk.StringVar(value=initial_name)
        self.name_entry = ctk.CTkEntry(
            form,
            textvariable=self.name_var,
            font=("Segoe UI", 11),
            width=260,
        )
        self.name_entry.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))

        # Preço
        price_label = ctk.CTkLabel(
            form,
            text="Preço (R$)",
            font=("Segoe UI", 11, "bold"),
            text_color="#111827",
        )
        price_label.grid(row=2, column=0, sticky="w", padx=12, pady=(0, 4))

        price_text = ""
        if initial_price is not None:
            try:
                price_text = f"{float(initial_price):.2f}".replace(".", ",")
            except Exception:
                price_text = str(initial_price)

        self.price_var = tk.StringVar(value=price_text)
        self.price_entry = ctk.CTkEntry(
            form,
            textvariable=self.price_var,
            font=("Segoe UI", 11),
            width=160,
        )
        self.price_entry.grid(row=3, column=0, sticky="w", padx=12, pady=(0, 12))

        form.columnconfigure(0, weight=1)

        # Rodapé de botões
        btn_frame = ctk.CTkFrame(main, fg_color="#f8f9fa")
        btn_frame.pack(fill="x")

        cancel_btn = ctk.CTkButton(
            btn_frame,
            text="Cancelar",
            command=self._on_cancel,
            fg_color="#6b7280",
            hover_color="#4b5563",
            text_color="white",
            width=110,
        )
        cancel_btn.pack(side="right", padx=(0, 8))

        save_btn = ctk.CTkButton(
            btn_frame,
            text="Salvar",
            command=self._on_save,
            fg_color="#10b981",
            hover_color="#059669",
            text_color="white",
            width=110,
        )
        save_btn.pack(side="right", padx=(0, 4))

        self.bind("<Return>", lambda e: self._on_save())
        self.bind("<Escape>", lambda e: self._on_cancel())

        # Foco inicial
        (self.name_entry if not initial_name else self.price_entry).focus_set()

        # Configura modalidade e exibe já centralizado (como clientes/produtos)
        try:
            if owner is not None:
                self.transient(owner)
        except Exception:
            pass
        try:
            self.grab_set()
        except Exception:
            pass
        try:
            self.lift()
            self.focus_force()
            self.deiconify()
        except Exception:
            pass

    @classmethod
    def open(
        cls,
        parent: Optional[tk.Widget],
        title: str,
        initial_name: str = "",
        initial_price: Optional[float] = None,
        min_price: float = 0.0,
    ) -> Optional[Dict[str, float]]:
        dialog = cls(parent, title, initial_name, initial_price, min_price)
        dialog.wait_window()
        return dialog.result

    def _on_cancel(self) -> None:
        self.result = None
        self.destroy()

    def _on_save(self) -> None:
        name = (self.name_var.get() or "").strip()
        if not name:
            messagebox.showerror("Erro", "O nome do modificador não pode ficar vazio.")
            return

        raw_price = (self.price_var.get() or "").strip()
        try:
            price = float(raw_price.replace(",", "."))
        except Exception:
            messagebox.showerror("Erro", "Digite um valor de preço válido.")
            return

        if price < self._min_price:
            messagebox.showerror(
                "Erro",
                f"O preço deve ser maior ou igual a {self._min_price:.2f}",
            )
            return

        self.result = {"name": name, "price": price}
        self.destroy()

class ModifierManagementPanel(ctk.CTkFrame):
    def __init__(self, parent, api_client):
        super().__init__(parent, fg_color="#f8f9fa")
        self.api_client = api_client
        self.modifiers = self.api_client.get_modifiers()

        self.setup_styles()
        self.create_widgets()
        self.load_modifiers()

    def setup_styles(self):
        """Configura estilos modernos específicos para este painel"""
        self.style = ttk.Style(self)

        # Configurações específicas do Treeview para modificadores
        self.style.configure("ModifierPanel.Treeview",
                            background="#ffffff",
                            foreground="#2c3e50",
                            rowheight=35,
                            fieldbackground="#ffffff",
                            borderwidth=0,
                            relief="flat")

        self.style.configure("ModifierPanel.Treeview.Heading",
                            background="#34495e",
                            foreground="white",
                            font=("Segoe UI", 11, "bold"),
                            relief="flat",
                            borderwidth=0)

    def create_widgets(self):
        """Cria todos os widgets da interface"""
        # Container principal com padding
        main_container = ctk.CTkFrame(self, fg_color="#f8f9fa")
        main_container.pack(fill="both", expand=True, padx=30, pady=20)

        # Cabeçalho
        self.create_header(main_container)

        # Área dos botões (agora em cima)
        self.create_button_area(main_container)

        # Área da tabela
        self.create_table_area(main_container)

        # Rodapé com informações
        self.create_footer(main_container)

    def create_header(self, parent):
        """Cria o cabeçalho da interface"""
        header_frame = ctk.CTkFrame(parent, fg_color="#f8f9fa")
        header_frame.pack(fill="x", pady=(0, 30))

        # Título principal
        title_label = ctk.CTkLabel(
            header_frame,
            text="🍽️ Modificadores & Adicionais",
            font=("Segoe UI", 20, "bold"),
            text_color="#2c3e50",
        )
        title_label.pack(side="left")

        # Subtitle
        subtitle_label = ctk.CTkLabel(
            header_frame,
            text="Gerencie os modificadores disponíveis para seus produtos",
            font=("Segoe UI", 11),
            text_color="#7f8c8d",
        )
        subtitle_label.pack(side="left", padx=(15, 0))

        # Contador de itens
        self.count_label = ctk.CTkLabel(
            header_frame,
            text="0 itens",
            font=("Segoe UI", 10, "bold"),
            fg_color="#ecf0f1",
            text_color="#34495e",
            padx=15,
            pady=5,
        )
        self.count_label.pack(side="right")

    def create_table_area(self, parent):
        """Cria a área da tabela"""
        table_frame = ctk.CTkFrame(parent, fg_color="#ffffff", border_width=1, border_color="#e5e7eb")
        table_frame.pack(fill="both", expand=True, pady=(0, 15))

        # Configurar colunas
        columns = ("name", "price")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings",
                                height=12, style="ModifierPanel.Treeview")

        # Configurar cabeçalhos
        self.tree.heading("name", text="📝 Nome do Modificador", anchor="w")
        self.tree.heading("price", text="💰 Preço (R$)", anchor="center")

        # Configurar larguras das colunas
        self.tree.column("name", width=300, anchor="w")
        self.tree.column("price", width=150, anchor="center")

        # Scrollbar
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        # Pack da tabela e scrollbar
        self.tree.pack(side="left", fill="both", expand=True, padx=1, pady=1)
        scrollbar.pack(side="right", fill="y")

        # Bind para seleção
        self.tree.bind("<<TreeviewSelect>>", self.on_selection_change)

    def create_button_area(self, parent):
        """Cria a área dos botões de ação"""
        button_frame = ctk.CTkFrame(parent, fg_color="#f8f9fa")
        button_frame.pack(fill="x", pady=(10, 20))

        btn_container = ctk.CTkFrame(button_frame, fg_color="#f8f9fa")
        btn_container.pack()

        # Configurações comuns dos botões
        btn_font = ("Segoe UI", 10, "bold")

        # Botão Adicionar
        self.add_btn = ctk.CTkButton(
            btn_container,
            text="➕ Adicionar",
            command=self.add_modifier,
            font=btn_font,
            fg_color="#2ecc71",
            hover_color="#27ae60",
            text_color="white",
        )
        self.add_btn.pack(side="left", padx=(0, 15))

        # Botão Editar
        self.edit_btn = ctk.CTkButton(
            btn_container,
            text="✏️ Editar",
            command=self.edit_modifier,
            font=btn_font,
            fg_color="#3498db",
            hover_color="#2980b9",
            text_color="white",
        )
        self.edit_btn.pack(side="left", padx=(0, 15))
        self.edit_btn.configure(state="disabled")

        # Botão Excluir
        self.delete_btn = ctk.CTkButton(
            btn_container,
            text="🗑️ Excluir",
            command=self.delete_modifier,
            font=btn_font,
            fg_color="#e74c3c",
            hover_color="#c0392b",
            text_color="white",
        )
        self.delete_btn.pack(side="left")
        self.delete_btn.configure(state="disabled")

    def create_footer(self, parent):
        """Cria o rodapé com informações adicionais"""
        footer_frame = ctk.CTkFrame(parent, fg_color="#ecf0f1", height=40)
        footer_frame.pack(fill="x")
        footer_frame.pack_propagate(False)

        info_label = ctk.CTkLabel(
            footer_frame,
            text="💡 Dica: Clique duas vezes em um item para editá-lo rapidamente",
            font=("Segoe UI", 9),
            text_color="#7f8c8d",
        )
        info_label.pack(pady=10)

        # Bind duplo clique
        self.tree.bind("<Double-1>", lambda e: self.edit_modifier())

    def load_modifiers(self):
        """Carrega os modificadores na tabela"""
        for item in self.tree.get_children():
            self.tree.delete(item)

        for i, modifier in enumerate(self.modifiers):
            tag = "even" if i % 2 == 0 else "odd"
            self.tree.insert("", tk.END,
                           values=(modifier["name"], f"R$ {modifier['price']:.2f}"),
                           tags=(tag,))

        self.tree.tag_configure("even", background="#f8f9fa")
        self.tree.tag_configure("odd", background="#ffffff")

        self.update_count()
        self.on_selection_change(None) # Garante estado correto dos botões

    def update_count(self):
        """Atualiza o contador de itens"""
        count = len(self.modifiers)
        text = f"{count} {'item' if count == 1 else 'itens'}"
        self.count_label.configure(text=text)

    def on_selection_change(self, event):
        """Manipula mudanças na seleção da tabela"""
        selected = self.tree.selection()
        if selected:
            self.edit_btn.configure(state="normal")
            self.delete_btn.configure(state="normal")
        else:
            self.edit_btn.configure(state="disabled")
            self.delete_btn.configure(state="disabled")

    def add_modifier(self):
        """Adiciona um novo modificador"""
        data = ModifierDialog.open(
            self,
            "🆕 Novo Modificador",
            initial_name="",
            initial_price=None,
            min_price=0.0,
        )
        if not data:
            return

        try:
            new_modifier = self.api_client.add_modifier(
                {"name": data["name"], "price": data["price"]}
            )
            if new_modifier:
                self.modifiers.append(new_modifier)
                self.load_modifiers()
                messagebox.showinfo("✅ Sucesso",
                                   f"Modificador '{data['name']}' adicionado com sucesso!")
        except Exception as e:
            messagebox.showerror("❌ Erro", f"Erro ao adicionar modificador: {str(e)}")

    def edit_modifier(self):
        """Edita um modificador selecionado"""
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("⚠️ Atenção",
                                  "Selecione um modificador para editar.")
            return

        index = self.tree.index(selected[0])
        modifier = self.modifiers[index]

        data = ModifierDialog.open(
            self,
            "✏️ Editar Modificador",
            initial_name=modifier["name"],
            initial_price=modifier["price"],
            min_price=0.0,
        )
        if not data:
            return

        try:
            updated = self.api_client.update_modifier(modifier["id"],
                                                    {"name": data["name"], "price": data["price"]})
            if updated:
                self.modifiers[index] = {
                    "id": modifier["id"],
                    "name": data["name"],
                    "price": data["price"],
                }
                self.load_modifiers()
                messagebox.showinfo("✅ Sucesso",
                                   f"Modificador atualizado com sucesso!")
        except Exception as e:
            messagebox.showerror("❌ Erro", f"Erro ao atualizar modificador: {str(e)}")

    def delete_modifier(self):
        """Exclui um modificador selecionado"""
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("⚠️ Atenção",
                                  "Selecione um modificador para excluir.")
            return

        index = self.tree.index(selected[0])
        modifier = self.modifiers[index]

        result = messagebox.askyesno("🗑️ Confirmar Exclusão",
                                    f"Tem certeza que deseja excluir o modificador:\n\n"
                                    f"'{modifier['name']}' - R$ {modifier['price']:.2f}\n\n"
                                    f"Esta ação não pode ser desfeita.",
                                    icon="warning")

        if result:
            try:
                if self.api_client.delete_modifier(modifier["id"]):
                    del self.modifiers[index]
                    self.load_modifiers()
                    messagebox.showinfo("✅ Sucesso",
                                       f"Modificador '{modifier['name']}' excluído com sucesso!")
            except Exception as e:
                messagebox.showerror("❌ Erro", f"Erro ao excluir modificador: {str(e)}")

    def refresh_data(self):
        """Atualiza os dados da API"""
        try:
            self.modifiers = self.api_client.get_modifiers()
            self.load_modifiers()
        except Exception as e:
            messagebox.showerror("❌ Erro", f"Erro ao atualizar dados: {str(e)}")
