from tkinter import simpledialog
import tkinter as tk

class SelectSizeDialog(simpledialog.Dialog):
    """
    Dialog para seleção de tamanho em produtos variáveis.
    Integrado ao sistema PDV principal.
    """
    def __init__(self, parent, product_data, size_group_data):
        self.product_data = product_data
        self.size_group_data = size_group_data
        self.selected_size_abbr = None

        # Cores consistentes com o tema do PDV
        self.COLORS = {
            "bg": "#ffffff",
            "header_bg": "#0d3b66",
            "header_fg": "#ffffff",
            "button_bg": "#1e619e",
            "button_fg": "#ffffff",
            "confirm_bg": "#10B981",
            "confirm_fg": "#ffffff",
            "cancel_fg": "#f9842c",
            "text_primary": "#000000",
        }
        self.FONTS = {
            "header": ("Arial", 12, "bold"),
            "button": ("Arial", 10, "bold"),
            "label": ("Arial", 10),
        }

        super().__init__(parent, f"Selecione o tamanho")

    def body(self, master):
        self.resizable(False, False)
        master.configure(bg=self.COLORS["bg"])

        # Header com estilo consistente
        header_frame = tk.Frame(master, bg=self.COLORS["header_bg"])
        header_frame.pack(fill="x")

        product_name = self.product_data.get('name', 'Produto')
        header_text = f"Tamanho para: {product_name}"
        tk.Label(
            header_frame,
            text=header_text,
            bg=self.COLORS["header_bg"],
            fg=self.COLORS["header_fg"],
            font=self.FONTS["header"]
        ).pack(pady=10)

        # Container principal
        content_frame = tk.Frame(master, bg=self.COLORS["bg"], padx=20, pady=15)
        content_frame.pack(fill="both", expand=True)

        tk.Label(
            content_frame,
            text="Escolha uma das opções abaixo:",
            font=self.FONTS["label"],
            bg=self.COLORS["bg"],
            fg=self.COLORS["text_primary"]
        ).pack(pady=(5, 15))

        # Variável para armazenar a seleção
        self.size_var = tk.StringVar()

        # Obter dados dos tamanhos e preços
        sizes_map = self.size_group_data.get('sizes', {})
        prices_map = self.product_data.get('prices', {})

        # Selecionar o primeiro tamanho por padrão
        first_size = next(iter(prices_map), None)

        # Container para os radiobuttons
        options_frame = tk.Frame(content_frame, bg=self.COLORS["bg"])
        options_frame.pack(fill="x", pady=10)

        # Criar radiobuttons para cada tamanho/preço
        for abbr, price in prices_map.items():
            size_name = sizes_map.get(abbr, abbr)
            text = f"{size_name} ({abbr}) - R$ {price:.2f}".replace(".", ",")

            # Frame para cada opção (melhor controle visual)
            option_frame = tk.Frame(options_frame, bg=self.COLORS["bg"])
            option_frame.pack(fill="x", pady=3)

            rb = tk.Radiobutton(
                option_frame,
                text=text,
                value=abbr,
                variable=self.size_var,
                font=self.FONTS["label"],
                bg=self.COLORS["bg"],
                fg=self.COLORS["text_primary"],
                selectcolor=self.COLORS["bg"],
                activebackground=self.COLORS["bg"]
            )
            rb.pack(anchor="w", padx=10)

        # Definir primeira opção como selecionada
        if first_size:
            self.size_var.set(first_size)

        return master

    def validate(self):
        """Garante que um tamanho foi selecionado antes de fechar."""
        if not self.size_var.get():
            from custom_messagebox import CustomMessageBox
            CustomMessageBox.show(
                self,
                "Seleção Inválida",
                "Por favor, selecione um tamanho para continuar.",
                type="warning"
            )
            return 0  # Impede o fechamento da janela
        return 1  # Permite o fechamento da janela

    def apply(self):
        """Salva o valor selecionado quando o 'validate' é bem-sucedido."""
        self.selected_size_abbr = self.size_var.get()

    def buttonbox(self):
        """Cria botões 'Confirmar' e 'Cancelar' com estilo consistente."""
        box = tk.Frame(self, bg=self.COLORS["bg"], padx=10, pady=10)

        cancel_button = tk.Button(
            box,
            text="CANCELAR",
            font=self.FONTS["button"],
            bg=self.COLORS["bg"],
            fg=self.COLORS["cancel_fg"],
            relief="flat",
            command=self.cancel
        )
        cancel_button.pack(side="left", padx=(0, 10))

        confirm_button = tk.Button(
            box,
            text="CONFIRMAR",
            font=self.FONTS["button"],
            bg=self.COLORS["confirm_bg"],
            fg=self.COLORS["confirm_fg"],
            width=15,
            height=2,
            relief="flat",
            command=self.ok
        )
        confirm_button.pack(side="right")

        box.pack(fill="x")

        # Atalhos de teclado
        self.bind("<Return>", lambda event: self.ok())
        self.bind("<Escape>", lambda event: self.cancel())

