import customtkinter as ctk
import tkinter as tk


class HelpPanel(ctk.CTkFrame):
    """Painel de Ajuda do PDV com tópicos organizados por abas."""

    def __init__(self, parent, pdv_main=None):
        super().__init__(parent, fg_color="#FFFFFF")
        self.pdv_main = pdv_main
        self._build_ui()

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="#FFFFFF")
        header.pack(fill="x", padx=16, pady=(16, 8))

        ctk.CTkLabel(
            header,
            text="Ajuda do Smart Point PDV",
            font=("Montserrat", 20, "bold"),
            text_color="#111827",
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Guia rápido e completo sobre como usar o PDV",
            font=("Montserrat", 12),
            text_color="#6b7280",
        ).pack(anchor="w")

        # Busca rápida
        search_row = ctk.CTkFrame(self, fg_color="#FFFFFF")
        search_row.pack(fill="x", padx=16, pady=(0, 8))

        ctk.CTkLabel(search_row, text="Buscar:", font=("Montserrat", 12)).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = ctk.CTkEntry(search_row, textvariable=self.search_var, width=320)
        self.search_entry.pack(side="left", padx=(8, 8))
        ctk.CTkButton(search_row, text="Pesquisar", command=self._search_text, fg_color="#4361ee").pack(side="left")

        # Abas de conteúdo
        self.tabs = ctk.CTkTabview(self)
        self.tabs.pack(fill="both", expand=True, padx=16, pady=8)

        topics = {
            "Introdução": self._content_intro(),
            "Login e Sessão": self._content_login(),
            "Vendas": self._content_sales(),
            "Produtos": self._content_products(),
            "Comandas": self._content_comanda(),
            "Mesas": self._content_tables(),
            "Pagamentos": self._content_payments(),
            "Fiado": self._content_fiado(),
            "Impressão": self._content_printing(),
            "Atalhos": self._content_shortcuts(),
            "Modo Offline": self._content_offline(),
            "Relatórios": self._content_reports(),
            "Configurações": self._content_settings(),
            "Integrações": self._content_integrations(),
            "Resolução de Problemas": self._content_troubleshooting(),
        }

        self._textboxes = {}
        for title, text in topics.items():
            tab = self.tabs.add(title)
            tb = ctk.CTkTextbox(tab, wrap="word")
            tb.pack(fill="both", expand=True)
            tb.insert("1.0", text)
            tb.configure(state="disabled")
            self._textboxes[title] = tb

        # Rodapé
        footer = ctk.CTkFrame(self, fg_color="#FFFFFF")
        footer.pack(fill="x", padx=16, pady=(0, 12))
        ctk.CTkLabel(
            footer,
            text=(
                "Dica: use o campo de busca acima para encontrar termos como 'EAN', 'comanda', "
                "'fiado', 'impressão' ou 'offline'."
            ),
            font=("Montserrat", 11),
            text_color="#6b7280",
        ).pack(anchor="w")

    def _search_text(self):
        query = (self.search_var.get() or "").strip().lower()
        if not query:
            return
        current = self.tabs.get()
        if not self._highlight_in_tab(current, query):
            for name in self._textboxes:
                if name == current:
                    continue
                if self._highlight_in_tab(name, query):
                    self.tabs.set(name)
                    break

    def _highlight_in_tab(self, tab_name: str, query: str) -> bool:
        tb = self._textboxes.get(tab_name)
        if not tb:
            return False
        tb.configure(state="normal")
        try:
            tb.tag_delete("_hl")
        except Exception:
            pass
        tb.tag_config("_hl", background="#fde68a", foreground="#1f2937")
        text_all = tb.get("1.0", "end-1c")
        lower = text_all.lower()
        idx = lower.find(query)
        if idx == -1:
            tb.configure(state="disabled")
            return False
        start = self._int_to_index(text_all, idx)
        end = self._int_to_index(text_all, idx + len(query))
        tb.tag_add("_hl", start, end)
        tb.see(start)
        tb.configure(state="disabled")
        return True

    @staticmethod
    def _int_to_index(text: str, pos: int) -> str:
        line = text.count("\n", 0, pos) + 1
        last_nl = text.rfind("\n", 0, pos)
        col = pos if last_nl == -1 else pos - last_nl - 1
        return f"{line}.{col}"

    # ---- Conteúdos ----
    def _content_intro(self) -> str:
        return (
            "Bem-vindo ao Smart Point PDV!\n\n"
            "Este sistema permite realizar vendas rápidas, gerenciar produtos, clientes, mesas, comandas, "
            "pagamentos (incluindo fiado) e impressão de recibos.\n\n"
            "Navegue pelas abas acima para aprender como usar cada funcionalidade."
        )

    def _content_login(self) -> str:
        return (
            "Login e Sessão\n\n"
            "1) Informe seu e-mail e senha cadastrados.\n"
            "2) Caso esqueça a senha, utilize 'Esqueceu sua senha?'.\n"
            "3) Após logar, o PDV carrega dados de vendedores, produtos e configura integrações.\n\n"
            "Dica: se você marcar 'Lembrar-me', os dados de sessão serão salvos localmente."
        )

    def _content_sales(self) -> str:
        return (
            "Vendas (tela principal)\n\n"
            "- Busque produtos pelo campo 'Código / Comanda' digitando/escaneando o EAN e pressionando Enter.\n"
            "- Se não houver produto com o código informado, o PDV tenta carregar uma COMANDA com esse código.\n"
            "- Para buscar por nome, use F9 (abre painel flutuante).\n"
            "- Dê duplo clique em um item do carrinho para alterar a quantidade.\n"
            "- Use os botões: Adicionar Desconto, Adicionar Acréscimo, Limpar Carrinho.\n"
            "- Pressione F10 ou clique em 'FINALIZAR VENDA' para fechar a venda."
        )

    def _content_products(self) -> str:
        return (
            "Produtos\n\n"
            "- Cadastro e gerenciamento em Cadastros > Produtos.\n"
            "- Para produtos variáveis (com tamanhos), ao adicionar ao carrinho o PDV solicitará o tamanho.\n"
            "- Você pode consultar estoque em Consultas > Consulta de Estoque."
        )

    def _content_comanda(self) -> str:
        return (
            "Comandas por Código de Barras\n\n"
            "- Em Mesas, no topo direito, informe/escaneie o código de barras da comanda e clique em Adicionar.\n"
            "  Se a comanda existir, ela será aberta; senão, será criada. Em seguida, o modal de produtos abre.\n"
            "- Na tela principal do PDV, escaneie a comanda no campo 'Código / Comanda' para carregar seus itens no carrinho.\n"
            "- Ao finalizar a venda dos itens da comanda, o PDV libera automaticamente a mesa (exclui ou esvazia)."
        )

    def _content_tables(self) -> str:
        return (
            "Mesas\n\n"
            "- Cadastrar mesa: informe o nome em Mesas > Cadastrar Mesa.\n"
            "- Abrir mesa: clique em 'Abrir' na lista de mesas.\n"
            "- Adicionar produtos: clique em 'Adicionar Produto' (ou use a comanda).\n"
            "- Pagamento parcial: utilize 'Dividir Itens' para transferir itens ao pagamento e prosseguir.\n"
            "- Finalizar mesa: 'Finalizar' salva a venda e libera a mesa."
        )

    def _content_payments(self) -> str:
        return (
            "Pagamentos\n\n"
            "- O PDV suporta DINHEIRO, PIX, DÉBITO, CRÉDITO e FIADO (quando habilitado).\n"
            "- Em 'FINALIZAR VENDA', selecione os métodos necessárias (é possível dividir).\n"
            "- Para PIX integrado, confira 'Configurações > Integrações' (Mercado Pago).\n"
            "- Para FIADO, é obrigatório selecionar um cliente cadastrado e coletar assinatura."
        )

    def _content_fiado(self) -> str:
        return (
            "Fiado\n\n"
            "- Painel de Fiado: Sidebar > Financeiro/Consultas > Fiado (conforme menu).\n"
            "- Visualize clientes com dívidas, extrato e pagamentos.\n"
            "- Duplo clique em um cliente abre o extrato; no extrato é possível registrar pagamento.\n"
            "- As dívidas aparecem ordenadas por data (mais recentes primeiro)."
        )

    def _content_printing(self) -> str:
        return (
            "Impressão\n\n"
            "- O PDV imprime recibos em impressoras padrão do Windows.\n"
            "- Recibos listam itens, totais, pagamentos e (quando aplicável) assinatura do cliente.\n"
            "- Em Mesas/Fiado, também é possível reimprimir documentos selecionados."
        )

    def _content_shortcuts(self) -> str:
        return (
            "Atalhos de Teclado\n\n"
            "- Enter (campo Código/Comanda): busca produto ou carrega comanda.\n"
            "- F9: abrir busca por nome.\n"
            "- F10: finalizar venda.\n"
            "- F12: abrir painel de seleção de cliente (quando disponível).\n"
        )

    def _content_offline(self) -> str:
        return (
            "Modo Offline\n\n"
            "- Se a conexão falhar, o PDV entra em modo offline e salva vendas localmente.\n"
            "- Quando a conexão voltar, ele tenta sincronizar automaticamente as vendas pendentes.\n"
            "- O badge 'Modo Offline' aparece na sidebar quando ativo."
        )

    def _content_reports(self) -> str:
        return (
            "Relatórios\n\n"
            "- Relatórios e consultas (vendas, estoque, fiado) ficam disponíveis em 'Consultas'/'Relatórios'.\n"
            "- Alguns relatórios estão em desenvolvimento e podem ser ampliados conforme necessidade."
        )

    def _content_settings(self) -> str:
        return (
            "Configurações\n\n"
            "- Estabelecimento: dados do recibo (nome fantasia, endereço, CNPJ, telefone).\n"
            "- Formas de Pagamento: habilitar métodos e integrações (PIX).\n"
            "- Integrações: configure Mercado Pago, catálogo online e outras conexões.\n"
            "- Tema Claro/Escuro e Escala da UI: ajuste na sidebar (Configurações)."
        )

    def _content_integrations(self) -> str:
        return (
            "Integrações\n\n"
            "- Mercado Pago (PIX): gera QR Code e acompanha status de pagamento.\n"
            "- PagBank (OAuth2): conecte sua conta via OAuth para futuras integrações.\n"
            "- Catálogo Online: recebe pedidos em tempo real via Firestore (notificações no PDV).\n"
            "- Firestore: backend de dados seguro; algumas credenciais vêm do servidor."
        )

    def _content_troubleshooting(self) -> str:
        return (
            "Resolução de Problemas\n\n"
            "- Não imprime: verifique impressora padrão do Windows e cabos; tente reabrir o PDV.\n"
            "- Produto não encontrado: confirme EAN; tente busca por nome (F9); verifique cadastro.\n"
            "- Comanda não carrega: confirme que foi criada em Mesas e tente novamente.\n"
            "- PIX não gera QR: confira credenciais do Mercado Pago em Integrações.\n"
            "- Offline constante: confira sua internet; o PDV manterá vendas localmente até reconectar.\n"
        )
