import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import customtkinter as ctk
from datetime import datetime
from typing import Dict, List, Optional, Callable
import logging
import os
import threading
import time
from PIL import Image, ImageGrab, ImageWin
from copy import deepcopy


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

    def _unset_topmost():
        try:
            window.attributes("-topmost", False)
        except Exception:
            pass

    try:
        window.attributes("-topmost", True)
        window.after(150, _unset_topmost)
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


# Set up basic logging
logging.basicConfig(level=logging.DEBUG, format="%(asctime)s - %(levelname)s - %(message)s")

class SplitByItemDialog(simpledialog.Dialog):
    """Uma janela para selecionar itens específicos e quantidades para pagamento parcial."""
    def __init__(self, parent, order_items):
        self.order_items = deepcopy(order_items)
        self.items_to_pay = []
        self.result_data = None
        super().__init__(parent, "Dividir Itens da Conta")

    def body(self, master):
        try:
            master.configure(bg="#F3F4F6")
        except Exception:
            pass
        self.resizable(False, False)

        main_frame = ctk.CTkFrame(master, fg_color="#F3F4F6")
        main_frame.pack(fill="both", expand=True)
        try:
            main_frame.grid_columnconfigure(1, weight=1)
            main_frame.grid_columnconfigure(2, weight=4)
            main_frame.grid_columnconfigure(3, weight=1)
            main_frame.grid_columnconfigure(4, weight=4)
        except Exception:
            pass

        # --- Frame da Esquerda (Itens na Mesa) ---
        left_frame = ctk.CTkFrame(main_frame, fg_color="#FFFFFF")
        left_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=5)
        ctk.CTkLabel(left_frame, text="Itens na Mesa", font=("Arial", 12, "bold"), text_color="#111111").pack(pady=5)
        self.table_tree = self._create_tree(left_frame, ("Produto", "Qtd", "Subtotal"))
        self.table_tree.bind("<Double-1>", lambda e: self._move_item())

        # --- Botões de Transferência ---
        buttons_frame = ctk.CTkFrame(main_frame, fg_color="#F3F4F6")
        buttons_frame.grid(row=1, column=2, sticky="ns", padx=10)
        ctk.CTkButton(buttons_frame, text=">", font=("Arial", 12, "bold"), command=self._move_item, width=44, height=36).pack(pady=5)
        ctk.CTkButton(buttons_frame, text="<", font=("Arial", 12, "bold"), command=self._return_item, width=44, height=36).pack(pady=5)

        # --- Frame da Direita (Itens para Pagar) ---
        right_frame = ctk.CTkFrame(main_frame, fg_color="#FFFFFF")
        right_frame.grid(row=1, column=3, columnspan=2, sticky="nsew", padx=5)
        ctk.CTkLabel(right_frame, text="Itens para Pagar", font=("Arial", 12, "bold"), text_color="#111111").pack(pady=5)
        self.pay_tree = self._create_tree(right_frame, ("Produto", "Qtd", "Subtotal"))
        self.pay_tree.bind("<Double-1>", lambda e: self._return_item())

        # --- Totais ---
        self.total_label = ctk.CTkLabel(main_frame, text="Total a Pagar: R$ 0.00", font=("Arial", 14, "bold"), text_color="#10B981")
        self.total_label.grid(row=2, column=3, columnspan=2, sticky="e", pady=10)

        self._populate_trees()
        return self.table_tree

    def _create_tree(self, parent, columns):
        tree_frame = ctk.CTkFrame(parent, fg_color="#FFFFFF")
        tree_frame.pack(fill="both", expand=True, padx=5, pady=5)
        tree = ttk.Treeview(tree_frame, columns=columns, show="headings")
        for col in columns:
            tree.heading(col, text=col)
        tree.column(columns[0], width=200)
        tree.column(columns[1], width=50, anchor="center")
        tree.column(columns[2], width=80, anchor="e")

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return tree

    def _move_item(self, event=None):
        selected_iid = self.table_tree.selection()
        if not selected_iid: return

        item_id_in_order_tag = self.table_tree.item(selected_iid[0], "tags")[0]
        item_in_table = next((item for item in self.order_items if (item.get("id_in_order") or item.get("productId")) == item_id_in_order_tag), None)

        if not item_in_table: return

        qty_to_move = self._ask_quantity(item_in_table['quantity'])
        if not qty_to_move: return

        self._transfer_item(item_in_table, qty_to_move, self.order_items, self.items_to_pay)
        self._populate_trees()

    def _return_item(self, event=None):
        selected_iid = self.pay_tree.selection()
        if not selected_iid: return

        item_id_in_order_tag = self.pay_tree.item(selected_iid[0], "tags")[0]
        item_to_return = next((item for item in self.items_to_pay if (item.get("id_in_order") or item.get("productId")) == item_id_in_order_tag), None)

        if not item_to_return: return

        # Retorna a quantidade total
        self._transfer_item(item_to_return, item_to_return['quantity'], self.items_to_pay, self.order_items)
        self._populate_trees()

    def _ask_quantity(self, max_qty):
        if max_qty == 1: return 1
        qty = simpledialog.askinteger("Quantidade", f"Quantas unidades deseja pagar?",
                                      parent=self, minvalue=1, maxvalue=max_qty)
        return qty

    def _transfer_item(self, item_to_move, quantity, source_list, dest_list):
        item_key_to_move = item_to_move.get("id_in_order") or item_to_move.get("productId")

        # Remove a quantidade da origem
        source_item = next((i for i in source_list if (i.get("id_in_order") or i.get("productId")) == item_key_to_move), None)
        if source_item:
            source_item['quantity'] -= quantity
            if source_item['quantity'] <= 0:
                source_list.remove(source_item)

        # Adiciona ou atualiza no destino
        dest_item = next((i for i in dest_list if (i.get("id_in_order") or i.get("productId")) == item_key_to_move), None)
        if dest_item:
            dest_item['quantity'] += quantity
        else:
            new_item = deepcopy(item_to_move)
            new_item['quantity'] = quantity
            dest_list.append(new_item)

    def _populate_trees(self):
        for tree in [self.table_tree, self.pay_tree]:
            tree.delete(*tree.get_children())

        for item in self.order_items:
            subtotal = item['price'] * item['quantity']
            item_tag = item.get("id_in_order") or item.get("productId") # Compatibilidade
            self.table_tree.insert("", "end", values=(item['name'], item['quantity'], f"R$ {subtotal:.2f}"), tags=(item_tag,))

        total_to_pay = 0
        for item in self.items_to_pay:
            subtotal = item['price'] * item['quantity']
            total_to_pay += subtotal
            item_tag = item.get("id_in_order") or item.get("productId") # Compatibilidade
            self.pay_tree.insert("", "end", values=(item['name'], item['quantity'], f"R$ {subtotal:.2f}"), tags=(item_tag,))

        try:
            self.total_label.configure(text=f"Total a Pagar: R$ {total_to_pay:.2f}")
        except Exception:
            self.total_label.config(text=f"Total a Pagar: R$ {total_to_pay:.2f}")

    def buttonbox(self):
        box = ctk.CTkFrame(self)
        ctk.CTkButton(box, text="Cancelar", width=140, command=self.cancel, fg_color="#6B7280", text_color="white").pack(side="left", padx=5, pady=5)
        ctk.CTkButton(box, text="Pagar Itens Selecionados", width=220, command=self.ok, fg_color="#10B981", text_color="white").pack(side="left", padx=5, pady=5)
        self.bind("<Return>", lambda event: self.ok())
        box.pack()

    def validate(self):
        if not self.items_to_pay:
            messagebox.showwarning("Nenhum item selecionado", "Por favor, selecione os itens que deseja pagar.", parent=self)
            return 0
        return 1

    def apply(self):
        self.result_data = {
            "items_to_pay": self.items_to_pay,
            "remaining_order": self.order_items
        }
