import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, Toplevel, filedialog
from datetime import datetime
import os
import threading
from pathlib import Path
import pandas as pd
import numpy as np
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from api_client import ApiClient
from ui_styles import ModernUI
import requests

import customtkinter as ctk
import platform

IS_WINDOWS = platform.system() == "Windows"

# --- CLASSE: MODAL DE DETALHES DA VENDA ---
class SaleDetailsDialog(ctk.CTkToplevel):
    def __init__(self, parent, sale_data: dict, pdv_main=None):
        # Centraliza em relação à janela pai (por exemplo, DebtsDialog)
        owner = parent
        super().__init__(owner)
        self._owner = owner
        self.sale_data = sale_data
        self.pdv_main = pdv_main

        sale_id = self.sale_data.get("saleNumber", "N/A")
        self.title(f"Detalhes da Venda Nº {sale_id}")

        # Cria como oculto para ajustar geometria sem flicker
        try:
            self.withdraw()
        except Exception:
            pass

        win_w, win_h = 640, 480
        try:
            self.configure(fg_color="white")
            self.resizable(False, False)
        except Exception:
            pass

        # Geometria inicial centralizada em relação ao owner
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

        # Constrói UI e preenche dados
        self.setup_ui()
        self.populate_details()

        # Ajusta tamanho final e recentraliza
        try:
            self.update_idletasks()
            req_w = max(self.winfo_reqwidth(), win_w)
            req_h = max(self.winfo_reqheight(), win_h)
            sw = self.winfo_screenwidth(); sh = self.winfo_screenheight()
            max_w, max_h = int(sw * 0.9), int(sh * 0.9)
            w = min(req_w, max_w)
            h = min(req_h, max_h)

            if owner is not None:
                owner.update_idletasks()
                ow = max(owner.winfo_width(), w)
                oh = max(owner.winfo_height(), h)
                ox = owner.winfo_rootx()
                oy = owner.winfo_rooty()
                x = ox + (ow - w)//2
                y = oy + (oh - h)//2
            else:
                x = (sw - w)//2
                y = (sh - h)//2

            self.geometry(f"{int(w)}x{int(h)}+{int(x)}+{int(y)}")
        except Exception:
            pass

        # Modal em relação ao owner
        try:
            if owner is not None:
                self.transient(owner)
            self.grab_set()
        except Exception:
            pass
        try:
            self.lift(); self.focus_force(); self.deiconify()
        except Exception:
            pass

    def _center_window(self):
        # Mantido apenas por compatibilidade (não usado mais)
        try:
            self.update_idletasks()
            width = self.winfo_width()
            height = self.winfo_height()
            owner = getattr(self, "_owner", None)
            if owner is not None:
                owner.update_idletasks()
                ow, oh = owner.winfo_width(), owner.winfo_height()
                ox, oy = owner.winfo_rootx(), owner.winfo_rooty()
                x = ox + (ow - width)//2
                y = oy + (oh - height)//2
            else:
                x = (self.winfo_screenwidth() - width)//2
                y = (self.winfo_screenheight() - height)//2
            self.geometry(f"{int(width)}x{int(height)}+{int(x)}+{int(y)}")
        except Exception:
            pass

    def setup_ui(self):
        header_frame = ctk.CTkFrame(self, fg_color=ModernUI.PRIMARY, height=50)
        header_frame.pack(fill="x")
        header_frame.pack_propagate(False)
        sale_id = self.sale_data.get("saleNumber", "N/A")
        ctk.CTkLabel(
            header_frame,
            text=f"Detalhes da Venda Nº {sale_id}",
            font=ModernUI.FONT_SUBTITLE,
            text_color="white",
        ).pack(pady=10)

        info_frame = ctk.CTkFrame(self, fg_color="white")
        info_frame.pack(fill="x")

        self.customer_label = ctk.CTkLabel(
            info_frame,
            text="Cliente: ",
            font=ModernUI.FONT_MAIN,
            text_color=ModernUI.DARK_TEXT,
        )
        self.customer_label.pack(anchor="w")
        self.date_label = ctk.CTkLabel(
            info_frame,
            text="Data: ",
            font=ModernUI.FONT_MAIN,
            text_color=ModernUI.DARK_TEXT,
        )
        self.date_label.pack(anchor="w")
        self.total_label = ctk.CTkLabel(
            info_frame,
            text="Total: ",
            font=ModernUI.FONT_BOLD,
            text_color=ModernUI.DARK_TEXT,
        )
        self.total_label.pack(anchor="w", pady=(5,0))

        items_frame = ctk.CTkFrame(self, fg_color="white")
        items_frame.pack(fill="both", expand=True)

        ctk.CTkLabel(
            items_frame,
            text="Itens da Venda:",
            font=ModernUI.FONT_BOLD,
            text_color=ModernUI.DARK_TEXT,
        ).pack(anchor="w", pady=(0, 5))

        scrollbar = ttk.Scrollbar(items_frame)
        scrollbar.pack(side="right", fill="y")
        self.items_tree = ttk.Treeview(items_frame, columns=("product", "qty", "price", "subtotal"), show="headings", yscrollcommand=scrollbar.set)

        self.items_tree.heading("product", text="Produto")
        self.items_tree.heading("qty", text="Qtd.")
        self.items_tree.heading("price", text="Preço Unit.")
        self.items_tree.heading("subtotal", text="Subtotal")

        self.items_tree.column("product", width=250)
        self.items_tree.column("qty", width=60, anchor="center")
        self.items_tree.column("price", width=100, anchor="e")
        self.items_tree.column("subtotal", width=100, anchor="e")

        self.items_tree.pack(fill="both", expand=True)
        scrollbar.config(command=self.items_tree.yview)

        footer_frame = ctk.CTkFrame(self, fg_color="white", height=60)
        footer_frame.pack(fill="x", side="bottom")
        footer_frame.pack_propagate(False)
        ctk.CTkButton(
            footer_frame,
            text="Fechar",
            command=self.destroy,
            fg_color=ModernUI.GRAY,
            hover_color="#6b7280",
            text_color="white",
            font=ModernUI.FONT_BOLD,
            width=110,
        ).pack(side="right", padx=15, pady=10)

    def populate_details(self):
        customer_name = self.sale_data.get("customerName", "Não informado")
        sale_date_utc = self.sale_data.get("date", "N/A")
        sale_date_local = self.pdv_main._convert_to_local_time(sale_date_utc) if self.pdv_main else sale_date_utc
        total = self.sale_data.get("total", 0.0)

        self.customer_label.configure(text=f"Cliente: {customer_name}")
        self.date_label.configure(text=f"Data: {sale_date_local}")
        self.total_label.configure(text=f"Total: R$ {total:.2f}")

        for item in self.sale_data.get("items", []):
            subtotal = item.get("quantity", 0) * item.get("price", 0)
            self.items_tree.insert("", "end", values=(
                item.get("name", "N/A"),
                item.get("quantity", 0),
                f"R$ {item.get('price', 0.0):.2f}",
                f"R$ {subtotal:.2f}"
            ))

