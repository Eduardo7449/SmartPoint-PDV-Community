import tkinter as tk
from tkinter import ttk, messagebox, Toplevel, filedialog
import customtkinter as ctk
import threading
import re
import csv
import requests # <<< NOVO: Importado para fazer requisições HTTP
from api_client import ApiClient
from ui_styles import ModernUI

# --- Funções de validação e formatação (sem alterações) ---
def is_valid_cpf(cpf: str) -> bool:
    """Valida um CPF brasileiro."""
    cpf = ''.join(re.findall(r'\d', cpf))
    if len(cpf) != 11 or len(set(cpf)) == 1:
        return False

    soma = sum(int(cpf[i]) * (10 - i) for i in range(9))
    d1 = (soma * 10) % 11
    if d1 == 10: d1 = 0
    if d1 != int(cpf[9]):
        return False

    soma = sum(int(cpf[i]) * (11 - i) for i in range(10))
    d2 = (soma * 10) % 11
    if d2 == 10: d2 = 0
    if d2 != int(cpf[10]):
        return False

    return True

def format_cpf(event):
    """Formata o campo de CPF enquanto o usuário digita."""
    entry = event.widget
    text = re.sub(r'\D', '', entry.get())
    formatted_text = ""
    if len(text) > 0:
        formatted_text = text[:3]
    if len(text) > 3:
        formatted_text += '.' + text[3:6]
    if len(text) > 6:
        formatted_text += '.' + text[6:9]
    if len(text) > 9:
        formatted_text += '-' + text[9:11]

    entry.delete(0, tk.END)
    entry.insert(0, formatted_text)

def format_cep(event):
    """Formata o campo de CEP."""
    entry = event.widget
    text = re.sub(r'\D', '', entry.get())
    formatted_text = ""
    if len(text) > 0:
        formatted_text = text[:5]
    if len(text) > 5:
        formatted_text += '-' + text[5:8]

    entry.delete(0, tk.END)
    entry.insert(0, formatted_text)

def format_phone(event):
    """Formata o campo de telefone."""
    entry = event.widget
    text = re.sub(r'\D', '', entry.get())
    formatted_text = ""
    if len(text) > 0:
        formatted_text = '(' + text[:2]
    if len(text) > 2:
        formatted_text += ') ' + text[2:7]
    if len(text) > 7:
        formatted_text += '-' + text[7:11]

    entry.delete(0, tk.END)
    entry.insert(0, formatted_text)

