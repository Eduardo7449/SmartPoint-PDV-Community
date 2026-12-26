# SmartPoint Admin Dashboard Local

Dashboard administrativa separada do PDV e da API.

Ela roda apenas em `localhost` e acessa o Firebase diretamente pelo Firebase Admin SDK.
O navegador nao recebe credenciais do Firebase; ele fala somente com o processo local.

## Instalar dependencia

```bash
python3 -m pip install -r admin_dashboard/requirements.txt
```

## Configurar credencial

Prefira ADMIN_DASHBOARD_FIREBASE_CREDENTIALS_FILE apontando para um arquivo fora do Git. A dashboard procura primeiro o JSON nestes caminhos locais; mantenha-os vazios:

- `admin_dashboard/service-account.json`
- `admin_dashboard/firebase-adminsdk.json`
- `service-account.json`
- `firebase-adminsdk.json`

## Rodar

```bash
python3 admin_dashboard/local_admin_dashboard.py --open
```

O terminal vai mostrar uma URL com `local_token`. Use essa URL para acessar a dashboard.

## O que mostra

- Total de estabelecimentos cadastrados.
- Estabelecimentos em teste gratis, teste expirado e assinatura ativa.
- Metricas globais: receita hoje/7 dias/30 dias, vendas, pedidos, fiado pendente, cadastros, catalogos ativos e integracoes conectadas.
- Metricas por estabelecimento: vendas hoje/ontem/7/30/90 dias, ticket medio, itens vendidos, descontos, formas de pagamento, produtos mais vendidos e vendas por dia.
- Metricas operacionais por estabelecimento: estoque, produtos sem imagem/categoria, clientes, fiado, pedidos, mesas, caixas, catalogo, delivery/retirada, assinatura e integracoes.
- Contagem e visualizacao dos cadastros: produtos, categorias, modificadores, perguntas, tamanhos, vendedores, fornecedores, clientes, mesas, pedidos, vendas, pre-vendas, caixa, configuracoes do catalogo e fiado.
