# SmartPoint PDV Community

Ponto de venda em Python para pequenas lojas e restaurantes. Reúne caixa, vendas, pré-vendas, produtos, estoque, clientes, fiado, mesas, pedidos e relatórios. A interface de cozinha (KDS) abre no navegador local.

| Componente | Entrada |
| --- | --- |
| Desktop (CustomTkinter) | `client_desktop/pdv.py` |
| API (Flask e Firebase Admin) | `client_desktop/app.py` |
| Loja, cardápio e editor visual | `web/loja.html`, `web/cardapio.html`, `web/dash.html` |
| Painel administrativo local | [admin_dashboard](admin_dashboard/README.md) |

## Ambiente de desenvolvimento

Use Python 3.13 com Tk, Git e Node.js 22 para as verificações. No Linux, instale o pacote Tk da sua distribuição. Confira com `python3 -m tkinter`. Os exemplos usam macOS ou Linux.

```sh
git clone https://github.com/Eduardo7449/SmartPoint-PDV-Community.git
cd SmartPoint-PDV-Community
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
cp web/config.example.js web/config.js
```

1. Crie um projeto Firebase **exclusivo para testes**. Habilite Authentication por e-mail e senha e o Firestore. Para imagens, configure também o Storage.
2. Em `.env`, preencha `FIREBASE_PROJECT_ID`, `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN` e, se necessário, `FIREBASE_STORAGE_BUCKET`. Configure SMTP de teste e gere um segredo de verificação com `python -c "import secrets; print(secrets.token_hex(32))"`.
3. Somente no processo da API, defina `GOOGLE_APPLICATION_CREDENTIALS` com o caminho absoluto da conta de serviço, fora do repositório. A alternativa `FIREBASE_CREDENTIALS` aceita JSON em uma linha. Nunca use chaves administrativas no navegador ou no caixa.
4. Em `web/config.js`, informe apenas os dados públicos do app Firebase Web. Use o identificador do catálogo em `catalog` e a URL da API em `apiBase`, sem barra final. Para links de lojas, defina o sufixo do domínio em `catalogSuffix` e `CATALOG_SUFFIX`. O padrão `.example.test` é reservado para exemplos.
5. Restrinja as regras do Firestore por usuário e estabelecimento. O desktop lê o perfil `users/{uid}` e espera a função `pdv`. Revise as permissões de cadastro, funções e pagamentos antes de permitir acesso externo. Este projeto não fornece regras prontas para produção.

Em terminais separados, com a venv ativa, execute a partir da raiz:

```sh
# API local
GOOGLE_APPLICATION_CREDENTIALS="$HOME/.config/pdv/dev-service-account.json" python client_desktop/app.py
# Desktop, em outro terminal
cd client_desktop && python pdv.py
# Loja e editor, em outro terminal
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

Abra [a loja](http://localhost:8000/loja.html), [o cardápio](http://localhost:8000/cardapio.html) ou [o editor](http://localhost:8000/dash.html). A API usa `127.0.0.1:5000`. Sirva somente a pasta `web`, nunca a raiz do projeto.

## Limitações e segurança

- A API não distribui credenciais administrativas. A escuta direta de pedidos está desativada por padrão. Para testes locais, `PDV_ENABLE_SNAPSHOTS=1` exige credenciais locais do Google com permissões mínimas. Não distribua chaves de serviço aos operadores.
- O OAuth de Mercado Pago e PagBank ainda depende de credenciais locais em ambiente de desenvolvimento. Não inclua segredos em versões distribuídas. O fluxo precisa de troca de códigos no servidor antes de uso público. Use apenas sandbox. Webhooks exigem URLs próprias.
- A sessão e as vendas pendentes ficam em arquivos locais. Proteja o dispositivo e nunca compartilhe esses arquivos. O painel administrativo é exclusivo para operadores autorizados.
- Esta versão é para desenvolvimento. Não há certificação fiscal, garantia de produção ou validação de pagamentos reais.

## Verificação

```sh
python tools/check_public.py
python -m compileall -q client_desktop admin_dashboard tests
python -m unittest discover -s tests -v
for file in web/*.js admin_dashboard/static/*.js; do node --check "$file" || exit 1; done
```

O verificador examina o índice Git, inclusive arquivos já adicionados com `git add`. Ele é uma proteção adicional, não uma auditoria completa. Os testes de API usam dados simulados.

[Contribuir](CONTRIBUTING.md) · [Segurança](SECURITY.md) · [Licença MIT](LICENSE)
