import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import customtkinter as ctk
from api_client import ApiClient
import requests
from PIL import Image, ImageTk
from io import BytesIO
import threading
import re

class EstablishmentInfoPanel(ctk.CTkFrame):
    def __init__(self, parent, api_client: ApiClient, pdv_main=None, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.api_client = api_client
        self.pdv_main = pdv_main
        try:
            self.configure(fg_color="#f8fafc")
        except Exception:
            pass

        self.setup_styles()

        main_container = ctk.CTkFrame(self, fg_color="#f8fafc")
        main_container.pack(fill="both", expand=True, padx=20, pady=20)

        self.create_header(main_container)
        self.create_scrollable_area(main_container)

        # 🔹 OTIMIZAÇÃO: Inicia o carregamento em uma thread separada
        # A tela é exibida imediatamente e os dados são carregados em segundo plano.
        self.run_in_thread(self.load_info_async)

    # 🔹 NOVO MÉTODO: Para executar funções em threads de segundo plano
    def run_in_thread(self, func, *args):
        """Executa uma função em uma nova thread para não bloquear a UI."""
        thread = threading.Thread(target=func, args=args, daemon=True)
        thread.start()

    def setup_styles(self):
        pass

    def create_header(self, parent):
        header_frame = ctk.CTkFrame(parent, fg_color="#f8fafc", height=80)
        header_frame.pack(fill="x", pady=(0, 20))
        header_frame.pack_propagate(False)

        title_label = ctk.CTkLabel(header_frame,
                             text="⚙️ Informações do Estabelecimento",
                             font=("Segoe UI", 20, "bold"),
                             text_color="#1f2937")
        title_label.pack(side="left", pady=20)

        subtitle_label = ctk.CTkLabel(header_frame,
                                text="Configure os dados básicos da sua empresa",
                                font=("Segoe UI", 11),
                                text_color="#6b7280")
        subtitle_label.pack(side="left", padx=(10, 0), pady=25)

    def create_scrollable_area(self, parent):
        scroll_container = ctk.CTkFrame(parent, fg_color="#f8fafc")
        scroll_container.pack(fill="both", expand=True)

        # Usa CTkScrollableFrame para simplificar
        self.scrollable_frame = ctk.CTkScrollableFrame(scroll_container, fg_color="#f8fafc")
        self.scrollable_frame.pack(fill="both", expand=True)

        self.create_content()

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def create_content(self):
        content_frame = ctk.CTkFrame(self.scrollable_frame, fg_color="#f8fafc")
        content_frame.pack(fill="both", expand=True, padx=20, pady=10)

        self.create_basic_info_section(content_frame)
        self.create_fiscal_info_section(content_frame)
        self.create_images_section(content_frame)
        self.create_actions_section(content_frame)

    def create_basic_info_section(self, parent):
        basic_card = ctk.CTkFrame(parent, fg_color="white", corner_radius=8)
        basic_card.pack(fill="x", pady=(0, 20))

        shadow_frame = ctk.CTkFrame(parent, fg_color="#e5e7eb", height=2)
        shadow_frame.pack(fill="x", pady=(0, 18))

        header_frame = ctk.CTkFrame(basic_card, fg_color="white", height=50)
        header_frame.pack(fill="x", padx=25, pady=(20, 0))
        header_frame.pack_propagate(False)

        ctk.CTkLabel(header_frame,
                text="📊 Dados Básicos da Empresa",
                font=("Segoe UI", 14, "bold"),
                text_color="#1f2937").pack(side="left", pady=15)

        # Coloca o toggle de Modo Evento no topo à direita
        self.event_mode_var = tk.BooleanVar(value=False)
        ctk.CTkSwitch(header_frame,
                       text="Ativar Modo Evento",
                       variable=self.event_mode_var,
                       onvalue=True, offvalue=False).pack(side="right", pady=12)

        fields_frame = ctk.CTkFrame(basic_card, fg_color="white")
        fields_frame.pack(fill="both", expand=True, padx=25, pady=(10, 25))

        fields_frame.grid_columnconfigure(1, weight=1)

        self.create_form_field(fields_frame, "CNPJ:", 0, entry_var="cnpj_entry")
        self.create_form_field(fields_frame, "Razão Social:", 1, entry_var="corporate_name_entry")
        self.create_form_field(fields_frame, "Nome Fantasia:", 2, entry_var="trade_name_entry")
        self.create_form_field(fields_frame, "Endereço:", 3, entry_var="address_entry")
        self.create_form_field(fields_frame, "Telefone:", 4, entry_var="phone_entry")

        self.create_form_field(fields_frame, "Chave Pix:", 5, entry_var="pix_key_entry")
        self.create_form_field(fields_frame, "Nome no Pix:", 6, entry_var="pix_name_entry")
        self.create_form_field(fields_frame, "Cidade no Pix:", 7, entry_var="pix_city_entry")

    def create_fiscal_info_section(self, parent):
        fiscal_card = ctk.CTkFrame(parent, fg_color="white", corner_radius=8)
        fiscal_card.pack(fill="x", pady=(0, 20))

        shadow_frame = ctk.CTkFrame(parent, fg_color="#e5e7eb", height=2)
        shadow_frame.pack(fill="x", pady=(0, 18))

        header_frame = ctk.CTkFrame(fiscal_card, fg_color="white", height=50)
        header_frame.pack(fill="x", padx=25, pady=(20, 0))
        header_frame.pack_propagate(False)

        ctk.CTkLabel(header_frame,
                     text="🧾 Dados Fiscais (NFC-e)",
                     font=("Segoe UI", 14, "bold"),
                     text_color="#1f2937").pack(side="left", pady=15)

        fiscal_fields = ctk.CTkFrame(fiscal_card, fg_color="white")
        fiscal_fields.pack(fill="both", expand=True, padx=25, pady=(10, 25))
        fiscal_fields.grid_columnconfigure((0, 1, 2, 3), weight=1)

        ctk.CTkLabel(fiscal_fields, text="Inscrição Estadual:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=0, column=0, sticky="w", pady=(5, 5), padx=(0, 15))
        self.state_registration_entry = ctk.CTkEntry(fiscal_fields, font=("Segoe UI", 11))
        self.state_registration_entry.grid(row=0, column=1, sticky="ew", pady=(5, 5))

        self.state_registration_isento_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(fiscal_fields,
                        text="Isento?",
                        variable=self.state_registration_isento_var,
                        onvalue=True,
                        offvalue=False).grid(row=0, column=2, sticky="w", pady=(5, 5))

        ctk.CTkLabel(fiscal_fields, text="Inscrição Municipal (opcional):", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=1, column=0, sticky="w", pady=(5, 5), padx=(0, 15))
        self.municipal_registration_entry = ctk.CTkEntry(fiscal_fields, font=("Segoe UI", 11))
        self.municipal_registration_entry.grid(row=1, column=1, columnspan=2, sticky="ew", pady=(5, 5))

        ctk.CTkLabel(fiscal_fields, text="CNAE Fiscal:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=2, column=0, sticky="w", pady=(5, 5), padx=(0, 15))
        self.cnae_entry = ctk.CTkEntry(fiscal_fields, font=("Segoe UI", 11))
        self.cnae_entry.grid(row=2, column=1, sticky="ew", pady=(5, 5))

        ctk.CTkLabel(fiscal_fields, text="Código IBGE do Município:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=2, column=2, sticky="w", pady=(5, 5), padx=(10, 0))
        self.address_city_code_entry = ctk.CTkEntry(fiscal_fields, font=("Segoe UI", 11))
        self.address_city_code_entry.grid(row=2, column=3, sticky="ew", pady=(5, 5))

        ctk.CTkLabel(fiscal_fields, text="CSC ID (NFC-e):", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=3, column=0, sticky="w", pady=(10, 5), padx=(0, 15))
        self.nfce_csc_id_entry = ctk.CTkEntry(fiscal_fields, font=("Segoe UI", 11))
        self.nfce_csc_id_entry.grid(row=3, column=1, sticky="ew", pady=(10, 5))

        ctk.CTkLabel(fiscal_fields, text="CSC (código):", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=3, column=2, sticky="w", pady=(10, 5), padx=(10, 0))
        self.nfce_csc_entry = ctk.CTkEntry(fiscal_fields, font=("Segoe UI", 11))
        self.nfce_csc_entry.grid(row=3, column=3, sticky="ew", pady=(10, 5))

        address_fields = ctk.CTkFrame(fiscal_card, fg_color="#f9fafb")
        address_fields.pack(fill="both", expand=True, padx=25, pady=(0, 25))
        address_fields.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkLabel(address_fields,
                     text="Endereço Fiscal (usado na NFC-e)",
                     font=("Segoe UI", 11, "bold"),
                     text_color="#1f2937").grid(row=0, column=0, columnspan=3, sticky="w", pady=(5, 10))

        ctk.CTkLabel(address_fields, text="Rua / Logradouro:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=1, column=0, sticky="w", pady=(5, 5))
        self.address_street_entry = ctk.CTkEntry(address_fields, font=("Segoe UI", 11))
        self.address_street_entry.grid(row=2, column=0, sticky="ew", pady=(0, 5), padx=(0, 10))

        ctk.CTkLabel(address_fields, text="Número:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=1, column=1, sticky="w", pady=(5, 5))
        self.address_number_entry = ctk.CTkEntry(address_fields, font=("Segoe UI", 11))
        self.address_number_entry.grid(row=2, column=1, sticky="ew", pady=(0, 5), padx=(0, 10))

        ctk.CTkLabel(address_fields, text="Complemento:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=1, column=2, sticky="w", pady=(5, 5))
        self.address_complement_entry = ctk.CTkEntry(address_fields, font=("Segoe UI", 11))
        self.address_complement_entry.grid(row=2, column=2, sticky="ew", pady=(0, 5))

        ctk.CTkLabel(address_fields, text="Bairro:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=3, column=0, sticky="w", pady=(10, 5))
        self.address_neighborhood_entry = ctk.CTkEntry(address_fields, font=("Segoe UI", 11))
        self.address_neighborhood_entry.grid(row=4, column=0, sticky="ew", pady=(0, 5), padx=(0, 10))

        ctk.CTkLabel(address_fields, text="Cidade:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=3, column=1, sticky="w", pady=(10, 5))
        self.address_city_entry = ctk.CTkEntry(address_fields, font=("Segoe UI", 11))
        self.address_city_entry.grid(row=4, column=1, sticky="ew", pady=(0, 5), padx=(0, 10))

        ctk.CTkLabel(address_fields, text="UF:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=3, column=2, sticky="w", pady=(10, 5))
        self.address_state_entry = ctk.CTkEntry(address_fields, font=("Segoe UI", 11))
        self.address_state_entry.grid(row=4, column=2, sticky="ew", pady=(0, 5))

        ctk.CTkLabel(address_fields, text="CEP:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=5, column=0, sticky="w", pady=(10, 5))
        self.address_zip_entry = ctk.CTkEntry(address_fields, font=("Segoe UI", 11))
        self.address_zip_entry.grid(row=6, column=0, sticky="ew", pady=(0, 5), padx=(0, 10))

        ctk.CTkLabel(address_fields, text="País:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=5, column=1, sticky="w", pady=(10, 5))
        self.address_country_entry = ctk.CTkEntry(address_fields, font=("Segoe UI", 11))
        self.address_country_entry.grid(row=6, column=1, sticky="ew", pady=(0, 5), padx=(0, 10))

        ctk.CTkLabel(address_fields, text="Código País:", font=("Segoe UI", 10, "bold"),
                     text_color="#374151").grid(row=5, column=2, sticky="w", pady=(10, 5))
        self.address_country_code_entry = ctk.CTkEntry(address_fields, font=("Segoe UI", 11))
        self.address_country_code_entry.grid(row=6, column=2, sticky="ew", pady=(0, 5))


    def create_form_field(self, parent, label_text, row, entry_var):
        ctk.CTkLabel(parent,
                text=label_text,
                font=("Segoe UI", 10, "bold"),
                text_color="#374151").grid(row=row, column=0, sticky="w", pady=(10, 5), padx=(0, 15))

        entry = ctk.CTkEntry(parent,
                        font=("Segoe UI", 11))
        entry.grid(row=row, column=1, sticky="ew", pady=(10, 5), ipady=8)

        setattr(self, entry_var, entry)
        # CTkEntry já possui estilo de foco padrão

    def create_images_section(self, parent):
        images_card = ctk.CTkFrame(parent, fg_color="white", corner_radius=8)
        images_card.pack(fill="x", pady=(0, 20))

        shadow_frame = ctk.CTkFrame(parent, fg_color="#e5e7eb", height=2)
        shadow_frame.pack(fill="x", pady=(0, 18))

        header_frame = ctk.CTkFrame(images_card, fg_color="white", height=50)
        header_frame.pack(fill="x", padx=25, pady=(20, 0))
        header_frame.pack_propagate(False)

        ctk.CTkLabel(header_frame,
                text="🖼️ Identidade Visual",
                font=("Segoe UI", 14, "bold"),
                text_color="#1f2937").pack(side="left", pady=15)

        images_frame = ctk.CTkFrame(images_card, fg_color="white")
        images_frame.pack(fill="both", expand=True, padx=25, pady=(10, 25))

        self.create_image_section(images_frame, "Logo da Empresa", "logo", 0)
        self.create_image_section(images_frame, "Banner da Empresa", "banner", 1)

    def create_image_section(self, parent, title, image_type, row):
        section_frame = ctk.CTkFrame(parent, fg_color="white")
        section_frame.pack(fill="x", pady=(15, 0) if row > 0 else (0, 0))

        ctk.CTkLabel(section_frame,
                text=title + ":",
                font=("Segoe UI", 10, "bold"),
                text_color="#374151").pack(anchor="w", pady=(0, 10))

        input_frame = ctk.CTkFrame(section_frame, fg_color="white")
        input_frame.pack(fill="x", pady=(0, 10))
        input_frame.grid_columnconfigure(0, weight=1)

        entry_var = f"{image_type}_entry"
        entry = ctk.CTkEntry(input_frame,
                        font=("Segoe UI", 10))
        # --- ALTERAÇÃO AQUI ---
        # A linha abaixo foi comentada para que o campo de texto não seja exibido na tela.
        # entry.grid(row=0, column=0, sticky="ew", padx=(0, 10), ipady=6)
        setattr(self, entry_var, entry)

        select_btn = ctk.CTkButton(input_frame,
                              text=f"📁 Selecionar {title.split()[0]}",
                              font=("Segoe UI", 9, "bold"),
                              fg_color="#6b7280",
                              text_color="white",
                              command=getattr(self, f"select_{image_type}"))
        # --- ALTERAÇÃO AQUI ---
        # O botão agora ocupa todo o espaço disponível na linha.
        select_btn.grid(row=0, column=0, sticky="ew", ipady=8, ipadx=15)

        preview_frame = ctk.CTkFrame(section_frame, fg_color="#f9fafb")
        preview_frame.pack(fill="x", pady=(0, 10))

        preview_var = f"{image_type}_preview_label"
        preview_label = ctk.CTkLabel(preview_frame,
                               text=f"Preview do {title.split()[0]}",
                               font=("Segoe UI", 9),
                               text_color="#9ca3af",
                               height=8 if image_type == "logo" else 5)
        preview_label.pack(pady=20)
        setattr(self, preview_var, preview_label)

    def create_actions_section(self, parent):
        actions_card = ctk.CTkFrame(parent, fg_color="white", corner_radius=8)
        actions_card.pack(fill="x", pady=(0, 20))

        shadow_frame = ctk.CTkFrame(parent, fg_color="#e5e7eb", height=2)
        shadow_frame.pack(fill="x", pady=(0, 18))

        actions_frame = ctk.CTkFrame(actions_card, fg_color="white")
        actions_frame.pack(fill="both", expand=True, padx=25, pady=25)

        save_btn = ctk.CTkButton(actions_frame,
                           text="💾 Salvar Informações",
                           font=("Segoe UI", 12, "bold"),
                           fg_color="#10b981",
                           text_color="white",
                           command=self.save_info)
        save_btn.pack(side="left", ipady=12, ipadx=30)

        self.status_label = ctk.CTkLabel(actions_frame,
                                   text="",
                                   font=("Segoe UI", 10, "bold"))
        self.status_label.pack(side="right", padx=(20, 0), pady=15)

    def load_info_async(self):
        """Carrega dados da API e das imagens em background."""
        self.after(0, self.update_status, "🔄 Carregando informações...", "#3b82f6")

        info = self.api_client.get_establishment_info()
        logo_img = None
        banner_img = None

        if info and "error" not in info:
            if info.get("logo"):
                logo_img = self._load_image_from_url(info.get("logo"))
            if info.get("banner"):
                banner_img = self._load_image_from_url(info.get("banner"))

        self.after(0, self._populate_ui, info, logo_img, banner_img)

    def _populate_ui(self, info, logo_img, banner_img):
        """Atualiza a interface gráfica com os dados (executado na thread principal)."""
        if info and "error" not in info:
            self._populate_field(self.cnpj_entry, info.get("cnpj", ""))
            self._populate_field(self.address_entry, info.get("address", ""))
            self._populate_field(self.trade_name_entry, info.get("tradeName", ""))
            self._populate_field(self.phone_entry, info.get("phone", ""))
            self._populate_field(self.corporate_name_entry, info.get("corporateName", ""))
            self._populate_field(self.pix_key_entry, info.get("pixKey", ""))
            self._populate_field(self.pix_name_entry, info.get("pixName", ""))
            self._populate_field(self.pix_city_entry, info.get("pixCity", ""))
            self._populate_field(self.state_registration_entry, info.get("stateRegistration", ""))
            self.state_registration_isento_var.set(bool(info.get("stateRegistrationIsento", False)))
            self._populate_field(self.municipal_registration_entry, info.get("municipalRegistration", ""))
            self._populate_field(self.cnae_entry, info.get("cnae", ""))
            self._populate_field(self.address_city_code_entry, info.get("addressCityCode", ""))
            self._populate_field(self.nfce_csc_id_entry, info.get("nfceCscId", ""))
            self._populate_field(self.nfce_csc_entry, info.get("nfceCsc", ""))
            self._populate_field(self.address_street_entry, info.get("addressStreet", ""))
            self._populate_field(self.address_number_entry, info.get("addressNumber", ""))
            self._populate_field(self.address_complement_entry, info.get("addressComplement", ""))
            self._populate_field(self.address_neighborhood_entry, info.get("addressNeighborhood", ""))
            self._populate_field(self.address_city_entry, info.get("addressCity", ""))
            self._populate_field(self.address_state_entry, info.get("addressState", ""))
            self._populate_field(self.address_zip_entry, info.get("addressZip", ""))
            self._populate_field(self.address_country_entry, info.get("addressCountry", "Brasil"))
            self._populate_field(self.address_country_code_entry, info.get("addressCountryCode", "1058"))

            self._populate_image_field(self.logo_entry, info.get("logo", ""))
            if logo_img:
                self.show_image_preview(logo_img, "logo")

            self._populate_image_field(self.banner_entry, info.get("banner", ""))
            if banner_img:
                self.show_image_preview(banner_img, "banner")

            # Configurações adicionais
            self.event_mode_var.set(bool(info.get("eventMode", False)))

            self.update_status("✅ Informações carregadas com sucesso", "#10b981")
        else:
            try:
                self._populate_field(self.address_country_entry, "Brasil")
                self._populate_field(self.address_country_code_entry, "1058")
            except Exception:
                pass
            self.update_status("ℹ️ Preencha os campos para salvar suas informações", "#f59e0b")

    def _populate_field(self, field, value):
        try:
            field.delete(0, tk.END)
            field.insert(0, value)
        except Exception:
            pass

    def _populate_image_field(self, field, value):
        try:
            field.configure(state="normal")
            field.delete(0, tk.END)
            field.insert(0, value)
            # Simula readonly desabilitando
            field.configure(state="disabled")
        except Exception:
            pass

    def update_status(self, message, color):
        try:
            self.status_label.configure(text=message, text_color=color)
        except Exception:
            self.status_label.config(text=message)
        self.update_idletasks()

    def _select_image(self, image_type="logo"):
        file_path = filedialog.askopenfilename(
            title=f"Selecionar {image_type.capitalize()}",
            filetypes=[("Imagens", "*.png *.jpg *.jpeg *.gif *.bmp")]
        )
        if not file_path:
            return

        self.update_status(f"📤 Enviando {image_type}...", "#3b82f6")

        folder_name = "logos_estabelecimentos" if image_type == "logo" else "banners_estabelecimentos"

        self.run_in_thread(self._upload_and_update_ui, file_path, folder_name, image_type)

    def _upload_and_update_ui(self, file_path, folder_name, image_type):
        """Executa o upload em background e atualiza a UI quando finalizado."""
        result = self.api_client.upload_image(file_path, folder_name)

        if result and result.get("secure_url"):
            image_url = result["secure_url"]
            entry_widget = self.logo_entry if image_type == "logo" else self.banner_entry

            pil_image = self._load_image_from_url(image_url)

            self.after(0, lambda: self._update_ui_after_upload(entry_widget, image_url, pil_image, image_type))
        else:
            messagebox.showerror("Erro de Upload", f"Não foi possível fazer upload do {image_type}.\nTente novamente.")
            self.after(0, self.update_status, f"❌ Falha no upload do {image_type}", "#ef4444")

    def _update_ui_after_upload(self, entry_widget, image_url, pil_image, image_type):
        """Atualiza os widgets da UI após o upload bem-sucedido."""
        self._populate_image_field(entry_widget, image_url)
        if pil_image:
            self.show_image_preview(pil_image, image_type)
        self.update_status(f"✅ {image_type.capitalize()} enviado com sucesso!", "#10b981")


    def select_logo(self):
        self._select_image(image_type="logo")

    def select_banner(self):
        self._select_image(image_type="banner")

    def _load_image_from_url(self, image_url):
        """Baixa uma imagem de uma URL e a retorna como um objeto de imagem."""
        try:
            response = requests.get(image_url, stream=True, timeout=10)
            response.raise_for_status()
            return Image.open(BytesIO(response.content))
        except Exception as e:
            print(f"Erro ao baixar a imagem: {e}")
            return None

    def show_image_preview(self, image_source, image_type):
        preview_label = self.logo_preview_label if image_type == "logo" else self.banner_preview_label
        img_pil = None

        if isinstance(image_source, str):
            img_pil = self._load_image_from_url(image_source)
        elif isinstance(image_source, Image.Image):
            img_pil = image_source

        if not img_pil:
            try:
                preview_label.configure(image=None, text=f"❌ Preview indisponível")
            except Exception:
                preview_label.config(image=None, text=f"❌ Preview indisponível")
            return

        try:
            max_size = (200, 200) if image_type == "logo" else (300, 120)
            img_pil.thumbnail(max_size, Image.Resampling.LANCZOS)

            # Usa CTkImage para melhor compatibilidade
            ctk_img = ctk.CTkImage(light_image=img_pil, dark_image=img_pil, size=img_pil.size)
            preview_label.configure(image=ctk_img, text="")
            preview_label._img = ctk_img  # mantém referência
        except Exception as e:
            print(f"Erro ao criar preview: {e}")
            try:
                preview_label.configure(image=None, text=f"❌ Preview indisponível")
            except Exception:
                preview_label.config(image=None, text=f"❌ Preview indisponível")

    def save_info(self):
        establishment_data = {
            "cnpj": self.cnpj_entry.get().strip(),
            "logo": self.logo_entry.get().strip(),
            "banner": self.banner_entry.get().strip(),
            "address": self.address_entry.get().strip(),
            "tradeName": self.trade_name_entry.get().strip(),
            "phone": self.phone_entry.get().strip(),
            "corporateName": self.corporate_name_entry.get().strip(),
            "pixKey": self.pix_key_entry.get().strip(),
            "pixName": self.pix_name_entry.get().strip(),
            "pixCity": self.pix_city_entry.get().strip(),
            "eventMode": bool(self.event_mode_var.get()),
            "stateRegistration": self.state_registration_entry.get().strip(),
            "stateRegistrationIsento": bool(self.state_registration_isento_var.get()),
            "municipalRegistration": self.municipal_registration_entry.get().strip(),
            "cnae": self.cnae_entry.get().strip(),
            "addressStreet": self.address_street_entry.get().strip(),
            "addressNumber": self.address_number_entry.get().strip(),
            "addressComplement": self.address_complement_entry.get().strip(),
            "addressNeighborhood": self.address_neighborhood_entry.get().strip(),
            "addressCity": self.address_city_entry.get().strip(),
            "addressState": self.address_state_entry.get().strip().upper(),
            "addressZip": re.sub(r'\D', '', self.address_zip_entry.get()),
            "addressCityCode": re.sub(r'\D', '', self.address_city_code_entry.get()),
            "addressCountry": self.address_country_entry.get().strip(),
            "addressCountryCode": self.address_country_code_entry.get().strip(),
            "nfceCscId": self.nfce_csc_id_entry.get().strip(),
            "nfceCsc": self.nfce_csc_entry.get().strip(),
        }

        if not establishment_data["addressCountry"]:
            establishment_data["addressCountry"] = "Brasil"
        if not establishment_data["addressCountryCode"]:
            establishment_data["addressCountryCode"] = "1058"

        required_fields = {
            "cnpj": "CNPJ",
            "address": "Endereço (descrição)",
            "tradeName": "Nome Fantasia",
            "phone": "Telefone",
            "corporateName": "Razão Social",
            "addressStreet": "Rua (Endereço Fiscal)",
            "addressNumber": "Número (Endereço Fiscal)",
            "addressNeighborhood": "Bairro (Endereço Fiscal)",
            "addressCity": "Cidade (Endereço Fiscal)",
            "addressState": "UF (Endereço Fiscal)",
            "addressZip": "CEP (Endereço Fiscal)",
            "addressCityCode": "Código IBGE do Município",
            "nfceCscId": "CSC ID (NFC-e)",
            "nfceCsc": "CSC (NFC-e)",
        }
        empty_fields = [label for key, label in required_fields.items() if not establishment_data.get(key)]

        if not establishment_data["stateRegistrationIsento"] and not establishment_data["stateRegistration"]:
            empty_fields.append("Inscrição Estadual ou marque 'Isento'")

        if empty_fields:
            messagebox.showwarning("Campos Obrigatórios",
                                 f"Os seguintes campos devem ser preenchidos:\n" +
                                 "\n".join(f"• {k}" for k in empty_fields))
            return

        self.update_status("💾 Salvando informações...", "#3b82f6")

        self.run_in_thread(self._save_info_async, establishment_data)

    def _save_info_async(self, data):
        """Salva os dados em background e mostra o resultado."""
        result = self.api_client.save_establishment_info(data)

        if result and "error" not in result:
            self.after(0, self.update_status, "✅ Informações salvas com sucesso!", "#10b981")
            self.after(0, lambda: messagebox.showinfo("Sucesso", "✅ Informações do estabelecimento salvas com sucesso!"))
            # Atualiza badge de Modo Evento na janela principal se disponível
            if self.pdv_main and hasattr(self.pdv_main, 'update_event_mode_badge'):
                self.after(0, lambda: self.pdv_main.update_event_mode_badge(bool(self.event_mode_var.get())))
        else:
            self.after(0, self.update_status, "❌ Falha ao salvar informações", "#ef4444")
            self.after(0, lambda: messagebox.showerror("Erro ao Salvar", "❌ Não foi possível salvar as informações.\nVerifique sua conexão e tente novamente."))
