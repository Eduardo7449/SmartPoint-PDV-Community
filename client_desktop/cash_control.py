import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from api_client import ApiClient

import customtkinter as ctk

# --- Custom Modal Dialog com CustomTkinter ---
class CustomModalDialog(ctk.CTkToplevel):
    def __init__(self, parent, title=None, prompt=None, initialvalue=None, dialog_type='string', minvalue=None, maxvalue=None):
        super().__init__(parent)
        self.parent = parent

        # Evita flicker: cria oculto até ajustar geometria
        try:
            self.withdraw()
        except Exception:
            pass

        if title:
            self.title(title)
        else:
            self.title("Input")

        self.prompt = prompt
        self.initialvalue = initialvalue
        self.dialog_type = dialog_type
        self.minvalue = minvalue
        self.maxvalue = maxvalue
        self.result = None

        self.body_frame = ctk.CTkFrame(self, fg_color="#f9fafb")
        self.create_widgets()
        self.body_frame.pack(padx=20, pady=20, fill="both", expand=True)

        # Centraliza em relação ao parent
        try:
            self.update_idletasks()
            pw, ph = parent.winfo_width(), parent.winfo_height()
            px, py = parent.winfo_rootx(), parent.winfo_rooty()
            dw, dh = self.winfo_width(), self.winfo_height()
            if pw > 0 and ph > 0 and dw > 0 and dh > 0:
                x = px + (pw - dw) // 2
                y = py + (ph - dh) // 2
            else:
                sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
                x = (sw - dw) // 2
                y = (sh - dh) // 2
            self.geometry(f"+{int(x)}+{int(y)}")
        except Exception:
            pass

        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        try:
            self.transient(parent)
            self.grab_set()
        except Exception:
            pass
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except Exception:
            pass
        self.entry.focus_set()  # definido em create_widgets
        self.wait_window(self)

    def create_widgets(self):
        if self.prompt:
            ctk.CTkLabel(
                self.body_frame,
                text=self.prompt,
                font=("Segoe UI", 11),
                text_color="#111827",
            ).pack(pady=(0, 10), anchor="w")

        self.entry = ctk.CTkEntry(self.body_frame, width=260, font=("Segoe UI", 11))
        if self.initialvalue is not None:
            self.entry.insert(0, str(self.initialvalue))
        self.entry.pack(pady=(0, 15))

        button_frame = ctk.CTkFrame(self.body_frame, fg_color="#f9fafb")
        button_frame.pack()

        self.ok_button = ctk.CTkButton(
            button_frame,
            text="OK",
            command=self._on_ok,
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            text_color="white",
            width=100,
        )
        self.ok_button.pack(side="left", padx=5)

        self.cancel_button = ctk.CTkButton(
            button_frame,
            text="Cancelar",
            command=self._on_cancel,
            fg_color="#6b7280",
            hover_color="#4b5563",
            text_color="white",
            width=100,
        )
        self.cancel_button.pack(side="left", padx=5)

        self.bind("<Return>", lambda event: self._on_ok())
        self.bind("<Escape>", lambda event: self._on_cancel())

    def _on_ok(self, event=None):
        raw_value = self.entry.get()
        if self.dialog_type == 'float':
            try:
                value = float(raw_value.replace(",", "."))
                if self.minvalue is not None and value < self.minvalue:
                    messagebox.showerror("Erro de Validação", f"O valor deve ser maior ou igual a {self.minvalue}.", parent=self)
                    return
                if self.maxvalue is not None and value > self.maxvalue:
                    messagebox.showerror("Erro de Validação", f"O valor deve ser menor ou igual a {self.maxvalue}.", parent=self)
                    return
                self.result = value
            except ValueError:
                messagebox.showerror("Erro de Validação", "Por favor, insira um número válido.", parent=self)
                return
        elif self.dialog_type == 'string':
            self.result = raw_value
        self.destroy()

    def _on_cancel(self, event=None):
        self.result = None
        self.destroy()

def ask_custom_float(parent, title, prompt, minvalue=None, initialvalue=None):
    dialog = CustomModalDialog(parent.winfo_toplevel(), title=title, prompt=prompt,
                               initialvalue=initialvalue, dialog_type='float', minvalue=minvalue)
    return dialog.result

