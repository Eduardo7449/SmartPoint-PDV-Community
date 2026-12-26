const firebaseConfig = {
  apiKey: window.PDV_CONFIG.firebase.apiKey,
  authDomain: window.PDV_CONFIG.firebase.authDomain,
  projectId: window.PDV_CONFIG.firebase.projectId,
};
firebase.initializeApp(firebaseConfig);
const auth = firebase.auth();
const BACKEND_BASE_URL = window.PDV_CONFIG.apiBase;

// --- Elementos Globais do DOM e Variáveis ---
const show = id => document.getElementById(id)?.classList.remove('hidden');
const hide = id => document.getElementById(id)?.classList.add('hidden');
let salesChartInstance = null;
let paymentsChartInstance = null;

// Elementos para controle do menu mobile
const sidebar = document.getElementById('sidebar');
const menuBtn = document.getElementById('menuBtn');
const menuBackdrop = document.getElementById('menuBackdrop');

function setupProfessionalShell() {
    const collapseButton = document.getElementById('sidebarCollapseBtn');
    const searchInput = document.getElementById('globalSearch');
    const navItems = Array.from(document.querySelectorAll('.nav-link'));

    const applyCollapsedState = (collapsed) => {
        document.body.classList.toggle('sidebar-collapsed', !!collapsed);
        collapseButton?.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
        collapseButton?.setAttribute('aria-label', collapsed ? 'Expandir menu' : 'Recolher menu');
        collapseButton?.setAttribute('title', collapsed ? 'Expandir menu' : 'Recolher menu');
    };

    try {
        applyCollapsedState(localStorage.getItem('smartpoint.sidebarCollapsed') === '1');
    } catch (_) {
        applyCollapsedState(false);
    }

    collapseButton?.addEventListener('click', () => {
        const nextState = !document.body.classList.contains('sidebar-collapsed');
        applyCollapsedState(nextState);
        try {
            localStorage.setItem('smartpoint.sidebarCollapsed', nextState ? '1' : '0');
        } catch (_) {
            // A preferência visual não deve impedir o uso do painel.
        }
    });

    const filterNavigation = () => {
        const query = String(searchInput?.value || '').trim().toLocaleLowerCase('pt-BR');
        navItems.forEach(item => {
            const label = item.querySelector('.nav-label')?.textContent || item.textContent || '';
            item.hidden = !!query && !label.toLocaleLowerCase('pt-BR').includes(query);
        });
    };

    searchInput?.addEventListener('input', filterNavigation);
    searchInput?.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            searchInput.value = '';
            filterNavigation();
            searchInput.blur();
            return;
        }
        if (event.key === 'Enter') {
            const match = navItems.find(item => !item.hidden);
            if (match) {
                event.preventDefault();
                match.click();
                searchInput.value = '';
                filterNavigation();
            }
        }
    });

    document.addEventListener('keydown', event => {
        if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
            event.preventDefault();
            searchInput?.focus();
            searchInput?.select();
        }
    });
}

function setupBuilderInspectorPane() {
    const wrap = document.querySelector('.builder-wrap');
    const inspector = document.getElementById('builderElementInspector');
    const actions = document.querySelector('.builder-selection-actions');
    if (!wrap || !inspector || !actions || wrap.querySelector('.builder-inspector-pane')) return;

    const pane = document.createElement('aside');
    pane.className = 'builder-inspector-pane';
    pane.setAttribute('aria-label', 'Propriedades do elemento selecionado');

    const header = document.createElement('div');
    header.className = 'builder-inspector-head';
    header.innerHTML = `
        <div>
            <span>Inspector</span>
            <strong>Propriedades</strong>
        </div>
        <span class="builder-inspector-context">Seleção atual</span>
    `;

    pane.appendChild(header);
    pane.appendChild(inspector);
    pane.appendChild(actions);
    wrap.appendChild(pane);
}

// --- Helper para API ---
async function apiRequest(method, endpoint, { body = null, params = null } = {}) {
    const token = await auth.currentUser?.getIdToken();
    if (!token) throw new Error("Usuário não autenticado.");
    const url = new URL(`${BACKEND_BASE_URL.replace(/\/$/, '')}/${endpoint}`);
    if (params) Object.keys(params).forEach(k => url.searchParams.append(k, params[k]));
    const headers = { 'Authorization': `Bearer ${token}` };
    if (body) headers['Content-Type'] = 'application/json';
    const upperMethod = String(method || '').toUpperCase();
    // Evita cache em endpoints autenticados (Safari/Proxy/CDN)
    if (upperMethod === 'GET') {
        headers['Cache-Control'] = 'no-cache';
        headers['Pragma'] = 'no-cache';
    }
    try {
        const res = await fetch(url, { method: upperMethod || method, headers, body: body ? JSON.stringify(body) : undefined, cache: 'no-store' });
        if (!res.ok) {
            const errorData = await res.json().catch(() => ({ error: res.statusText }));
            throw new Error(errorData.error || `Erro ${res.status}`);
        }
        const text = await res.text();
        return text ? JSON.parse(text) : {};
    } catch (err) {
        console.error('API request error:', err);
        const authMsgEl = document.getElementById('authMsg');
        if (authMsgEl) authMsgEl.innerText = `Erro de API: ${err.message}`;
        throw err;
    }
}

// =======================================================
//   FUNÇÕES DE CONTROLE DO MENU MOBILE
// =======================================================

function toggleMobileMenu() {
    const isOpen = sidebar.classList.contains('open');

    if (isOpen) {
        closeMobileMenu();
    } else {
        openMobileMenu();
    }
}

function openMobileMenu() {
    sidebar.classList.add('open');
    menuBackdrop.classList.add('visible');
    document.body.style.overflow = 'hidden';

    // Adiciona listener para ESC key
    document.addEventListener('keydown', handleEscapeKey);
}

function closeMobileMenu() {
    sidebar.classList.remove('open');
    menuBackdrop.classList.remove('visible');
    document.body.style.overflow = 'auto';

    // Remove listener para ESC key
    document.removeEventListener('keydown', handleEscapeKey);
}

function handleEscapeKey(event) {
    if (event.key === 'Escape') {
        closeMobileMenu();
    }
}

// Fechar menu ao redimensionar janela para desktop
function handleResize() {
    if (window.innerWidth > 768) {
        closeMobileMenu();
    }
}

// =======================================================
//   FUNÇÕES DE CARREGAMENTO DE DADOS DAS VIEWS
// =======================================================

// Carrega o resumo do Dashboard principal
async function loadSummary(forceRefresh = false) {
    const refreshButton = document.getElementById('dashboardRefreshBtn');
    const updatedAt = document.getElementById('dashboardUpdatedAt');
    document.querySelectorAll('#dashboardView .metric-card, #dashboardView .panel').forEach(card => {
        card.classList.add('loading');
    });
    if (refreshButton) {
        refreshButton.disabled = true;
        refreshButton.classList.add('is-loading');
        refreshButton.textContent = '↻ Atualizando';
    }
    if (updatedAt) updatedAt.textContent = 'Sincronizando indicadores...';
    const recentOrders = document.getElementById('recentOrders');
    if (recentOrders) recentOrders.innerHTML = '<li class="empty-dashboard-state">Carregando movimentações...</li>';

    try {
        const summary = await apiRequest('GET', 'summary/today', {
            params: forceRefresh ? { force: '1' } : null
        });
        const weekly = summary.weeklySales || {};

        setDashboardText('vendasHoje', formatCurrency(summary.salesToday));
        setDashboardText('salesCountToday', String(summary.salesTodayCount || 0));
        setDashboardText('cancelledToday', `${summary.cancelledToday || 0} cancelamento${Number(summary.cancelledToday) === 1 ? '' : 's'}`);
        setDashboardText('ticketAverage', formatCurrency(summary.ticketAverage));
        setDashboardText('pedidosCount', String(summary.ordersToday || 0));
        setDashboardText('clientesCount', String(summary.customersTotal || 0));
        setDashboardText('activeProducts', String(summary.activeProducts || 0));
        setDashboardText('weeklyTotal', formatCurrency(weekly.total));
        setDashboardText('weeklyAverage', formatCurrency(weekly.dailyAverage));
        setDashboardText('weeklyBestDay', weekly.bestDay || 'Sem vendas');

        renderTrend('salesTrend', summary.salesChange, 'em relação a ontem');
        renderTrend('ordersTrend', summary.ordersChange, 'em relação a ontem');
        renderCashSummary(summary.openCash);
        renderRecentOrders(summary.recentOrders || []);
        renderSalesChart(weekly);
        renderPaymentsChart(summary.paymentBreakdown || []);
        renderDashboardTopProducts(summary.topProducts || []);
        renderDashboardAlerts(summary);

        const generatedAt = summary.generatedAt ? new Date(summary.generatedAt) : new Date();
        if (updatedAt) {
            updatedAt.textContent = `Atualizado às ${generatedAt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}`;
        }
    } catch (err) {
        console.error('Erro ao carregar summary:', err);
        showErrorMessage('Erro ao carregar dados do dashboard');
        if (updatedAt) updatedAt.textContent = 'Não foi possível atualizar';
        if (recentOrders) recentOrders.innerHTML = '<li class="empty-dashboard-state">Erro ao carregar os pedidos.</li>';
    } finally {
        document.querySelectorAll('#dashboardView .metric-card, #dashboardView .panel').forEach(card => {
            card.classList.remove('loading');
        });
        if (refreshButton) {
            refreshButton.disabled = false;
            refreshButton.classList.remove('is-loading');
            refreshButton.textContent = '↻ Atualizar';
        }
    }
}

function setDashboardText(id, value) {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
}

function renderTrend(id, rawValue, suffix) {
    const element = document.getElementById(id);
    if (!element) return;
    const value = Number(rawValue || 0);
    element.classList.remove('trend-up', 'trend-down');
    if (!Number.isFinite(value) || value === 0) {
        element.textContent = 'Mesmo resultado de ontem';
        return;
    }
    const isPositive = value > 0;
    element.classList.add(isPositive ? 'trend-up' : 'trend-down');
    element.textContent = `${isPositive ? '↑' : '↓'} ${Math.abs(value).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}% ${suffix}`;
}

function renderCashSummary(openCash) {
    if (!openCash) {
        setDashboardText('cashCurrent', 'Fechado');
        setDashboardText('cashStatus', 'Nenhum caixa aberto');
        return;
    }
    setDashboardText('cashCurrent', formatCurrency(openCash.currentAmount ?? openCash.initialAmount));
    const openedAt = openCash.openDate ? new Date(openCash.openDate) : null;
    const detail = openedAt && !Number.isNaN(openedAt.getTime())
        ? `Aberto às ${openedAt.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}`
        : 'Caixa aberto';
    setDashboardText('cashStatus', detail);
}

// Carrega a análise de Produtos Mais Vendidos
async function loadTopProducts() {
    const sortBy = document.getElementById('topProductsSort').value;
    const dateRange = document.getElementById('topProductsDateFilter').value;

    console.log(`[FRONTEND] Iniciando loadTopProducts. Período: ${dateRange}, Ordenação: ${sortBy}`);

    const listEl = document.getElementById('topProductsList');
    listEl.innerHTML = '<li><div class="loading-spinner">⟳</div> Carregando análise...</li>';

    try {
        const products = await apiRequest('GET', 'products/top-selling', {
            params: {
                sort_by: sortBy,
                date_range: dateRange
            }
        });

        listEl.innerHTML = '';

        if (products && products.length > 0) {
            products.forEach((p, index) => {
                const li = document.createElement('li');
                li.className = 'list-item fade-in';
                li.style.animationDelay = `${index * 0.1}s`;
                li.innerHTML = `
                    <div class="product-name">${p.productName}</div>
                    <div class="product-stats">
                        <div class="muted">${p.totalQuantitySold} vendidos</div>
                        <div><strong>${formatCurrency(p.totalRevenue)}</strong></div>
                    </div>
                `;
                listEl.appendChild(li);
            });
        } else {
            listEl.innerHTML = '<li class="muted">Nenhum produto vendido no período selecionado.</li>';
        }

    } catch (error) {
        console.error("[FRONTEND] ERRO na função loadTopProducts:", error);
        listEl.innerHTML = '<li class="error">Erro ao carregar análise. Tente novamente.</li>';
        showErrorMessage('Erro ao carregar produtos mais vendidos');
    }
}

async function loadConfigView() {
    const editor = document.getElementById('customCssEditor');
    const statusEl = document.getElementById('cssSaveStatus');

    editor.disabled = true;
    statusEl.innerText = 'Carregando configurações...';

    try {
        const settings = await apiRequest('GET', 'catalog-settings');
        // Se settings for null ou undefined, trata como um objeto vazio
        editor.value = (settings || {}).customCss || '';
        statusEl.innerText = 'Configurações carregadas.';
    } catch (error) {
        console.error("Erro ao carregar configurações de CSS:", error);
        statusEl.innerText = 'Erro ao carregar configurações.';
        showErrorMessage('Não foi possível carregar as configurações do catálogo.');
    } finally {
        editor.disabled = false;
        setTimeout(() => { statusEl.innerText = ''; }, 3000);
    }
}

// =======================================================
//   FUNÇÕES DE RENDERIZAÇÃO AUXILIARES
// =======================================================

function renderRecentOrders(orders) {
    const listEl = document.getElementById('recentOrders');
    if (!listEl) return;
    listEl.innerHTML = '';

    if (!orders.length) {
        listEl.innerHTML = '<li class="empty-dashboard-state">Nenhum pedido recente.</li>';
        return;
    }

    orders.forEach((order, index) => {
        const status = String(order.status || 'pending').toLowerCase();
        const li = document.createElement('li');
        li.className = 'fade-in';
        li.style.animationDelay = `${index * 0.05}s`;
        li.innerHTML = `
            <div class="recent-order-id">
                <strong>#${escapeHtml(String(order.id || '').substring(0, 8).toUpperCase())}</strong>
                <small>${escapeHtml(formatRelativeTime(order.createdAt))}</small>
            </div>
            <div class="recent-order-customer">${escapeHtml(order.customerName || 'Cliente não informado')}</div>
            <span class="order-status ${escapeHtml(status)}">${escapeHtml(formatOrderStatus(status))}</span>
            <strong class="recent-order-total">${formatCurrency(order.total || 0)}</strong>
        `;
        listEl.appendChild(li);
    });
}

function renderDashboardTopProducts(products) {
    const list = document.getElementById('dashboardTopProducts');
    if (!list) return;
    list.innerHTML = '';
    if (!products.length) {
        list.innerHTML = '<li class="empty-dashboard-state">As vendas da semana formarão este ranking.</li>';
        return;
    }
    products.forEach((product, index) => {
        const item = document.createElement('li');
        item.innerHTML = `
            <span class="ranking-position">${index + 1}</span>
            <div class="ranking-info">
                <strong>${escapeHtml(product.name || 'Produto')}</strong>
                <small>${formatQuantity(product.quantity)} vendido${Number(product.quantity) === 1 ? '' : 's'}</small>
            </div>
            <strong class="ranking-revenue">${formatCurrency(product.revenue)}</strong>
        `;
        list.appendChild(item);
    });
}

function renderDashboardAlerts(summary) {
    const list = document.getElementById('dashboardAlerts');
    if (!list) return;
    const alerts = [];
    const outOfStock = Number(summary.outOfStockCount || 0);
    const lowStock = Number(summary.lowStockCount || 0);
    const pendingOrders = Number((summary.orderStatuses || {}).pending || 0);
    const preparingOrders = Number((summary.orderStatuses || {}).preparing || 0);

    if (outOfStock > 0) {
        alerts.push({ icon: '!', title: `${outOfStock} produto${outOfStock === 1 ? '' : 's'} sem estoque`, detail: 'Revise o estoque antes da próxima venda.' });
    }
    if (lowStock > 0) {
        alerts.push({ icon: '↓', title: `${lowStock} produto${lowStock === 1 ? '' : 's'} com estoque baixo`, detail: (summary.lowStockProducts || []).slice(0, 3).map(item => item.name).join(', ') || 'Reposição recomendada.' });
    }
    if (pendingOrders + preparingOrders > 0) {
        alerts.push({ icon: '≡', title: `${pendingOrders + preparingOrders} pedido${pendingOrders + preparingOrders === 1 ? '' : 's'} em andamento`, detail: 'Acompanhe o fluxo para evitar atrasos.' });
    }
    if (!summary.openCash) {
        alerts.push({ icon: '□', title: 'Caixa fechado', detail: 'Abra o caixa antes de iniciar a operação.' });
    }
    if (!alerts.length) {
        alerts.push({ icon: '✓', title: 'Operação em dia', detail: 'Nenhum alerta crítico neste momento.', success: true });
    }

    list.innerHTML = '';
    alerts.slice(0, 5).forEach(alert => {
        const item = document.createElement('li');
        item.innerHTML = `
            <span class="alert-icon${alert.success ? ' success' : ''}">${alert.icon}</span>
            <div class="alert-info"><strong>${escapeHtml(alert.title)}</strong><small>${escapeHtml(alert.detail)}</small></div>
            <span aria-hidden="true">›</span>
        `;
        list.appendChild(item);
    });
    setDashboardText('alertsCount', String(alerts.filter(alert => !alert.success).length));
}

function formatQuantity(value) {
    return Number(value || 0).toLocaleString('pt-BR', { maximumFractionDigits: 2 });
}

function formatRelativeTime(value) {
    const date = value ? new Date(value) : null;
    if (!date || Number.isNaN(date.getTime())) return 'Data não informada';
    const diffMinutes = Math.max(0, Math.floor((Date.now() - date.getTime()) / 60000));
    if (diffMinutes < 1) return 'Agora';
    if (diffMinutes < 60) return `Há ${diffMinutes} min`;
    const hours = Math.floor(diffMinutes / 60);
    if (hours < 24) return `Há ${hours}h`;
    return date.toLocaleDateString('pt-BR', { day: '2-digit', month: 'short' });
}

function formatOrderStatus(status) {
    const labels = {
        pending: 'Pendente',
        preparing: 'Preparando',
        processing: 'Processando',
        ready: 'Pronto',
        completed: 'Concluído',
        finished: 'Finalizado',
        delivered: 'Entregue',
        cancelled: 'Cancelado',
        canceled: 'Cancelado'
    };
    return labels[status] || status || 'Pendente';
}

// =======================================================
//   LIVE BUILDER (Shopify-like)
// =======================================================

const MAX_BUILDER_BANNERS = 3;
const CATEGORY_ICON_LIMIT = 12;
const BEST_SELLERS_COLLECTION_ID = '__best_sellers__';
const BEST_SELLERS_COLLECTION = Object.freeze({
  id: BEST_SELLERS_COLLECTION_ID,
  title: 'Produtos mais vendidos',
  subtitle: 'Destaque automático com até 8 produtos da loja.',
  dynamic: true,
  productCountLabel: 'Coleção automática'
});
const PRODUCT_SHOWCASE_LAYOUTS = Object.freeze(['mosaic', 'grid', 'carousel', 'list']);
const DEFAULT_PRODUCT_SHOWCASE = Object.freeze({ visible: true, layout: 'mosaic', limit: 6 });
const DEFAULT_PRODUCT_REVIEWS = Object.freeze({ enabled: false, allowComments: true, visibleCount: 10 });

const DEFAULT_BUILDER_SECTIONS = ['hero','search','categories','products','collections'];

const builderState = {
  sections: DEFAULT_BUILDER_SECTIONS.slice(),
  visibility: { hero: true, search: true, categories: true },
  theme: { primary: '#000000', text: '#000000', header: '#ffffff' },
  header: {
    visible: true,
    sticky: true,
    showTopbar: true,
    showSearch: true,
    showAccount: true,
    showCart: true,
    showMenu: true,
    background: '#ffffff',
    text: '#151713',
    topbarBackground: '#11130f',
    topbarText: '#ffffff',
    logoSize: 44,
    searchPlaceholder: 'Buscar produtos...',
    links: {
      products: '/produtos',
      categories: '#categorias',
      about: '#sobre',
      contact: '#contato'
    }
  },
  footer: {
    visible: true,
    showConfidence: true,
    background: '#11130f',
    text: '#bfc5bb',
    heading: '#ffffff',
    links: {
      about: '#sobre',
      contact: '#contato',
      blog: '#',
      tracking: '#',
      returns: '#',
      faq: '#',
      terms: '#',
      privacy: '#',
      cookies: '#'
    }
  },
  banner: '',
  banners: ['', '', ''],
  socialLinks: { instagram: '', facebook: '', twitter: '' },
  support: { accent: '#00b27a', headerFrom: '#0f172a', headerTo: '#1f2937' },
  installments: { enabled: true, max: 12, allInterestFree: true, interestFree: 12, interestRate: 0 },
  categoryIcons: [],
  collections: [],
  productShowcase: Object.assign({}, DEFAULT_PRODUCT_SHOWCASE),
  productReviews: Object.assign({}, DEFAULT_PRODUCT_REVIEWS),
  content: {},
  contentStyles: {}
};

const CONTENT_LIMITS = {
  'topbar.message': 90,
  'header.accountGuest': 32,
  'header.accountHint': 32,
  'header.accountLogged': 32,
  'header.nav.products': 28,
  'header.nav.categories': 28,
  'header.nav.about': 28,
  'header.nav.contact': 28,
  'header.searchQuickTitle': 40,
  'header.searchAll': 48,
  'page.empty': 80,
  'assurance.secure.title': 42,
  'assurance.secure.subtitle': 60,
  'assurance.payment.title': 42,
  'assurance.payment.subtitle': 60,
  'assurance.delivery.title': 42,
  'assurance.delivery.subtitle': 60,
  'assurance.service.title': 42,
  'assurance.service.subtitle': 60,
  'featured.eyebrow': 40,
  'featured.title': 90,
  'featured.cta': 40,
  'loop.products': 40,
  'loop.secure': 40,
  'loop.service': 40,
  'loop.payment': 40,
  'catalog.breadcrumb.home': 24,
  'catalog.breadcrumb.products': 24,
  'catalog.eyebrow': 40,
  'catalog.title': 100,
  'catalog.description': 220,
  'filters.kicker': 40,
  'filters.title': 32,
  'filters.categories': 32,
  'filters.availability': 32,
  'filters.allProducts': 40,
  'filters.available': 32,
  'filters.configurable': 32,
  'filters.priceRange': 32,
  'filters.minimum': 24,
  'filters.maximum': 24,
  'filters.clear': 32,
  'filters.mobileCta': 24,
  'filters.quickAll': 24,
  'filters.quickAvailable': 32,
  'filters.quickConfigurable': 32,
  'filters.sortLabel': 32,
  'recent.eyebrow': 40,
  'recent.title': 80,
  'recent.clear': 32,
  'cart.kicker': 32,
  'cart.title': 32,
  'cart.totalLabel': 24,
  'cart.checkout': 40,
  'cart.assurance': 70,
  'product.stickyCta': 32,
  'pwa.install': 28,
  'hero.tag': 40,
  'hero.title': 80,
  'hero.subtitle': 200,
  'hero.ctaPrimary': 28,
  'hero.ctaSecondary': 28,
  'hero.badge1': 40,
  'hero.badge2': 40,
  'hero.card1.title': 40,
  'hero.card1.desc': 140,
  'hero.card1.badge': 24,
  'hero.card2.title': 40,
  'hero.card2.desc': 140,
  'hero.card2.badge': 24,
  'categories.eyebrow': 40,
  'categories.title': 80,
  'products.eyebrow': 40,
  'products.title': 80,
  'products.cta': 40,
  'newsletter.eyebrow': 40,
  'newsletter.title': 100,
  'newsletter.subtitle': 220,
  'newsletter.cta': 32,
  'support.label': 28,
  'support.title': 40,
  'support.subtitle': 80,
  'support.phone.title': 22,
  'support.phone.number': 40,
  'support.phone.caption': 60,
  'support.whatsapp.title': 22,
  'support.whatsapp.number': 40,
  'support.whatsapp.name': 40,
  'support.email.title': 22,
  'support.email.address': 60,
  'support.hours.title': 40,
  'support.hours.line1': 60,
  'support.hours.line2': 60,
  'footer.store.title': 32,
  'footer.store.about': 36,
  'footer.store.contact': 36,
  'footer.store.blog': 36,
  'footer.help.title': 32,
  'footer.help.tracking': 36,
  'footer.help.returns': 36,
  'footer.help.faq': 36,
  'footer.legal.title': 32,
  'footer.legal.terms': 36,
  'footer.legal.privacy': 36,
  'footer.legal.cookies': 36,
  'footer.social.title': 32,
  'footer.social.instagram': 32,
  'footer.social.facebook': 32,
  'footer.social.twitter': 32,
  'footer.confidence.secure': 48,
  'footer.confidence.service': 48,
  'footer.confidence.protected': 48
};