class CustomerFormBase(ctk.CTkToplevel):
    """Classe base para os formulários de cadastro e edição."""
    def __init__(self, parent, api_client: ApiClient, refresh_callback=None):
        super().__init__(parent)
        self.api_client = api_client
        self.refresh_callback = refresh_callback

        # Cria como oculto para evitar flicker e ajustar geometria/centralização
        try:
            self.withdraw()
        except Exception:
            pass

        try:
            self.configure(fg_color="white")
        except Exception:
            pass

        # Tamanho padrão do modal
        win_w, win_h = 550, 620
        try:
            owner = parent.winfo_toplevel()
        except Exception:
            owner = None
        try:
            if owner is not None:
                owner.update_idletasks()
                ow = max(owner.winfo_width(), win_w)
                oh = max(owner.winfo_height(), win_h)
                ox = owner.winfo_rootx()
                oy = owner.winfo_rooty()
                x = ox + (ow - win_w)//2
                y = oy + (oh - win_h)//2
            else:
                sw = self.winfo_screenwidth(); sh = self.winfo_screenheight()
                x = (sw - win_w)//2; y = (sh - win_h)//2
            self.geometry(f"{win_w}x{win_h}+{int(x)}+{int(y)}")
        except Exception:
            self.geometry(f"{win_w}x{win_h}")

        # Não permitir redimensionar (comportamento modal típico)
        try:
            self.resizable(False, False)
        except Exception:
            pass

        # Constrói conteúdo do formulário
        self._setup_form_ui()

        # Ajusta o tamanho do modal para caber o conteúdo (evita recortes de botões)
        try:
            self.update_idletasks()
            req_w = max(self.winfo_reqwidth(), 1)
            req_h = max(self.winfo_reqheight(), 1)
            sw = self.winfo_screenwidth(); sh = self.winfo_screenheight()
            # Limita a 80% da tela para garantir janela visível
            max_w, max_h = int(sw * 0.8), int(sh * 0.8)
            w = min(max(win_w, req_w), max_w)
            h = min(max(win_h, req_h), max_h)
            # Centraliza na tela
            x = (sw - w)//2
            y = (sh - h)//2
            self.geometry(f"{int(w)}x{int(h)}+{int(x)}+{int(y)}")
        except Exception:
            pass

        # Configura modalidade e foco
        try:
            if owner is not None:
                self.transient(owner)
        except Exception:
            try:
                self.transient(parent)
            except Exception:
                pass
        try:
            self.grab_set()
        except Exception:
            pass
        try:
            self.lift(); self.focus_force(); self.deiconify()
        except Exception:
            pass

    def _setup_form_ui(self):
        header_frame = ctk.CTkFrame(self, fg_color=ModernUI.PRIMARY, height=60)
        header_frame.pack(fill="x")
        try:
            header_frame.pack_propagate(False)
        except Exception:
            pass
        self.header_label = ctk.CTkLabel(header_frame, text="Formulário de Cliente", font=ModernUI.FONT_SUBTITLE,
                                     text_color="white")
        self.header_label.pack(side="left", padx=15, pady=15)

        # Tabs como CTkTabview (controle local, sempre claro)
        self.tabview = ctk.CTkTabview(self, fg_color="white")
        self.tabview.pack(fill="both", expand=True, padx=20, pady=20)
        self.tabview.add("Informações Principais")
        self.tabview.add("Endereço")
        self.tabview.add("Observações")

        # --- Aba 1: Informações Principais ---
        main_info_frame = ctk.CTkFrame(self.tabview.tab("Informações Principais"), fg_color="white")
        main_info_frame.pack(fill='both', expand=True, padx=20, pady=20)

        ctk.CTkLabel(main_info_frame, text="Nome Completo:*", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        self.name_entry = ctk.CTkEntry(main_info_frame, font=ModernUI.FONT_MAIN, width=40)
        self.name_entry.pack(fill="x", pady=(5, 15))

        ctk.CTkLabel(main_info_frame, text="CPF:", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        self.cpf_entry = ctk.CTkEntry(main_info_frame, font=ModernUI.FONT_MAIN)
        self.cpf_entry.pack(fill="x", pady=(5, 15))
        self.cpf_entry.bind("<KeyRelease>", format_cpf)

        ctk.CTkLabel(main_info_frame, text="E-mail:", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        self.email_entry = ctk.CTkEntry(main_info_frame, font=ModernUI.FONT_MAIN)
        self.email_entry.pack(fill="x", pady=(5, 15))

        ctk.CTkLabel(main_info_frame, text="Telefone:", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        self.phone_entry = ctk.CTkEntry(main_info_frame, font=ModernUI.FONT_MAIN)
        self.phone_entry.pack(fill="x", pady=(5, 15))
        self.phone_entry.bind("<KeyRelease>", format_phone)

        # --- Aba 2: Endereço ---
        address_frame = ctk.CTkFrame(self.tabview.tab("Endereço"), fg_color="white")
        address_frame.pack(fill='both', expand=True, padx=20, pady=20)

        cep_frame = ctk.CTkFrame(address_frame, fg_color='white')
        cep_frame.pack(fill='x')
        ctk.CTkLabel(cep_frame, text="CEP:", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")

        # <<< ALTERADO: Botão "Buscar" adicionado >>>
        self.cep_entry = ctk.CTkEntry(cep_frame, font=ModernUI.FONT_MAIN, width=120)
        self.cep_entry.pack(side='left', pady=(5, 15))
        self.cep_entry.bind("<KeyRelease>", format_cep)
        ctk.CTkButton(cep_frame, text="Buscar CEP", command=self._search_cep, fg_color="#3498db", text_color="white").pack(side='left', padx=10)

        street_frame = ctk.CTkFrame(address_frame, fg_color='white')
        street_frame.pack(fill='x')
        ctk.CTkLabel(street_frame, text="Logradouro (Rua/Av.):", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        self.street_entry = ctk.CTkEntry(street_frame, font=ModernUI.FONT_MAIN)
        self.street_entry.pack(fill='x', pady=(5, 15))

        num_comp_frame = ctk.CTkFrame(address_frame, fg_color='white')
        num_comp_frame.pack(fill='x', pady=(0, 15))

        num_frame = ctk.CTkFrame(num_comp_frame, fg_color='white')
        ctk.CTkLabel(num_frame, text="Número:", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        self.number_entry = ctk.CTkEntry(num_frame, font=ModernUI.FONT_MAIN, width=100)
        self.number_entry.pack(fill='x', pady=(5,0))
        num_frame.pack(side='left', fill='x', expand=True, padx=(0, 10))

        comp_frame = ctk.CTkFrame(num_comp_frame, fg_color='white')
        ctk.CTkLabel(comp_frame, text="Complemento:", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        self.complement_entry = ctk.CTkEntry(comp_frame, font=ModernUI.FONT_MAIN)
        self.complement_entry.pack(fill='x', pady=(5,0))
        comp_frame.pack(side='left', fill='x', expand=True)

        ctk.CTkLabel(address_frame, text="Bairro:", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        self.neighborhood_entry = ctk.CTkEntry(address_frame, font=ModernUI.FONT_MAIN)
        self.neighborhood_entry.pack(fill='x', pady=(5, 15))

        city_state_frame = ctk.CTkFrame(address_frame, fg_color='white')
        city_state_frame.pack(fill='x', pady=(0, 15))

        city_frame = ctk.CTkFrame(city_state_frame, fg_color='white')
        ctk.CTkLabel(city_frame, text="Cidade:", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        self.city_entry = ctk.CTkEntry(city_frame, font=ModernUI.FONT_MAIN)
        self.city_entry.pack(fill='x', pady=(5,0))
        city_frame.pack(side='left', fill='x', expand=True, padx=(0, 10))

        state_frame = ctk.CTkFrame(city_state_frame, fg_color='white')
        ctk.CTkLabel(state_frame, text="Estado (UF):", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        states = ["AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"]
        self.state_combobox = ctk.CTkOptionMenu(state_frame, values=states, width=100)
        self.state_combobox.pack(fill='x', pady=(5,0))
        # CTkOptionMenu uses set/get similar to combobox
        state_frame.pack(side='left', fill='x', expand=True)

        # --- Aba 3: Observações ---
        notes_frame = ctk.CTkFrame(self.tabview.tab("Observações"), fg_color="white")
        notes_frame.pack(fill='both', expand=True, padx=20, pady=20)
        ctk.CTkLabel(notes_frame, text="Informações Adicionais:", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT).pack(anchor="w")
        self.notes_text = ctk.CTkTextbox(notes_frame, height=160, width=400)
        self.notes_text.pack(fill='both', expand=True, pady=5)

        # --- Rodapé com botões e status ---
        footer_frame = ctk.CTkFrame(self, fg_color='white')
        footer_frame.pack(fill='x')
        self.status_label = ctk.CTkLabel(footer_frame, text="", font=ModernUI.FONT_MAIN)
        self.status_label.pack(pady=(0, 10), fill='x')

        self.btn_frame = ctk.CTkFrame(footer_frame, fg_color="white")
        self.btn_frame.pack(fill="x")

    # <<< NOVO: Métodos para busca de CEP >>>
    def _search_cep(self):
        cep = re.sub(r'\D', '', self.cep_entry.get())
        if len(cep) != 8:
            messagebox.showerror("Erro de CEP", "O CEP deve conter 8 dígitos.", parent=self)
            return

        # Roda a busca em uma thread para não travar a interface
        threading.Thread(target=self._fetch_and_fill_address, args=(cep,), daemon=True).start()
        try:
            self.status_label.configure(text="Buscando CEP...", text_color=ModernUI.DARK_TEXT)
        except Exception:
            self.status_label.config(text="Buscando CEP...", fg=ModernUI.DARK_TEXT)

    def _fetch_and_fill_address(self, cep):
        try:
            response = requests.get(f"https://viacep.com.br/ws/{cep}/json/", timeout=5)
            response.raise_for_status()
            address_data = response.json()

            if address_data.get("erro"):
                self.after(0, lambda: messagebox.showerror("Erro", "CEP não encontrado.", parent=self))
                self.after(0, self.status_label.config, {"text": ""})
            else:
                # Envia a atualização para a thread principal do Tkinter
                self.after(0, self._update_address_fields, address_data)
        except requests.exceptions.RequestException as e:
            self.after(0, lambda: messagebox.showerror("Erro de Rede", f"Não foi possível buscar o CEP: {e}", parent=self))
            self.after(0, self.status_label.config, {"text": ""})

    def _update_address_fields(self, data):
        """Atualiza os campos de endereço na interface (thread-safe)."""
        self.street_entry.delete(0, tk.END)
        self.street_entry.insert(0, data.get('logradouro', ''))

        self.neighborhood_entry.delete(0, tk.END)
        self.neighborhood_entry.insert(0, data.get('bairro', ''))

        self.city_entry.delete(0, tk.END)
        self.city_entry.insert(0, data.get('localidade', ''))

        self.state_combobox.set(data.get('uf', ''))

        try:
            self.status_label.configure(text="Endereço preenchido!", text_color=ModernUI.SUCCESS)
        except Exception:
            self.status_label.config(text="Endereço preenchido!", fg=ModernUI.SUCCESS)
        self.number_entry.focus_set() # Move o foco para o campo de número

    def _collect_data(self):
        """Coleta todos os dados dos campos do formulário."""
        return {
            "name": self.name_entry.get().strip(),
            "cpf": re.sub(r'\D', '', self.cpf_entry.get()),
            "email": self.email_entry.get().strip(),
            "phone": re.sub(r'\D', '', self.phone_entry.get()),
            "address": {
                "cep": re.sub(r'\D', '', self.cep_entry.get()),
                "street": self.street_entry.get().strip(),
                "number": self.number_entry.get().strip(),
                "complement": self.complement_entry.get().strip(),
                "neighborhood": self.neighborhood_entry.get().strip(),
                "city": self.city_entry.get().strip(),
                "state": self.state_combobox.get()
            },
            "notes": self.notes_text.get("1.0", tk.END).strip()
        }

    def _validate_inputs(self, data):
        """Valida os dados coletados."""
        if not data['name'] or len(data['name']) < 2:
            return "O nome deve ter pelo menos 2 caracteres."

        if data['cpf']:
            if not is_valid_cpf(data['cpf']):
                return "CPF inválido."

        if data['email']:
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, data['email']):
                return "Formato de e-mail inválido."
        return None

class CustomerRegistrationDialog(CustomerFormBase):
    def __init__(self, parent, api_client: ApiClient, refresh_callback=None):
        super().__init__(parent, api_client, refresh_callback)
        self.title("Cadastrar Novo Cliente")
        self.header_label.configure(text="Cadastro de Cliente")

        ctk.CTkButton(self.btn_frame, text="Cadastrar Cliente", command=self.register_customer,
                      fg_color=ModernUI.SUCCESS, text_color="white").pack(side='left', padx=(0, 10))
        ctk.CTkButton(self.btn_frame, text="Cancelar", command=self.destroy,
                      fg_color=ModernUI.GRAY, text_color="white").pack(side='left')

    def register_customer(self):
        customer_data = self._collect_data()

        error_message = self._validate_inputs(customer_data)
        if error_message:
            self.status_label.configure(text=error_message, text_color=ModernUI.ERROR)
            return

        success = self.api_client.register_customer(customer_data)

        if success:
            messagebox.showinfo("Sucesso", "Cliente cadastrado com sucesso!", parent=self)
            if self.refresh_callback:
                self.refresh_callback()
            self.destroy()
        else:
            self.status_label.configure(text="Falha ao cadastrar. Verifique os dados ou a conexão.", text_color=ModernUI.ERROR)

class EditCustomerDialog(CustomerFormBase):
    def __init__(self, parent, customer_data, api_client, refresh_callback):
        self.customer_data = customer_data
        super().__init__(parent, api_client, refresh_callback)
        self.title("Editar Cliente")
        self.header_label.configure(text="Editar Cliente")

        ctk.CTkButton(self.btn_frame, text="Salvar Alterações", command=self.save_changes,
                      fg_color=ModernUI.SUCCESS, text_color="white").pack(side='left', padx=(0, 10))
        ctk.CTkButton(self.btn_frame, text="Cancelar", command=self.destroy,
                      fg_color=ModernUI.GRAY, text_color="white").pack(side='left')

        self._populate_form()

    def _populate_form(self):
        """Preenche o formulário com os dados do cliente existente."""
        self.name_entry.insert(0, self.customer_data.get('name', ''))
        self.cpf_entry.insert(0, self.customer_data.get('cpf', ''))
        self.email_entry.insert(0, self.customer_data.get('email', ''))
        self.phone_entry.insert(0, self.customer_data.get('phone', ''))

        address = self.customer_data.get('address', {})
        self.cep_entry.insert(0, address.get('cep', ''))
        self.street_entry.insert(0, address.get('street', ''))
        self.number_entry.insert(0, address.get('number', ''))
        self.complement_entry.insert(0, address.get('complement', ''))
        self.neighborhood_entry.insert(0, address.get('neighborhood', ''))
        self.city_entry.insert(0, address.get('city', ''))
        self.state_combobox.set(address.get('state', ''))

        self.notes_text.insert("1.0", self.customer_data.get('notes', ''))

        self.cpf_entry.event_generate("<KeyRelease>")
        self.cep_entry.event_generate("<KeyRelease>")
        self.phone_entry.event_generate("<KeyRelease>")

    def save_changes(self):
        updated_data = self._collect_data()
        updated_data['id'] = self.customer_data['id']

        error_message = self._validate_inputs(updated_data)
        if error_message:
            self.status_label.configure(text=error_message, text_color=ModernUI.ERROR)
            return

        success = self.api_client.update_customer(updated_data['id'], updated_data)
        if success:
            messagebox.showinfo("Sucesso", "Cliente atualizado com sucesso!", parent=self)
            if self.refresh_callback:
                self.refresh_callback()
            self.destroy()
        else:
            self.status_label.configure(text="Falha ao atualizar. Tente novamente.", text_color=ModernUI.ERROR)

class CustomerManagementPanel(ctk.CTkFrame):
    def __init__(self, parent, api_client: ApiClient):
        super().__init__(parent)
        self.api_client = api_client
        self.all_customers = []
        self.setup_ui()
        self.run_in_thread(self.load_customers)

    def run_in_thread(self, func, *args):
        thread = threading.Thread(target=func, args=args, daemon=True)
        thread.start()

    def setup_ui(self):
        self.main_frame = ctk.CTkFrame(self, fg_color=ModernUI.LIGHT_BG)
        self.main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        self.customer_list_frame = ctk.CTkFrame(self.main_frame, fg_color="white")
        self.customer_list_frame.pack(side="left", fill="both", expand=True)

        header_frame = ctk.CTkFrame(self.customer_list_frame, fg_color=ModernUI.PRIMARY, height=60)
        header_frame.pack(fill="x")
        try:
            header_frame.pack_propagate(False)
        except Exception:
            pass
        ctk.CTkLabel(header_frame, text="Clientes Cadastrados", font=ModernUI.FONT_SUBTITLE,
                text_color="white").pack(side="left", padx=15, pady=15)

        ctk.CTkButton(
            header_frame, text="✚ Novo Cliente",
            command=self.open_registration_modal,
            fg_color=ModernUI.SUCCESS, text_color="white"
        ).pack(side="right", padx=15)

        search_frame = ctk.CTkFrame(self.customer_list_frame, fg_color="white")
        search_frame.pack(fill="x")
        try:
            search_frame.pack_propagate(False)
        except Exception:
            pass
        self.search_var = tk.StringVar()
        search_entry = ctk.CTkEntry(search_frame, textvariable=self.search_var,
                               font=ModernUI.FONT_MAIN)
        search_entry.pack(side="left", padx=15, pady=10, fill="x", expand=True)
        self.search_var.trace("w", lambda *args: self.search_customers())

        action_buttons_frame = ctk.CTkFrame(search_frame, fg_color="white")
        action_buttons_frame.pack(side="right", padx=15, pady=10)

        ctk.CTkButton(action_buttons_frame, text="↻ Atualizar",
                                     command=lambda: self.run_in_thread(self.load_customers),
                                     fg_color=ModernUI.ACCENT, text_color="white").pack(side="left", padx=(0, 10))

        ctk.CTkButton(action_buttons_frame, text="Importar CSV",
                                     command=self.import_from_csv,
                                     fg_color="#3498db", text_color="white").pack(side="left")

        tree_frame = ctk.CTkFrame(self.customer_list_frame, fg_color="white")
        tree_frame.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(tree_frame)
        scrollbar.pack(side="right", fill="y")

        # Estilo claro específico para esta Treeview (não afeta o restante do PDV)
        try:
            tv_style = ttk.Style(self)
            tv_style.configure('Customer.Treeview', background='white', fieldbackground='white',
                               foreground=ModernUI.DARK_TEXT, rowheight=28)
            tv_style.configure('Customer.Treeview.Heading', background='#E5E7EB',
                               foreground=ModernUI.DARK_TEXT, font=ModernUI.FONT_BOLD)
            tv_style.map('Customer.Treeview',
                         background=[('selected', '#c7d2fe')],
                         foreground=[('selected', ModernUI.DARK_TEXT)])
            tree_style_name = 'Customer.Treeview'
        except Exception:
            tree_style_name = ''

        self.tree = ttk.Treeview(tree_frame,
                               columns=("id", "nome", "cpf", "telefone", "cidade"),
                               show="headings", yscrollcommand=scrollbar.set,
                               style=tree_style_name)
        self.tree.heading("id", text="ID")
        self.tree.heading("nome", text="Nome")
        self.tree.heading("cpf", text="CPF")
        self.tree.heading("telefone", text="Telefone")
        self.tree.heading("cidade", text="Cidade")

        self.tree.column("id", width=0, stretch=False)
        self.tree.column("nome", width=250)
        self.tree.column("cpf", width=120)
        self.tree.column("telefone", width=120)
        self.tree.column("cidade", width=150)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.tree.yview)
        self.tree.bind("<<TreeviewSelect>>", self.on_customer_select)
        self.tree.bind("<Double-1>", lambda e: self.edit_customer())

        actions_frame = ctk.CTkFrame(self.customer_list_frame, fg_color="white")
        actions_frame.pack(fill='x', padx=15, pady=(0, 15))

        self.edit_button = ctk.CTkButton(actions_frame, text="Editar Cliente", command=self.edit_customer,
                                         fg_color=ModernUI.ACCENT, text_color="white")
        self.edit_button.pack(side='left', padx=(0, 10))

        self.delete_button = ctk.CTkButton(actions_frame, text="Excluir Cliente", command=self.delete_customer,
                                           fg_color=ModernUI.ERROR, text_color="white")
        self.delete_button.pack(side='left')

        try:
            self.edit_button.configure(state='disabled')
            self.delete_button.configure(state='disabled')
        except Exception:
            try:
                self.edit_button.configure(state='disabled')
                self.delete_button.configure(state='disabled')
            except Exception:
                self.edit_button.config(state=tk.DISABLED)
                self.delete_button.config(state=tk.DISABLED)

    def import_from_csv(self):
        filepath = filedialog.askopenfilename(
            title="Selecionar arquivo CSV de clientes",
            filetypes=[("Arquivos CSV", "*.csv")]
        )
        if not filepath: return
        self.run_in_thread(self._process_csv_import, filepath)
        messagebox.showinfo("Importação Iniciada",
                          "A importação dos clientes foi iniciada. "
                          "Você será notificado quando terminar.", parent=self)

    def _process_csv_import(self, filepath):
        success_count, error_count, errors = 0, 0, []
        try:
            with open(filepath, mode='r', encoding='utf-8-sig') as file:
                reader = csv.DictReader(file, delimiter=';')
                for i, row in enumerate(reader, 2):
                    data = {
                        'name': row.get('Nome', '').strip(),
                        'cpf': row.get('CPF', '').strip(),
                        'email': row.get('Email', '').strip(),
                        'phone': row.get('Telefone', '').strip(),
                    }
                    error_msg = self._validate_csv_row(data)
                    if error_msg:
                        errors.append(f"Linha {i}: {error_msg} (Cliente: '{data['name']}')")
                        error_count += 1
                        continue
                    if self.api_client.register_customer(data):
                        success_count += 1
                    else:
                        errors.append(f"Linha {i}: Falha ao cadastrar '{data['name']}' via API.")
                        error_count += 1
        except Exception as e:
            errors.append(f"Erro geral: {e}")
            error_count += 1

        self.after(0, self._show_import_summary, success_count, error_count, errors)
        self.load_customers()

    def _validate_csv_row(self, data):
        base_form = CustomerFormBase(self, self.api_client)
        error = base_form._validate_inputs(data)
        base_form.destroy()
        return error

    def _show_import_summary(self, success, errors_count, error_details):
        message = f"Importação concluída!\n\nSucessos: {success}\nErros: {errors_count}"
        if error_details:
            details = "\n".join(error_details[:5])
            if len(error_details) > 5: details += "\n..."
            message += f"\n\nDetalhes dos erros:\n{details}"
            messagebox.showwarning("Relatório de Importação", message, parent=self)
        else:
            messagebox.showinfo("Relatório de Importação", message, parent=self)

    def open_registration_modal(self):
        CustomerRegistrationDialog(self, self.api_client,
                                 refresh_callback=lambda: self.run_in_thread(self.load_customers))

    def _populate_tree(self, customers):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for customer in customers:
            address = customer.get("address", {})
            city_state = f"{address.get('city', '')} - {address.get('state', '')}".strip(" -")

            cpf = customer.get('cpf', '')
            if len(cpf) == 11:
                cpf = f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"

            self.tree.insert("", "end", values=(
                customer.get("id", ""),
                customer.get("name", ""),
                cpf,
                customer.get("phone", ""),
                city_state
            ))

        for i, item in enumerate(self.tree.get_children()):
            tags = ('evenrow',) if i % 2 == 0 else ('oddrow',)
            self.tree.item(item, tags=tags)

        self.tree.tag_configure('evenrow', background='#f8f9fa')
        self.tree.tag_configure('oddrow', background='white')

    def load_customers(self):
        customers = self.api_client.get_customers()
        if customers is None:
            self.after(0, lambda: messagebox.showerror("Erro de Conexão",
                                                     "Não foi possível carregar os clientes."))
            return

        self.all_customers = sorted(customers, key=lambda c: c.get('name', '').lower())
        self.after(0, self._populate_tree, self.all_customers)

    def search_customers(self):
        search_term = self.search_var.get().lower()
        if not search_term:
            self._populate_tree(self.all_customers)
        else:
            filtered = [c for c in self.all_customers if (
                search_term in c.get("name", "").lower() or
                search_term in c.get("email", "").lower() or
                search_term in c.get("phone", "").lower() or
                search_term in c.get("cpf", "").lower()
            )]
            self._populate_tree(filtered)

    def on_customer_select(self, event=None):
        if self.tree.selection():
            try:
                self.edit_button.configure(state='normal')
                self.delete_button.configure(state='normal')
            except Exception:
                self.edit_button.config(state=tk.NORMAL)
                self.delete_button.config(state=tk.NORMAL)
        else:
            try:
                self.edit_button.configure(state='disabled')
                self.delete_button.configure(state='disabled')
            except Exception:
                self.edit_button.config(state=tk.DISABLED)
                self.delete_button.config(state=tk.DISABLED)

    def edit_customer(self):
        selected = self.tree.selection()
        if not selected: return

        customer_id = self.tree.item(selected[0])["values"][0]
        customer_data = next((c for c in self.all_customers if c['id'] == customer_id), None)

        if customer_data:
            EditCustomerDialog(self, customer_data, self.api_client,
                              refresh_callback=lambda: self.run_in_thread(self.load_customers))
        else:
            messagebox.showerror("Erro", "Não foi possível encontrar os dados completos do cliente.")

    def delete_customer(self):
        selected = self.tree.selection()
        if not selected: return

        customer_id, customer_name = self.tree.item(selected[0])["values"][0:2]

        if not messagebox.askyesno("Confirmar Exclusão",
                                 f"Tem certeza que deseja excluir '{customer_name}'?"):
            return

        success = self.api_client.delete_customer(customer_id)
        if success:
            messagebox.showinfo("Sucesso", "Cliente excluído com sucesso!")
            self.run_in_thread(self.load_customers)
        else:
            messagebox.showerror("Erro", "Falha ao excluir o cliente.")