# --- NOVA CLASSE: MODAL DE FORMA DE PAGAMENTO ---
class PaymentMethodDialog(ctk.CTkToplevel):
    def __init__(self, parent):
        # Centraliza em relação ao pai (DebtsDialog) e bloqueia como modal
        owner = parent
        super().__init__(owner)
        self._owner = owner
        self.title("Forma de Pagamento")
        self.selected_method = None

        # Oculta para evitar flicker enquanto ajusta geometria
        try:
            self.withdraw()
        except Exception:
            pass

        win_w, win_h = 420, 220
        try:
            self.configure(fg_color="white")
        except Exception:
            pass
        try:
            self.resizable(False, False)
        except Exception:
            pass

        # Geometria inicial centralizada em relação ao owner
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

        # Constrói UI
        self.setup_ui()

        # Ajusta ao conteúdo e recentraliza
        try:
            self.update_idletasks()
            req_w = max(self.winfo_reqwidth(), win_w)
            req_h = max(self.winfo_reqheight(), win_h)
            sw = self.winfo_screenwidth(); sh = self.winfo_screenheight()
            max_w, max_h = int(sw * 0.6), int(sh * 0.6)
            w = min(req_w, max_w)
            h = min(req_h, max_h)

            if owner is not None:
                owner.update_idletasks()
                ow = max(owner.winfo_width(), w)
                oh = max(owner.winfo_height(), h)
                ox = owner.winfo_rootx()
                oy = owner.winfo_rooty()
                x = ox + (ow - w)//2
                y = oy + (oh - h)//2
            else:
                x = (sw - w)//2
                y = (sh - h)//2

            self.geometry(f"{int(w)}x{int(h)}+{int(x)}+{int(y)}")
        except Exception:
            pass

        # Modal em relação ao owner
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

    def _center_window(self):
        # Mantido apenas por compatibilidade se for chamado de fora
        try:
            self.update_idletasks()
            width = self.winfo_width()
            height = self.winfo_height()
            owner = getattr(self, "_owner", None)
            if owner is not None:
                owner.update_idletasks()
                ow, oh = owner.winfo_width(), owner.winfo_height()
                ox, oy = owner.winfo_rootx(), owner.winfo_rooty()
                x = ox + (ow - width)//2
                y = oy + (oh - height)//2
            else:
                x = (self.winfo_screenwidth() - width)//2
                y = (self.winfo_screenheight() - height)//2
            self.geometry(f"{int(width)}x{int(height)}+{int(x)}+{int(y)}")
        except Exception:
            pass

    def setup_ui(self):
        ctk.CTkLabel(
            self,
            text="Selecione a forma de pagamento:",
            font=ModernUI.FONT_BOLD,
            text_color=ModernUI.DARK_TEXT,
        ).pack(pady=(20, 15))

        buttons_frame = ctk.CTkFrame(self, fg_color="white")
        buttons_frame.pack(pady=10, padx=20, fill="x", expand=True)

        row1 = ctk.CTkFrame(buttons_frame, fg_color="white")
        row1.pack(fill="x", expand=True, pady=5)
        row2 = ctk.CTkFrame(buttons_frame, fg_color="white")
        row2.pack(fill="x", expand=True, pady=5)

        btn_kwargs = {
            "fg_color": ModernUI.PRIMARY,
            "hover_color": ModernUI.SECONDARY,
            "text_color": "white",
            "font": ModernUI.FONT_BOLD,
            "width": 140,
        }

        ctk.CTkButton(
            row1,
            text="Dinheiro",
            command=lambda: self.select_method("Dinheiro"),
            **btn_kwargs,
        ).pack(side="left", expand=True, padx=5)
        ctk.CTkButton(
            row1,
            text="Pix",
            command=lambda: self.select_method("Pix"),
            **btn_kwargs,
        ).pack(side="right", expand=True, padx=5)
        ctk.CTkButton(
            row2,
            text="Cartão de Débito",
            command=lambda: self.select_method("Cartão de Débito"),
            **btn_kwargs,
        ).pack(side="left", expand=True, padx=5)
        ctk.CTkButton(
            row2,
            text="Cartão de Crédito",
            command=lambda: self.select_method("Cartão de Crédito"),
            **btn_kwargs,
        ).pack(side="right", expand=True, padx=5)

    def select_method(self, method: str):
        self.selected_method = method
        self.destroy()