def add_to_cart(self, product, quantity=1):
    """
    Adiciona um produto ao carrinho.
    Para produtos variáveis, abre o dialog de seleção de tamanho.
    """
    # Verificar se é produto variável
    if product.get('productType') == 'variable':
        # Buscar o grupo de tamanhos
        size_group = self.api_client.get_size_group_by_id(product.get('sizeGroupId'))
        if not size_group:
            from custom_messagebox import CustomMessageBox
            CustomMessageBox.show(
                self.root,
                "Erro",
                "Não foi possível encontrar o modelo de tamanhos para este produto.",
                type="error"
            )
            return

        # Abrir dialog de seleção de tamanho
        dialog = SelectSizeDialog(self.root, product, size_group)
        selected_size = dialog.selected_size_abbr

        if selected_size:
            # Obter preço do tamanho selecionado
            price = product['prices'].get(selected_size, 0.0)

            # Obter nome do tamanho para exibição
            size_name = size_group.get('sizes', {}).get(selected_size, selected_size)
            name = f"{product['name']} ({size_name})"

            # Criar ID único combinando produto + tamanho
            item_id = f"{product['id']}_{selected_size}"

            # Criar item do carrinho
            cart_item = {
                "id": item_id,
                "productId": product["id"],
                "name": name,
                "price": price,
                "quantity": quantity,
                "subtotal": price * quantity,
                "size": selected_size,  # Adicional: armazenar o tamanho selecionado
                "sizeName": size_name   # Adicional: armazenar o nome do tamanho
            }
        else:
            # Usuário cancelou a seleção
            return
    else:
        # Produto simples (preço fixo)
        price = product.get('price', 0.0)
        name = product['name']
        item_id = product['id']

        cart_item = {
            "id": item_id,
            "productId": product["id"],
            "name": name,
            "price": price,
            "quantity": quantity,
            "subtotal": price * quantity
        }

    # Verificar se já existe item igual no carrinho
    existing_item = None
    for item in self.cart:
        if item["id"] == cart_item["id"]:
            existing_item = item
            break

    if existing_item:
        # Incrementar quantidade do item existente
        existing_item["quantity"] += quantity
        existing_item["subtotal"] = existing_item["price"] * existing_item["quantity"]
    else:
        # Adicionar novo item ao carrinho
        self.cart.append(cart_item)

    # Atualizar displays
    self.update_cart_display()
    self.update_total()

def update_cart_display(self):
        for item in self.cart_tree.get_children():
            self.cart_tree.delete(item)
        for item in self.cart:
            self.cart_tree.insert("", "end", values=(
                item["id"],
                item["name"],
                f"R$ {item['price']:.2f}".replace(".", ","),
                item["quantity"],
                f"R$ {item['subtotal']:.2f}".replace(".", ",")
            ))