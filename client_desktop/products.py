import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import customtkinter as ctk
from PIL import Image, ImageTk
import os
import re
from api_client import ApiClient
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
import pandas as pd
from urllib.request import urlopen, Request
import ssl
from io import BytesIO
from typing import Optional, Dict, List

# --- Custom styles setup ---
_MODERN_STYLES_INITIALIZED = False

def setup_modern_styles():
    """
    Aplica o tema Modern.* apenas uma vez por processo.
    Reconfigurar ttk.Style a cada abertura de modal deixa a UI
    visivelmente mais lenta, especialmente no Windows.
    """
    global _MODERN_STYLES_INITIALIZED
    if _MODERN_STYLES_INITIALIZED:
        return

    style = ttk.Style()
    style.configure('Modern.TButton', font=('Helvetica', 11), background='#4361ee', foreground='white', borderwidth=0, focusthickness=0, padding=10)
    style.map('Modern.TButton', background=[('active', '#3a56d4'), ('disabled', '#b5c2f0')], foreground=[('active', 'white'), ('disabled', '#e0e0e0')])
    style.layout("Modern.TButton", [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})])
    style.configure('Modern.TEntry', fieldbackground='#f5f7fd', borderwidth=1, relief='solid', padding=8)
    style.configure('Modern.TCombobox', padding=8, fieldbackground='#f5f7fd', arrowcolor='#4361ee', borderwidth=1, relief='solid')
    style.map('Modern.TCombobox', fieldbackground=[('readonly', '#f5f7fd')], selectbackground=[('readonly', '#f5f7fd')], selectforeground=[('readonly', '#333333')], foreground=[('readonly', '#333333')])
    style.configure('Modern.Treeview', background='white', fieldbackground='white', foreground='#333333', rowheight=35)
    style.configure('Modern.Treeview.Heading', font=('Helvetica', 10, 'bold'), background='#e9ecef', foreground='#495057', padding=8)
    style.map('Modern.Treeview', background=[('selected', '#4361ee')], foreground=[('selected', 'white')])
    style.configure('LowStock.Treeview', foreground='#ef4444')
    style.configure('Highlight.Treeview', background='#e0e7ff')
    style.configure('SubNav.TButton', font=('Helvetica', 10, 'bold'), padding=(15, 8), relief='flat', borderwidth=1)
    style.map('SubNav.TButton', background=[('selected', '#4361ee'), ('!selected', '#e9ecef')], foreground=[('selected', 'white')])

    _MODERN_STYLES_INITIALIZED = True

# --- Base frame for modern cards ---
class ModernCard(ctk.CTkFrame):
    def __init__(self, parent, title, **kwargs):
        super().__init__(parent, fg_color='white', **kwargs)
        try:
            self.configure(corner_radius=4)
        except Exception:
            pass
        ctk.CTkLabel(self, text=title, font=("Helvetica", 14, "bold"), text_color="#333", anchor="w").pack(fill="x", pady=(10, 10), padx=20)


# --- MODIFIERS HELPER FUNCTIONS ---
def create_modifiers_ui(parent_frame, parent_class_instance):
    parent_class_instance.modifiers_frame_container = ctk.CTkFrame(parent_frame, fg_color="white")
    ctk.CTkLabel(parent_class_instance.modifiers_frame_container, text="Modificadores / Adicionais", font=("Helvetica", 11, "bold"), text_color="#495057").pack(anchor="w")
    ctk.CTkLabel(parent_class_instance.modifiers_frame_container, text="Adicione modificadores pré-cadastrados ao produto.", font=("Helvetica", 9), text_color="#666").pack(fill="x", pady=(0, 10))
    add_frame = ctk.CTkFrame(parent_class_instance.modifiers_frame_container, fg_color="white")
    add_frame.pack(fill="x", expand=True, pady=5)
    parent_class_instance.modifier_selector_combo = ctk.CTkOptionMenu(add_frame, values=["Carregando..."])
    parent_class_instance.modifier_selector_combo.pack(side="left", fill="x", expand=True, padx=(0, 10))
    ctk.CTkButton(add_frame, text="Adicionar", command=parent_class_instance._add_modifier, fg_color="#4361ee", text_color="white").pack(side="left")
    ttk.Separator(parent_class_instance.modifiers_frame_container, orient='horizontal').pack(fill='x', pady=10)
    list_frame = ctk.CTkFrame(parent_class_instance.modifiers_frame_container, fg_color="white")
    list_frame.pack(fill="both", expand=True)
    ctk.CTkLabel(list_frame, text="Modificadores neste produto:", font=("Helvetica", 9, "bold")).pack(anchor="w")
    tree_sub_frame = ctk.CTkFrame(list_frame, fg_color="white")
    parent_class_instance.modifiers_tree = ttk.Treeview(tree_sub_frame, columns=("name", "price"), show="headings", height=4)
    parent_class_instance.modifiers_tree.heading("name", text="Nome"); parent_class_instance.modifiers_tree.heading("price", text="Preço Adicional (R$)")
    parent_class_instance.modifiers_tree.column("name", stretch=True); parent_class_instance.modifiers_tree.column("price", width=150, anchor="e")
    tree_scrollbar = ttk.Scrollbar(tree_sub_frame, orient="vertical", command=parent_class_instance.modifiers_tree.yview)
    parent_class_instance.modifiers_tree.configure(yscrollcommand=tree_scrollbar.set)
    parent_class_instance.modifiers_tree.pack(side="left", fill="both", expand=True); tree_scrollbar.pack(side="right", fill="y")
    tree_sub_frame.pack(fill="x", expand=True, pady=(5, 10))
    ctk.CTkButton(list_frame, text="Remover Selecionado", command=parent_class_instance._remove_modifier, fg_color="#9ca3af", text_color="white").pack(fill='x', expand=True)
    return parent_class_instance.modifiers_frame_container

def _load_global_modifiers_logic(instance):
    try:
        modifiers = instance.api_client.get_modifiers()
        if not modifiers:
            try:
                instance.modifier_selector_combo.configure(values=[])
                instance.modifier_selector_combo.set("Nenhum modificador cadastrado")
            except Exception:
                pass
            return
        modifier_names = []; instance.global_modifiers_map.clear()
        for mod in modifiers:
            name = mod.get('name')
            if name: modifier_names.append(name); instance.global_modifiers_map[name] = mod
        names = sorted(modifier_names)
        try:
            instance.modifier_selector_combo.configure(values=names)
            if names:
                instance.modifier_selector_combo.set(names[0])
        except Exception:
            pass
    except Exception as e:
        messagebox.showerror("Erro de API", f"Não foi possível carregar os modificadores: {e}", parent=instance)

def _add_modifier_logic(instance):
    selected_name = instance.modifier_selector_combo.get()
    if not selected_name or selected_name.startswith("Nenhum"): messagebox.showerror("Erro", "Por favor, selecione um modificador válido.", parent=instance); return
    for iid in instance.modifiers_tree.get_children():
        if instance.modifiers_tree.item(iid, 'values')[0] == selected_name: messagebox.showwarning("Aviso", "Este modificador já foi adicionado.", parent=instance); return
    modifier_data = instance.global_modifiers_map.get(selected_name)
    if not modifier_data: messagebox.showerror("Erro", "Dados do modificador não encontrados.", parent=instance); return
    price = modifier_data.get('price', 0.0)
    instance.modifiers_tree.insert("", "end", values=(selected_name, f"{price:.2f}"))

def _remove_modifier_logic(instance):
    selected_item = instance.modifiers_tree.selection()
    if not selected_item: messagebox.showinfo("Aviso", "Selecione um modificador para remover.", parent=instance); return
    instance.modifiers_tree.delete(selected_item)

def get_modifiers_from_tree(instance):
    modifiers = []
    for iid in instance.modifiers_tree.get_children():
        values = instance.modifiers_tree.item(iid, 'values')
        try: modifiers.append({"name": values[0], "price": float(values[1])})
        except (ValueError, IndexError): continue
    return modifiers

def populate_modifiers_tree(instance, product_data):
    for item in instance.modifiers_tree.get_children(): instance.modifiers_tree.delete(item)
    modifiers = product_data.get('modifiers', [])
    if modifiers:
        for mod in modifiers: instance.modifiers_tree.insert("", "end", values=(mod.get("name"), f'{mod.get("price", 0.0):.2f}'))

# --- Network helper for image downloads with robust SSL handling ---
def _fetch_bytes_https(url: str, timeout: float = 10.0) -> bytes:
    # Try with certifi CA bundle if available
    ctx = None
    try:
        import certifi  # type: ignore
        ctx = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        ctx = ssl.create_default_context()

    # Some CDNs may require a User-Agent
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (PDV)"})

    try:
        with urlopen(req, context=ctx, timeout=timeout) as u:
            return u.read()
    except Exception as err:
        # Fallback: try without SSL verification ONLY for preview purposes
        try:
            insecure = ssl._create_unverified_context()
            with urlopen(req, context=insecure, timeout=timeout) as u:
                return u.read()
        except Exception:
            raise err