class DebtsDialog(ctk.CTkToplevel):
    def __init__(self, parent, api_client: ApiClient, customer_id: str, customer_name: str, pdv_main=None, refresh_callback=None):
        # Garante que o dono seja a janela principal (toplevel), não apenas o frame
        owner = None
        if parent is not None:
            try:
                owner = parent.winfo_toplevel()
            except Exception:
                owner = parent

        super().__init__(owner)
        self._owner = owner

        self.api_client, self.customer_id, self.customer_name, self.pdv_main, self.refresh_callback = api_client, customer_id, customer_name, pdv_main, refresh_callback
        self.title(f"Extrato de Dívidas - {self.customer_name}")

        # Cria como oculto para evitar flicker e ajustar geometria/centralização
        try:
            self.withdraw()
        except Exception:
            pass

        try:
            self.configure(fg_color="white")
        except Exception:
            pass

        # Tamanho padrão do modal (maior, para ocupar melhor a tela)
        win_w, win_h = 1024, 640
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

        # Constrói UI
        self.setup_ui()
        self.run_in_thread(self.load_and_display_debts)

        # Ajusta o tamanho/posição final com base no conteúdo (apenas fora do Windows para evitar saltos de DPI)
        if not IS_WINDOWS:
            try:
                self.update_idletasks()
                req_w = max(self.winfo_reqwidth(), win_w)
                req_h = max(self.winfo_reqheight(), win_h)
                sw = self.winfo_screenwidth(); sh = self.winfo_screenheight()
                max_w, max_h = int(sw * 0.85), int(sh * 0.85)
                w = min(req_w, max_w)
                h = min(req_h, max_h)

                if owner is not None:
                    owner.update_idletasks()
                    ow = max(owner.winfo_width(), w)
                    oh = max(owner.winfo_height(), h)
                    ox = owner.winfo_rootx()
                    oy = owner.winfo_rooty()
                    x = ox + (ow - w)//2
                    y = oy + (oh - h)//2
                else:
                    x = (sw - w)//2
                    y = (sh - h)//2

                self.geometry(f"{int(w)}x{int(h)}+{int(x)}+{int(y)}")
            except Exception:
                pass

        # Configura modalidade e foco (segue padrão dos modais de clientes)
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

    def run_in_thread(self, func, *args):
        threading.Thread(target=func, args=args, daemon=True).start()

    def setup_ui(self):
        header_frame = ctk.CTkFrame(self, fg_color=ModernUI.PRIMARY, height=60); header_frame.pack(fill="x"); header_frame.pack_propagate(False)
        ctk.CTkLabel(header_frame, text="Dívidas do Cliente", font=ModernUI.FONT_SUBTITLE, text_color="white").pack(side="left", padx=15, pady=15)

        info_frame = ctk.CTkFrame(self, fg_color="white", height=60); info_frame.pack(fill="x"); info_frame.pack_propagate(False)
        self.customer_name_label = ctk.CTkLabel(info_frame, text=f"Cliente: {self.customer_name}", font=ModernUI.FONT_BOLD, text_color=ModernUI.DARK_TEXT); self.customer_name_label.pack(side="left", padx=15, pady=(15, 0))
        self.total_label = ctk.CTkLabel(info_frame, text="Saldo Devedor: R$ 0,00", font=ModernUI.FONT_BOLD, text_color=ModernUI.ACCENT); self.total_label.pack(side="right", padx=15, pady=(15, 0))

        # Abas para Dívidas e Pagamentos
        notebook = ttk.Notebook(self); notebook.pack(fill="both", expand=True)
        self._notebook = notebook

        debts_tab = ctk.CTkFrame(notebook, fg_color="white"); notebook.add(debts_tab, text="Dívidas")
        payments_tab = ctk.CTkFrame(notebook, fg_color="white"); notebook.add(payments_tab, text="Pagamentos")

        # Aba Dívidas
        debts_tree_frame = ctk.CTkFrame(debts_tab, fg_color="white"); debts_tree_frame.pack(fill="both", expand=True, padx=15, pady=15)
        debts_scrollbar = ttk.Scrollbar(debts_tree_frame); debts_scrollbar.pack(side="right", fill="y")
        self.debts_tree = ttk.Treeview(debts_tree_frame, columns=("id", "saleId", "date", "total"), show="headings", yscrollcommand=debts_scrollbar.set)
        self.debts_tree.heading("id", text="ID"); self.debts_tree.heading("saleId", text="Venda Nº"); self.debts_tree.heading("date", text="Data"); self.debts_tree.heading("total", text="Total")
        self.debts_tree.column("id", width=0, stretch=False); self.debts_tree.column("saleId", width=100); self.debts_tree.column("date", width=150); self.debts_tree.column("total", width=120, anchor="center")
        self.debts_tree.pack(side="left", fill="both", expand=True); debts_scrollbar.config(command=self.debts_tree.yview)
        self.debts_tree.bind("<Double-1>", self.show_sale_details)

        # Aba Pagamentos
        payments_tree_frame = ctk.CTkFrame(payments_tab, fg_color="white"); payments_tree_frame.pack(fill="both", expand=True, padx=15, pady=15)
        payments_scrollbar = ttk.Scrollbar(payments_tree_frame); payments_scrollbar.pack(side="right", fill="y")
        self.payments_tree = ttk.Treeview(payments_tree_frame, columns=("id", "date", "amount", "method"), show="headings", yscrollcommand=payments_scrollbar.set)
        self.payments_tree.heading("id", text="ID"); self.payments_tree.heading("date", text="Data"); self.payments_tree.heading("amount", text="Valor"); self.payments_tree.heading("method", text="Forma")
        self.payments_tree.column("id", width=0, stretch=False); self.payments_tree.column("date", width=170); self.payments_tree.column("amount", width=120, anchor="center"); self.payments_tree.column("method", width=150)
        self.payments_tree.pack(side="left", fill="both", expand=True); payments_scrollbar.config(command=self.payments_tree.yview)

        debt_action_frame = ctk.CTkFrame(self, fg_color="white", height=70); debt_action_frame.pack(fill="x"); debt_action_frame.pack_propagate(False)
        ctk.CTkButton(
            debt_action_frame,
            text="Registrar Pagamento",
            command=self.pay_debts,
            fg_color=ModernUI.SUCCESS,
            hover_color="#0f766e",
            text_color="white",
            font=ModernUI.FONT_BOLD,
        ).pack(side="left", padx=15, pady=15)
        ctk.CTkButton(
            debt_action_frame,
            text="Reimprimir",
            command=self.reprint_debt_receipt,
            fg_color=ModernUI.ACCENT,
            hover_color=ModernUI.PRIMARY,
            text_color="white",
            font=ModernUI.FONT_BOLD,
        ).pack(side="left", padx=5, pady=15)
        ctk.CTkButton(
            debt_action_frame,
            text="Exportar PDF",
            command=self.export_debts_pdf,
            fg_color=ModernUI.PRIMARY,
            hover_color=ModernUI.SECONDARY,
            text_color="white",
            font=ModernUI.FONT_BOLD,
        ).pack(side="left", padx=5, pady=15)
        ctk.CTkButton(
            debt_action_frame,
            text="Fechar",
            command=self.destroy,
            fg_color=ModernUI.GRAY,
            hover_color="#6b7280",
            text_color="white",
            font=ModernUI.FONT_BOLD,
        ).pack(side="right", padx=15, pady=15)

    def show_sale_details(self, event=None):
        selected_items = self.debts_tree.selection()
        if not selected_items:
            return

        item_values = self.debts_tree.item(selected_items[0])['values']
        sale_number = item_values[1]

        if not sale_number or sale_number == "N/A":
            messagebox.showwarning("Aviso", "Esta dívida não possui um número de venda associado.", parent=self)
            return

        try:
            sale_data = self.api_client.get_sale_by_number(sale_number)
            if not sale_data:
                messagebox.showerror("Erro", f"Não foi possível encontrar os detalhes da venda Nº {sale_number}.", parent=self)
                return

            SaleDetailsDialog(self, sale_data, pdv_main=self.pdv_main)

        except Exception as e:
            messagebox.showerror("Erro de Comunicação", f"Falha ao buscar detalhes da venda: {e}", parent=self)


    def load_and_display_debts(self):
        debts = self.api_client.get_debts_by_customer(self.customer_id)
        payments = []
        try:
            payments = self.api_client.get_payments_by_customer(self.customer_id)
        except Exception:
            payments = []
        total_debt_response = self.api_client.get_total_debt(self.customer_id)
        self.after(0, self._update_ui_with_debts, debts, total_debt_response, payments)

    def _update_ui_with_debts(self, debts, total_debt_response, payments=None):
        # Limpa listas
        for item in self.debts_tree.get_children():
            self.debts_tree.delete(item)
        if hasattr(self, 'payments_tree'):
            for item in self.payments_tree.get_children():
                self.payments_tree.delete(item)

        # Função local para parse de data robusto
        def parse_dt(s):
            if s is None or s == "" or s == "N/A":
                return datetime.min
            # Número (timestamp em segundos ou milissegundos)
            try:
                if isinstance(s, (int, float)) or (isinstance(s, str) and s.strip().isdigit()):
                    val = float(s)
                    if val > 1e12:  # provável ms
                        val = val / 1000.0
                    return datetime.fromtimestamp(val)
            except Exception:
                pass
            # datetime já
            if isinstance(s, datetime):
                return s
            s = str(s).strip()
            # ISO (com Z, offset e/ou 'T')
            try:
                s2 = s.replace('Z', '+00:00')
                dt = datetime.fromisoformat(s2.replace('T', ' '))
                # Normaliza para ingênuo (naive) para comparação estável
                try:
                    return datetime.fromtimestamp(dt.timestamp())
                except Exception:
                    return dt
            except Exception:
                pass
            # Tentativas com padrões comuns
            patterns = [
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%Y-%m-%d",
                "%d/%m/%Y %H:%M:%S",
                "%d/%m/%Y %H:%M",
                "%d/%m/%Y",
            ]
            for fmt in patterns:
                try:
                    return datetime.strptime(s.split('.')[0], fmt)
                except Exception:
                    continue
            return datetime.min

        # Extrai a melhor data disponível do registro
        def extract_debt_date(d):
            if not isinstance(d, dict):
                return None
            for key in ("date", "createdAt", "created_at", "created", "timestamp", "saleDate", "sale_date", "issuedAt", "issued_at"):
                if key in d and d.get(key):
                    return d.get(key)
            return d.get("date")

        # Ordena dívidas por data (mais recentes primeiro)
        if debts:
            try:
                debts_sorted = sorted(debts, key=lambda d: parse_dt(extract_debt_date(d)), reverse=True)
            except Exception:
                debts_sorted = debts
            for debt in debts_sorted:
                raw_date_val = extract_debt_date(debt)
                local_date_str = self.pdv_main._convert_to_local_time(raw_date_val) if self.pdv_main else (raw_date_val or "N/A")
                self.debts_tree.insert("", "end", values=(
                    debt.get("id", ""),
                    debt.get("saleId", "N/A"),
                    local_date_str,
                    f"R$ {float(debt.get('total', 0.0)):.2f}"
                ))
            # Força ordenação visual por data na árvore (caso backend traga formatos variados)
            try:
                def sort_tree_by_date(tree, date_index=2, descending=True):
                    rows = [(iid, tree.item(iid, 'values')) for iid in tree.get_children("")]
                    rows.sort(key=lambda r: parse_dt(r[1][date_index] if len(r[1]) > date_index else None), reverse=descending)
                    for idx, (iid, _) in enumerate(rows):
                        tree.move(iid, "", idx)
                sort_tree_by_date(self.debts_tree, date_index=2, descending=True)
            except Exception:
                pass

        # Preenche pagamentos (ordenados por data, mais recentes primeiro)
        if payments and hasattr(self, 'payments_tree'):
            def extract_payment_date(p):
                if not isinstance(p, dict):
                    return None
                for key in ("date", "paidAt", "paid_at", "createdAt", "created_at", "timestamp"):
                    if key in p and p.get(key):
                        return p.get(key)
                return p.get("date")
            try:
                payments_sorted = sorted(payments, key=lambda p: parse_dt(extract_payment_date(p)), reverse=True)
            except Exception:
                payments_sorted = payments
            for p in payments_sorted:
                raw_p_date = extract_payment_date(p)
                local_date_str = self.pdv_main._convert_to_local_time(raw_p_date) if self.pdv_main else (raw_p_date or "N/A")
                amount = float(p.get("amount", 0.0))
                method = p.get("method", "")
                pid = p.get("id", "")
                self.payments_tree.insert("", "end", values=(pid, local_date_str, f"R$ {amount:.2f}", method))
            # Ordena visualmente a aba de pagamentos por data também
            try:
                def sort_tree_by_date(tree, date_index=1, descending=True):
                    rows = [(iid, tree.item(iid, 'values')) for iid in tree.get_children("")]
                    rows.sort(key=lambda r: parse_dt(r[1][date_index] if len(r[1]) > date_index else None), reverse=descending)
                    for idx, (iid, _) in enumerate(rows):
                        tree.move(iid, "", idx)
                sort_tree_by_date(self.payments_tree, date_index=1, descending=True)
            except Exception:
                pass

        # Atualiza saldo
        total_debt = total_debt_response.get("total_debt", 0.0) if total_debt_response else 0.0
        self.total_label.configure(text=f"Saldo Devedor: R$ {total_debt:.2f}")

    # --- MÉTODO MODIFICADO: pay_debts ---
    def pay_debts(self):
        total_debt_response = self.api_client.get_total_debt(self.customer_id)
        total_debt = total_debt_response.get("total_debt", 0.0) if total_debt_response else 0.0

        if total_debt <= 0:
            messagebox.showinfo("Informação", "Não há saldo devedor para este cliente.", parent=self)
            return

        payment_amount = simpledialog.askfloat("Registrar Pagamento", f"Saldo devedor: R$ {total_debt:.2f}\n\nDigite o valor do pagamento:", parent=self, minvalue=0.01, maxvalue=total_debt)
        if not payment_amount or payment_amount <= 0:
            return

        # Abre o novo diálogo para escolher a forma de pagamento
        method_dialog = PaymentMethodDialog(self)
        self.wait_window(method_dialog)  # Pausa a execução aqui até o diálogo ser fechado
        payment_method = method_dialog.selected_method

        # Se o usuário fechar o diálogo sem escolher um método, cancela a operação
        if not payment_method:
            return

        payment_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if self.api_client.pay_customer_total(self.customer_id, payment_amount, payment_date, payment_method):
            messagebox.showinfo("Sucesso", "Pagamento registrado com sucesso!", parent=self)
            self.run_in_thread(self.load_and_display_debts)
            if self.refresh_callback: self.refresh_callback()
        else:
            messagebox.showerror("Erro", "Falha ao registrar o pagamento.", parent=self)

    def reprint_debt_receipt(self):
        selected_items = self.debts_tree.selection()
        if not selected_items: messagebox.showwarning("Aviso", "Selecione uma dívida para reimprimir.", parent=self); return
        if not self.pdv_main: messagebox.showerror("Erro de Configuração", "A funcionalidade de impressão não está disponível.", parent=self); return

        sale_number = self.debts_tree.item(selected_items[0])["values"][1]
        if not sale_number or sale_number == "N/A": messagebox.showerror("Erro", "Esta dívida não possui um número de venda associado para reimpressão.", parent=self); return

        sale = self.api_client.get_sale_by_number(sale_number)
        if not sale: messagebox.showerror("Erro", f"Não foi possível encontrar os detalhes da venda Nº {sale_number} para reimpressão.", parent=self); return

        signature_temp_path = None
        try:
            signature_url = sale.get("signatureUrl")
            if signature_url:
                response = requests.get(signature_url, stream=True); response.raise_for_status()
                signature_temp_path = os.path.join(os.getcwd(), f"temp_sig_{sale_number}.png")
                with open(signature_temp_path, "wb") as f: f.write(response.content)

            establishment_data = self.api_client.get_establishment_info()
            if not establishment_data: establishment_data = {"tradeName": "Estabelecimento", "cnpj": "", "address": "", "phone": ""}

            self.pdv_main.print_receipt(sale, establishment_data, signature_path=signature_temp_path)
        except requests.exceptions.RequestException as e: messagebox.showerror("Erro de Download", f"Não foi possível baixar a assinatura para reimpressão.\n\nDetalhes: {e}", parent=self)
        except Exception as e: messagebox.showerror("Erro", f"Falha ao preparar a reimpressão da venda: {e}", parent=self)
        finally:
            if signature_temp_path and os.path.exists(signature_temp_path):
                try: os.remove(signature_temp_path)
                except Exception: pass

    def export_debts_pdf(self):
        if not self.debts_tree.get_children():
            messagebox.showwarning("Aviso", "Não há dívidas na lista para exportar.", parent=self)
            return

        default_filename = f"extrato_dividas_{self.customer_name.replace(' ', '_')}.pdf"
        filepath = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("Arquivos PDF", "*.pdf"), ("Todos os arquivos", "*.*")],
            initialfile=default_filename,
            title="Salvar Extrato de Dívidas em PDF"
        )

        if not filepath:
            return

        try:
            doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
            styles = getSampleStyleSheet()
            story = []

            story.append(Paragraph("Extrato de Dívidas Pendentes", styles['h1']))
            story.append(Spacer(1, 0.2 * inch))
            story.append(Paragraph(f"<b>Cliente:</b> {self.customer_name}", styles['Normal']))
            story.append(Paragraph(f"<b>Data de Emissão:</b> {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", styles['Normal']))
            story.append(Spacer(1, 0.3 * inch))

            table_data = [
                [Paragraph('<b>Venda Nº</b>', styles['Normal']),
                 Paragraph('<b>Data</b>', styles['Normal']),
                 Paragraph('<b>Valor (R$)</b>', styles['Normal'])]
            ]
            total_debt = 0.0

            for item_id in self.debts_tree.get_children():
                values = self.debts_tree.item(item_id, 'values')
                sale_num, date_str = values[1], values[2]
                value_str = values[3].replace("R$", "").strip().replace(",", ".")

                table_data.append([sale_num, date_str, f"{float(value_str):,.2f}".replace(",", "v").replace(".", ",").replace("v", ".")])
                total_debt += float(value_str)

            table = Table(table_data, colWidths=[doc.width/3.0]*3)
            style = TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#4F81BD")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor("#DCE6F1")),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ALIGN', (2, 1), (2, -1), 'RIGHT'),
                ('LEFTPADDING', (2,1), (2,-1), 10),
                ('RIGHTPADDING', (2,1), (2,-1), 10),
            ])
            table.setStyle(style)
            story.append(table)
            story.append(Spacer(1, 0.2 * inch))

            total_text = f"<b>Saldo Devedor Total: R$ {total_debt:,.2f}</b>".replace(",", "v").replace(".", ",").replace("v", ".")
            story.append(Paragraph(total_text, styles['h3']))

            doc.build(story)

            messagebox.showinfo("Sucesso", f"O extrato em PDF foi salvo com sucesso em:\n{filepath}", parent=self)

        except Exception as e:
            messagebox.showerror("Erro", f"Ocorreu um erro ao gerar o PDF:\n{e}", parent=self)

