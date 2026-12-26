import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk
import json
from datetime import datetime, date
import requests
import os
from api_client import ApiClient

class SalesConsultantPanel(ctk.CTkFrame):
    def __init__(self, parent, api_client: ApiClient, pdv_main=None, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.api_client = api_client
        self.pdv_main = pdv_main
        self.configure(fg_color="#FFFFFF")
        self.selected_sale_id = None
        self.sales_data = []
        self.setup_ui()
        self.load_sales()

    def setup_ui(self):
        # --- Estilo Visual Melhorado ---
        style = ttk.Style(self)
        # A linha style.theme_use("clam") foi removida para não afetar o resto da aplicação.

        # Criamos um estilo NOMEADO para a Treeview deste painel.
        style.configure("Sales.Treeview",
                        background="#FFFFFF",
                        foreground="#000000",
                        rowheight=25,
                        fieldbackground="#FFFFFF",
                        bordercolor="#D9D9D9",
                        borderwidth=1)
        style.map('Sales.Treeview', background=[('selected', '#0078D7')])

        # Criamos um estilo NOMEADO para o cabeçalho da Treeview.
        style.configure("Sales.Treeview.Heading",
                        background="#EFEFEF",
                        font=('Arial', 11, 'bold'))

        # --- Estrutura da UI ---
        main_frame = ctk.CTkFrame(self, fg_color="#FFFFFF")
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # --- Painel da Esquerda (Lista de Vendas) ---
        left_panel = ctk.CTkFrame(main_frame, fg_color="#FFFFFF")
        left_panel.pack(side="left", fill="both", expand=True, padx=(0, 10))

        ctk.CTkLabel(left_panel, text="Consultor de Vendas", font=("Arial", 18, "bold"),
                     text_color="#111827").pack(anchor="w", pady=(0, 15))

        columns = ("id", "saleNumber", "date", "clientName", "vendor", "total", "paymentMethod")
        # Aplicamos o estilo nomeado "Sales.Treeview" aqui.
        self.sales_tree = ttk.Treeview(left_panel, columns=columns, show="headings", height=15, style="Sales.Treeview")

        self.sales_tree.heading("saleNumber", text="Venda Nº")
        self.sales_tree.heading("date", text="Data")
        self.sales_tree.heading("clientName", text="Cliente")
        self.sales_tree.heading("vendor", text="Vendedor")
        self.sales_tree.heading("total", text="Total")
        self.sales_tree.heading("paymentMethod", text="Pagamento")

        self.sales_tree.column("id", width=0, stretch=False)
        self.sales_tree.column("saleNumber", anchor="center", width=100)
        self.sales_tree.column("date", anchor="center", width=140)
        self.sales_tree.column("clientName", anchor="w", width=160)
        self.sales_tree.column("vendor", anchor="w", width=160)
        self.sales_tree.column("total", anchor="e", width=100)
        self.sales_tree.column("paymentMethod", anchor="center", width=120)

        self.sales_tree.pack(fill="both", expand=True)

        # --- Painel da Direita (Detalhes) ---
        right_panel = ctk.CTkFrame(main_frame, fg_color="#FFFFFF", width=400)
        right_panel.pack(side="right", fill="y")
        right_panel.pack_propagate(False)

        ctk.CTkLabel(right_panel, text="Detalhes da Venda", font=("Arial", 16, "bold"),
                     text_color="#111827").pack(anchor="w", pady=(0, 10))

        details_frame = ctk.CTkFrame(right_panel, fg_color="#F5F5F5", border_width=1, border_color="#D9D9D9")
        details_frame.pack(fill="both", pady=5, expand=True)
        self.details_label = ctk.CTkLabel(details_frame,
                                          text="Selecione uma venda para ver os detalhes.",
                                          font=("Arial", 11),
                                          text_color="#111827",
                                          justify="left",
                                          anchor="nw",
                                          wraplength=380)
        self.details_label.pack(fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(right_panel, text="Produtos", font=("Arial", 14, "bold"),
                     text_color="#111827").pack(anchor="w", pady=(10, 5))
        # Aplicamos o estilo nomeado "Sales.Treeview" aqui também.
        self.products_tree = ttk.Treeview(right_panel, columns=("product", "quantity", "price", "subtotal"), show="headings", height=8, style="Sales.Treeview")
        self.products_tree.heading("product", text="Produto")
        self.products_tree.heading("quantity", text="Qtd.")
        self.products_tree.heading("price", text="Preço")
        self.products_tree.heading("subtotal", text="Subtotal")
        self.products_tree.column("product", anchor="w", width=160)
        self.products_tree.column("quantity", anchor="center", width=50)
        self.products_tree.column("price", anchor="e", width=80)
        self.products_tree.column("subtotal", anchor="e", width=80)
        self.products_tree.pack(fill="both", expand=True, pady=(0, 10))

        buttons_frame = ctk.CTkFrame(right_panel, fg_color="#FFFFFF")
        buttons_frame.pack(fill="x")
        self.reprint_button = ctk.CTkButton(buttons_frame, text="Reimprimir",
                                            command=self.reprint_sale, state="disabled",
                                            fg_color="#1D4ED8", text_color="#FFFFFF")
        self.reprint_button.pack(side="left", padx=(0, 5))
        self.cancel_button = ctk.CTkButton(buttons_frame, text="Cancelar Venda",
                                           command=self.cancel_sale, state="disabled",
                                           fg_color="#DC2626", text_color="#FFFFFF")
        self.cancel_button.pack(side="left")

        self.sales_tree.bind("<Double-1>", self.on_sale_double_click)
        self.sales_tree.bind("<<TreeviewSelect>>", self.on_sale_select)


    def load_sales(self):
        # Limpa a Treeview
        for item in self.sales_tree.get_children():
            self.sales_tree.delete(item)

        # Busca as vendas
        all_sales = self.api_client.get_sales()

        if not all_sales:
            self.details_label.configure(text="Nenhuma venda para o dia de hoje.")
            return

        # Guarda e exibe
        self.sales_data = all_sales
        # Ordena pela data original (seja timestamp ou string)
        self.sales_data.sort(key=lambda s: s.get("date"), reverse=True)

        for sale in self.sales_data:
            # --- MODIFICAÇÃO APLICADA AQUI ---
            # Usa a função de conversão de data da janela principal do PDV
            # para exibir a hora no fuso horário local correto.
            date_str = self.pdv_main._convert_to_local_time(sale.get("date"))

            payment_methods = sale.get("paymentMethods", [])
            methods_str = ", ".join(pm.get("method", "") for pm in payment_methods) or "N/A"
            client = sale.get("customerName", "").strip() or "N/A"
            vendor = sale.get("vendor", "").strip() or "N/A"
            total = float(sale.get("total", 0))

            self.sales_tree.insert("", "end", values=(
                sale.get("id", ""),
                sale.get("saleNumber", "N/A"),
                date_str,  # <-- Usa a data já convertida
                client,
                vendor,
                f"R$ {total:.2f}",
                methods_str
            ))

        # Atualiza os botões e detalhes
        self.on_sale_select(None)

    def on_sale_select(self, event):
        selected_items = self.sales_tree.selection()
        if selected_items:
            selected_item = selected_items[0]
            values = self.sales_tree.item(selected_item)["values"]
            self.selected_sale_id = values[0]

            sale = next((s for s in self.sales_data if str(s.get("id")) == str(self.selected_sale_id)), None)

            self.reprint_button.configure(state="normal")
            if sale and sale.get("status") != "cancelled":
                self.cancel_button.configure(state="normal")
            else:
                self.cancel_button.configure(state="disabled")

            self.on_sale_double_click(event)
        else:
            self.selected_sale_id = None
            self.details_label.configure(text="Selecione uma venda para ver os detalhes.")
            for item in self.products_tree.get_children(): self.products_tree.delete(item)
            self.reprint_button.configure(state="disabled")
            self.cancel_button.configure(state="disabled")

    def on_sale_double_click(self, event):
        for item in self.products_tree.get_children(): self.products_tree.delete(item)

        selected_items = self.sales_tree.selection()
        if not selected_items: return

        sale_id = self.sales_tree.item(selected_items[0])["values"][0]
        sale = next((s for s in self.sales_data if str(s.get("id")) == str(sale_id)), None)
        if not sale: return

        methods_str = ", ".join([pm.get("method", "") for pm in sale.get("paymentMethods", [])]) or "N/A"

        client_name = sale.get('customerName', '').strip() or 'Não informado'
        vendor_name = sale.get('vendor', '').strip() or 'Não informado'

        # --- MODIFICAÇÃO APLICADA AQUI TAMBÉM ---
        # Converte a data para a hora local antes de exibi-la nos detalhes
        local_date_str = self.pdv_main._convert_to_local_time(sale.get("date"))

        subtotal_val = float(sale.get('subtotal', sale.get('total', 0) or 0))
        discount_val = float(sale.get('discount', 0) or 0)
        surcharge_val = float(sale.get('surcharge', 0) or 0)
        total_val = float(sale.get('total', 0) or 0)

        details_lines = [
            f"Venda Nº: {sale.get('saleNumber', 'N/A')}",
            f"Data: {local_date_str}",  # <-- Usa a data já convertida
            f"Cliente: {client_name}",
            f"Vendedor: {vendor_name}",
            "",
            f"Subtotal: R$ {subtotal_val:.2f}"
        ]
        if discount_val > 0:
            details_lines.append(f"Desconto: -R$ {discount_val:.2f}")
        if surcharge_val > 0:
            details_lines.append(f"Acréscimo: +R$ {surcharge_val:.2f}")
        details_lines += [
            f"Total: R$ {total_val:.2f}",
            f"Pagamento: {methods_str}"
        ]

        details = "\n".join(details_lines)

        if sale.get("status") == "cancelled":
            details += "\n\nStatus: CANCELADA"

        self.details_label.configure(text=details)

        items_data = sale.get("items", [])
        if not items_data: return

        try:
            processed_items = json.loads(items_data) if isinstance(items_data, str) else items_data
            for product in processed_items:
                if isinstance(product, dict):
                    self.products_tree.insert("", "end", values=(
                        product.get("name", "N/A"),
                        product.get("quantity", 0),
                        f"R$ {float(product.get('price', 0)):.2f}",
                        f"R$ {float(product.get('subtotal', 0)):.2f}"
                    ))
        except Exception as e:
            print(f"Erro ao processar itens da venda: {e}")

    def reprint_sale(self):
        if not self.selected_sale_id or not self.pdv_main:
            return

        sale = next((s for s in self.sales_data if str(s.get("id")) == str(self.selected_sale_id)), None)
        if not sale:
            messagebox.showerror("Erro", "Venda não encontrada.")
            return

        # --- INÍCIO DA NOVA LÓGICA ---
        signature_temp_path = None
        try:
            # 1. VERIFICA SE A VENDA POSSUI UMA URL DE ASSINATURA
            signature_url = sale.get("signatureUrl")
            if signature_url:
                print(f"Assinatura encontrada. Baixando de: {signature_url}")

                # 2. FAZ O DOWNLOAD DA IMAGEM
                response = requests.get(signature_url, stream=True)
                response.raise_for_status()  # Verifica se o download foi bem-sucedido

                # 3. SALVA A IMAGEM EM UM ARQUIVO TEMPORÁRIO
                signature_temp_path = os.path.join(os.getcwd(), "temp_signature_for_reprint.png")
                with open(signature_temp_path, "wb") as f:
                    f.write(response.content)
                print(f"Assinatura salva temporariamente em: {signature_temp_path}")

            # 4. BUSCA OS DADOS DO ESTABELECIMENTO
            establishment_data = self.api_client.get_establishment_info()
            if not establishment_data:
                # Fornece dados padrão caso a busca falhe, para não impedir a impressão
                establishment_data = {"tradeName": "Estabelecimento", "cnpj": "", "address": "", "phone": ""}

            # 5. CHAMA A FUNÇÃO DE IMPRESSÃO, PASSANDO O CAMINHO DA ASSINATURA (SE EXISTIR)
            self.pdv_main.print_receipt(sale, establishment_data, signature_path=signature_temp_path)

        except requests.exceptions.RequestException as e:
            messagebox.showerror("Erro de Download", f"Não foi possível baixar a assinatura para reimpressão. Verifique sua conexão.\n\nDetalhes: {e}")
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao preparar a reimpressão da venda: {e}")

        finally:
            # 6. LIMPA O ARQUIVO TEMPORÁRIO APÓS A IMPRESSÃO
            if signature_temp_path and os.path.exists(signature_temp_path):
                try:
                    os.remove(signature_temp_path)
                    print("Arquivo de assinatura temporário removido com sucesso.")
                except Exception as e:
                    print(f"Aviso: Não foi possível remover o arquivo temporário: {e}")

    def cancel_sale(self):
        if not self.selected_sale_id:
            messagebox.showerror("Erro", "Selecione uma venda.")
            return

        sale = next((s for s in self.sales_data if str(s.get("id")) == str(self.selected_sale_id)), None)
        if not sale:
            messagebox.showerror("Erro", "Venda não encontrada.")
            return

        if sale.get("status") == "cancelled":
            messagebox.showinfo("Info", "Esta venda já foi cancelada.")
            return

        if not messagebox.askyesno("Confirmar", f"Deseja cancelar a venda Nº {sale.get('saleNumber', 'N/A')}?"):
            return

        try:
            result = self.api_client.cancel_sale(self.selected_sale_id)
            if result and "error" not in result:
                messagebox.showinfo("Sucesso", "Venda cancelada com sucesso.")
                self.load_sales()
            else:
                error_msg = result.get("error", "Erro desconhecido.") if result else "Falha na comunicação."
                messagebox.showerror("Erro", f"Falha ao cancelar a venda: {error_msg}")
        except Exception as e:
            messagebox.showerror("Erro", f"Ocorreu uma exceção ao cancelar a venda: {e}")
