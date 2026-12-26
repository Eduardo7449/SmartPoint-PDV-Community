import os
import tkinter as tk
from tkinter import ttk, colorchooser, messagebox, filedialog
import customtkinter as ctk
import qrcode
import webbrowser
from PIL import ImageTk

CATALOG_SUFFIX = os.getenv("CATALOG_SUFFIX", ".example.test")

class OnlineCatalogPanel(ctk.CTkFrame):
    """
    Painel redesenhado com estilos 100% encapsulados, aplicando
    configurações de aparência diretamente nos widgets para evitar vazamentos.
    """
    def __init__(self, parent, api_client):
        super().__init__(parent)
        try:
            self.configure(fg_color="#F7F7F7")
        except Exception:
            pass

        self.api_client = api_client
        self.pages = {}
        self.nav_buttons = {}
        self.widget_vars = {}
        self.qr_pil_image = None # Variável para armazenar a imagem do QR Code
        self._qr_display_size = None  # Tamanho atual do QR exibido
        self._resize_after_id = None
        self._toplevel_ref = None
        self._toplevel_configure_bind_id = None

        self.setup_styles()
        self.setup_ui()
        self.load_settings()
        self.show_page("horario")

    def _panel_alive(self) -> bool:
        try:
            return bool(self.winfo_exists())
        except Exception:
            return False

    @staticmethod
    def _widget_alive(widget) -> bool:
        try:
            return bool(widget) and bool(widget.winfo_exists())
        except Exception:
            return False

    @classmethod
    def _safe_widget_width(cls, widget, fallback: int = 0) -> int:
        try:
            if cls._widget_alive(widget):
                return int(widget.winfo_width())
        except Exception:
            pass
        return int(fallback)

    @classmethod
    def _safe_widget_height(cls, widget, fallback: int = 0) -> int:
        try:
            if cls._widget_alive(widget):
                return int(widget.winfo_height())
        except Exception:
            pass
        return int(fallback)

    def _cleanup_resize_binding(self):
        if self._resize_after_id is not None:
            try:
                self.after_cancel(self._resize_after_id)
            except Exception:
                pass
            self._resize_after_id = None

        if self._widget_alive(self._toplevel_ref) and self._toplevel_configure_bind_id:
            try:
                self._toplevel_ref.unbind("<Configure>", self._toplevel_configure_bind_id)
            except Exception:
                pass
        self._toplevel_ref = None
        self._toplevel_configure_bind_id = None

    def _on_panel_destroy(self, event=None):
        if event is not None and event.widget is not self:
            return
        self._cleanup_resize_binding()

    def setup_styles(self):
        s = ttk.Style(self)
        s.configure('Catalog.Nav.TButton', font=('Segoe UI Semibold', 11), padding=(20, 8), borderwidth=0, relief="flat", background='#EAEAEA', foreground='#555555')
        s.map('Catalog.Nav.TButton',
              background=[('active', '#D5D5D5'), ('selected', '#FFFFFF')],
              foreground=[('selected', '#000000')])

        s.configure('Catalog.Success.TButton', font=('Segoe UI Semibold', 12), padding=(20, 10), background='#28a745', foreground='white', borderwidth=0)
        s.map('Catalog.Success.TButton', background=[('active', '#218838')])

    def setup_ui(self):
        top_frame = ctk.CTkFrame(self, fg_color="#F7F7F7")
        top_frame.pack(fill="x", side="top")

        ctk.CTkLabel(top_frame, text="Configurações do Catálogo Online",
                               font=('Segoe UI Semibold', 18), text_color="#333333").pack(side="left", anchor="w", padx=20, pady=20)

        self.nav_frame = ctk.CTkFrame(self, fg_color="#F7F7F7")
        self.nav_frame.pack(fill="x", side="top")

        self.content_frame = ctk.CTkFrame(self, fg_color="#F7F7F7")
        self.content_frame.pack(fill="both", expand=True)

        # --- ALTERAÇÃO AQUI: Removida a página "catalogo" ---
        page_names = ["horario", "estabelecimento", "pagamento", "aparencia", "pedido"]
        for name in page_names:
            frm = ctk.CTkFrame(self.content_frame, fg_color="#FFFFFF")
            self.pages[name] = frm

        self.create_nav_buttons()
        self.create_horario_page()
        self.create_estabelecimento_page()
        self.create_pagamento_page()
        self.create_aparencia_page()
        self.create_pedido_page()

        bottom_frame = ctk.CTkFrame(self, fg_color="#F7F7F7")
        bottom_frame.pack(fill='x', side='bottom')
        ctk.CTkButton(bottom_frame, text="Salvar Alterações", command=self.save_settings,
                      fg_color="#28a745", text_color="white").pack(side="right", padx=20, pady=20)

        # Observa redimensionamentos da janela para ajustar QR em telas menores
        try:
            self._toplevel_ref = self.winfo_toplevel()
            self._toplevel_configure_bind_id = self._toplevel_ref.bind(
                "<Configure>",
                self._on_toplevel_resize,
                add="+",
            )
            # Garante um recalculo após o primeiro layout
            self.after(200, self._on_toplevel_resize)
        except Exception:
            pass
        try:
            self.bind("<Destroy>", self._on_panel_destroy, add="+")
        except Exception:
            pass

    def create_nav_buttons(self):
        # --- ALTERAÇÃO AQUI: Removido "Catálogo" e renomeado "Estabelecimento" ---
        nav_config = {
            "horario": "🕒 Horário",
            "estabelecimento": "🔗 Catálogo",
            "pagamento": "💳 Formas de Pagamento",
            "aparencia": "🎨 Aparência",
            "pedido": "📦 Pedido"
        }
        for name, text in nav_config.items():
            btn = ctk.CTkButton(self.nav_frame, text=text, command=lambda n=name: self.show_page(n),
                                fg_color="#EAEAEA", text_color="#555555")
            btn.pack(side="left", padx=(10, 10), pady=(10, 10))
            self.nav_buttons[name] = btn

    def show_page(self, page_name):
        for name, page in self.pages.items():
            page.pack_forget()
        self.pages[page_name].pack(fill="both", expand=True)

        for name, btn in self.nav_buttons.items():
            if name == page_name:
                try:
                    btn.configure(fg_color="#2563EB", text_color="white")
                except Exception:
                    pass
            else:
                try:
                    btn.configure(fg_color="#EAEAEA", text_color="#555555")
                except Exception:
                    pass

        # Ao entrar na aba de catálogo, recalcula o tamanho do QR para evitar cortes
        if page_name == "estabelecimento":
            try:
                self.after(50, self._on_toplevel_resize)
            except Exception:
                pass

    def create_horario_page(self):
        page = self.pages["horario"]
        self.widget_vars["hours"] = {}

        ctk.CTkLabel(page, text="Dia da Semana", font=('Segoe UI Semibold', 10)).grid(row=0, column=0, padx=5, pady=10)
        ctk.CTkLabel(page, text="Status", font=('Segoe UI Semibold', 10)).grid(row=0, column=1, padx=5, pady=10)
        ctk.CTkLabel(page, text="Abertura", font=('Segoe UI Semibold', 10)).grid(row=0, column=2, padx=5, pady=10)
        ctk.CTkLabel(page, text="Fechamento", font=('Segoe UI Semibold', 10)).grid(row=0, column=3, padx=5, pady=10)

        days = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
        for i, day in enumerate(days):
            ctk.CTkLabel(page, text=day).grid(row=i + 1, column=0, sticky="w", padx=5, pady=5)
            status_var = tk.StringVar(value="Aberto")
            opens_var = tk.StringVar(value="08:00")
            closes_var = tk.StringVar(value="18:00")
            status_menu = ctk.CTkOptionMenu(page, variable=status_var, values=["Aberto", "Fechado"], width=120)
            opens_entry = ctk.CTkEntry(page, textvariable=opens_var, width=80)
            closes_entry = ctk.CTkEntry(page, textvariable=closes_var, width=80)
            status_menu.grid(row=i + 1, column=1, padx=5, pady=2)
            opens_entry.grid(row=i + 1, column=2, padx=5, pady=2)
            closes_entry.grid(row=i + 1, column=3, padx=5, pady=2)
            def create_toggle_callback(s_var=status_var, op_e=opens_entry, cl_e=closes_entry):
                def toggle_state(event=None):
                    state = "normal" if s_var.get() == "Aberto" else "disabled"
                    try:
                        op_e.configure(state=state)
                        cl_e.configure(state=state)
                    except Exception:
                        op_e.config(state=state)
                        cl_e.config(state=state)
                return toggle_state
            callback = create_toggle_callback()
            try:
                status_menu.configure(command=lambda _v=None: callback())
            except Exception:
                status_menu.bind("<<ComboboxSelected>>", callback)
            callback()
            self.widget_vars["hours"][day] = {"status": status_var, "opens": opens_var, "closes": closes_var}

    # --- ALTERAÇÃO AQUI: Conteúdo do catálogo foi movido para este método ---
    def create_estabelecimento_page(self):
        page = self.pages["estabelecimento"]
        self.widget_vars["establishment"] = {}

        # Frame principal agora usa grid para melhor alinhamento
        frame = ctk.CTkFrame(page, fg_color='white')
        frame.pack(fill='x', expand=True)
        frame.columnconfigure(0, weight=1) # Faz a coluna expandir

        # --- Seção do Estabelecimento ---
        ctk.CTkLabel(frame, text="URL do Cardápio Online:", font=('Segoe UI Semibold', 12)).grid(row=0, column=0, sticky="w", pady=(0, 5))
        url_frame = ctk.CTkFrame(frame, fg_color='white')
        url_frame.grid(row=1, column=0, sticky='ew', pady=(0, 20))
        self.widget_vars["establishment"]["urlname"] = tk.StringVar()
        self.widget_vars["establishment"]["urlname"].trace_add("write", self.update_qr_code)
        url_entry = ctk.CTkEntry(url_frame, textvariable=self.widget_vars["establishment"]["urlname"], width=240)
        url_entry.pack(side='left')
        ctk.CTkLabel(url_frame, text=CATALOG_SUFFIX).pack(side='left', padx=(5,0))

        ctk.CTkLabel(frame, text="Opções de Entrega:", font=('Segoe UI Semibold', 12)).grid(row=2, column=0, sticky="w", pady=(10, 5))
        self.widget_vars["establishment"]["delivery"] = tk.BooleanVar(value=True)
        self.widget_vars["establishment"]["pickup"] = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(frame, text="Aceita Entrega (Delivery)", variable=self.widget_vars["establishment"]["delivery"]).grid(row=3, column=0, sticky="w")
        ctk.CTkCheckBox(frame, text="Aceita Retirada no Local", variable=self.widget_vars["establishment"]["pickup"]).grid(row=4, column=0, sticky="w")

        # --- Separador ---
        ctk.CTkFrame(frame, fg_color="#E0E0E0", height=1).grid(row=5, column=0, sticky='ew', pady=25)

        # --- Seção do Catálogo (QR Code) ---
        catalogo_frame = ctk.CTkFrame(frame, fg_color='white')
        catalogo_frame.grid(row=6, column=0, sticky='ew')
        catalogo_frame.columnconfigure(0, weight=1) # Centraliza o conteúdo
        catalogo_frame.columnconfigure(2, weight=1)

        qr_content_frame = ctk.CTkFrame(catalogo_frame, fg_color='white')
        qr_content_frame.grid(row=0, column=1) # Frame no meio para centralizar

        ctk.CTkLabel(qr_content_frame, text="QR Code do seu Cardápio", font=('Segoe UI Semibold', 14)).pack(pady=(0, 10))

        # Linha com texto à esquerda, QR no centro e ações à direita
        qr_row_frame = ctk.CTkFrame(qr_content_frame, fg_color='white')
        qr_row_frame.pack()

        explanation_text = "Seus clientes podem escanear este código com a câmera do celular para acessar o cardápio online."
        info_frame = ctk.CTkFrame(qr_row_frame, fg_color='white')
        info_frame.pack(side='left', padx=(0, 12), anchor='n')
        ctk.CTkLabel(info_frame, text=explanation_text, font=('Segoe UI', 10), wraplength=220, justify='left').pack(anchor='w', pady=(10, 0))

        self.qr_code_label = ctk.CTkLabel(qr_row_frame, text="Defina uma URL para gerar o QR Code.",
                                      font=('Segoe UI', 10), fg_color='#F0F0F0')
        self.qr_code_label.pack(side='left', pady=10)

        actions_frame = ctk.CTkFrame(qr_row_frame, fg_color='white')
        actions_frame.pack(side='left', padx=(12, 0), anchor='n')
        ctk.CTkButton(actions_frame, text="Salvar QR Code", command=self.save_qr_code).pack(anchor='n', pady=(10, 6))
        ctk.CTkButton(actions_frame, text="Abrir no Navegador", command=self.open_catalog_in_browser).pack(anchor='n')

        # Guarda referências para cálculo do espaço disponível
        self._qr_container = qr_content_frame
        self._qr_row = qr_row_frame
        self._qr_actions = actions_frame
        self._qr_info = info_frame

    def create_pagamento_page(self):
        page = self.pages["pagamento"]
        self.widget_vars["paymentMethods"] = {}
        ctk.CTkLabel(page, text="Marque as formas de pagamento aceitas:", font=('Segoe UI Semibold', 12)).pack(anchor='w', pady=(0, 15))
        payment_options = ["Dinheiro", "Cartão de Crédito", "Cartão de Débito", "Pix", "Vale Refeição (VR)", "Vale Alimentação (VA)"]
        checkbox_frame = ctk.CTkFrame(page, fg_color='white')
        checkbox_frame.pack(fill='x', expand=True)
        for option in payment_options:
            var = tk.BooleanVar()
            cb = ctk.CTkCheckBox(checkbox_frame, text=option, variable=var)
            cb.pack(anchor='w', padx=10, pady=5)
            self.widget_vars["paymentMethods"][option] = var

    def create_aparencia_page(self):
        page = self.pages["aparencia"]
        self.widget_vars["colors"] = {}
        ctk.CTkLabel(page, text="Cores do Tema", font=('Segoe UI Semibold', 12)).pack(anchor='w', pady=(0, 10))
        color_options = {"headerColor": "Cor do Cabeçalho", "textColor": "Cor do Texto", "buttonColor": "Cor dos Botões"}
        for key, label in color_options.items():
            frame = ctk.CTkFrame(page, fg_color='white')
            frame.pack(fill='x', pady=5)
            ctk.CTkLabel(frame, text=f"{label}:", width=180).pack(side='left', anchor='w')
            color_var = tk.StringVar(value="#FFFFFF")
            preview = ctk.CTkFrame(frame, fg_color=color_var.get(), width=25, height=25, corner_radius=4)
            preview.pack(side='left', padx=10)
            entry = ctk.CTkEntry(frame, textvariable=color_var, width=120)
            entry.pack(side='left')
            def create_color_chooser(c_var=color_var, c_preview=preview, l=label):
                def choose_color():
                    color_code = colorchooser.askcolor(title=f"Escolha a {l}")
                    if color_code and color_code[1]:
                        c_var.set(color_code[1])
                        try:
                            c_preview.configure(fg_color=color_code[1])
                        except Exception:
                            pass
                return choose_color
            ctk.CTkButton(frame, text="Escolher...", command=create_color_chooser()).pack(side='left', padx=10)
            self.widget_vars["colors"][key] = {"var": color_var, "preview": preview}
        ctk.CTkLabel(page, text="CSS Customizado:", font=('Segoe UI Semibold', 12)).pack(anchor='w', pady=(20, 10))
        self.custom_css_text = ctk.CTkTextbox(page, height=220, width=640)
        self.custom_css_text.pack(fill='x', expand=True)
        self.widget_vars['customCss'] = self.custom_css_text

    def create_pedido_page(self):
        page = self.pages["pedido"]
        self.widget_vars["values"] = {}
        frame = ctk.CTkFrame(page, fg_color='white')
        frame.pack(fill='x')
        fields = {"prepTime": "Tempo de Preparo (Ex: 25-35 min)", "minOrder": "Pedido Mínimo (R$)", "deliveryFee": "Taxa de Entrega (R$)"}
        for i, (key, label) in enumerate(fields.items()):
            ctk.CTkLabel(frame, text=f"{label}:", width=300, anchor='w').grid(row=i, column=0, sticky='w', pady=5)
            var = tk.StringVar()
            ctk.CTkEntry(frame, textvariable=var).grid(row=i, column=1, sticky='ew', padx=10)
            self.widget_vars["values"][key] = var

    def update_qr_code(self, *args):
        if not self._panel_alive():
            return
        # A URL pode não ter sido criada ainda quando o trace é chamado pela primeira vez
        if not hasattr(self, 'qr_code_label') or not self._widget_alive(getattr(self, 'qr_code_label', None)):
            return

        url_name = self.widget_vars["establishment"]["urlname"].get().strip()
        if not url_name:
            self.qr_code_label.configure(image='', text="Defina uma URL para gerar o QR Code.")
            self.qr_pil_image = None
            return

        full_url = f"https://{url_name}{CATALOG_SUFFIX}"

        try:
            qr = qrcode.QRCode(version=1, box_size=10, border=4)
            qr.add_data(full_url)
            qr.make(fit=True)

            self.qr_pil_image = qr.make_image(fill='black', back_color='white')

            # Define tamanho do QR conforme espaço/tela (máx 250px)
            size = self._compute_qr_display_size()
            self._qr_display_size = size
            display_img = self.qr_pil_image.resize((size, size))

            photo_img = ImageTk.PhotoImage(display_img)
            self.qr_code_label.configure(image=photo_img, text="")
            self.qr_code_label.image = photo_img
        except Exception as e:
            print(f"Erro ao gerar QR Code: {e}")
            self.qr_code_label.configure(image='', text="Erro ao gerar QR Code.")
            self.qr_pil_image = None

    def _on_toplevel_resize(self, event=None):
        # Reajusta a imagem do QR quando a janela muda de tamanho
        if not self._panel_alive():
            return
        if not hasattr(self, 'qr_code_label') or not self.qr_pil_image:
            return
        if not self._widget_alive(getattr(self, 'qr_code_label', None)):
            return
        if self._resize_after_id is not None:
            try:
                self.after_cancel(self._resize_after_id)
            except Exception:
                pass
        self._resize_after_id = self.after(80, self._apply_qr_resize)

    def _apply_qr_resize(self):
        self._resize_after_id = None
        if not self._panel_alive():
            return
        if not hasattr(self, 'qr_code_label') or not self.qr_pil_image:
            return
        if not self._widget_alive(getattr(self, 'qr_code_label', None)):
            return
        new_size = self._compute_qr_display_size()
        if self._qr_display_size is None or abs(new_size - self._qr_display_size) >= 8:
            self._qr_display_size = new_size
            try:
                display_img = self.qr_pil_image.resize((new_size, new_size))
                photo_img = ImageTk.PhotoImage(display_img)
                self.qr_code_label.configure(image=photo_img, text="")
                self.qr_code_label.image = photo_img
            except Exception:
                pass

    def _compute_qr_display_size(self):
        if not self._panel_alive():
            return 180

        # Calcula tamanho ideal do QR: limita por largura (descontando as ações à direita) e por altura visível
        max_size = 250
        min_size = 100
        pad_w = 40  # margem horizontal aproximada
        right_reserve = 0
        left_reserve = 0
        try:
            if hasattr(self, '_qr_actions') and self._widget_alive(self._qr_actions):
                right_reserve = self._qr_actions.winfo_width()
                if right_reserve <= 1:
                    right_reserve = 160  # estimativa até o layout estabilizar
        except Exception:
            right_reserve = 160
        try:
            if hasattr(self, '_qr_info') and self._widget_alive(self._qr_info):
                left_reserve = self._qr_info.winfo_width()
                if left_reserve <= 1:
                    left_reserve = 200  # estimativa até o layout estabilizar
        except Exception:
            left_reserve = 200
        # Limite por largura disponível
        row_w = self._safe_widget_width(getattr(self, "_qr_row", None), fallback=0)
        container_w = self._safe_widget_width(getattr(self, "_qr_container", None), fallback=0)
        top_w = self._safe_widget_width(self._toplevel_ref, fallback=900)
        if row_w > 1:
            avail_w = row_w - pad_w - right_reserve - left_reserve
        elif container_w > 1:
            avail_w = container_w - pad_w - right_reserve - left_reserve
        else:
            avail_w = int(top_w * 0.35)
        # Limite por altura disponível (porção da área visível)
        content_h = self._safe_widget_height(getattr(self, "content_frame", None), fallback=0)
        if content_h <= 1:
            content_h = self._safe_widget_height(self._toplevel_ref, fallback=700)
        avail_h = int(content_h * 0.28)
        available = max(min(avail_w, avail_h), min_size)
        return int(min(max(available, min_size), max_size))

    def open_catalog_in_browser(self):
        url_name = ""
        try:
            url_name = self.widget_vars["establishment"]["urlname"].get().strip()
        except Exception:
            pass
        if not url_name:
            messagebox.showwarning("Aviso", "Defina a URL do cardápio para abrir no navegador.", parent=self)
            return
        full_url = f"https://{url_name}{CATALOG_SUFFIX}"
        try:
            webbrowser.open(full_url)
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível abrir o navegador.\n{e}", parent=self)

    def save_qr_code(self):
        if not self.qr_pil_image:
            messagebox.showwarning("Aviso", "Nenhum QR Code foi gerado ainda. Verifique a URL do cardápio.", parent=self)
            return

        filepath = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("Imagens PNG", "*.png"), ("Todos os arquivos", "*.*")],
            initialfile="qrcode_cardapio.png",
            title="Salvar QR Code"
        )

        if filepath:
            try:
                self.qr_pil_image.save(filepath)
                messagebox.showinfo("Sucesso", f"QR Code salvo com sucesso em:\n{filepath}", parent=self)
            except Exception as e:
                messagebox.showerror("Erro ao Salvar", f"Não foi possível salvar a imagem.\nErro: {e}", parent=self)

    def load_settings(self):
        settings = self.api_client.get_catalog_settings()
        if not settings:
            messagebox.showwarning("Aviso", "Nenhuma configuração encontrada.", parent=self)
            return

        hours_data = settings.get("hours", {})
        for day, data in hours_data.items():
            if day in self.widget_vars["hours"]:
                widgets = self.widget_vars["hours"][day]
                widgets["status"].set(data.get("status", "Fechado"))
                widgets["opens"].set(data.get("opens", "00:00"))
                widgets["closes"].set(data.get("closes", "00:00"))

        self.widget_vars["establishment"]["urlname"].set(settings.get("urlname", ""))
        values_data = settings.get("values", {})
        self.widget_vars["establishment"]["delivery"].set(values_data.get("delivery", True))
        self.widget_vars["establishment"]["pickup"].set(values_data.get("pickup", True))
        self.widget_vars["values"]["prepTime"].set(values_data.get("prepTime", "20-30 min"))
        self.widget_vars["values"]["minOrder"].set(f"{values_data.get('minOrder', 0.0):.2f}")
        self.widget_vars["values"]["deliveryFee"].set(f"{values_data.get('deliveryFee', 0.0):.2f}")

        colors_data = settings.get("colors", {})
        for key, color_val in colors_data.items():
            if key in self.widget_vars["colors"]:
                self.widget_vars["colors"][key]["var"].set(color_val)
                try:
                    self.widget_vars["colors"][key]["preview"].configure(fg_color=color_val)
                except Exception:
                    pass

        self.widget_vars['customCss'].delete('1.0', tk.END)
        self.widget_vars['customCss'].insert('1.0', settings.get('customCss', ''))

        saved_payment_methods = settings.get("paymentMethods", [])
        for method, var in self.widget_vars["paymentMethods"].items():
            var.set(method in saved_payment_methods)

        self.update_qr_code()

    def save_settings(self):
        data_to_save = {
            "urlname": self.widget_vars["establishment"]["urlname"].get(),
            "hours": {}, "colors": {}, "values": {}, "customCss": "", "paymentMethods": []
        }

        for day, var_dict in self.widget_vars["hours"].items():
            data_to_save["hours"][day] = {key: var.get() for key, var in var_dict.items()}
        for key, var_dict in self.widget_vars["colors"].items():
            data_to_save["colors"][key] = var_dict["var"].get()
        data_to_save["customCss"] = self.widget_vars['customCss'].get('1.0', tk.END).strip()
        for method, var in self.widget_vars["paymentMethods"].items():
            if var.get(): data_to_save["paymentMethods"].append(method)

        try:
            data_to_save["values"]["delivery"] = self.widget_vars["establishment"]["delivery"].get()
            data_to_save["values"]["pickup"] = self.widget_vars["establishment"]["pickup"].get()
            data_to_save["values"]["prepTime"] = self.widget_vars["values"]["prepTime"].get()
            data_to_save["values"]["minOrder"] = float(self.widget_vars["values"]["minOrder"].get().replace(",", "."))
            data_to_save["values"]["deliveryFee"] = float(self.widget_vars["values"]["deliveryFee"].get().replace(",", "."))
        except ValueError:
            messagebox.showerror("Erro de Formato", "Pedido Mínimo e Taxa de Entrega devem ser números válidos.", parent=self)
            return

        if self.api_client.save_catalog_settings(data_to_save):
            messagebox.showinfo("Sucesso", "Configurações salvas com sucesso!", parent=self)
        else:
            messagebox.showerror("Erro na API", "Não foi possível salvar as configurações no servidor.", parent=self)
