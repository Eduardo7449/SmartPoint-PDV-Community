const state = {
  token: new URLSearchParams(window.location.search).get("local_token") || "",
  collections: {},
  establishments: [],
  activeOwnerId: null,
  searchTimer: null,
};

const $ = (id) => document.getElementById(id);

function setStatus(message, isError = false) {
  const el = $("statusMessage");
  el.textContent = message;
  el.style.background = isError ? "#fee2e2" : "#e2e8f0";
  el.style.color = isError ? "#991b1b" : "#334155";
}

function formatMoney(value) {
  return Number(value || 0).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
  });
}

function formatNumber(value) {
  return Number(value || 0).toLocaleString("pt-BR", {
    maximumFractionDigits: 2,
  });
}

function formatDate(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString("pt-BR");
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function compactValue(value) {
  if (value === null || value === undefined || value === "") return "-";
  if (typeof value === "number") return String(value);
  if (typeof value === "boolean") return value ? "Sim" : "Nao";
  if (Array.isArray(value)) return `${value.length} item(ns)`;
  if (typeof value === "object") return JSON.stringify(value, null, 2);
  if (String(value).match(/^\d{4}-\d{2}-\d{2}T/)) return formatDate(value);
  return String(value);
}

function formatMetricValue(value, type = "number") {
  if (type === "money") return formatMoney(value);
  if (type === "date") return formatDate(value);
  if (type === "bool") return value ? "Sim" : "Nao";
  if (value === null || value === undefined || value === "") return "-";
  if (typeof value === "number") return formatNumber(value);
  return String(value);
}

async function api(path) {
  if (!state.token) {
    state.token = window.prompt("Cole o token local mostrado no terminal:") || "";
  }

  const response = await fetch(path, {
    headers: { "X-Local-Admin-Token": state.token },
    cache: "no-store",
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || payload.details || `Erro HTTP ${response.status}`);
  }
  return payload;
}

function statusChip(account) {
  const status = account?.status || "unknown";
  const label = account?.label || "Sem status";
  const days = account?.daysLeft;
  const suffix = days !== null && days !== undefined ? ` (${days}d)` : "";
  return `<span class="chip ${escapeHtml(status)}">${escapeHtml(label + suffix)}</span>`;
}

function renderSummary(summary) {
  $("totalEstablishments").textContent = summary.totalEstablishments || 0;
  $("trialActive").textContent = summary.trialActive || 0;
  $("endingSoon").textContent = summary.endingSoon || 0;
  $("trialExpired").textContent = summary.trialExpired || 0;
  $("paidActive").textContent = summary.paidActive || 0;
}

function metricCard(label, value, type = "number") {
  return `
    <article class="metric-card">
      <span>${escapeHtml(label)}</span>
      <strong>${escapeHtml(formatMetricValue(value, type))}</strong>
    </article>
  `;
}

function renderGlobalMetrics(metrics) {
  const grid = $("globalMetricsGrid");
  if (!grid) return;
  const counts = metrics?.counts || {};
  const sales = metrics?.sales || {};
  const orders = metrics?.orders || {};
  const debts = metrics?.debts || {};
  const integrations = metrics?.integrations || {};
  const catalog = metrics?.catalog || {};

  grid.innerHTML = [
    metricCard("Receita hoje", sales.revenueToday, "money"),
    metricCard("Vendas hoje", sales.salesToday),
    metricCard("Receita 7 dias", sales.revenue7Days, "money"),
    metricCard("Receita 30 dias", sales.revenue30Days, "money"),
    metricCard("Ticket medio 30d", sales.averageTicket30Days, "money"),
    metricCard("Pedidos hoje", orders.ordersToday),
    metricCard("Pedidos 30d", orders.orders30Days),
    metricCard("Fiado pendente", debts.pendingDebtAmount, "money"),
    metricCard("Dividas pendentes", debts.pendingDebts),
    metricCard("Produtos", counts.products),
    metricCard("Clientes", counts.customers),
    metricCard("Vendas total", counts.sales),
    metricCard("Pedidos total", counts.orders),
    metricCard("Mesas", counts.tables),
    metricCard("Pre-vendas", counts.preSales),
    metricCard("Catalogos ativos", catalog.activeCatalogs),
    metricCard("Modo evento", catalog.eventModeEstablishments),
    metricCard("MP conectado", integrations.mercadoPagoConnected),
    metricCard("PagBank conectado", integrations.pagBankConnected),
    metricCard("Stripe conectado", integrations.stripeConnected),
  ].join("");
}

function renderCollectionsSelect() {
  const select = $("collectionSelect");
  select.innerHTML = "";
  Object.entries(state.collections).forEach(([key, cfg]) => {
    const option = document.createElement("option");
    option.value = key;
    option.textContent = cfg.label || key;
    select.appendChild(option);
  });
}

function renderEstablishments(items) {
  const list = $("establishmentsList");
  $("establishmentsCount").textContent = items.length;
  list.innerHTML = "";

  if (!items.length) {
    list.innerHTML = `<div class="empty-state">Nenhum estabelecimento encontrado.</div>`;
    return;
  }

  items.forEach((item) => {
    const button = document.createElement("button");
    button.className = `establishment-item ${item.ownerId === state.activeOwnerId ? "active" : ""}`;
    button.type = "button";
    button.innerHTML = `
      <div class="establishment-row">
        <div>
          <div class="establishment-name">${escapeHtml(item.tradeName || "Sem nome")}</div>
          <div class="small muted">${escapeHtml(item.cnpj || item.corporateName || item.ownerId || "-")}</div>
        </div>
        ${statusChip(item.account)}
      </div>
    `;
    button.addEventListener("click", () => selectEstablishment(item.ownerId));
    list.appendChild(button);
  });
}

function collectionSearchParams() {
  const params = new URLSearchParams();
  const search = $("searchInput").value.trim();
  const status = $("statusFilter").value;
  if (search) params.set("search", search);
  if (status) params.set("status", status);
  params.set("counts", "1");
  return params;
}

async function loadSummary() {
  setStatus("Carregando resumo...");
  const payload = await api("/api/summary");
  state.collections = payload.collections || {};
  state.establishments = payload.establishments || [];
  renderSummary(payload.summary || {});
  renderGlobalMetrics(payload.globalMetrics || {});
  renderCollectionsSelect();
  setStatus("Resumo carregado");
}

async function loadEstablishments() {
  setStatus("Carregando estabelecimentos...");
  const payload = await api(`/api/establishments?${collectionSearchParams().toString()}`);
  state.establishments = payload.establishments || [];
  renderEstablishments(state.establishments);
  setStatus(`${state.establishments.length} estabelecimento(s) carregado(s)`);
}

function renderCounts(counts) {
  const grid = $("countsGrid");
  grid.innerHTML = "";
  Object.entries(state.collections).forEach(([key, cfg]) => {
    const article = document.createElement("article");
    article.innerHTML = `
      <span>${escapeHtml(cfg.label || key)}</span>
      <strong>${Number(counts?.[key] || 0)}</strong>
    `;
    grid.appendChild(article);
  });
}

function metricPill(label, value, type = "number") {
  return `
    <article class="metric-pill">
      <span>${escapeHtml(label)}</span>
      <strong>${escapeHtml(formatMetricValue(value, type))}</strong>
    </article>
  `;
}

function metricSection(title, metrics) {
  const items = metrics.filter(Boolean).join("");
  return `
    <section class="metric-section">
      <h3>${escapeHtml(title)}</h3>
      <div class="metric-section-grid">${items}</div>
    </section>
  `;
}

function mapMetricSection(title, map, type = "number") {
  const entries = Object.entries(map || {});
  if (!entries.length) return "";
  return metricSection(
    title,
    entries
      .sort((a, b) => String(a[0]).localeCompare(String(b[0])))
      .map(([key, value]) => metricPill(key, value, type))
  );
}

function renderAdvancedMetrics(detail) {
  const target = $("advancedMetrics");
  const sales = detail.salesMetrics || {};
  const op = detail.operationalMetrics || {};
  const products = op.products || {};
  const customers = op.customers || {};
  const orders = op.orders || {};
  const debts = op.debts || {};
  const tables = op.tables || {};
  const cash = op.cash || {};
  const catalog = op.catalog || {};
  const integrations = op.integrations || {};
  const account = detail.account || {};

  target.innerHTML = [
    metricSection("Vendas", [
      metricPill("Receita ontem", sales.yesterday?.revenue, "money"),
      metricPill("Vendas ontem", sales.yesterday?.count),
      metricPill("Receita 7 dias", sales.last7Days?.revenue, "money"),
      metricPill("Vendas 7 dias", sales.last7Days?.count),
      metricPill("Receita 90 dias", sales.last90Days?.revenue, "money"),
      metricPill("Vendas 90 dias", sales.last90Days?.count),
      metricPill("Itens vendidos", sales.itemsSold),
      metricPill("Itens por venda", sales.itemsPerSale),
      metricPill("Descontos", sales.totalDiscount, "money"),
      metricPill("Acrescimos", sales.totalSurcharge, "money"),
      metricPill("Maior venda", sales.highestSale?.total, "money"),
      metricPill("Periodo carregado", `${sales.loadedPeriodDays || 0} dias`, "text"),
    ]),
    metricSection("Produtos e estoque", [
      metricPill("Produtos cadastrados", products.totalProducts),
      metricPill("Visiveis online", products.visibleOnline),
      metricPill("Com imagem", products.withImage),
      metricPill("Sem imagem", products.withoutImage),
      metricPill("Sem categoria", products.withoutCategory),
      metricPill("Categorias usadas", products.distinctCategoriesInProducts),
      metricPill("Produtos simples", products.simpleProducts),
      metricPill("Produtos variaveis", products.variableProducts),
      metricPill("Unidades estoque", products.totalStockUnits),
      metricPill("Estoque baixo", products.lowStock),
      metricPill("Sem estoque", products.outOfStock),
      metricPill("Valor estoque", products.estimatedStockValue, "money"),
    ]),
    metricSection("Clientes e fiado", [
      metricPill("Clientes", customers.totalCustomers),
      metricPill("Com telefone", customers.withPhone),
      metricPill("Com e-mail", customers.withEmail),
      metricPill("Clientes com divida", customers.withDebt),
      metricPill("Divida em clientes", customers.customerDebtTotal, "money"),
      metricPill("Dividas pendentes", debts.pendingDebts),
      metricPill("Valor pendente", debts.pendingDebtAmount, "money"),
      metricPill("Dividas pagas", debts.paidDebts),
      metricPill("Pendentes +30 dias", debts.pendingDebtsOver30Days),
    ]),
    metricSection("Pedidos, mesas e caixa", [
      metricPill("Pedidos hoje", orders.ordersToday),
      metricPill("Pedidos 7 dias", orders.orders7Days),
      metricPill("Pedidos 30 dias", orders.orders30Days),
      metricPill("Receita pedidos 30d", orders.orders30DaysRevenue, "money"),
      metricPill("Mesas totais", tables.totalTables),
      metricPill("Mesas ocupadas", tables.occupiedTables),
      metricPill("Valor em mesas", tables.openTableAmount, "money"),
      metricPill("Itens em mesas", tables.openTableItems),
      metricPill("Caixas abertos", cash.openCashRegisters),
      metricPill("Caixas fechados", cash.closedCashRegisters),
      metricPill("Saldo caixas abertos", cash.openCashBalance, "money"),
    ]),
    metricSection("Catalogo e assinatura", [
      metricPill("URL catalogo", catalog.catalogUrlName || "-", "text"),
      metricPill("Catalogo ativo", catalog.hasCatalogUrl, "bool"),
      metricPill("Produtos no catalogo", catalog.visibleOnlineProducts),
      metricPill("Dias com horario", catalog.configuredOpeningDays),
      metricPill("Formas pagamento catalogo", catalog.catalogPaymentMethods),
      metricPill("Delivery", catalog.deliveryEnabled, "bool"),
      metricPill("Retirada", catalog.pickupEnabled, "bool"),
      metricPill("Pedido minimo", catalog.minimumOrder, "money"),
      metricPill("Taxa entrega", catalog.deliveryFee, "money"),
      metricPill("Plano pago", account.hasPaidPlan, "bool"),
      metricPill("Ativo ate", account.activeUntil, "date"),
      metricPill("Inicio teste", account.trialStartAt, "date"),
    ]),
    metricSection("Integracoes", [
      metricPill("Mercado Pago", integrations.mercadoPagoConnected, "bool"),
      metricPill("MP Pix", integrations.mercadoPagoPixEnabled, "bool"),
      metricPill("PagBank", integrations.pagBankConnected, "bool"),
      metricPill("Stripe", integrations.stripeConnected, "bool"),
      metricPill("Status Stripe", integrations.stripeStatus || "-", "text"),
    ]),
    mapMetricSection("Status das vendas", sales.statusCounts),
    mapMetricSection("Status dos pedidos", orders.orderStatusCounts),
    mapMetricSection("Tipos de entrega", orders.deliveryTypeCounts),
    mapMetricSection("Pagamento dos pedidos", orders.paymentMethodCounts),
    mapMetricSection("Status das mesas", tables.tableStatusCounts),
    mapMetricSection("Status dos caixas", cash.cashStatusCounts),
  ].join("");
}

function renderCompactList(el, items, renderer, emptyText) {
  el.innerHTML = "";
  if (!items || !items.length) {
    el.innerHTML = `<div class="compact-row muted">${escapeHtml(emptyText)}</div>`;
    return;
  }
  items.forEach((item) => {
    const row = document.createElement("div");
    row.className = "compact-row";
    row.innerHTML = renderer(item);
    el.appendChild(row);
  });
}

function renderPaymentMethods(methods) {
  renderCompactList(
    $("paymentMethods"),
    methods || [],
    (item) => `
      <span>${escapeHtml(item.method || "-")}<br><span class="small muted">${Number(item.count || 0)} pagamento(s)</span></span>
      <strong>${formatMoney(item.amount)}</strong>
    `,
    "Sem pagamentos no periodo"
  );
}

function renderDailySales(series) {
  renderCompactList(
    $("dailySales"),
    (series || []).slice(-14).reverse(),
    (item) => `
      <span>${escapeHtml(item.date || "-")}<br><span class="small muted">${Number(item.count || 0)} venda(s)</span></span>
      <strong>${formatMoney(item.revenue)}</strong>
    `,
    "Sem vendas no periodo"
  );
}

async function selectEstablishment(ownerId) {
  if (!ownerId) return;
  state.activeOwnerId = ownerId;
  renderEstablishments(state.establishments);
  $("emptyState").classList.add("hidden");
  $("detailContent").classList.remove("hidden");
  $("dataTableWrap").innerHTML = "";
  setStatus("Carregando detalhes...");

  const detail = await api(`/api/establishments/${encodeURIComponent(ownerId)}`);

  $("detailOwner").textContent = detail.ownerId || "-";
  $("detailName").textContent = detail.tradeName || "Sem nome";
  $("detailMeta").textContent = [detail.corporateName, detail.cnpj, detail.phone, detail.address]
    .filter(Boolean)
    .join(" | ") || "-";
  $("detailStatus").outerHTML = statusChip(detail.account).replace("<span", '<span id="detailStatus"');

  $("salesToday").textContent = formatMoney(detail.salesMetrics?.today?.revenue ?? detail.salesMetrics?.todayRevenue);
  $("salesPeriod").textContent = formatMoney(detail.salesMetrics?.last30Days?.revenue);
  $("salesCount").textContent = detail.salesMetrics?.last30Days?.count || 0;
  $("averageTicket").textContent = formatMoney(detail.salesMetrics?.last30Days?.averageTicket);

  renderCounts(detail.counts || {});
  renderAdvancedMetrics(detail);

  renderCompactList(
    $("topProducts"),
    detail.salesMetrics?.topProducts || [],
    (item) => `
      <span>${escapeHtml(item.name)}</span>
      <strong>${formatMoney(item.revenue)} / ${Number(item.quantity || 0).toLocaleString("pt-BR")} un</strong>
    `,
    "Sem vendas no periodo"
  );

  renderCompactList(
    $("recentSales"),
    detail.salesMetrics?.recentSales || [],
    (sale) => `
      <span>${escapeHtml(sale.saleNumber || sale.id || "-")}</span>
      <strong>${formatMoney(sale.total)}<br><span class="small muted">${formatDate(sale.date)}</span></strong>
    `,
    "Nenhuma venda recente"
  );

  renderPaymentMethods(detail.salesMetrics?.paymentMethods || []);
  renderDailySales(detail.salesMetrics?.dailySeries || []);

  setStatus("Detalhes carregados");
}

function chooseTableColumns(items) {
  const preferred = [
    "id",
    "name",
    "tradeName",
    "corporateName",
    "saleNumber",
    "status",
    "total",
    "price",
    "stock",
    "category",
    "customerName",
    "phone",
    "email",
    "createdAt",
    "updatedAt",
    "date",
  ];
  const found = new Set();
  items.forEach((item) => Object.keys(item || {}).forEach((key) => found.add(key)));
  const columns = preferred.filter((key) => found.has(key));
  Array.from(found).sort().forEach((key) => {
    if (columns.length < 8 && !columns.includes(key)) columns.push(key);
  });
  return columns.slice(0, 8);
}

async function loadCollectionData() {
  if (!state.activeOwnerId) return;
  const collection = $("collectionSelect").value;
  $("dataTableWrap").innerHTML = `<div class="empty-state">Carregando dados...</div>`;
  setStatus(`Carregando ${state.collections[collection]?.label || collection}...`);

  const payload = await api(
    `/api/establishments/${encodeURIComponent(state.activeOwnerId)}/data?collection=${encodeURIComponent(collection)}&limit=200`
  );
  renderDataTable(payload.items || []);
  setStatus(`${payload.count || 0} registro(s) carregado(s)`);
}

function renderDataTable(items) {
  const wrap = $("dataTableWrap");
  if (!items.length) {
    wrap.innerHTML = `<div class="empty-state">Nenhum registro nessa colecao.</div>`;
    return;
  }

  const columns = chooseTableColumns(items);
  const head = columns.map((key) => `<th>${escapeHtml(key)}</th>`).join("");
  const rows = items.map((item) => {
    const cells = columns.map((key) => {
      const value = compactValue(item[key]);
      const isJson = typeof item[key] === "object" && item[key] !== null;
      return `<td>${isJson ? `<pre>${escapeHtml(value)}</pre>` : escapeHtml(value)}</td>`;
    }).join("");
    return `<tr>${cells}</tr>`;
  }).join("");

  wrap.innerHTML = `<table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table>`;
}

function debounceLoadEstablishments() {
  clearTimeout(state.searchTimer);
  state.searchTimer = setTimeout(() => {
    loadEstablishments().catch((err) => setStatus(err.message, true));
  }, 250);
}

async function boot() {
  $("localInfo").innerHTML = `
    Rodando localmente.<br>
    Nenhum token Firebase fica no navegador.<br>
    Backend usado: Admin SDK local.
  `;

  $("refreshBtn").addEventListener("click", () => {
    loadSummary()
      .then(loadEstablishments)
      .catch((err) => setStatus(err.message, true));
  });
  $("searchInput").addEventListener("input", debounceLoadEstablishments);
  $("statusFilter").addEventListener("change", debounceLoadEstablishments);
  $("loadCollectionBtn").addEventListener("click", () => {
    loadCollectionData().catch((err) => setStatus(err.message, true));
  });
  $("collectionSelect").addEventListener("change", () => {
    loadCollectionData().catch((err) => setStatus(err.message, true));
  });

  try {
    await loadSummary();
    await loadEstablishments();
  } catch (err) {
    setStatus(err.message, true);
  }
}

boot();