class FiadoManagementPanel(ctk.CTkFrame):
    def __init__(self, parent, api_client: ApiClient, pdv_main=None):
        super().__init__(parent, fg_color="#f9fafb")
        self.api_client, self.pdv_main = api_client, pdv_main
        self.all_customers, self.customers_with_debt = [], []

        # Treeview sempre clara dentro deste painel
        style = ttk.Style(self)
        style.configure(
            "FiadoPanel.Treeview",
            background="white",
            fieldbackground="white",
            foreground=ModernUI.DARK_TEXT,
            rowheight=24,
            borderwidth=0,
            relief="flat",
        )
        style.map(
            "FiadoPanel.Treeview",
            background=[("selected", "#2563eb")],
            foreground=[("selected", "white")],
        )
        style.configure(
            "FiadoPanel.Treeview.Heading",
            background="#e5e7eb",
            foreground=ModernUI.DARK_TEXT,
            font=("Segoe UI", 10, "bold"),
        )
        self.setup_ui()
        self.run_in_thread(self.load_customers_fast)

    def run_in_thread(self, func, *args):
        threading.Thread(target=func, args=args, daemon=True).start()

    def setup_ui(self):
        header_frame = ctk.CTkFrame(self, fg_color=ModernUI.PRIMARY, height=80); header_frame.pack(fill="x"); header_frame.pack_propagate(False)
        ctk.CTkLabel(header_frame, text="Gerenciamento de Fiado", font=ModernUI.FONT_TITLE, text_color="white").pack(side="left", padx=20, pady=20)

        summary_frame = ctk.CTkFrame(self, fg_color="white", height=100); summary_frame.pack(fill="x", padx=20, pady=10); summary_frame.pack_propagate(False)
        cards_frame = ctk.CTkFrame(summary_frame, fg_color="white"); cards_frame.pack(fill="x", pady=10)
        self.total_customers_card = self.create_summary_card(cards_frame, "Clientes com Dívidas", "0", ModernUI.PRIMARY); self.total_customers_card.pack(side="left", padx=(0, 20))
        self.total_debts_card = self.create_summary_card(cards_frame, "Total em Dívidas", "R$ 0,00", ModernUI.WARNING); self.total_debts_card.pack(side="left")

        search_frame = ctk.CTkFrame(self, fg_color="white", height=60); search_frame.pack(fill="x", padx=20, pady=10); search_frame.pack_propagate(False)
        ctk.CTkLabel(search_frame, text="Buscar Cliente:", font=ModernUI.FONT_MAIN, text_color=ModernUI.DARK_TEXT).pack(side="left", pady=15)
        self.search_entry = ctk.CTkEntry(search_frame, font=ModernUI.FONT_MAIN, width=260); self.search_entry.pack(side="left", padx=10, pady=15); self.search_entry.bind('<KeyRelease>', self.filter_customers)
        ctk.CTkButton(
            search_frame,
            text="Atualizar",
            command=lambda: self.run_in_thread(self.load_customers_fast),
            fg_color=ModernUI.PRIMARY,
            hover_color=ModernUI.SECONDARY,
            text_color="white",
            font=ModernUI.FONT_BOLD,
        ).pack(side="right", padx=10, pady=15)

        tree_frame = ctk.CTkFrame(self, fg_color="white"); tree_frame.pack(fill="both", expand=True, padx=20, pady=10)
        scrollbar = ttk.Scrollbar(tree_frame); scrollbar.pack(side="right", fill="y")
        self.customers_tree = ttk.Treeview(tree_frame, columns=("id", "name", "phone", "total_debt"), show="headings", yscrollcommand=scrollbar.set, style="FiadoPanel.Treeview")
        self.customers_tree.heading("id", text="ID"); self.customers_tree.heading("name", text="Nome"); self.customers_tree.heading("phone", text="Telefone"); self.customers_tree.heading("total_debt", text="Total da Dívida")
        self.customers_tree.column("id", width=0, stretch=False); self.customers_tree.column("name", width=250); self.customers_tree.column("phone", width=180); self.customers_tree.column("total_debt", width=180, anchor="center")
        self.customers_tree.pack(side="left", fill="both", expand=True); scrollbar.config(command=self.customers_tree.yview); self.customers_tree.bind("<Double-1>", self.open_debts_dialog)

        action_frame = ctk.CTkFrame(self, fg_color="white", height=70); action_frame.pack(fill="x", padx=20, pady=10); action_frame.pack_propagate(False)
        ctk.CTkButton(
            action_frame,
            text="Ver Dívidas",
            command=self.open_debts_dialog,
            fg_color=ModernUI.PRIMARY,
            hover_color=ModernUI.SECONDARY,
            text_color="white",
            font=ModernUI.FONT_BOLD,
        ).pack(side="left", pady=15)
        ctk.CTkButton(
            action_frame,
            text="Relatório Geral",
            command=self.generate_general_report,
            fg_color=ModernUI.ACCENT,
            hover_color=ModernUI.PRIMARY,
            text_color="white",
            font=ModernUI.FONT_BOLD,
        ).pack(side="left", padx=10, pady=15)

    def create_summary_card(self, parent, title, value, color):
        card = ctk.CTkFrame(parent, fg_color=color, width=220, height=80); card.pack_propagate(False)
        ctk.CTkLabel(card, text=title, font=ModernUI.FONT_MAIN, text_color="white").pack(pady=(10, 5))
        value_label = ctk.CTkLabel(card, text=value, font=ModernUI.FONT_BOLD, text_color="white"); value_label.pack(); card.value_label = value_label
        return card

    def load_customers_fast(self):
        try:
            self.total_customers_card.value_label.configure(text="Carregando..."); self.total_debts_card.value_label.configure(text="Carregando...")
            customers_with_debts_raw = self.api_client.get_customers_with_total_debt()
            customers_with_debts = sorted(customers_with_debts_raw, key=lambda c: c['name'].lower())

            self.customers_with_debt, self.all_customers = customers_with_debts, customers_with_debts
            total_debt_amount = sum(c["total_debt"] for c in customers_with_debts)
            self.after(0, lambda: self.refresh_tree_in_batches(customers_with_debts))
            self.after(0, lambda: self.total_customers_card.value_label.configure(text=str(len(customers_with_debts))))
            self.after(0, lambda: self.total_debts_card.value_label.configure(text=f"R$ {total_debt_amount:.2f}"))
        except Exception as e: self.after(0, lambda err=e: messagebox.showerror("Erro", f"Erro ao carregar devedores: {err}"))

    def refresh_tree_in_batches(self, customers, batch_size=50):
        self.customers_tree.delete(*self.customers_tree.get_children())
        def insert_batch(start=0):
            end = start + batch_size
            for customer in customers[start:end]: self.customers_tree.insert("", "end", values=(customer["id"], customer["name"], customer.get("phone", ""), f"R$ {customer.get('total_debt', 0.0):.2f}"))
            if end < len(customers): self.after(50, lambda: insert_batch(end))
        if customers: insert_batch()

    def filter_customers(self, event=None):
        search_text = self.search_entry.get().lower()
        source_list = self.customers_with_debt
        if not search_text: self.refresh_tree_in_batches(source_list); return
        filtered = [c for c in source_list if search_text in c["name"].lower()]
        self.refresh_tree_in_batches(filtered)

    def open_debts_dialog(self, event=None):
        selected_item = self.customers_tree.selection()
        if not selected_item: messagebox.showwarning("Aviso", "Selecione um cliente para ver as dívidas."); return
        values = self.customers_tree.item(selected_item[0], "values"); customer_id, customer_name = values[0], values[1]
        DebtsDialog(self, self.api_client, customer_id, customer_name, pdv_main=self.pdv_main, refresh_callback=lambda: self.run_in_thread(self.load_customers_fast))

    def generate_general_report(self):
        messagebox.showinfo("Informação", "Funcionalidade de relatório geral em desenvolvimento.")
