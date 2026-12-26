import tkinter as tk
from tkinter import ttk, messagebox
from tkcalendar import DateEntry
from datetime import datetime
from api_client import ApiClient

# Importações para os gráficos
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# Define um backend para o Matplotlib que é compatível com Tkinter
plt.style.use('seaborn-v0_8-whitegrid')

class ReportsPanel(tk.Frame):
    """
    Painel de relatórios que exibe estatísticas de vendas, com rolagem e
    totalmente integrado ao api_client.
    """
    def __init__(self, parent, api_client: ApiClient):
        super().__init__(parent, bg="#f8fafc")
        self.api_client = api_client
        self.chart_canvas_widget = None # Para guardar a referência do widget do gráfico

        self._setup_ui()

    def _setup_ui(self):
        # Container principal
        container = tk.Frame(self, bg="#f8fafc")
        container.pack(fill="both", expand=True, padx=20, pady=20)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(2, weight=1) # A linha do container de relatórios vai expandir

        tk.Label(container, text="Relatório de Vendas", font=("Arial", 24, "bold"), bg="#f8fafc").grid(row=0, column=0, sticky="w", pady=(0, 20))

        # --- Seção de Filtros ---
        filter_frame = tk.Frame(container, bg="white", highlightbackground="#e2e8f0", highlightthickness=1)
        filter_frame.grid(row=1, column=0, sticky="ew", pady=10)
        filter_content = tk.Frame(filter_frame, bg="white", padx=15, pady=15)
        filter_content.pack(fill="x")

        tk.Label(filter_content, text="Data Inicial:", font=("Arial", 11), bg="white").pack(side="left", padx=(0, 5))
        self.start_date_entry = DateEntry(filter_content, width=12, background='blue', foreground='white', borderwidth=2, date_pattern='yyyy-mm-dd')
        self.start_date_entry.pack(side="left", padx=(0, 20))

        tk.Label(filter_content, text="Data Final:", font=("Arial", 11), bg="white").pack(side="left", padx=(0, 5))
        self.end_date_entry = DateEntry(filter_content, width=12, background='blue', foreground='white', borderwidth=2, date_pattern='yyyy-mm-dd')
        self.end_date_entry.pack(side="left", padx=(0, 20))

        generate_btn = ttk.Button(filter_content, text="Gerar Relatório", command=self.generate_report)
        generate_btn.pack(side="left")

        self.loading_label = tk.Label(container, text="", font=("Arial", 10, "italic"), bg="#f8fafc")
        self.loading_label.grid(row=3, column=0, sticky="w", pady=5)

        # --- Container dos Relatórios (COM ROLAGEM) ---
        reports_main_container = tk.Frame(container, bg="#f8fafc")
        reports_main_container.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        reports_main_container.grid_rowconfigure(0, weight=1)
        reports_main_container.grid_columnconfigure(0, weight=1)

        self.scroll_canvas = tk.Canvas(reports_main_container, bg="#f8fafc", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(reports_main_container, orient="vertical", command=self.scroll_canvas.yview)
        self.scroll_canvas.configure(yscrollcommand=self.scrollbar.set)

        self.reports_frame_scrollable = tk.Frame(self.scroll_canvas, bg="#f8fafc")
        self.scroll_canvas.create_window((0, 0), window=self.reports_frame_scrollable, anchor="nw")

        self.reports_frame_scrollable.bind("<Configure>", lambda e: self.scroll_canvas.configure(scrollregion=self.scroll_canvas.bbox("all")))

        self.scroll_canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

    def generate_report(self):
        """Função principal para buscar dados e renderizar os relatórios."""
        start_date = self.start_date_entry.get()
        end_date = self.end_date_entry.get()

        if not start_date or not end_date:
            messagebox.showerror("Erro", "Por favor, selecione as datas de início e fim.")
            return

        self.loading_label.config(text="Gerando relatório, por favor aguarde...")
        self.update_idletasks()

        try:
            sales = self.api_client.get_sales_by_period(start_date, end_date)
            self._process_and_render_reports(sales)
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao gerar o relatório: {e}")
        finally:
            self.loading_label.config(text="")

    def _process_and_render_reports(self, sales: list):
        """Processa os dados de vendas e chama as funções de renderização."""
        for widget in self.reports_frame_scrollable.winfo_children():
            widget.destroy()

        if not sales:
            messagebox.showinfo("Sem Dados", "Nenhuma venda encontrada para o período selecionado.")
            self.scroll_canvas.yview_moveto(0) # Reset scroll position
            self.scroll_canvas.config(scrollregion=self.scroll_canvas.bbox("all"))
            return

        total_revenue = 0
        sales_count = len(sales)

        top_products = {}
        payment_methods = {}

        for sale in sales:
            # Calcule a receita total somando os totais das vendas
            total_revenue += sale.get('total', 0)

            # Processa itens da venda
            for item in sale.get('items', []):
                name = item.get('name', 'Produto Desconhecido')
                if name not in top_products:
                    top_products[name] = {'quantity': 0, 'value': 0}
                top_products[name]['quantity'] += item.get('quantity', 0)
                top_products[name]['value'] += item.get('subtotal', 0)

            # Processa as formas de pagamento (agora um array)
            for payment in sale.get('paymentMethods', []):
                pm_method = payment.get('method', 'Não especificado')
                pm_amount = payment.get('amount', 0)
                if pm_method not in payment_methods:
                    payment_methods[pm_method] = {'count': 0, 'value': 0}
                payment_methods[pm_method]['count'] += 1 # Conta cada transação por método
                payment_methods[pm_method]['value'] += pm_amount

        # Renderiza os componentes dentro do frame rolável
        self._render_summary(self.reports_frame_scrollable, total_revenue, sales_count)
        self._render_charts_and_tables(self.reports_frame_scrollable, top_products, payment_methods, sales)

        # Atualiza o scrollregion após renderizar todo o conteúdo
        self.reports_frame_scrollable.update_idletasks()
        self.scroll_canvas.config(scrollregion=self.scroll_canvas.bbox("all"))
        self.scroll_canvas.yview_moveto(0) # Scroll to top after content loads

    def _render_summary(self, parent, total_revenue, sales_count):
        """Cria os cards de resumo no topo."""
        summary_frame = tk.Frame(parent, bg="#f8fafc")
        summary_frame.pack(fill="x", pady=(0, 20), anchor="n")
        summary_frame.columnconfigure([0, 1, 2], weight=1)

        average_ticket = total_revenue / sales_count if sales_count > 0 else 0

        card1 = self._create_summary_card(summary_frame, "Receita Total", f"R$ {total_revenue:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
        card1.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        card2 = self._create_summary_card(summary_frame, "Total de Vendas", str(sales_count))
        card2.grid(row=0, column=1, sticky="ew", padx=10)

        card3 = self._create_summary_card(summary_frame, "Ticket Médio", f"R$ {average_ticket:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
        card3.grid(row=0, column=2, sticky="ew", padx=(10, 0))

    def _render_charts_and_tables(self, parent, top_products, payment_methods, sales):
        """Cria a seção principal com gráficos e tabelas."""
        main_content_frame = tk.Frame(parent, bg="#f8fafc")
        main_content_frame.pack(fill="both", expand=True, anchor="n")
        main_content_frame.columnconfigure(0, weight=1)
        main_content_frame.columnconfigure(1, weight=1)

        left_col = tk.Frame(main_content_frame, bg="#f8fafc")
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        chart_frame = self._create_ui_card(left_col, "Faturamento por Forma de Pagamento")
        chart_frame.pack(fill="both", expand=True, pady=(0, 10))
        self._render_payment_methods_chart(chart_frame, payment_methods)

        products_frame = self._create_ui_card(left_col, "Top 10 Produtos Mais Vendidos (por Valor)")
        products_frame.pack(fill="both", expand=True, pady=(10, 0))
        self._render_top_products_table(products_frame, top_products)

        right_col = self._create_ui_card(main_content_frame, "Detalhe de Todas as Vendas")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        self._render_all_sales_table(right_col, sales)

    def _render_payment_methods_chart(self, parent_frame, data):
        """Renderiza o gráfico de pizza (doughnut) com Matplotlib."""
        if self.chart_canvas_widget:
            self.chart_canvas_widget.destroy()
        plt.close('all') # Garante que figuras antigas sejam fechadas

        labels = list(data.keys())
        values = [item['value'] for item in data.values()]

        if not values: # Evita erro se não houver dados
            tk.Label(parent_frame, text="Sem dados de pagamento para exibir o gráfico.", bg="white", fg="gray").pack(pady=20)
            return

        fig, ax = plt.subplots(figsize=(5, 4), dpi=100)
        fig.patch.set_facecolor('white')

        wedges, _, autotexts = ax.pie(values, autopct='%1.1f%%', startangle=90, pctdistance=0.85, colors=plt.cm.Pastel2.colors)
        ax.legend(wedges, labels, title="Pagamentos", loc="center left", bbox_to_anchor=(1, 0, 0.5, 1), fontsize='small')

        centre_circle = plt.Circle((0, 0), 0.70, fc='white')
        fig.gca().add_artist(centre_circle)

        plt.setp(autotexts, size=8, weight="bold", color="black")
        ax.axis('equal')
        plt.tight_layout(pad=2.0)

        canvas = FigureCanvasTkAgg(fig, master=parent_frame)
        canvas.draw()
        self.chart_canvas_widget = canvas.get_tk_widget()
        self.chart_canvas_widget.pack(fill="both", expand=True, padx=10, pady=10)

    def _render_top_products_table(self, parent_frame, products):
        """Renderiza a tabela de produtos mais vendidos."""
        tree_frame = tk.Frame(parent_frame, bg="white")
        tree_frame.pack(fill="both", expand=True, padx=10, pady=10)

        tree = ttk.Treeview(tree_frame, columns=("name", "qty", "value"), show="headings")
        tree.heading("name", text="Produto"); tree.heading("qty", text="Quantidade"); tree.heading("value", text="Valor Total")
        tree.column("name", width=200); tree.column("qty", width=80, anchor="center"); tree.column("value", width=100, anchor="e")

        sorted_products = sorted(products.items(), key=lambda item: item[1]['value'], reverse=True)[:10]

        for name, data in sorted_products:
            value_str = f"R$ {data['value']:.2f}".replace('.', ',')
            tree.insert("", "end", values=(name, data['quantity'], value_str))

        tree.pack(fill="both", expand=True)

    def _render_all_sales_table(self, parent_frame, sales):
        """Renderiza a tabela com todas as vendas, incluindo o nome do cliente."""
        tree_frame = tk.Frame(parent_frame, bg="white")
        tree_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # Adicionado "Cliente" à tabela
        tree = ttk.Treeview(tree_frame, columns=("date", "sale_number", "customer", "items", "payment", "total", "vendor"), show="headings")
        tree.heading("date", text="Data"); tree.heading("sale_number", text="Nº Venda"); tree.heading("customer", text="Cliente"); tree.heading("items", text="Itens"); tree.heading("payment", text="Pagamento"); tree.heading("total", text="Total"); tree.heading("vendor", text="Vendedor")
        tree.column("date", width=140); tree.column("sale_number", width=120); tree.column("customer", width=120); tree.column("items", width=50, anchor="center"); tree.column("payment", width=120); tree.column("total", width=80, anchor="e"); tree.column("vendor", width=100)

        def parse_sale_date(sale_data):
            """Função auxiliar para converter a data da venda para um objeto datetime."""
            date_value = sale_data.get('date')
            if isinstance(date_value, str):
                try:
                    # Remove o 'Z' ou ajusta o fuso horário para compatibilidade com fromisoformat
                    if date_value.endswith('Z'):
                        date_value = date_value[:-1] + '+00:00'
                    return datetime.fromisoformat(date_value)
                except ValueError:
                    return None
            return None

        # Ordena as vendas pela data (mais recentes primeiro)
        sorted_sales = sorted(sales, key=lambda s: parse_sale_date(s) or datetime.min, reverse=True)

        for sale in sorted_sales:
            total_str = f"R$ {sale.get('total', 0):.2f}".replace('.', ',')

            sale_datetime = parse_sale_date(sale)

            # <<< CORREÇÃO APLICADA AQUI
            if sale_datetime:
                # Converte o datetime para o fuso horário local do sistema
                local_datetime = sale_datetime.astimezone(None)
                formatted_date = local_datetime.strftime('%d/%m/%Y %H:%M:%S')
            else:
                formatted_date = 'N/A'

            payment_methods_display = ", ".join([
                f"{p.get('method', 'N/A')}" for p in sale.get('paymentMethods', [])
            ])

            vendor = sale.get('vendor', '').strip()
            vendor_display = vendor if vendor else 'Não informado'

            # Obtém o nome do cliente da nova estrutura
            customer_name = sale.get('customerName', 'Não informado').strip()

            tree.insert("", "end", values=(
                formatted_date,
                sale.get('saleNumber', 'N/A'),
                customer_name,
                len(sale.get('items', [])),
                payment_methods_display,
                total_str,
                vendor_display
            ))

        tree.pack(fill="both", expand=True)

    def _create_summary_card(self, parent, title, value):
        """Cria um card de resumo individual."""
        card = self._create_ui_card(parent, title)
        tk.Label(card, text=value, font=("Arial", 22, "bold"), bg="white", fg="#3b82f6").pack(pady=(5, 10))
        return card

    def _create_ui_card(self, parent, title):
        """Cria um card genérico para seções da UI."""
        card = tk.Frame(parent, bg="white", highlightbackground="#e2e8f0", highlightthickness=1)
        tk.Label(card, text=title, font=("Arial", 12, "bold"), bg="white", anchor="w").pack(fill="x", padx=15, pady=(10,5))
        ttk.Separator(card).pack(fill="x", padx=15)
        return card