# --- CÓDIGO COPIADO DE PDV.PY: SplitPaymentDialog ---
# Foi copiado para evitar problemas de importação circular.
class SplitPaymentDialog(simpledialog.Dialog):
    """
    Um modal de pagamento que permite múltiplos métodos de pagamento,
    com um atalho F10 "inteligente" para finalização.
    """
    def __init__(self, parent, total_amount):
        self.total_amount = total_amount
        self.paid_amount = 0.0
        self.payments = []

        # --- Paleta de Cores e Fontes baseada na imagem ---
        self.COLORS = {
            "bg": "#ffffff",
            "header_bg": "#0d3b66", # Azul escuro
            "header_fg": "#ffffff",
            "button_bg": "#1e619e", # Azul dos botões
            "button_fg": "#ffffff",
            "finalize_bg": "#f9842c", # Laranja
            "finalize_fg": "#ffffff",
            "cancel_fg": "#f9842c", # Laranja para texto
            "text_primary": "#000000",
            "border": "#cccccc"
        }
        self.FONTS = {
            "header": ("Arial", 14, "bold"),
            "total_label": ("Arial", 12),
            "total_value": ("Arial", 14, "bold"),
            "entry": ("Arial", 20),
            "button": ("Arial", 10, "bold"),
            "label": ("Arial", 10),
        }

        super().__init__(parent, "Pagamento")

    def body(self, master):
        self.resizable(False, False)
        try:
            master.configure(bg=self.COLORS["bg"])
        except Exception:
            pass

        # --- Header ---
        header_frame = ctk.CTkFrame(master, fg_color=self.COLORS["header_bg"])
        header_frame.pack(fill="x")
        ctk.CTkLabel(header_frame, text="PAGAMENTO", text_color=self.COLORS["header_fg"], font=self.FONTS["header"]).pack(pady=10)

        # Container principal para o conteúdo
        content_frame = ctk.CTkFrame(master, fg_color=self.COLORS["bg"])
        content_frame.pack(fill="both", expand=True, padx=20, pady=15)

        # --- Seção de Totais ---
        totals_frame = ctk.CTkFrame(content_frame, fg_color=self.COLORS["bg"])
        totals_frame.pack(fill="x", pady=(5, 15))
        try:
            totals_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)
        except Exception:
            pass

        ctk.CTkLabel(totals_frame, text="TOTAL:", font=self.FONTS["total_label"], text_color="#111").grid(row=0, column=0, sticky="e")
        self.total_value_label = ctk.CTkLabel(totals_frame, text=self._format_currency(self.total_amount), font=self.FONTS["total_value"], text_color="#111")
        self.total_value_label.grid(row=0, column=1, sticky="w")

        ctk.CTkLabel(totals_frame, text="RESTANTE:", font=self.FONTS["total_label"], text_color="#111").grid(row=0, column=2, sticky="e")
        self.remaining_value_label = ctk.CTkLabel(totals_frame, text=self._format_currency(self.total_amount), font=self.FONTS["total_value"], text_color="#c00")
        self.remaining_value_label.grid(row=0, column=3, sticky="w")

        # --- Campo de Valor ---
        self.amount_entry = ctk.CTkEntry(content_frame, font=self.FONTS["entry"], justify="center", height=36)
        self.amount_entry.pack(fill="x", pady=(0, 15))
        self.amount_entry.insert(0, f"{self.total_amount:.2f}".replace('.', ','))

        # --- Botões de Pagamento ---
        ctk.CTkLabel(content_frame, text="Selecione um tipo de pagamento:", font=self.FONTS["label"], text_color="#111").pack(pady=(0, 10))

        buttons_frame = ctk.CTkFrame(content_frame, fg_color=self.COLORS["bg"])
        buttons_frame.pack(pady=5)

        payment_methods = ["DINHEIRO", "PIX", "DÉBITO", "CRÉDITO", "FIADO"]
        self.payment_buttons = []

        for i, method in enumerate(payment_methods):
            row, col = divmod(i, 2)
            btn = ctk.CTkButton(buttons_frame, text=method, font=self.FONTS["button"], fg_color=self.COLORS["button_bg"], text_color=self.COLORS["button_fg"],
                                width=160, height=36, command=lambda m=method: self._add_payment(m))
            btn.grid(row=row, column=col, padx=5, pady=5)
            self.payment_buttons.append(btn)

        # --- Observação da Venda ---
        ctk.CTkLabel(content_frame, text="Observação da venda:", font=self.FONTS["label"], text_color="#111").pack(pady=(15, 5), anchor="w")

        obs_frame = ctk.CTkFrame(content_frame, fg_color=self.COLORS["bg"])  # usa o mesmo branco do fundo
        obs_frame.pack(fill="x")
        self.observation_text = tk.Text(obs_frame, height=3, font=self.FONTS["label"], relief="flat", bd=0)
        self.observation_text.pack(fill="x", expand=True)

        return self.amount_entry # Foco inicial no campo de valor

    # --- MÉTODOS CORRETAMENTE INDENTADOS DENTRO DA CLASSE SplitPaymentDialog ---
    def buttonbox(self):
        # --- Botões de Ação (Cancelar/Finalizar) ---
        box = ctk.CTkFrame(self)

        cancel_button = ctk.CTkButton(box, text="CANCELAR", font=self.FONTS["button"], fg_color=self.COLORS["bg"], text_color=self.COLORS["cancel_fg"], hover_color="#e5e7eb", command=self.cancel)
        cancel_button.pack(side="left", padx=(0, 10))

        # Botão Finalizar com texto (F10)
        self.finalize_button = ctk.CTkButton(box, text="FINALIZAR (F10)", font=self.FONTS["button"], fg_color=self.COLORS["finalize_bg"], text_color=self.COLORS["finalize_fg"],
                                             width=140, height=36, state="disabled", command=self.ok)
        self.finalize_button.pack(side="right")

        box.pack(fill="x", padx=10, pady=10)

        # --- VINCULANDO OS ATALHOS ---
        self.bind("<F10>", self._handle_f10_press)
        self.bind("<Escape>", lambda event: self.cancel())

    def _handle_f10_press(self, event=None):
        """Só executa a finalização se o botão 'Finalizar' estiver ativo."""
        try:
            state = self.finalize_button.cget('state')
        except Exception:
            try:
                state = self.finalize_button['state']
            except Exception:
                state = None
        if state == 'normal':
            self.ok()
        return "break"

    def _format_currency(self, value):
        """Formata um valor float para a moeda brasileira (R$ 1.234,56)."""
        return f"R${value:,.2f}".replace(",", "v").replace(".", ",").replace("v", ".")

    def _validate_input(self, value_if_allowed):
        """Permite apenas a entrada de números e uma única vírgula."""
        if not value_if_allowed:
            return True
        try:
            if value_if_allowed.count(',') > 1:
                return False
            float(value_if_allowed.replace(',', '.'))
            return True
        except ValueError:
            return False

    def _add_payment(self, method):
        """Adiciona um pagamento à lista e atualiza a interface."""
        try:
            value_str = self.amount_entry.get().replace(',', '.')
            amount = float(value_str)
        except (ValueError, TypeError):
            messagebox.showwarning("Valor Inválido", "Por favor, insira um valor numérico válido.", parent=self)
            return

        if amount <= 0:
            messagebox.showwarning("Valor Inválido", "O valor do pagamento deve ser maior que zero.", parent=self)
            return

        remaining = self.total_amount - self.paid_amount
        if amount > remaining + 0.001: # Tolerância para erros de ponto flutuante
             messagebox.showwarning("Valor Excedido", f"O valor informado ({self._format_currency(amount)}) é maior que o restante ({self._format_currency(remaining)}).", parent=self)
             return

        self.payments.append({"method": method, "amount": amount})
        self.paid_amount += amount

        self._update_ui()

    def _update_ui(self):
        """Atualiza os labels, campos e botões com base no estado do pagamento."""
        remaining = self.total_amount - self.paid_amount
        self.remaining_value_label.configure(text=self._format_currency(remaining))
        try:
            self.amount_entry.delete(0, tk.END)
        except Exception:
            pass

        if remaining > 0.001:
            self.amount_entry.insert(0, f"{remaining:.2f}".replace('.', ','))
        else:
            self.remaining_value_label.configure(text_color="green")
            self.finalize_button.configure(state="normal")
            try:
                self.amount_entry.configure(state="disabled")
            except Exception:
                pass
            for btn in self.payment_buttons:
                try:
                    btn.configure(state="disabled")
                except Exception:
                    pass
            self.finalize_button.focus_set()

    def validate(self):
        """Garante que a venda não seja fechada sem pagamento completo."""
        remaining = self.total_amount - self.paid_amount
        if remaining > 0.001:
            messagebox.showerror("Pagamento Incompleto", "O valor total da venda ainda não foi pago.", parent=self)
            return 0 # Impede o fechamento da janela
        return 1 # Permite o fechamento

    def apply(self):
        """Prepara o dicionário de resultados para ser retornado."""
        self.result = {
            "payments": self.payments,
            "observation": self.observation_text.get("1.0", "end-1c").strip()
        }

class SelectSizeDialog(simpledialog.Dialog):
    def __init__(self, parent, product_data, size_group_data):
        self.product_data = product_data
        self.size_group_data = size_group_data
        self.selected_size_abbr = None

        # Visual
        self.COLORS = {
            "bg": "#ffffff",
            "button_bg": "#1e619e",
            "button_fg": "#ffffff",
            "confirm_bg": "#10B981",
            "confirm_fg": "#ffffff",
            "cancel_fg": "#f9842c",
        }
        self.FONTS = {
            "button": ("Arial", 10, "bold"),
        }

        super().__init__(parent, f"Selecione um tamanho para: {product_data.get('name')}")

    def body(self, master):
        self.resizable(False, False)
        ctk.CTkLabel(master, text="Escolha uma das opções abaixo:", font=("Helvetica", 11)).pack(pady=10)

        self.size_var = tk.StringVar()

        sizes_map = self.size_group_data.get('sizes', {})
        prices_map = self.product_data.get('prices', {})
        first_size = next(iter(prices_map), None)

        for abbr, price in prices_map.items():
            size_name = sizes_map.get(abbr, abbr)
            text = f"{size_name} ({abbr}) - R$ {price:.2f}"

            rb = ctk.CTkRadioButton(master, text=text, value=abbr, variable=self.size_var)
            rb.pack(anchor="w", padx=20, pady=2)

        if first_size:
            self.size_var.set(first_size)

        return master

    def validate(self):
        """Garante que um tamanho foi selecionado antes de fechar."""
        if not self.size_var.get():
            messagebox.showwarning(
                "Seleção Inválida",
                "Por favor, selecione um tamanho para continuar.",
                parent=self
            )
            return 0  # Impede o fechamento da janela
        return 1  # Permite o fechamento da janela

    def apply(self):
        """Salva o valor selecionado quando o 'validate' é bem-sucedido."""
        self.selected_size_abbr = self.size_var.get()

    def buttonbox(self):
        """Cria botões 'Confirmar' e 'Cancelar' funcionais."""
        box = ctk.CTkFrame(self)

        cancel_button = ctk.CTkButton(
            box,
            text="CANCELAR",
            font=self.FONTS["button"],
            fg_color=self.COLORS["bg"],
            text_color=self.COLORS["cancel_fg"],
            command=self.cancel
        )
        cancel_button.pack(side="left", padx=(0, 10))

        confirm_button = ctk.CTkButton(
            box,
            text="CONFIRMAR",
            font=self.FONTS["button"],
            fg_color=self.COLORS["confirm_bg"],
            text_color=self.COLORS["confirm_fg"],
            command=self.ok
        )
        confirm_button.pack(side="right")

        box.pack(fill="x", padx=10, pady=10)

        # Vincula Enter e Escape
        self.bind("<Return>", lambda event: self.ok())
        self.bind("<Escape>", lambda event: self.cancel())