# --- CLASSE BASE PARA OS MODAIS DE PRODUTO SIMPLES ---
class BaseProductWindow(ctk.CTkToplevel):
    # No Windows, desativamos a manipulação automática da barra de título
    # para evitar ciclos extras de withdraw()/deiconify do CustomTkinter.
    if os.name == "nt":
        _deactivate_windows_window_header_manipulation = True

    def __init__(self, parent, api_client, refresh_callback=None):
        super().__init__(parent)
        self._owner = parent
        self.api_client = api_client
        self.refresh_callback = refresh_callback
        self.category_mapping = {}
        self.global_modifiers_map = {}
        self.sub_pages = {}
        self.sub_nav_buttons = {}
        self.image_url = ""
        self.photo_image = None
        self.all_questions = []
        self.question_vars = {}

        # Cria inicialmente oculto para evitar flicker enquanto ajustamos
        # geometria e construímos o layout (como no modal de clientes).
        try:
            self.withdraw()
        except Exception:
            pass

        # Aparência básica
        try:
            self.configure(bg="#f8f9fa")
        except Exception:
            pass

        # Tamanho padrão do modal de produto
        default_w, default_h = 800, 600
        try:
            owner = parent.winfo_toplevel() if parent is not None else None
        except Exception:
            owner = None

        # Geometria inicial, centralizada em relação ao dono ou à tela
        try:
            if owner is not None:
                owner.update_idletasks()
                ow = max(owner.winfo_width(), default_w)
                oh = max(owner.winfo_height(), default_h)
                ox = owner.winfo_rootx()
                oy = owner.winfo_rooty()
                x = ox + (ow - default_w)//2
                y = oy + (oh - default_h)//2
            else:
                sw = self.winfo_screenwidth(); sh = self.winfo_screenheight()
                x = (sw - default_w)//2; y = (sh - default_h)//2
            self.geometry(f"{default_w}x{default_h}+{int(x)}+{int(y)}")
        except Exception:
            self.geometry(f"{default_w}x{default_h}")

        # Comportamento modal típico: não redimensionável pelo usuário
        try:
            self.resizable(False, False)
        except Exception:
            pass

        # Constrói o layout principal
        setup_modern_styles()
        self.create_layout()
        self.protocol("WM_DELETE_WINDOW", self.close_window)

        # Ajusta tamanho para caber o conteúdo, limitando a 80% da tela,
        # semelhante ao CustomerFormBase em customer_management.py.
        try:
            self.update_idletasks()
            req_w = max(self.winfo_reqwidth(), 1)
            req_h = max(self.winfo_reqheight(), 1)
            sw = self.winfo_screenwidth(); sh = self.winfo_screenheight()
            max_w, max_h = int(sw * 0.8), int(sh * 0.8)
            w = min(max(default_w, req_w), max_w)
            h = min(max(default_h, req_h), max_h)
            x = (sw - w)//2
            y = (sh - h)//2
            self.geometry(f"{int(w)}x{int(h)}+{int(x)}+{int(y)}")
        except Exception:
            pass

        # Modalidade e foco, igual ao modal de clientes
        try:
            if owner is not None:
                self.transient(owner)
            else:
                self.transient(self._owner)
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

    def _finalize_modal(self, default_width: int = 800, default_height: int = 600):
        """Mantido para compatibilidade: recentraliza o modal se necessário."""
        try:
            self.update_idletasks()
            sw = self.winfo_screenwidth(); sh = self.winfo_screenheight()
            max_w, max_h = int(sw * 0.8), int(sh * 0.8)
            req_w = max(self.winfo_reqwidth(), 1)
            req_h = max(self.winfo_reqheight(), 1)
            w = min(max(default_width, req_w), max_w)
            h = min(max(default_height, req_h), max_h)
            x = (sw - w)//2
            y = (sh - h)//2
            self.geometry(f"{int(w)}x{int(h)}+{int(x)}+{int(y)}")
        except Exception:
            pass

    def create_layout(self):
        # Layout base com cabeçalho, campos principais, abas e barra inferior
        main_frame = ctk.CTkFrame(self, fg_color="#f8f9fa")
        main_frame.pack(fill="both", expand=True)

        # Configure grid weights: linha de conteúdo expande, barra inferior fixa
        main_frame.grid_rowconfigure(2, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)

        # Cabeçalho profissional com título
        header_frame = ctk.CTkFrame(main_frame, fg_color="#1f2937", height=56)
        header_frame.grid(row=0, column=0, sticky="ew")
        try:
            header_frame.grid_propagate(False)
        except Exception:
            pass
        self.header_label = ctk.CTkLabel(
            header_frame,
            text="Produto",
            font=("Helvetica", 16, "bold"),
            text_color="white",
            anchor="w",
        )
        self.header_label.pack(fill="both", padx=16, pady=8)

        # Linha de campos principais (nome, categoria, preços, EAN)
        top_fields_frame = ctk.CTkFrame(main_frame, fg_color="white")
        top_fields_frame.grid(row=1, column=0, sticky="ew", pady=(12, 12))
        self.create_top_fields(top_fields_frame)

        # Área central onde ficarão as abas (detalhes, estoque, adicionais, perguntas)
        self.content_area_frame = ctk.CTkFrame(main_frame, fg_color="white")
        self.content_area_frame.grid(row=2, column=0, sticky="nsew")

        # Para deixar o modal visivelmente mais rápido ao abrir, adiamos a
        # construção das abas completas para o próximo ciclo de eventos.
        # Assim a janela aparece primeiro com cabeçalho e campos principais.
        try:
            self.after(10, self._build_tabs_async)
        except Exception:
            # Fallback: constrói imediatamente se o after falhar
            self.create_sub_pages(self.content_area_frame)

        bottom_frame = ctk.CTkFrame(main_frame, fg_color="#f8f9fa")
        bottom_frame.grid(row=3, column=0, sticky="ew")
        self.create_action_buttons(bottom_frame)

    def _build_tabs_async(self):
        # Evita recriar as abas se já existirem
        if hasattr(self, "tabview") and getattr(self, "tabview", None) is not None:
            return
        self.create_sub_pages(self.content_area_frame)

    def create_top_fields(self, parent):
        # Campos em grade, visual de cartão
        parent.columnconfigure((0, 1, 2, 3, 4), weight=1)

        name_frame = ctk.CTkFrame(parent, fg_color="white")
        name_frame.grid(row=0, column=0, sticky="ew", padx=8)
        ctk.CTkLabel(
            name_frame,
            text="Nome do Produto",
            font=("Helvetica", 10, "bold"),
            text_color="#111827",
        ).pack(anchor="w")
        self.name_entry = ctk.CTkEntry(name_frame)
        self.name_entry.pack(fill="x", pady=(2, 0))

        cat_frame = ctk.CTkFrame(parent, fg_color="white")
        cat_frame.grid(row=0, column=1, sticky="ew", padx=8)
        ctk.CTkLabel(
            cat_frame,
            text="Categoria",
            font=("Helvetica", 10, "bold"),
            text_color="#111827",
        ).pack(anchor="w")
        self.category_combobox = ctk.CTkOptionMenu(cat_frame, values=["Carregando..."])
        self.category_combobox.pack(fill="x", pady=(2, 0))
        self.load_categories_into_combobox()

        cost_frame = ctk.CTkFrame(parent, fg_color="white")
        cost_frame.grid(row=0, column=2, sticky="ew", padx=8)
        ctk.CTkLabel(
            cost_frame,
            text="Preço Custo (R$)",
            font=("Helvetica", 10, "bold"),
            text_color="#111827",
        ).pack(anchor="w")
        self.cost_price_entry = ctk.CTkEntry(cost_frame)
        self.cost_price_entry.pack(fill="x", pady=(2, 0))

        price_frame = ctk.CTkFrame(parent, fg_color="white")
        price_frame.grid(row=0, column=3, sticky="ew", padx=8)
        ctk.CTkLabel(
            price_frame,
            text="Preço Venda (R$)",
            font=("Helvetica", 10, "bold"),
            text_color="#111827",
        ).pack(anchor="w")
        self.price_entry = ctk.CTkEntry(price_frame)
        self.price_entry.pack(fill="x", pady=(2, 0))

        ean_frame = ctk.CTkFrame(parent, fg_color="white")
        ean_frame.grid(row=0, column=4, sticky="ew", padx=8)
        ctk.CTkLabel(
            ean_frame,
            text="Código EAN",
            font=("Helvetica", 10, "bold"),
            text_color="#111827",
        ).pack(anchor="w")
        self.ean_entry = ctk.CTkEntry(ean_frame)
        self.ean_entry.pack(fill="x", pady=(2, 0))

    def create_sub_nav(self, parent):
        # Navegação substituída por CTkTabview; mantido para compat.
        pass

    def create_sub_pages(self, parent):
        # Usamos CTkTabview como abas
        self._tab_map = {
            'details': 'Mais Detalhes',
            'stock': 'Estoque',
            'modifiers': 'Adicionais',
            'questions': 'Perguntas'
        }
        self.tabview = ctk.CTkTabview(parent)
        self.tabview.pack(fill="both", expand=True)
        for key, label in self._tab_map.items():
            self.tabview.add(label)
        # Cria frames de conteúdo dentro de cada aba
        self.sub_pages['details'] = ctk.CTkFrame(self.tabview.tab(self._tab_map['details']), fg_color="white")
        self.sub_pages['stock'] = ctk.CTkFrame(self.tabview.tab(self._tab_map['stock']), fg_color="white")
        self.sub_pages['modifiers'] = ctk.CTkFrame(self.tabview.tab(self._tab_map['modifiers']), fg_color="white")
        self.sub_pages['questions'] = ctk.CTkFrame(self.tabview.tab(self._tab_map['questions']), fg_color="white")
        # Empacota
        for name in ['details','stock','modifiers','questions']:
            self.sub_pages[name].pack(fill="both", expand=True)
        # Popula
        self.create_details_section(self.sub_pages['details'])
        self.create_stock_section(self.sub_pages['stock'])
        self.create_modifiers_section(self.sub_pages['modifiers'])
        self.create_questions_section(self.sub_pages['questions'])

    def create_details_section(self, parent):
        # Card de descrição
        desc_frame = ctk.CTkFrame(parent, fg_color="white")
        desc_frame.pack(fill="x", expand=False, padx=8, pady=(0, 8))
        ctk.CTkLabel(
            desc_frame,
            text="Descrição do Produto",
            font=("Helvetica", 10, "bold"),
            text_color="#111827",
        ).pack(anchor="w")
        self.description_text = ctk.CTkTextbox(desc_frame, height=100)
        self.description_text.pack(fill="x", expand=True, pady=(4, 8))

        # Card de imagem
        img_frame = ctk.CTkFrame(parent, fg_color="white")
        img_frame.pack(fill="x", padx=8, pady=(4, 4))
        ctk.CTkLabel(
            img_frame,
            text="Imagem do Produto",
            font=("Helvetica", 10, "bold"),
            text_color="#111827",
        ).pack(anchor="w")
        self.image_preview_label = tk.Label(img_frame, bg="#f0f0f0", relief="solid", borderwidth=1, text="Sem Imagem", font=("Helvetica", 10), fg="#888")
        self.image_preview_label.configure(width=20, height=10)
        self.image_preview_label.pack(side="left", padx=(0, 10), pady=(6, 6))
        ctk.CTkButton(
            img_frame,
            text="Selecionar Imagem",
            command=self.select_image,
            fg_color="#2563eb",
            text_color="white",
        ).pack(side="left", anchor="n", pady=(6, 6))
        self.show_on_menu_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(parent, text="Visível no Cardápio Online", variable=self.show_on_menu_var).pack(anchor="w", padx=8, pady=10)

    def _update_image_preview(self):
        if self.image_url and self.image_url.startswith("http"):
            try:
                raw = _fetch_bytes_https(self.image_url)
                img = Image.open(BytesIO(raw))
                img.thumbnail((150, 150))
                self.photo_image = ImageTk.PhotoImage(img)
                self.image_preview_label.config(image=self.photo_image, text="", width=150, height=150)
            except Exception as e:
                print(f"Erro ao carregar preview da imagem: {e}")
                self.image_preview_label.config(image="", text="Erro ao\ncarregar", width=20, height=10)
        else:
            self.image_preview_label.config(image="", text="Sem Imagem", width=20, height=10)
            self.photo_image = None

    def create_stock_section(self, parent):
        ctk.CTkLabel(parent, text="Quantidade em Estoque:", font=("Helvetica", 10, "bold"), text_color="#495057").pack(anchor="w")
        self.stock_entry = ctk.CTkEntry(parent)
        self.stock_entry.pack(fill="x", pady=5)

    def create_modifiers_section(self, parent):
        modifiers_frame = create_modifiers_ui(parent, self)
        modifiers_frame.pack(fill="both", expand=True)

    def create_action_buttons(self, parent):
        self.status_label = ctk.CTkLabel(parent, text="", font=("Helvetica", 10), text_color="#6b7280")
        self.status_label.pack(side="left", fill="x", expand=True, padx=(12, 0), pady=6)
        ctk.CTkButton(
            parent,
            text="Cancelar",
            command=self.close_window,
            fg_color="#9ca3af",
            text_color="white",
        ).pack(side="right", padx=(10, 12), pady=6)
        self.save_button = ctk.CTkButton(
            parent,
            text="Salvar",
            command=self.save_product,
            fg_color="#2563eb",
            text_color="white",
        )
        self.save_button.pack(side="right", pady=6)

    def create_questions_section(self, parent):
        ctk.CTkLabel(parent, text="Vincule perguntas a este produto:",
                     font=("Helvetica", 10, "bold"), text_color="#495057").pack(anchor="w", pady=(0, 10))
        # Use CTkScrollableFrame para evitar canvas manual
        self.scrollable_questions_frame = ctk.CTkScrollableFrame(parent, fg_color="white")
        self.scrollable_questions_frame.pack(fill="both", expand=True)

    def _load_all_questions(self):
        try:
            self.all_questions = self.api_client.get_questions() or []
        except Exception as e:
            messagebox.showerror("Erro de API", f"Não foi possível carregar as perguntas: {e}", parent=self)
            return

        for widget in self.scrollable_questions_frame.winfo_children():
            widget.destroy()
        self.question_vars.clear()

        if not self.all_questions:
            ctk.CTkLabel(self.scrollable_questions_frame, text="Nenhuma pergunta cadastrada.", text_color="#333").pack(pady=10)
            return

        for question in self.all_questions:
            question_id = question.get("id")
            question_name = question.get("name")
            if not question_id or not question_name:
                continue

            var = tk.BooleanVar(value=False)
            self.question_vars[question_id] = var

            cb = ctk.CTkCheckBox(self.scrollable_questions_frame, text=question_name, variable=var, text_color="#495057")
            cb.pack(fill="x", pady=2, padx=5)

    def get_selected_question_ids(self):
        return [q_id for q_id, var in self.question_vars.items() if var.get()]

    def show_sub_page(self, page_name):
        # Seleciona a aba correspondente
        try:
            if hasattr(self, 'tabview') and page_name in self._tab_map:
                self.tabview.set(self._tab_map[page_name])
        except Exception:
            pass

    def center_window(self):
        self.update_idletasks()
        width = self.winfo_width(); height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f'{width}x{height}+{x}+{y}')

    def close_window(self):
        self.grab_release(); self.destroy()

    def show_status(self, message, status_type):
        color = "#10b981" if status_type == "success" else "#ef4444"
        self.status_label.configure(text=message, text_color=color)

    def validate_inputs(self, data):
        name = data.get("name", ""); price_str = str(data.get("price", "0"))
        cost_price_str = str(data.get("cost_price", "0")); stock_str = str(data.get("stock", "0"))
        if not name or len(name) < 2: return "O nome deve ter pelo menos 2 caracteres."
        try:
            if float(price_str.replace(",", ".")) <= 0: return "O preço de venda deve ser positivo."
        except ValueError: return "Preço de venda inválido."
        try:
            if float(cost_price_str.replace(",", ".")) < 0: return "O preço de custo não pode ser negativo."
        except ValueError: return "Preço de custo inválido."
        try:
            if int(stock_str) < 0: return "Estoque não pode ser negativo."
        except ValueError: return "Estoque inválido."
        return None

    def _load_global_modifiers(self): _load_global_modifiers_logic(self)
    def _add_modifier(self): _add_modifier_logic(self)
    def _remove_modifier(self): _remove_modifier_logic(self)
    def load_categories_into_combobox(self): pass
    def select_image(self): pass
    def save_product(self): pass