def ask_custom_string(parent, title, prompt, initialvalue=None):
    dialog = CustomModalDialog(parent.winfo_toplevel(), title=title, prompt=prompt,
                               initialvalue=initialvalue, dialog_type='string')
    return dialog.result
# --- Fim do Custom Modal Dialog ---


# --- CLASSE CashControlPanel com CustomTkinter e timestamps ---
class CashControlPanel(ctk.CTkFrame):
    def __init__(self, parent, api_client: ApiClient, pdv_main):
        super().__init__(parent, fg_color="#f9fafb")
        self.api_client = api_client
        self.pdv_main = pdv_main
        self.current_cash = None

        # Estilo dedicado para manter as Treeviews deste painel sempre em modo claro
        style = ttk.Style(self)
        style.configure(
            "CashPanel.Treeview",
            background="white",
            fieldbackground="white",
            foreground="#111827",
            rowheight=24,
            borderwidth=0,
            relief="flat",
        )
        style.map(
            "CashPanel.Treeview",
            background=[("selected", "#2563eb")],
            foreground=[("selected", "white")],
        )
        style.configure(
            "CashPanel.Treeview.Heading",
            background="#e5e7eb",
            foreground="#111827",
            font=("Segoe UI", 10, "bold"),
        )

        self.setup_ui()
        self.check_open_cash()

    def setup_ui(self):
        # Container principal
        main = ctk.CTkFrame(self, fg_color="#f9fafb")
        main.pack(fill="both", expand=True, padx=20, pady=20)

        # Título
        ctk.CTkLabel(
            main,
            text="Controle de Caixa",
            font=("Segoe UI", 20, "bold"),
            text_color="#111827",
        ).pack(anchor="w", pady=(0, 16))

        # Card de status e ações
        status_card = ctk.CTkFrame(main, fg_color="white")
        status_card.pack(fill="x", pady=(0, 16))

        top_row = ctk.CTkFrame(status_card, fg_color="white")
        top_row.pack(fill="x", padx=16, pady=(12, 8))

        self.status_label = ctk.CTkLabel(
            top_row,
            text="Caixa Fechado",
            font=("Segoe UI", 14, "bold"),
            text_color="#dc2626",
        )
        self.status_label.pack(side="left")

        self.saldo_label = ctk.CTkLabel(
            top_row,
            text="Saldo: R$ 0,00",
            font=("Segoe UI", 14, "bold"),
            text_color="#111827",
        )
        self.saldo_label.pack(side="right")

        # Botões de ações
        actions_frame = ctk.CTkFrame(status_card, fg_color="white")
        actions_frame.pack(fill="x", padx=16, pady=(0, 12))

        btn_font = ("Segoe UI", 11, "bold")

        self.open_btn = ctk.CTkButton(
            actions_frame,
            text="Abrir Caixa",
            command=self.open_cash,
            fg_color="#16a34a",
            hover_color="#15803d",
            text_color="white",
            font=btn_font,
        )
        self.open_btn.pack(side="left", padx=(0, 10))

        self.close_btn = ctk.CTkButton(
            actions_frame,
            text="Fechar Caixa",
            command=self.close_cash,
            fg_color="#dc2626",
            hover_color="#b91c1c",
            text_color="white",
            font=btn_font,
            state="disabled",
        )
        self.close_btn.pack(side="left", padx=(0, 10))

        self.entry_btn = ctk.CTkButton(
            actions_frame,
            text="Registrar Entrada",
            command=self.register_entry,
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            text_color="white",
            font=btn_font,
            state="disabled",
        )
        self.entry_btn.pack(side="left", padx=(0, 10))

        self.exit_btn = ctk.CTkButton(
            actions_frame,
            text="Registrar Saída",
            command=self.register_exit,
            fg_color="#f97316",
            hover_color="#ea580c",
            text_color="white",
            font=btn_font,
            state="disabled",
        )
        self.exit_btn.pack(side="left")

        # Card para vendas por método de pagamento
        self.sales_frame = ctk.CTkFrame(main, fg_color="white")
        self.sales_frame.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(
            self.sales_frame,
            text="Vendas por Método de Pagamento",
            font=("Segoe UI", 14, "bold"),
            text_color="#111827",
        ).pack(anchor="w", pady=8, padx=16)

        self.sales_tree = ttk.Treeview(
            self.sales_frame,
            columns=("method", "amount"),
            show="headings",
            height=4,
            style="CashPanel.Treeview",
        )
        self.sales_tree.heading("method", text="Método de Pagamento")
        self.sales_tree.heading("amount", text="Total Vendido")
        self.sales_tree.column("method", width=200, anchor="w")
        self.sales_tree.column("amount", width=150, anchor="e")
        self.sales_tree.pack(fill="x", padx=16, pady=(0, 12))

        # Card de histórico de movimentações
        history_frame = ctk.CTkFrame(main, fg_color="white")
        history_frame.pack(fill="both", expand=True)

        ctk.CTkLabel(
            history_frame,
            text="Histórico de Movimentações",
            font=("Segoe UI", 14, "bold"),
            text_color="#111827",
        ).pack(anchor="w", pady=8, padx=16)

        self.history_tree = ttk.Treeview(
            history_frame,
            columns=("date", "type", "description", "amount"),
            show="headings",
            style="CashPanel.Treeview",
        )
        self.history_tree.heading("date", text="Data")
        self.history_tree.heading("type", text="Tipo")
        self.history_tree.heading("description", text="Descrição")
        self.history_tree.heading("amount", text="Valor")
        self.history_tree.column("date", width=150, anchor="center")
        self.history_tree.column("type", width=100, anchor="center")
        self.history_tree.column("description", width=200, anchor="w")
        self.history_tree.column("amount", width=100, anchor="e")
        self.history_tree.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        # Botão para histórico de caixas
        ctk.CTkButton(
            main,
            text="Ver Histórico de Caixas",
            command=self.show_cash_history,
            fg_color="#4b5563",
            hover_color="#374151",
            text_color="white",
            font=btn_font,
        ).pack(pady=(0, 4), anchor="e")

    # NOVO MÉTODO HÍBRIDO: Converte timestamps e strings de data formatadas
    def convert_to_datetime(self, date_value):
        """
        Converte um valor de data para um objeto datetime.
        Esta versão é mais robusta e lida com:
        1. Timestamps numéricos (ex: 1751659623.0)
        2. Strings de data no formato RFC 1123 (ex: "Fri, 04 Jul 2025 17:07:03 GMT")
        """
        if date_value is None:
            return None

        # Tentativa 1: Converter como se fosse um timestamp numérico
        if isinstance(date_value, (int, float)):
            try:
                return datetime.fromtimestamp(date_value)
            except (ValueError, TypeError, OSError):
                pass  # Se falhar, tenta o próximo método

        # Tentativa 2: Converter como se fosse a string de data do erro
        if isinstance(date_value, str):
            try:
                # O formato "%a, %d %b %Y %H:%M:%S %Z" corresponde exatamente a "Fri, 04 Jul 2025 17:07:03 GMT"
                return datetime.strptime(date_value, "%a, %d %b %Y %H:%M:%S %Z")
            except ValueError:
                pass # Se falhar, vai para o erro final

        # Se nenhuma das tentativas funcionar, exibe o erro
        print(f"Erro: Formato de data não reconhecido para o valor: '{date_value}'")
        return None

    def check_open_cash(self):
        self.current_cash = self.api_client.get_open_cash()
        if self.current_cash:
            self.status_label.configure(text="Caixa Aberto", text_color="#16a34a")
            self.open_btn.configure(state="disabled")
            self.close_btn.configure(state="normal")
            self.entry_btn.configure(state="normal")
            self.exit_btn.configure(state="normal")
            self.update_saldo()
            self.load_movements()
            self.load_sales_by_payment_method()
        else:
            self.status_label.configure(text="Caixa Fechado", text_color="#dc2626")
            self.open_btn.configure(state="normal")
            self.close_btn.configure(state="disabled")
            self.entry_btn.configure(state="disabled")
            self.exit_btn.configure(state="disabled")
            self.saldo_label.configure(text="Saldo: R$ 0,00")
            for item in self.history_tree.get_children():
                self.history_tree.delete(item)
            for item in self.sales_tree.get_children():
                self.sales_tree.delete(item)

    def open_cash(self):
        initial_amount = ask_custom_float(self, "Abrir Caixa", "Valor inicial do caixa (R$):", minvalue=0.0)
        if initial_amount is None:
            return
        cash_id = self.api_client.open_cash(initial_amount)
        if cash_id:
            messagebox.showinfo("Sucesso", "Caixa aberto com sucesso!")
            self.current_cash = self.api_client.get_open_cash()
            self.check_open_cash()
        else:
            messagebox.showerror("Erro", "Falha ao abrir o caixa.")

    def close_cash(self):
        if not self.current_cash:
            messagebox.showerror("Erro", "Não há caixa aberto para fechar.")
            return

        initial_amount = self.current_cash.get("initialAmount", 0.0)

        movements = self.api_client.get_cash_movements(self.current_cash["id"])
        movement_total = sum(m["amount"] if m["type"] == "entry" else -m["amount"] for m in movements)

        sales = self.api_client.get_sales()
        sales_total = 0.0

        # MODIFICADO: Usa o novo método para converter o timestamp de abertura
        open_timestamp = self.current_cash.get("openDate")
        open_date = self.convert_to_datetime(open_timestamp)

        if not open_date:
            messagebox.showerror("Erro", f"Data de abertura do caixa inválida: {open_timestamp}")
            return

        for sale in sales:
            # MODIFICADO: Usa o novo método para converter o timestamp da venda
            sale_timestamp = sale.get("date")
            sale_date = self.convert_to_datetime(sale_timestamp)
            if sale_date and sale_date >= open_date:
                sales_total += sale.get("total", 0.0)

        calculated_final_amount = initial_amount + movement_total + sales_total

        confirmation_message = (
            f"O saldo calculado do caixa é R$ {calculated_final_amount:.2f}. "
            "Deseja fechar o caixa com este valor?"
        )
        if not messagebox.askyesno("Confirmar Fechamento de Caixa", confirmation_message, parent=self):
            return

        if self.api_client.close_cash(self.current_cash["id"], calculated_final_amount):
            self.print_cash_report(calculated_final_amount)
            messagebox.showinfo("Sucesso", "Caixa fechado com sucesso!")
            self.current_cash = None
            self.check_open_cash()
        else:
            messagebox.showerror("Erro", "Falha ao fechar o caixa.")

    def register_entry(self):
        amount = ask_custom_float(self, "Registrar Entrada", "Valor da entrada (R$):", minvalue=0.01)
        if amount is None: return
        description = ask_custom_string(self, "Registrar Entrada", "Descrição (ex.: Reforço):")
        if description is None: return
        if not description: description = "Entrada"

        movement_data = {"type": "entry", "amount": amount, "description": description}
        if self.api_client.add_cash_movement(self.current_cash["id"], movement_data):
            messagebox.showinfo("Sucesso", "Entrada registrada com sucesso!")
            self.update_saldo()
            self.load_movements()
        else:
            messagebox.showerror("Erro", "Falha ao registrar entrada.")

    def register_exit(self):
        amount = ask_custom_float(self, "Registrar Saída", "Valor da saída (R$):", minvalue=0.01)
        if amount is None: return
        description = ask_custom_string(self, "Registrar Saída", "Descrição (ex.: Sangria):")
        if description is None: return
        if not description: description = "Saída"

        movement_data = {"type": "exit", "amount": amount, "description": description}
        if self.api_client.add_cash_movement(self.current_cash["id"], movement_data):
            messagebox.showinfo("Sucesso", "Saída registrada com sucesso!")
            self.update_saldo()
            self.load_movements()
        else:
            messagebox.showerror("Erro", "Falha ao registrar saída.")

    def load_sales_by_payment_method(self):
        for item in self.sales_tree.get_children():
            self.sales_tree.delete(item)

        if not self.current_cash: return

        # MODIFICADO: Usa o novo método para converter o timestamp de abertura
        open_timestamp = self.current_cash.get("openDate")
        open_date = self.convert_to_datetime(open_timestamp)

        if not open_date:
            print(f"Erro: Não foi possível interpretar a data de abertura do caixa: {open_timestamp}")
            return

        sales = self.api_client.get_sales()
        payment_methods = {}

        for sale in sales:
            # MODIFICADO: Usa o novo método para converter o timestamp da venda
            sale_timestamp = sale.get("date")
            sale_date = self.convert_to_datetime(sale_timestamp)

            if sale_date and sale_date >= open_date:
                for payment in sale.get("paymentMethods", []):
                    method = payment.get("method", "Não especificado")
                    amount = payment.get("amount", 0.0)
                    payment_methods[method] = payment_methods.get(method, 0.0) + amount

        total_geral = 0.0
        for method, total in payment_methods.items():
            total_geral += total
            self.sales_tree.insert("", "end", values=(method, f"R$ {total:.2f}".replace(".", ",")))

        if payment_methods:
            self.sales_tree.insert("", "end", values=("TOTAL GERAL", f"R$ {total_geral:.2f}".replace(".", ",")), tags=("total",))
            self.sales_tree.tag_configure("total", background="#e0e0e0", font=("Arial", 10, "bold"))

    def update_saldo(self):
        if not self.current_cash:
            self.saldo_label.configure(text="Saldo: R$ 0,00")
            return

        initial_amount = self.current_cash.get("initialAmount", 0.0)
        movements = self.api_client.get_cash_movements(self.current_cash["id"])
        movement_total = sum(m["amount"] if m["type"] == "entry" else -m["amount"] for m in movements)

        sales = self.api_client.get_sales()
        sales_total = 0.0

        # MODIFICADO: Usa o novo método para converter o timestamp de abertura
        open_timestamp = self.current_cash.get("openDate")
        open_date = self.convert_to_datetime(open_timestamp)

        if not open_date:
            saldo_parcial = initial_amount + movement_total
            self.saldo_label.configure(text=f"Saldo: R$ {saldo_parcial:.2f} (Vendas não calculadas)".replace(".", ","))
            return

        for sale in sales:
            # MODIFICADO: Usa o novo método para converter o timestamp da venda
            sale_timestamp = sale.get("date")
            sale_date = self.convert_to_datetime(sale_timestamp)
            if sale_date and sale_date >= open_date:
                sales_total += sale.get("total", 0.0)

        saldo = initial_amount + movement_total + sales_total
        self.saldo_label.configure(text=f"Saldo: R$ {saldo:.2f}".replace(".", ","))

    def load_movements(self):
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        if self.current_cash:
            movements = self.api_client.get_cash_movements(self.current_cash["id"])
            for mov in movements:
                mov_type = "Entrada" if mov["type"] == "entry" else "Saída"

                # MODIFICADO: Usa o novo método para formatar o timestamp
                timestamp = mov.get("date")
                parsed_date = self.convert_to_datetime(timestamp)
                date_display = parsed_date.strftime("%Y-%m-%d %H:%M:%S") if parsed_date else "Data inválida"

                self.history_tree.insert("", "end", values=(
                    date_display,
                    mov_type,
                    mov.get("description", ""),
                    f"R$ {mov.get('amount', 0.0):.2f}".replace(".", ",")
                ))

    def show_cash_history(self):
        history_window = ctk.CTkToplevel(self.winfo_toplevel())
        history_window.title("Histórico de Caixas")
        history_window.geometry("800x400")
        try:
            history_window.grab_set()
        except Exception:
            pass

        ctk.CTkLabel(
            history_window,
            text="Histórico de Caixas",
            font=("Segoe UI", 16, "bold"),
            text_color="#111827",
        ).pack(pady=10)

        tree = ttk.Treeview(
            history_window,
            columns=("id", "openDate", "initialAmount", "closeDate", "finalAmount", "status"),
            show="headings",
            style="CashPanel.Treeview",
        )
        tree.heading("id", text="ID")
        tree.heading("openDate", text="Abertura")
        tree.heading("initialAmount", text="Valor Inicial")
        tree.heading("closeDate", text="Fechamento")
        tree.heading("finalAmount", text="Valor Final")
        tree.heading("status", text="Status")
        tree.column("id", width=0, stretch=False)
        tree.column("openDate", width=150, anchor="center")
        tree.column("initialAmount", width=100, anchor="e")
        tree.column("closeDate", width=150, anchor="center")
        tree.column("finalAmount", width=100, anchor="e")
        tree.column("status", width=100, anchor="center")
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        cash_records = self.api_client.get_cash_history()
        for cash in cash_records:
            # MODIFICADO: Usa o novo método para formatar os timestamps de abertura e fechamento
            open_timestamp = cash.get("openDate")
            parsed_open_date = self.convert_to_datetime(open_timestamp)
            open_date_display = parsed_open_date.strftime("%Y-%m-%d %H:%M:%S") if parsed_open_date else "-"

            close_timestamp = cash.get("closeDate")
            parsed_close_date = self.convert_to_datetime(close_timestamp)
            close_date_display = parsed_close_date.strftime("%Y-%m-%d %H:%M:%S") if parsed_close_date else "-"

            tree.insert("", "end", values=(
                cash.get("id","N/A"),
                open_date_display,
                f"R$ {cash.get('initialAmount', 0.0):.2f}".replace(".", ","),
                close_date_display,
                f"R$ {cash.get('finalAmount', 0.0):.2f}".replace(".", ","),
                "Aberto" if cash.get("status") == "open" else "Fechado"
            ))
        history_window.transient(self.winfo_toplevel())


    def print_cash_report(self, registered_closing_amount):
        establishment_data = self.api_client.get_establishment_info()
        if not establishment_data:
            messagebox.showerror("Erro", "Dados do estabelecimento não encontrados.")
            return

        report_lines = []
        report_lines.append("         RELATÓRIO DE FECHAMENTO DE CAIXA         ")
        report_lines.append("_________________________________________")
        report_lines.append(f"{establishment_data.get('tradeName', 'Nome Fantasia não informado')}")
        report_lines.append(f"CNPJ: {establishment_data.get('cnpj', 'CNPJ não informado')}")
        report_lines.append(f"Endereço: {establishment_data.get('address', 'Endereço não informado')}")
        report_lines.append("_________________________________________")

        # MODIFICADO: Usa o novo método para formatar o timestamp de abertura
        open_timestamp = self.current_cash.get("openDate")
        parsed_open_date = self.convert_to_datetime(open_timestamp)
        open_date_display = parsed_open_date.strftime("%Y-%m-%d %H:%M:%S") if parsed_open_date else "Data não informada"

        report_lines.append(f"Data de Abertura: {open_date_display}")
        report_lines.append(f"Data de Fechamento: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"Valor Inicial: R$ {self.current_cash.get('initialAmount', 0.0):.2f}".replace(".", ","))

        sales = self.api_client.get_sales()
        sales_total_report = 0.0
        payment_methods_summary = {}

        if parsed_open_date:
            for sale in sales:
                # MODIFICADO: Usa o novo método para converter o timestamp da venda
                sale_timestamp = sale.get("date")
                sale_date = self.convert_to_datetime(sale_timestamp)
                if sale_date and sale_date >= parsed_open_date:
                    sales_total_report += sale.get("total", 0.0)
                    for payment in sale.get("paymentMethods", []):
                        method = payment.get("method", "Não especificado")
                        amount = payment.get("amount", 0.0)
                        payment_methods_summary[method] = payment_methods_summary.get(method, 0.0) + amount

        report_lines.append(f"Total de Vendas: R$ {sales_total_report:.2f}".replace(".", ","))

        if payment_methods_summary:
            report_lines.append("\nDetalhamento por Método de Pagamento:")
            for method, total in payment_methods_summary.items():
                report_lines.append(f"- {method}: R$ {total:.2f}".replace(".", ","))

        movements = self.api_client.get_cash_movements(self.current_cash["id"])
        entries_total = sum(m["amount"] for m in movements if m["type"] == "entry")
        exits_total = sum(m["amount"] for m in movements if m["type"] == "exit")
        report_lines.append(f"\nEntradas Manuais: R$ {entries_total:.2f}".replace(".", ","))
        report_lines.append(f"Saídas Manuais: R$ {exits_total:.2f}".replace(".", ","))

        report_lines.append(f"\nSaldo Final Registrado (Calculado): R$ {registered_closing_amount:.2f}".replace(".", ","))

        report_lines.append("_________________________________________")
        report_lines.append("     Caixa Fechado - Smart Point PDV     ")

        receipt_content = "\n".join(report_lines)

        try:
            if hasattr(self.pdv_main, 'imprimir_recibo'):
                 self.pdv_main.imprimir_recibo(receipt_content, tipo="recibo")
            else:
                from pdv import imprimir_recibo
                imprimir_recibo(receipt_content, tipo="recibo")
            messagebox.showinfo("Impressão", "Relatório de fechamento enviado para a impressora!")
        except ImportError:
            messagebox.showerror("Erro de Impressão", "Função 'imprimir_recibo' não encontrada.")
            print("--- Relatório de Fechamento (simulado) ---")
            print(receipt_content)
            print("-------------------------------------------")
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao imprimir relatório: {e}")
            print("--- Relatório de Fechamento (simulado) ---")
            print(receipt_content)
            print("-------------------------------------------")