# --- CÓDIGO COPIADO DE PDV.PY: SignatureDialog ---
# Foi copiado para ser usado em vendas 'Fiado'.
class SignatureDialog(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Assinatura Digital do Cliente")
        # Garantir que a janela apareça já centralizada (sem "pulo")
        self.withdraw()
        try:
            window_width = 550
            window_height = 300
            screen_width = self.winfo_screenwidth()
            screen_height = self.winfo_screenheight()
            x_coordinate = int((screen_width / 2) - (window_width / 2))
            y_coordinate = int((screen_height / 2) - (window_height / 2))
            self.geometry(f"{window_width}x{window_height}+{x_coordinate}+{y_coordinate}")
            self.resizable(False, False)
        except Exception:
            # Fallback simples caso algo falhe
            self.geometry("550x300")
        # Só mostrar após definir geometria e modalidade
        self.transient(parent)
        self.grab_set()
        self.deiconify()
        try:
            self.lift()
            self.focus_force()
        except Exception:
            pass

        self.signature_path = None
        self.last_x, self.last_y = None, None

        ctk.CTkLabel(self, text="Por favor, assine no espaço abaixo:", font=("Arial", 12)).pack(pady=5)

        self.canvas = tk.Canvas(self, bg="white", width=530, height=220, highlightthickness=1, highlightbackground="black")
        self.canvas.pack(pady=5, padx=5)
        self.canvas.bind("<B1-Motion>", self.draw)
        self.canvas.bind("<ButtonRelease-1>", self.reset_coords)

        button_frame = ctk.CTkFrame(self)
        button_frame.pack(pady=10)

        ctk.CTkButton(button_frame, text="Limpar", command=self.clear_canvas, width=140).pack(side="left", padx=10)
        ctk.CTkButton(button_frame, text="Pular Assinatura", command=self.cancel, width=140, fg_color="#6c757d", text_color="white").pack(side="left", padx=10)
        ctk.CTkButton(button_frame, text="Salvar Assinatura", command=self.save_signature, width=160, fg_color="#28a745", text_color="white").pack(side="left", padx=10)

        self.protocol("WM_DELETE_WINDOW", self.cancel)

    def draw(self, event):
        if self.last_x and self.last_y:
            self.canvas.create_line(self.last_x, self.last_y, event.x, event.y, width=2.5, fill="black", capstyle=tk.ROUND, smooth=tk.TRUE)
        self.last_x = event.x
        self.last_y = event.y

    def reset_coords(self, event):
        self.last_x, self.last_y = None, None

    def clear_canvas(self):
        self.canvas.delete("all")

    def save_signature(self):
        if not self.canvas.find_all():
            messagebox.showwarning("Aviso", "Nenhuma assinatura foi desenhada.", parent=self)
            return

        filepath = os.path.join(os.getcwd(), "customer_signature.png")
        x = self.canvas.winfo_rootx()
        y = self.canvas.winfo_rooty()
        x1 = x + self.canvas.winfo_width()
        y1 = y + self.canvas.winfo_height()

        try:
            ImageGrab.grab().crop((x, y, x1, y1)).save(filepath)
            self.signature_path = filepath
            self.destroy()
        except Exception as e:
            messagebox.showerror("Erro de Captura", f"Não foi possível salvar a assinatura: {e}", parent=self)
            self.signature_path = None
            self.destroy()

    def cancel(self):
        self.signature_path = None
        self.destroy()

class UIConfig:
    """Centralized configuration for UI colors and scaling."""
    COLORS = {
        "primary": "#1E3A8A", "secondary": "#3B82F6", "accent": "#F59E0B",
        "success": "#10B981", "warning": "#FBBF24", "danger": "#EF4444",
        "light": "#F9FAFB", "dark": "#111827", "text": "#1F2937",
        "text_light": "#FFFFFF", "card": "#FFFFFF"
    }

    @staticmethod
    def scale(value: float, scale_factor: float) -> int:
        """Scale a value based on resolution."""
        return int(value * scale_factor)

class WidgetFactory:
    """Factory for creating styled widgets."""
    def __init__(self, config: UIConfig, scale: Callable[[float], int], base_font_size: int):
        self.config = config
        self.scale = scale
        self.base_font_size = base_font_size

    def create_button(self, parent: tk.Widget, text: str, command: Callable, bg: str, fg: str, **kwargs) -> ctk.CTkButton:
        """Create a styled CTk button with consistent sizing."""
        font = kwargs.pop("font", ("Roboto", self.base_font_size, "bold"))
        width = kwargs.pop("width", int(self.scale(120)))
        height = kwargs.pop("height", int(self.scale(36)))
        hover = kwargs.pop("hover_color", None)
        return ctk.CTkButton(
            parent, text=text, command=command, fg_color=bg, text_color=fg,
            font=font, width=width, height=height,
            hover_color=hover if hover else self.config.COLORS.get("secondary", "#3B82F6")
        )

    def add_tooltip(self, widget: tk.Widget, text: str) -> None:
        """Add a tooltip to a widget."""
        tooltip = None
        def show_tooltip(event):
            nonlocal tooltip
            x, y = widget.winfo_pointerxy()
            tooltip = ctk.CTkToplevel(widget)
            tooltip.wm_overrideredirect(True)
            tooltip.wm_geometry(f"+{x+10}+{y+10}")
            tk.Label(
                tooltip, text=text, bg=self.config.COLORS["light"], fg=self.config.COLORS["text"],
                relief="solid", bd=1, padx=self.scale(5), pady=self.scale(2),
                font=("Roboto", self.base_font_size - 2)
            ).pack()
        def hide_tooltip(event):
            nonlocal tooltip
            if tooltip:
                tooltip.destroy()
        widget.bind("<Enter>", show_tooltip)
        widget.bind("<Leave>", hide_tooltip)

class TableManagementPanel(ctk.CTkFrame):
    """Main panel for managing tables in a POS system."""
    def __init__(self, parent: tk.Frame, api_client, pdv_instance):
        super().__init__(parent, fg_color=UIConfig.COLORS["light"])
        self._parent_widget = parent
        self.api_client = api_client
        self.pdv_instance = pdv_instance
        self.selected_table: Optional[Dict] = None
        self.current_order: List[Dict] = []
        self.ui_config = UIConfig()

        # --- NOVO: Dicionários para armazenar pagamentos parciais ---
        self.aggregated_payments = {} # { "table_id": [payments...] }
        self.aggregated_items = {}    # { "table_id": [items...] }

        self.all_products_cache: Optional[List[Dict]] = None
        self.debounce_job = None
        self._tables_loading = False
        self._pending_open_table_by_name: Optional[str] = None
        self._products_loading = False
        self._resize_job = None
        self._parent_configure_bind_id = None
        self._table_action_loading = False
        self._tables_cache: List[Dict] = []
        self._tables_last_load_at = 0.0
        self._tables_refresh_job = None

        self.update_dimensions()
        self.widget_factory = WidgetFactory(self.ui_config, self.scale, self.base_font_size)
        self.setup_ui()
        self.load_tables()
        try:
            self._parent_configure_bind_id = parent.bind("<Configure>", self.on_resize, add="+")
        except Exception:
            self._parent_configure_bind_id = None
        try:
            self.bind("<Destroy>", self._on_destroy, add="+")
        except Exception:
            pass
        try:
            self.after(50, self.name_entry.focus_set)
        except Exception:
            pass

    def update_dimensions(self) -> None:
        """Update dimensions and scaling factors based on window size."""
        self.screen_width = self.winfo_toplevel().winfo_width()
        self.screen_height = self.winfo_toplevel().winfo_height()
        self.scale_factor = min(self.screen_width / 1366, self.screen_height / 768)
        self.base_font_size = max(8, int(12 * self.scale_factor))
        self.margin = int(20 * self.scale_factor)

    def scale(self, value: float) -> int:
        """Scale a value using the current scale factor."""
        return self.ui_config.scale(value, self.scale_factor)

    def setup_ui(self) -> None:
        """Initialize the user interface."""
        self.style = ttk.Style()
        self.configure_styles()
        self.create_header()
        self.create_main_frame()
        self.create_add_table_form()
        self.create_tables_frame()
        self.create_product_modal()

    def configure_styles(self) -> None:
        """Configure global ttk styles."""
        self.style.configure("TEntry", padding=self.scale(10), relief="flat", font=("Roboto", self.base_font_size))
        self.style.configure("Treeview", rowheight=self.scale(30), background=self.ui_config.COLORS["light"],
                           fieldbackground=self.ui_config.COLORS["light"], foreground=self.ui_config.COLORS["text"],
                           font=("Roboto", self.base_font_size - 1))
        self.style.configure("Treeview.Heading", font=("Roboto", self.base_font_size, "bold"),
                           background=self.ui_config.COLORS["secondary"], foreground=self.ui_config.COLORS["text_light"])
        self.style.map("Treeview", background=[("selected", self.ui_config.COLORS["secondary"])])

    def create_header(self) -> None:
        """Create the header frame."""
        self.header_frame = ctk.CTkFrame(self, fg_color=self.ui_config.COLORS["primary"])
        self.header_frame.place(relx=0, rely=0, relwidth=1.0, relheight=0.1)
        # Título à esquerda
        ctk.CTkLabel(
            self.header_frame, text="Gerenciamento de Mesas", font=("Roboto", self.scale(20), "bold"),
            text_color=self.ui_config.COLORS["text_light"]
        ).pack(side="left", padx=self.scale(20), pady=self.scale(15))

        # Campo de Comanda por Código de Barras à direita (mais visível)
        right_box = ctk.CTkFrame(self.header_frame, fg_color=self.ui_config.COLORS["primary"])
        right_box.pack(side="right", padx=self.scale(16))
        ctk.CTkLabel(
            right_box, text="Comanda (código de barras):", font=("Roboto", self.base_font_size, "bold"),
            text_color=self.ui_config.COLORS["text_light"]
        ).pack(side="left", padx=(0, self.scale(8)))
        self.comanda_entry = ctk.CTkEntry(right_box, font=("Roboto", self.base_font_size), width=int(self.scale(220)))
        self.comanda_entry.pack(side="left")
        self.comanda_entry.bind('<Return>', lambda e: self.add_comanda_from_barcode())
        add_cmd_btn = ctk.CTkButton(
            right_box, text="Adicionar", command=self.add_comanda_from_barcode,
            fg_color=self.ui_config.COLORS["accent"], text_color=self.ui_config.COLORS["text_light"],
            hover_color="#d97706"
        )
        add_cmd_btn.pack(side="left", padx=(self.scale(8), 0))
        self.add_comanda_btn = add_cmd_btn

    def create_main_frame(self) -> None:
        """Create the main content frame."""
        self.main_frame = ctk.CTkFrame(self, fg_color=self.ui_config.COLORS["light"])
        self.main_frame.place(relx=0, rely=0.1, relwidth=1.0, relheight=0.9)

    def create_add_table_form(self) -> None:
        """Create the form for adding new tables."""
        self.add_frame = ctk.CTkFrame(self.main_frame, fg_color=self.ui_config.COLORS["card"])
        self.add_frame.place(relx=0, rely=0, relwidth=1.0, relheight=0.2)

        ctk.CTkLabel(
            self.add_frame, text="Cadastrar Mesa", font=("Roboto", self.scale(16), "bold"),
            text_color=self.ui_config.COLORS["dark"]
        ).pack(anchor="w", padx=self.scale(20), pady=self.scale(10))

        form_frame = ctk.CTkFrame(self.add_frame, fg_color=self.ui_config.COLORS["card"])
        form_frame.pack(fill="x", padx=self.scale(20), pady=self.scale(10))

        ctk.CTkLabel(
            form_frame, text="Nome:", font=("Roboto", self.base_font_size, "bold"),
            text_color=self.ui_config.COLORS["dark"]
        ).pack(side="left", padx=(0, self.scale(10)))
        self.name_entry = ctk.CTkEntry(form_frame, font=("Roboto", self.base_font_size), width=int(self.scale(260)))
        self.name_entry.pack(side="left", padx=self.scale(10))
        submit_btn = self.widget_factory.create_button(
            form_frame, "Cadastrar", self.submit_table,
            self.ui_config.COLORS["primary"], self.ui_config.COLORS["text_light"]
        )
        submit_btn.pack(side="left", padx=self.scale(10))
        self.submit_btn = submit_btn
        self.widget_factory.add_tooltip(submit_btn, "Cadastra uma nova mesa")
        self.status_label = ctk.CTkLabel(
            form_frame, text="", font=("Roboto", self.base_font_size - 1),
            text_color=self.ui_config.COLORS["dark"]
        )
        self.status_label.pack(side="left", padx=self.scale(10))

    def create_tables_frame(self) -> None:
        """Create the frame for displaying tables."""
        self.content_frame = ctk.CTkFrame(self.main_frame, fg_color=self.ui_config.COLORS["light"])
        self.content_frame.place(relx=0, rely=0.2, relwidth=1.0, relheight=0.8)
        self.tables_frame = ctk.CTkFrame(self.content_frame, fg_color=self.ui_config.COLORS["light"])
        self.tables_frame.place(relx=0, rely=0, relwidth=1.0, relheight=1.0)

        ctk.CTkLabel(
            self.tables_frame, text="Mesas", font=("Roboto", self.scale(16), "bold"),
            text_color=self.ui_config.COLORS["dark"]
        ).pack(anchor="w", padx=self.scale(10), pady=self.scale(10))
        ttk.Separator(self.tables_frame, orient="horizontal").pack(fill="x", pady=self.scale(5))

        # Usa CTkScrollableFrame para simplificar scroll
        self.scrollable_frame = ctk.CTkScrollableFrame(self.tables_frame, fg_color=self.ui_config.COLORS["light"])
        self.scrollable_frame.pack(fill="both", expand=True)

    def create_product_modal(self) -> None:
        """Create the modal frame for product selection."""
        self.modal_frame = ctk.CTkFrame(self, fg_color="#ffffff")
        self.modal_frame.place(relx=0, rely=0, relwidth=1.0, relheight=1.0)
        self.modal_frame.place_forget()

        self.modal_content = ctk.CTkFrame(self.modal_frame, fg_color=self.ui_config.COLORS["card"], corner_radius=8)
        self.modal_content.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.5, relheight=0.7)

        header_frame = ctk.CTkFrame(self.modal_content, fg_color=self.ui_config.COLORS["primary"])
        header_frame.pack(fill="x")
        ctk.CTkLabel(
            header_frame, text="Adicionar Produto", font=("Roboto", self.scale(16), "bold"),
            text_color=self.ui_config.COLORS["text_light"]
        ).pack(pady=self.scale(15))

        content_frame = ctk.CTkFrame(self.modal_content, fg_color=self.ui_config.COLORS["card"])
        content_frame.pack(fill="both", expand=True, padx=self.scale(20), pady=self.scale(20))

        ctk.CTkLabel(
            content_frame, text="Buscar Produto:", font=("Roboto", self.base_font_size, "bold"),
            text_color=self.ui_config.COLORS["dark"]
        ).pack(anchor="w", pady=(0, self.scale(5)))
        self.search_entry = ctk.CTkEntry(content_frame, font=("Roboto", self.base_font_size))
        self.search_entry.pack(fill="x", pady=self.scale(5))

        tree_frame = ctk.CTkFrame(content_frame, fg_color=self.ui_config.COLORS["card"])
        tree_frame.pack(fill="both", expand=True, pady=self.scale(10))

        self.product_tree = ttk.Treeview(
            tree_frame, columns=("Produto", "Preço"), show="headings", height=12
        )
        self.product_tree.heading("Produto", text="Produto")
        self.product_tree.heading("Preço", text="Preço")
        self.product_tree.column("Produto", width=self.scale(300))
        self.product_tree.column("Preço", width=self.scale(100))
        tree_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.product_tree.yview)
        self.product_tree.configure(yscrollcommand=tree_scroll.set)
        self.product_tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")
        self.product_tree.bind("<Double-1>", lambda e: self.confirm_product())

        ctk.CTkLabel(
            content_frame, text="Quantidade:", font=("Roboto", self.base_font_size, "bold"),
            text_color=self.ui_config.COLORS["dark"]
        ).pack(anchor="w", pady=(self.scale(10), self.scale(5)))
        self.quantity_entry = ctk.CTkEntry(content_frame, font=("Roboto", self.base_font_size))
        self.quantity_entry.pack(fill="x", pady=self.scale(5))
        self.quantity_entry.insert(0, "1")

        btn_frame = ctk.CTkFrame(content_frame, fg_color=self.ui_config.COLORS["card"])
        btn_frame.pack(fill="x", pady=self.scale(20))
        cancel_btn = self.widget_factory.create_button(
            btn_frame, "Cancelar", self.hide_product_modal,
            "#6B7280", self.ui_config.COLORS["text_light"]
        )
        cancel_btn.pack(side="left", padx=(0, self.scale(10)))
        confirm_btn = self.widget_factory.create_button(
            btn_frame, "Confirmar", self.confirm_product,
            self.ui_config.COLORS["primary"], self.ui_config.COLORS["text_light"]
        )
        confirm_btn.pack(side="left")

        self.search_entry.bind("<KeyRelease>", self.on_search_key_press)




    def ensure_table_window(self) -> None:
        """Create the modal window that shows table details if needed."""
        existing = getattr(self, "table_window", None)
        try:
            if existing and existing.winfo_exists():
                return
        except Exception:
            pass

        self.table_window = ctk.CTkToplevel(self)
        self.table_window.title("Detalhes da Mesa")
        try:
            self.table_window.configure(fg_color=self.ui_config.COLORS["card"])  # CTkToplevel
        except Exception:
            pass
        self.table_window.transient(self.winfo_toplevel())
        self.table_window.resizable(True, True)

        width = max(750, int(self.screen_width * 0.60)) if getattr(self, "screen_width", 0) else 850
        height = max(480, int(self.screen_height * 0.75)) if getattr(self, "screen_height", 0) else 520

        try:
            self.table_window.geometry(f"{width}x{height}")
            self.table_window.minsize(600, 420)
        except Exception:
            pass

        self.table_window.protocol("WM_DELETE_WINDOW", self.close_sidebar)

        container = ctk.CTkFrame(self.table_window, fg_color=self.ui_config.COLORS["card"])
        container.pack(fill="both", expand=True)

        header = ctk.CTkFrame(container, fg_color=self.ui_config.COLORS["secondary"])
        header.pack(fill="x")
        self.table_info_label = ctk.CTkLabel(
            header,
            text="",
            font=("Roboto", self.scale(16), "bold"),
            text_color=self.ui_config.COLORS["text_light"]
        )
        self.table_info_label.pack(side="left", padx=self.scale(16), pady=self.scale(15))

        content = ctk.CTkFrame(
            container,
            fg_color=self.ui_config.COLORS["card"]
        )
        content.pack(fill="both", expand=True, padx=self.scale(20), pady=self.scale(20))

        # Build modal content (itens, total e ações)
        ctk.CTkLabel(
            content,
            text="Itens do Pedido:",
            font=("Roboto", self.base_font_size, "bold"),
            text_color=self.ui_config.COLORS["dark"],
        ).pack(anchor="w", pady=(0, self.scale(10)))

        main_content_frame = ctk.CTkFrame(content, fg_color=self.ui_config.COLORS["card"])
        main_content_frame.pack(fill="both", expand=True)

        tree_column = ctk.CTkFrame(main_content_frame, fg_color=self.ui_config.COLORS["card"])
        tree_column.pack(side="left", fill="both", expand=True)

        tree_frame = ctk.CTkFrame(tree_column, fg_color=self.ui_config.COLORS["card"])
        tree_frame.pack(fill="both", expand=True)

        # Use identifiers sem acento para evitar problemas de locale
        self.order_tree = ttk.Treeview(
            tree_frame,
            columns=("Produto", "Qtd", "Preco", "Subtotal", "Acao"),
            show="headings",
            height=12,
        )
        self.order_tree.heading("Produto", text="Produto")
        self.order_tree.heading("Qtd", text="Quantidade")
        self.order_tree.heading("Preco", text="Preço")
        self.order_tree.heading("Subtotal", text="Subtotal")
        self.order_tree.heading("Acao", text="Ação")
        self.order_tree.column("Produto", width=self.scale(200))
        self.order_tree.column("Qtd", width=self.scale(60))
        self.order_tree.column("Preco", width=self.scale(100))
        self.order_tree.column("Subtotal", width=self.scale(100))
        self.order_tree.column("Acao", width=self.scale(100), anchor="center")

        tree_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.order_tree.yview)
        self.order_tree.configure(yscrollcommand=tree_scroll.set)
        self.order_tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")

        self.order_tree.bind("<ButtonRelease-1>", self.handle_tree_click)

        total_frame = ctk.CTkFrame(tree_column, fg_color=self.ui_config.COLORS["card"])
        total_frame.pack(fill="x")
        self.total_label = ctk.CTkLabel(
            total_frame,
            text="Total: R$ 0,00",
            font=("Roboto", self.scale(14), "bold"),
            text_color=self.ui_config.COLORS["dark"],
        )
        self.total_label.pack(anchor="e")

        btn_column = ctk.CTkFrame(main_content_frame, fg_color=self.ui_config.COLORS["card"])
        btn_column.pack(side="right", fill="y")

        btn_frame = ctk.CTkFrame(btn_column, fg_color=self.ui_config.COLORS["card"])
        btn_frame.pack(fill="y", expand=True, padx=self.scale(10))

        buttons = [
            ("Adicionar item", self.add_product, self.ui_config.COLORS["primary"], self.ui_config.COLORS["text_light"], "Adicionar produto ao pedido"),
            ("Transferir item", self.transfer_selected_item_to_table, self.ui_config.COLORS["secondary"], self.ui_config.COLORS["text_light"], "Transferir item selecionado para outra mesa"),
            ("Unir mesas", self.merge_current_table_with_other, "#7C3AED", self.ui_config.COLORS["text_light"], "Unir mesa atual com outra mesa"),
            ("Dividir por pessoas", self.split_bill_by_people, "#0EA5E9", self.ui_config.COLORS["text_light"], "Gerar divisão da conta por pessoa"),
            ("Excluir mesa", self.delete_table, self.ui_config.COLORS["danger"], self.ui_config.COLORS["text_light"], "Excluir mesa"),
            ("Imprimir pré-conta", self.print_table_receipt, self.ui_config.COLORS["secondary"], self.ui_config.COLORS["text_light"], "Imprimir recibo da mesa sem finalizar"),
            ("Pagamento parcial", self.start_partial_payment, self.ui_config.COLORS["warning"], self.ui_config.COLORS["dark"], "Pagar itens específicos da conta"),
            ("Finalizar mesa", self.finalize_sale, self.ui_config.COLORS["success"], self.ui_config.COLORS["text_light"], "Finalizar venda da mesa", {"font": ("Roboto", self.scale(14), "bold")}),
        ]

        for text_label, cmd, bg, fg, tooltip, *extras in buttons:
            kwargs = extras[0] if extras else {}
            btn = self.widget_factory.create_button(btn_frame, text_label, cmd, bg, fg, **kwargs)
            btn.pack(fill="x", pady=(self.scale(20) if text_label == "Finalizar mesa" else 0, self.scale(5)))
            self.widget_factory.add_tooltip(btn, tooltip)

        # Inicializa conteúdo de itens/total
        try:
            self.update_sidebar()
        except Exception:
            pass

        # Center the modal relative to the main window
        try:
            self.table_window.update_idletasks()
            owner = self.winfo_toplevel()
            owner.update_idletasks()
            ow, oh = owner.winfo_width(), owner.winfo_height()
            ox, oy = owner.winfo_rootx(), owner.winfo_rooty()
            ww, wh = self.table_window.winfo_width(), self.table_window.winfo_height()
            x = max(ox + (ow - ww)//2, 0)
            y = max(oy + (oh - wh)//2, 0)
            self.table_window.geometry(f"{ww}x{wh}+{x}+{y}")
        except Exception:
            pass

    def hide_table_window(self) -> None:
        """Temporarily hide the table details window without destroying it."""
        try:
            win = getattr(self, "table_window", None)
            if win and win.winfo_exists():
                win.withdraw()
        except Exception:
            pass

    def show_table_window(self) -> None:
        """Show (restore) the table details window, creating it if needed."""
        try:
            self.ensure_table_window()
            win = getattr(self, "table_window", None)
            if win and win.winfo_exists():
                win.deiconify()
                try:
                    win.lift()
                    win.focus_force()
                except Exception:
                    pass
        except Exception:
            pass


    def show_product_modal(self) -> None:
        """Show the product selection modal."""
        # Esconde a janela de detalhes da mesa enquanto o seletor de produtos estiver aberto
        self.hide_table_window()
        self.modal_frame.place(relx=0, rely=0, relwidth=1.0, relheight=1.0)
        self.search_entry.delete(0, tk.END)
        self.quantity_entry.delete(0, tk.END)
        self.quantity_entry.insert(0, "1")

        self.populate_product_tree([])
        self.product_tree.insert("", tk.END, values=("Carregando produtos...", ""))
        # Modo tempo real entre dispositivos: sempre busca produtos do backend ao abrir o modal.
        self.refresh_product_cache(on_done=self.search_products)
        self.search_entry.focus_set()
        self.grab_set()

    def hide_product_modal(self) -> None:
        """Hide the product selection modal."""
        self.modal_frame.place_forget()
        self.grab_release()
        # Restaura a janela de detalhes da mesa
        self.show_table_window()

    def on_resize(self, event: tk.Event) -> None:
        """Handle window resize events."""
        if self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except Exception:
                pass
        self._resize_job = self.after(100, self._apply_resize)

    def _apply_resize(self) -> None:
        self._resize_job = None
        if not self.winfo_exists():
            return
        new_width, new_height = self.winfo_toplevel().winfo_width(), self.winfo_toplevel().winfo_height()
        if new_width != self.screen_width or new_height != self.screen_height:
            self.screen_width, self.screen_height = new_width, new_height
            self.update_dimensions()
            self.update_ui_layout()

    def update_ui_layout(self) -> None:
        """Update UI layout based on new dimensions."""
        self.configure_styles()
        self.header_frame.place(relx=0, rely=0, relwidth=1.0, relheight=0.1)
        self.main_frame.place(relx=0, rely=0.1, relwidth=1.0, relheight=0.9)
        self.add_frame.place(relx=0, rely=0, relwidth=1.0, relheight=0.2)
        self.content_frame.place(relx=0, rely=0.2, relwidth=1.0, relheight=0.8)

        self.tables_frame.place(relx=0, rely=0, relwidth=1.0, relheight=1.0)
        order_tree = getattr(self, "order_tree", None)
        if order_tree and order_tree.winfo_exists():
            try:
                order_tree.column("Produto", width=self.scale(200))
                order_tree.column("Qtd", width=self.scale(60))
                order_tree.column("Preco", width=self.scale(100))
                order_tree.column("Subtotal", width=self.scale(100))
                order_tree.column("Acao", width=self.scale(100))
            except Exception:
                pass

        self.product_tree.column("Produto", width=self.scale(300))
        self.product_tree.column("Preço", width=self.scale(100))
        if getattr(self, "modal_content", None):
            self.modal_content.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.5, relheight=0.7)


    def submit_table(self) -> None:
        """Submit a new table registration."""
        if self._table_action_loading:
            return

        name = self.name_entry.get().strip()
        if not name:
            self.status_label.configure(text="Nome é obrigatório!", text_color=self.ui_config.COLORS["danger"])
            return
        self._set_table_action_busy(True)
        self.status_label.configure(text="Cadastrando mesa...", text_color=self.ui_config.COLORS["dark"])

        table_data = {"name": name, "status": "livre", "currentOrder": []}

        def worker():
            try:
                return {"ok": bool(self.api_client.register_table(table_data)), "error": None}
            except Exception as exc:
                return {"ok": False, "error": exc}

        def on_done(result):
            self._set_table_action_busy(False)
            if not self.winfo_exists():
                return

            if result.get("error") is not None:
                err = result["error"]
                self.status_label.configure(text=f"Erro ao cadastrar: {err}", text_color=self.ui_config.COLORS["danger"])
                return

            if result.get("ok"):
                self.status_label.configure(text="Mesa cadastrada com sucesso!", text_color=self.ui_config.COLORS["success"])
                self.clear_form()
                self._request_tables_refresh(open_table_by_name=name, force=True)
                try:
                    self.name_entry.focus_set()
                except Exception:
                    pass
            else:
                self.status_label.configure(text="Falha ao cadastrar mesa!", text_color=self.ui_config.COLORS["danger"])

        self._run_async(worker, on_done)

    def clear_form(self) -> None:
        """Clear the table registration form."""
        self.name_entry.delete(0, tk.END)
        self.status_label.configure(text="")
        if hasattr(self, 'comanda_entry'):
            self.comanda_entry.delete(0, tk.END)

    def add_comanda_from_barcode(self) -> None:
        """Cria ou abre uma 'mesa' vinculada a um código de barras de comanda."""
        if self._table_action_loading:
            return

        code = self.comanda_entry.get().strip() if hasattr(self, 'comanda_entry') else ""
        if not code:
            self.status_label.configure(text="Informe o código da comanda.", text_color=self.ui_config.COLORS["danger"])
            return
        self._set_table_action_busy(True)
        self.status_label.configure(text="Processando comanda...", text_color=self.ui_config.COLORS["dark"])

        def worker():
            try:
                tables = self._get_available_tables_for_actions()
                found = None
                for t in tables:
                    if str(t.get('comandaCode', '')).strip() == code:
                        found = t
                        break
                if not found:
                    expected_name = f"Comanda {code}"
                    found = next((t for t in tables if t.get('name') == expected_name), None)

                # Validação final com leitura fresca para evitar duplicidade de comanda.
                if not found:
                    fresh_tables = self.api_client.get_tables() or []
                    if isinstance(fresh_tables, list) and fresh_tables:
                        self._tables_cache = [dict(t) for t in fresh_tables]
                        self._tables_last_load_at = time.monotonic()
                    found = next(
                        (
                            t for t in (fresh_tables or [])
                            if str(t.get('comandaCode', '')).strip() == code
                            or t.get('name') == f"Comanda {code}"
                        ),
                        None,
                    )

                if found:
                    return {"action": "open", "table": found, "error": None}

                name = f"Comanda {code}"
                table_data = {"name": name, "status": "livre", "currentOrder": [], "comandaCode": code}
                created = bool(self.api_client.register_table(table_data))
                return {"action": "created" if created else "failed", "table_name": name, "error": None}
            except Exception as exc:
                return {"action": "error", "error": exc}

        def on_done(result):
            self._set_table_action_busy(False)
            if not self.winfo_exists():
                return

            action = result.get("action")
            if action == "error":
                self.status_label.configure(text=f"Erro: {result.get('error')}", text_color=self.ui_config.COLORS["danger"])
                return

            if action == "open":
                table = result.get("table")
                self.status_label.configure(text="Comanda aberta.", text_color=self.ui_config.COLORS["success"])
                if table:
                    self.open_table(table)
                    self.after(120, self.show_product_modal)
                return

            if action == "created":
                table_name = result.get("table_name")
                self.status_label.configure(text="Comanda criada!", text_color=self.ui_config.COLORS["success"])
                self._request_tables_refresh(open_table_by_name=table_name, force=True)
                self._show_product_modal_when_table_ready(expected_name=table_name)
                return

            self.status_label.configure(text="Falha ao criar comanda!", text_color=self.ui_config.COLORS["danger"])

        self._run_async(worker, on_done)

    def _set_table_action_busy(self, busy: bool) -> None:
        self._table_action_loading = bool(busy)
        state = "disabled" if busy else "normal"
        try:
            self.name_entry.configure(state=state)
        except Exception:
            pass
        try:
            self.comanda_entry.configure(state=state)
        except Exception:
            pass
        try:
            self.submit_btn.configure(state=state)
        except Exception:
            pass
        try:
            self.add_comanda_btn.configure(state=state)
        except Exception:
            pass

    def _run_async(self, worker: Callable[[], Dict], on_done: Callable[[Dict], None]) -> None:
        def _runner():
            try:
                result = worker()
            except Exception as exc:
                logging.exception("Falha em tarefa assíncrona no painel de mesas")
                result = {"success": False, "error": str(exc)}
            def _apply():
                if self.winfo_exists():
                    on_done(result or {})
            self.after(0, _apply)
        threading.Thread(target=_runner, daemon=True).start()

    def _tables_min_refresh_interval(self) -> float:
        try:
            return max(0.25, float(os.environ.get("TABLES_UI_REFRESH_MIN_SECONDS", "1.0")))
        except Exception:
            return 1.0

    def _request_tables_refresh(
        self,
        open_table_by_name: Optional[str] = None,
        delay_ms: int = 180,
        force: bool = False,
    ) -> None:
        if open_table_by_name:
            self._pending_open_table_by_name = open_table_by_name

        if force:
            if self._tables_refresh_job:
                try:
                    self.after_cancel(self._tables_refresh_job)
                except Exception:
                    pass
                self._tables_refresh_job = None
            self.load_tables()
            return

        if self._tables_refresh_job:
            try:
                self.after_cancel(self._tables_refresh_job)
            except Exception:
                pass
        self._tables_refresh_job = self.after(max(60, int(delay_ms)), self._perform_scheduled_tables_refresh)

    def _perform_scheduled_tables_refresh(self) -> None:
        self._tables_refresh_job = None
        self.load_tables()

    def _get_available_tables_for_actions(self) -> List[Dict]:
        if self._tables_cache:
            return [dict(t) for t in self._tables_cache]
        try:
            tables = self.api_client.get_tables() or []
            if isinstance(tables, list):
                self._tables_cache = [dict(t) for t in tables]
                self._tables_last_load_at = time.monotonic()
            return tables
        except Exception:
            return []

    def _upsert_table_cache_entry(self, table: Dict) -> None:
        if not isinstance(table, dict):
            return
        table_id = table.get("id")
        if not table_id:
            return
        self._tables_cache = [t for t in self._tables_cache if t.get("id") != table_id]
        self._tables_cache.append(dict(table))
        self._tables_last_load_at = time.monotonic()

    def _remove_table_cache_entry(self, table_id: Optional[str]) -> None:
        if not table_id:
            return
        self._tables_cache = [t for t in self._tables_cache if t.get("id") != table_id]
        self._tables_last_load_at = time.monotonic()

    def _render_tables_from_local_cache(self, open_table_by_name: Optional[str] = None) -> None:
        if self._tables_loading:
            return
        if not self._tables_cache:
            self._request_tables_refresh(open_table_by_name=open_table_by_name, delay_ms=140)
            return
        self._render_tables(list(self._tables_cache), open_table_by_name=open_table_by_name)

    def _show_product_modal_when_table_ready(self, expected_name: str, retries: int = 25) -> None:
        if not self.winfo_exists():
            return
        selected_name = None
        try:
            selected_name = (self.selected_table or {}).get("name")
        except Exception:
            selected_name = None

        if selected_name == expected_name:
            self.show_product_modal()
            return

        if retries <= 0:
            # fallback: garante abertura da mesa e tenta novamente
            self._request_tables_refresh(open_table_by_name=expected_name, force=True)
            return

        self.after(120, lambda: self._show_product_modal_when_table_ready(expected_name, retries - 1))

    def _select_other_table(self, title: str, prompt_action: str) -> Optional[Dict]:
        if not self.selected_table:
            return None

        tables = self._get_available_tables_for_actions()
        if not tables:
            messagebox.showerror("Erro", "Falha ao carregar mesas.", parent=self)
            return None

        current_id = self.selected_table.get("id")
        candidates = [t for t in tables if t.get("id") != current_id]
        if not candidates:
            messagebox.showinfo("Mesas", "Não há outra mesa disponível para esta operação.", parent=self)
            return None

        names = [str(t.get("name", "")).strip() for t in candidates if str(t.get("name", "")).strip()]
        names = sorted(set(names), key=lambda n: n.lower())
        sample = ", ".join(names[:8])
        hint = f"{prompt_action}\n\nMesas disponíveis: {sample}"
        if len(names) > 8:
            hint += "..."

        target_name = simpledialog.askstring(title, hint, parent=self)
        if not target_name:
            return None
        target_name = target_name.strip().lower()

        target_table = next((t for t in candidates if str(t.get("name", "")).strip().lower() == target_name), None)
        if not target_table:
            messagebox.showwarning("Mesa não encontrada", "Digite o nome exato da mesa de destino.", parent=self)
            return None
        return target_table

    def transfer_selected_item_to_table(self) -> None:
        """Transfere item selecionado da mesa atual para outra mesa."""
        if not self.selected_table or not self.current_order:
            messagebox.showwarning("Aviso", "Selecione uma mesa com itens para transferir.", parent=self)
            return

        selected = self.order_tree.selection() if getattr(self, "order_tree", None) else ()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione um item na lista para transferir.", parent=self)
            return

        try:
            item_index = self.order_tree.index(selected[0])
            source_item = self.current_order[item_index]
        except Exception:
            messagebox.showwarning("Aviso", "Não foi possível identificar o item selecionado.", parent=self)
            return

        target_table = self._select_other_table(
            "Transferir Item",
            "Informe o nome da mesa de destino para transferir o item selecionado.",
        )
        if not target_table:
            return

        max_qty = int(float(source_item.get("quantity", 0) or 0))
        if max_qty <= 0:
            messagebox.showwarning("Aviso", "Quantidade inválida para transferência.", parent=self)
            return

        qty = simpledialog.askinteger(
            "Quantidade",
            f"Quantidade a transferir de '{source_item.get('name', 'Item')}':",
            parent=self,
            minvalue=1,
            maxvalue=max_qty,
        )
        if not qty:
            return

        item_key = source_item.get("id_in_order") or source_item.get("id") or source_item.get("productId")
        if not item_key:
            messagebox.showerror("Erro", "Item sem identificador para transferência.", parent=self)
            return

        self.status_label.configure(text="Transferindo item entre mesas...", text_color=self.ui_config.COLORS["dark"])
        self._set_table_action_busy(True)

        def worker():
            return self.api_client.transfer_table_item(
                self.selected_table.get("id"),
                target_table.get("id"),
                item_key,
                qty,
            ) or {}

        def on_done(result):
            self._set_table_action_busy(False)
            if not self.winfo_exists():
                return
            if not isinstance(result, dict) or not result.get("success"):
                err = result.get("error") if isinstance(result, dict) else "Falha na transferência."
                messagebox.showerror("Erro", str(err), parent=self)
                self.status_label.configure(text="Falha ao transferir item.", text_color=self.ui_config.COLORS["danger"])
                return

            source_table = result.get("sourceTable") or {}
            self.selected_table = source_table or self.selected_table
            self.current_order = list((source_table or {}).get("currentOrder") or [])
            target_table_res = result.get("targetTable") or {}
            if source_table:
                self._upsert_table_cache_entry(source_table)
            if target_table_res:
                self._upsert_table_cache_entry(target_table_res)
            self.update_sidebar()
            self._render_tables_from_local_cache()
            self.status_label.configure(text="Item transferido com sucesso!", text_color=self.ui_config.COLORS["success"])

        self._run_async(worker, on_done)

    def merge_current_table_with_other(self) -> None:
        """Une a mesa atual com outra mesa de destino."""
        if not self.selected_table:
            messagebox.showwarning("Aviso", "Selecione uma mesa para unir.", parent=self)
            return

        target_table = self._select_other_table(
            "Unir Mesas",
            "Informe o nome da mesa de destino. Os itens da mesa atual serão movidos para ela.",
        )
        if not target_table:
            return

        if not messagebox.askyesno(
            "Confirmar união",
            f"Unir mesa '{self.selected_table.get('name')}' na mesa '{target_table.get('name')}'?",
            parent=self,
        ):
            return

        self.status_label.configure(text="Unindo mesas...", text_color=self.ui_config.COLORS["dark"])
        self._set_table_action_busy(True)

        def worker():
            return self.api_client.merge_tables(
                self.selected_table.get("id"),
                target_table.get("id"),
            ) or {}

        def on_done(result):
            self._set_table_action_busy(False)
            if not self.winfo_exists():
                return
            if not isinstance(result, dict) or not result.get("success"):
                err = result.get("error") if isinstance(result, dict) else "Falha ao unir mesas."
                messagebox.showerror("Erro", str(err), parent=self)
                self.status_label.configure(text="Falha ao unir mesas.", text_color=self.ui_config.COLORS["danger"])
                return

            source_table_res = result.get("sourceTable") or {}
            target_table_res = result.get("targetTable") or {}
            if source_table_res:
                self._upsert_table_cache_entry(source_table_res)
            if target_table_res:
                self._upsert_table_cache_entry(target_table_res)

            self.status_label.configure(text="Mesas unidas com sucesso!", text_color=self.ui_config.COLORS["success"])
            self.close_sidebar()
            target_name = (target_table_res or {}).get("name") or target_table.get("name")
            self._render_tables_from_local_cache(open_table_by_name=target_name)

        self._run_async(worker, on_done)

    def split_bill_by_people(self) -> None:
        """Gera divisão da conta por pessoas e grava histórico na mesa."""
        if not self.selected_table or not self.current_order:
            messagebox.showwarning("Aviso", "A mesa está vazia para dividir a conta.", parent=self)
            return

        people_count = simpledialog.askinteger(
            "Dividir conta",
            "Em quantas pessoas deseja dividir?",
            parent=self,
            minvalue=2,
            maxvalue=50,
        )
        if not people_count:
            return

        self.status_label.configure(text="Gerando divisão por pessoas...", text_color=self.ui_config.COLORS["dark"])
        self._set_table_action_busy(True)

        def worker():
            return self.api_client.split_table_bill(self.selected_table.get("id"), people_count) or {}

        def on_done(result):
            self._set_table_action_busy(False)
            if not self.winfo_exists():
                return
            if not isinstance(result, dict) or not result.get("success"):
                err = result.get("error") if isinstance(result, dict) else "Falha ao dividir conta."
                messagebox.showerror("Erro", str(err), parent=self)
                self.status_label.configure(text="Falha ao dividir conta.", text_color=self.ui_config.COLORS["danger"])
                return

            split = result.get("split") or {}
            amounts = split.get("amounts") or []
            preview = "\n".join([f"Pessoa {i+1}: R$ {float(v):.2f}" for i, v in enumerate(amounts)])
            messagebox.showinfo(
                "Divisão gerada",
                f"Conta dividida em {split.get('peopleCount', people_count)} pessoas.\n\n{preview}",
                parent=self,
            )
            self.status_label.configure(text="Divisão por pessoas registrada.", text_color=self.ui_config.COLORS["success"])

        self._run_async(worker, on_done)

    def load_tables(self, open_table_by_name: Optional[str] = None) -> None:
        """Load and display all tables without blocking UI."""
        if open_table_by_name:
            self._pending_open_table_by_name = open_table_by_name

        if (
            self._tables_cache
            and not self._tables_loading
            and (time.monotonic() - self._tables_last_load_at) < self._tables_min_refresh_interval()
            and not open_table_by_name
        ):
            self._render_tables(list(self._tables_cache))
            return

        if self._tables_loading:
            return
        self._tables_loading = True

        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        ctk.CTkLabel(
            self.scrollable_frame, text="Carregando mesas...", font=("Roboto", self.scale(14)),
            text_color=self.ui_config.COLORS["dark"]
        ).pack(fill="x", pady=self.scale(20))

        def worker():
            error = None
            tables = []
            try:
                tables = self.api_client.get_tables() or []
            except Exception as exc:
                error = exc

            def apply_result():
                self._tables_loading = False
                if not self.winfo_exists():
                    return
                target_table_to_open = self._pending_open_table_by_name
                self._pending_open_table_by_name = None
                if error is not None and not self._tables_cache:
                    logging.error(f"Erro ao carregar mesas: {error}")
                    messagebox.showerror("Erro de Rede", f"Falha ao carregar mesas: {error}", parent=self)
                if isinstance(tables, list) and tables:
                    self._tables_cache = [dict(t) for t in tables]
                    self._tables_last_load_at = time.monotonic()
                elif error is None:
                    self._tables_cache = []
                    self._tables_last_load_at = time.monotonic()

                tables_to_render = tables if isinstance(tables, list) and tables else list(self._tables_cache)
                self._render_tables(tables_to_render, open_table_by_name=target_table_to_open)

            self.after(0, apply_result)

        threading.Thread(target=worker, daemon=True).start()

    def _render_tables(self, tables: List[Dict], open_table_by_name: Optional[str] = None) -> None:
        """Render list of tables previously fetched from API."""
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        if not tables:
            ctk.CTkLabel(
                self.scrollable_frame, text="Nenhuma mesa cadastrada", font=("Roboto", self.scale(14)),
                text_color=self.ui_config.COLORS["dark"]
            ).pack(fill="x", pady=self.scale(20))
            return

        table_to_open_object = None

        free_tables = [t for t in tables if t.get("status") == "livre"]
        busy_tables = [t for t in tables if t.get("status") != "livre"]

        if busy_tables:
            ctk.CTkLabel(
                self.scrollable_frame, text="Mesas em Atendimento", font=("Roboto", self.scale(14), "bold"),
                text_color=self.ui_config.COLORS["dark"]
            ).pack(anchor="w", pady=self.scale(10))
            self._render_tables_grid(self.scrollable_frame, busy_tables, is_busy=True)

        if free_tables:
            ctk.CTkLabel(
                self.scrollable_frame, text="Mesas Livres", font=("Roboto", self.scale(14), "bold"),
                text_color=self.ui_config.COLORS["dark"]
            ).pack(anchor="w", pady=self.scale(10))
            # render as grid
            table_to_open_object = self._render_tables_grid(
                self.scrollable_frame, free_tables, is_busy=False, open_table_by_name=open_table_by_name
            ) or table_to_open_object

        # Abre a mesa encontrada após a renderização da lista
        if table_to_open_object:
            self.open_table(table_to_open_object)

    def _create_table_card_widget(self, parent: tk.Frame, table: Dict, is_busy: bool = False) -> tk.Frame:
        """Create and return a card frame for a table without packing it.
        Caller is responsible for grid/pack placement.
        """
        card_bg = self.ui_config.COLORS["card"]
        status_color = self.ui_config.COLORS["accent"] if is_busy else self.ui_config.COLORS["success"]
        status_text = "Em Atendimento" if is_busy else "Livre"

        card_frame = ctk.CTkFrame(parent, fg_color=card_bg, corner_radius=8, border_width=1, border_color="#E5E7EB")

        inner_frame = ctk.CTkFrame(card_frame, fg_color=card_bg)
        inner_frame.pack(fill="both", expand=True, padx=self.scale(15), pady=self.scale(10))

        info_frame = ctk.CTkFrame(inner_frame, fg_color=card_bg)
        info_frame.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            info_frame, text=table.get("name", "Sem Nome"), font=("Roboto", self.scale(14), "bold"),
            text_color=self.ui_config.COLORS["dark"]
        ).pack(anchor="w", pady=(0, self.scale(5)))
        ctk.CTkLabel(
            info_frame, text=f"Status: {status_text}", font=("Roboto", self.base_font_size - 1),
            text_color=status_color
        ).pack(anchor="w", pady=(0, self.scale(5)))
        if is_busy and table.get("currentOrder"):
            ctk.CTkLabel(
                info_frame, text=f"Itens: {len(table.get('currentOrder', []))}", font=("Roboto", self.base_font_size - 1),
                text_color=self.ui_config.COLORS["text"]
            ).pack(anchor="w", pady=(0, self.scale(5)))

        open_btn = self.widget_factory.create_button(
            inner_frame, "Abrir", lambda: self.open_table(table),
            self.ui_config.COLORS["primary"], self.ui_config.COLORS["text_light"]
        )
        open_btn.pack(side="right", padx=self.scale(10))
        self.widget_factory.add_tooltip(open_btn, "Abrir detalhes da mesa")
        return card_frame

    def _render_tables_grid(
        self,
        parent: tk.Frame,
        tables: List[Dict],
        is_busy: bool,
        open_table_by_name: Optional[str] = None,
    ) -> Optional[Dict]:
        """Render tables as a responsive grid and return the table dict to open, if matched."""
        section = ctk.CTkFrame(parent, fg_color=self.ui_config.COLORS["light"])
        section.pack(fill="x")
        # Determine columns based on available width
        try:
            avail = max(1, self.tables_frame.winfo_width())
        except Exception:
            avail = self.screen_width or 1024
        desired = max(320, int(360 * self.scale_factor))
        cols = max(2, min(6, avail // (desired + self.scale(20))))
        for c in range(cols):
            section.grid_columnconfigure(c, weight=1)

        to_open = None
        for i, table in enumerate(tables):
            card = self._create_table_card_widget(section, table, is_busy=is_busy)
            r, c = divmod(i, cols)
            card.grid(row=r, column=c, sticky="nsew", padx=self.scale(8), pady=self.scale(6))
            if open_table_by_name and table.get("name") == open_table_by_name:
                to_open = table
        return to_open

    def open_table(self, table: Dict) -> None:
        """Open a table's details inside a modal window."""
        self.selected_table = table
        self.current_order = table.get("currentOrder", [])

        # Limpa dados de pagamentos agregados se abrir uma nova mesa
        table_id = self.selected_table['id']
        if table_id not in self.aggregated_payments:
            self.aggregated_payments[table_id] = []
            self.aggregated_items[table_id] = []

        self.ensure_table_window()
        window = getattr(self, "table_window", None)
        if window:
            try:
                window.deiconify()
                window.lift()
                window.focus_force()
            except Exception:
                pass
        self.update_idletasks()
        self.update_sidebar()

    def update_sidebar(self) -> None:
        """Update the modal window with the selected table's details."""
        if not self.selected_table or not getattr(self, "order_tree", None):
            return
        status_text = self.selected_table["status"].capitalize()
        status_color = self.ui_config.COLORS["accent"] if status_text == "Em atendimento" else self.ui_config.COLORS["success"]
        self.table_info_label.configure(
            text=f"Mesa: {self.selected_table.get('name')} | Status: {status_text}",
            text_color=status_color
        )

        for item in self.order_tree.get_children():
            self.order_tree.delete(item)
        total = 0
        for i, item in enumerate(self.current_order):
            subtotal = item["price"] * item["quantity"]
            total += subtotal
            self.order_tree.insert(
                "", tk.END, values=(
                    item["name"], item["quantity"], f"R$ {item['price']:.2f}", f"R$ {subtotal:.2f}", "Remover"
                ), tags=("oddrow" if i % 2 else "evenrow")
            )
        self.order_tree.tag_configure("oddrow", background="#F3F4F6")
        self.order_tree.tag_configure("evenrow", background=self.ui_config.COLORS["card"])
        self.total_label.configure(text=f"Total: R$ {total:.2f}")

    def add_product(self) -> None:
        """Show the product selection modal."""
        if not self.selected_table:
            messagebox.showwarning("Aviso", "Selecione uma mesa primeiro!")
            return
        self.show_product_modal()

    def refresh_product_cache(self, on_done: Optional[Callable[[], None]] = None) -> None:
        """
        Busca os produtos da API, ordena alfabeticamente e os armazena no cache local.
        """
        if self._products_loading:
            return
        self._products_loading = True

        def worker():
            error = None
            products = []
            try:
                # use_cache=False garante atualização imediata mesmo com alterações em outro dispositivo.
                products = self.api_client.get_products(use_cache=False) or []
                if products:
                    products.sort(key=lambda p: p.get('name', '').lower())
            except Exception as e:
                error = e

            def apply_result():
                self._products_loading = False
                if not self.winfo_exists():
                    return
                if error is not None:
                    self.all_products_cache = []
                    logging.error(f"Erro ao buscar produtos para o cache: {error}")
                    messagebox.showerror("Erro de Rede", f"Falha ao conectar com o servidor: {error}", parent=self)
                    return
                self.all_products_cache = products
                if on_done:
                    on_done()

            self.after(0, apply_result)

        threading.Thread(target=worker, daemon=True).start()

    def on_search_key_press(self, event=None) -> None:
        if self.debounce_job:
            self.after_cancel(self.debounce_job)
        self.debounce_job = self.after(300, self.search_products)

    def populate_product_tree(self, products_to_display: List[Dict]) -> None:
        """Limpa e preenche a árvore de produtos, agora lidando com tipos de produto."""
        for item in self.product_tree.get_children():
            self.product_tree.delete(item)
        if not products_to_display:
            return

        for product in products_to_display:
            display_name = product.get("name", "Produto sem nome")

            if product.get('productType') == 'variable' and 'prices' in product:
                try:
                    min_price = min(product.get('prices', {}).values())
                    display_price = f"A partir de R$ {min_price:.2f}"
                except (ValueError, TypeError):
                    display_price = "(Vários Preços)"
            else:
                display_price = f"R$ {product.get('price', 0.0):.2f}"

            self.product_tree.insert("", tk.END, values=(display_name, display_price), tags=(product["id"],))

    def search_products(self) -> None:
        if self.all_products_cache is None:
            logging.warning("Cache de produtos não carregado. O cache deveria ter sido preenchido ao abrir o modal.")
            return

        query = self.search_entry.get().strip().lower()

        if not query:
            filtered_products = self.all_products_cache
        else:
            filtered_products = [
                prod for prod in self.all_products_cache
                if query in prod["name"].lower()
            ]

        self.populate_product_tree(filtered_products)

    def confirm_product(self) -> None:
        """Confirma a adição de um produto, agora com lógica para variações."""
        try:
            selected = self.product_tree.selection()
            if not selected:
                messagebox.showwarning("Aviso", "Selecione um produto!", parent=self)
                return

            product_id = self.product_tree.item(selected[0], "tags")[0]
            product = next((p for p in self.all_products_cache if p["id"] == product_id), None)

            if not product:
                messagebox.showerror("Erro", "Produto não encontrado no cache!", parent=self)
                return

            quantity = int(self.quantity_entry.get().strip())
            if quantity <= 0: raise ValueError("Quantidade deve ser positiva")

            item_to_add = None
            if product.get('productType') == 'variable':
                size_group = self.api_client.get_size_group_by_id(product.get('sizeGroupId'))
                if not size_group:
                    messagebox.showerror("Erro", "Não foi possível encontrar o modelo de tamanhos para este produto.", parent=self)
                    return

                dialog = SelectSizeDialog(self, product, size_group)
                selected_size = dialog.selected_size_abbr

                if selected_size:
                    price = product['prices'].get(selected_size, 0.0)
                    size_name = size_group.get('sizes', {}).get(selected_size, selected_size)
                    name = f"{product['name']} ({size_name})"
                    item_id_in_order = f"{product['id']}_{selected_size}"
                    item_to_add = {
                        "id_in_order": item_id_in_order,
                        "id": item_id_in_order,
                        "productId": product["id"],
                        "name": name,
                        "price": price,
                        "quantity": quantity,
                        "subtotal": price * quantity,
                        "size": selected_size,
                        "sizeName": size_name,
                    }
                else:
                    return # Usuário cancelou
            else:
                price = product.get('price', 0.0)
                name = product['name']
                item_id_in_order = product['id']
                item_to_add = {
                    "id_in_order": item_id_in_order,
                    "id": item_id_in_order,
                    "productId": product["id"],
                    "name": name,
                    "price": price,
                    "quantity": quantity,
                    "subtotal": price * quantity,
                }

            if item_to_add:
                # --- LÓGICA DE ATUALIZAÇÃO DE ITEM EXISTENTE (CORRIGIDA) ---
                existing_item = None
                for item in self.current_order:
                    # Checa pelo novo ID, senão usa o ID antigo para compatibilidade
                    item_key = item.get("id_in_order") or item.get("productId")
                    if item_key == item_to_add["id_in_order"]:
                        existing_item = item
                        break

                if existing_item:
                    existing_item["quantity"] += item_to_add["quantity"]
                else:
                    self.current_order.append(item_to_add)

                success = self.api_client.update_table(self.selected_table["id"], {"status": "em atendimento", "currentOrder": self.current_order})
                if not success:
                    # Reverte a alteração se a API falhar
                    if existing_item:
                        existing_item["quantity"] -= item_to_add["quantity"]
                    else:
                        self.current_order.pop()
                    messagebox.showerror("Erro", "Falha ao atualizar a mesa!", parent=self)
                    return

                self.selected_table["status"] = "em atendimento"
                self.selected_table["currentOrder"] = self.current_order
                self.hide_product_modal()
                self.update_sidebar()
                self._upsert_table_cache_entry(self.selected_table)
                self._render_tables_from_local_cache()

        except ValueError:
            messagebox.showwarning("Aviso", "Quantidade inválida!", parent=self)
        except Exception as e:
            logging.error(f"Erro ao adicionar produto: {str(e)}")
            messagebox.showerror("Erro", f"Erro ao adicionar produto: {str(e)}", parent=self)

    def handle_tree_click(self, event) -> None:
        """Handle clicks on the order treeview."""
        item = self.order_tree.identify_row(event.y)
        if not item:
            return
        self.order_tree.selection_set(item)
        col = self.order_tree.identify_column(event.x)
        if col == '#5':  # Remove column
            self.remove_item()
        else:
            self.edit_item()

    def edit_item(self) -> None:
        """Open a dialog to edit a selected order item."""
        selected = self.order_tree.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione um item para editar!")
            return
        item_index = self.order_tree.index(selected[0])
        item = self.current_order[item_index]
        EditItemDialog(self, item, lambda qty: self.confirm_edit(item_index, qty))

    def confirm_edit(self, item_index: int, new_quantity: int) -> None:
        """Confirm editing an order item."""
        self.current_order[item_index]["quantity"] = new_quantity
        self.current_order[item_index]["subtotal"] = self.current_order[item_index]["price"] * new_quantity
        success = self.api_client.update_table(self.selected_table["id"], {
            "name": self.selected_table["name"],
            "status": "em atendimento",
            "currentOrder": self.current_order
        })
        if not success:
            messagebox.showerror("Erro", "Falha ao atualizar a mesa!", parent=self)
            return
        self.selected_table["currentOrder"] = self.current_order
        self.update_sidebar()
        self._upsert_table_cache_entry(self.selected_table)
        self._render_tables_from_local_cache()

    def remove_item(self) -> None:
        """Remove a selected item from the order."""
        selected = self.order_tree.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione um item para remover!")
            return
        item_index = self.order_tree.index(selected[0])

        self.current_order.pop(item_index)
        new_status = "em atendimento" if self.current_order else "livre"
        self.api_client.update_table(self.selected_table["id"], {
            "name": self.selected_table["name"],
            "status": new_status,
            "currentOrder": self.current_order
        })
        self.selected_table["status"] = new_status
        self.selected_table["currentOrder"] = self.current_order
        self.update_sidebar()
        self._upsert_table_cache_entry(self.selected_table)
        self._render_tables_from_local_cache()

    def delete_table(self) -> None:
        """Delete the selected table."""
        if not self.selected_table:
            messagebox.showwarning("Aviso", "Nenhuma mesa selecionada!")
            return
        warning_msg = f"Deseja excluir a mesa '{self.selected_table['name']}'?"
        if self.current_order:
            warning_msg += " Isso descartará o pedido em andamento."
        if messagebox.askyesno("Confirmar", warning_msg, icon="warning"):
            if self.api_client.delete_table(self.selected_table["id"]):
                messagebox.showinfo("Sucesso", "Mesa excluída com sucesso!")
                self._remove_table_cache_entry(self.selected_table.get("id"))
                self.close_sidebar()
                self._render_tables_from_local_cache()
            else:
                messagebox.showerror("Erro", "Falha ao excluir a mesa!")

    def finalize_sale(self) -> None:
        """Finalize the sale for the selected table (paying all items at once)."""
        if not self.selected_table or not self.current_order:
            messagebox.showwarning("Aviso", "Nenhuma mesa selecionada ou comanda vazia!")
            return

        total_final = sum(item["price"] * item["quantity"] for item in self.current_order)
        dialog = SplitPaymentDialog(self, total_final)
        dialog_result = dialog.result

        if not dialog_result:
            return # Pagamento cancelado

        all_items_for_sale = self.current_order + self.aggregated_items.get(self.selected_table['id'], [])
        all_payments_for_sale = dialog_result['payments'] + self.aggregated_payments.get(self.selected_table['id'], [])
        observation = dialog_result['observation']

        self._process_and_save_sale(all_items_for_sale, all_payments_for_sale, observation)

    def print_table_receipt(self) -> None:
        """Imprime um recibo (pré-conta) da mesa atual sem finalizar a mesa."""
        if not self.selected_table:
            messagebox.showwarning("Aviso", "Selecione uma mesa primeiro!", parent=self)
            return
        items = list(self.current_order or [])
        if not items:
            messagebox.showinfo("Pré-conta", "A mesa não possui itens para imprimir.", parent=self)
            return

        try:
            subtotal = sum(float(i.get("price", 0)) * float(i.get("quantity", 0)) for i in items)
        except Exception:
            subtotal = 0.0

        sale_data = {
            "saleNumber": f"PRE-{str(datetime.now().timestamp()).replace('.', '')}",
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "subtotal": float(subtotal),
            "discount": 0.0,
            "surcharge": 0.0,
            "total": float(subtotal),
            "userId": self.pdv_instance.user.get("userId", "unknown") if getattr(self.pdv_instance, 'user', None) else "unknown",
            "paymentMethods": [],
            "observation": "",
            "preAccount": True,
            "items": [
                {
                    "name": str(i.get("name", "")),
                    "quantity": int(i.get("quantity", 0)),
                    "price": float(i.get("price", 0.0)),
                    "subtotal": float(i.get("price", 0.0)) * float(i.get("quantity", 0)),
                    "productId": i.get("productId", "")
                }
                for i in items
            ],
            "vendor": self.pdv_instance.vendor_var.get() if hasattr(self.pdv_instance, "vendor_var") else "N/A",
            "vendorId": self.pdv_instance.vendor_mapping.get(self.pdv_instance.vendor_var.get(), "") if hasattr(self.pdv_instance, "vendor_mapping") else "",
            "tableId": self.selected_table.get('id'),
            "customerName": f"Mesa {self.selected_table.get('name', '')}",
            "customerId": None,
        }

        try:
            establishment_data = self.api_client.get_establishment_info() or {"tradeName": "Smart Point PDV"}
        except Exception:
            establishment_data = {"tradeName": "Smart Point PDV"}

        try:
            self.pdv_instance.print_receipt(sale_data, establishment_data, signature_path=None)
            messagebox.showinfo("Pré-conta", "Pré-conta enviada para a impressora.", parent=self)
        except Exception as e:
            logging.error(f"Falha ao imprimir pré-conta: {e}")
            messagebox.showerror("Erro", f"Não foi possível imprimir a pré-conta: {e}", parent=self)

    def start_partial_payment(self) -> None:
        """Initiates the partial payment flow by item."""
        if not self.selected_table or not self.current_order:
            messagebox.showwarning("Aviso", "Nenhuma mesa selecionada ou comanda vazia!")
            return

        dialog = SplitByItemDialog(self, self.current_order)
        split_result = dialog.result_data

        if not split_result:
            return # Usuário cancelou a seleção de itens

        items_to_pay = split_result['items_to_pay']
        remaining_order = split_result['remaining_order']

        subtotal_to_pay = sum(item["price"] * item["quantity"] for item in items_to_pay)

        payment_dialog = SplitPaymentDialog(self, subtotal_to_pay)
        payment_result = payment_dialog.result

        if not payment_result:
            return # Usuário cancelou o pagamento

        table_id = self.selected_table['id']
        self.aggregated_items[table_id].extend(items_to_pay)
        self.aggregated_payments[table_id].extend(payment_result['payments'])

        if not remaining_order: # Se a mesa ficou vazia, finaliza a venda completa
            self._process_and_save_sale(
                self.aggregated_items[table_id],
                self.aggregated_payments[table_id],
                payment_result.get('observation', 'Venda finalizada em partes.')
            )
        else: # Se ainda restam itens, apenas atualiza a mesa
            new_status = "em atendimento"
            update_success = self.api_client.update_table(table_id, {
                "name": self.selected_table["name"],
                "status": new_status,
                "currentOrder": remaining_order
            })
            if update_success:
                messagebox.showinfo("Sucesso", "Pagamento parcial realizado com sucesso! A mesa foi atualizada.", parent=self)
                self.current_order = remaining_order
                self.selected_table["currentOrder"] = remaining_order
                self.update_sidebar()
                self._upsert_table_cache_entry(self.selected_table)
                self._render_tables_from_local_cache()
            else:
                # Reverter agregação se a API falhar
                self.aggregated_items[table_id] = self.aggregated_items[table_id][:-len(items_to_pay)]
                self.aggregated_payments[table_id] = self.aggregated_payments[table_id][:-len(payment_result['payments'])]
                messagebox.showerror("Erro", "Não foi possível atualizar a mesa após o pagamento parcial.", parent=self)

    def _process_and_save_sale(self, items_for_sale, payments_for_sale, observation):
        """Central method to process and save the final sale."""
        table_id = self.selected_table['id']

        subtotal = sum(item["price"] * item["quantity"] for item in items_for_sale)
        total_final = sum(p['amount'] for p in payments_for_sale)

        # Lógica de assinatura para FIADO
        is_fiado = any(p['method'] == 'FIADO' for p in payments_for_sale)
        signature_image_path, signature_url = None, None
        if is_fiado:
            if not self.pdv_instance.current_customer_id:
                messagebox.showerror("Cliente Não Selecionado", "Para vendas 'Fiado', selecione um cliente na tela principal do PDV.", parent=self)
                return
            signature_dialog = SignatureDialog(self)
            self.wait_window(signature_dialog)
            signature_image_path = signature_dialog.signature_path
            if signature_image_path:
                try:
                    upload_response = self.api_client.upload_image(file_path=signature_image_path, folder_name='signatures')
                    if upload_response and upload_response.get('secure_url'):
                        signature_url = upload_response.get('secure_url')
                except Exception as e:
                    logging.error(f"Falha ao enviar assinatura: {e}")
                    messagebox.showwarning("Erro de Upload", f"Ocorreu um erro ao enviar a assinatura: {e}", parent=self)

        # Construção dos dados da venda
        sale_data = {
            "saleNumber": str(datetime.now().timestamp()).replace('.', ''),
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "subtotal": float(subtotal), "discount": 0.0, "surcharge": 0.0,
            "total": float(total_final),
            "userId": self.pdv_instance.user.get("userId", "unknown"),
            "paymentMethods": payments_for_sale,
            "observation": observation,
            "items": [{"name": i["name"], "quantity": i["quantity"], "price": float(i["price"]),
                       "subtotal": float(i["price"] * i["quantity"]), "productId": i.get("productId", ""),
                       "id": i.get("id_in_order") or i.get("id") or i.get("productId", ""),
                       "size": i.get("size"), "sizeName": i.get("sizeName")} for i in items_for_sale],
            "vendor": self.pdv_instance.vendor_var.get() if hasattr(self.pdv_instance, "vendor_var") else "N/A",
            "vendorId": self.pdv_instance.vendor_mapping.get(self.pdv_instance.vendor_var.get(), "") if hasattr(self.pdv_instance, "vendor_mapping") else "",
            "tableId": table_id,
            "customerName": self.pdv_instance.current_customer_name if self.pdv_instance.current_customer_id else "Mesa " + self.selected_table["name"],
            "customerId": self.pdv_instance.current_customer_id,
            "signatureUrl": signature_url
        }

        # Salva dívida se for fiado
        if is_fiado:
            fiado_payment = next((p for p in payments_for_sale if p['method'] == 'FIADO'), None)
            if fiado_payment and sale_data["customerId"]:
                debt_data = {"saleId": sale_data["saleNumber"], "customerId": sale_data["customerId"], "customerName": sale_data["customerName"],
                             "total": fiado_payment['amount'], "userId": sale_data["userId"], "date": sale_data["date"]}
                if not self.api_client.save_debt(debt_data):
                    messagebox.showwarning("Erro Fiado", "A venda foi salva, mas ocorreu um erro ao registrar a dívida.", parent=self)
            else:
                messagebox.showerror("Erro", "Erro ao processar Fiado: Cliente ou valor não encontrado.", parent=self)
                return

        # Salva a venda e deleta a mesa
        if self.api_client.save_sale(sale_data):
            if self.api_client.delete_table(table_id):
                logging.info(f"Mesa {table_id} excluída com sucesso")
                self.pdv_instance.counter += 1
                establishment_data = self.api_client.get_establishment_info() or {"tradeName": "Smart Point PDV"}
                self.pdv_instance.print_receipt(sale_data, establishment_data, signature_path=signature_image_path)
                messagebox.showinfo("Sucesso", "Venda finalizada e mesa liberada com sucesso!")
                self._remove_table_cache_entry(table_id)
                self.close_sidebar()
                self._render_tables_from_local_cache()
            else:
                messagebox.showwarning("Aviso", "Venda finalizada, mas falha ao excluir a mesa! Por favor, remova-a manualmente.", parent=self)
                self._request_tables_refresh()
        else:
            messagebox.showerror("Erro", "Falha ao salvar a venda final!", parent=self)

        # Limpa os dados agregados
        if table_id in self.aggregated_items: del self.aggregated_items[table_id]
        if table_id in self.aggregated_payments: del self.aggregated_payments[table_id]


    def close_sidebar(self) -> None:
        """Close the table details modal and clean transient state."""
        if self.selected_table:
            table_id = self.selected_table['id']
            if table_id in self.aggregated_items:
                del self.aggregated_items[table_id]
            if table_id in self.aggregated_payments:
                del self.aggregated_payments[table_id]

        window = getattr(self, "table_window", None)
        if window and window.winfo_exists():
            try:
                window.destroy()
            except Exception:
                pass
        self.table_window = None
        self.table_info_label = None
        self.order_tree = None
        self.total_label = None
        self.selected_table = None
        self.current_order = []

    def _on_destroy(self, event=None) -> None:
        if event is not None and event.widget is not self:
            return
        if self._tables_refresh_job:
            try:
                self.after_cancel(self._tables_refresh_job)
            except Exception:
                pass
            self._tables_refresh_job = None
        if self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except Exception:
                pass
            self._resize_job = None
        try:
            if self._parent_configure_bind_id and self._parent_widget and self._parent_widget.winfo_exists():
                self._parent_widget.unbind("<Configure>", self._parent_configure_bind_id)
        except Exception:
            pass
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.close_sidebar()
        except Exception:
            pass

    def _on_mousewheel(self, event):
        """Processa o evento de rolagem do mouse para o canvas das mesas."""
        if event.num == 4 or event.delta > 0:
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5 or event.delta < 0:
            self.canvas.yview_scroll(1, "units")

class EditItemDialog(ctk.CTkToplevel):
    """Dialog for editing an order item."""
    def __init__(self, parent: TableManagementPanel, item: Dict, on_confirm: Callable[[int], None]):
        super().__init__(parent)
        self.parent = parent
        self.item = item
        self.on_confirm = on_confirm
        self.title("Editar Item")
        self.geometry(f"{parent.scale(400)}x{parent.scale(300)}")
        self.configure(fg_color=parent.ui_config.COLORS["light"])
        self.resizable(False, False)
        _prepare_modal(self, parent, width=parent.scale(400), height=parent.scale(300))
        self.setup_ui()

    def setup_ui(self) -> None:
        """Set up the edit item dialog UI."""
        header_frame = tk.Frame(self, bg=self.parent.ui_config.COLORS["secondary"])
        header_frame.pack(fill="x")
        tk.Label(
            header_frame, text="Editar Item", font=("Roboto", self.parent.scale(16), "bold"),
            bg=self.parent.ui_config.COLORS["secondary"], fg=self.parent.ui_config.COLORS["text_light"], pady=self.parent.scale(15)
        ).pack()

        content_frame = tk.Frame(self, bg=self.parent.ui_config.COLORS["card"], padx=self.parent.scale(20), pady=self.parent.scale(20))
        content_frame.pack(fill="both", expand=True)

        tk.Label(
            content_frame, text=f"Produto: {self.item['name']}", font=("Roboto", self.parent.base_font_size),
            bg=self.parent.ui_config.COLORS["card"], fg=self.parent.ui_config.COLORS["dark"]
        ).pack(anchor="w", pady=(0, self.parent.scale(10)))
        tk.Label(
            content_frame, text=f"Preço: R$ {self.item['price']:.2f}", font=("Roboto", self.parent.base_font_size),
            bg=self.parent.ui_config.COLORS["card"], fg=self.parent.ui_config.COLORS["dark"]
        ).pack(anchor="w", pady=(0, self.parent.scale(10)))
        tk.Label(
            content_frame, text="Quantidade:", font=("Roboto", self.parent.base_font_size, "bold"),
            bg=self.parent.ui_config.COLORS["card"], fg=self.parent.ui_config.COLORS["dark"]
        ).pack(anchor="w", pady=(0, self.parent.scale(5)))
        self.quantity_entry = ttk.Entry(content_frame, font=("Roboto", self.parent.base_font_size))
        self.quantity_entry.pack(fill="x", pady=self.parent.scale(5))
        self.quantity_entry.insert(0, self.item["quantity"])

        btn_frame = tk.Frame(content_frame, bg=self.parent.ui_config.COLORS["card"], pady=self.parent.scale(20))
        btn_frame.pack(fill="x")
        cancel_btn = self.parent.widget_factory.create_button(
            btn_frame, "Cancelar", self.destroy,
            "#6B7280", self.parent.ui_config.COLORS["text_light"]
        )
        cancel_btn.pack(side="left", padx=(0, self.parent.scale(10)))
        confirm_btn = self.parent.widget_factory.create_button(
            btn_frame, "Confirmar", self.confirm,
            self.parent.ui_config.COLORS["primary"], self.parent.ui_config.COLORS["text_light"]
        )
        confirm_btn.pack(side="left")

    def confirm(self) -> None:
        """Confirm the edited quantity."""
        try:
            new_quantity = int(self.quantity_entry.get().strip())
            if new_quantity <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Aviso", "Quantidade inválida!")
            return
        self.on_confirm(new_quantity)
        self.destroy()
