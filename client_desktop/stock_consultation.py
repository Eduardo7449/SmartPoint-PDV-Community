import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from api_client import ApiClient


class StockConsultationPanel(ctk.CTkFrame):
    """
    Painel para consulta de estoque de produtos, mostrando totais,
    permitindo busca e destacando itens com baixo estoque.
    """

    def __init__(self, parent, api_client: ApiClient):
        super().__init__(parent, fg_color="#f8fafc")
        self.api_client = api_client
        self.all_products_cache = []
        self.debounce_job = None

        self._setup_styles()
        self._setup_ui()
        self.load_stock_data()

    def _setup_styles(self):
        """Configura os estilos visuais para os componentes do painel."""
        style = ttk.Style()
        style.configure("Stock.Treeview", rowheight=30, font=("Arial", 10))
        style.configure("Stock.Treeview.Heading", font=("Arial", 11, "bold"))

    def _setup_ui(self):
        """Cria a interface gráfica do painel de consulta."""
        container = ctk.CTkFrame(self, fg_color="#f8fafc")
        container.pack(fill="both", expand=True, padx=20, pady=20)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(2, weight=1)

        ctk.CTkLabel(
            container,
            text="Consulta de Estoque",
            font=("Arial", 24, "bold"),
            text_color="#111827",
        ).grid(row=0, column=0, sticky="w", pady=(0, 20))

        summary_frame = ctk.CTkFrame(container, fg_color="#f8fafc")
        summary_frame.grid(row=1, column=0, sticky="ew", pady=10)
        summary_frame.columnconfigure((0, 1, 2), weight=1)

        total_value_card_frame, self.total_value_label = self._create_summary_card(
            summary_frame, "Valor Total do Estoque", "R$ 0,00"
        )
        total_value_card_frame.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        total_items_card_frame, self.total_items_label = self._create_summary_card(
            summary_frame, "Quantidade Total de Itens", "0"
        )
        total_items_card_frame.grid(row=0, column=1, sticky="ew", padx=10)

        low_stock_card_frame, self.low_stock_label = self._create_summary_card(
            summary_frame, "Itens com Estoque Baixo", "0"
        )
        low_stock_card_frame.grid(row=0, column=2, sticky="ew", padx=(10, 0))

        table_container = ctk.CTkFrame(
            container,
            fg_color="#FFFFFF",
            border_width=1,
            border_color="#e2e8f0",
        )
        table_container.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        table_container.columnconfigure(0, weight=1)
        table_container.rowconfigure(1, weight=1)

        search_bar = ctk.CTkFrame(table_container, fg_color="#FFFFFF")
        search_bar.grid(row=0, column=0, sticky="ew", padx=15, pady=15)

        ctk.CTkLabel(
            search_bar,
            text="🔍 Pesquisar Produto:",
            font=("Arial", 11),
            text_color="#1f2937",
        ).pack(side="left", padx=(0, 10))
        self.search_var = tk.StringVar()
        self.search_entry = ctk.CTkEntry(search_bar, textvariable=self.search_var)
        self.search_entry.pack(side="left", fill="x", expand=True)
        self.search_var.trace_add("write", self.on_search_key_press)

        tree_frame = ctk.CTkFrame(table_container, fg_color="#FFFFFF")
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)

        scrollbar = ttk.Scrollbar(tree_frame)
        scrollbar.pack(side="right", fill="y")

        self.tree = ttk.Treeview(
            tree_frame,
            columns=("name", "category", "cost_price", "stock", "total_value"),
            show="headings",
            style="Stock.Treeview",
            yscrollcommand=scrollbar.set,
        )
        scrollbar.configure(command=self.tree.yview)

        self.tree.heading("name", text="Nome do Produto")
        self.tree.heading("category", text="Categoria")
        self.tree.heading("cost_price", text="Preço de Custo")
        self.tree.heading("stock", text="Estoque Atual")
        self.tree.heading("total_value", text="Valor em Estoque")

        self.tree.column("name", anchor="w", width=350)
        self.tree.column("category", anchor="w", width=150)
        self.tree.column("cost_price", anchor="e", width=120)
        self.tree.column("stock", anchor="center", width=100)
        self.tree.column("total_value", anchor="e", width=120)

        self.tree.pack(fill="both", expand=True)
        self.tree.tag_configure("low_stock", foreground="red", font=("Arial", 10, "bold"))

    def _create_summary_card(self, parent, title, value):
        card = ctk.CTkFrame(parent, fg_color="#FFFFFF", corner_radius=6)
        ctk.CTkLabel(card, text=title, font=("Arial", 11), text_color="#64748b").pack(
            anchor="w"
        )
        value_label = ctk.CTkLabel(
            card, text=value, font=("Arial", 20, "bold"), text_color="#1e293b"
        )
        value_label.pack(anchor="w", pady=(5, 0))
        return card, value_label

    def load_stock_data(self):
        try:
            products = self.api_client.get_products()
            if products:
                products.sort(key=lambda p: p.get('name', '').lower())
            self.all_products_cache = products if products else []
            self.filter_and_display_products()
            self.update_summary_cards()
        except Exception as e:
            print(f"Erro ao carregar dados de estoque: {e}")

    def filter_and_display_products(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        query = self.search_var.get().lower()

        filtered_products = [
            p for p in self.all_products_cache
            if query in p.get("name", "").lower() or query in p.get("category_name", "").lower()
        ]

        for prod in filtered_products:
            # <<< INÍCIO DA MUDANÇA >>>
            # Verifica o tipo de produto para calcular o estoque e valor corretamente
            if prod.get("productType") == "variable":
                stocks_map = prod.get("stocks", {})
                costs_map = prod.get("cost_prices", {})

                total_stock = sum(stocks_map.values())
                total_value = sum(count * costs_map.get(size, 0) for size, count in stocks_map.items())

                # Considera estoque baixo se qualquer variação estiver baixa
                is_low_stock = any(count <= 5 for count in stocks_map.values())
                tags = ('low_stock',) if is_low_stock else ()
                cost_price_display = "Variável" # Mostra "Variável" para o custo
            else: # Para produtos simples
                total_stock = prod.get("stock", 0)
                cost_price = prod.get("cost_price", 0.0)
                total_value = total_stock * cost_price
                tags = ('low_stock',) if total_stock <= 5 else ()
                cost_price_display = f"R$ {cost_price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            # <<< FIM DA MUDANÇA >>>

            self.tree.insert(
                "",
                "end",
                values=(
                    prod.get("name", "N/A"),
                    prod.get("category_name", "N/A"),
                    cost_price_display, # Usa o valor de exibição correto
                    total_stock,
                    f"R$ {total_value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                ),
                tags=tags
            )

    def update_summary_cards(self):
        total_value = 0
        total_items = 0
        low_stock_count = 0

        if not self.all_products_cache: return

        for prod in self.all_products_cache:
            # <<< INÍCIO DA MUDANÇA >>>
            if prod.get("productType") == "variable":
                stocks_map = prod.get("stocks", {})
                costs_map = prod.get("cost_prices", {})

                total_items += sum(stocks_map.values())
                total_value += sum(count * costs_map.get(size, 0) for size, count in stocks_map.items())

                if any(count <= 5 for count in stocks_map.values()):
                    low_stock_count += 1
            else: # Para produtos simples
                stock = prod.get("stock", 0)
                cost_price = prod.get("cost_price", 0.0)

                total_items += stock
                total_value += stock * cost_price

                if stock <= 5:
                    low_stock_count += 1
            # <<< FIM DA MUDANÇA >>>

        self.total_value_label.configure(text=f"R$ {total_value:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
        self.total_items_label.configure(text=f"{total_items}")
        self.low_stock_label.configure(text=f"{low_stock_count}")

    def on_search_key_press(self, *args):
        if self.debounce_job:
            self.after_cancel(self.debounce_job)
        self.debounce_job = self.after(100, self.filter_and_display_products)