function normalizeHexColor(value){
  const raw = (value || '').toString().trim();
  const hex3 = raw.match(/^#([0-9a-fA-F]{3})$/);
  if (hex3) {
    const expanded = hex3[1].split('').map(ch => ch + ch).join('');
    return `#${expanded.toLowerCase()}`;
  }
  const hex6 = raw.match(/^#([0-9a-fA-F]{6})$/);
  if (hex6) return `#${hex6[1].toLowerCase()}`;
  return '';
}

function sanitizeSupportConfig(raw = {}){
  const defaults = { accent: '#00b27a', headerFrom: '#0f172a', headerTo: '#1f2937' };
  const cfg = Object.assign({}, defaults, raw || {});
  const accent = normalizeHexColor(cfg.accent) || defaults.accent;
  const headerFrom = normalizeHexColor(cfg.headerFrom) || defaults.headerFrom;
  const headerTo = normalizeHexColor(cfg.headerTo) || defaults.headerTo;
  return { accent, headerFrom, headerTo };
}

function sanitizeProductShowcaseConfig(raw = {}){
  const source = raw && typeof raw === 'object' ? raw : {};
  const layout = PRODUCT_SHOWCASE_LAYOUTS.includes(source.layout)
    ? source.layout
    : DEFAULT_PRODUCT_SHOWCASE.layout;
  const parsedLimit = Number.parseInt(source.limit, 10);
  const limit = [3, 4, 6, 8].includes(parsedLimit) ? parsedLimit : DEFAULT_PRODUCT_SHOWCASE.limit;
  return {
    visible: source.visible !== false,
    layout,
    limit
  };
}

function sanitizeProductReviewsConfig(raw = {}){
  const source = raw && typeof raw === 'object' ? raw : {};
  const visibleCount = Number.parseInt(source.visibleCount, 10);
  return {
    enabled: source.enabled === true,
    allowComments: source.allowComments !== false,
    visibleCount: [5, 10, 20].includes(visibleCount)
      ? visibleCount
      : DEFAULT_PRODUCT_REVIEWS.visibleCount
  };
}

function sanitizeBuilderLink(value, fallback = '#'){
  const raw = typeof value === 'string' ? value.trim().slice(0, 500) : '';
  if (!raw) return fallback;
  if (/^(?:https?:\/\/|mailto:|tel:|\/(?!\/)|#)/i.test(raw)) return raw;
  return fallback;
}

function sanitizeHeaderConfig(raw = {}, legacyHeaderColor = '#ffffff'){
  const defaults = {
    visible: true,
    sticky: true,
    showTopbar: true,
    showSearch: true,
    showAccount: true,
    showCart: true,
    showMenu: true,
    background: normalizeHexColor(legacyHeaderColor) || '#ffffff',
    text: '#151713',
    topbarBackground: '#11130f',
    topbarText: '#ffffff',
    logoSize: 44,
    searchPlaceholder: 'Buscar produtos...',
    links: {
      products: '/produtos',
      categories: '#categorias',
      about: '#sobre',
      contact: '#contato'
    }
  };
  const cfg = Object.assign({}, defaults, raw || {});
  const rawLinks = Object.assign({}, defaults.links, raw?.links || {});
  return {
    visible: cfg.visible !== false,
    sticky: cfg.sticky !== false,
    showTopbar: cfg.showTopbar !== false,
    showSearch: cfg.showSearch !== false,
    showAccount: cfg.showAccount !== false,
    showCart: cfg.showCart !== false,
    showMenu: cfg.showMenu !== false,
    background: normalizeHexColor(cfg.background) || defaults.background,
    text: normalizeHexColor(cfg.text) || defaults.text,
    topbarBackground: normalizeHexColor(cfg.topbarBackground) || defaults.topbarBackground,
    topbarText: normalizeHexColor(cfg.topbarText) || defaults.topbarText,
    logoSize: Math.min(96, Math.max(24, parseInt(cfg.logoSize, 10) || defaults.logoSize)),
    searchPlaceholder: String(cfg.searchPlaceholder || defaults.searchPlaceholder).trim().slice(0, 80) || defaults.searchPlaceholder,
    links: {
      products: sanitizeBuilderLink(rawLinks.products, defaults.links.products),
      categories: sanitizeBuilderLink(rawLinks.categories, defaults.links.categories),
      about: sanitizeBuilderLink(rawLinks.about, defaults.links.about),
      contact: sanitizeBuilderLink(rawLinks.contact, defaults.links.contact)
    }
  };
}

function sanitizeFooterConfig(raw = {}){
  const defaults = {
    visible: true,
    showConfidence: true,
    background: '#11130f',
    text: '#bfc5bb',
    heading: '#ffffff',
    links: {
      about: '#sobre',
      contact: '#contato',
      blog: '#',
      tracking: '#',
      returns: '#',
      faq: '#',
      terms: '#',
      privacy: '#',
      cookies: '#'
    }
  };
  const cfg = Object.assign({}, defaults, raw || {});
  const rawLinks = Object.assign({}, defaults.links, raw?.links || {});
  const links = {};
  Object.keys(defaults.links).forEach(key => {
    links[key] = sanitizeBuilderLink(rawLinks[key], defaults.links[key]);
  });
  return {
    visible: cfg.visible !== false,
    showConfidence: cfg.showConfidence !== false,
    background: normalizeHexColor(cfg.background) || defaults.background,
    text: normalizeHexColor(cfg.text) || defaults.text,
    heading: normalizeHexColor(cfg.heading) || defaults.heading,
    links
  };
}

function normalizeBannerArray(source, fallback){
  const normalized = Array(MAX_BUILDER_BANNERS).fill('');
  if (Array.isArray(source)) {
    source.forEach((val, idx) => {
      if (idx >= MAX_BUILDER_BANNERS) return;
      normalized[idx] = typeof val === 'string' ? val.trim() : '';
    });
  }
  if (!normalized.find(Boolean) && typeof fallback === 'string' && fallback.trim()) {
    normalized[0] = fallback.trim();
  }
  return normalized;
}

function clampContentValue(key, value){
  const str = value == null ? '' : String(value);
  const limit = CONTENT_LIMITS[key];
  return limit ? str.slice(0, limit) : str;
}

function normalizeContentObject(content){
  const normalized = {};
  Object.keys(content || {}).forEach(key => {
    normalized[key] = clampContentValue(key, content[key]);
  });
  return normalized;
}

function clampBuilderNumber(value, min, max, fallback = ''){
  if (value === '' || value == null) return fallback;
  const number = Number(value);
  if (!Number.isFinite(number)) return fallback;
  return Math.max(min, Math.min(max, number));
}

function sanitizeEditableWidth(value){
  const raw = String(value || '').trim().toLowerCase();
  if (!raw) return '';
  const match = raw.match(/^(\d+(?:\.\d+)?)(px|%)$/);
  if (!match) return '';
  const amount = Math.max(0, Math.min(match[2] === '%' ? 100 : 2400, Number(match[1])));
  return `${amount}${match[2]}`;
}

function sanitizeEditableContentStyle(raw = {}){
  const style = {};
  const fontSize = clampBuilderNumber(raw.fontSize, 10, 160);
  const lineHeight = clampBuilderNumber(raw.lineHeight, .8, 3);
  const letterSpacing = clampBuilderNumber(raw.letterSpacing, -5, 30);
  const opacity = clampBuilderNumber(raw.opacity, 10, 100);
  const rotation = clampBuilderNumber(raw.rotation, -180, 180);
  const marginTop = clampBuilderNumber(raw.marginTop, 0, 300);
  const marginBottom = clampBuilderNumber(raw.marginBottom, 0, 300);
  const textAlign = ['left', 'center', 'right'].includes(raw.textAlign) ? raw.textAlign : '';
  const fontWeight = ['400', '500', '600', '700', '800', '900'].includes(String(raw.fontWeight || ''))
    ? String(raw.fontWeight)
    : '';
  const color = normalizeHexColor(raw.color);
  const width = sanitizeEditableWidth(raw.width);

  if (fontSize !== '') style.fontSize = fontSize;
  if (textAlign) style.textAlign = textAlign;
  if (color) style.color = color;
  if (fontWeight) style.fontWeight = fontWeight;
  if (width) style.width = width;
  if (lineHeight !== '') style.lineHeight = lineHeight;
  if (letterSpacing !== '') style.letterSpacing = letterSpacing;
  if (opacity !== '') style.opacity = opacity;
  if (rotation !== '') style.rotation = rotation;
  if (marginTop !== '') style.marginTop = marginTop;
  if (marginBottom !== '') style.marginBottom = marginBottom;
  return style;
}

function sanitizeEditableContentStyles(raw = {}){
  const result = {};
  Object.entries(raw || {}).forEach(([key, value]) => {
    if (!key || typeof value !== 'object' || Array.isArray(value)) return;
    const sanitized = sanitizeEditableContentStyle(value);
    if (Object.keys(sanitized).length) result[String(key).slice(0, 120)] = sanitized;
  });
  return result;
}

function applyEditableContentStyles(root, rawStyles = {}){
  if (!root?.querySelectorAll) return;
  const styles = sanitizeEditableContentStyles(rawStyles);
  root.querySelectorAll('[data-editable]').forEach(el => {
    const key = el.getAttribute('data-editable') || '';
    const style = styles[key] || null;
    const ownedProperties = [
      'font-size', 'text-align', 'color', 'font-weight', 'width', 'max-width',
      'line-height', 'letter-spacing', 'opacity', 'rotate', 'margin-top',
      'margin-bottom', 'display'
    ];
    if (!style) {
      if (el.dataset.builderContentStyled === '1') {
        ownedProperties.forEach(property => el.style.removeProperty(property));
        delete el.dataset.builderContentStyled;
      }
      return;
    }

    ownedProperties.forEach(property => el.style.removeProperty(property));
    if (style.fontSize != null) el.style.fontSize = `${style.fontSize}px`;
    if (style.textAlign) el.style.textAlign = style.textAlign;
    if (style.color) el.style.color = style.color;
    if (style.fontWeight) el.style.fontWeight = style.fontWeight;
    if (style.width) {
      el.style.width = style.width;
      el.style.maxWidth = '100%';
    }
    if (style.lineHeight != null) el.style.lineHeight = String(style.lineHeight);
    if (style.letterSpacing != null) el.style.letterSpacing = `${style.letterSpacing}px`;
    if (style.opacity != null) el.style.opacity = String(style.opacity / 100);
    if (style.rotation != null) el.style.rotate = `${style.rotation}deg`;
    if (style.marginTop != null) el.style.marginTop = `${style.marginTop}px`;
    if (style.marginBottom != null) el.style.marginBottom = `${style.marginBottom}px`;
    if (style.width || style.rotation != null || style.marginTop != null || style.marginBottom != null) {
      const tag = el.tagName?.toLowerCase();
      if (['span', 'small', 'strong', 'em'].includes(tag)) el.style.display = 'inline-block';
    }
    el.dataset.builderContentStyled = '1';
  });
}

// =======================================================
//   PAGES BUILDER
// =======================================================

const PAGE_ROUTE_PREFIX = '';

const pagesState = {
  items: [],
  selectedId: null,
  slugTouched: false,
  publicBaseUrl: ''
};

function slugifyPage(value){
  return String(value || '')
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function normalizePageEntry(entry = {}){
  const title = typeof entry.title === 'string' ? entry.title.trim() : '';
  const rawSlug = typeof entry.slug === 'string' ? entry.slug.trim() : (typeof entry.id === 'string' ? entry.id.trim() : '');
  const slug = slugifyPage(rawSlug || title);
  if (!slug) return null;
  return {
    id: slug,
    slug,
    title: title || slug,
    favicon: typeof entry.favicon === 'string' ? entry.favicon.trim() : '',
    html: typeof entry.html === 'string' ? entry.html : '',
    updatedAt: entry.updatedAt || ''
  };
}

function normalizePagesList(raw){
  if (!Array.isArray(raw)) return [];
  const map = new Map();
  raw.forEach(entry => {
    const normalized = normalizePageEntry(entry);
    if (!normalized) return;
    map.set(normalized.id, normalized);
  });
  return Array.from(map.values());
}

function ensureUniquePageSlug(slug, items = [], currentId = ''){
  const base = slugifyPage(slug) || 'pagina';
  let candidate = base;
  let counter = 2;
  while (items.some(page => page.id === candidate && page.id !== currentId)) {
    candidate = `${base}-${counter}`;
    counter += 1;
  }
  return candidate;
}

function resolvePagesBaseUrl(settings = {}){
  const urlname = (settings.urlname || '').toString().trim();
  if (!urlname) return '';
  return `https://${urlname}${window.PDV_CONFIG.catalogSuffix}`;
}

function buildPageUrl(slug){
  if (!slug) return '';
  const safeSlug = encodeURIComponent(slug);
  const path = PAGE_ROUTE_PREFIX ? `/${PAGE_ROUTE_PREFIX}/${safeSlug}` : `/${safeSlug}`;
  return pagesState.publicBaseUrl ? `${pagesState.publicBaseUrl}${path}` : path;
}

function setPagesStatus(message = '', color = ''){
  const statusEl = document.getElementById('pagesStatus');
  if (!statusEl) return;
  statusEl.innerText = message;
  statusEl.style.color = color || '';
}

function updatePagePreviewLink(slug){
  const link = document.getElementById('pagePreviewLink');
  if (!link) return;
  if (!slug) {
    link.textContent = '—';
    link.setAttribute('href', '#');
    return;
  }
  const url = buildPageUrl(slug);
  link.textContent = url;
  link.setAttribute('href', url);
}

function fillPageForm(page){
  const titleInput = document.getElementById('pageTitleInput');
  const slugInput = document.getElementById('pageSlug');
  const faviconInput = document.getElementById('pageFavicon');
  const htmlInput = document.getElementById('pageHtml');
  if (titleInput) titleInput.value = page?.title || '';
  if (slugInput) slugInput.value = page?.slug || '';
  if (faviconInput) faviconInput.value = page?.favicon || '';
  if (htmlInput) htmlInput.value = page?.html || '';
  updatePagePreviewLink(page?.slug || '');
}

function clearPageForm(){
  fillPageForm({ title: '', slug: '', favicon: '', html: '' });
}

function renderPagesList(){
  const listEl = document.getElementById('pagesList');
  const emptyEl = document.getElementById('pagesEmpty');
  const countEl = document.getElementById('pagesCount');
  if (!listEl) return;

  listEl.innerHTML = '';
  const items = pagesState.items || [];
  if (countEl) countEl.textContent = String(items.length);
  if (!items.length) {
    if (emptyEl) emptyEl.style.display = 'block';
    return;
  }
  if (emptyEl) emptyEl.style.display = 'none';

  items.forEach(page => {
    const li = document.createElement('li');
    li.className = `pages-item${page.id === pagesState.selectedId ? ' active' : ''}`;
    const info = document.createElement('div');
    const titleEl = document.createElement('div');
    const slugEl = document.createElement('div');
    const actionEl = document.createElement('span');

    titleEl.className = 'pages-item-title';
    titleEl.textContent = page.title || page.slug;
    slugEl.className = 'pages-item-slug';
    slugEl.textContent = PAGE_ROUTE_PREFIX ? `/${PAGE_ROUTE_PREFIX}/${page.slug}` : `/${page.slug}`;
    actionEl.className = 'small muted';
    actionEl.textContent = 'Editar';

    info.appendChild(titleEl);
    info.appendChild(slugEl);
    li.appendChild(info);
    li.appendChild(actionEl);
    li.addEventListener('click', () => selectPage(page.id));
    listEl.appendChild(li);
  });
}

function selectPage(pageId){
  const page = pagesState.items.find(item => item.id === pageId);
  if (!page) return;
  pagesState.selectedId = page.id;
  pagesState.slugTouched = true;
  fillPageForm(page);
  renderPagesList();
}

async function savePagesSettings(){
  const currentSettings = await apiRequest('GET', 'catalog-settings').catch(() => ({}));
  const updatedSettings = Object.assign({}, currentSettings || {}, {
    pages: pagesState.items
  });
  await apiRequest('POST', 'catalog-settings', { body: updatedSettings });
}

async function loadPagesView(){
  setPagesStatus('Carregando...');
  try {
    const settings = await apiRequest('GET', 'catalog-settings').catch(() => ({}));
    pagesState.items = normalizePagesList(settings?.pages || []);
    pagesState.publicBaseUrl = resolvePagesBaseUrl(settings || {});
    if (pagesState.selectedId && !pagesState.items.find(item => item.id === pagesState.selectedId)) {
      pagesState.selectedId = null;
    }
    if (!pagesState.selectedId && pagesState.items.length) {
      pagesState.selectedId = pagesState.items[0].id;
    }
    renderPagesList();
    if (pagesState.selectedId) {
      const page = pagesState.items.find(item => item.id === pagesState.selectedId);
      fillPageForm(page);
    } else {
      pagesState.slugTouched = false;
      clearPageForm();
    }
    setPagesStatus('');
  } catch (error) {
    console.error('Erro ao carregar páginas:', error);
    setPagesStatus(`Erro ao carregar páginas: ${error.message}`, '#ff6b6b');
  }
}

async function loadPagesData(){
  try {
    const settings = await apiRequest('GET', 'catalog-settings').catch(() => ({}));
    pagesState.items = normalizePagesList(settings?.pages || []);
    pagesState.publicBaseUrl = resolvePagesBaseUrl(settings || {});
    if (pagesState.selectedId && !pagesState.items.find(item => item.id === pagesState.selectedId)) {
      pagesState.selectedId = null;
    }
    if (!pagesState.selectedId && pagesState.items.length) {
      pagesState.selectedId = pagesState.items[0].id;
    }
    return pagesState;
  } catch (error) {
    console.error('Erro ao carregar páginas:', error);
    return null;
  }
}

function refreshBuilderPageSelect(){
  const pageSelect = document.getElementById('builderPageSelect');
  if (!pageSelect) return;
  pageSelect.innerHTML = '';
  if (!pagesState.items.length) {
    const opt = document.createElement('option');
    opt.value = '';
    opt.textContent = 'Nenhuma página cadastrada';
    pageSelect.appendChild(opt);
    pageSelect.disabled = true;
    return;
  }
  pageSelect.disabled = false;
  pagesState.items.forEach(page => {
    const opt = document.createElement('option');
    opt.value = page.id;
    opt.textContent = page.title || page.slug;
    if (pagesState.selectedId === page.id) opt.selected = true;
    pageSelect.appendChild(opt);
  });
}

function syncBuilderPageControls(){
  const hasPageSelection = !!activePageElementId;
  const hasEditableSelection = !!activeEditableContentKey;
  const hasSelection = hasPageSelection || hasEditableSelection;
  [
    'builderPageRemoveBtn',
    'builderPageDuplicateBtn',
    'builderPageForwardBtn',
    'builderPageBackwardBtn'
  ].forEach(id => {
    const button = document.getElementById(id);
    if (button) button.disabled = !hasPageSelection;
  });
  const resetButton = document.getElementById('builderPageResetPositionBtn');
  if (resetButton) {
    resetButton.disabled = !hasSelection;
    resetButton.textContent = hasEditableSelection ? 'Restaurar estilo' : 'Restaurar posição';
  }
  const selection = document.getElementById('builderElementSelection');
  const label = document.getElementById('builderElementSelectionLabel');
  const typeLabels = {
    text: 'Texto selecionado',
    image: 'Imagem selecionada',
    button: 'Botão selecionado',
    divider: 'Divisor selecionado',
    spacer: 'Espaço selecionado'
  };
  selection?.classList.toggle('has-selection', hasSelection);
  const layoutPanel = document.getElementById('builderElementLayoutPanel');
  if (layoutPanel) layoutPanel.hidden = !hasSelection;
  const positionX = document.getElementById('builderPageElementX');
  const positionY = document.getElementById('builderPageElementY');
  const textType = document.getElementById('builderPageTextType');
  if (positionX) positionX.disabled = hasEditableSelection;
  if (positionY) positionY.disabled = hasEditableSelection;
  if (textType) textType.disabled = hasEditableSelection;
  if (label) {
    if (hasEditableSelection) {
      label.textContent = `Texto da loja: ${activeEditableContentKey}`;
    } else {
      label.textContent = hasSelection
        ? (typeLabels[activePageElementType] || 'Elemento selecionado')
        : 'Nenhum elemento selecionado';
    }
  }
  if (activePageElementType || hasEditableSelection) {
    showBuilderElementInspector(hasEditableSelection ? 'text' : activePageElementType);
  }
  const inspectorTitle = document.getElementById('builderTextInspectorTitle');
  if (inspectorTitle) {
    inspectorTitle.textContent = hasEditableSelection
      ? 'Propriedades do texto da loja'
      : 'Propriedades do texto';
  }
}

function setBuilderInspectorControl(id, value, fallback = ''){
  const input = document.getElementById(id);
  if (input) input.value = value != null && value !== '' ? value : fallback;
}

function cssColorToHex(value, fallback = '#111827'){
  const normalized = normalizeHexColor(value);
  if (normalized) return normalized;
  const match = String(value || '').match(/rgba?\(\s*(\d+)\D+(\d+)\D+(\d+)/i);
  if (!match) return fallback;
  return `#${match.slice(1, 4).map(channel => Math.max(0, Math.min(255, Number(channel))).toString(16).padStart(2, '0')).join('')}`;
}

function readEditableContentPresentation(element){
  if (!element) return {};
  const view = element.ownerDocument?.defaultView || window;
  const computed = view.getComputedStyle?.(element);
  if (!computed) return {};
  const fontSize = parseFloat(computed.fontSize) || 18;
  const rawLineHeight = parseFloat(computed.lineHeight);
  const textAlign = computed.textAlign === 'center' || computed.textAlign === 'right'
    ? computed.textAlign
    : 'left';
  return {
    fontSize: Math.round(fontSize * 10) / 10,
    textAlign,
    color: cssColorToHex(computed.color),
    fontWeight: ['400', '500', '600', '700', '800', '900'].includes(computed.fontWeight)
      ? computed.fontWeight
      : '400',
    width: '',
    lineHeight: rawLineHeight ? Math.round((rawLineHeight / fontSize) * 100) / 100 : 1.4,
    letterSpacing: computed.letterSpacing === 'normal' ? 0 : (parseFloat(computed.letterSpacing) || 0),
    opacity: Math.round((parseFloat(computed.opacity) || 1) * 100),
    rotation: 0,
    marginTop: 0,
    marginBottom: 0
  };
}

function selectEditableContent(key, payload = {}){
  const normalizedKey = String(key || '').trim();
  if (!normalizedKey) return;
  activePageElementId = '';
  activePageElementType = '';
  activePageElementData = null;
  activeEditableContentKey = normalizedKey;
  activeEditableContentData = Object.assign({}, payload);

  const incomingStyle = payload.style && typeof payload.style === 'object' ? payload.style : {};
  const savedStyle = sanitizeEditableContentStyle(builderState.contentStyles?.[normalizedKey] || {});
  const effective = Object.assign({
    fontSize: 18,
    textAlign: 'left',
    color: '#111827',
    fontWeight: '400',
    width: '',
    lineHeight: 1.4,
    letterSpacing: 0,
    opacity: 100,
    rotation: 0,
    marginTop: 0,
    marginBottom: 0
  }, incomingStyle, savedStyle);
  const text = payload.text != null
    ? String(payload.text)
    : String(builderState.content?.[normalizedKey] || '');

  setBuilderInspectorControl('builderPageText', text);
  setBuilderInspectorControl('builderPageTextType', 'text');
  setBuilderInspectorControl('builderPageTextSize', effective.fontSize, '18');
  setBuilderInspectorControl('builderPageTextAlign', effective.textAlign, 'left');
  setBuilderInspectorControl('builderPageTextColor', cssColorToHex(effective.color), '#111827');
  setBuilderInspectorControl('builderPageTextWeight', effective.fontWeight, '400');
  setBuilderInspectorControl('builderPageTextWidth', effective.width, '');
  setBuilderInspectorControl('builderPageTextLineHeight', effective.lineHeight, '1.4');
  setBuilderInspectorControl('builderPageTextLetterSpacing', effective.letterSpacing, '0');
  setBuilderInspectorControl('builderPageElementX', '');
  setBuilderInspectorControl('builderPageElementY', '');
  setBuilderInspectorControl('builderPageElementOpacity', effective.opacity, '100');
  setBuilderInspectorControl('builderPageElementRotation', effective.rotation, '0');
  setBuilderInspectorControl('builderPageElementMarginTop', effective.marginTop, '0');
  setBuilderInspectorControl('builderPageElementMarginBottom', effective.marginBottom, '0');
  syncBuilderPageControls();

  const pageStatus = document.getElementById('builderPageStatus');
  if (pageStatus) {
    pageStatus.textContent = 'Texto da loja selecionado. As propriedades são aplicadas em tempo real.';
    pageStatus.style.color = '';
  }
}

function showBuilderElementInspector(type = 'text'){
  const normalized = ['text', 'image', 'button', 'divider', 'spacer'].includes(type) ? type : 'text';
  document.querySelectorAll('[data-builder-property]').forEach(panel => {
    panel.hidden = panel.dataset.builderProperty !== normalized;
  });
  document.querySelectorAll('[data-builder-element]').forEach(item => {
    item.classList.toggle('active', item.dataset.builderElement === normalized);
  });
  window.requestAnimationFrame(() => {
    const body = document.getElementById('builderElementInspector')?.closest('.dropdown-body');
    if (body?.closest('.builder-dropdown.open')) body.style.maxHeight = `${body.scrollHeight}px`;
  });
}

function escapeHtml(value){
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function normalizeElementSize(value){
  const raw = String(value || '').trim();
  if (!raw) return '';
  const numeric = raw.replace(/[^\d.]/g, '');
  if (!numeric) return '';
  if (/px$/i.test(raw)) return `${parseFloat(numeric)}px`;
  if (/%$/.test(raw)) return `${parseFloat(numeric)}%`;
  return `${parseFloat(numeric)}px`;
}

function createBuilderElementId(){
  return `el_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

function buildPageElementHtml(payload = {}){
  if (payload.type === 'text') {
    const elementId = payload.id ? escapeHtml(payload.id) : '';
    const text = escapeHtml(payload.text || 'Texto');
    const textSize = normalizeElementSize(payload.textSize || '');
    const textWidth = normalizeElementSize(payload.textWidth || '100%') || '100%';
    const textAlign = ['left', 'center', 'right'].includes(payload.textAlign) ? payload.textAlign : 'left';
    const textWeight = ['400', '500', '600', '700', '800', '900'].includes(String(payload.textWeight))
      ? String(payload.textWeight)
      : '400';
    const textColor = /^#[0-9a-f]{6}$/i.test(payload.textColor || '') ? payload.textColor : '#111827';
    const textLineHeight = Math.max(.8, Math.min(3, Number(payload.textLineHeight) || 1.4));
    const textLetterSpacing = Math.max(-5, Math.min(30, Number(payload.textLetterSpacing) || 0));
    const tag = payload.textType === 'title' ? 'h1' : payload.textType === 'subtitle' ? 'h2' : 'p';
    const attrs = [
      'class="custom-page-block custom-page-item"',
      elementId ? `data-builder-element-id="${elementId}"` : '',
      `data-builder-element-type="text"`,
      `data-builder-text-type="${escapeHtml(payload.textType || 'text')}"`,
      `data-builder-text-size="${escapeHtml(payload.textSize || '')}"`,
      `data-builder-text-align="${textAlign}"`,
      `data-builder-text-weight="${textWeight}"`,
      `data-builder-text-color="${escapeHtml(textColor)}"`,
      `data-builder-text-width="${escapeHtml(payload.textWidth || '100%')}"`,
      `data-builder-text-line-height="${textLineHeight}"`,
      `data-builder-text-letter-spacing="${textLetterSpacing}"`,
      `style="width:${escapeHtml(textWidth)};max-width:100%;"`
    ].filter(Boolean).join(' ');
    const style = [
      textSize ? `font-size:${escapeHtml(textSize)}` : '',
      `text-align:${textAlign}`,
      `font-weight:${textWeight}`,
      `color:${escapeHtml(textColor)}`,
      `line-height:${textLineHeight}`,
      `letter-spacing:${textLetterSpacing}px`
    ].filter(Boolean).join(';');
    return `<div ${attrs}><${tag} style="${style}">${text}</${tag}></div>`;
  }
  if (payload.type === 'image') {
    const src = (payload.imageUrl || '').trim();
    if (!src) return '';
    const width = normalizeElementSize(payload.imageWidth || '100%') || '100%';
    const radius = Math.max(0, Math.min(200, Number(payload.imageRadius) || 0));
    const aspect = ['16/9', '4/3', '1/1'].includes(payload.imageAspect) ? payload.imageAspect : 'auto';
    const fit = ['contain', 'cover'].includes(payload.imageFit) ? payload.imageFit : 'cover';
    const borderWidth = Math.max(0, Math.min(24, Number(payload.imageBorderWidth) || 0));
    const borderColor = /^#[0-9a-f]{6}$/i.test(payload.imageBorderColor || '') ? payload.imageBorderColor : '#d1d5db';
    const elementId = payload.id ? escapeHtml(payload.id) : '';
    const attrs = [
      'class="custom-page-media custom-page-item"',
      elementId ? `data-builder-element-id="${elementId}"` : '',
      `data-builder-element-type="image"`,
      `data-builder-image-width="${escapeHtml(payload.imageWidth || '100%')}"`,
      `data-builder-image-radius="${radius}"`,
      `data-builder-image-aspect="${escapeHtml(aspect)}"`,
      `data-builder-image-fit="${fit}"`,
      `data-builder-image-border-width="${borderWidth}"`,
      `data-builder-image-border-color="${escapeHtml(borderColor)}"`,
      `style="width:${escapeHtml(width)};max-width:100%;"`
    ].filter(Boolean).join(' ');
    const imageStyle = aspect === 'auto'
      ? `display:block;width:100%;height:auto;border-radius:${radius}px;border:${borderWidth}px solid ${escapeHtml(borderColor)};`
      : `display:block;width:100%;height:100%;aspect-ratio:${escapeHtml(aspect)};object-fit:${fit};border-radius:${radius}px;border:${borderWidth}px solid ${escapeHtml(borderColor)};`;
    return `<div ${attrs}><img src="${escapeHtml(src)}" alt="${escapeHtml(payload.imageAlt || '')}" style="${imageStyle}"></div>`;
  }
  if (payload.type === 'button') {
    const elementId = payload.id ? escapeHtml(payload.id) : '';
    const buttonStyle = ['primary', 'outline', 'link'].includes(payload.buttonStyle) ? payload.buttonStyle : 'primary';
    const buttonAlign = ['left', 'center', 'right'].includes(payload.buttonAlign) ? payload.buttonAlign : 'left';
    const radius = Math.max(0, Math.min(80, Number(payload.buttonRadius) || 0));
    const buttonWidth = String(payload.buttonWidth || 'auto').trim().toLowerCase() === 'auto'
      ? 'auto'
      : (normalizeElementSize(payload.buttonWidth) || 'auto');
    const buttonLinkWidth = buttonWidth === 'auto' ? '' : 'width:100%;';
    const buttonFontSize = Math.max(10, Math.min(48, Number(payload.buttonFontSize) || 16));
    const buttonPadding = Math.max(4, Math.min(48, Number(payload.buttonPadding) || 14));
    const attrs = [
      'class="custom-page-block custom-page-item custom-page-action"',
      elementId ? `data-builder-element-id="${elementId}"` : '',
      'data-builder-element-type="button"',
      `data-builder-button-style="${buttonStyle}"`,
      `data-builder-button-align="${buttonAlign}"`,
      `data-builder-button-radius="${radius}"`,
      `data-builder-button-width="${escapeHtml(payload.buttonWidth || 'auto')}"`,
      `data-builder-button-font-size="${buttonFontSize}"`,
      `data-builder-button-padding="${buttonPadding}"`,
      `style="text-align:${buttonAlign};width:${escapeHtml(buttonWidth)};max-width:100%;"`
    ].filter(Boolean).join(' ');
    return `<div ${attrs}><a class="custom-page-button custom-page-button-${buttonStyle}" href="${escapeHtml(payload.buttonUrl || '#')}" style="${buttonLinkWidth}border-radius:${radius}px;font-size:${buttonFontSize}px;padding:${buttonPadding}px ${Math.round(buttonPadding * 1.5)}px;">${escapeHtml(payload.buttonText || 'Saiba mais')}</a></div>`;
  }
  if (payload.type === 'divider') {
    const elementId = payload.id ? escapeHtml(payload.id) : '';
    const color = /^#[0-9a-f]{6}$/i.test(payload.dividerColor || '') ? payload.dividerColor : '#d1d5db';
    const thickness = Math.max(1, Math.min(20, Number(payload.dividerThickness) || 1));
    const width = normalizeElementSize(payload.dividerWidth || '100%') || '100%';
    const dividerStyle = ['solid', 'dashed', 'dotted'].includes(payload.dividerStyle) ? payload.dividerStyle : 'solid';
    const attrs = [
      'class="custom-page-block custom-page-item custom-page-divider"',
      elementId ? `data-builder-element-id="${elementId}"` : '',
      'data-builder-element-type="divider"',
      `data-builder-divider-color="${escapeHtml(color)}"`,
      `data-builder-divider-thickness="${thickness}"`,
      `data-builder-divider-width="${escapeHtml(payload.dividerWidth || '100%')}"`,
      `data-builder-divider-style="${dividerStyle}"`,
      `style="width:${escapeHtml(width)};max-width:100%;"`
    ].filter(Boolean).join(' ');
    return `<div ${attrs}><hr style="border:0;border-top:${thickness}px ${dividerStyle} ${escapeHtml(color)};margin:0;"></div>`;
  }
  if (payload.type === 'spacer') {
    const elementId = payload.id ? escapeHtml(payload.id) : '';
    const height = Math.max(8, Math.min(500, Number(payload.spacerHeight) || 48));
    const attrs = [
      'class="custom-page-block custom-page-item custom-page-spacer"',
      elementId ? `data-builder-element-id="${elementId}"` : '',
      'data-builder-element-type="spacer"',
      `data-builder-spacer-height="${height}"`,
      `style="height:${height}px;"`
    ].filter(Boolean).join(' ');
    return `<div ${attrs} aria-hidden="true"></div>`;
  }
  return '';
}

function sanitizeCategoryIconEntry(entry = {}){
  const key = typeof entry.key === 'string' && entry.key.trim()
    ? entry.key.trim()
    : (typeof entry.name === 'string' ? entry.name.trim() : '');
  const sanitized = {
    key,
    url: typeof entry.url === 'string' ? entry.url.trim() : ''
  };
  const label = typeof entry.label === 'string' && entry.label.trim()
    ? entry.label.trim()
    : (typeof entry.name === 'string' ? entry.name.trim() : '');
  if (label) sanitized.label = label;
  return sanitized;
}

function getValidCategoryIcons(source = builderState.categoryIcons){
  if (!Array.isArray(source)) return [];
  return source
    .map(sanitizeCategoryIconEntry)
    .filter(entry => entry.key && entry.url)
    .slice(0, CATEGORY_ICON_LIMIT);
}

function buildBuilderPayload(){
  return Object.assign({}, builderState, {
    sections: normalizeSectionOrder(builderState.sections),
    categoryIcons: getValidCategoryIcons(),
    collections: sanitizeCollectionIds(builderState.collections),
    productShowcase: sanitizeProductShowcaseConfig(builderState.productShowcase),
    productReviews: sanitizeProductReviewsConfig(builderState.productReviews),
    header: sanitizeHeaderConfig(builderState.header, builderState.theme.header),
    footer: sanitizeFooterConfig(builderState.footer),
    support: sanitizeSupportConfig(builderState.support),
    installments: sanitizeInstallmentConfig(builderState.installments),
    contentStyles: sanitizeEditableContentStyles(builderState.contentStyles)
  });
}

function normalizeCategoryKey(value){
  return (value || '').toString().trim().toLowerCase();
}

function resolveSelectionKey(selection){
  if (!selection) return '';
  return selection.id?.toString().trim() || selection.name?.toString().trim() || '';
}

function findCategoryIconIndexByKey(key){
  const normalized = normalizeCategoryKey(key);
  if (!normalized || !Array.isArray(builderState.categoryIcons)) return -1;
  return builderState.categoryIcons.findIndex(entry =>
    normalizeCategoryKey(entry?.key || entry?.name) === normalized
  );
}

function ensureCategoryIconsArray(){
  if (!Array.isArray(builderState.categoryIcons)) builderState.categoryIcons = [];
}

function sanitizeInstallmentConfig(raw = {}){
  const defaults = { enabled: true, max: 12, allInterestFree: true, interestFree: 12, interestRate: 0 };
  const cfg = Object.assign({}, defaults, raw || {});
  cfg.enabled = !!cfg.enabled;
  cfg.max = Math.max(1, parseInt(cfg.max, 10) || defaults.max);
  cfg.allInterestFree = !!cfg.allInterestFree;
  cfg.interestFree = Math.max(0, parseInt(cfg.interestFree, 10) || 0);
  cfg.interestRate = Math.max(0, parseFloat(cfg.interestRate) || 0);
  if (cfg.allInterestFree) {
    cfg.interestFree = cfg.max;
    cfg.interestRate = 0;
  } else {
    cfg.interestFree = Math.min(cfg.interestFree, cfg.max);
  }
  return cfg;
}

function ensureSectionInOrder(order, key, beforeKey, afterKey){
  if (order.includes(key)) return order;
  const next = order.slice();
  const beforeIndex = beforeKey ? next.indexOf(beforeKey) : -1;
  const afterIndex = afterKey ? next.indexOf(afterKey) : -1;
  if (beforeIndex >= 0) next.splice(beforeIndex, 0, key);
  else if (afterIndex >= 0) next.splice(afterIndex + 1, 0, key);
  else next.push(key);
  return next;
}

function normalizeSectionOrder(order){
  let normalized = Array.isArray(order)
    ? order.filter(key => DEFAULT_BUILDER_SECTIONS.includes(key))
    : [];
  DEFAULT_BUILDER_SECTIONS.forEach((key) => {
    const afterKey = key === 'collections' ? 'products' : null;
    normalized = ensureSectionInOrder(normalized, key, null, afterKey);
  });
  const productIndex = normalized.indexOf('products');
  const collectionIndex = normalized.indexOf('collections');
  if (productIndex >= 0 && collectionIndex >= 0 && collectionIndex < productIndex) {
    normalized.splice(collectionIndex, 1);
    const newProductIndex = normalized.indexOf('products');
    normalized.splice(newProductIndex + 1, 0, 'collections');
  }
  return normalized;
}

function normalizeCollectionId(value){
  return (value || '').toString().trim();
}

function sanitizeCollectionIds(list){
  if (!Array.isArray(list)) return [];
  const seen = new Set();
  const ids = [];
  list.forEach((item) => {
    const id = normalizeCollectionId(item);
    if (!id || seen.has(id)) return;
    seen.add(id);
    ids.push(id);
  });
  return ids;
}

async function uploadBuilderImage(file, folder = 'builder-banners'){
  if (!file) throw new Error('Selecione uma imagem.');
  const user = auth.currentUser;
  if (!user) throw new Error('Sessão expirada. Faça login novamente.');
  const token = await user.getIdToken();
  if (!token) throw new Error('Sessão expirada. Faça login novamente.');
  const formData = new FormData();
  formData.append('image', file);
  formData.append('folder', folder);
  const endpoint = `${BACKEND_BASE_URL.replace(/\/$/, '')}/upload-image`;
  const res = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Authorization': `Bearer ${token}` },
    mode: 'cors',
    body: formData
  });
  const data = await res.json().catch(()=> ({}));
  if (!res.ok) {
    throw new Error(data.error || 'Falha no upload');
  }
  if (!data.secure_url) throw new Error('Resposta inválida do upload');
  return data.secure_url;
}

let builderInitialized = false;
let previewIsReady = false;
let previewSupportsEdit = false;
let previewSupportsPageElements = false;
let previewSupportsEditableStyles = false;
let previewFrameHasLoaded = false;
let previewFrameOrigin = '*';
let previewFrameSrc = '';
let pendingCategoryIconSelection = null;
let collectionsCache = [];
let collectionsIndex = new Map();
let activePageElementId = '';
let activePageElementType = '';
let activePageElementData = null;
let activeEditableContentKey = '';
let activeEditableContentData = null;
let pendingPageHtmlRequest = null;
const BUILDER_DRAFT_VERSION = 1;
const BUILDER_HISTORY_LIMIT = 40;
let builderHistory = [];
let builderHistoryIndex = -1;
let builderPublishedSnapshot = '';
let builderCommitTimer = null;
let builderKeyboardBound = false;

function cloneBuilderPayload(source = buildBuilderPayload()){
  return JSON.parse(JSON.stringify(source || {}));
}

function serializeBuilderPayload(source = buildBuilderPayload()){
  return JSON.stringify(cloneBuilderPayload(source));
}

function getBuilderDraftKey(){
  const userId = auth.currentUser?.uid || 'anonymous';
  return `smartpoint:builder-draft:${userId}`;
}

function readBuilderDraft(){
  try {
    const raw = localStorage.getItem(getBuilderDraftKey());
    if (!raw) return null;
    const draft = JSON.parse(raw);
    if (draft?.version !== BUILDER_DRAFT_VERSION || !draft.state) return null;
    return draft;
  } catch (_) {
    return null;
  }
}

function saveBuilderDraft(){
  try {
    localStorage.setItem(getBuilderDraftKey(), JSON.stringify({
      version: BUILDER_DRAFT_VERSION,
      savedAt: new Date().toISOString(),
      state: cloneBuilderPayload()
    }));
  } catch (_) {
    // O editor continua funcional mesmo quando o armazenamento local está bloqueado.
  }
}

function clearBuilderDraft(){
  try { localStorage.removeItem(getBuilderDraftKey()); } catch (_) {}
}

function assignBuilderPayload(raw = {}){
  const next = raw || {};
  builderState.sections = normalizeSectionOrder(next.sections || DEFAULT_BUILDER_SECTIONS);
  builderState.visibility = Object.assign(
    { hero: true, search: true, categories: true },
    next.visibility || {}
  );
  builderState.theme = Object.assign(
    { primary: '#000000', text: '#000000', header: '#ffffff' },
    next.theme || {}
  );
  builderState.header = sanitizeHeaderConfig(next.header || {}, builderState.theme.header);
  builderState.theme.header = builderState.header.background;
  builderState.footer = sanitizeFooterConfig(next.footer || {});
  builderState.banners = normalizeBannerArray(next.banners, next.banner || '');
  builderState.banner = builderState.banners.find(Boolean) || next.banner || '';
  builderState.socialLinks = Object.assign(
    { instagram: '', facebook: '', twitter: '' },
    next.socialLinks || {}
  );
  builderState.support = sanitizeSupportConfig(next.support || {});
  builderState.installments = sanitizeInstallmentConfig(next.installments || {});
  builderState.categoryIcons = Array.isArray(next.categoryIcons)
    ? next.categoryIcons.map(sanitizeCategoryIconEntry)
    : [];
  builderState.collections = sanitizeCollectionIds(next.collections || []);
  builderState.productShowcase = sanitizeProductShowcaseConfig(next.productShowcase || {});
  builderState.productReviews = sanitizeProductReviewsConfig(next.productReviews || {});
  builderState.content = normalizeContentObject(next.content || {});
  builderState.contentStyles = sanitizeEditableContentStyles(next.contentStyles || {});
}

function updateBuilderHistoryControls(){
  const undo = document.getElementById('builderUndoBtn');
  const redo = document.getElementById('builderRedoBtn');
  if (undo) undo.disabled = builderHistoryIndex <= 0;
  if (redo) redo.disabled = builderHistoryIndex < 0 || builderHistoryIndex >= builderHistory.length - 1;

  const currentSnapshot = serializeBuilderPayload();
  const dirty = !!builderPublishedSnapshot && currentSnapshot !== builderPublishedSnapshot;
  const badge = document.getElementById('builderDraftBadge');
  const meta = document.getElementById('builderSaveMeta');
  const saveTop = document.getElementById('saveBuilderTopBtn');
  const saveMain = document.getElementById('saveBuilderBtn');
  if (badge) {
    badge.textContent = dirty ? 'Rascunho' : 'Publicado';
    badge.classList.toggle('is-saved', !dirty);
  }
  if (meta) {
    meta.textContent = dirty
      ? 'Rascunho salvo neste navegador.'
      : 'Todas as alterações estão publicadas.';
  }
  if (saveTop) saveTop.textContent = dirty ? 'Publicar •' : 'Publicado';
  if (saveMain) saveMain.textContent = dirty ? 'Publicar alterações' : 'Alterações publicadas';
}

function initializeBuilderHistory(publishedState, currentState = publishedState){
  builderPublishedSnapshot = serializeBuilderPayload(publishedState);
  builderHistory = [serializeBuilderPayload(currentState)];
  builderHistoryIndex = 0;
  updateBuilderHistoryControls();
}

function commitBuilderState(){
  if (!builderInitialized && builderHistoryIndex < 0) return;
  const snapshot = serializeBuilderPayload();
  if (builderHistory[builderHistoryIndex] === snapshot) {
    updateBuilderHistoryControls();
    return;
  }
  builderHistory = builderHistory.slice(0, builderHistoryIndex + 1);
  builderHistory.push(snapshot);
  if (builderHistory.length > BUILDER_HISTORY_LIMIT) builderHistory.shift();
  builderHistoryIndex = builderHistory.length - 1;
  saveBuilderDraft();
  updateBuilderHistoryControls();
}

function scheduleBuilderStateCommit(delay = 280){
  clearTimeout(builderCommitTimer);
  builderCommitTimer = setTimeout(commitBuilderState, delay);
}

function restoreBuilderHistoryAt(index){
  if (index < 0 || index >= builderHistory.length) return;
  builderHistoryIndex = index;
  try {
    assignBuilderPayload(JSON.parse(builderHistory[index]));
    window.__builderSyncControls?.();
    applyBuilderToIframe();
    saveBuilderDraft();
  } catch (error) {
    console.warn('Não foi possível restaurar o histórico do editor:', error);
  }
  updateBuilderHistoryControls();
}

function undoBuilderChange(){
  if (builderHistoryIndex > 0) restoreBuilderHistoryAt(builderHistoryIndex - 1);
}

function redoBuilderChange(){
  if (builderHistoryIndex < builderHistory.length - 1) restoreBuilderHistoryAt(builderHistoryIndex + 1);
}

function markBuilderPublished(){
  builderPublishedSnapshot = serializeBuilderPayload();
  clearBuilderDraft();
  updateBuilderHistoryControls();
}

async function initBuilder() {
  const iframe = document.getElementById('livePreview');
  const urlInput = document.getElementById('previewUrl');
  const loadBtn = document.getElementById('previewLoadBtn');
  const status = document.getElementById('builderStatus');
  let pendingPageElement = null;
  let pendingPageSlug = '';
  activePageElementId = '';
  activePageElementType = '';
  activePageElementData = null;
  activeEditableContentKey = '';
  activeEditableContentData = null;
  function setPageStatus(message = '', color = '') {
    const statusEl = document.getElementById('builderPageStatus');
    if (!statusEl) return;
    statusEl.innerText = message;
    statusEl.style.color = color || '';
  }
  const readPayloadFromDataTransfer = (event) => {
    const raw = event?.dataTransfer?.getData('application/json') || '';
    if (!raw) return null;
    try { return JSON.parse(raw); } catch (_) { return null; }
  };
  const setupBuilderDropdowns = () => {
    const dropdowns = document.querySelectorAll('[data-builder-dropdown]');
    dropdowns.forEach(drop => {
      const header = drop.querySelector('.dropdown-header');
      const body = drop.querySelector('.dropdown-body');
      if (!header || !body) return;
      const setHeight = () => {
        if (drop.classList.contains('open')) {
          body.style.maxHeight = body.scrollHeight + 'px';
        } else {
          body.style.maxHeight = '';
        }
      };
      header.addEventListener('click', () => {
        drop.classList.toggle('open');
        setHeight();
      });
      if (drop.hasAttribute('data-default-open')) drop.classList.add('open');
      setHeight();
    });
  };
  setupBuilderDropdowns();
  window.addEventListener('resize', debounce(() => {
    document.querySelectorAll('[data-builder-dropdown].open .dropdown-body').forEach(body => {
      body.style.maxHeight = body.scrollHeight + 'px';
    });
  }, 200));
  const baseForRelative = (() => {
    try {
      if (window.location && window.location.origin) {
        return window.location.origin.endsWith('/')
          ? window.location.origin
          : `${window.location.origin}/`;
      }
      if (window.location && window.location.href) return window.location.href;
    } catch(_) {}
    return document.baseURI || '';
  })();
  const normalizePreviewInput = (value = '') => {
    let normalized = String(value || '').trim();
    if (!normalized) return '';
    const isSmartpointDomain = normalized.includes(window.PDV_CONFIG.catalogSuffix);
    if (isSmartpointDomain) {
      normalized = normalized.replace(/\/?loja\.html$/i, "/");
    }
    if (/^https?:\/\//i.test(normalized)) {
      return normalized;
    }
    if (isSmartpointDomain) {
      return `https://${normalized.replace(/^\/+/, '')}`;
    }
    return normalized;
  };
  const resolveStoredPreviewUrl = (raw = '') => {
    const value = String(raw || '').trim();
    if (!value) return '';
    if (/^https?:\/\//i.test(value)) return value;
    if (value.includes('.')) {
      const sanitized = value.replace(/^\/+/, '');
      return `https://${sanitized}`;
    }
    return `https://${value}${window.PDV_CONFIG.catalogSuffix}/`;
  };
  const buildPreviewUrl = (rawValue = '') => {
    const trimmed = normalizePreviewInput(rawValue);
    if (!trimmed) return '';
    try {
      const isAbsolute = /^https?:\/\//i.test(trimmed);
      const url = isAbsolute ? new URL(trimmed) : new URL(trimmed, baseForRelative);
      url.searchParams.set('_builder_ts', Date.now().toString());
      return url.toString();
    } catch (err) {
      console.warn('URL inválida para prévia da loja:', trimmed, err);
      return '';
    }
  };
  const setIframeSource = (rawValue = '') => {
    previewFrameHasLoaded = false;
    previewFrameOrigin = '*';
    previewIsReady = false;
    previewSupportsEdit = false;
    previewSupportsPageElements = false;
    previewSupportsEditableStyles = false;
    previewFrameSrc = buildPreviewUrl(rawValue) || 'about:blank';
    const previewStatus = document.getElementById('builderPreviewStatus');
    const browserAddress = document.getElementById('previewBrowserAddress');
    if (previewStatus) previewStatus.textContent = 'Carregando loja...';
    if (browserAddress) browserAddress.textContent = normalizePreviewInput(rawValue) || 'Prévia da loja';
    iframe.src = previewFrameSrc;
  };
  const isLocalEnv = /^(localhost|127\.0\.0\.1)$/.test(window.location.hostname);
  const localPreviewUrl = (() => {
    if (!isLocalEnv) return '';
    try {
      const base = window.location && window.location.origin
        ? window.location.origin
        : window.location.href;
      return new URL('loja.html', base.endsWith('/') ? base : `${base}/`).toString();
    } catch {
      const origin = (window.location && window.location.origin) || '';
      const safeOrigin = origin.endsWith('/') ? origin.slice(0, -1) : origin;
      return `${safeOrigin}/loja.html`;
    }
  })();

  if (localPreviewUrl) {
    if (urlInput) urlInput.value = localPreviewUrl;
    setIframeSource(localPreviewUrl);
  } else {
    if (urlInput) urlInput.value = '';
    setIframeSource('');
  }
  iframe.addEventListener('load', ()=> {
    previewFrameHasLoaded = true;
    try {
      previewFrameOrigin = new URL(previewFrameSrc || iframe.src || '', baseForRelative).origin || '*';
    } catch(_) {
      previewFrameOrigin = '*';
    }
    try { applyBuilderToIframe(); } catch(e) {}
    try { postBuilderStateToIframe(); } catch(e) {}
    try { setPreviewEditMode(true); } catch(e) {}
    const previewStatus = document.getElementById('builderPreviewStatus');
    if (previewStatus) previewStatus.textContent = iframe.src === 'about:blank' ? 'Informe o endereço da loja' : 'Loja carregada';
    if (pendingPageElement && pendingPageSlug && isPreviewOnSlug(pendingPageSlug)) {
      sendPageElementToIframe(pendingPageElement);
      pendingPageElement = null;
      pendingPageSlug = '';
      setPageStatus('Elemento adicionado. Salve a página para persistir.', '#2ec27e');
    }
  });
  loadBtn?.addEventListener('click', ()=> {
    const value = urlInput?.value || '';
    if (!value.trim()) {
      status.innerText = 'Informe uma URL da loja para carregar a prévia.';
      setTimeout(() => { if (status.innerText.includes('URL')) status.innerText = ''; }, 3000);
      return;
    }
    setIframeSource(value);
  });

  const deviceFrame = document.getElementById('previewDeviceFrame');
  document.querySelectorAll('[data-builder-viewport]').forEach(button => {
    button.addEventListener('click', () => {
      const viewport = button.dataset.builderViewport || 'desktop';
      document.querySelectorAll('[data-builder-viewport]').forEach(item => item.classList.toggle('active', item === button));
      if (deviceFrame) deviceFrame.className = `preview-device-frame viewport-${viewport}`;
    });
  });
  document.getElementById('builderUndoBtn')?.addEventListener('click', undoBuilderChange);
  document.getElementById('builderRedoBtn')?.addEventListener('click', redoBuilderChange);
  document.getElementById('builderOpenStoreBtn')?.addEventListener('click', () => {
    const source = normalizePreviewInput(urlInput?.value || previewFrameSrc || '');
    if (source) window.open(source, '_blank', 'noopener');
  });
  document.getElementById('builderDiscardDraftBtn')?.addEventListener('click', () => {
    if (!builderPublishedSnapshot) return;
    const current = serializeBuilderPayload();
    if (current === builderPublishedSnapshot) {
      if (status) status.textContent = 'Não há rascunho para descartar.';
      return;
    }
    if (!confirm('Descartar as alterações locais e voltar para a última versão publicada?')) return;
    assignBuilderPayload(JSON.parse(builderPublishedSnapshot));
    window.__builderSyncControls?.();
    applyBuilderToIframe();
    clearBuilderDraft();
    builderHistory = [builderPublishedSnapshot];
    builderHistoryIndex = 0;
    updateBuilderHistoryControls();
    if (status) status.textContent = 'Rascunho descartado.';
  });
  if (!builderKeyboardBound) {
    document.addEventListener('keydown', event => {
      const builderVisible = !document.getElementById('builderView')?.classList.contains('hidden');
      if (!builderVisible || !(event.ctrlKey || event.metaKey)) return;
      const key = event.key.toLowerCase();
      if (key === 's') {
        event.preventDefault();
        document.getElementById('saveBuilderBtn')?.click();
      } else if (key === 'z' && event.shiftKey) {
        event.preventDefault();
        redoBuilderChange();
      } else if (key === 'z') {
        event.preventDefault();
        undoBuilderChange();
      }
    });
    builderKeyboardBound = true;
  }

  // Se houver urlname no catalog-settings, usar o subdomínio público como prévia
  try {
    const cur = await apiRequest('GET', 'catalog-settings').catch(()=>({}));
    const stored = cur && cur.urlname ? String(cur.urlname).trim() : '';
    const resolved = stored ? resolveStoredPreviewUrl(stored) : '';
    if (resolved) {
      const normalized = normalizePreviewInput(resolved);
      if (urlInput) urlInput.value = normalized;
      setIframeSource(normalized);
    } else if (!localPreviewUrl && (!iframe.src || iframe.src === 'about:blank')) {
      status.innerText = 'Defina a URL da loja para visualizar a prévia.';
    }
  } catch(e) { /* noop */ }

  // A edição inline fica sempre disponível no editor visual.
  setPreviewEditMode(true);

  // Page builder (custom pages)
  const pageSelect = document.getElementById('builderPageSelect');
  const pageLoadBtn = document.getElementById('builderPageLoadBtn');
  const pageSaveBtn = document.getElementById('builderPageSaveBtn');
  const pageTextInput = document.getElementById('builderPageText');
  const pageTextType = document.getElementById('builderPageTextType');
  const pageTextSize = document.getElementById('builderPageTextSize');
  const pageTextAlign = document.getElementById('builderPageTextAlign');
  const pageTextColor = document.getElementById('builderPageTextColor');
  const pageTextWeight = document.getElementById('builderPageTextWeight');
  const pageTextWidth = document.getElementById('builderPageTextWidth');
  const pageTextLineHeight = document.getElementById('builderPageTextLineHeight');
  const pageTextLetterSpacing = document.getElementById('builderPageTextLetterSpacing');
  const pageImageUrl = document.getElementById('builderPageImageUrl');
  const pageImageFile = document.getElementById('builderPageImageFile');
  const pageImageUploadBtn = document.getElementById('builderPageImageUploadBtn');
  const pageImageUploadStatus = document.getElementById('builderPageImageUploadStatus');
  const pageImageWidth = document.getElementById('builderPageImageWidth');
  const pageImageRadius = document.getElementById('builderPageImageRadius');
  const pageImageAspect = document.getElementById('builderPageImageAspect');
  const pageImageFit = document.getElementById('builderPageImageFit');
  const pageImageAlt = document.getElementById('builderPageImageAlt');
  const pageImageBorderWidth = document.getElementById('builderPageImageBorderWidth');
  const pageImageBorderColor = document.getElementById('builderPageImageBorderColor');
  const pageButtonText = document.getElementById('builderPageButtonText');
  const pageButtonUrl = document.getElementById('builderPageButtonUrl');
  const pageButtonStyle = document.getElementById('builderPageButtonStyle');
  const pageButtonAlign = document.getElementById('builderPageButtonAlign');
  const pageButtonRadius = document.getElementById('builderPageButtonRadius');
  const pageButtonWidth = document.getElementById('builderPageButtonWidth');
  const pageButtonFontSize = document.getElementById('builderPageButtonFontSize');
  const pageButtonPadding = document.getElementById('builderPageButtonPadding');
  const pageDividerColor = document.getElementById('builderPageDividerColor');
  const pageDividerThickness = document.getElementById('builderPageDividerThickness');
  const pageDividerWidth = document.getElementById('builderPageDividerWidth');
  const pageDividerStyle = document.getElementById('builderPageDividerStyle');
  const pageSpacerHeight = document.getElementById('builderPageSpacerHeight');
  const pageElementX = document.getElementById('builderPageElementX');
  const pageElementY = document.getElementById('builderPageElementY');
  const pageElementOpacity = document.getElementById('builderPageElementOpacity');
  const pageElementRotation = document.getElementById('builderPageElementRotation');
  const pageElementMarginTop = document.getElementById('builderPageElementMarginTop');
  const pageElementMarginBottom = document.getElementById('builderPageElementMarginBottom');
  const pageRemoveBtn = document.getElementById('builderPageRemoveBtn');
  const pageDuplicateBtn = document.getElementById('builderPageDuplicateBtn');
  const pageForwardBtn = document.getElementById('builderPageForwardBtn');
  const pageBackwardBtn = document.getElementById('builderPageBackwardBtn');
  const pageResetPositionBtn = document.getElementById('builderPageResetPositionBtn');
  const elementItems = document.querySelectorAll('[data-builder-element]');
  const previewStage = document.getElementById('previewStage');
  const previewOverlay = document.getElementById('previewDropOverlay');
  const defaultOverlayText = previewOverlay?.textContent || 'Solte para adicionar';
  const setElementOverlay = (isActive, text = '') => {
    if (!previewOverlay) return;
    if (isActive) {
      if (text) previewOverlay.textContent = text;
    } else {
      previewOverlay.textContent = defaultOverlayText;
    }
    previewOverlay.classList.toggle('active', !!isActive);
    previewStage?.classList.toggle('dragging', !!isActive);
  };
  const setElementDropTarget = (isActive) => {
    previewOverlay?.classList.toggle('drop-target', !!isActive);
  };

  const resolvePagePreviewUrl = (slug = '') => {
    if (!slug) return '';
    const safeSlug = encodeURIComponent(slug);
    if (pagesState.publicBaseUrl) {
      return `${pagesState.publicBaseUrl.replace(/\/+$/, '')}/${safeSlug}`;
    }
    const raw = urlInput?.value || previewFrameSrc || '';
    try {
      const baseUrl = raw ? new URL(raw, baseForRelative) : null;
      return baseUrl ? `${baseUrl.origin}/${safeSlug}` : `/${safeSlug}`;
    } catch (_) {
      return `/${safeSlug}`;
    }
  };

  const isPreviewOnSlug = (slug = '') => {
    if (!slug) return false;
    const iframe = document.getElementById('livePreview');
    const src = previewFrameSrc || iframe?.src || '';
    if (!src) return false;
    try {
      const url = new URL(src, baseForRelative);
      const querySlug = url.searchParams.get('page') || url.searchParams.get('pagina');
      if (querySlug && querySlug.toLowerCase() === slug.toLowerCase()) return true;
      const parts = url.pathname.split('/').filter(Boolean);
      const last = parts[parts.length - 1] || '';
      return last.toLowerCase() === slug.toLowerCase();
    } catch (_) {
      return false;
    }
  };

  const buildElementPayload = (type, preset = '') => {
    if (type === 'text') {
      const isTitlePreset = preset === 'title';
      return {
        type: 'text',
        id: createBuilderElementId(),
        text: pageTextInput?.value || (isTitlePreset ? 'Seu título aqui' : 'Clique para editar'),
        textType: isTitlePreset ? 'title' : (pageTextType?.value || 'text'),
        textSize: isTitlePreset && (!pageTextSize?.value || pageTextSize.value === '18')
          ? '42'
          : (pageTextSize?.value || ''),
        textAlign: pageTextAlign?.value || 'left',
        textColor: pageTextColor?.value || '#111827',
        textWeight: isTitlePreset ? '700' : (pageTextWeight?.value || '400'),
        textWidth: pageTextWidth?.value || '100%',
        textLineHeight: pageTextLineHeight?.value || '1.4',
        textLetterSpacing: pageTextLetterSpacing?.value || '0'
      };
    }
    if (type === 'image') {
      const placeholderSvg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">',
        '<rect width="1200" height="675" fill="#eef2f6"/>',
        '<rect x="430" y="190" width="340" height="245" rx="28" fill="#dbe5e1"/>',
        '<circle cx="520" cy="270" r="38" fill="#8eb7a8"/>',
        '<path d="M455 390l105-95 70 65 54-48 92 78z" fill="#4f8f78"/>',
        '<text x="600" y="505" text-anchor="middle" fill="#527065" font-family="Arial,sans-serif" font-size="32">Envie ou cole uma imagem</text>',
        '</svg>'
      ].join('');
      const placeholderUrl = `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(placeholderSvg)}`;
      const url = pageImageUrl?.value.trim() || placeholderUrl;
      return {
        type: 'image',
        id: createBuilderElementId(),
        imageUrl: url,
        imageWidth: pageImageWidth?.value || '100%',
        imageRadius: pageImageRadius?.value || '16',
        imageAspect: pageImageAspect?.value || 'auto',
        imageFit: pageImageFit?.value || 'cover',
        imageAlt: pageImageAlt?.value || (pageImageUrl?.value.trim() ? '' : 'Imagem pendente de substituição'),
        imageBorderWidth: pageImageBorderWidth?.value || '0',
        imageBorderColor: pageImageBorderColor?.value || '#d1d5db'
      };
    }
    if (type === 'button') {
      return {
        type: 'button',
        id: createBuilderElementId(),
        buttonText: pageButtonText?.value || 'Saiba mais',
        buttonUrl: pageButtonUrl?.value || '#',
        buttonStyle: pageButtonStyle?.value || 'primary',
        buttonAlign: pageButtonAlign?.value || 'left',
        buttonRadius: pageButtonRadius?.value || '12',
        buttonWidth: pageButtonWidth?.value || 'auto',
        buttonFontSize: pageButtonFontSize?.value || '16',
        buttonPadding: pageButtonPadding?.value || '14'
      };
    }
    if (type === 'divider') {
      return {
        type: 'divider',
        id: createBuilderElementId(),
        dividerColor: pageDividerColor?.value || '#d1d5db',
        dividerThickness: pageDividerThickness?.value || '1',
        dividerWidth: pageDividerWidth?.value || '100%',
        dividerStyle: pageDividerStyle?.value || 'solid'
      };
    }
    if (type === 'spacer') {
      return {
        type: 'spacer',
        id: createBuilderElementId(),
        spacerHeight: pageSpacerHeight?.value || '48'
      };
    }
    return null;
  };

  const sendPageElementToIframe = (payload) => {
    const iframe = document.getElementById('livePreview');
    if (!iframe || !iframe.contentWindow || !previewFrameHasLoaded) return;
    const allowSpecificOrigin = previewIsReady && previewFrameOrigin && previewFrameOrigin !== 'null';
    const targetOrigin = allowSpecificOrigin ? previewFrameOrigin : '*';
    iframe.contentWindow.postMessage({ type: 'builder-add-element', element: payload }, targetOrigin);
  };

  const handleAddElement = (payload) => {
    if (!payload) return;
    const slug = pageSelect?.value || pagesState.selectedId;
    if (!slug) {
      setPageStatus('Selecione uma página antes de adicionar elementos.', '#ff6b6b');
      return;
    }
    const page = pagesState.items.find(item => item.id === slug);
    if (!page) {
      setPageStatus('Página não encontrada.', '#ff6b6b');
      return;
    }
    const html = buildPageElementHtml(payload);
    if (!html) {
      setPageStatus('Não foi possível criar o elemento.', '#ff6b6b');
      return;
    }
    const idMarker = payload.id ? `data-builder-element-id="${payload.id}"` : '';
    if (!idMarker || !(page.html || '').includes(idMarker)) {
      page.html = (page.html || '') + html;
    }
    page.updatedAt = new Date().toISOString();
    pagesState.selectedId = slug;
    activePageElementId = payload.id || '';
    activePageElementType = payload.type || '';
    activePageElementData = Object.assign({}, payload);
    activeEditableContentKey = '';
    activeEditableContentData = null;
    updateRemoveBtnState();
    if (!isPreviewOnSlug(slug)) {
      pendingPageElement = payload;
      pendingPageSlug = slug;
      const targetUrl = resolvePagePreviewUrl(slug);
      if (urlInput) urlInput.value = targetUrl;
      setIframeSource(targetUrl);
      setPageStatus('Carregando a página na prévia...', '#2ec27e');
      return;
    }
    sendPageElementToIframe(payload);
    if (previewIsReady && !previewSupportsPageElements && !['text', 'image'].includes(payload.type)) {
      setPageStatus('O preview ainda usa o renderizador antigo. Publique e recarregue loja.html, loja.js e sw.js.', '#b45309');
    } else {
      setPageStatus('Elemento adicionado. Salve a página para persistir.', '#2ec27e');
    }
  };

  const sendUpdateToIframe = (updates = {}) => {
    if (!activePageElementId) return;
    activePageElementData = Object.assign({}, activePageElementData || {}, updates, {
      id: activePageElementId,
      type: activePageElementType
    });
    const iframe = document.getElementById('livePreview');
    if (!iframe || !iframe.contentWindow || !previewFrameHasLoaded) return;
    const allowSpecificOrigin = previewIsReady && previewFrameOrigin && previewFrameOrigin !== 'null';
    const targetOrigin = allowSpecificOrigin ? previewFrameOrigin : '*';
    iframe.contentWindow.postMessage({
      type: 'builder-update-element',
      id: activePageElementId,
      updates
    }, targetOrigin);
  };
  const sendBuilderCommandToIframe = (type, payload = {}) => {
    const iframe = document.getElementById('livePreview');
    if (!iframe || !iframe.contentWindow || !previewFrameHasLoaded) return;
    const allowSpecificOrigin = previewIsReady && previewFrameOrigin && previewFrameOrigin !== 'null';
    const targetOrigin = allowSpecificOrigin ? previewFrameOrigin : '*';
    iframe.contentWindow.postMessage(Object.assign({ type }, payload), targetOrigin);
  };
  const sendRemoveToIframe = (id = '') => {
    if (!id) return;
    const iframe = document.getElementById('livePreview');
    if (!iframe || !iframe.contentWindow || !previewFrameHasLoaded) return;
    const allowSpecificOrigin = previewIsReady && previewFrameOrigin && previewFrameOrigin !== 'null';
    const targetOrigin = allowSpecificOrigin ? previewFrameOrigin : '*';
    iframe.contentWindow.postMessage({
      type: 'builder-remove-element',
      id
    }, targetOrigin);
  };
  const updateRemoveBtnState = () => {
    syncBuilderPageControls();
  };
  const clearActivePageElement = () => {
    activePageElementId = '';
    activePageElementType = '';
    activePageElementData = null;
    activeEditableContentKey = '';
    activeEditableContentData = null;
    updateRemoveBtnState();
  };
  const requestBuilderPageHtml = (slug = '') => {
    const normalized = slugifyPage(slug);
    if (!normalized) return Promise.resolve(false);
    const iframe = document.getElementById('livePreview');
    if (!iframe || !iframe.contentWindow || !previewFrameHasLoaded) return Promise.resolve(false);
    const allowSpecificOrigin = previewIsReady && previewFrameOrigin && previewFrameOrigin !== 'null';
    const targetOrigin = allowSpecificOrigin ? previewFrameOrigin : '*';
    if (pendingPageHtmlRequest?.resolve) {
      pendingPageHtmlRequest.resolve(false);
    }
    return new Promise(resolve => {
      const timeout = setTimeout(() => {
        if (pendingPageHtmlRequest?.resolve === resolve) {
          pendingPageHtmlRequest = null;
        }
        resolve(false);
      }, 1200);
      pendingPageHtmlRequest = {
        slug: normalized,
        resolve: (ok = true) => {
          clearTimeout(timeout);
          if (pendingPageHtmlRequest?.resolve === resolve) {
            pendingPageHtmlRequest = null;
          }
          resolve(ok);
        }
      };
      try {
        iframe.contentWindow.postMessage({ type: 'builder-request-page-html', slug: normalized }, targetOrigin);
      } catch (err) {
        clearTimeout(timeout);
        pendingPageHtmlRequest = null;
        resolve(false);
      }
    });
  };

  await loadPagesData();
  refreshBuilderPageSelect();
  if (pageSelect) {
    pageSelect.addEventListener('change', () => {
      pagesState.selectedId = pageSelect.value || null;
      clearActivePageElement();
    });
  }
  pageLoadBtn?.addEventListener('click', () => {
    const slug = pageSelect?.value || '';
    if (!slug) {
      setPageStatus('Selecione uma página para carregar.', '#ff6b6b');
      return;
    }
    pagesState.selectedId = slug;
    clearActivePageElement();
    const targetUrl = resolvePagePreviewUrl(slug);
    if (urlInput) urlInput.value = targetUrl;
    setIframeSource(targetUrl);
    setPageStatus('Página carregada na prévia.');
  });
  pageSaveBtn?.addEventListener('click', async () => {
    const slug = pageSelect?.value || pagesState.selectedId;
    if (!slug) {
      setPageStatus('Selecione uma página para salvar.', '#ff6b6b');
      return;
    }
    pageSaveBtn.disabled = true;
    setPageStatus('Salvando página...');
    try {
      if (isPreviewOnSlug(slug)) {
        await requestBuilderPageHtml(slug);
      }
      await savePagesSettings();
      setPageStatus('Página salva com sucesso!', '#2ec27e');
    } catch (error) {
      console.error('Erro ao salvar página:', error);
      setPageStatus(`Erro ao salvar: ${error.message}`, '#ff6b6b');
    } finally {
      pageSaveBtn.disabled = false;
    }
  });

  const updateEditableContent = (value) => {
    if (!activeEditableContentKey) return;
    const sanitized = clampContentValue(activeEditableContentKey, value);
    builderState.content = Object.assign({}, builderState.content, {
      [activeEditableContentKey]: sanitized
    });
    activeEditableContentData = Object.assign({}, activeEditableContentData || {}, { text: sanitized });
    applyBuilderToIframe();
    scheduleBuilderStateCommit();
  };
  const updateEditableStyle = (property, value) => {
    if (!activeEditableContentKey || !property) return;
    const current = Object.assign({}, builderState.contentStyles?.[activeEditableContentKey] || {});
    if (value === '' || value == null) delete current[property];
    else current[property] = value;
    const sanitized = sanitizeEditableContentStyle(current);
    const styles = Object.assign({}, builderState.contentStyles || {});
    if (Object.keys(sanitized).length) styles[activeEditableContentKey] = sanitized;
    else delete styles[activeEditableContentKey];
    builderState.contentStyles = styles;
    applyBuilderToIframe();
    scheduleBuilderStateCommit();
  };
  const editableTextPropertyMap = {
    textSize: 'fontSize',
    textAlign: 'textAlign',
    textColor: 'color',
    textWeight: 'fontWeight',
    textWidth: 'width',
    textLineHeight: 'lineHeight',
    textLetterSpacing: 'letterSpacing'
  };
  const bindElementProperty = (input, type, key, eventName = 'input') => {
    input?.addEventListener(eventName, () => {
      if (type === 'text' && activeEditableContentKey) {
        if (key === 'text') updateEditableContent(input.value);
        else if (editableTextPropertyMap[key]) updateEditableStyle(editableTextPropertyMap[key], input.value);
        return;
      }
      if (activePageElementType !== type) return;
      sendUpdateToIframe({ [key]: input.value });
    });
  };
  bindElementProperty(pageTextInput, 'text', 'text');
  bindElementProperty(pageTextType, 'text', 'textType', 'change');
  bindElementProperty(pageTextSize, 'text', 'textSize');
  bindElementProperty(pageTextAlign, 'text', 'textAlign', 'change');
  bindElementProperty(pageTextColor, 'text', 'textColor');
  bindElementProperty(pageTextWeight, 'text', 'textWeight', 'change');
  bindElementProperty(pageTextWidth, 'text', 'textWidth');
  bindElementProperty(pageTextLineHeight, 'text', 'textLineHeight');
  bindElementProperty(pageTextLetterSpacing, 'text', 'textLetterSpacing');
  bindElementProperty(pageImageUrl, 'image', 'imageUrl', 'change');
  bindElementProperty(pageImageWidth, 'image', 'imageWidth');
  bindElementProperty(pageImageRadius, 'image', 'imageRadius');
  bindElementProperty(pageImageAspect, 'image', 'imageAspect', 'change');
  bindElementProperty(pageImageFit, 'image', 'imageFit', 'change');
  bindElementProperty(pageImageAlt, 'image', 'imageAlt');
  bindElementProperty(pageImageBorderWidth, 'image', 'imageBorderWidth');
  bindElementProperty(pageImageBorderColor, 'image', 'imageBorderColor');
  bindElementProperty(pageButtonText, 'button', 'buttonText');
  bindElementProperty(pageButtonUrl, 'button', 'buttonUrl');
  bindElementProperty(pageButtonStyle, 'button', 'buttonStyle', 'change');
  bindElementProperty(pageButtonAlign, 'button', 'buttonAlign', 'change');
  bindElementProperty(pageButtonRadius, 'button', 'buttonRadius');
  bindElementProperty(pageButtonWidth, 'button', 'buttonWidth');
  bindElementProperty(pageButtonFontSize, 'button', 'buttonFontSize');
  bindElementProperty(pageButtonPadding, 'button', 'buttonPadding');
  bindElementProperty(pageDividerColor, 'divider', 'dividerColor');
  bindElementProperty(pageDividerThickness, 'divider', 'dividerThickness');
  bindElementProperty(pageDividerWidth, 'divider', 'dividerWidth');
  bindElementProperty(pageDividerStyle, 'divider', 'dividerStyle', 'change');
  bindElementProperty(pageSpacerHeight, 'spacer', 'spacerHeight');

  const bindCommonElementProperty = (input, key) => {
    input?.addEventListener('input', () => {
      if (activeEditableContentKey) {
        const editableProperty = {
          opacity: 'opacity',
          rotation: 'rotation',
          marginTop: 'marginTop',
          marginBottom: 'marginBottom'
        }[key];
        if (editableProperty) updateEditableStyle(editableProperty, input.value);
        return;
      }
      if (!activePageElementId) return;
      sendUpdateToIframe({ [key]: input.value });
    });
  };
  bindCommonElementProperty(pageElementX, 'posX');
  bindCommonElementProperty(pageElementY, 'posY');
  bindCommonElementProperty(pageElementOpacity, 'opacity');
  bindCommonElementProperty(pageElementRotation, 'rotation');
  bindCommonElementProperty(pageElementMarginTop, 'marginTop');
  bindCommonElementProperty(pageElementMarginBottom, 'marginBottom');

  pageImageUploadBtn?.addEventListener('click', async () => {
    const file = pageImageFile?.files?.[0];
    if (!file) {
      if (pageImageUploadStatus) {
        pageImageUploadStatus.innerText = 'Selecione uma imagem antes de enviar.';
        pageImageUploadStatus.style.color = '#ff6b6b';
      }
      return;
    }
    pageImageUploadBtn.disabled = true;
    if (pageImageUploadStatus) {
      pageImageUploadStatus.innerText = 'Enviando imagem...';
      pageImageUploadStatus.style.color = '';
    }
    try {
      const secureUrl = await uploadBuilderImage(file, 'builder-pages');
      if (pageImageUrl) pageImageUrl.value = secureUrl;
      if (activePageElementType === 'image') {
        sendUpdateToIframe({ imageUrl: secureUrl });
      }
      if (pageImageUploadStatus) {
        pageImageUploadStatus.innerText = 'Imagem enviada com sucesso!';
        pageImageUploadStatus.style.color = '#2ec27e';
      }
      if (pageImageFile) pageImageFile.value = '';
    } catch (err) {
      console.error('Erro upload imagem página', err);
      if (pageImageUploadStatus) {
        pageImageUploadStatus.innerText = `Erro: ${err.message}`;
        pageImageUploadStatus.style.color = '#ff6b6b';
      }
    } finally {
      pageImageUploadBtn.disabled = false;
      setTimeout(() => { if (pageImageUploadStatus) pageImageUploadStatus.innerText = ''; }, 4000);
    }
  });
  pageRemoveBtn?.addEventListener('click', () => {
    if (!activePageElementId) return;
    const targetId = activePageElementId;
    sendRemoveToIframe(targetId);
    clearActivePageElement();
    setPageStatus('Elemento removido. Salve a página para persistir.', '#2ec27e');
  });
  pageDuplicateBtn?.addEventListener('click', () => {
    if (!activePageElementData || !activePageElementType) return;
    const duplicate = Object.assign({}, activePageElementData, {
      id: createBuilderElementId(),
      type: activePageElementType
    });
    delete duplicate.posX;
    delete duplicate.posY;
    delete duplicate.zIndex;
    handleAddElement(duplicate);
    setPageStatus('Elemento duplicado. Arraste para posicionar.', '#2ec27e');
  });
  pageForwardBtn?.addEventListener('click', () => {
    if (!activePageElementId) return;
    sendBuilderCommandToIframe('builder-layer-element', { id: activePageElementId, direction: 'forward' });
  });
  pageBackwardBtn?.addEventListener('click', () => {
    if (!activePageElementId) return;
    sendBuilderCommandToIframe('builder-layer-element', { id: activePageElementId, direction: 'backward' });
  });
  pageResetPositionBtn?.addEventListener('click', () => {
    if (activeEditableContentKey) {
      const key = activeEditableContentKey;
      const styles = Object.assign({}, builderState.contentStyles || {});
      delete styles[key];
      builderState.contentStyles = styles;
      applyBuilderToIframe();
      sendBuilderCommandToIframe('builder-request-editable-selection', { key });
      scheduleBuilderStateCommit(0);
      setPageStatus('Estilo original do texto restaurado.', '#2ec27e');
      return;
    }
    if (!activePageElementId) return;
    sendBuilderCommandToIframe('builder-reset-element-position', { id: activePageElementId });
    setPageStatus('Posição restaurada ao fluxo da página.', '#2ec27e');
  });

  let draggingElementPayload = null;
  const elementDragMessage = 'Solte para adicionar elemento';
  const handleElementDragOver = (event) => {
    const payload = draggingElementPayload || readPayloadFromDataTransfer(event);
    if (!payload) return;
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
    setElementOverlay(true, elementDragMessage);
    setElementDropTarget(true);
  };
  const handleElementDragLeave = (event) => {
    const payload = draggingElementPayload || readPayloadFromDataTransfer(event);
    if (!payload) return;
    if (previewStage?.contains(event.relatedTarget)) return;
    setElementDropTarget(false);
  };
  const handleElementDrop = (event) => {
    const payload = readPayloadFromDataTransfer(event) || draggingElementPayload;
    if (!payload) return;
    event.preventDefault();
    event.stopPropagation();
    setElementDropTarget(false);
    setElementOverlay(false);
    handleAddElement(payload);
    draggingElementPayload = null;
  };
  elementItems.forEach(item => {
    item.tabIndex = 0;
    item.setAttribute('role', 'button');
    const addElementFromPalette = () => {
      const payload = buildElementPayload(item.dataset.builderElement, item.dataset.builderPreset || '');
      if (payload) handleAddElement(payload);
    };
    item.addEventListener('click', () => {
      showBuilderElementInspector(item.dataset.builderElement || 'text');
    });
    item.addEventListener('dblclick', addElementFromPalette);
    item.addEventListener('keydown', event => {
      if (event.key !== 'Enter') return;
      event.preventDefault();
      addElementFromPalette();
    });
    item.addEventListener('dragstart', (event) => {
      const type = item.dataset.builderElement;
      const preset = item.dataset.builderPreset || '';
      showBuilderElementInspector(type);
      const payload = buildElementPayload(type, preset);
      if (!payload) {
        event.preventDefault();
        return;
      }
      draggingElementPayload = payload;
      if (event.dataTransfer) {
        event.dataTransfer.setData('application/json', JSON.stringify(payload));
        event.dataTransfer.setData('text/plain', payload.type || 'element');
        event.dataTransfer.effectAllowed = 'copy';
      }
      setElementOverlay(true, elementDragMessage);
      setElementDropTarget(false);
      setPageStatus('');
    });
    item.addEventListener('dragend', () => {
      draggingElementPayload = null;
      setElementDropTarget(false);
      setElementOverlay(false);
    });
  });

  previewStage?.addEventListener('dragover', handleElementDragOver);
  previewStage?.addEventListener('dragleave', handleElementDragLeave);
  previewStage?.addEventListener('drop', handleElementDrop);
  showBuilderElementInspector('text');
  syncBuilderPageControls();

  // Drag & drop de seções com inserção previsível e feedback estável.
  const list = document.getElementById('sectionsList');
  let dragged = null;
  list.querySelectorAll('.section-item').forEach(li => {
    li.addEventListener('dragstart', event => {
      dragged = li;
      li.classList.add('dragging');
      list.classList.add('is-dragging');
      if (event.dataTransfer) {
        event.dataTransfer.effectAllowed = 'move';
        event.dataTransfer.setData('text/plain', li.dataset.section || '');
      }
    });
    li.addEventListener('dragend', () => {
      li.classList.remove('dragging');
      list.classList.remove('is-dragging');
      list.querySelectorAll('.drop-target, .drop-before, .drop-after').forEach(item => {
        item.classList.remove('drop-target', 'drop-before', 'drop-after');
      });
      dragged = null;
      applyOrderFromList();
    });
    li.addEventListener('dragover', event => {
      event.preventDefault();
      const over = event.currentTarget;
      if (!dragged || over === dragged) return;
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
      const rect = over.getBoundingClientRect();
      const before = (event.clientY - rect.top) < rect.height / 2;
      over.classList.toggle('drop-before', before);
      over.classList.toggle('drop-after', !before);
      over.classList.add('drop-target');
      window.requestAnimationFrame(() => {
        over.parentNode.insertBefore(dragged, before ? over : over.nextSibling);
      });
    });
    li.addEventListener('dragleave', event => {
      event.currentTarget.classList.remove('drop-target', 'drop-before', 'drop-after');
    });
    li.addEventListener('drop', event => {
      event.preventDefault();
      event.currentTarget.classList.remove('drop-target', 'drop-before', 'drop-after');
    });
  });

  function applyOrderFromList(){
    builderState.sections = normalizeSectionOrder(
      Array.from(list.querySelectorAll('.section-item')).map(li => li.dataset.section)
    );
    const itemsMap = {};
    Array.from(list.querySelectorAll('.section-item')).forEach(li => { itemsMap[li.dataset.section] = li; });
    builderState.sections.forEach(key => { const li = itemsMap[key]; if (li) list.appendChild(li); });
    applyBuilderToIframe();
    scheduleBuilderStateCommit(0);
  }
  list.querySelectorAll('[data-move]').forEach(button => {
    button.addEventListener('click', event => {
      event.stopPropagation();
      const item = button.closest('.section-item');
      if (!item) return;
      const direction = Number(button.dataset.move || 0);
      const sibling = direction < 0 ? item.previousElementSibling : item.nextElementSibling;
      if (!sibling) return;
      if (direction < 0) list.insertBefore(item, sibling);
      else list.insertBefore(sibling, item);
      applyOrderFromList();
    });
  });

  // Visibilidade
  const vHero = document.getElementById('toggleHero');
  const vSearch = document.getElementById('toggleSearch');
  const vCategories = document.getElementById('toggleCategories');
  [vHero,vSearch,vCategories].forEach(cb => cb?.addEventListener('change', ()=>{
    builderState.visibility.hero = !!vHero?.checked;
    builderState.visibility.search = !!vSearch?.checked;
    builderState.visibility.categories = !!vCategories?.checked;
    applyBuilderToIframe();
  }));

  // Tema
  const p = document.getElementById('themePrimary');
  const t = document.getElementById('themeText');
  const h = document.getElementById('themeHeader');
  [p,t,h].forEach(inp => inp?.addEventListener('input', ()=>{
    builderState.theme.primary = p.value;
    builderState.theme.text = t.value;
    builderState.theme.header = h.value;
    builderState.header = sanitizeHeaderConfig(
      Object.assign({}, builderState.header, { background: h.value }),
      h.value
    );
    if (headerControls.background) headerControls.background.value = builderState.header.background;
    applyBuilderToIframe();
  }));

  const headerControls = {
    visible: document.getElementById('headerVisible'),
    sticky: document.getElementById('headerSticky'),
    showTopbar: document.getElementById('headerShowTopbar'),
    showSearch: document.getElementById('headerShowSearch'),
    showAccount: document.getElementById('headerShowAccount'),
    showCart: document.getElementById('headerShowCart'),
    showMenu: document.getElementById('headerShowMenu'),
    searchPlaceholder: document.getElementById('headerSearchPlaceholder'),
    logoSize: document.getElementById('headerLogoSize'),
    background: document.getElementById('headerBackground'),
    text: document.getElementById('headerTextColor'),
    topbarBackground: document.getElementById('headerTopbarBackground'),
    topbarText: document.getElementById('headerTopbarText'),
    linkProducts: document.getElementById('headerLinkProducts'),
    linkCategories: document.getElementById('headerLinkCategories'),
    linkAbout: document.getElementById('headerLinkAbout'),
    linkContact: document.getElementById('headerLinkContact')
  };
  const footerControls = {
    visible: document.getElementById('footerVisible'),
    showConfidence: document.getElementById('footerShowConfidence'),
    background: document.getElementById('footerBackground'),
    text: document.getElementById('footerTextColor'),
    heading: document.getElementById('footerHeadingColor'),
    linkAbout: document.getElementById('footerLinkAbout'),
    linkContact: document.getElementById('footerLinkContact'),
    linkBlog: document.getElementById('footerLinkBlog'),
    linkTracking: document.getElementById('footerLinkTracking'),
    linkReturns: document.getElementById('footerLinkReturns'),
    linkFaq: document.getElementById('footerLinkFaq'),
    linkTerms: document.getElementById('footerLinkTerms'),
    linkPrivacy: document.getElementById('footerLinkPrivacy'),
    linkCookies: document.getElementById('footerLinkCookies')
  };

  function syncHeaderFooterInputs(){
    const headerCfg = sanitizeHeaderConfig(builderState.header, builderState.theme.header);
    const footerCfg = sanitizeFooterConfig(builderState.footer);
    builderState.header = headerCfg;
    builderState.footer = footerCfg;
    builderState.theme.header = headerCfg.background;

    ['visible', 'sticky', 'showTopbar', 'showSearch', 'showAccount', 'showCart', 'showMenu'].forEach(key => {
      if (headerControls[key]) headerControls[key].checked = !!headerCfg[key];
    });
    if (headerControls.searchPlaceholder) headerControls.searchPlaceholder.value = headerCfg.searchPlaceholder;
    if (headerControls.logoSize) headerControls.logoSize.value = headerCfg.logoSize;
    if (headerControls.background) headerControls.background.value = headerCfg.background;
    if (headerControls.text) headerControls.text.value = headerCfg.text;
    if (headerControls.topbarBackground) headerControls.topbarBackground.value = headerCfg.topbarBackground;
    if (headerControls.topbarText) headerControls.topbarText.value = headerCfg.topbarText;
    if (headerControls.linkProducts) headerControls.linkProducts.value = headerCfg.links.products;
    if (headerControls.linkCategories) headerControls.linkCategories.value = headerCfg.links.categories;
    if (headerControls.linkAbout) headerControls.linkAbout.value = headerCfg.links.about;
    if (headerControls.linkContact) headerControls.linkContact.value = headerCfg.links.contact;

    if (footerControls.visible) footerControls.visible.checked = !!footerCfg.visible;
    if (footerControls.showConfidence) footerControls.showConfidence.checked = !!footerCfg.showConfidence;
    if (footerControls.background) footerControls.background.value = footerCfg.background;
    if (footerControls.text) footerControls.text.value = footerCfg.text;
    if (footerControls.heading) footerControls.heading.value = footerCfg.heading;
    if (footerControls.linkAbout) footerControls.linkAbout.value = footerCfg.links.about;
    if (footerControls.linkContact) footerControls.linkContact.value = footerCfg.links.contact;
    if (footerControls.linkBlog) footerControls.linkBlog.value = footerCfg.links.blog;
    if (footerControls.linkTracking) footerControls.linkTracking.value = footerCfg.links.tracking;
    if (footerControls.linkReturns) footerControls.linkReturns.value = footerCfg.links.returns;
    if (footerControls.linkFaq) footerControls.linkFaq.value = footerCfg.links.faq;
    if (footerControls.linkTerms) footerControls.linkTerms.value = footerCfg.links.terms;
    if (footerControls.linkPrivacy) footerControls.linkPrivacy.value = footerCfg.links.privacy;
    if (footerControls.linkCookies) footerControls.linkCookies.value = footerCfg.links.cookies;
    if (h) h.value = headerCfg.background;
  }

  function readHeaderFooterFromDOM(){
    builderState.header = sanitizeHeaderConfig({
      visible: !!headerControls.visible?.checked,
      sticky: !!headerControls.sticky?.checked,
      showTopbar: !!headerControls.showTopbar?.checked,
      showSearch: !!headerControls.showSearch?.checked,
      showAccount: !!headerControls.showAccount?.checked,
      showCart: !!headerControls.showCart?.checked,
      showMenu: !!headerControls.showMenu?.checked,
      searchPlaceholder: headerControls.searchPlaceholder?.value,
      logoSize: headerControls.logoSize?.value,
      background: headerControls.background?.value,
      text: headerControls.text?.value,
      topbarBackground: headerControls.topbarBackground?.value,
      topbarText: headerControls.topbarText?.value,
      links: {
        products: headerControls.linkProducts?.value,
        categories: headerControls.linkCategories?.value,
        about: headerControls.linkAbout?.value,
        contact: headerControls.linkContact?.value
      }
    }, builderState.theme.header);
    builderState.theme.header = builderState.header.background;
    builderState.footer = sanitizeFooterConfig({
      visible: !!footerControls.visible?.checked,
      showConfidence: !!footerControls.showConfidence?.checked,
      background: footerControls.background?.value,
      text: footerControls.text?.value,
      heading: footerControls.heading?.value,
      links: {
        about: footerControls.linkAbout?.value,
        contact: footerControls.linkContact?.value,
        blog: footerControls.linkBlog?.value,
        tracking: footerControls.linkTracking?.value,
        returns: footerControls.linkReturns?.value,
        faq: footerControls.linkFaq?.value,
        terms: footerControls.linkTerms?.value,
        privacy: footerControls.linkPrivacy?.value,
        cookies: footerControls.linkCookies?.value
      }
    });
    if (h) h.value = builderState.header.background;
    applyBuilderToIframe();
  }

  Object.values(headerControls).forEach(control => {
    control?.addEventListener(control.type === 'checkbox' ? 'change' : 'input', readHeaderFooterFromDOM);
  });
  Object.values(footerControls).forEach(control => {
    control?.addEventListener(control.type === 'checkbox' ? 'change' : 'input', readHeaderFooterFromDOM);
  });
  syncHeaderFooterInputs();

  // Banners
  const bannerSlots = [1,2,3].map(idx => ({
    url: document.getElementById(`bannerUrl${idx}`),
    file: document.getElementById(`bannerFile${idx}`),
    btn: document.getElementById(`bannerUploadBtn${idx}`),
    status: document.getElementById(`bannerUploadStatus${idx}`)
  }));
  bannerSlots.forEach((slot, index)=>{
    slot.url?.addEventListener('input', ()=>{
      builderState.banners[index] = slot.url.value.trim();
      builderState.banner = builderState.banners[0] || '';
      applyBuilderToIframe();
    });
    slot.btn?.addEventListener('click', async ()=>{
      const file = slot.file?.files?.[0];
      if (!file){
        if (slot.status){
          slot.status.innerText = 'Selecione uma imagem antes de enviar.';
          slot.status.style.color = '#ff6b6b';
        }
        return;
      }
      slot.btn.disabled = true;
      if (slot.status){
        slot.status.innerText = 'Enviando imagem...';
        slot.status.style.color = '';
      }
      try {
        const secureUrl = await uploadBuilderImage(file, 'builder-banners');
        builderState.banners[index] = secureUrl;
        builderState.banner = builderState.banners[0] || '';
        if (slot.url) slot.url.value = secureUrl;
        applyBuilderToIframe();
        scheduleBuilderStateCommit(0);
        if (slot.status){
          slot.status.innerText = 'Imagem enviada com sucesso!';
          slot.status.style.color = '#2ec27e';
        }
      } catch(err){
        console.error('Erro upload banner', err);
        if (slot.status){
          slot.status.innerText = `Erro: ${err.message}`;
          slot.status.style.color = '#ff6b6b';
        }
      } finally {
        slot.btn.disabled = false;
        setTimeout(()=> slot.status && (slot.status.innerText=''), 4000);
      }
    });
  });

  // Redes sociais
  const insta = document.getElementById('instaUrl');
  const fb = document.getElementById('fbUrl');
  const tw = document.getElementById('twUrl');
  ;[insta, fb, tw].forEach(inp => inp?.addEventListener('input', ()=>{
    builderState.socialLinks.instagram = insta?.value || '';
    builderState.socialLinks.facebook = fb?.value || '';
    builderState.socialLinks.twitter = tw?.value || '';
    applyBuilderToIframe();
  }));

  // Suporte (cores)
  const supportAccent = document.getElementById('supportAccentColor');
  const supportHeaderFrom = document.getElementById('supportHeaderFromColor');
  const supportHeaderTo = document.getElementById('supportHeaderToColor');
  function syncSupportInputs(){
    const cfg = sanitizeSupportConfig(builderState.support);
    builderState.support = cfg;
    if (supportAccent) supportAccent.value = cfg.accent;
    if (supportHeaderFrom) supportHeaderFrom.value = cfg.headerFrom;
    if (supportHeaderTo) supportHeaderTo.value = cfg.headerTo;
  }
  function updateSupport(partial){
    builderState.support = sanitizeSupportConfig(Object.assign({}, builderState.support, partial));
    syncSupportInputs();
    applyBuilderToIframe();
  }
  supportAccent?.addEventListener('input', ()=> updateSupport({ accent: supportAccent.value }));
  supportHeaderFrom?.addEventListener('input', ()=> updateSupport({ headerFrom: supportHeaderFrom.value }));
  supportHeaderTo?.addEventListener('input', ()=> updateSupport({ headerTo: supportHeaderTo.value }));
  syncSupportInputs();

  const installmentControls = {
    enabled: document.getElementById('installmentsEnabled'),
    allFree: document.getElementById('installmentsAllFree'),
    max: document.getElementById('installmentsMax'),
    free: document.getElementById('installmentsFree'),
    rate: document.getElementById('installmentsRate')
  };

  function syncInstallmentInputs(){
    const cfg = sanitizeInstallmentConfig(builderState.installments);
    builderState.installments = cfg;
    if (installmentControls.enabled) installmentControls.enabled.checked = !!cfg.enabled;
    if (installmentControls.allFree) installmentControls.allFree.checked = !!cfg.allInterestFree;
    if (installmentControls.max) installmentControls.max.value = cfg.max;
    if (installmentControls.free) installmentControls.free.value = cfg.interestFree;
    if (installmentControls.rate) installmentControls.rate.value = cfg.interestRate;
    const disableAll = !cfg.enabled;
    const disableInterestConfig = disableAll || cfg.allInterestFree;
    if (installmentControls.max) installmentControls.max.disabled = disableAll;
    if (installmentControls.free) installmentControls.free.disabled = disableInterestConfig;
    if (installmentControls.rate) installmentControls.rate.disabled = disableInterestConfig;
  }

  function updateInstallments(partial){
    builderState.installments = sanitizeInstallmentConfig(Object.assign({}, builderState.installments, partial));
    syncInstallmentInputs();
    applyBuilderToIframe();
  }

  installmentControls.enabled?.addEventListener('change', () => {
    updateInstallments({ enabled: !!installmentControls.enabled.checked });
  });
  installmentControls.allFree?.addEventListener('change', () => {
    updateInstallments({ allInterestFree: !!installmentControls.allFree.checked });
  });
  installmentControls.max?.addEventListener('input', () => {
    updateInstallments({ max: installmentControls.max.value });
  });
  installmentControls.free?.addEventListener('input', () => {
    updateInstallments({ interestFree: installmentControls.free.value });
  });
  installmentControls.rate?.addEventListener('input', () => {
    updateInstallments({ interestRate: installmentControls.rate.value });
  });
  syncInstallmentInputs();

  function readInstallmentsFromDOM(){
    const partial = {};
    if (installmentControls.enabled) partial.enabled = !!installmentControls.enabled.checked;
    if (installmentControls.allFree) partial.allInterestFree = !!installmentControls.allFree.checked;
    if (installmentControls.max) partial.max = installmentControls.max.value;
    if (installmentControls.free) partial.interestFree = installmentControls.free.value;
    if (installmentControls.rate) partial.interestRate = installmentControls.rate.value;
    builderState.installments = sanitizeInstallmentConfig(Object.assign({}, builderState.installments, partial));
    syncInstallmentInputs();
  }

  const categoryIconPanel = {
    container: document.getElementById('categoryIconPanel'),
    empty: document.getElementById('categoryIconEmpty'),
    form: document.getElementById('categoryIconForm'),
    name: document.getElementById('categoryIconName'),
    id: document.getElementById('categoryIconId'),
    url: document.getElementById('categoryIconUrl'),
    file: document.getElementById('categoryIconFile'),
    uploadBtn: document.getElementById('categoryIconUploadBtn'),
    removeBtn: document.getElementById('categoryIconRemoveBtn'),
    status: document.getElementById('categoryIconStatus')
  };
  let selectedCategoryForIcons = null;

  function updateCategoryIconPanel(){
    if (!categoryIconPanel.form || !categoryIconPanel.empty) return;
    const hasSelection = !!(selectedCategoryForIcons && resolveSelectionKey(selectedCategoryForIcons));
    if (!hasSelection) {
      categoryIconPanel.form.classList.add('hidden');
      categoryIconPanel.empty.classList.remove('hidden');
      if (categoryIconPanel.url) categoryIconPanel.url.value = '';
      return;
    }
    categoryIconPanel.form.classList.remove('hidden');
    categoryIconPanel.empty.classList.add('hidden');
    categoryIconPanel.name.innerText = selectedCategoryForIcons.name || '—';
    categoryIconPanel.id.innerText = selectedCategoryForIcons.id || '—';
    const key = resolveSelectionKey(selectedCategoryForIcons);
    const idx = findCategoryIconIndexByKey(key);
    const entry = idx >= 0 ? builderState.categoryIcons[idx] : null;
    if (categoryIconPanel.url) categoryIconPanel.url.value = entry?.url || '';
    if (categoryIconPanel.status) {
      categoryIconPanel.status.innerText = '';
      categoryIconPanel.status.style.color = '';
    }
  }

  function setSelectedCategoryForIcons(category){
    if (!category || (!category.id && !category.name)) {
      selectedCategoryForIcons = null;
    } else {
      selectedCategoryForIcons = {
        id: category.id ? String(category.id) : '',
        name: category.name ? String(category.name) : ''
      };
    }
    updateCategoryIconPanel();
    pendingCategoryIconSelection = null;
  }

  function assignCategoryIconUrl(urlValue){
    if (!selectedCategoryForIcons) return;
    const key = resolveSelectionKey(selectedCategoryForIcons);
    if (!key) return;
    ensureCategoryIconsArray();
    const payload = {
      key,
      url: urlValue,
      label: selectedCategoryForIcons.name || ''
    };
    const idx = findCategoryIconIndexByKey(key);
    if (urlValue) {
      if (idx >= 0) builderState.categoryIcons[idx] = payload;
      else builderState.categoryIcons.push(payload);
    } else if (idx >= 0) {
      builderState.categoryIcons.splice(idx, 1);
    }
    applyBuilderToIframe();
    scheduleBuilderStateCommit();
  }

  categoryIconPanel.url?.addEventListener('input', (event) => {
    assignCategoryIconUrl(event.target.value.trim());
  });

  categoryIconPanel.removeBtn?.addEventListener('click', () => {
    if (!selectedCategoryForIcons) return;
    if (categoryIconPanel.url) categoryIconPanel.url.value = '';
    assignCategoryIconUrl('');
    if (categoryIconPanel.status) {
      categoryIconPanel.status.innerText = 'Ícone removido.';
      categoryIconPanel.status.style.color = '#f87171';
      setTimeout(() => { if (categoryIconPanel.status) categoryIconPanel.status.innerText = ''; }, 3000);
    }
  });

  categoryIconPanel.uploadBtn?.addEventListener('click', async () => {
    if (!selectedCategoryForIcons) return;
    const file = categoryIconPanel.file?.files?.[0];
    if (!file) {
      if (categoryIconPanel.status) {
        categoryIconPanel.status.innerText = 'Selecione uma imagem para enviar.';
        categoryIconPanel.status.style.color = '#f87171';
      }
      return;
    }
    categoryIconPanel.uploadBtn.disabled = true;
    if (categoryIconPanel.status) {
      categoryIconPanel.status.innerText = 'Enviando imagem...';
      categoryIconPanel.status.style.color = '';
    }
    try {
      const secureUrl = await uploadBuilderImage(file, 'category-icons');
      if (categoryIconPanel.url) categoryIconPanel.url.value = secureUrl;
      assignCategoryIconUrl(secureUrl);
      scheduleBuilderStateCommit(0);
      if (categoryIconPanel.status) {
        categoryIconPanel.status.innerText = 'Imagem enviada!';
        categoryIconPanel.status.style.color = '#2ec27e';
      }
    } catch (e) {
      console.error('Erro upload ícone categoria', e);
      if (categoryIconPanel.status) {
        categoryIconPanel.status.innerText = `Erro: ${e.message}`;
        categoryIconPanel.status.style.color = '#f87171';
      }
    } finally {
      categoryIconPanel.uploadBtn.disabled = false;
      setTimeout(() => { if (categoryIconPanel.status) categoryIconPanel.status.innerText = ''; }, 4000);
    }
  });

  window.__setCategoryIconSelection = setSelectedCategoryForIcons;
  if (pendingCategoryIconSelection) {
    setSelectedCategoryForIcons(pendingCategoryIconSelection);
  }

  const productShowcaseUi = {
    visible: document.getElementById('showcaseVisible'),
    limit: document.getElementById('showcaseLimit'),
    layouts: Array.from(document.querySelectorAll('[data-showcase-layout]'))
  };

  function syncProductShowcaseControls(){
    const config = sanitizeProductShowcaseConfig(builderState.productShowcase);
    builderState.productShowcase = config;
    if (productShowcaseUi.visible) productShowcaseUi.visible.checked = config.visible;
    if (productShowcaseUi.limit) productShowcaseUi.limit.value = String(config.limit);
    productShowcaseUi.layouts.forEach(button => {
      const active = button.dataset.showcaseLayout === config.layout;
      button.classList.toggle('active', active);
      button.setAttribute('aria-checked', active ? 'true' : 'false');
    });
  }

  function updateProductShowcase(patch = {}){
    builderState.productShowcase = sanitizeProductShowcaseConfig(Object.assign(
      {},
      builderState.productShowcase || {},
      patch
    ));
    syncProductShowcaseControls();
    applyBuilderToIframe();
    scheduleBuilderStateCommit(0);
  }

  productShowcaseUi.visible?.addEventListener('change', event => {
    updateProductShowcase({ visible: !!event.currentTarget.checked });
  });
  productShowcaseUi.limit?.addEventListener('change', event => {
    updateProductShowcase({ limit: Number.parseInt(event.currentTarget.value, 10) });
  });
  productShowcaseUi.layouts.forEach(button => {
    button.addEventListener('click', () => {
      updateProductShowcase({ layout: button.dataset.showcaseLayout });
    });
  });

  const productReviewsUi = {
    enabled: document.getElementById('reviewsEnabled'),
    allowComments: document.getElementById('reviewsAllowComments'),
    visibleCount: document.getElementById('reviewsVisibleCount')
  };

  function syncProductReviewsControls(){
    const config = sanitizeProductReviewsConfig(builderState.productReviews);
    builderState.productReviews = config;
    if (productReviewsUi.enabled) productReviewsUi.enabled.checked = config.enabled;
    if (productReviewsUi.allowComments) {
      productReviewsUi.allowComments.checked = config.allowComments;
      productReviewsUi.allowComments.disabled = !config.enabled;
    }
    if (productReviewsUi.visibleCount) {
      productReviewsUi.visibleCount.value = String(config.visibleCount);
      productReviewsUi.visibleCount.disabled = !config.enabled;
    }
  }

  function updateProductReviews(patch = {}){
    builderState.productReviews = sanitizeProductReviewsConfig(Object.assign(
      {},
      builderState.productReviews || {},
      patch
    ));
    syncProductReviewsControls();
    applyBuilderToIframe();
    scheduleBuilderStateCommit(0);
  }

  productReviewsUi.enabled?.addEventListener('change', event => {
    updateProductReviews({ enabled: !!event.currentTarget.checked });
  });
  productReviewsUi.allowComments?.addEventListener('change', event => {
    updateProductReviews({ allowComments: !!event.currentTarget.checked });
  });
  productReviewsUi.visibleCount?.addEventListener('change', event => {
    updateProductReviews({ visibleCount: Number.parseInt(event.currentTarget.value, 10) });
  });

  const collectionsUi = {
    available: document.getElementById('collectionsAvailableList'),
    active: document.getElementById('collectionsActiveList'),
    availableEmpty: document.getElementById('collectionsAvailableEmpty'),
    activeEmpty: document.getElementById('collectionsActiveEmpty'),
    preview: document.querySelector('.builder-preview'),
    previewStage: document.getElementById('previewStage'),
    previewOverlay: document.getElementById('previewDropOverlay')
  };
  let collectionsDragItem = null;
  let collectionsDragFromActive = false;
  let collectionsActiveDraggedEl = null;
  let collectionsDropHandlersReady = false;

  function normalizeCollectionEntry(raw = {}){
    const id = normalizeCollectionId(raw.id || raw.collectionId || raw.docId || '');
    const title = (raw.title || '').toString().trim() || 'Coleção';
    const subtitle = (raw.subtitle || '').toString().trim();
    const productIds = Array.isArray(raw.productIds) ? raw.productIds : [];
    return {
      id,
      title,
      subtitle,
      productCount: productIds.length,
      productCountLabel: (raw.productCountLabel || '').toString().trim(),
      dynamic: raw.dynamic === true
    };
  }

  function setCollectionsDropState(el, isActive){
    if (!el) return;
    el.classList.toggle('drop-target', !!isActive);
  }

  function setPreviewOverlayActive(isActive){
    if (!collectionsUi.previewOverlay) return;
    collectionsUi.previewOverlay.classList.toggle('active', !!isActive);
    collectionsUi.previewStage?.classList.toggle('dragging', !!isActive);
  }

  function updateCollectionsOrderFromDOM(){
    if (!collectionsUi.active) return;
    const ids = Array.from(collectionsUi.active.querySelectorAll('[data-collection-id]'))
      .map(el => normalizeCollectionId(el.dataset.collectionId));
    builderState.collections = sanitizeCollectionIds(ids);
    scheduleBuilderStateCommit(0);
  }

  function addCollectionToBuilder(collectionId){
    const id = normalizeCollectionId(collectionId);
    if (!id) return;
    const ids = sanitizeCollectionIds(builderState.collections);
    if (ids.includes(id)) return;
    builderState.collections = ids.concat(id);
    renderCollectionsPanel();
    applyBuilderToIframe();
    scheduleBuilderStateCommit(0);
  }

  function removeCollectionFromBuilder(collectionId){
    const id = normalizeCollectionId(collectionId);
    builderState.collections = sanitizeCollectionIds(builderState.collections).filter(item => item !== id);
    renderCollectionsPanel();
    applyBuilderToIframe();
    scheduleBuilderStateCommit(0);
  }

  function buildCollectionCard(entry, { active } = {}){
    const card = document.createElement('div');
    card.className = 'collection-card';
    card.draggable = true;
    card.dataset.collectionId = entry.id;
    card.innerHTML = `
      <div class="collection-title">${entry.title}</div>
      ${entry.subtitle ? `<div class="collection-subtitle">${entry.subtitle}</div>` : ''}
      <div class="collection-meta">${entry.productCountLabel || `${entry.productCount} produto(s)`}</div>
    `;
    if (active) {
      const actions = document.createElement('div');
      actions.className = 'collection-actions';
      const removeBtn = document.createElement('button');
      removeBtn.type = 'button';
      removeBtn.className = 'collection-remove';
      removeBtn.textContent = 'Remover';
      removeBtn.addEventListener('click', () => removeCollectionFromBuilder(entry.id));
      actions.appendChild(removeBtn);
      card.appendChild(actions);
    }
    return card;
  }

  function renderCollectionsPanel(){
    if (!collectionsUi.available || !collectionsUi.active) return;
    const available = collectionsCache.map(normalizeCollectionEntry).filter(entry => entry.id);
    collectionsIndex = new Map(available.map(entry => [entry.id, entry]));
    const activeIds = sanitizeCollectionIds(builderState.collections);
    builderState.collections = activeIds;

    collectionsUi.available.innerHTML = '';
    available.forEach(entry => {
      const card = buildCollectionCard(entry, { active: false });
      card.addEventListener('dragstart', (event) => {
        collectionsDragItem = entry.id;
        collectionsDragFromActive = false;
        card.classList.add('dragging');
        setPreviewOverlayActive(true);
        event.dataTransfer?.setData('text/plain', entry.id);
      });
      card.addEventListener('dragend', () => {
        collectionsDragItem = null;
        collectionsDragFromActive = false;
        card.classList.remove('dragging');
        setPreviewOverlayActive(false);
        setCollectionsDropState(collectionsUi.previewOverlay || collectionsUi.preview, false);
        setCollectionsDropState(collectionsUi.active, false);
      });
      collectionsUi.available.appendChild(card);
    });
    if (collectionsUi.availableEmpty) {
      collectionsUi.availableEmpty.style.display = available.length ? 'none' : '';
    }

    collectionsUi.active.innerHTML = '';
    activeIds.forEach(id => {
      const entry = collectionsIndex.get(id) || { id, title: 'Coleção indisponível', subtitle: '', productCount: 0 };
      const card = buildCollectionCard(entry, { active: true });
      card.addEventListener('dragstart', (event) => {
        collectionsActiveDraggedEl = card;
        collectionsDragItem = id;
        collectionsDragFromActive = true;
        card.classList.add('dragging');
        setPreviewOverlayActive(true);
        event.dataTransfer?.setData('text/plain', id);
      });
      card.addEventListener('dragend', () => {
        card.classList.remove('dragging');
        collectionsActiveDraggedEl = null;
        collectionsDragItem = null;
        collectionsDragFromActive = false;
        updateCollectionsOrderFromDOM();
        applyBuilderToIframe();
        setPreviewOverlayActive(false);
        setCollectionsDropState(collectionsUi.previewOverlay || collectionsUi.preview, false);
        setCollectionsDropState(collectionsUi.active, false);
      });
      collectionsUi.active.appendChild(card);
    });
    if (collectionsUi.activeEmpty) {
      collectionsUi.activeEmpty.style.display = activeIds.length ? 'none' : '';
    }

    if (!collectionsDropHandlersReady) {
      collectionsDropHandlersReady = true;
      const previewDropZone = collectionsUi.previewStage || collectionsUi.preview;
      const previewIndicator = collectionsUi.previewOverlay || collectionsUi.preview;
      collectionsUi.active?.addEventListener('dragover', (event) => {
        event.preventDefault();
        setCollectionsDropState(collectionsUi.active, true);
        const over = event.target.closest('.collection-card');
        if (!over || !collectionsActiveDraggedEl || over === collectionsActiveDraggedEl) return;
        const rect = over.getBoundingClientRect();
        const before = (event.clientY - rect.top) < rect.height / 2;
        over.parentNode.insertBefore(collectionsActiveDraggedEl, before ? over : over.nextSibling);
      });
      collectionsUi.active?.addEventListener('dragleave', () => {
        if (!collectionsDragItem) setCollectionsDropState(collectionsUi.active, false);
      });
      collectionsUi.active?.addEventListener('drop', (event) => {
        event.preventDefault();
        setCollectionsDropState(collectionsUi.active, false);
        const droppedId = normalizeCollectionId(event.dataTransfer?.getData('text/plain') || collectionsDragItem);
        if (!droppedId) return;
        if (!collectionsDragFromActive) addCollectionToBuilder(droppedId);
        updateCollectionsOrderFromDOM();
        applyBuilderToIframe();
      });
      previewDropZone?.addEventListener('dragover', (event) => {
        if (!collectionsDragItem) return;
        event.preventDefault();
        setPreviewOverlayActive(true);
        setCollectionsDropState(previewIndicator, true);
      });
      previewDropZone?.addEventListener('dragleave', () => {
        if (!collectionsDragItem) return;
        setPreviewOverlayActive(false);
        setCollectionsDropState(previewIndicator, false);
      });
      previewDropZone?.addEventListener('drop', (event) => {
        if (!collectionsDragItem) return;
        event.preventDefault();
        setPreviewOverlayActive(false);
        setCollectionsDropState(previewIndicator, false);
        const droppedId = normalizeCollectionId(event.dataTransfer?.getData('text/plain') || collectionsDragItem);
        if (!droppedId) return;
        addCollectionToBuilder(droppedId);
      });
    }
  }

  async function loadCollectionsForBuilder(){
    try {
      const result = await apiRequest('GET', 'collections').catch(() => []);
      const remoteCollections = Array.isArray(result) ? result : [];
      collectionsCache = [
        BEST_SELLERS_COLLECTION,
        ...remoteCollections.filter(collection => (
          normalizeCollectionId(collection?.id || collection?.collectionId || collection?.docId) !== BEST_SELLERS_COLLECTION_ID
        ))
      ];
    } catch (e) {
      console.error('Erro ao carregar coleções:', e);
      collectionsCache = [BEST_SELLERS_COLLECTION];
    }
    renderCollectionsPanel();
  }

  window.__builderSyncControls = () => {
    const itemsMap = {};
    Array.from(list.querySelectorAll('.section-item')).forEach(item => {
      itemsMap[item.dataset.section] = item;
    });
    builderState.sections.forEach((key, index) => {
      const item = itemsMap[key];
      if (!item) return;
      const indexLabel = item.querySelector('.section-item-label small');
      if (indexLabel) indexLabel.textContent = String(index + 1).padStart(2, '0');
      list.appendChild(item);
    });
    if (vHero) vHero.checked = !!builderState.visibility.hero;
    if (vSearch) vSearch.checked = !!builderState.visibility.search;
    if (vCategories) vCategories.checked = !!builderState.visibility.categories;
    if (p) p.value = builderState.theme.primary;
    if (t) t.value = builderState.theme.text;
    if (h) h.value = builderState.theme.header;
    syncHeaderFooterInputs();
    bannerSlots.forEach((slot, index) => {
      if (slot.url) slot.url.value = builderState.banners[index] || '';
    });
    if (insta) insta.value = builderState.socialLinks.instagram || '';
    if (fb) fb.value = builderState.socialLinks.facebook || '';
    if (tw) tw.value = builderState.socialLinks.twitter || '';
    syncSupportInputs();
    syncInstallmentInputs();
    syncProductShowcaseControls();
    syncProductReviewsControls();
    updateCategoryIconPanel();
    renderCollectionsPanel();
  };

  const stateInputSelector = [
    '#toggleHero', '#toggleSearch', '#toggleCategories',
    '#themePrimary', '#themeText', '#themeHeader',
    '#bannerUrl1', '#bannerUrl2', '#bannerUrl3',
    '#instaUrl', '#fbUrl', '#twUrl',
    '#supportAccentColor', '#supportHeaderFromColor', '#supportHeaderToColor',
    '#installmentsEnabled', '#installmentsAllFree', '#installmentsMax',
    '#installmentsFree', '#installmentsRate', '#categoryIconUrl',
    '#reviewsEnabled', '#reviewsAllowComments', '#reviewsVisibleCount',
    '[data-builder-header-control]', '[data-builder-footer-control]'
  ].join(',');
  const builderSidebar = document.querySelector('.builder-sidebar');
  const handleBuilderStateInput = event => {
    if (event.target?.matches?.(stateInputSelector)) scheduleBuilderStateCommit();
  };
  builderSidebar?.addEventListener('input', handleBuilderStateInput);
  builderSidebar?.addEventListener('change', handleBuilderStateInput);

  // Salvar no backend (reutiliza endpoint de settings)
  document.getElementById('saveBuilderBtn')?.addEventListener('click', async ()=>{
    const saveButton = document.getElementById('saveBuilderBtn');
    const saveTopButton = document.getElementById('saveBuilderTopBtn');
    if (saveButton) saveButton.disabled = true;
    if (saveTopButton) saveTopButton.disabled = true;
    status.innerText = 'Publicando alterações...';
    try {
      // Garante que o estado de parcelamento reflita os inputs (mesmo se o navegador não disparar 'input' em algum caso)
      try { readInstallmentsFromDOM(); } catch(_) {}
      try { readHeaderFooterFromDOM(); } catch(_) {}
      builderState.banners = normalizeBannerArray(builderState.banners, builderState.banner);
      builderState.banner = builderState.banners.find(Boolean) || '';
      const settings = await apiRequest('GET', 'catalog-settings').catch(()=>({}));
      const newSettings = Object.assign({}, settings||{}, {
        builder: buildBuilderPayload()
      });
      await apiRequest('POST','catalog-settings',{ body: newSettings });
      const pageSlug = pageSelect?.value || pagesState.selectedId || '';
      if (pageSlug && isPreviewOnSlug(pageSlug)) {
        await requestBuilderPageHtml(pageSlug);
      }
      if (pageSlug) {
        try {
          await savePagesSettings();
          setPageStatus('Página salva com sucesso!', '#2ec27e');
        } catch (err) {
          console.error('Erro ao salvar página:', err);
          setPageStatus(`Erro ao salvar página: ${err.message}`, '#ff6b6b');
        }
      }
      // Confirma que salvou (evita sensação de 'não salvou' por cache)
      try {
        const confirm = await apiRequest('GET', 'catalog-settings').catch(() => null);
        if (confirm && confirm.builder && confirm.builder.installments) {
          builderState.installments = sanitizeInstallmentConfig(confirm.builder.installments);
          syncInstallmentInputs();
        }
      } catch(_) {}
      markBuilderPublished();
      status.innerText = 'Loja publicada com sucesso!';
    } catch(e){
      console.error(e); status.innerText = 'Erro ao publicar. O rascunho local foi preservado.';
    } finally {
      if (saveButton) saveButton.disabled = false;
      if (saveTopButton) saveTopButton.disabled = false;
      setTimeout(()=> status.innerText='', 4000);
    }
  });

  // Carrega estado salvo (se existir) e aplica nos controles e preview
  let publishedState = cloneBuilderPayload();
  try {
    const current = await apiRequest('GET', 'catalog-settings').catch(() => ({}));
    if (current && current.builder) {
      assignBuilderPayload(current.builder);
    }
    publishedState = cloneBuilderPayload();
    const draft = readBuilderDraft();
    if (draft?.state && serializeBuilderPayload(draft.state) !== serializeBuilderPayload(publishedState)) {
      assignBuilderPayload(draft.state);
      status.innerText = 'Rascunho local restaurado.';
    }
  } catch (e) {
    console.warn('Não foi possível carregar estado do builder:', e);
  }
  window.__builderSyncControls();
  await loadCollectionsForBuilder();

  // Aplica ao preview se o iframe já tiver carregado
  applyBuilderToIframe();
  builderInitialized = true;
  initializeBuilderHistory(publishedState, cloneBuilderPayload());
}

function applyBuilderChromeToDocument(doc, rawHeader, rawFooter, legacyHeaderColor){
  if (!doc) return;
  const headerCfg = sanitizeHeaderConfig(rawHeader, legacyHeaderColor);
  const footerCfg = sanitizeFooterConfig(rawFooter);
  const root = doc.documentElement;
  root.style.setProperty('--builder-header-bg', headerCfg.background);
  root.style.setProperty('--builder-header-text', headerCfg.text);
  root.style.setProperty('--builder-topbar-bg', headerCfg.topbarBackground);
  root.style.setProperty('--builder-topbar-text', headerCfg.topbarText);
  root.style.setProperty('--builder-logo-size', `${headerCfg.logoSize}px`);
  root.style.setProperty('--builder-footer-bg', footerCfg.background);
  root.style.setProperty('--builder-footer-text', footerCfg.text);
  root.style.setProperty('--builder-footer-heading', footerCfg.heading);

  const topbar = doc.querySelector('.topbar');
  const navbar = doc.querySelector('.navbar,.site-header,#site-header');
  const search = doc.querySelector('.nav-search');
  const account = doc.querySelector('.account-area');
  const cart = doc.querySelector('.cart-btn');
  const menu = doc.querySelector('.nav-search-bar');
  if (topbar) topbar.style.display = headerCfg.visible && headerCfg.showTopbar ? '' : 'none';
  if (navbar) {
    navbar.style.display = headerCfg.visible ? '' : 'none';
    navbar.style.background = headerCfg.background;
    navbar.style.position = headerCfg.sticky ? '' : 'relative';
    navbar.style.top = headerCfg.sticky ? '' : 'auto';
  }
  if (search) search.style.display = headerCfg.showSearch ? '' : 'none';
  if (account) account.style.display = headerCfg.showAccount ? '' : 'none';
  if (cart) cart.style.display = headerCfg.showCart ? '' : 'none';
  if (menu) menu.style.display = headerCfg.showMenu ? '' : 'none';

  const searchInput = doc.getElementById('search-input');
  if (searchInput) searchInput.placeholder = headerCfg.searchPlaceholder;
  const headerLinks = {
    products: doc.getElementById('header-link-products'),
    categories: doc.getElementById('header-link-categories'),
    about: doc.getElementById('header-link-about'),
    contact: doc.getElementById('header-link-contact')
  };
  Object.keys(headerLinks).forEach(key => {
    if (headerLinks[key]) headerLinks[key].setAttribute('href', headerCfg.links[key]);
  });

  const footer = doc.querySelector('.footer');
  if (footer) {
    footer.style.display = footerCfg.visible ? '' : 'none';
    footer.style.background = footerCfg.background;
  }
  const confidence = doc.querySelector('.footer-confidence');
  if (confidence) confidence.style.display = footerCfg.showConfidence ? '' : 'none';
  const footerLinks = {
    about: doc.getElementById('footer-link-about'),
    contact: doc.getElementById('footer-link-contact'),
    blog: doc.getElementById('footer-link-blog'),
    tracking: doc.getElementById('footer-link-tracking'),
    returns: doc.getElementById('footer-link-returns'),
    faq: doc.getElementById('footer-link-faq'),
    terms: doc.getElementById('footer-link-terms'),
    privacy: doc.getElementById('footer-link-privacy'),
    cookies: doc.getElementById('footer-link-cookies')
  };
  Object.keys(footerLinks).forEach(key => {
    if (footerLinks[key]) footerLinks[key].setAttribute('href', footerCfg.links[key]);
  });
}

function applyBuilderToIframe(){
  const iframe = document.getElementById('livePreview');
  if (!iframe || !iframe.contentWindow) return;
  // Evita SecurityError: só acessa DOM se same-origin
  let sameOrigin = false;
  try { sameOrigin = new URL(iframe.src, location.href).origin === location.origin; } catch(e) { sameOrigin = false; }
  if (!sameOrigin) { postBuilderStateToIframe(); return; }
  let doc = iframe.contentDocument || iframe.contentWindow.document;
  try {
    const collectionIds = sanitizeCollectionIds(builderState.collections);
    if (iframe.contentWindow && typeof iframe.contentWindow.applyProductShowcaseFromBuilder === 'function') {
      try { iframe.contentWindow.applyProductShowcaseFromBuilder(builderState.productShowcase); } catch(_) {}
    }
    if (iframe.contentWindow && typeof iframe.contentWindow.applyProductReviewsFromBuilder === 'function') {
      try { iframe.contentWindow.applyProductReviewsFromBuilder(builderState.productReviews); } catch(_) {}
    }
    if (iframe.contentWindow && typeof iframe.contentWindow.applyCollectionsFromBuilder === 'function') {
      try { iframe.contentWindow.applyCollectionsFromBuilder(collectionIds); } catch(_) {}
    }
    // Reordenar seções principais
    const secMap = {
      hero: doc.querySelector('.hero'),
      search: doc.querySelector('.search-container'),
      categories: doc.querySelector('.categories'),
      collections: doc.getElementById('collections-sections'),
      products: doc.querySelector('.products-section')
    };
    const container = doc.querySelector('body .page-wrapper') || doc.body;
    const order = normalizeSectionOrder(builderState.sections);
    order.forEach(key => { const el = secMap[key]; if (el && el.parentNode) container.appendChild(el); });
    // Visibilidade
    if (secMap.hero) secMap.hero.style.display = builderState.visibility.hero? '' : 'none';
    if (secMap.search) secMap.search.style.display = builderState.visibility.search? '' : 'none';
    if (secMap.categories) secMap.categories.style.display = builderState.visibility.categories? '' : 'none';
    // Tema via CSS vars
    const root = doc.documentElement;
    root.style.setProperty('--primary-color', builderState.theme.primary);
    root.style.setProperty('--text-primary', builderState.theme.text);
    const supportCfg = sanitizeSupportConfig(builderState.support);
    root.style.setProperty('--support-accent', supportCfg.accent);
    root.style.setProperty('--support-header-from', supportCfg.headerFrom);
    root.style.setProperty('--support-header-to', supportCfg.headerTo);
    applyBuilderChromeToDocument(doc, builderState.header, builderState.footer, builderState.theme.header);
    // Banner
    const sliderImages = (builderState.banners || []).map(val => typeof val === 'string' ? val.trim() : '').filter(Boolean);
    const fallbackBanner = builderState.banner || '';
    if (iframe.contentWindow && typeof iframe.contentWindow.initHeroSlider === 'function') {
      try {
        iframe.contentWindow.initHeroSlider(sliderImages, fallbackBanner);
      } catch(e) { /* noop */ }
    } else if (secMap.hero) {
      if (sliderImages.length || fallbackBanner) {
        const bannerToUse = sliderImages[0] || fallbackBanner;
        secMap.hero.style.backgroundImage = `url('${bannerToUse}')`;
      } else {
        secMap.hero.style.removeProperty('background-image');
      }
    }

    // Redes sociais
    try {
      const s = builderState.socialLinks || {};
      const i = doc.querySelector('#social-instagram'); if (i && s.instagram) { i.href = s.instagram; i.target = '_blank'; i.rel = 'noopener'; }
      const f = doc.querySelector('#social-facebook'); if (f && s.facebook) { f.href = s.facebook; f.target = '_blank'; f.rel = 'noopener'; }
      const t = doc.querySelector('#social-twitter'); if (t && s.twitter) { t.href = s.twitter; t.target = '_blank'; t.rel = 'noopener'; }
    } catch(e) { /* noop */ }

    // Conteúdo (textos) — aplica overrides do builder
    try {
      const content = builderState.content || {};
      Object.keys(content).forEach(key => {
        const sanitized = clampContentValue(key, content[key]);
        if (sanitized !== content[key]) {
          builderState.content = Object.assign({}, builderState.content, { [key]: sanitized });
        }
        doc.querySelectorAll(`[data-editable="${key}"]`).forEach(el => {
          el.textContent = sanitized;
        });
      });
      applyEditableContentStyles(doc, builderState.contentStyles || {});
    } catch(e) { /* noop */ }

    // O editor visual sempre permite alterar textos diretamente.
    enableContentEditing(doc);
  } catch(e) { try { postBuilderStateToIframe({ force: true }); } catch(_){} }
}

// Envia o estado do builder para o iframe via postMessage (cross-origin safe)
function postBuilderStateToIframe(options = {}){
  const { force = false } = options;
  const iframe = document.getElementById('livePreview');
  if (!iframe || !iframe.contentWindow || !previewFrameHasLoaded) return;
  const allowSpecificOrigin = previewIsReady && previewFrameOrigin && previewFrameOrigin !== 'null';
  const targetOrigin = force || !allowSpecificOrigin ? '*' : previewFrameOrigin;
  const payload = buildBuilderPayload();
  try {
    iframe.contentWindow.postMessage({ type: 'builder-apply', state: payload }, targetOrigin);
  } catch (err) {
    console.warn('Não foi possível sincronizar o builder com a prévia:', err);
    if (targetOrigin !== '*') {
      try {
        iframe.contentWindow.postMessage({ type: 'builder-apply', state: payload }, '*');
        previewFrameOrigin = '*';
      } catch (err2) {
        console.warn('Falha ao reenviar estado do builder:', err2);
      }
    }
  }
}

// Habilita edição inline dentro do iframe para elementos anotados
function enableContentEditing(doc){
  try {
    doc?.body?.classList.add('builder-inline-editing');
    const editable = doc.querySelectorAll('[data-editable]');
    editable.forEach(el => {
      if (el.getAttribute('data-builder-editable-active') === '1') return;
      el.contentEditable = 'true';
      el.setAttribute('data-builder-editable-active','1');
      const key = el.getAttribute('data-editable');
      const handler = () => {
        const raw = el.textContent || '';
        const val = clampContentValue(key, raw);
        if (val !== raw) {
          el.textContent = val;
          const selection = doc.getSelection?.() || window.getSelection();
          if (selection) {
            selection.removeAllRanges();
            const range = doc.createRange ? doc.createRange() : document.createRange();
            range.selectNodeContents(el);
            range.collapse(false);
            selection.addRange(range);
          }
        }
        doc.querySelectorAll(`[data-editable="${key}"]`).forEach(peer => {
          if (peer !== el && peer.textContent !== val) peer.textContent = val;
        });
        builderState.content = Object.assign({}, builderState.content, { [key]: val });
        if (activeEditableContentKey === key) {
          setBuilderInspectorControl('builderPageText', val);
          activeEditableContentData = Object.assign({}, activeEditableContentData || {}, { text: val });
        }
        const statusEl = document.getElementById('builderStatus');
        if (statusEl) statusEl.innerText = 'Conteúdo alterado. O rascunho foi salvo localmente.';
        scheduleBuilderStateCommit();
      };
      const clickHandler = event => {
        event.stopPropagation();
        doc.querySelectorAll('[data-editable].builder-editable-selected').forEach(item => {
          if (item !== el) item.classList.remove('builder-editable-selected');
        });
        el.classList.add('builder-editable-selected');
        selectEditableContent(key, {
          text: el.textContent || '',
          style: readEditableContentPresentation(el)
        });
        if (el.closest('a,button')) {
          event.preventDefault();
          el.focus();
        }
      };
      el.__builderContentHandler = handler;
      el.__builderContentClickHandler = clickHandler;
      el.addEventListener('input', handler);
      el.addEventListener('blur', handler);
      el.addEventListener('click', clickHandler);
    });
  } catch(e) { /* noop */ }
}

function disableContentEditing(doc){
  try {
    doc?.body?.classList.remove('builder-inline-editing');
    const edited = doc.querySelectorAll('[data-editable][data-builder-editable-active="1"]');
    edited.forEach(el => {
      el.contentEditable = 'false';
      if (el.__builderContentHandler) {
        el.removeEventListener('input', el.__builderContentHandler);
        el.removeEventListener('blur', el.__builderContentHandler);
        delete el.__builderContentHandler;
      }
      if (el.__builderContentClickHandler) {
        el.removeEventListener('click', el.__builderContentClickHandler);
        delete el.__builderContentClickHandler;
      }
      el.classList.remove('builder-editable-selected');
      el.removeAttribute('data-builder-editable-active');
    });
  } catch(e) { /* noop */ }
}

function setPreviewEditMode(on){
  const iframe = document.getElementById('livePreview');
  let sameOrigin = false;
  try { sameOrigin = new URL(iframe.src, location.href).origin === location.origin; } catch(e) { sameOrigin = false; }
  if (!sameOrigin) {
    // Delegar para o iframe via postMessage (cross-origin)
    if (!previewFrameHasLoaded) return;
    const allowSpecificOrigin = previewIsReady && previewFrameOrigin && previewFrameOrigin !== 'null';
    const targetOrigin = allowSpecificOrigin ? previewFrameOrigin : '*';
    try {
      iframe.contentWindow?.postMessage({ type:'builder-edit-mode', on: !!on }, targetOrigin);
    } catch(err){
      if (targetOrigin !== '*') {
        try {
          iframe.contentWindow?.postMessage({ type:'builder-edit-mode', on: !!on }, '*');
          previewFrameOrigin = '*';
        } catch(_){ /* noop */ }
      }
    }
    return;
  }
  const doc = iframe?.contentDocument || iframe?.contentWindow?.document;
  try {
    if (on) enableContentEditing(doc); else disableContentEditing(doc);
  } catch(e) {
    const status = document.getElementById('builderStatus');
    if (status) status.innerText = 'Edição inline indisponível para prévia externa (origem diferente)';
  }
}

// Recebe alterações de conteúdo vindas do iframe (cross-origin)
window.addEventListener('message', (event) => {
  const iframe = document.getElementById('livePreview');
  if (iframe && event.source === iframe.contentWindow) {
    previewFrameHasLoaded = true;
    if (event.origin && event.origin !== 'null') {
      previewFrameOrigin = event.origin;
    }
  }
  try {
    const data = event.data || {};
    if (data.type === 'builder-category-selection' && data.category) {
      if (typeof window.__setCategoryIconSelection === 'function') {
        window.__setCategoryIconSelection(data.category);
      } else {
        pendingCategoryIconSelection = data.category;
      }
      return;
    }
    if (data.type === 'builder-element-selected' && data.element) {
      const el = data.element || {};
      activeEditableContentKey = '';
      activeEditableContentData = null;
      activePageElementId = el.id || '';
      activePageElementType = el.type || '';
      activePageElementData = Object.assign({}, el);
      const setControlValue = setBuilderInspectorControl;
      if (activePageElementType === 'text') {
        setControlValue('builderPageText', el.text);
        setControlValue('builderPageTextType', el.textType, 'text');
        setControlValue('builderPageTextSize', el.textSize, '18');
        setControlValue('builderPageTextAlign', el.textAlign, 'left');
        setControlValue('builderPageTextColor', el.textColor, '#111827');
        setControlValue('builderPageTextWeight', el.textWeight, '400');
        setControlValue('builderPageTextWidth', el.textWidth, '100%');
        setControlValue('builderPageTextLineHeight', el.textLineHeight, '1.4');
        setControlValue('builderPageTextLetterSpacing', el.textLetterSpacing, '0');
      } else if (activePageElementType === 'image') {
        setControlValue('builderPageImageUrl', el.imageUrl);
        setControlValue('builderPageImageWidth', el.imageWidth, '100%');
        setControlValue('builderPageImageRadius', el.imageRadius, '16');
        setControlValue('builderPageImageAspect', el.imageAspect, 'auto');
        setControlValue('builderPageImageFit', el.imageFit, 'cover');
        setControlValue('builderPageImageAlt', el.imageAlt);
        setControlValue('builderPageImageBorderWidth', el.imageBorderWidth, '0');
        setControlValue('builderPageImageBorderColor', el.imageBorderColor, '#d1d5db');
      } else if (activePageElementType === 'button') {
        setControlValue('builderPageButtonText', el.buttonText, 'Saiba mais');
        setControlValue('builderPageButtonUrl', el.buttonUrl, '#');
        setControlValue('builderPageButtonStyle', el.buttonStyle, 'primary');
        setControlValue('builderPageButtonAlign', el.buttonAlign, 'left');
        setControlValue('builderPageButtonRadius', el.buttonRadius, '12');
        setControlValue('builderPageButtonWidth', el.buttonWidth, 'auto');
        setControlValue('builderPageButtonFontSize', el.buttonFontSize, '16');
        setControlValue('builderPageButtonPadding', el.buttonPadding, '14');
      } else if (activePageElementType === 'divider') {
        setControlValue('builderPageDividerColor', el.dividerColor, '#d1d5db');
        setControlValue('builderPageDividerThickness', el.dividerThickness, '1');
        setControlValue('builderPageDividerWidth', el.dividerWidth, '100%');
        setControlValue('builderPageDividerStyle', el.dividerStyle, 'solid');
      } else if (activePageElementType === 'spacer') {
        setControlValue('builderPageSpacerHeight', el.spacerHeight, '48');
      }
      setControlValue('builderPageElementX', el.posX);
      setControlValue('builderPageElementY', el.posY);
      setControlValue('builderPageElementOpacity', el.opacity, '100');
      setControlValue('builderPageElementRotation', el.rotation, '0');
      setControlValue('builderPageElementMarginTop', el.marginTop, '0');
      setControlValue('builderPageElementMarginBottom', el.marginBottom, '0');
      syncBuilderPageControls();
      const pageStatus = document.getElementById('builderPageStatus');
      if (pageStatus) {
        pageStatus.textContent = 'Elemento selecionado no preview.';
        pageStatus.style.color = '';
      }
      return;
    }
    if (data.type === 'builder-editable-selected' && data.editable) {
      selectEditableContent(data.editable.key, data.editable);
      return;
    }
    if (data.type === 'builder-element-cleared') {
      activePageElementId = '';
      activePageElementType = '';
      activePageElementData = null;
      syncBuilderPageControls();
      return;
    }
    if (data.type === 'builder-page-html' && data.slug != null) {
      const slug = slugifyPage(data.slug);
      const page = pagesState.items.find(item => item.id === slug);
      if (page) {
        page.html = data.html || '';
        page.updatedAt = new Date().toISOString();
      }
      if (pendingPageHtmlRequest && pendingPageHtmlRequest.slug === slug) {
        pendingPageHtmlRequest.resolve(true);
      }
      return;
    }
    if (data.type === 'builder-ready') {
      previewIsReady = true;
      const previewFeatures = Array.isArray(data.features) ? data.features : [];
      previewSupportsEdit = previewFeatures.length ? previewFeatures.includes('content-edit') : true;
      previewSupportsPageElements = previewFeatures.includes('page-elements-v2') || Number(data.rendererVersion) >= 2;
      previewSupportsEditableStyles = previewFeatures.includes('editable-style-v1') || Number(data.rendererVersion) >= 3;
      const status = document.getElementById('builderStatus');
      const previewStatus = document.getElementById('builderPreviewStatus');
      if (status) {
        status.innerText = !previewSupportsPageElements
          ? 'Preview desatualizado. Recarregue após publicar loja.html, loja.js e sw.js.'
          : !previewSupportsEditableStyles
            ? 'Preview sem suporte ao inspetor de textos. Publique os arquivos atualizados da loja.'
            : `Preview conectado${previewSupportsEdit ? '' : ' (edição de texto desativada)'}`;
      }
      if (previewStatus) {
        previewStatus.textContent = !previewSupportsPageElements
          ? 'Renderizador desatualizado'
          : !previewSupportsEditableStyles
            ? 'Inspetor desatualizado'
            : (previewSupportsEdit ? 'Conectado e editável' : 'Conectado');
      }
      try { postBuilderStateToIframe({ force: true }); } catch(_){}
      try { setPreviewEditMode(true); } catch(_){}
      return;
    }
    if (data.type === 'builder-content-changed' && data.key) {
      const sanitized = clampContentValue(data.key, String(data.value || ''));
      builderState.content = Object.assign({}, builderState.content, { [data.key]: sanitized });
      if (activeEditableContentKey === data.key) {
        setBuilderInspectorControl('builderPageText', sanitized);
        activeEditableContentData = Object.assign({}, activeEditableContentData || {}, { text: sanitized });
      }
      const status = document.getElementById('builderStatus');
      if (status) status.innerText = 'Conteúdo alterado. O rascunho foi salvo localmente.';
      scheduleBuilderStateCommit();
    }
  } catch(e) { /* noop */ }
});

function renderSalesChart(salesData) {
    const canvas = document.getElementById('salesChart');
    if (!canvas || typeof Chart === 'undefined') return;

    const ctx = canvas.getContext('2d');

    // Destroi gráfico anterior
    if (salesChartInstance) {
        salesChartInstance.destroy();
        salesChartInstance = null;
    }

    // Configuração responsiva do gráfico
    const isMobile = window.innerWidth <= 768;

    salesChartInstance = new Chart(ctx, {
        type: 'line',
        data: {
            labels: salesData.labels || [],
            datasets: [{
                label: 'Vendas (R$)',
                data: salesData.data || [],
                backgroundColor: 'rgba(22, 163, 74, 0.08)',
                borderColor: '#16a34a',
                borderWidth: isMobile ? 2 : 2.5,
                tension: 0.36,
                fill: true,
                pointRadius: isMobile ? 2 : 3,
                pointHoverRadius: isMobile ? 5 : 6,
                pointBackgroundColor: '#16a34a',
                pointBorderColor: '#ffffff',
                pointBorderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                intersect: false,
                mode: 'index'
            },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: {
                        color: '#717970',
                        font: {
                            size: isMobile ? 11 : 12
                        },
                        callback: function(value) {
                            return formatCurrency(value);
                        }
                    },
                    grid: {
                        color: 'rgba(113, 121, 112, 0.12)',
                        drawBorder: false
                    }
                },
                x: {
                    ticks: {
                        color: '#717970',
                        font: {
                            size: isMobile ? 11 : 12
                        }
                    },
                    grid: {
                        display: false
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    backgroundColor: 'rgba(17, 22, 17, 0.96)',
                    titleColor: '#ffffff',
                    bodyColor: '#ffffff',
                    borderColor: 'rgba(255, 255, 255, 0.12)',
                    borderWidth: 1,
                    cornerRadius: 8,
                    padding: 12,
                    displayColors: false,
                    callbacks: {
                        label: function(context) {
                            return `Vendas: ${formatCurrency(context.parsed.y)}`;
                        }
                    }
                }
            },
            elements: {
                point: {
                    hoverBackgroundColor: '#15803d'
                }
            }
        }
    });
}

function renderPaymentsChart(payments) {
    const canvas = document.getElementById('paymentsChart');
    const legend = document.getElementById('paymentLegend');
    if (!canvas || !legend || typeof Chart === 'undefined') return;
    if (paymentsChartInstance) {
        paymentsChartInstance.destroy();
        paymentsChartInstance = null;
    }

    const normalized = Array.isArray(payments)
        ? payments.filter(item => Number(item?.total || 0) > 0).slice(0, 6)
        : [];
    const colors = ['#16a34a', '#4d7c5b', '#84a98c', '#a8b7a9', '#ccd5cc', '#687267'];
    const total = normalized.reduce((sum, item) => sum + Number(item.total || 0), 0);

    legend.innerHTML = '';
    if (!normalized.length) {
        legend.innerHTML = '<li class="empty-dashboard-state">Nenhum recebimento registrado na semana.</li>';
    } else {
        normalized.forEach((item, index) => {
            const percentage = total > 0 ? (Number(item.total || 0) / total) * 100 : 0;
            const li = document.createElement('li');
            li.innerHTML = `
                <i class="payment-legend-dot" style="background:${colors[index]}"></i>
                <span>${escapeHtml(formatPaymentMethod(item.method))} · ${percentage.toLocaleString('pt-BR', { maximumFractionDigits: 0 })}%</span>
                <strong>${formatCurrency(item.total)}</strong>
            `;
            legend.appendChild(li);
        });
    }

    const chartData = normalized.length ? normalized : [{ method: 'Sem vendas', total: 1 }];
    paymentsChartInstance = new Chart(canvas.getContext('2d'), {
        type: 'doughnut',
        data: {
            labels: chartData.map(item => formatPaymentMethod(item.method)),
            datasets: [{
                data: chartData.map(item => Number(item.total || 0)),
                backgroundColor: normalized.length ? colors.slice(0, chartData.length) : ['#e2e8f0'],
                borderWidth: 0,
                hoverOffset: 4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: '68%',
            plugins: {
                legend: { display: false },
                tooltip: {
                    enabled: normalized.length > 0,
                    callbacks: {
                        label: context => `${context.label}: ${formatCurrency(context.parsed)}`
                    }
                }
            }
        }
    });
}

function formatPaymentMethod(method) {
    const raw = String(method || 'Outro').trim();
    const key = raw.toUpperCase().replace(/[\s_-]+/g, '');
    const labels = {
        DINHEIRO: 'Dinheiro',
        CASH: 'Dinheiro',
        PIX: 'PIX',
        CREDITO: 'Cartão de crédito',
        CREDIT: 'Cartão de crédito',
        CARTAOCREDITO: 'Cartão de crédito',
        DEBITO: 'Cartão de débito',
        DEBIT: 'Cartão de débito',
        CARTAODEBITO: 'Cartão de débito',
        FIADO: 'Fiado',
        PAGBANK: 'PagBank',
        MERCADOPAGO: 'Mercado Pago'
    };
    return labels[key] || raw;
}

// =======================================================
//   FUNÇÕES HELPER E UTILIDADES
// =======================================================

function formatCurrency(n) {
    return Number(n || 0).toLocaleString('pt-BR', {
        style: 'currency',
        currency: 'BRL'
    });
}

function showErrorMessage(message) {
    // Cria toast de erro (opcional)
    console.error(message);
    const authMsgEl = document.getElementById('authMsg');
    if (authMsgEl) {
        authMsgEl.innerText = message;
        authMsgEl.style.color = '#ff6b6b';
        setTimeout(() => {
            authMsgEl.innerText = '';
            authMsgEl.style.color = '';
        }, 5000);
    }
}

// Debounce para otimizar eventos de resize
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// =======================================================
//   TOUCH GESTURES E INTERAÇÕES MOBILE
// =======================================================

let touchStartX = 0;
let touchEndX = 0;
let touchStartY = 0;
let touchEndY = 0;

function handleTouchStart(e) {
    touchStartX = e.changedTouches[0].screenX;
    touchStartY = e.changedTouches[0].screenY;
}

function handleTouchEnd(e) {
    touchEndX = e.changedTouches[0].screenX;
    touchEndY = e.changedTouches[0].screenY;
    handleSwipeGesture();
}

function handleSwipeGesture() {
    const swipeThreshold = 50;
    const swipeRestraint = 100;

    const diffX = touchStartX - touchEndX;
    const diffY = Math.abs(touchStartY - touchEndY);

    // Só processa se o movimento for mais horizontal que vertical
    if (diffY > swipeRestraint) return;

    // Swipe da esquerda para direita (abrir menu)
    if (diffX < -swipeThreshold && window.innerWidth <= 768 && !sidebar.classList.contains('open')) {
        openMobileMenu();
    }

    // Swipe da direita para esquerda (fechar menu)
    if (diffX > swipeThreshold && window.innerWidth <= 768 && sidebar.classList.contains('open')) {
        closeMobileMenu();
    }
}

// =======================================================
//   INICIALIZAÇÃO E EVENT LISTENERS
// =======================================================

document.addEventListener('DOMContentLoaded', () => {
    console.log('SmartPoint PDV iniciado');
    setupProfessionalShell();
    setupBuilderInspectorPane();

    // --- Event Listeners do Menu Mobile ---
    if (menuBtn) {
        menuBtn.addEventListener('click', toggleMobileMenu);
    }

    if (menuBackdrop) {
        menuBackdrop.addEventListener('click', closeMobileMenu);
    }

    // Touch gestures
    document.addEventListener('touchstart', handleTouchStart, { passive: true });
    document.addEventListener('touchend', handleTouchEnd, { passive: true });

    // Resize handler com debounce
    window.addEventListener('resize', debounce(handleResize, 250));

    // Previne zoom duplo toque no iOS
    document.addEventListener('touchstart', function(event) {
        if (event.touches.length > 1) {
            event.preventDefault();
        }
    }, { passive: false });

    // --- Lógica de Autenticação ---
    auth.onAuthStateChanged(user => {
        const userEmailSpan = document.getElementById('userEmail');
        if (user) {
            userEmailSpan.innerText = user.email;
            hide('authView');

            // Por padrão, mostra o dashboard ao logar
            document.querySelectorAll('.view').forEach(v =>
                v.id === 'dashboardView' ? show(v.id) : hide(v.id)
            );
            document.querySelectorAll('.nav-link').forEach(n =>
                n.dataset.view === 'dashboard' ? n.classList.add('active') : n.classList.remove('active')
            );

            // Mantém o contexto da navegação sincronizado após autenticar.
            const pageTitleEl = document.getElementById('pageTitle');
            const pageBreadcrumbEl = document.getElementById('pageBreadcrumb');
            if (pageTitleEl) pageTitleEl.innerText = 'Visão geral';
            if (pageBreadcrumbEl) pageBreadcrumbEl.innerText = 'Visão geral';

            loadSummary();
        } else {
            userEmailSpan.innerText = '—';
            hide('dashboardView');
            show('authView');
            document.querySelectorAll('.view').forEach(v =>
                v.id !== 'authView' && hide(v.id)
            );
            if (salesChartInstance) {
                salesChartInstance.destroy();
                salesChartInstance = null;
            }
            if (paymentsChartInstance) {
                paymentsChartInstance.destroy();
                paymentsChartInstance = null;
            }
        }
    });

    // --- Listeners de Formulários e Botões de Auth ---
    const authMsgEl = document.getElementById('authMsg');

    // Login
    const loginForm = document.getElementById('loginForm');
    if (loginForm) {
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            authMsgEl.innerText = 'Entrando...';
            try {
                const email = document.getElementById('email').value;
                const password = document.getElementById('password').value;
                await auth.signInWithEmailAndPassword(email, password);
                authMsgEl.innerText = '';
            } catch (err) {
                authMsgEl.innerText = 'Erro: ' + err.message;
                authMsgEl.style.color = '#ff6b6b';
            }
        });
    }

    // Register
    const registerForm = document.getElementById('registerForm');
    if (registerForm) {
        registerForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            authMsgEl.innerText = 'Criando conta...';
            try {
                const email = document.getElementById('regEmail').value;
                const password = document.getElementById('regPassword').value;
                await auth.createUserWithEmailAndPassword(email, password);
                authMsgEl.innerText = 'Conta criada com sucesso!';
                authMsgEl.style.color = '#2ec27e';
            } catch (err) {
                authMsgEl.innerText = 'Erro: ' + err.message;
                authMsgEl.style.color = '#ff6b6b';
            }
        });
    }

    // Reset password
    const resetForm = document.getElementById('resetForm');
    if (resetForm) {
        resetForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            authMsgEl.innerText = 'Enviando e-mail...';
            try {
                const email = document.getElementById('resetEmail').value;
                await auth.sendPasswordResetEmail(email);
                authMsgEl.innerText = 'E-mail de reset enviado!';
                authMsgEl.style.color = '#2ec27e';
            } catch (err) {
                authMsgEl.innerText = 'Erro: ' + err.message;
                authMsgEl.style.color = '#ff6b6b';
            }
        });
    }

    // Logout
    const logoutBtn = document.getElementById('logoutBtn');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', () => {
            auth.signOut();
            closeMobileMenu();
        });
    }

    // Navegação entre formulários de auth
    const showRegisterBtn = document.getElementById('showRegister');
    const cancelRegisterBtn = document.getElementById('cancelRegister');
    const showResetBtn = document.getElementById('showReset');
    const cancelResetBtn = document.getElementById('cancelReset');

    if (showRegisterBtn) {
        showRegisterBtn.onclick = () => {
            hide('loginForm');
            show('registerForm');
            authMsgEl.innerText = '';
        };
    }

    if (cancelRegisterBtn) {
        cancelRegisterBtn.onclick = () => {
            hide('registerForm');
            show('loginForm');
            authMsgEl.innerText = '';
        };
    }

    if (showResetBtn) {
        showResetBtn.onclick = () => {
            hide('loginForm');
            show('resetForm');
            authMsgEl.innerText = '';
        };
    }

    if (cancelResetBtn) {
        cancelResetBtn.onclick = () => {
            hide('resetForm');
            show('loginForm');
            authMsgEl.innerText = '';
        };
    }

    // --- Listeners dos Filtros da Análise de Produtos ---
    const topProductsSort = document.getElementById('topProductsSort');
    const topProductsDateFilter = document.getElementById('topProductsDateFilter');

    if (topProductsSort) {
        topProductsSort.addEventListener('change', loadTopProducts);
    }

    if (topProductsDateFilter) {
        topProductsDateFilter.addEventListener('change', loadTopProducts);
    }

    // --- Lógica de Navegação Principal (UNIFICADA) ---
    const navLinks = document.querySelectorAll('.nav-link');
    const pageTitleEl = document.getElementById('pageTitle');
    const views = document.querySelectorAll('.view');

    function handleNavClick(event) {
        event.preventDefault();
        const clickedLink = event.currentTarget;
        const viewName = clickedLink.dataset.view;

        if (!viewName) return;
        document.body.classList.toggle('builder-fullscreen', viewName === 'builder');

        // 1. Atualiza a aparência dos links
        navLinks.forEach(link => link.classList.remove('active'));
        clickedLink.classList.add('active');

        // 2. Atualiza o título da página
        if (pageTitleEl) {
            const title = clickedLink.querySelector('.nav-label')?.textContent?.trim() || clickedLink.innerText.trim();
            pageTitleEl.innerText = title;
            const breadcrumb = document.getElementById('pageBreadcrumb');
            if (breadcrumb) breadcrumb.innerText = title;
        }

        // 3. Mostra a view correta e esconde as outras
        views.forEach(view => {
            if (view.id === `${viewName}View`) {
                show(view.id);
                // Adiciona animação de entrada
                view.classList.add('fade-in');
            } else {
                hide(view.id);
            }
        });

        // 4. Carrega os dados específicos da view
        setTimeout(() => {
            if (viewName === 'produtos') {
                loadTopProducts();
            } else if (viewName === 'dashboard') {
                loadSummary();
            } else if (viewName === 'config') {
                loadConfigView();
            } else if (viewName === 'builder') {
                if (!builderInitialized) {
                    initBuilder();
                } else {
                    // Reaplica estado quando voltar para o builder
                    applyBuilderToIframe();
                    loadPagesData().then(refreshBuilderPageSelect);
                }
            } else if (viewName === 'pages') {
                loadPagesView();
            }
            // Adicionar outras views aqui conforme necessário
        }, 100);

        // 5. Fecha o menu mobile
        closeMobileMenu();
    }

    navLinks.forEach(link => {
        link.addEventListener('click', handleNavClick);

        // Adiciona efeito de ripple em mobile
        link.addEventListener('touchstart', function(e) {
            if (window.innerWidth <= 768) {
                this.style.transform = 'scale(0.95)';
                setTimeout(() => {
                    this.style.transform = '';
                }, 150);
            }
        });
    });

    document.getElementById('dashboardRefreshBtn')?.addEventListener('click', () => loadSummary(true));
    document.querySelectorAll('[data-dashboard-view]').forEach(button => {
        button.addEventListener('click', () => {
            const target = button.dataset.dashboardView;
            document.querySelector(`.nav-link[data-view="${target}"]`)?.click();
        });
    });

    const exitBuilderBtn = document.getElementById('exitBuilderBtn');
    if (exitBuilderBtn) {
        exitBuilderBtn.addEventListener('click', (event) => {
            event.preventDefault();
            const dashboardLink = document.querySelector('.nav-link[data-view="dashboard"]');
            if (dashboardLink) {
                dashboardLink.click();
            }
        });
    }
    const saveBuilderTopBtn = document.getElementById('saveBuilderTopBtn');
    if (saveBuilderTopBtn) {
        saveBuilderTopBtn.addEventListener('click', (event) => {
            event.preventDefault();
            document.getElementById('saveBuilderBtn')?.click();
        });
    }

    // --- Page Builder ---
    const newPageBtn = document.getElementById('newPageBtn');
    const savePageBtn = document.getElementById('savePageBtn');
    const deletePageBtn = document.getElementById('deletePageBtn');
    const pageTitleInput = document.getElementById('pageTitleInput');
    const pageSlugInput = document.getElementById('pageSlug');
    const pageFaviconInput = document.getElementById('pageFavicon');
    const pageHtmlInput = document.getElementById('pageHtml');

    if (newPageBtn) {
        newPageBtn.addEventListener('click', () => {
            pagesState.selectedId = null;
            pagesState.slugTouched = false;
            clearPageForm();
            renderPagesList();
            setPagesStatus('');
        });
    }

    if (pageTitleInput) {
        pageTitleInput.addEventListener('input', () => {
            if (!pagesState.slugTouched && pageSlugInput) {
                const nextSlug = slugifyPage(pageTitleInput.value);
                pageSlugInput.value = nextSlug;
                updatePagePreviewLink(nextSlug);
            }
        });
    }

    if (pageSlugInput) {
        pageSlugInput.addEventListener('input', () => {
            pagesState.slugTouched = true;
            const normalized = slugifyPage(pageSlugInput.value);
            if (normalized !== pageSlugInput.value) {
                pageSlugInput.value = normalized;
            }
            updatePagePreviewLink(normalized);
        });
    }

    if (savePageBtn) {
        savePageBtn.addEventListener('click', async () => {
    const title = pageTitleInput?.value.trim() || '';
            const rawSlug = pageSlugInput?.value.trim() || slugifyPage(title);
            const html = pageHtmlInput?.value || '';
            const favicon = pageFaviconInput?.value.trim() || '';

            if (!title) {
                setPagesStatus('Informe um título para a página.', '#ff6b6b');
                return;
            }

            let slug = slugifyPage(rawSlug);
            if (!slug) {
                setPagesStatus('URL inválida. Ajuste o slug.', '#ff6b6b');
                return;
            }

            slug = ensureUniquePageSlug(slug, pagesState.items, pagesState.selectedId || '');
            if (pageSlugInput) pageSlugInput.value = slug;

            const pagePayload = {
                id: slug,
                slug,
                title,
                favicon,
                html,
                updatedAt: new Date().toISOString()
            };

            const existingIndex = pagesState.items.findIndex(item => item.id === pagesState.selectedId || item.id === slug);
            if (existingIndex >= 0) {
                pagesState.items[existingIndex] = Object.assign({}, pagesState.items[existingIndex], pagePayload);
            } else {
                pagesState.items.unshift(pagePayload);
            }

            pagesState.selectedId = slug;
            pagesState.slugTouched = true;

            savePageBtn.disabled = true;
            setPagesStatus('Salvando...');
            try {
                await savePagesSettings();
                renderPagesList();
                updatePagePreviewLink(slug);
                setPagesStatus('Página salva com sucesso!', '#2ec27e');
            } catch (error) {
                console.error('Erro ao salvar página:', error);
                setPagesStatus(`Erro ao salvar: ${error.message}`, '#ff6b6b');
            } finally {
                savePageBtn.disabled = false;
                setTimeout(() => setPagesStatus(''), 4000);
            }
        });
    }

    if (deletePageBtn) {
        deletePageBtn.addEventListener('click', async () => {
            if (!pagesState.selectedId) {
                setPagesStatus('Selecione uma página para excluir.', '#ff6b6b');
                return;
            }
            const ok = confirm('Excluir esta página? Esta ação não pode ser desfeita.');
            if (!ok) return;

            const targetId = pagesState.selectedId;
            pagesState.items = pagesState.items.filter(item => item.id !== targetId);
            pagesState.selectedId = pagesState.items[0]?.id || null;
            pagesState.slugTouched = false;

            deletePageBtn.disabled = true;
            setPagesStatus('Excluindo...');
            try {
                await savePagesSettings();
                renderPagesList();
                if (pagesState.selectedId) {
                    const nextPage = pagesState.items.find(item => item.id === pagesState.selectedId);
                    fillPageForm(nextPage || {});
                } else {
                    clearPageForm();
                }
                setPagesStatus('Página excluída.', '#2ec27e');
            } catch (error) {
                console.error('Erro ao excluir página:', error);
                setPagesStatus(`Erro ao excluir: ${error.message}`, '#ff6b6b');
            } finally {
                deletePageBtn.disabled = false;
                setTimeout(() => setPagesStatus(''), 4000);
            }
        });
    }

    const saveCssBtn = document.getElementById('saveCssBtn');
    if (saveCssBtn) {
        saveCssBtn.addEventListener('click', async () => {
            const editor = document.getElementById('customCssEditor');
            const statusEl = document.getElementById('cssSaveStatus');
            const customCss = editor.value.trim();

            saveCssBtn.disabled = true;
            statusEl.innerText = 'Salvando...';

            try {
                // 1. Busca as configurações atuais para não sobrescrever outros campos
                const currentSettings = await apiRequest('GET', 'catalog-settings') || {};

                // 2. Cria o novo objeto de configurações, incluindo o CSS customizado
                const updatedSettings = {
                    ...currentSettings,
                    customCss: customCss
                };

                // 3. Envia os dados atualizados para o backend
                await apiRequest('POST', 'catalog-settings', { body: updatedSettings });

                statusEl.innerText = 'CSS salvo com sucesso!';
                statusEl.style.color = '#2ec27e'; // success color

            } catch (error) {
                console.error('Erro ao salvar CSS:', error);
                statusEl.innerText = `Erro ao salvar: ${error.message}`;
                statusEl.style.color = '#ff6b6b'; // danger color
                showErrorMessage('Falha ao salvar o CSS customizado.');
            } finally {
                saveCssBtn.disabled = false;
                setTimeout(() => {
                    statusEl.innerText = '';
                    statusEl.style.color = '';
                }, 4000);
            }
        });
    }

    // --- Inicialização de animações ---
    setTimeout(() => {
        document.body.classList.add('fade-in');
    }, 100);

    // Recarrega gráfico quando a tela é redimensionada
    window.addEventListener('resize', debounce(() => {
        if (salesChartInstance && auth.currentUser) {
            const currentView = document.querySelector('.view:not(.hidden)');
            if (currentView && currentView.id === 'dashboardView') {
                renderSalesChart(salesChartInstance.data);
            }
        }
    }, 300));
});

// Se a view do builder já estiver visível (deep-link), inicializa
document.addEventListener('DOMContentLoaded', () => {
  const builderView = document.getElementById('builderView');
  if (builderView && !builderView.classList.contains('hidden') && !builderInitialized) {
    initBuilder();
  }
});