# --- JANELA DE EDIÇÃO DE PRODUTO SIMPLES ---
class ProductEditWindow(BaseProductWindow):
    def __init__(self, parent, api_client, product_id, product_data, refresh_callback=None):
        self.product_id = product_id
        self.product_data = product_data
        super().__init__(parent, api_client, refresh_callback)
        self.title("Editar Produto")
        # Exibe aba inicial; carregamentos pesados virão depois
        self.show_sub_page('details')
        # Carregamentos pesados movidos para pós-exibição (_async_init)
        self.after(10, self._async_init)

    def _async_init(self):
        """Carrega perguntas, dados do produto e modificadores após o modal aparecer."""
        try:
            self._load_all_questions()
        except Exception:
            pass
        try:
            self.load_product_data()
        except Exception:
            pass
        try:
            self._load_global_modifiers()
            populate_modifiers_tree(self, self.product_data)
        except Exception:
            pass

    def load_product_data(self):
        self.name_entry.insert(0, self.product_data.get("name", ""))
        self.price_entry.insert(0, f"{self.product_data.get('price', 0.0):.2f}")
        self.cost_price_entry.insert(0, f"{self.product_data.get('cost_price', 0.0):.2f}")
        self.ean_entry.insert(0, self.product_data.get("ean", ""))
        self.stock_entry.insert(0, self.product_data.get("stock", 0))
        self.description_text.insert("1.0", self.product_data.get("description", ""))
        self.show_on_menu_var.set(self.product_data.get("show_on_online_menu", True))
        self.image_url = self.product_data.get("image", "")
        self._update_image_preview()
        current_category_name = self.product_data.get("category_name")
        try:
            values = list(self.category_combobox.cget("values") or [])
        except Exception:
            values = []
        if current_category_name and current_category_name in values:
            self.category_combobox.set(current_category_name)

        linked_question_ids = self.product_data.get("question_ids", [])
        for q_id in linked_question_ids:
            if q_id in self.question_vars:
                self.question_vars[q_id].set(True)

    def save_product(self):
        product_data_to_validate = {"name": self.name_entry.get(), "price": self.price_entry.get(), "cost_price": self.cost_price_entry.get(), "stock": self.stock_entry.get(),}
        validation_error = self.validate_inputs(product_data_to_validate)
        if validation_error: self.show_status(validation_error, "error"); return
        full_product_data = {
            "name": self.name_entry.get(), "price": float(self.price_entry.get().replace(",", ".")),
            "cost_price": float(self.cost_price_entry.get().replace(",", ".")), "stock": int(self.stock_entry.get()),
            "ean": self.ean_entry.get(), "description": self.description_text.get("1.0", tk.END).strip(),
            "image": self.image_url, "show_on_online_menu": self.show_on_menu_var.get(),
            "modifiers": get_modifiers_from_tree(self), "productType": "simple",
            "question_ids": self.get_selected_question_ids()
        }
        selected_category_name = self.category_combobox.get()
        full_product_data["category_id"] = self.category_mapping.get(selected_category_name)
        full_product_data["category_name"] = selected_category_name
        if self.api_client.update_product(self.product_id, full_product_data):
            self.show_status("Produto atualizado com sucesso!", "success")
            if self.refresh_callback: self.refresh_callback()
            self.after(1000, self.close_window)
        else: self.show_status("Falha ao atualizar.", "error")

    def load_categories_into_combobox(self):
        categories = self.api_client.get_categories(); self.category_mapping.clear(); category_names = []
        if categories:
            for cat in categories:
                self.category_mapping[cat["name"]] = cat["id"]; category_names.append(cat["name"])
        if not category_names:
            category_names = ["Nenhuma categoria cadastrada"]
        # Atualiza OptionMenu
        try:
            self.category_combobox.configure(values=category_names)
            # Seleciona a primeira por padrão
            self.category_combobox.set(category_names[0])
        except Exception:
            pass

    def select_image(self):
        file_path = filedialog.askopenfilename(title="Selecione a imagem", filetypes=[("Image Files", "*.png;*.jpg;*.jpeg;*.gif")])
        if file_path:
            self.show_status("Enviando imagem...", "info"); self.update_idletasks()
            result = self.api_client.upload_image(file_path, folder_name="product_images")
            if result and result.get("secure_url"):
                self.image_url = result["secure_url"]; self._update_image_preview()
                self.show_status("Imagem enviada com sucesso!", "success")
            else: messagebox.showerror("Erro", "Falha ao obter URL da imagem.", parent=self); self.show_status("Falha no upload.", "error")

# --- JANELA DE CADASTRO DE PRODUTO SIMPLES ---
class ProductRegistrationWindow(BaseProductWindow):
    def __init__(self, parent, api_client, refresh_callback=None):
        super().__init__(parent, api_client, refresh_callback)
        self.title("Cadastrar Novo Produto")
        self.save_button.configure(text="Cadastrar Produto")
        # Exibe aba inicial e mostra o modal rapidamente; carregamentos pesados virão depois
        self.show_sub_page("details")
        # Carregamentos pesados após o modal aparecer (API, perguntas, modificadores)
        self.after(10, self._async_init_registration)

    def _async_init_registration(self):
        """Carrega categorias adicionais, modificadores e perguntas após o modal aparecer."""
        try:
            self._load_global_modifiers()
        except Exception:
            pass
        try:
            self._load_all_questions()
        except Exception:
            pass
        # Garante que uma categoria fique selecionada
        try:
            values = list(self.category_combobox.cget("values") or [])
            if values:
                self.category_combobox.set(values[0])
        except Exception:
            pass

    def save_product(self):
        product_data_to_validate = {"name": self.name_entry.get(), "price": self.price_entry.get(), "cost_price": self.cost_price_entry.get(), "stock": self.stock_entry.get(),}
        validation_error = self.validate_inputs(product_data_to_validate)
        if validation_error:
            self.show_status(validation_error, "error")
            return
        full_product_data = {
            "name": self.name_entry.get(),
            "price": float(self.price_entry.get().replace(",", ".")),
            "cost_price": float(self.cost_price_entry.get().replace(",", ".")),
            "stock": int(self.stock_entry.get()),
            "ean": self.ean_entry.get(),
            "description": self.description_text.get("1.0", tk.END).strip(),
            "image": self.image_url,
            "show_on_online_menu": self.show_on_menu_var.get(),
            "modifiers": get_modifiers_from_tree(self),
            "productType": "simple",
            "question_ids": self.get_selected_question_ids(),
        }
        selected_category_name = self.category_combobox.get()
        full_product_data["category_id"] = self.category_mapping.get(selected_category_name)
        full_product_data["category_name"] = selected_category_name
        if self.api_client.register_product(full_product_data):
            self.show_status("Produto cadastrado com sucesso!", "success")
            if self.refresh_callback:
                self.refresh_callback()
            self.after(1000, self.close_window)
        else:
            self.show_status("Falha ao cadastrar.", "error")

    def load_categories_into_combobox(self):
        categories = self.api_client.get_categories() or []
        self.category_mapping.clear()
        category_names = []
        for cat in categories:
            name = cat.get("name")
            if not name:
                continue
            self.category_mapping[name] = cat.get("id")
            category_names.append(name)
        if not category_names:
            category_names = ["Nenhuma categoria cadastrada"]
        try:
            self.category_combobox.configure(values=category_names)
            self.category_combobox.set(category_names[0])
        except Exception:
            pass

    def select_image(self):
        file_path = filedialog.askopenfilename(title="Selecione a imagem", filetypes=[("Image Files", "*.png;*.jpg;*.jpeg;*.gif")])
        if file_path:
            self.show_status("Enviando imagem...", "info")
            self.update_idletasks()
            result = self.api_client.upload_image(file_path, folder_name="product_images")
            if result and result.get("secure_url"):
                self.image_url = result["secure_url"]
                self._update_image_preview()
                self.show_status("Imagem enviada com sucesso!", "success")
            else:
                messagebox.showerror("Erro", "Falha ao obter URL da imagem.", parent=self)
                self.show_status("Falha no upload.", "error")

