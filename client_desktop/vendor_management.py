import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import re  # <<< ADICIONADO: Módulo para expressões regulares (limpar o telefone)
import customtkinter as ctk

# <<< ADICIONADO: Função para formatar o telefone >>>
def format_phone(event):
    """Formata o campo de telefone no padrão (XX) XXXXX-XXXX."""
    entry = event.widget
    # 1. Remove tudo que não for dígito
    text = re.sub(r'\D', '', entry.get())

    # 2. Aplica a máscara de formatação
    formatted_text = ""
    if len(text) > 0:
        formatted_text = '(' + text[:2]
    if len(text) > 2:
        # Lida com números de 8 ou 9 dígitos no celular
        if len(text) > 10:
            formatted_text += ') ' + text[2:7]
            if len(text) > 7:
                formatted_text += '-' + text[7:11]
        else:
            formatted_text += ') ' + text[2:6]
            if len(text) > 6:
                formatted_text += '-' + text[6:10]

    # 3. Atualiza o campo de texto, mantendo o cursor no final
    cursor_pos = len(formatted_text)
    entry.delete(0, tk.END)
    entry.insert(0, formatted_text)
    entry.icursor(cursor_pos)


def _prepare_modal(window, parent=None, width=None, height=None):
    parent = parent or getattr(window, "master", None)
    try:
        window.transient(parent)
    except Exception:
        pass
    try:
        window.grab_set()
    except Exception:
        pass
    try:
        window.lift()
        window.focus_force()
    except Exception:
        pass

    def _release_topmost():
        try:
            window.attributes("-topmost", False)
        except Exception:
            pass

    try:
        window.attributes("-topmost", True)
        window.after(150, _release_topmost)
    except Exception:
        pass

    try:
        window.update_idletasks()
        w = width or window.winfo_width() or window.winfo_reqwidth() or 1
        h = height or window.winfo_height() or window.winfo_reqheight() or 1
        if parent and parent.winfo_exists():
            parent.update_idletasks()
            px, py = parent.winfo_rootx(), parent.winfo_rooty()
            pw, ph = parent.winfo_width(), parent.winfo_height()
            x = max(px, px + (pw - w) // 2)
            y = max(py, py + (ph - h) // 2)
        else:
            sw, sh = window.winfo_screenwidth(), window.winfo_screenheight()
            x = max(0, (sw - w) // 2)
            y = max(0, (sh - h) // 2)
        window.geometry(f"{int(w)}x{int(h)}+{int(x)}+{int(y)}")
    except Exception:
        pass


class ModernUI:
    """Classe com configurações visuais modernas"""
    # Cores
    PRIMARY_COLOR = "#4361ee"
    SECONDARY_COLOR = "#3a0ca3"
    SUCCESS_COLOR = "#06d6a0"
    DANGER_COLOR = "#ef476f"
    WARNING_COLOR = "#ffd166"
    LIGHT_BG = "#f8f9fa"
    DARK_TEXT = "#212529"
    GRAY_TEXT = "#6c757d"

    # Fontes
    TITLE_FONT = ("Segoe UI", 16, "bold")
    SUBTITLE_FONT = ("Segoe UI", 14, "bold")
    BODY_FONT = ("Segoe UI", 11)
    BUTTON_FONT = ("Segoe UI", 11, "bold")

    @staticmethod
    def configure_styles():
        """Configura estilos personalizados para widgets ttk"""
        style = ttk.Style()
        style.configure("Vendor.TButton", font=ModernUI.BUTTON_FONT, background=ModernUI.PRIMARY_COLOR, foreground="white", padding=10)
        style.map("Vendor.TButton", background=[('active', '#3a56d4'), ('disabled', '#b5c2f0')], foreground=[('active', 'white'), ('disabled', '#e0e0e0')])
        style.configure("Vendor.TEntry", font=ModernUI.BODY_FONT, padding=8)
        style.configure("Vendor.Treeview", font=ModernUI.BODY_FONT, rowheight=30, background=ModernUI.LIGHT_BG, fieldbackground=ModernUI.LIGHT_BG)
        style.configure("Vendor.Treeview.Heading", font=ModernUI.BUTTON_FONT, background=ModernUI.PRIMARY_COLOR, foreground="white")
        style.layout("Vendor.TButton", [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})])
        return style


class VendorRegistrationWindow(ctk.CTkToplevel):
    def __init__(self, parent, firestore, refresh_callback=None):
        super().__init__(parent)
        self.firestore = firestore
        self.refresh_callback = refresh_callback

        self.title("Cadastro de Vendedor")
        self.geometry("600x465")
        self.resizable(False, False)
        self.configure(fg_color=ModernUI.LIGHT_BG)
        _prepare_modal(self, parent, width=600, height=465)
        ModernUI.configure_styles()

        main_frame = tk.Frame(self, bg=ModernUI.LIGHT_BG, padx=30, pady=25)
        main_frame.pack(expand=True, fill="both")

        title_frame = tk.Frame(main_frame, bg=ModernUI.LIGHT_BG)
        title_frame.pack(fill="x", pady=(0, 20))

        tk.Label(title_frame, text="Cadastrar Novo Vendedor", font=ModernUI.TITLE_FONT, fg=ModernUI.PRIMARY_COLOR, bg=ModernUI.LIGHT_BG).pack(anchor="w")
        ttk.Separator(title_frame, orient="horizontal").pack(fill="x", pady=(5, 0))

        form_frame = tk.Frame(main_frame, bg=ModernUI.LIGHT_BG)
        form_frame.pack(fill="x", pady=10)

        tk.Label(form_frame, text="Nome*", font=ModernUI.BODY_FONT, fg=ModernUI.DARK_TEXT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(5, 2))
        self.name_entry = ttk.Entry(form_frame, font=ModernUI.BODY_FONT, width=35, style="Vendor.TEntry")
        self.name_entry.pack(fill="x")

        tk.Label(form_frame, text="Email", font=ModernUI.BODY_FONT, fg=ModernUI.DARK_TEXT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(10, 2))
        self.email_entry = ttk.Entry(form_frame, font=ModernUI.BODY_FONT, width=35, style="Vendor.TEntry")
        self.email_entry.pack(fill="x")

        tk.Label(form_frame, text="Telefone", font=ModernUI.BODY_FONT, fg=ModernUI.DARK_TEXT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(10, 2))
        self.phone_entry = ttk.Entry(form_frame, font=ModernUI.BODY_FONT, width=35, style="Vendor.TEntry")
        self.phone_entry.pack(fill="x")
        # <<< ALTERAÇÃO: Vincula a função de formatação ao campo de telefone >>>
        self.phone_entry.bind("<KeyRelease>", format_phone)

        button_frame = tk.Frame(main_frame, bg=ModernUI.LIGHT_BG)
        button_frame.pack(fill="x", pady=(25, 10))

        ttk.Button(button_frame, text="Cadastrar", style="Vendor.TButton", command=self.register_vendor).pack(side="left", padx=(0, 10))
        ttk.Button(button_frame, text="Cancelar", style="Vendor.TButton", command=self.destroy).pack(side="left")

        self.status_label = tk.Label(main_frame, text="", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG)
        self.status_label.pack(anchor="w", pady=(15, 0))

        self.name_entry.focus_set()

    def register_vendor(self):
        name = self.name_entry.get().strip()
        email = self.email_entry.get().strip()
        # <<< ALTERAÇÃO: Limpa a formatação para salvar apenas os dígitos >>>
        phone = re.sub(r'\D', '', self.phone_entry.get())

        if not name:
            self.show_status("O campo Nome é obrigatório!", "error")
            return

        if email and not self.validate_email(email):
            self.show_status("Email inválido!", "error")
            return

        vendor_data = {"name": name, "email": email, "phone": phone, "registration_date": datetime.now().strftime("%Y-%m-%d")}

        success = self.firestore.register_vendor(vendor_data)
        if success:
            if self.refresh_callback: self.refresh_callback()
            messagebox.showinfo("Sucesso", "Vendedor cadastrado com sucesso!", parent=self)
            self.destroy()
        else:
            self.show_status("Falha ao cadastrar vendedor. Tente novamente.", "error")

    def validate_email(self, email):
        return "@" in email and "." in email.split("@")[1]

    def show_status(self, message, status_type):
        color = ModernUI.SUCCESS_COLOR if status_type == "success" else ModernUI.DANGER_COLOR
        self.status_label.config(text=message, fg=color)

class VendorEditWindow(ctk.CTkToplevel):
    def __init__(self, parent, firestore, vendor_data, refresh_callback=None):
        super().__init__(parent)
        self.firestore = firestore
        self.vendor_data = vendor_data
        self.refresh_callback = refresh_callback

        self.title("Editar Vendedor")
        self.geometry("600x465")
        self.resizable(False, False)
        self.configure(fg_color=ModernUI.LIGHT_BG)
        _prepare_modal(self, parent, width=600, height=465)
        ModernUI.configure_styles()

        main_frame = tk.Frame(self, bg=ModernUI.LIGHT_BG, padx=30, pady=25)
        main_frame.pack(expand=True, fill="both")

        title_frame = tk.Frame(main_frame, bg=ModernUI.LIGHT_BG)
        title_frame.pack(fill="x", pady=(0, 20))

        tk.Label(title_frame, text="Editar Vendedor", font=ModernUI.TITLE_FONT, fg=ModernUI.PRIMARY_COLOR, bg=ModernUI.LIGHT_BG).pack(anchor="w")
        ttk.Separator(title_frame, orient="horizontal").pack(fill="x", pady=(5, 0))

        form_frame = tk.Frame(main_frame, bg=ModernUI.LIGHT_BG)
        form_frame.pack(fill="x", pady=10)

        tk.Label(form_frame, text="Nome*", font=ModernUI.BODY_FONT, fg=ModernUI.DARK_TEXT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(5, 2))
        self.name_entry = ttk.Entry(form_frame, font=ModernUI.BODY_FONT, width=35, style="Vendor.TEntry")
        self.name_entry.pack(fill="x")

        tk.Label(form_frame, text="Email", font=ModernUI.BODY_FONT, fg=ModernUI.DARK_TEXT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(10, 2))
        self.email_entry = ttk.Entry(form_frame, font=ModernUI.BODY_FONT, width=35, style="Vendor.TEntry")
        self.email_entry.pack(fill="x")

        tk.Label(form_frame, text="Telefone", font=ModernUI.BODY_FONT, fg=ModernUI.DARK_TEXT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(10, 2))
        self.phone_entry = ttk.Entry(form_frame, font=ModernUI.BODY_FONT, width=35, style="Vendor.TEntry")
        self.phone_entry.pack(fill="x")
        # <<< ALTERAÇÃO: Vincula a função de formatação ao campo de telefone >>>
        self.phone_entry.bind("<KeyRelease>", format_phone)

        button_frame = tk.Frame(main_frame, bg=ModernUI.LIGHT_BG)
        button_frame.pack(fill="x", pady=(25, 10))

        ttk.Button(button_frame, text="Salvar Alterações", style="Vendor.TButton", command=self.save_changes).pack(side="left", padx=(0, 10))
        ttk.Button(button_frame, text="Cancelar", style="Vendor.TButton", command=self.destroy).pack(side="left")

        self.status_label = tk.Label(main_frame, text="", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG)
        self.status_label.pack(anchor="w", pady=(15, 0))

        self.populate_form()
        self.name_entry.focus_set()

    def populate_form(self):
        self.name_entry.insert(0, self.vendor_data.get('name', ''))
        self.email_entry.insert(0, self.vendor_data.get('email', ''))
        self.phone_entry.insert(0, self.vendor_data.get('phone', ''))
        # <<< ALTERAÇÃO: Gera o evento para formatar o telefone ao carregar >>>
        self.phone_entry.event_generate("<KeyRelease>")

    def save_changes(self):
        name = self.name_entry.get().strip()
        email = self.email_entry.get().strip()
        # <<< ALTERAÇÃO: Limpa a formatação para salvar apenas os dígitos >>>
        phone = re.sub(r'\D', '', self.phone_entry.get())

        if not name:
            self.show_status("O campo Nome é obrigatório!", "error")
            return

        if email and not self.validate_email(email):
            self.show_status("Email inválido!", "error")
            return

        updated_data = {"name": name, "email": email, "phone": phone}
        success = self.firestore.update_vendor(self.vendor_data['id'], updated_data)

        if success:
            if self.refresh_callback: self.refresh_callback()
            messagebox.showinfo("Sucesso", "Vendedor atualizado com sucesso!", parent=self)
            self.destroy()
        else:
            self.show_status("Falha ao atualizar vendedor.", "error")

    def validate_email(self, email):
        return "@" in email and "." in email.split("@")[1]

    def show_status(self, message, status_type):
        color = ModernUI.SUCCESS_COLOR if status_type == "success" else ModernUI.DANGER_COLOR
        self.status_label.config(text=message, fg=color)


class VendorManagementPanel(tk.Frame):
    def __init__(self, parent, firestore, refresh_callback=None, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.firestore = firestore
        self.refresh_callback = refresh_callback

        self.configure(bg=ModernUI.LIGHT_BG, padx=25, pady=20)
        ModernUI.configure_styles()

        header_frame = tk.Frame(self, bg=ModernUI.LIGHT_BG)
        header_frame.pack(fill="x", pady=(0, 20))

        tk.Label(header_frame, text="Gestão de Vendedores", font=ModernUI.TITLE_FONT, fg=ModernUI.PRIMARY_COLOR, bg=ModernUI.LIGHT_BG).pack(side="left")
        ttk.Button(header_frame, text="+ Novo Vendedor", style="Vendor.TButton", command=self.open_new_vendor_window).pack(side="right")

        search_frame = tk.Frame(self, bg=ModernUI.LIGHT_BG, pady=10)
        search_frame.pack(fill="x")

        tk.Label(search_frame, text="Pesquisar:", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG, fg=ModernUI.DARK_TEXT).pack(side="left", padx=(0, 10))
        self.search_entry = ttk.Entry(search_frame, font=ModernUI.BODY_FONT, width=40, style="Vendor.TEntry")
        self.search_entry.pack(side="left", fill="x", expand=True)
        self.search_entry.bind("<KeyRelease>", self.filter_vendors)

        table_frame = tk.Frame(self, bg=ModernUI.LIGHT_BG)
        table_frame.pack(fill="both", expand=True, pady=(15, 0))

        scrollbar = ttk.Scrollbar(table_frame)
        scrollbar.pack(side="right", fill="y")

        self.tree = ttk.Treeview(table_frame, columns=("id", "name", "email", "phone", "date"), show="headings", style="Vendor.Treeview", yscrollcommand=scrollbar.set)

        self.tree.heading("id", text="ID", anchor="w")
        self.tree.heading("name", text="Nome", anchor="w")
        self.tree.heading("email", text="Email", anchor="w")
        self.tree.heading("phone", text="Telefone", anchor="w")
        self.tree.heading("date", text="Data de Cadastro", anchor="w")

        self.tree.column("id", width=0, stretch=False)
        self.tree.column("name", width=250, minwidth=150)
        self.tree.column("email", width=250, minwidth=150)
        self.tree.column("phone", width=150, minwidth=100)
        self.tree.column("date", width=150, minwidth=100)

        scrollbar.config(command=self.tree.yview)
        self.tree.pack(fill="both", expand=True)

        self.tree.bind("<Double-1>", self.on_tree_double_click)
        self.tree.bind("<Button-3>", self.show_tree_menu)

        self.tree.tag_configure('oddrow', background='#f5f5f5')
        self.tree.tag_configure('evenrow', background='white')

        self.tree_menu = tk.Menu(self, tearoff=0, bg="white", fg=ModernUI.DARK_TEXT)
        self.tree_menu.add_command(label="Editar", font=ModernUI.BODY_FONT, command=self.edit_selected_vendor)
        self.tree_menu.add_separator()
        self.tree_menu.add_command(label="Apagar", font=ModernUI.BODY_FONT, command=self.delete_selected_vendor)

        self.load_vendors()

    def open_new_vendor_window(self):
        VendorRegistrationWindow(self, self.firestore, self.load_vendors)

    def filter_vendors(self, event=None):
        search_text = self.search_entry.get().lower()
        self.load_vendors(search_text)

    def load_vendors(self, search_text=None):
        for item in self.tree.get_children(): self.tree.delete(item)
        vendors = self.firestore.get_vendors()
        if search_text:
            vendors = [v for v in vendors if search_text in v.get("name", "").lower() or search_text in v.get("email", "").lower() or search_text in v.get("phone", "").lower()]

        for i, vendor in enumerate(vendors):
            reg_date = vendor.get("registration_date", "")
            if reg_date:
                try:
                    reg_date = datetime.strptime(reg_date, "%Y-%m-%d").strftime("%d/%m/%Y")
                except ValueError:
                    pass

            # <<< ALTERAÇÃO: Formata o telefone para exibição na tabela >>>
            phone_raw = vendor.get("phone", "")
            phone_display = phone_raw
            if phone_raw and phone_raw.isdigit():
                if len(phone_raw) == 11:
                    phone_display = f"({phone_raw[:2]}) {phone_raw[2:7]}-{phone_raw[7:]}"
                elif len(phone_raw) == 10:
                    phone_display = f"({phone_raw[:2]}) {phone_raw[2:6]}-{phone_raw[6:]}"

            tag = 'evenrow' if i % 2 == 0 else 'oddrow'
            self.tree.insert("", "end", values=(vendor["id"], vendor["name"], vendor.get("email", ""), phone_display, reg_date), tags=(tag,))

    def show_tree_menu(self, event):
        iid = self.tree.identify_row(event.y)
        if iid:
            self.tree.selection_set(iid)
            self.tree_menu.post(event.x_root, event.y_root)

    def on_tree_double_click(self, event):
        self.edit_selected_vendor()

    def edit_selected_vendor(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Aviso", "Por favor, selecione um vendedor para editar.", parent=self)
            return

        item_values = self.tree.item(selected[0])["values"]

        # Pega os dados do vendedor diretamente da lista original para garantir que o telefone não esteja formatado
        vendor_id = item_values[0]
        all_vendors = self.firestore.get_vendors()
        vendor_data = next((v for v in all_vendors if v['id'] == vendor_id), None)

        if vendor_data:
            VendorEditWindow(self, self.firestore, vendor_data, self.load_vendors)
        else:
            messagebox.showerror("Erro", "Não foi possível encontrar os dados do vendedor.", parent=self)

    def delete_selected_vendor(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Aviso", "Por favor, selecione um vendedor para excluir.", parent=self)
            return

        item = self.tree.item(selected[0])["values"]
        vendor_id, vendor_name = item[0], item[1]

        if messagebox.askyesno("Confirmar Exclusão", f"Tem certeza que deseja excluir o vendedor '{vendor_name}'?\nEsta ação não pode ser desfeita.", parent=self):
            success = self.firestore.delete_vendor(vendor_id)
            if success:
                self.load_vendors()
                if self.refresh_callback: self.refresh_callback()
                messagebox.showinfo("Sucesso", "Vendedor excluído com sucesso!", parent=self)
            else:
                messagebox.showerror("Erro", "Não foi possível excluir o vendedor.", parent=self)
