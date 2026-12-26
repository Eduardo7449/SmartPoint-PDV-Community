import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import re
import customtkinter as ctk


class ModernUI:
    PRIMARY_COLOR = "#2563eb"
    SUCCESS_COLOR = "#16a34a"
    DANGER_COLOR = "#dc2626"
    LIGHT_BG = "#ffffff"
    DARK_TEXT = "#1f2937"
    TITLE_FONT = ("Segoe UI", 16, "bold")
    BODY_FONT = ("Segoe UI", 11)
    BUTTON_FONT = ("Segoe UI", 11, "bold")

    @staticmethod
    def configure_styles():
        style = ttk.Style()
        style.configure("Supplier.TButton", font=ModernUI.BUTTON_FONT, padding=8)
        style.configure("Supplier.TEntry", font=ModernUI.BODY_FONT)
        style.configure("Supplier.Treeview", font=ModernUI.BODY_FONT, rowheight=28)
        style.configure("Supplier.Treeview.Heading", font=ModernUI.BUTTON_FONT)
        return style


def _format_phone_display(raw: str) -> str:
    if not raw or not raw.isdigit():
        return raw or ""
    if len(raw) == 11:
        return f"({raw[:2]}) {raw[2:7]}-{raw[7:]}"
    if len(raw) == 10:
        return f"({raw[:2]}) {raw[2:6]}-{raw[6:]}"
    return raw