# --- JANELA PARA GERENCIAR GRUPOS DE TAMANHO ---
class SizeGroupWindow(ctk.CTkToplevel):
    def __init__(self, parent, api_client, group_data=None, save_callback=None):
        super().__init__(parent)
        self.api_client = api_client; self.group_data = group_data; self.save_callback = save_callback
        is_editing = group_data is not None
        self.title("Editar Tipo de Produto" if is_editing else "Novo Tipo de Produto")
        group_name = group_data.get('name', '') if is_editing else ''
        initial_sizes = group_data.get('sizes', {"P": "Pequeno"}) if is_editing else {"P": "Pequeno"}
        self.geometry("450x500"); self.resizable(False, False); self.transient(parent); self.grab_set()
        main_frame = ctk.CTkFrame(self, fg_color="white"); main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        ctk.CTkLabel(main_frame, text="Nome do Tipo (Ex: Pizza, Açaí):", text_color="#333").pack(anchor="w")
        self.name_var = tk.StringVar(value=group_name)
        ctk.CTkEntry(main_frame, textvariable=self.name_var).pack(fill="x", pady=(0, 15))
        ctk.CTkLabel(main_frame, text="Tamanhos (Sigla e Nome):", text_color="#333").pack(anchor="w")
        self.sizes_frame = ctk.CTkFrame(main_frame, fg_color="white"); self.sizes_frame.pack(fill="both", expand=True); self.size_entries = []
        ttk.Button(main_frame, text="Adicionar Tamanho", command=self._add_size_row, style="Modern.TButton").pack(pady=10)
        btn_frame = ctk.CTkFrame(main_frame, fg_color="white"); btn_frame.pack(fill="x", side="bottom")
        ctk.CTkButton(btn_frame, text="Salvar", command=self._save, fg_color="#4361ee", text_color="white").pack(side="right")
        ctk.CTkButton(btn_frame, text="Cancelar", command=self.destroy, fg_color="#9ca3af", text_color="white").pack(side="right", padx=(0,10))
        for abbr, name in initial_sizes.items(): self._add_size_row(abbr, name)

    def _add_size_row(self, abbr="", name=""):
        row_frame = ctk.CTkFrame(self.sizes_frame, fg_color="white"); row_frame.pack(fill="x", pady=2)
        ctk.CTkLabel(row_frame, text="Sigla:", text_color="#333").pack(side="left")
        abbr_entry = ctk.CTkEntry(row_frame, width=80); abbr_entry.pack(side="left", padx=5); abbr_entry.insert(0, abbr)
        ctk.CTkLabel(row_frame, text="Nome:", text_color="#333").pack(side="left")
        name_entry = ctk.CTkEntry(row_frame); name_entry.pack(side="left", fill="x", expand=True, padx=5); name_entry.insert(0, name)
        remove_btn = ctk.CTkButton(row_frame, text="X", width=30, command=lambda rf=row_frame: rf.destroy(), fg_color="#9ca3af", text_color="white"); remove_btn.pack(side="left")
        self.size_entries.append((row_frame, abbr_entry, name_entry))

    def _save(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror("Erro", "O nome do tipo é obrigatório.", parent=self)
            return

        sizes = {}
        # Usamos uma cópia da lista para poder remover itens se necessário (embora não seja o caso aqui)
        for row_frame, abbr_entry, name_entry in list(self.size_entries):
            # Garante que a linha de widgets ainda existe antes de tentar obter valores
            if row_frame.winfo_exists():
                abbr = abbr_entry.get().strip().upper()
                size_name = name_entry.get().strip()
                if abbr and size_name:
                    if abbr in sizes:
                        messagebox.showerror("Erro", f"A sigla '{abbr}' está duplicada.", parent=self)
                        return
                    sizes[abbr] = size_name

        if not sizes:
            messagebox.showerror("Erro", "É necessário adicionar pelo menos um tamanho.", parent=self)
            return

        payload = {"name": name, "sizes": sizes}

        success = False
        if self.group_data and self.group_data.get("id"):
            # Modo de edição
            success = self.api_client.update_size_group(self.group_data["id"], payload)
        else:
            # Modo de criação
            saved_group = self.api_client.save_size_group(payload)
            success = bool(saved_group)

        if success:
            messagebox.showinfo("Sucesso", "Tipo de produto salvo com sucesso.", parent=self)
            if self.save_callback:
                self.save_callback()
            self.destroy()
        else:
            messagebox.showerror("Erro", "Falha ao salvar o tipo de produto.", parent=self)

# --- JANELA PARA PRODUTOS COM VARIAÇÃO (CADASTRO) ---
class VariableProductWindow(ctk.CTkToplevel):
    def __init__(self, parent, api_client, size_group, refresh_callback=None):
        super().__init__(parent)
        self.api_client = api_client
        self.size_group = size_group
        self.refresh_callback = refresh_callback
        self.category_mapping = {}
        self.global_modifiers_map = {}
        self.image_url = ""
        self.photo_image = None
        self.title(f"Novo Produto do Tipo '{size_group['name']}'")
        self.geometry("750x650")
        self.transient(parent); self.grab_set()
        self.create_ui()
        self._load_global_modifiers()
        if self.category_combobox['values']: self.category_combobox.current(0)

    def create_ui(self):
        main_frame = ctk.CTkFrame(self, fg_color="white"); main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        info_frame = ctk.CTkFrame(main_frame, fg_color="white"); info_frame.pack(fill="x", pady=(0, 15))
        info_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(info_frame, text="Nome do Produto:", font=("Helvetica", 10, "bold"), text_color="#333").grid(row=0, column=0, sticky="w", pady=2, padx=(0, 5))
        self.name_entry = ctk.CTkEntry(info_frame); self.name_entry.grid(row=0, column=1, sticky="ew")
        ctk.CTkLabel(info_frame, text="Categoria:", font=("Helvetica", 10, "bold"), text_color="#333").grid(row=1, column=0, sticky="w", pady=2, padx=(0, 5))
        self.category_combobox = ctk.CTkOptionMenu(info_frame, values=["Carregando..."])
        self.category_combobox.grid(row=1, column=1, sticky="ew")
        self.load_categories_into_combobox()
        # Migrado para CTkTabview
        tabview = ctk.CTkTabview(main_frame)
        tabview.pack(fill="both", expand=True)
        tabview.add("Preços e Estoques por Tamanho")
        tabview.add("Detalhes e Imagem")
        tabview.add("Adicionais")
        prices_tab = tabview.tab("Preços e Estoques por Tamanho")
        details_tab = tabview.tab("Detalhes e Imagem")
        modifiers_tab = tabview.tab("Adicionais")
        # Padding interno para manter espaçamentos
        prices_pad = ctk.CTkFrame(prices_tab, fg_color="white"); prices_pad.pack(fill="both", expand=True, padx=10, pady=10)
        details_pad = ctk.CTkFrame(details_tab, fg_color="white"); details_pad.pack(fill="both", expand=True, padx=10, pady=10)
        modifiers_pad = ctk.CTkFrame(modifiers_tab, fg_color="white"); modifiers_pad.pack(fill="both", expand=True, padx=10, pady=10)
        self.create_prices_tab(prices_pad); self.create_details_tab(details_pad); self.create_modifiers_tab(modifiers_pad)
        btn_frame = ctk.CTkFrame(main_frame, fg_color="white"); btn_frame.pack(fill="x", side="bottom", pady=(20, 0))
        self.save_button = ctk.CTkButton(btn_frame, text="Salvar Produto", command=self._save, fg_color="#4361ee", text_color="white")
        self.save_button.pack(side="right")
        ctk.CTkButton(btn_frame, text="Cancelar", command=self.destroy, fg_color="#9ca3af", text_color="white").pack(side="right", padx=(0,10))

    def create_prices_tab(self, parent):
        ctk.CTkLabel(parent, text="Defina os valores para cada variação de tamanho:", font=("Helvetica", 10), text_color="#333").pack(anchor="w", pady=(0, 10))
        columns = ('abbr', 'name', 'cost_price', 'price', 'stock'); self.prices_tree = ttk.Treeview(parent, columns=columns, show="headings", style="Modern.Treeview")
        self.prices_tree.heading('abbr', text='Sigla'); self.prices_tree.heading('name', text='Nome do Tamanho')
        self.prices_tree.heading('cost_price', text='Preço de Custo (R$)'); self.prices_tree.heading('price', text='Preço de Venda (R$)'); self.prices_tree.heading('stock', text='Estoque')
        self.prices_tree.column('abbr', width=60, anchor='center'); self.prices_tree.column('name', width=150); self.prices_tree.column('cost_price', width=120, anchor='e')
        self.prices_tree.column('price', width=120, anchor='e'); self.prices_tree.column('stock', width=80, anchor='center'); self.prices_tree.pack(fill="both", expand=True)
        for abbr, name in self.size_group.get('sizes', {}).items(): self.prices_tree.insert("", "end", iid=abbr, values=(abbr, name, "0.00", "0.00", "0"))
        self.prices_tree.bind("<Double-1>", self._on_cell_double_click)

    def _on_cell_double_click(self, event):
        region = self.prices_tree.identify("region", event.x, event.y); column_id = self.prices_tree.identify_column(event.x)
        column_index = int(column_id.replace('#', '')) - 1; editable_columns = [2, 3, 4]
        if region != "cell" or column_index not in editable_columns: return
        item_id = self.prices_tree.focus(); x, y, width, height = self.prices_tree.bbox(item_id, column_id)
        entry_var = tk.StringVar(); entry = ttk.Entry(self.prices_tree, textvariable=entry_var)
        entry.place(x=x, y=y, width=width, height=height)
        current_value = self.prices_tree.item(item_id, "values")[column_index]; entry.insert(0, current_value); entry.focus_set()
        def on_focus_out(e): new_value = entry_var.get(); current_values = list(self.prices_tree.item(item_id, "values")); current_values[column_index] = new_value; self.prices_tree.item(item_id, values=tuple(current_values)); entry.destroy()
        entry.bind("<Return>", on_focus_out); entry.bind("<FocusOut>", on_focus_out)

    def create_details_tab(self, parent):
        ctk.CTkLabel(parent, text="Descrição do Produto:", font=("Helvetica", 10, "bold"), text_color="#495057").pack(anchor="w", pady=(0,5))
        self.description_text = ctk.CTkTextbox(parent, height=100)
        self.description_text.pack(fill="x", expand=True, pady=(0, 15))
        ctk.CTkLabel(parent, text="Imagem do Produto:", font=("Helvetica", 10, "bold"), text_color="#495057").pack(anchor="w", pady=(10,5))
        img_frame = ctk.CTkFrame(parent, fg_color="white"); img_frame.pack(fill="x", pady=(0, 10))
        # Mantemos tk.Label para facilitar o uso de PhotoImage com .config
        self.image_preview_label = tk.Label(img_frame, bg="#f0f0f0", relief="solid", borderwidth=1, text="Sem Imagem", font=("Helvetica", 10), fg="#888")
        self.image_preview_label.configure(width=20, height=10); self.image_preview_label.pack(side="left", padx=(0, 10))
        ctk.CTkButton(img_frame, text="Selecionar Imagem", command=self.select_image, fg_color="#4361ee", text_color="white").pack(side="left", anchor="n")
        self.show_on_menu_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(parent, text="Visível no Cardápio Online", variable=self.show_on_menu_var).pack(anchor="w", pady=10)

    def _update_image_preview(self):
        if self.image_url and self.image_url.startswith("http"):
            try:
                raw = _fetch_bytes_https(self.image_url)
                img = Image.open(BytesIO(raw))
                img.thumbnail((150, 150))
                self.photo_image = ImageTk.PhotoImage(img)
                self.image_preview_label.config(image=self.photo_image, text="", width=150, height=150)
            except Exception as e:
                print(f"Erro ao carregar preview da imagem: {e}")
                self.image_preview_label.config(image="", text="Erro ao\ncarregar", width=20, height=10)
        else:
            self.image_preview_label.config(image="", text="Sem Imagem", width=20, height=10)
            self.photo_image = None

    def select_image(self):
        file_path = filedialog.askopenfilename(title="Selecione a imagem", filetypes=[("Image Files", "*.png;*.jpg;*.jpeg;*.gif")])
        if file_path:
            # Em um app real, você pode querer mostrar um status de "enviando..." aqui
            result = self.api_client.upload_image(file_path, folder_name="product_images")
            if result and result.get("secure_url"):
                self.image_url = result["secure_url"]
                self._update_image_preview()
            else:
                messagebox.showerror("Erro", "Falha ao fazer upload ou obter URL da imagem.", parent=self)

    def create_modifiers_tab(self, parent):
        modifiers_frame = create_modifiers_ui(parent, self); modifiers_frame.pack(fill="both", expand=True)

    def _save(self):
        name = self.name_entry.get().strip()
        if not name: messagebox.showerror("Erro", "O nome do produto é obrigatório.", parent=self); return
        selected_category_name = self.category_combobox.get()
        category_id = self.category_mapping.get(selected_category_name)
        if not category_id: messagebox.showerror("Erro", "Selecione uma categoria válida.", parent=self); return
        prices = {}; cost_prices = {}; stocks = {}
        try:
            for item_id in self.prices_tree.get_children():
                values = self.prices_tree.item(item_id, "values")
                abbr, _, cost_price_str, price_str, stock_str = values
                cost_prices[abbr] = float(cost_price_str.replace(",", ".")); prices[abbr] = float(price_str.replace(",", ".")); stocks[abbr] = int(stock_str)
        except (ValueError, IndexError): messagebox.showerror("Erro de Formato", "Verifique os preços e estoques na tabela.", parent=self); return
        product_data = {
            "name": name, "category_id": category_id, "category_name": selected_category_name,
            "productType": "variable", "sizeGroupId": self.size_group['id'], "prices": prices,
            "cost_prices": cost_prices, "stocks": stocks, "description": self.description_text.get("1.0", tk.END).strip(),
            "image": self.image_url, "show_on_online_menu": self.show_on_menu_var.get(),
            "modifiers": get_modifiers_from_tree(self)
        }
        if self.api_client.register_product(product_data):
            messagebox.showinfo("Sucesso", "Produto com variação cadastrado!", parent=self)
            if self.refresh_callback: self.refresh_callback()
            self.destroy()
        else: messagebox.showerror("Erro de API", "Não foi possível cadastrar o produto.", parent=self)

    def load_categories_into_combobox(self):
        categories = self.api_client.get_categories(); self.category_mapping.clear(); category_names = []
        if categories:
            for cat in categories: self.category_mapping[cat["name"]] = cat["id"]; category_names.append(cat["name"])
        if not category_names:
            category_names = ["Nenhuma categoria cadastrada"]
        try:
            self.category_combobox.configure(values=category_names)
            self.category_combobox.set(category_names[0])
        except Exception:
            pass
        if category_names: self.category_combobox.current(0)
        else: self.category_combobox.set("Nenhuma categoria cadastrada")
    def _load_global_modifiers(self): _load_global_modifiers_logic(self)
    def _add_modifier(self): _add_modifier_logic(self)
    def _remove_modifier(self): _remove_modifier_logic(self)

# --- JANELA PARA EDITAR PRODUTOS COM VARIAÇÃO ---
class VariableProductEditWindow(VariableProductWindow):
    def __init__(self, parent, api_client, product_data, size_group, refresh_callback=None):
        self.product_data = product_data
        super().__init__(parent, api_client, size_group, refresh_callback)
        self.title(f"Editando: {product_data.get('name', '')}")
        self.save_button.configure(text="Salvar Alterações")
        self.load_data()

    def load_data(self):
        self.name_entry.insert(0, self.product_data.get("name", ""))
        current_category_name = self.product_data.get("category_name")
        if current_category_name and current_category_name in self.category_combobox['values']:
            self.category_combobox.set(current_category_name)

        prices = self.product_data.get('prices', {})
        cost_prices = self.product_data.get('cost_prices', {})
        stocks = self.product_data.get('stocks', {})
        for abbr in self.prices_tree.get_children():
            current_values = list(self.prices_tree.item(abbr, "values"))
            current_values[2] = f"{cost_prices.get(abbr, 0.0):.2f}"
            current_values[3] = f"{prices.get(abbr, 0.0):.2f}"
            current_values[4] = stocks.get(abbr, 0)
            self.prices_tree.item(abbr, values=tuple(current_values))

        # Aba de Detalhes
        self.description_text.insert("1.0", self.product_data.get("description", ""))
        self.show_on_menu_var.set(self.product_data.get("show_on_online_menu", True))

        # >>> CORREÇÃO APLICADA AQUI <<<
        # Garante que a imagem seja carregada e exibida ao abrir a janela de edição
        self.image_url = self.product_data.get("image", "")
        self._update_image_preview()

        # Aba de Adicionais
        self._load_global_modifiers()
        populate_modifiers_tree(self, self.product_data)

    def _save(self):
        name = self.name_entry.get().strip()
        if not name: messagebox.showerror("Erro", "O nome do produto é obrigatório.", parent=self); return
        selected_category_name = self.category_combobox.get()
        category_id = self.category_mapping.get(selected_category_name)
        if not category_id: messagebox.showerror("Erro", "Selecione uma categoria válida.", parent=self); return
        prices = {}; cost_prices = {}; stocks = {}
        try:
            for item_id in self.prices_tree.get_children():
                values = self.prices_tree.item(item_id, "values")
                abbr, _, cost_price_str, price_str, stock_str = values
                cost_prices[abbr] = float(cost_price_str.replace(",", ".")); prices[abbr] = float(price_str.replace(",", ".")); stocks[abbr] = int(stock_str)
        except (ValueError, IndexError): messagebox.showerror("Erro de Formato", "Verifique os preços e estoques.", parent=self); return
        product_data = {
            "name": name, "category_id": category_id, "category_name": selected_category_name,
            "productType": "variable", "sizeGroupId": self.size_group['id'], "prices": prices,
            "cost_prices": cost_prices, "stocks": stocks, "description": self.description_text.get("1.0", tk.END).strip(),
            "image": self.image_url, "show_on_online_menu": self.show_on_menu_var.get(),
            "modifiers": get_modifiers_from_tree(self)
        }
        if self.api_client.update_product(self.product_data['id'], product_data):
            messagebox.showinfo("Sucesso", "Produto atualizado com sucesso!", parent=self)
            if self.refresh_callback: self.refresh_callback()
            self.destroy()
        else: messagebox.showerror("Erro de API", "Não foi possível atualizar o produto.", parent=self)

# --- JANELA PARA CRIAR/EDITAR COMBOS ---
class ComboProductWindow(ctk.CTkToplevel):
    def __init__(self, parent, api_client, all_simple_products, combo_data=None, refresh_callback=None):
        super().__init__(parent)
        self.api_client = api_client; self.all_simple_products = all_simple_products
        self.combo_data = combo_data; self.refresh_callback = refresh_callback; self.category_mapping = {}
        is_editing = combo_data is not None
        self.title("Editar Combo" if is_editing else "Criar Novo Combo")
        self.geometry("800x600"); self.transient(parent); self.grab_set()
        self.create_ui()
        self.load_categories_into_combobox()
        if is_editing: self.load_combo_data()

    def create_ui(self):
        main_frame = ctk.CTkFrame(self, fg_color="white"); main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        main_frame.grid_rowconfigure(1, weight=1); main_frame.grid_columnconfigure(0, weight=1)
        info_frame = ctk.CTkFrame(main_frame, fg_color="white")
        info_frame.grid(row=0, column=0, sticky="ew", pady=(0, 15))
        info_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(info_frame, text="Informações do Combo", font=("Helvetica", 12, "bold"), text_color="#333").grid(row=0, column=0, sticky="w", columnspan=4, pady=(0,6))
        ctk.CTkLabel(info_frame, text="Nome do Combo:", text_color="#333").grid(row=1, column=0, sticky="w", pady=2, padx=5)
        self.name_entry = ctk.CTkEntry(info_frame); self.name_entry.grid(row=1, column=1, sticky="ew", columnspan=3)
        ctk.CTkLabel(info_frame, text="Preço Final (R$):", text_color="#333").grid(row=2, column=0, sticky="w", pady=2, padx=5)
        self.price_entry = ctk.CTkEntry(info_frame); self.price_entry.grid(row=2, column=1, sticky="ew")
        ctk.CTkLabel(info_frame, text="Categoria:", text_color="#333").grid(row=2, column=2, sticky="w", pady=2, padx=5)
        self.category_combobox = ctk.CTkOptionMenu(info_frame, values=["Carregando..."])
        self.category_combobox.grid(row=2, column=3, sticky="ew")
        # Lado a lado sem PanedWindow
        content_frame = ctk.CTkFrame(main_frame, fg_color="white")
        content_frame.grid(row=1, column=0, sticky="nsew")
        content_frame.grid_columnconfigure((0,1), weight=1)
        left_panel = ctk.CTkFrame(content_frame, fg_color="white"); left_panel.grid(row=0, column=0, sticky="nsew", padx=(0,8))
        right_panel = ctk.CTkFrame(content_frame, fg_color="white"); right_panel.grid(row=0, column=1, sticky="nsew", padx=(8,0))
        ctk.CTkLabel(left_panel, text="Buscar Produto Simples para Adicionar:", text_color="#333").pack(anchor="w")
        self.search_var = tk.StringVar(); self.search_var.trace_add("write", self._filter_product_list)
        ctk.CTkEntry(left_panel, textvariable=self.search_var).pack(fill="x", pady=(0, 5))
        self.available_products_listbox = tk.Listbox(left_panel, selectmode=tk.SINGLE, exportselection=False)
        self.available_products_listbox.pack(fill="both", expand=True)
        for prod in self.all_simple_products: self.available_products_listbox.insert(tk.END, prod['name'])
        ctk.CTkButton(left_panel, text="Adicionar ao Combo ->", command=self._add_item_to_combo, fg_color="#4361ee", text_color="white").pack(pady=5)
        ctk.CTkLabel(right_panel, text="Itens Neste Combo:", text_color="#333").pack(anchor="w")
        self.combo_items_tree = ttk.Treeview(right_panel, columns=("id", "name"), show="headings", style="Modern.Treeview")
        self.combo_items_tree.heading("id", text="ID"); self.combo_items_tree.heading("name", text="Nome do Produto")
        self.combo_items_tree.column("id", width=0, stretch=False); self.combo_items_tree.pack(fill="both", expand=True)
        ctk.CTkButton(right_panel, text="<- Remover do Combo", command=self._remove_item_from_combo, fg_color="#9ca3af", text_color="white").pack(pady=5)
        btn_frame = ctk.CTkFrame(main_frame, fg_color="white"); btn_frame.grid(row=2, column=0, sticky="e", pady=(15, 0))
        ctk.CTkButton(btn_frame, text="Salvar Combo", command=self._save, fg_color="#4361ee", text_color="white").pack(side="right")
        ctk.CTkButton(btn_frame, text="Cancelar", command=self.destroy, fg_color="#9ca3af", text_color="white").pack(side="right", padx=(0,10))

    def load_combo_data(self):
        self.name_entry.insert(0, self.combo_data.get("name", "")); self.price_entry.insert(0, f"{self.combo_data.get('price', 0.0):.2f}")
        current_category_name = self.combo_data.get("category_name")
        try:
            values = list(self.category_combobox.cget("values") or [])
        except Exception:
            values = []
        if current_category_name and current_category_name in values:
            self.category_combobox.set(current_category_name)
        for item in self.combo_data.get("comboItems", []): self.combo_items_tree.insert("", "end", values=(item['productId'], item['name']))

    def _filter_product_list(self, *args):
        search_term = self.search_var.get().lower(); self.available_products_listbox.delete(0, tk.END)
        for product in self.all_simple_products:
            if search_term in product['name'].lower(): self.available_products_listbox.insert(tk.END, product['name'])

    def _add_item_to_combo(self):
        selected_indices = self.available_products_listbox.curselection()
        if not selected_indices: return
        selected_name = self.available_products_listbox.get(selected_indices[0])
        product_to_add = next((p for p in self.all_simple_products if p['name'] == selected_name), None)
        if product_to_add:
            for item in self.combo_items_tree.get_children():
                if self.combo_items_tree.item(item, "values")[0] == product_to_add['id']: return
            self.combo_items_tree.insert("", "end", values=(product_to_add['id'], product_to_add['name']))

    def _remove_item_from_combo(self):
        selected_item = self.combo_items_tree.selection()
        if not selected_item: return
        self.combo_items_tree.delete(selected_item)

    def _save(self):
        name = self.name_entry.get().strip(); price_str = self.price_entry.get().strip().replace(",", ".")
        if not name or not price_str: messagebox.showerror("Erro", "Nome e Preço são obrigatórios.", parent=self); return
        selected_category_name = self.category_combobox.get()
        category_id = self.category_mapping.get(selected_category_name)
        if not category_id: messagebox.showerror("Erro", "Selecione uma categoria.", parent=self); return
        combo_items = []
        for iid in self.combo_items_tree.get_children():
            values = self.combo_items_tree.item(iid, "values"); combo_items.append({"productId": values[0], "name": values[1], "quantity": 1})
        if not combo_items: messagebox.showerror("Erro", "O combo precisa ter itens.", parent=self); return
        try: price = float(price_str)
        except ValueError: messagebox.showerror("Erro", "O preço deve ser um número.", parent=self); return
        payload = {"name": name, "price": price, "category_id": category_id, "category_name": selected_category_name, "productType": "combo", "comboItems": combo_items, "stock": 999}
        success = self.api_client.update_product(self.combo_data['id'], payload) if self.combo_data and 'id' in self.combo_data else self.api_client.register_product(payload)
        if success:
            messagebox.showinfo("Sucesso", "Combo salvo com sucesso!", parent=self)
            if self.refresh_callback: self.refresh_callback()
            self.destroy()
        else: messagebox.showerror("Erro de API", "Não foi possível salvar o combo.", parent=self)

    def load_categories_into_combobox(self):
        categories = self.api_client.get_categories(); self.category_mapping.clear(); category_names = []
        if categories:
            for cat in categories: self.category_mapping[cat["name"]] = cat["id"]; category_names.append(cat["name"])
        if not category_names:
            category_names = ["Nenhuma categoria cadastrada"]
        try:
            self.category_combobox.configure(values=category_names)
            self.category_combobox.set(category_names[0])
        except Exception:
            pass

# --- JANELA PARA CADASTRAR/EDITAR PERGUNTAS ---
class QuestionWindow(ctk.CTkToplevel):
    def __init__(self, parent, api_client: ApiClient, question_data: Optional[Dict]=None, save_callback: Optional[callable]=None):
        super().__init__(parent)
        self.parent = parent
        self.api_client = api_client
        self.question_data = question_data or {}
        self.save_callback = save_callback

        self.title("Nova Pergunta" if not self.question_data else "Editar Pergunta")
        self.geometry("980x560")
        self.resizable(False, False)

        # Carrega os adicionais/modificadores para uso posterior
        self.global_modifiers = []
        self._load_global_modifiers()

        # layout: main area (left) + products vinculados (right)
        container = ctk.CTkFrame(self, fg_color="#f8f9fa")
        container.pack(fill="both", expand=True, padx=10, pady=8)

        left_frame = ctk.CTkFrame(container, fg_color="white"); left_frame.pack(side="left", fill="both", expand=True)
        right_frame = ctk.CTkFrame(container, fg_color="#fafafa"); right_frame.pack(side="right", fill="y", padx=(10,0))

        # card principal
        main_card = ModernCard(left_frame, "")
        main_card.pack(fill="both", expand=True)

        # pergunta e tipo
        ctk.CTkLabel(main_card, text="Pergunta:", text_color="#333").pack(anchor="w")
        self.name_entry = ctk.CTkEntry(main_card); self.name_entry.pack(fill="x", pady=(0,8))

        ctk.CTkLabel(main_card, text="Tipo da resposta:", text_color="#333").pack(anchor="w")
        self.type_var = tk.StringVar(value="text")
        types_frame = ctk.CTkFrame(main_card, fg_color="white"); types_frame.pack(anchor="w", pady=(2,8))
        ctk.CTkRadioButton(types_frame, text="Observação", variable=self.type_var, value="text", command=self._on_type_change).pack(side="left")
        ctk.CTkRadioButton(types_frame, text="Complemento", variable=self.type_var, value="select", command=self._on_type_change).pack(side="left", padx=8)
        ctk.CTkRadioButton(types_frame, text="Produto", variable=self.type_var, value="product", command=self._on_type_change).pack(side="left")

        # Guarda o estado atual do tipo para detectar mudanças e evitar bugs
        self.current_type = self.type_var.get()

        # area de opções/resposta (vai mudar conforme o tipo)
        self.dynamic_area = ctk.CTkFrame(main_card, fg_color="white")
        self.dynamic_area.pack(fill="both", expand=False, pady=(4,8))

        # area de configuração (checkbox obrigatório, min/max etc.)
        conf_card = ctk.CTkFrame(main_card, fg_color="#f8f9fa", border_width=1, border_color="#e5e7eb")
        conf_card.pack(fill="x", pady=(6,0))
        ctk.CTkLabel(conf_card, text="Resposta obrigatória?", text_color="#333").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        self.required_var = tk.BooleanVar(value=False)
        ctk.CTkRadioButton(conf_card, text="Sim", variable=self.required_var, value=True).grid(row=0, column=1, sticky="w", padx=6)
        ctk.CTkRadioButton(conf_card, text="Não", variable=self.required_var, value=False).grid(row=0, column=2, sticky="w", padx=6)

        ctk.CTkLabel(conf_card, text="Quantas opções pode escolher?", text_color="#333").grid(row=1, column=0, columnspan=1, sticky="w", padx=8, pady=(6,0))
        ctk.CTkLabel(conf_card, text="No mínimo:", text_color="#333").grid(row=1, column=1, sticky="e", padx=(6,0))
        self.min_select = tk.Spinbox(conf_card, from_=0, to=100, width=6)
        self.min_select.grid(row=1, column=2, sticky="w")
        ctk.CTkLabel(conf_card, text="No máximo:", text_color="#333").grid(row=1, column=3, sticky="e", padx=(8,0))
        self.max_select = tk.Spinbox(conf_card, from_=0, to=100, width=6)
        self.max_select.grid(row=1, column=4, sticky="w")

        # botoes salvar / voltar
        btns = ctk.CTkFrame(self, fg_color="white"); btns.pack(fill="x", padx=10, pady=(6,10))
        ctk.CTkButton(btns, text="Voltar", command=self.destroy, fg_color="#9ca3af", text_color="white").pack(side="left")
        ctk.CTkButton(btns, text="Salvar", command=self._save, fg_color="#4361ee", text_color="white").pack(side="right", padx=6)

        # painel direito: produtos vinculados (apenas visível para tipo product)
        right_card = ModernCard(right_frame, "Produtos Vinculados")
        right_card.pack(fill="both", expand=True, padx=6, pady=6)
        self.products_listbox = tk.Listbox(right_card, height=20)
        self.products_listbox.pack(fill="both", expand=True)
        ctk.CTkLabel(right_card, text="Nenhum produto vinculado", text_color="#9aa0a6").pack()

        # estado interno
        self.options_data: List[Dict] = []
        self.linked_products: List[Dict] = []

        # preenche dados se for edição
        if self.question_data:
            self._load_question_data()

        # cria inicialmente os widgets conforme o tipo
        self._on_type_change()

    def _load_question_data(self):
        self.name_entry.insert(0, self.question_data.get("name", ""))
        qtype = self.question_data.get("type", "text")
        self.type_var.set(qtype)
        self.current_type = qtype # Atualiza o tipo atual ao carregar
        self.required_var.set(bool(self.question_data.get("required", False)))
        self.min_select.delete(0, "end"); self.min_select.insert(0, str(self.question_data.get("min", 0)))
        self.max_select.delete(0, "end"); self.max_select.insert(0, str(self.question_data.get("max", 0)))

        self.options_data = self.question_data.get("options", [])
        self.linked_products = self.question_data.get("products", [])

    def _clear_dynamic_area(self):
        for w in self.dynamic_area.winfo_children():
            w.destroy()

    def _load_global_modifiers(self):
        """Busca todos os modificadores/adicionais da API."""
        try:
            self.global_modifiers = self.api_client.get_modifiers() or []
        except Exception as e:
            messagebox.showerror("Erro de API", f"Não foi possível carregar os adicionais: {e}", parent=self)
            self.global_modifiers = []

    def _open_import_modifier_dialog(self):
        """Abre uma janela para selecionar adicionais e importá-los como opções."""
        if not self.global_modifiers:
            messagebox.showinfo("Aviso", "Nenhum adicional cadastrado para importar.", parent=self)
            return

        dlg = ctk.CTkToplevel(self)
        dlg.title("Importar Adicionais como Respostas")
        dlg.geometry("400x450")
        dlg.transient(self); dlg.grab_set()

        list_frame = ctk.CTkFrame(dlg, fg_color="white")
        list_frame.pack(fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(list_frame, text="Selecione os adicionais para usar como resposta:", text_color="#333").pack(anchor="w")

        listbox = tk.Listbox(list_frame, selectmode=tk.EXTENDED)
        listbox.pack(fill="both", expand=True, pady=5)

        for mod in self.global_modifiers:
            listbox.insert(tk.END, mod['name'])

        def _import_selected():
            selected_indices = listbox.curselection()
            if not selected_indices:
                dlg.destroy()
                return

            existing_labels = {opt['label'] for opt in self.options_data}

            imported_count = 0
            for i in selected_indices:
                modifier_name = listbox.get(i)
                if modifier_name not in existing_labels:
                    self.options_data.append({
                        "label": modifier_name,
                        "qtde_permitido": 1,
                        "tipo": "Complemento"
                    })
                    existing_labels.add(modifier_name)
                    imported_count += 1

            if imported_count > 0:
                self._refresh_options_tree()

            dlg.destroy()

        btn_frame = ctk.CTkFrame(dlg, fg_color="white"); btn_frame.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(btn_frame, text="Importar Selecionados", command=_import_selected).pack(side="right")
        ttk.Button(btn_frame, text="Cancelar", command=dlg.destroy).pack(side="right", padx=(0, 5))

    def _open_add_observation(self):
        """Abre um modal para adicionar uma nova opção de observação."""
        dlg = ctk.CTkToplevel(self)
        dlg.title("Nova Opção de Observação")
        dlg.geometry("420x180")
        dlg.resizable(False, False)
        dlg.transient(self); dlg.grab_set()

        ctk.CTkLabel(dlg, text="Resposta (Observação):", text_color="#333").pack(anchor="w", padx=10, pady=(8,0))
        obs_entry = ttk.Entry(dlg)
        obs_entry.pack(fill="x", padx=10, pady=(0,8))

        ctk.CTkLabel(dlg, text="Mostrar no cupom como (opcional):", text_color="#333").pack(anchor="w", padx=10)
        cupom_entry = ttk.Entry(dlg)
        cupom_entry.pack(fill="x", padx=10, pady=(0,8))
        obs_entry.focus_set()

        def _save_observation():
            label = obs_entry.get().strip()
            if not label:
                messagebox.showerror("Erro", "A observação não pode estar vazia.", parent=dlg)
                return

            cupom_label = cupom_entry.get().strip()
            if not cupom_label:
                cupom_label = label

            self.options_data.append({
                "label": label,
                "cupom": cupom_label,
                "qtde_permitido": 0
            })
            self._refresh_observations_tree()
            dlg.destroy()

        btns = ctk.CTkFrame(dlg, fg_color="white"); btns.pack(fill="x", pady=(10,8), padx=10)
        ttk.Button(btns, text="Salvar", command=_save_observation).pack(side="right")
        ttk.Button(btns, text="Cancelar", command=dlg.destroy).pack(side="right", padx=(0, 6))

    def _refresh_observations_tree(self):
        """Atualiza a Tabela (Treeview) de observações."""
        if not hasattr(self, "observations_tree"):
            return
        for item in self.observations_tree.get_children():
            self.observations_tree.delete(item)
        for opt in self.options_data:
            label = opt.get("label", "")
            cupom = opt.get("cupom", label)
            self.observations_tree.insert("", "end", values=(label, cupom))

    def _on_type_change(self):
        """Recria a área dinâmica e gerencia a limpeza de dados ao trocar de tipo."""
        new_type = self.type_var.get()

        # Se o tipo mudou E já existem opções cadastradas, pede confirmação.
        if new_type != self.current_type and self.options_data:
            confirm = messagebox.askyesno(
                "Confirmar Mudança",
                "Mudar o tipo de pergunta irá apagar todas as respostas já adicionadas. Deseja continuar?",
                parent=self
            )
            if confirm:
                self.options_data.clear()
            else:
                self.type_var.set(self.current_type)
                return

        self._clear_dynamic_area()
        t = self.type_var.get()

        if t == "text":
            toolbar = ctk.CTkFrame(self.dynamic_area, fg_color="white"); toolbar.pack(fill="x", pady=(0,4))
            ttk.Button(toolbar, text="Adicionar Observação...", command=self._open_add_observation).pack(side="left")
            ttk.Button(toolbar, text="Excluir Selecionada", command=self._remove_selected_option).pack(side="left", padx=6)

            cols = ("resposta", "cupom")
            self.observations_tree = ttk.Treeview(self.dynamic_area, columns=cols, show="headings", height=6)
            self.observations_tree.heading("resposta", text="Resposta (Observação)")
            self.observations_tree.heading("cupom", text="Texto no Cupom")
            self.observations_tree.column("resposta", width=320)
            self.observations_tree.column("cupom", width=320)
            self.observations_tree.pack(fill="both", expand=False)
            self._refresh_observations_tree()

        elif t == "select":
            toolbar = ctk.CTkFrame(self.dynamic_area, fg_color="white"); toolbar.pack(fill="x", pady=(0,4))
            ttk.Button(toolbar, text="Adicionar Manualmente...", command=self._open_add_option).pack(side="left")
            ttk.Button(toolbar, text="Importar de Adicionais", command=self._open_import_modifier_dialog).pack(side="left", padx=6)
            ttk.Button(toolbar, text="Excluir", command=self._remove_selected_option).pack(side="left", padx=6)

            cols = ("tipo", "opcao", "qtde")
            self.options_tree = ttk.Treeview(self.dynamic_area, columns=cols, show="headings", height=6)
            self.options_tree.heading("tipo", text="Tipo")
            self.options_tree.heading("opcao", text="Opção")
            self.options_tree.heading("qtde", text="Qtde. Permitido")
            self.options_tree.column("tipo", width=80)
            self.options_tree.column("opcao", width=320)
            self.options_tree.column("qtde", width=100, anchor="center")
            self.options_tree.pack(fill="both", expand=False)
            self._refresh_options_tree()

        elif t == "product":
            toolbar = ctk.CTkFrame(self.dynamic_area, fg_color="white"); toolbar.pack(fill="x", pady=(0,4))
            ttk.Button(toolbar, text="Adicionar Opção...", command=self._open_add_option).pack(side="left")
            ttk.Button(toolbar, text="Excluir Opção", command=self._remove_selected_option).pack(side="left", padx=6)
            cols = ("tipo", "opcao", "qtde")
            self.options_tree = ttk.Treeview(self.dynamic_area, columns=cols, show="headings", height=6)
            # ... (código para a treeview de produto) ...
            self.options_tree.pack(fill="both", expand=False)
            vbox = ctk.CTkFrame(self.dynamic_area, fg_color="white"); vbox.pack(fill="x", pady=(8,0))
            ttk.Button(vbox, text="Vincular produto (simulação)", command=self._link_product_sim).pack(side="left")
            ttk.Button(vbox, text="Remover produto vinculado", command=self._remove_linked_product).pack(side="left", padx=6)
            self._refresh_options_tree()
            self._refresh_products_listbox()

        else:
            ctk.CTkLabel(self.dynamic_area, text="Tipo desconhecido", text_color="#333").pack()

        self.current_type = self.type_var.get()
        self._update_right_panel_visibility()

    def _update_right_panel_visibility(self):
        if self.type_var.get() == "product":
            self.products_listbox.master.master.pack_propagate(False)
            self._refresh_products_listbox()
        else:
            self.products_listbox.delete(0, "end")
            pass

    def _open_add_option(self):
        """Abre modal para adicionar uma opção genérica (para Complemento/Produto)."""
        dlg = ctk.CTkToplevel(self)
        dlg.title("Nova Opção de Resposta")
        dlg.geometry("420x160")
        dlg.resizable(False, False)
        # ... (código do _open_add_option igual ao original)

    def _remove_selected_option(self):
        current_type = self.type_var.get()
        tree_to_use = None

        if current_type in ["select", "product"] and hasattr(self, "options_tree"):
            tree_to_use = self.options_tree
        elif current_type == "text" and hasattr(self, "observations_tree"):
            tree_to_use = self.observations_tree

        if not tree_to_use: return

        sel = tree_to_use.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Nenhuma opção selecionada.", parent=self)
            return

        idx = tree_to_use.index(sel[0])
        try:
            self.options_data.pop(idx)
        except IndexError:
            pass

        if current_type == "text":
            self._refresh_observations_tree()
        else:
            self._refresh_options_tree()

    def _refresh_options_tree(self):
        if not hasattr(self, "options_tree"):
            return
        for it in self.options_tree.get_children():
            self.options_tree.delete(it)
        for opt in self.options_data:
            tipo = opt.get("tipo", "")
            label = opt.get("label", "")
            qt = opt.get("qtde_permitido", 0)
            self.options_tree.insert("", "end", values=(tipo, label, qt))

    def _link_product_sim(self):
        name = simpledialog.askstring("Vincular produto", "Nome do produto para vincular (simulação):", parent=self)
        if name:
            self.linked_products.append({"id": len(self.linked_products)+1, "name": name})
            self._refresh_products_listbox()

    def _remove_linked_product(self):
        sel = self.products_listbox.curselection()
        if not sel:
            messagebox.showwarning("Aviso", "Nenhum produto selecionado.", parent=self)
            return
        idx = sel[0]
        try:
            self.linked_products.pop(idx)
        except:
            pass
        self._refresh_products_listbox()

    def _refresh_products_listbox(self):
        self.products_listbox.delete(0, "end")
        for p in self.linked_products:
            display = f"{p.get('id')} - {p.get('name')}"
            self.products_listbox.insert("end", display)

    def _save(self):
        name = self.name_entry.get().strip()
        if not name:
            messagebox.showerror("Erro", "Nome da pergunta é obrigatório.")
            return

        payload = {
            "name": name,
            "type": self.type_var.get(),
            "required": bool(self.required_var.get()),
            "min": int(self.min_select.get()),
            "max": int(self.max_select.get()),
            "options": [],
            "products": self.linked_products
        }

        t = self.type_var.get()
        if t in ["text", "select", "product"]:
            payload["options"] = self.options_data.copy()

        if self.question_data.get("id"):
            success = self.api_client.update_question(self.question_data["id"], payload)
        else:
            saved = self.api_client.save_question(payload)
            success = bool(saved)

        if success:
            messagebox.showinfo("Sucesso", "Pergunta salva.")
            if self.save_callback:
                self.save_callback()
            self.destroy()
        else:
            messagebox.showerror("Erro", "Falha ao salvar pergunta.")

# --- PAINEL PRINCIPAL DE GERENCIAMENTO DE PRODUTOS ---
class ProductManagementPanel(ctk.CTkFrame):
    def __init__(self, parent, api_client, pdv_refresh_callback=None):
        super().__init__(parent, fg_color="#f8f9fa")
        self.api_client = api_client; setup_modern_styles()
        self.pdv_refresh_callback = pdv_refresh_callback; self.all_products_cache = None; self.debounce_job = None; self.size_groups_cache = []
        self.questions_cache = []
        self.pack(fill="both", expand=True)
        title_frame = ctk.CTkFrame(self, fg_color="#f8f9fa"); title_frame.pack(fill="x", padx=20, pady=(20, 10))
        ctk.CTkLabel(title_frame, text="Gestão de Itens", font=("Helvetica", 18, "bold"), text_color="#333").pack(side="left")
        # CTkTabview substitui o ttk.Notebook
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill="both", expand=True, padx=20, pady=10)
        self.tabview.add('Produtos Simples')
        self.tabview.add('Produtos por Tamanho')
        self.tabview.add('Combo de Produtos')
        self.tabview.add('Perguntas')
        self.tab_simple_products = self.tabview.tab('Produtos Simples')
        self.tab_sized_products = self.tabview.tab('Produtos por Tamanho')
        self.tab_combo_products = self.tabview.tab('Combo de Produtos')
        self.tab_questions = self.tabview.tab('Perguntas')
        self.setup_simple_products_tab(self.tab_simple_products)
        self.setup_sized_products_tab(self.tab_sized_products)
        self.setup_combo_products_tab(self.tab_combo_products)
        self.setup_questions_tab(self.tab_questions)
        self.load_products()

    def setup_simple_products_tab(self, parent_tab):
        main_card = ModernCard(parent_tab, "Produtos Cadastrados"); main_card.pack(fill="both", expand=True, pady=10)
        action_bar = ctk.CTkFrame(main_card, fg_color="white"); action_bar.pack(fill="x", pady=(0, 10))
        search_frame = ctk.CTkFrame(action_bar, fg_color="white"); search_frame.pack(side="left", fill="x", expand=True)
        self.search_var = tk.StringVar()
        search_entry = ctk.CTkEntry(search_frame, textvariable=self.search_var); search_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        search_entry.insert(0, "Buscar produto..."); search_entry.bind("<FocusIn>", lambda e: e.widget.delete(0, tk.END) if e.widget.get() == "Buscar produto..." else None)
        search_entry.bind("<FocusOut>", lambda e: e.widget.insert(0, "Buscar produto...") if not e.widget.get() else None)
        self.search_var.trace_add("write", self.on_search_key_press)
        right_button_frame = ctk.CTkFrame(action_bar, fg_color="white"); right_button_frame.pack(side="right")
        ctk.CTkButton(right_button_frame, text="Importar Excel", command=self.import_from_excel, fg_color="#4361ee", text_color="white").pack(side="right", padx=3)
        ctk.CTkButton(right_button_frame, text="Exportar PDF", command=self.export_products_pdf, fg_color="#4361ee", text_color="white").pack(side="right", padx=3)
        ctk.CTkButton(right_button_frame, text="Novo Produto", command=self.show_registration_window, fg_color="#4361ee", text_color="white").pack(side="right", padx=3)
        tree_frame = ctk.CTkFrame(main_card, fg_color="white"); tree_frame.pack(fill="both", expand=True, padx=5, pady=5)
        scrollbar = ttk.Scrollbar(tree_frame); scrollbar.pack(side="right", fill="y")
        self.tree = ttk.Treeview(tree_frame, columns=("id", "nome", "preco", "categoria", "stock"), show="headings", style="Modern.Treeview", yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.tree.yview)
        self.tree.heading("id", text="ID"); self.tree.heading("nome", text="Nome"); self.tree.heading("preco", text="Preço Venda");
        self.tree.heading("categoria", text="Categoria"); self.tree.heading("stock", text="Estoque")
        self.tree.column("id", width=0, stretch=False); self.tree.column("nome", width=250, stretch=True);
        self.tree.column("preco", width=100, anchor="e"); self.tree.column("categoria", width=150); self.tree.column("stock", width=80, anchor="center")
        self.tree.pack(fill="both", expand=True)
        self.context_menu = tk.Menu(self.tree, tearoff=0); self.context_menu.add_command(label="Editar", command=self.edit_product); self.context_menu.add_command(label="Excluir", command=self.delete_product)
        self.tree.bind("<Button-3>", self.show_context_menu); self.tree.bind("<Double-1>", self.edit_product)

    def setup_sized_products_tab(self, parent_tab):
        container = ctk.CTkFrame(parent_tab, fg_color="#f8f9fa"); container.pack(fill="both", expand=True, pady=10)
        left_frame = ModernCard(container, "1. Tipos de Produto (Modelos)"); left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        action_frame = ctk.CTkFrame(left_frame, fg_color="white"); action_frame.pack(fill="x", pady=5)
        ctk.CTkButton(action_frame, text="Novo Tipo", command=self._open_size_group_window, fg_color="#4361ee", text_color="white").pack(side="left", padx=2)
        ctk.CTkButton(action_frame, text="Editar Tipo", command=self._edit_selected_size_group, fg_color="#4361ee", text_color="white").pack(side="left", padx=2)
        ctk.CTkButton(action_frame, text="Excluir Tipo", command=self._delete_selected_size_group, fg_color="#9ca3af", text_color="white").pack(side="left", padx=2)
        self.size_group_tree = ttk.Treeview(left_frame, columns=("id", "name"), show="headings", style="Modern.Treeview")
        self.size_group_tree.heading("id", text="ID"); self.size_group_tree.heading("name", text="Nome do Tipo (Ex: Pizza)")
        self.size_group_tree.column("id", width=0, stretch=False); self.size_group_tree.pack(fill="both", expand=True, pady=5)
        self.size_group_tree.bind("<<TreeviewSelect>>", self._on_size_group_select)
        right_frame = ModernCard(container, "2. Produtos com Variação"); right_frame.pack(side="left", fill="both", expand=True)
        right_action_frame = ctk.CTkFrame(right_frame, fg_color="white"); right_action_frame.pack(fill="x")
        ctk.CTkLabel(right_action_frame, text="Produtos que usam o tipo:", font=("Helvetica", 10, "bold"), text_color="#333").pack(side="left", anchor="w")
        self.create_variable_product_btn = ctk.CTkButton(right_action_frame, text="Novo Produto com este Tipo", command=self._create_variable_product, state="disabled", fg_color="#4361ee", text_color="white")
        self.create_variable_product_btn.pack(side="right")
        self.variable_products_tree = ttk.Treeview(right_frame, columns=("id", "name", "prices"), show="headings", style="Modern.Treeview")
        self.variable_products_tree.heading("id", text="ID"); self.variable_products_tree.heading("name", text="Nome do Produto"); self.variable_products_tree.heading("prices", text="Preços")
        self.variable_products_tree.column("id", width=0, stretch=False); self.variable_products_tree.pack(fill="both", expand=True, pady=5)
        self.variable_products_tree_menu = tk.Menu(self.variable_products_tree, tearoff=0)
        self.variable_products_tree_menu.add_command(label="Editar Produto", command=self._edit_variable_product)
        self.variable_products_tree_menu.add_command(label="Excluir Produto", command=self._delete_variable_product)
        self.variable_products_tree.bind("<Button-3>", lambda e: self.variable_products_tree_menu.post(e.x_root, e.y_root))
        self.variable_products_tree.bind("<Double-1>", self._edit_variable_product)

    def setup_combo_products_tab(self, parent_tab):
        main_card = ModernCard(parent_tab, "Combos Cadastrados"); main_card.pack(fill="both", expand=True, pady=10)
        action_bar = ctk.CTkFrame(main_card, fg_color="white"); action_bar.pack(fill="x", pady=(0, 10))
        ctk.CTkButton(action_bar, text="Novo Combo", command=self._create_combo_product, fg_color="#4361ee", text_color="white").pack(side="left")
        self.combo_tree = ttk.Treeview(main_card, columns=("id", "name", "price", "items"), show="headings", style="Modern.Treeview")
        self.combo_tree.heading("id", text="ID"); self.combo_tree.heading("name", text="Nome do Combo")
        self.combo_tree.heading("price", text="Preço Final"); self.combo_tree.heading("items", text="Itens Inclusos")
        self.combo_tree.column("id", width=0, stretch=False); self.combo_tree.column("name", width=200, stretch=True)
        self.combo_tree.column("price", width=100, anchor="e"); self.combo_tree.column("items", width=300)
        self.combo_tree.pack(fill="both", expand=True)
        self.combo_tree.bind("<Double-1>", self._edit_combo_product)

    def setup_questions_tab(self, parent_tab):
        main_card = ModernCard(parent_tab, "Perguntas Cadastradas")
        main_card.pack(fill="both", expand=True, pady=10)

        action_bar = ctk.CTkFrame(main_card, fg_color="white")
        action_bar.pack(fill="x", pady=(0, 10))

        ctk.CTkButton(action_bar, text="Nova Pergunta", command=self._create_question, fg_color="#4361ee", text_color="white").pack(side="left")
        ctk.CTkButton(action_bar, text="Editar Selecionada", command=self._edit_question, fg_color="#4361ee", text_color="white").pack(side="left", padx=5)
        ctk.CTkButton(action_bar, text="Excluir Selecionada", command=self._delete_question, fg_color="#9ca3af", text_color="white").pack(side="left")

        # ===== Cria a Treeview (Opção B) com coluna 'options' desde o início =====
        self.questions_tree = ttk.Treeview(
            main_card,
            columns=("id", "name", "type", "required", "options"),
            show="headings",
            style="Modern.Treeview"
        )
        self.questions_tree.heading("id", text="ID")
        self.questions_tree.heading("name", text="Pergunta")
        self.questions_tree.heading("type", text="Tipo")
        self.questions_tree.heading("required", text="Obrigatória")
        self.questions_tree.heading("options", text="Opções")

        # Ajuste de larguras/âncoras
        self.questions_tree.column("id", width=0, stretch=False)
        self.questions_tree.column("name", width=300, stretch=True)
        self.questions_tree.column("type", width=150)
        self.questions_tree.column("required", width=100, anchor="center")
        self.questions_tree.column("options", width=250, anchor="w")

        self.questions_tree.pack(fill="both", expand=True)
        self.questions_tree.bind("<Double-1>", self._edit_question)

    def _load_questions(self):
        """
        Carrega perguntas do api_client e popula a self.questions_tree
        mostrando também um resumo das opções (se existirem).
        """
        # Se a tree não existir por algum motivo, evita crash
        if not hasattr(self, "questions_tree"):
            return

        # Limpa a tree existente
        for item in self.questions_tree.get_children():
            self.questions_tree.delete(item)

        # Busca do API (ou cache local)
        self.questions_cache = self.api_client.get_questions() or []

        # Popula a tree com id, nome, tipo, obrigatório e opções (resumidas)
        for question in self.questions_cache:
            required_text = "Sim" if question.get('required') else "Não"
            options = question.get('options', [])

            # --- CORREÇÃO APLICADA AQUI ---
            if options:
                # Extrai o valor da chave 'label' de cada dicionário na lista
                option_labels = [
                    opt.get('label', '') for opt in options if isinstance(opt, dict)
                ]
                joined = ", ".join(option_labels)
                options_str = (joined[:120] + "...") if len(joined) > 120 else joined
            else:
                options_str = ""
            # --- FIM DA CORREÇÃO ---

            self.questions_tree.insert("", "end", values=(
                question.get('id'),
                question.get('name'),
                question.get('type', 'N/A'),
                required_text,
                options_str
            ))

    def _load_size_groups(self):
        for item in self.size_group_tree.get_children(): self.size_group_tree.delete(item)
        self.size_groups_cache = self.api_client.get_size_groups()
        if self.size_groups_cache:
            for group in self.size_groups_cache: self.size_group_tree.insert("", "end", values=(group['id'], group['name']))
        self._on_size_group_select()

    def _on_size_group_select(self, event=None):
        selected_item = self.size_group_tree.selection()
        if selected_item:
            try:
                self.create_variable_product_btn.configure(state="normal")
            except Exception:
                pass
            group_id = self.size_group_tree.item(selected_item[0], "values")[0]
            self._populate_variable_products_tree(group_id)
        else:
            try:
                self.create_variable_product_btn.configure(state="disabled")
            except Exception:
                pass
            for item in self.variable_products_tree.get_children():
                self.variable_products_tree.delete(item)

    def _populate_variable_products_tree(self, group_id):
        for item in self.variable_products_tree.get_children(): self.variable_products_tree.delete(item)
        variable_products = [p for p in self.all_products_cache if p.get('sizeGroupId') == group_id]
        for prod in variable_products:
            prices_str = ", ".join([f"{k}: R${v:.2f}" for k, v in prod.get('prices', {}).items()])
            self.variable_products_tree.insert("", "end", values=(prod['id'], prod['name'], prices_str))

    def _open_size_group_window(self, group_data=None):
        SizeGroupWindow(self, self.api_client, group_data, save_callback=self._load_size_groups)

    def _edit_selected_size_group(self):
        selected_item = self.size_group_tree.selection()
        if not selected_item: messagebox.showinfo("Aviso", "Selecione um tipo de produto para editar.", parent=self); return
        group_id = self.size_group_tree.item(selected_item[0], "values")[0]
        selected_group = next((g for g in self.size_groups_cache if g['id'] == group_id), None)
        if selected_group: self._open_size_group_window(group_data=selected_group)

    def _delete_selected_size_group(self):
        selected_item = self.size_group_tree.selection()
        if not selected_item: messagebox.showinfo("Aviso", "Selecione um tipo para excluir.", parent=self); return
        group_id, group_name = self.size_group_tree.item(selected_item[0], "values")
        if messagebox.askyesno("Confirmar Exclusão", f"Tem certeza que deseja excluir o tipo '{group_name}'?", parent=self):
            if self.api_client.delete_size_group(group_id):
                messagebox.showinfo("Sucesso", f"O tipo '{group_name}' foi excluído.", parent=self); self._load_size_groups()
            else: messagebox.showerror("Erro", "Não foi possível excluir o tipo de produto.", parent=self)

    def _create_variable_product(self):
        selected_item = self.size_group_tree.selection()
        if not selected_item: messagebox.showinfo("Aviso", "Selecione um Tipo de Produto primeiro.", parent=self); return
        group_id = self.size_group_tree.item(selected_item[0], "values")[0]
        selected_group = next((g for g in self.size_groups_cache if g['id'] == group_id), None)
        if selected_group: VariableProductWindow(self, self.api_client, selected_group, refresh_callback=self.load_products)

    def _edit_variable_product(self, event=None):
        selected_item = self.variable_products_tree.selection()
        if not selected_item: return
        product_id = self.variable_products_tree.item(selected_item[0], "values")[0]
        product_data = next((p for p in self.all_products_cache if p['id'] == product_id), None)
        selected_group_item = self.size_group_tree.selection()
        if not selected_group_item: messagebox.showerror("Erro", "Selecione o 'Tipo' do produto na lista da esquerda para poder editá-lo.", parent=self); return
        group_id = self.size_group_tree.item(selected_group_item[0], "values")[0]
        size_group = next((g for g in self.size_groups_cache if g['id'] == group_id), None)
        if product_data and size_group:
            VariableProductEditWindow(self, self.api_client, product_data, size_group, refresh_callback=self.load_products)
        else: messagebox.showerror("Erro", "Não foi possível encontrar todos os dados para edição.", parent=self)

    def _delete_variable_product(self):
        selected_item = self.variable_products_tree.selection()
        if not selected_item: return
        product_id, product_name = self.variable_products_tree.item(selected_item[0], "values")[0:2]
        if messagebox.askyesno("Confirmar Exclusão", f"Tem certeza que deseja excluir o produto '{product_name}'?", parent=self):
            if self.api_client.delete_product(product_id):
                messagebox.showinfo("Sucesso", "Produto excluído.", parent=self); self.load_products()
            else: messagebox.showerror("Erro", "Falha ao excluir o produto.", parent=self)

    def _create_combo_product(self):
        simple_products = [p for p in self.all_products_cache if p.get('productType', 'simple') == 'simple']
        if not simple_products: messagebox.showinfo("Aviso", "Cadastre produtos simples antes de criar um combo.", parent=self); return
        ComboProductWindow(self, self.api_client, simple_products, refresh_callback=self.load_products)

    def _edit_combo_product(self, event=None):
        selected_item = self.combo_tree.selection()
        if not selected_item: return
        combo_id = self.combo_tree.item(selected_item[0], "values")[0]
        combo_data = next((p for p in self.all_products_cache if p['id'] == combo_id), None)
        simple_products = [p for p in self.all_products_cache if p.get('productType', 'simple') == 'simple']
        if combo_data:
            ComboProductWindow(self, self.api_client, simple_products, combo_data=combo_data, refresh_callback=self.load_products)

    def show_registration_window(self):
        ProductRegistrationWindow(self, self.api_client, refresh_callback=self.load_products)

    def edit_product(self, event=None):
        selected_item = self.tree.selection()
        if not selected_item: return
        product_id = self.tree.item(selected_item[0], "values")[0]
        full_product_data = self.api_client.get_product_by_id(product_id)
        if full_product_data:
            ProductEditWindow(self, self.api_client, product_id, full_product_data, refresh_callback=self.load_products)
        else: messagebox.showerror("Erro", "Não foi possível carregar dados do produto.", parent=self)

    def show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item: self.tree.selection_set(item); self.context_menu.post(event.x_root, event.y_root)

    def delete_product(self):
        selected_item = self.tree.selection()
        if not selected_item: return
        item_values = self.tree.item(selected_item[0], "values"); item_id, item_name = item_values[0], item_values[1]
        if messagebox.askyesno("Confirmação", f"Excluir '{item_name}'?", parent=self):
            if self.api_client.delete_product(item_id): self.load_products()
            else: messagebox.showerror("Erro", f"Falha ao excluir '{item_name}'", parent=self)

    def on_search_key_press(self, *args):
        if self.debounce_job: self.after_cancel(self.debounce_job)
        self.debounce_job = self.after(300, self.filter_products)

    def filter_products(self, *args):
        if not hasattr(self, 'tree') or self.all_products_cache is None: return
        for item in self.tree.get_children(): self.tree.delete(item)
        search_term = self.search_var.get().lower().strip()
        if search_term == "buscar produto...": search_term = ""
        simple_products = [p for p in self.all_products_cache if p.get('productType', 'simple') == 'simple']
        # robust search protecting missing fields
        if search_term:
            filtered_products = []
            for p in simple_products:
                name_l = str(p.get("name", "")).lower()
                cat_l = str(p.get("category_name", "")).lower()
                if search_term in name_l or search_term in cat_l:
                    filtered_products.append(p)
        else:
            filtered_products = simple_products

        for prod in filtered_products:
            pid = prod.get("id")
            name = prod.get("name") or "Sem nome"
            if pid is None:
                continue  # skip rows that cannot be edited/identified
            price_val = prod.get("price", 0.0)
            try:
                price_f = float(price_val)
            except Exception:
                price_f = 0.0
            stock = prod.get("stock", 0)
            try:
                low = float(stock) <= 5
            except Exception:
                low = False
            tags = ['low_stock'] if low else []
            self.tree.insert(
                "", "end",
                values=(pid, name, f"R$ {price_f:.2f}", prod.get("category_name", "N/A"), stock),
                tags=tuple(tags)
            )
        self.tree.tag_configure('low_stock', foreground='#ef4444')

    def load_products(self):
        try:
            products = self.api_client.get_products()
            if products: products.sort(key=lambda p: p.get('name', '').lower())
            self.all_products_cache = products if products else []
        except Exception as e:
            messagebox.showerror("Erro de API", f"Não foi possível carregar produtos: {e}", parent=self); self.all_products_cache = []

        # Atualiza todas as abas
        self.filter_products()
        if hasattr(self, '_load_size_groups'): self._load_size_groups()
        if hasattr(self, '_populate_combo_tree'): self._populate_combo_tree()
        if hasattr(self, '_load_questions'): self._load_questions()
        if hasattr(self, 'size_group_tree') and self.size_group_tree and self.size_group_tree.selection():
            self._on_size_group_select(None)

        # Notify PDV to refresh its product cache (search modal)
        try:
            if callable(getattr(self, 'pdv_refresh_callback', None)):
                self.pdv_refresh_callback()
        except Exception:
            pass

    def _populate_combo_tree(self):
        for item in self.combo_tree.get_children(): self.combo_tree.delete(item)
        combo_products = [p for p in self.all_products_cache if p.get('productType') == 'combo']
        for combo in combo_products:
            cid = combo.get('id')
            if cid is None:
                continue
            cname = combo.get('name') or 'Sem nome'
            price_val = combo.get('price', 0.0)
            try:
                price_f = float(price_val)
            except Exception:
                price_f = 0.0
            items_str = ", ".join([str(item.get('name', '')) for item in combo.get('comboItems', []) if item.get('name')])
            self.combo_tree.insert("", "end", values=(cid, cname, f"R$ {price_f:.2f}", items_str))

    def export_products_pdf(self):
        products = self.all_products_cache
        if not products: messagebox.showinfo("Info", "Nenhum produto para exportar.", parent=self); return
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")],
                title="Salvar Relatório como PDF",
                initialfile=f"relatorio_produtos_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            )
            if not filename: return
            doc = SimpleDocTemplate(filename, pagesize=A4); elements = []
            styles = getSampleStyleSheet()
            elements.append(Paragraph("Relatório de Produtos", styles['h1']))
            elements.append(Paragraph(f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", styles['Normal']))
            elements.append(Paragraph("<br/><br/>", styles['Normal']))
            data = [["Nome", "Preço Venda", "Preço Custo", "Categoria", "Estoque"]]
            for prod in products:
                name = prod.get("name") or "Sem nome"
                price_val = prod.get("price", 0.0)
                try:
                    price_f = float(price_val)
                except Exception:
                    price_f = 0.0
                cost = prod.get('cost_price', 0.0)
                try:
                    cost_f = float(cost)
                except Exception:
                    cost_f = 0.0
                data.append([
                    Paragraph(name, styles['Normal']), f"R$ {price_f:.2f}",
                    f"R$ {cost_f:.2f}",
                    Paragraph(prod.get("category_name", "N/A"), styles['Normal']),
                    str(prod.get("stock", 0))
                ])
            table = Table(data, colWidths=[200, 80, 80, 100, 50])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4361ee')), ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'), ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'), ('BOTTOMPADDING', (0,0), (-1,0), 12),
                ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#f5f7fd')),
                ('GRID', (0,0), (-1,-1), 1, colors.grey)
            ]))
            elements.append(table); doc.build(elements)
            messagebox.showinfo("Sucesso", f"Relatório exportado: {os.path.basename(filename)}", parent=self)
        except Exception as e: messagebox.showerror("Erro Exportação", f"Não foi possível exportar: {e}", parent=self)

    def import_from_excel(self):
        file_path = filedialog.askopenfilename(
            title="Selecione a planilha Excel", filetypes=[("Excel Files", "*.xlsx;*.xls")]
        )
        if not file_path: return
        try:
            categories = self.api_client.get_categories()
            category_mapping = {cat['name'].lower(): cat['id'] for cat in categories} if categories else {}
        except Exception as e:
            messagebox.showerror("Erro de API", f"Não foi possível buscar as categorias: {e}", parent=self); return
        try:
            df = pd.read_excel(file_path)
            df.columns = df.columns.str.lower().str.strip().str.replace(' ', '_')
            column_map = {
                'nome': 'name', 'preço_de_venda': 'price', 'preço': 'price',
                'preço_de_custo': 'cost_price', 'preço_custo': 'cost_price',
                'estoque': 'stock', 'categoria': 'category_name', 'ean': 'ean',
                'imagemurl': 'image', 'modificadores': 'modifiers',
                'visivel_online': 'show_on_online_menu', 'visível_online': 'show_on_online_menu'
            }
            df.rename(columns=column_map, inplace=True)
            required_columns = ['name', 'price', 'stock', 'category_name']
            if not all(col in df.columns for col in required_columns):
                messagebox.showerror("Erro de Formato", "A planilha deve conter as colunas: Nome, Preço de Venda, Estoque, Categoria.", parent=self); return
        except Exception as e:
            messagebox.showerror("Erro de Leitura", f"Não foi possível ler o arquivo Excel: {e}", parent=self); return

        success_count = 0; error_list = []
        for index, row in df.iterrows():
            try:
                name = str(row['name']).strip()
                price = float(str(row['price']).strip().replace(",", "."))
                stock = int(float(str(row['stock']).strip()))
                category_name = str(row['category_name']).strip()
                cost_price = float(str(row.get('cost_price', '0')).strip().replace(",", "."))
                ean = str(row.get('ean', '')).strip()
                image_url = str(row.get('image', '')).strip()
                show_on_menu = bool(row.get('show_on_online_menu', True))
                category_id = category_mapping.get(category_name.lower())
                if not category_id: raise ValueError(f"Categoria '{category_name}' não encontrada.")

                product_data = {
                    "name": name, "price": price, "cost_price": cost_price, "stock": stock,
                    "category_id": category_id, "category_name": category_name,
                    "ean": ean, "image": image_url, "show_on_online_menu": show_on_menu,
                    "modifiers": [] # Modifiers from Excel not yet supported in this version
                }
                if self.api_client.register_product(product_data):
                    success_count += 1
                else: raise Exception("Falha na API.")
            except Exception as e:
                error_list.append(f"Linha {index + 2}: '{name}' - Erro: {e}")

        summary = f"Importação Concluída!\n\n{success_count} produtos cadastrados com sucesso.\n{len(error_list)} falhas."
        if error_list:
            messagebox.showwarning("Relatório de Erros", "Alguns produtos não puderam ser importados:\n\n" + "\n".join(error_list[:5]), parent=self)
        messagebox.showinfo("Resumo", summary, parent=self)
        self.load_products()

    def _create_question(self):
        QuestionWindow(self, self.api_client, save_callback=self._load_questions)

    def _edit_question(self, event=None):
        selected_item = self.questions_tree.selection()
        if not selected_item:
            messagebox.showinfo("Aviso", "Selecione uma pergunta para editar.", parent=self)
            return
        question_id = self.questions_tree.item(selected_item[0], "values")[0]
        question_data = next((q for q in self.questions_cache if q['id'] == question_id), None)
        if question_data:
            QuestionWindow(self, self.api_client, question_data=question_data, save_callback=self._load_questions)

    def _delete_question(self):
        selected_item = self.questions_tree.selection()
        if not selected_item:
            messagebox.showinfo("Aviso", "Selecione uma pergunta para excluir.", parent=self)
            return

        question_id, question_name = self.questions_tree.item(selected_item[0], "values")[0:2]

        if messagebox.askyesno("Confirmar Exclusão", f"Tem certeza que deseja excluir a pergunta '{question_name}'?", parent=self):
            # Assumindo que seu api_client terá um método delete_question
            if self.api_client.delete_question(question_id):
                messagebox.showinfo("Sucesso", "Pergunta excluída com sucesso.", parent=self)
                self._load_questions()
            else:
                messagebox.showerror("Erro", "Não foi possível excluir a pergunta.", parent=self)