def _prepare_modal(win, parent=None, width=None, height=None):
    parent = parent or getattr(win, "master", None)
    try:
        win.transient(parent)
    except Exception:
        pass
    try:
        win.grab_set()
    except Exception:
        pass
    try:
        win.lift()
        win.focus_force()
    except Exception:
        pass

    def _unset_topmost():
        try:
            win.attributes("-topmost", False)
        except Exception:
            pass

    try:
        win.attributes("-topmost", True)
        win.after(150, _unset_topmost)
    except Exception:
        pass

    try:
        win.update_idletasks()
        w = width or win.winfo_width() or win.winfo_reqwidth() or 1
        h = height or win.winfo_height() or win.winfo_reqheight() or 1
        if parent and parent.winfo_exists():
            parent.update_idletasks()
            px, py = parent.winfo_rootx(), parent.winfo_rooty()
            pw, ph = parent.winfo_width(), parent.winfo_height()
            x = max(px, px + (pw - w) // 2)
            y = max(py, py + (ph - h) // 2)
        else:
            sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
            x = max(0, (sw - w) // 2)
            y = max(0, (sh - h) // 2)
        win.geometry(f"{int(w)}x{int(h)}+{int(x)}+{int(y)}")
    except Exception:
        pass


class SupplierRegistrationWindow(ctk.CTkToplevel):
    def __init__(self, parent, api_client, refresh_callback=None):
        super().__init__(parent)
        self.api_client = api_client
        self.refresh_callback = refresh_callback
        self.title("Cadastro de Fornecedor")
        self.geometry("600x420")
        self.configure(fg_color=ModernUI.LIGHT_BG)
        self.resizable(False, False)
        _prepare_modal(self, parent, width=600, height=420)
        ModernUI.configure_styles()

        main = tk.Frame(self, bg=ModernUI.LIGHT_BG, padx=24, pady=20)
        main.pack(fill="both", expand=True)
        tk.Label(main, text="Cadastrar Fornecedor", font=ModernUI.TITLE_FONT, bg=ModernUI.LIGHT_BG, fg=ModernUI.DARK_TEXT).pack(anchor="w", pady=(0, 10))
        ttk.Separator(main).pack(fill="x")

        form = tk.Frame(main, bg=ModernUI.LIGHT_BG)
        form.pack(fill="x", pady=10)

        tk.Label(form, text="Nome Fantasia*", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(6, 2))
        self.name_entry = ttk.Entry(form, style="Supplier.TEntry")
        self.name_entry.pack(fill="x")

        tk.Label(form, text="CNPJ", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(10, 2))
        self.cnpj_entry = ttk.Entry(form, style="Supplier.TEntry")
        self.cnpj_entry.pack(fill="x")

        tk.Label(form, text="Email", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(10, 2))
        self.email_entry = ttk.Entry(form, style="Supplier.TEntry")
        self.email_entry.pack(fill="x")

        tk.Label(form, text="Telefone", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(10, 2))
        self.phone_entry = ttk.Entry(form, style="Supplier.TEntry")
        self.phone_entry.pack(fill="x")

        actions = tk.Frame(main, bg=ModernUI.LIGHT_BG)
        actions.pack(fill="x", pady=(16, 0))
        ttk.Button(actions, text="Cadastrar", style="Supplier.TButton", command=self.register).pack(side="left")
        ttk.Button(actions, text="Cancelar", style="Supplier.TButton", command=self.destroy).pack(side="left", padx=(10, 0))

        self.name_entry.focus_set()

    def register(self):
        name = self.name_entry.get().strip()
        cnpj = self.cnpj_entry.get().strip()
        email = self.email_entry.get().strip()
        phone = re.sub(r"\D", "", self.phone_entry.get())
        if not name:
            messagebox.showwarning("Campos obrigatórios", "Informe o Nome Fantasia.", parent=self)
            return
        data = {"name": name, "cnpj": cnpj, "email": email, "phone": phone, "registration_date": datetime.now().strftime("%Y-%m-%d")}
        ok = self.api_client.register_supplier(data)
        if ok:
            if self.refresh_callback: self.refresh_callback()
            messagebox.showinfo("Sucesso", "Fornecedor cadastrado!", parent=self)
            self.destroy()
        else:
            messagebox.showerror("Erro", "Não foi possível cadastrar o fornecedor.", parent=self)


class SupplierEditWindow(ctk.CTkToplevel):
    def __init__(self, parent, api_client, supplier, refresh_callback=None):
        super().__init__(parent)
        self.api_client = api_client
        self.supplier = supplier
        self.refresh_callback = refresh_callback
        self.title("Editar Fornecedor")
        self.geometry("600x420")
        self.configure(fg_color=ModernUI.LIGHT_BG)
        self.resizable(False, False)
        _prepare_modal(self, parent, width=600, height=420)
        ModernUI.configure_styles()

        main = tk.Frame(self, bg=ModernUI.LIGHT_BG, padx=24, pady=20)
        main.pack(fill="both", expand=True)
        tk.Label(main, text="Editar Fornecedor", font=ModernUI.TITLE_FONT, bg=ModernUI.LIGHT_BG, fg=ModernUI.DARK_TEXT).pack(anchor="w", pady=(0, 10))
        ttk.Separator(main).pack(fill="x")

        form = tk.Frame(main, bg=ModernUI.LIGHT_BG)
        form.pack(fill="x", pady=10)

        tk.Label(form, text="Nome Fantasia*", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(6, 2))
        self.name_entry = ttk.Entry(form, style="Supplier.TEntry")
        self.name_entry.pack(fill="x")

        tk.Label(form, text="CNPJ", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(10, 2))
        self.cnpj_entry = ttk.Entry(form, style="Supplier.TEntry")
        self.cnpj_entry.pack(fill="x")

        tk.Label(form, text="Email", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(10, 2))
        self.email_entry = ttk.Entry(form, style="Supplier.TEntry")
        self.email_entry.pack(fill="x")

        tk.Label(form, text="Telefone", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG).pack(anchor="w", pady=(10, 2))
        self.phone_entry = ttk.Entry(form, style="Supplier.TEntry")
        self.phone_entry.pack(fill="x")

        actions = tk.Frame(main, bg=ModernUI.LIGHT_BG)
        actions.pack(fill="x", pady=(16, 0))
        ttk.Button(actions, text="Salvar Alterações", style="Supplier.TButton", command=self.save).pack(side="left")
        ttk.Button(actions, text="Cancelar", style="Supplier.TButton", command=self.destroy).pack(side="left", padx=(10, 0))

        # Preenche
        self.name_entry.insert(0, supplier.get("name", ""))
        self.cnpj_entry.insert(0, supplier.get("cnpj", ""))
        self.email_entry.insert(0, supplier.get("email", ""))
        self.phone_entry.insert(0, _format_phone_display(supplier.get("phone", "")))

    def save(self):
        name = self.name_entry.get().strip()
        if not name:
            messagebox.showwarning("Campos obrigatórios", "Informe o Nome Fantasia.", parent=self)
            return
        data = {
            "name": name,
            "cnpj": self.cnpj_entry.get().strip(),
            "email": self.email_entry.get().strip(),
            "phone": re.sub(r"\D", "", self.phone_entry.get())
        }
        ok = self.api_client.update_supplier(self.supplier.get("id"), data)
        if ok:
            if self.refresh_callback: self.refresh_callback()
            messagebox.showinfo("Sucesso", "Fornecedor atualizado!", parent=self)
            self.destroy()
        else:
            messagebox.showerror("Erro", "Não foi possível atualizar o fornecedor.", parent=self)


class SupplierManagementPanel(tk.Frame):
    def __init__(self, parent, api_client, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.api_client = api_client
        self.configure(bg=ModernUI.LIGHT_BG, padx=24, pady=20)
        ModernUI.configure_styles()

        header = tk.Frame(self, bg=ModernUI.LIGHT_BG)
        header.pack(fill="x", pady=(0, 14))
        tk.Label(header, text="Gestão de Fornecedores", font=ModernUI.TITLE_FONT, bg=ModernUI.LIGHT_BG, fg=ModernUI.DARK_TEXT).pack(side="left")
        ttk.Button(header, text="+ Novo Fornecedor", style="Supplier.TButton", command=self.open_new).pack(side="right")

        search = tk.Frame(self, bg=ModernUI.LIGHT_BG)
        search.pack(fill="x", pady=(4, 10))
        tk.Label(search, text="Buscar:", font=ModernUI.BODY_FONT, bg=ModernUI.LIGHT_BG).pack(side="left")
        self.search_entry = ttk.Entry(search, style="Supplier.TEntry", width=30)
        self.search_entry.pack(side="left", padx=(8, 0))
        self.search_entry.bind("<KeyRelease>", self.filter)

        table_frame = tk.Frame(self, bg=ModernUI.LIGHT_BG)
        table_frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table_frame, columns=("id", "name", "cnpj", "email", "phone", "reg"), show="headings", style="Supplier.Treeview")
        self.tree.heading("name", text="Nome")
        self.tree.heading("cnpj", text="CNPJ")
        self.tree.heading("email", text="Email")
        self.tree.heading("phone", text="Telefone")
        self.tree.heading("reg", text="Cadastro")
        self.tree.column("id", width=0, stretch=False)
        self.tree.column("name", width=220)
        self.tree.column("cnpj", width=140)
        self.tree.column("email", width=180)
        self.tree.column("phone", width=130)
        self.tree.column("reg", width=100, anchor="center")
        ysb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=ysb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        ysb.pack(side="right", fill="y")

        self.tree.bind("<Double-1>", self.on_double)

        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="Editar", command=self.edit_selected)
        self.menu.add_separator()
        self.menu.add_command(label="Excluir", command=self.delete_selected)
        self.tree.bind("<Button-3>", self.popup_menu)

        self.load()

    def open_new(self):
        SupplierRegistrationWindow(self, self.api_client, self.load)

    def popup_menu(self, event):
        iid = self.tree.identify_row(event.y)
        if iid:
            self.tree.selection_set(iid)
            self.menu.post(event.x_root, event.y_root)

    def on_double(self, event=None):
        self.edit_selected()

    def edit_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        item = self.tree.item(sel[0])['values']
        supplier_id = item[0]
        suppliers = self.api_client.get_suppliers()
        supplier = next((s for s in suppliers if s.get('id') == supplier_id), None)
        if supplier:
            SupplierEditWindow(self, self.api_client, supplier, self.load)

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        item = self.tree.item(sel[0])['values']
        supplier_id, name = item[0], item[1]
        if messagebox.askyesno("Confirmar", f"Excluir fornecedor '{name}'?"):
            ok = self.api_client.delete_supplier(supplier_id)
            if ok:
                self.load()
                messagebox.showinfo("Sucesso", "Fornecedor excluído!")
            else:
                messagebox.showerror("Erro", "Não foi possível excluir o fornecedor.")

    def filter(self, event=None):
        self.load(self.search_entry.get().lower())

    def load(self, term: str | None = None):
        for i in self.tree.get_children():
            self.tree.delete(i)
        suppliers = self.api_client.get_suppliers()
        if term:
            suppliers = [s for s in suppliers if term in (s.get('name','').lower()) or term in (s.get('cnpj','').lower()) or term in (s.get('email','').lower())]
        for s in suppliers:
            reg = s.get('registration_date', '')
            try:
                if reg:
                    from datetime import datetime as _dt
                    reg = _dt.strptime(reg, "%Y-%m-%d").strftime("%d/%m/%Y")
            except Exception:
                pass
            self.tree.insert("", "end", values=(s.get('id'), s.get('name',''), s.get('cnpj',''), s.get('email',''), _format_phone_display(s.get('phone','')), reg))
