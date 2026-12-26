(function(){
        try {
          if (window.firebase && !firebase.apps.length) {
            firebase.initializeApp({
              apiKey: window.PDV_CONFIG.firebase.apiKey,
              authDomain: window.PDV_CONFIG.firebase.authDomain,
              projectId: window.PDV_CONFIG.firebase.projectId
            });
          }
        } catch(e) {}
      })();

document.getElementById('close-confirmation')?.addEventListener('click', ()=>{
        document.getElementById('confirmation-modal')?.classList.remove('active');
      });
      document.getElementById('new-order-btn')?.addEventListener('click', ()=>{
        document.getElementById('confirmation-modal')?.classList.remove('active');
      });
      document.querySelector('.account-btn')?.addEventListener('click', ()=>{
        document.getElementById('auth-modal')?.classList.add('active');
      });
      document.getElementById('close-auth-modal')?.addEventListener('click', ()=>{
        document.getElementById('auth-modal')?.classList.remove('active');
      });

// Sample Data
        const products = [
            {
                id: 1,
                name: 'Produto Premium 1',
                description: 'Descrição detalhada do produto com características especiais',
                price: 99.90,
                image: 'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=500',
                category: 'electronics'
            },
            {
                id: 2,
                name: 'Produto Exclusivo 2',
                description: 'Item de alta qualidade com acabamento premium',
                price: 149.90,
                image: 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=500',
                category: 'fashion'
            },
            {
                id: 3,
                name: 'Produto Especial 3',
                description: 'Produto com design moderno e funcionalidade superior',
                price: 79.90,
                image: 'https://images.unsplash.com/photo-1572635196237-14b3f281503f?w=500',
                category: 'home'
            },
            {
                id: 4,
                name: 'Produto Destaque 4',
                description: 'Qualidade excepcional com garantia estendida',
                price: 199.90,
                image: 'https://images.unsplash.com/photo-1560343090-f0409e92791a?w=500',
                category: 'electronics'
            },
            {
                id: 5,
                name: 'Produto Premium 5',
                description: 'Design elegante e durabilidade garantida',
                price: 129.90,
                image: 'https://images.unsplash.com/photo-1485955900006-10f4d324d411?w=500',
                category: 'fashion'
            },
            {
                id: 6,
                name: 'Produto Exclusivo 6',
                description: 'Tecnologia de ponta e conforto superior',
                price: 249.90,
                image: 'https://images.unsplash.com/photo-1526170375885-4d8ecf77b99f?w=500',
                category: 'electronics'
            }
        ];

        const categories = [
            { id: 'all', name: 'Todos', icon: '✨' },
            { id: 'electronics', name: 'Eletrônicos', icon: '⚡' },
            { id: 'fashion', name: 'Moda', icon: '👗' },
            { id: 'home', name: 'Casa', icon: '🏠' }
        ];

        let cart = [];
        let currentCategory = 'all';

        function slugifySimple(value){
            return String(value||'')
                .normalize('NFD').replace(/[\u0300-\u036f]/g,'')
                .toLowerCase()
                .replace(/[^a-z0-9]+/g,'-')
                .replace(/^-+|-+$/g,'');
        }

        function getSimpleCategoryBySlug(slug){
            const safe = slugifySimple(slug);
            if (!safe) return null;
            return categories.find(cat=>{
                const nameSlug = slugifySimple(cat.name || '');
                const idSlug = slugifySimple(cat.id || '');
                return safe === nameSlug || safe === idSlug;
            }) || null;
        }

        function applySimpleRoute(){
            if (window.__lojaRoutingReady) return;
            const path = window.location.pathname || '/';
            const parts = path.split('/').filter(Boolean);
            const first = parts[0] || '';
            let matched = null;
            if (parts.length === 1 && first && first !== 'produtos' && !first.includes('.')){
                matched = getSimpleCategoryBySlug(decodeURIComponent(first));
            }
            const showIndex = parts.length === 1 && (first === 'produtos' || !!matched);
            document.body.classList.toggle('products-index-mode', showIndex);
            currentCategory = matched ? matched.id : 'all';
            renderCategories();
            renderProducts();
        }

        function navigateToSimpleCategory(categoryId){
            if (window.__lojaRoutingReady){
                currentCategory = categoryId;
                renderCategories();
                renderProducts();
                return;
            }
            const cat = categories.find(c=>c.id===categoryId);
            if (categoryId === 'all'){
                try { history.pushState({ view: 'products' }, '', '/produtos'); }
                catch(e){ window.location.href = '/produtos'; return; }
            } else {
                const slug = slugifySimple(cat?.name || cat?.id || categoryId);
                if (!slug){
                    currentCategory = categoryId;
                    renderCategories();
                    renderProducts();
                    return;
                }
                try { history.pushState({ view: 'category', categoryId }, '', `/${encodeURIComponent(slug)}`); }
                catch(e){ window.location.href = `/${encodeURIComponent(slug)}`; return; }
            }
            applySimpleRoute();
        }

        // Initialize
        function init() {
            applySimpleRoute();
            window.addEventListener('popstate', applySimpleRoute);
        }

        function renderCategories() {
            const container = document.getElementById('categories');
            container.innerHTML = categories.map(cat => `
                <div class="category-chip ${cat.id === currentCategory ? 'active' : ''}"
                     onclick="selectCategory('${cat.id}')">
                    <div class="category-icon is-placeholder" aria-hidden="true">
                        <svg class="category-icon-placeholder" viewBox="0 0 24 24" fill="none">
                            <path d="M4.75 6.75A2 2 0 0 1 6.75 4.75h10.5a2 2 0 0 1 2 2v10.5a2 2 0 0 1-2 2H6.75a2 2 0 0 1-2-2V6.75Z" stroke="currentColor" stroke-width="1.5"/>
                            <path d="m6.5 16.75 3.2-3.4a1 1 0 0 1 1.45-.02l1.45 1.46 1.42-1.43a1 1 0 0 1 1.42 0l2.06 2.08M15.75 9.25h.01" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                        </svg>
                    </div>
                    <span>${cat.name}</span>
                </div>
            `).join('');
        }

        function selectCategory(categoryId) {
            navigateToSimpleCategory(categoryId);
        }

        function renderProducts() {
            const filtered = currentCategory === 'all'
                ? products
                : products.filter(p => p.category === currentCategory);

            const searchTerm = document.getElementById('search-input').value.toLowerCase();
            const searchFiltered = searchTerm
                ? filtered.filter(p =>
                    p.name.toLowerCase().includes(searchTerm) ||
                    p.description.toLowerCase().includes(searchTerm)
                  )
                : filtered;

            const container = document.getElementById('products-grid');
            container.innerHTML = searchFiltered.map(product => `
                <div class="product-card" onclick="openProductModal(${product.id})">
                    <img src="${product.image}" alt="${product.name}" class="product-image">
                    <div class="product-info">
                        <h3 class="product-name">${product.name}</h3>
                        <p class="product-description">${product.description}</p>
                        <div class="product-footer">
                            <span class="product-price">R$ ${product.price.toFixed(2).replace('.', ',')}</span>
                            <button class="add-to-cart-quick" onclick="event.stopPropagation(); addToCart(${product.id})">
                                Adicionar
                            </button>
                        </div>
                    </div>
                </div>
            `).join('');
        }

        function filterProducts() {
            renderProducts();
        }

        function openProductModal(productId) {
            const product = products.find(p => p.id === productId);
            if (!product) return;

            const modal = document.getElementById('product-modal');
            const detail = document.getElementById('product-detail');

            detail.innerHTML = `
                <div class="product-detail-simple">
                    <div class="product-detail-simple-media">
                        <img src="${product.image}" alt="${product.name}" class="product-detail-image">
                    </div>
                    <div class="product-detail-info">
                        <h2>${product.name}</h2>
                        <div class="product-detail-price">R$ ${product.price.toFixed(2).replace('.', ',')}</div>
                        <p class="product-detail-description">${product.description}</p>

                        <div class="size-selector">
                            <div class="section-label">Tamanho</div>
                            <div class="size-options">
                                <div class="size-option">
                                    <input type="radio" name="size" id="size-p" value="P" checked>
                                    <label for="size-p">
                                        <div style="font-weight: 600;">P</div>
                                        <div style="font-size: 12px; color: var(--text-secondary);">Pequeno</div>
                                    </label>
                                </div>
                                <div class="size-option">
                                    <input type="radio" name="size" id="size-m" value="M">
                                    <label for="size-m">
                                        <div style="font-weight: 600;">M</div>
                                        <div style="font-size: 12px; color: var(--text-secondary);">Médio</div>
                                    </label>
                                </div>
                                <div class="size-option">
                                    <input type="radio" name="size" id="size-g" value="G">
                                    <label for="size-g">
                                        <div style="font-weight: 600;">G</div>
                                        <div style="font-size: 12px; color: var(--text-secondary);">Grande</div>
                                    </label>
                                </div>
                            </div>
                        </div>

                        <div class="addons-section">
                            <div class="section-label">Adicionais</div>
                            <div class="addon-item">
                                <div class="addon-info">
                                    <span class="addon-name">Embalagem Premium</span>
                                    <span class="addon-price">+ R$ 5,00</span>
                                </div>
                                <div class="addon-controls">
                                    <button class="addon-btn" onclick="updateAddon('premium', -1)">-</button>
                                    <span class="addon-quantity" id="addon-premium">0</span>
                                    <button class="addon-btn" onclick="updateAddon('premium', 1)">+</button>
                                </div>
                            </div>
                            <div class="addon-item">
                                <div class="addon-info">
                                    <span class="addon-name">Garantia Estendida</span>
                                    <span class="addon-price">+ R$ 15,00</span>
                                </div>
                                <div class="addon-controls">
                                    <button class="addon-btn" onclick="updateAddon('warranty', -1)">-</button>
                                    <span class="addon-quantity" id="addon-warranty">0</span>
                                    <button class="addon-btn" onclick="updateAddon('warranty', 1)">+</button>
                                </div>
                            </div>
                        </div>

                        <div class="quantity-selector">
                            <button class="quantity-btn" onclick="updateQuantity(-1)">-</button>
                            <span class="quantity-display" id="modal-quantity">1</span>
                            <button class="quantity-btn" onclick="updateQuantity(1)">+</button>
                        </div>

                        <button class="add-to-cart-btn" onclick="addToCartFromModal(${product.id})">
                            Adicionar ao Carrinho
                        </button>
                    </div>
                </div>
            `;

            modal.classList.add('active');
            document.getElementById('overlay').classList.add('active');
        }

        function closeProductModal() {
            document.getElementById('product-modal').classList.remove('active');
            document.getElementById('overlay').classList.remove('active');
        }

        let modalQuantity = 1;
        let addons = { premium: 0, warranty: 0 };

        function updateQuantity(change) {
            modalQuantity = Math.max(1, modalQuantity + change);
            document.getElementById('modal-quantity').textContent = modalQuantity;
        }

        function updateAddon(type, change) {
            addons[type] = Math.max(0, addons[type] + change);
            document.getElementById(`addon-${type}`).textContent = addons[type];
        }

        function addToCart(productId) {
            const product = products.find(p => p.id === productId);
            if (!product) return;

            cart.push({
                ...product,
                quantity: 1,
                cartId: Date.now()
            });

            updateCart();
            showToast(`${product.name} adicionado ao carrinho!`);
        }

        function addToCartFromModal(productId) {
            const product = products.find(p => p.id === productId);
            if (!product) return;

            const selectedSize = document.querySelector('input[name="size"]:checked').value;

            cart.push({
                ...product,
                quantity: modalQuantity,
                size: selectedSize,
                addons: { ...addons },
                cartId: Date.now()
            });

            updateCart();
            closeProductModal();
            showToast(`${product.name} adicionado ao carrinho!`);

            // Reset
            modalQuantity = 1;
            addons = { premium: 0, warranty: 0 };
        }

        function updateCart() {
            const count = cart.reduce((sum, item) => sum + item.quantity, 0);
            document.getElementById('cart-count').textContent = count;

            const total = cart.reduce((sum, item) => {
                let itemTotal = item.price * item.quantity;
                if (item.addons) {
                    if (item.addons.premium) itemTotal += 5 * item.addons.premium;
                    if (item.addons.warranty) itemTotal += 15 * item.addons.warranty;
                }
                return sum + itemTotal;
            }, 0);

            document.getElementById('cart-total').textContent = `R$ ${total.toFixed(2).replace('.', ',')}`;

            const container = document.getElementById('cart-items');
            if (cart.length === 0) {
                container.innerHTML = `
                    <p style="text-align: center; color: var(--text-secondary); padding: 40px 0;">
                        Seu carrinho está vazio
                    </p>
                `;
                return;
            }

            container.innerHTML = cart.map(item => {
                let itemPrice = item.price * item.quantity;
                if (item.addons) {
                    if (item.addons.premium) itemPrice += 5 * item.addons.premium;
                    if (item.addons.warranty) itemPrice += 15 * item.addons.warranty;
                }

                return `
                    <div class="cart-item">
                        <img src="${item.image}" alt="${item.name}" class="cart-item-image">
                        <div class="cart-item-info">
                            <div class="cart-item-name">${item.name}</div>
                            ${item.size ? `<div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 4px;">Tamanho: ${item.size}</div>` : ''}
                            ${item.addons && (item.addons.premium > 0 || item.addons.warranty > 0) ? `
                                <div style="font-size: 12px; color: var(--text-secondary);">
                                    ${item.addons.premium > 0 ? `Embalagem Premium (${item.addons.premium})<br>` : ''}
                                    ${item.addons.warranty > 0 ? `Garantia Estendida (${item.addons.warranty})` : ''}
                                </div>
                            ` : ''}
                            <div class="cart-item-price">
                                ${item.quantity}x R$ ${item.price.toFixed(2).replace('.', ',')}
                            </div>
                            <div style="font-weight: 600; margin-top: 8px;">
                                R$ ${itemPrice.toFixed(2).replace('.', ',')}
                            </div>
                            <button onclick="removeFromCart(${item.cartId})"
                                    style="margin-top: 8px; background: none; border: none; color: var(--error-color); cursor: pointer; font-size: 13px; text-decoration: underline;">
                                Remover
                            </button>
                        </div>
                    </div>
                `;
            }).join('');
        }

        function removeFromCart(cartId) {
            cart = cart.filter(item => item.cartId !== cartId);
            updateCart();
            showToast('Item removido do carrinho');
        }

        function toggleCart() {
            const sidebar = document.getElementById('cart-sidebar');
            const overlay = document.getElementById('overlay');

            if (sidebar.classList.contains('active')) {
                sidebar.classList.remove('active');
                overlay.classList.remove('active');
            } else {
                sidebar.classList.add('active');
                overlay.classList.add('active');
            }
        }

        function closeAll() {
            document.getElementById('cart-sidebar').classList.remove('active');
            document.getElementById('product-modal').classList.remove('active');
            document.getElementById('overlay').classList.remove('active');
        }

        function checkout() {
            if (cart.length === 0) {
                showToast('Seu carrinho está vazio!');
                return;
            }

            showToast('Redirecionando para checkout...');
            setTimeout(() => {
                alert('Funcionalidade de checkout será implementada aqui!\n\nTotal: ' + document.getElementById('cart-total').textContent);
            }, 500);
        }

        function showToast(message) {
            const toast = document.getElementById('toast');
            toast.textContent = message;
            toast.classList.add('active');
            setTimeout(() => {
                toast.classList.remove('active');
            }, 3000);
        }

    // ===== Start =====
    init();

(function(){
        // Guard against double-init
        if (window.__lojaCardapioIntegrated) return; window.__lojaCardapioIntegrated = true;
        // Firebase
        try {
            if (!window.firebase || !firebase.apps?.length) {
                // If libs haven't loaded yet, delay init
                window.addEventListener('load', () => setTimeout(initCatalogue, 0));
            } else {
                initCatalogue();
            }
        } catch(e){ initCatalogue(); }

        const HERO_SLIDER_OVERLAY = '';
        let heroSliderInterval = null;
        const DEFAULT_INSTALLMENT_CONFIG = { enabled: true, max: 12, allInterestFree: true, interestFree: 12, interestRate: 0 };

        function sanitizeInstallmentConfig(raw = {}){
            const cfg = Object.assign({}, DEFAULT_INSTALLMENT_CONFIG, raw || {});
            cfg.enabled = !!cfg.enabled;
            cfg.max = Math.max(1, parseInt(cfg.max, 10) || DEFAULT_INSTALLMENT_CONFIG.max);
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

        function resetHeroSliderInterval(){
            if (heroSliderInterval){
                clearInterval(heroSliderInterval);
                heroSliderInterval = null;
            }
        }

        function resolveHeroSliderElement(){
            let slider = document.getElementById('hero-slider');
            if (!slider){
                const hero = document.querySelector('.hero');
                if (!hero) return null;
                slider = document.createElement('div');
                slider.id = 'hero-slider';
                slider.className = 'hero-slider';
                hero.prepend(slider);
            }
            return slider;
        }

        function initHeroSlider(images = [], fallback = ''){
            const hero = document.querySelector('.hero');
            const slider = resolveHeroSliderElement();
            if (!hero || !slider) return;
            const sanitized = [];
            (Array.isArray(images) ? images : []).forEach(url => {
                const trimmed = typeof url === 'string' ? url.trim() : '';
                if (trimmed && !sanitized.includes(trimmed)) sanitized.push(trimmed);
            });
            if (!sanitized.length && typeof fallback === 'string' && fallback.trim()) {
                sanitized.push(fallback.trim());
            }
            if (!sanitized.length) {
                slider.innerHTML = '';
                slider.style.display = 'none';
                hero.classList.remove('has-slider');
                resetHeroSliderInterval();
                hero.style.removeProperty('backgroundImage');
                hero.style.removeProperty('background');
                return;
            }

            slider.innerHTML = '';
            slider.style.display = 'block';
            hero.classList.add('has-slider');
            hero.style.removeProperty('backgroundImage');
            hero.style.removeProperty('background');

            sanitized.forEach((url, index) => {
                const slide = document.createElement('div');
                slide.className = 'hero-slide';
                const overlayPrefix = HERO_SLIDER_OVERLAY ? `${HERO_SLIDER_OVERLAY}, ` : '';
                slide.style.backgroundImage = `${overlayPrefix}url('${url}')`;
                if (index === 0) slide.classList.add('active');
                slider.appendChild(slide);
            });

            const slides = Array.from(slider.querySelectorAll('.hero-slide'));
            resetHeroSliderInterval();
            if (slides.length <= 1) return;

            let current = 0;
            heroSliderInterval = setInterval(() => {
                slides[current]?.classList.remove('active');
                current = (current + 1) % slides.length;
                slides[current]?.classList.add('active');
            }, 6000);
        }

        window.initHeroSlider = initHeroSlider;

        function initCatalogue(){
            try {
                const db = firebase.firestore();
                const auth = firebase.auth();
                const state = { ownerId:'', settings:{}, products:[], collections:[], sizeGroups:[], cart:[] };
                const BEST_SELLERS_COLLECTION_ID = '__best_sellers__';
                const BEST_SELLERS_COLLECTION = Object.freeze({
                    id: BEST_SELLERS_COLLECTION_ID,
                    title: 'Produtos mais vendidos',
                    subtitle: 'Os produtos que estão em destaque na loja.',
                    productIds: [],
                    dynamic: true
                });
                const PRODUCT_SHOWCASE_LAYOUTS = Object.freeze(['mosaic', 'grid', 'carousel', 'list']);
                const DEFAULT_PRODUCT_SHOWCASE = Object.freeze({ visible: true, layout: 'mosaic', limit: 6 });
                const DEFAULT_PRODUCT_REVIEWS = Object.freeze({ enabled: false, allowComments: true, visibleCount: 10 });
                function sanitizeProductShowcaseConfig(raw = {}){
                    const source = raw && typeof raw === 'object' ? raw : {};
                    const layout = PRODUCT_SHOWCASE_LAYOUTS.includes(source.layout)
                        ? source.layout
                        : DEFAULT_PRODUCT_SHOWCASE.layout;
                    const parsedLimit = Number.parseInt(source.limit, 10);
                    return {
                        visible: source.visible !== false,
                        layout,
                        limit: [3, 4, 6, 8].includes(parsedLimit) ? parsedLimit : DEFAULT_PRODUCT_SHOWCASE.limit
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
                let stickyCTAObserver = null;
                let catalogFilterMode = 'all';
                let catalogPriceMin = null;
                let catalogPriceMax = null;
                let predictiveSearchActiveIndex = -1;
                // expõe para integração com o Builder via postMessage
                window.__catalogState = state;

                // Expose helpers
                function formatBRL(v){ return `R$ ${Number(v||0).toFixed(2).replace('.', ',')}`; }
                function showToast(msg){ const t=document.getElementById('toast'); if(!t) return; t.textContent=msg; t.classList.add('active'); setTimeout(()=>t.classList.remove('active'),3000); }
                function getInstallmentConfig(){
                    const builderCfg = ((state.settings || {}).builder || {}).installments;
                    return sanitizeInstallmentConfig(builderCfg || DEFAULT_INSTALLMENT_CONFIG);
                }
                function calculateInstallmentValue(amount, installments, monthlyRatePercent){
                    const total = Math.max(0, Number(amount) || 0);
                    const n = Math.max(1, parseInt(installments, 10) || 1);
                    const rate = Math.max(0, parseFloat(monthlyRatePercent) || 0) / 100;
                    if (!rate) return total / n;
                    const factor = Math.pow(1 + rate, n);
                    if (!isFinite(factor) || factor === 1) return total / n;
                    return total * (rate * factor) / (factor - 1);
                }
                function formatInstallmentText(amount){
                    const cfg = getInstallmentConfig();
                    const price = Math.max(0, Number(amount) || 0);
                    if (!cfg.enabled || price <= 0 || cfg.max <= 1) return '';
                    if (cfg.allInterestFree || cfg.interestRate === 0) {
                        return `ou ${cfg.max}x de ${formatBRL(price / cfg.max)} sem juros`;
                    }
                    const parts = [];
                    if (cfg.interestFree > 0) {
                        parts.push(`até ${cfg.interestFree}x de ${formatBRL(price / cfg.interestFree)} sem juros`);
                    }
                    if (cfg.max > cfg.interestFree) {
                        const per = calculateInstallmentValue(price, cfg.max, cfg.interestRate);
                        const rateLabel = cfg.interestRate % 1 === 0
                            ? cfg.interestRate.toFixed(0)
                            : cfg.interestRate.toFixed(2);
                        parts.push(`${cfg.max}x de ${formatBRL(per)} com juros de ${rateLabel.replace('.', ',')}% a.m.`);
                    }
                    return parts.join(' • ');
                }

                const heroTitle = document.getElementById('hero-title');
                const heroSubtitle = document.getElementById('hero-subtitle');
                const statusBadge = document.getElementById('status-badge');
                const productsGrid = document.getElementById('products-grid');
                const categoriesContainer = document.getElementById('categories');
                let customPageSection = document.getElementById('custom-page');
                let customPageContent = document.getElementById('custom-page-content');
                let customPageEmpty = document.getElementById('custom-page-empty');
                let selectedEditableContent = null;
                let pageFavicon = document.getElementById('page-favicon');
                const defaultDocTitle = document.title;
                if (!pageFavicon) {
                    pageFavicon = document.createElement('link');
                    pageFavicon.id = 'page-favicon';
                    pageFavicon.rel = 'icon';
                    document.head?.appendChild(pageFavicon);
                }
                const isBuilderPreview = (() => {
                    try {
                        return new URLSearchParams(window.location.search).has('_builder_ts');
                    } catch (_) {
                        return false;
                    }
                })();
                if (isBuilderPreview) {
                    document.body.classList.add('custom-page-builder');
                }
                if (!customPageSection) {
                    const wrapper = document.querySelector('.page-wrapper') || document.body;
                    customPageSection = document.createElement('section');
                    customPageSection.id = 'custom-page';
                    customPageSection.className = 'custom-page';
                    customPageSection.hidden = true;
                    customPageSection.innerHTML = `
                        <div class="custom-page-card">
                            <div id="custom-page-content"></div>
                            <div id="custom-page-empty" class="custom-page-empty">Página em construção.</div>
                        </div>
                    `;
                    wrapper.insertBefore(customPageSection, wrapper.firstChild);
                    customPageContent = customPageSection.querySelector('#custom-page-content');
                    customPageEmpty = customPageSection.querySelector('#custom-page-empty');
                }
                const defaultFaviconHref = pageFavicon?.getAttribute('href') || '';
                let storeTitle = defaultDocTitle;
                let currentCustomPageSlug = '';

                // Load catalogue
                (async () => {
                    try {
                        productsGrid.innerHTML = Array(6).fill(0).map(()=>`
                            <div class='product-card'>
                                <div class='product-image' style='background:#f3f4f6'></div>
                                <div class='product-info'>
                                    <div class='product-name' style='height:16px;background:#eee;border-radius:6px;margin:6px 0'></div>
                                    <div class='product-pricing'>
                                        <div class='product-price' style='height:14px;background:#f1f1f1;border-radius:6px;width:60%;'></div>
                                        <div class='product-installment' style='height:12px;background:#f7f7f7;border-radius:6px;width:70%;'></div>
                                    </div>
                                    <div class='product-footer'>
                                        <div class='product-price' style='height:10px;background:#f0f0f0;border-radius:6px;width:40%;'></div>
                                        <div style='height:32px;background:#e7e9ff;border-radius:12px;width:50%;'></div>
                                    </div>
                                </div>
                            </div>`).join('');
                        const sub = window.PDV_CONFIG.catalog || window.location.hostname.split('.')[0];
                        const r = await fetch(`${window.PDV_CONFIG.apiBase}/public/catalog/${sub}`);
                        if (!r.ok) throw new Error('Catálogo indisponível');
                        const data = await r.json();
                        const catalogSettings = data.settings || {};
                        state.ownerId = catalogSettings.ownerId || '';
                        state.settings = catalogSettings;
                        if (!state.settings.builder) state.settings.builder = {};
                        state.settings.builder.installments = sanitizeInstallmentConfig(state.settings.builder.installments || DEFAULT_INSTALLMENT_CONFIG);
                        state.settings.builder.productReviews = sanitizeProductReviewsConfig(state.settings.builder.productReviews || {});
                        // Aplicar links de redes sociais salvos no builder
                        try { applySocialLinks((state.settings?.builder?.socialLinks) || {}); } catch(e) { /* noop */ }
                        state.products = data.products.filter(p=>p.show_on_online_menu===true);
                        state.collections = Array.isArray(data.collections) ? data.collections : [];
                        state.sizeGroups = data.size_groups || [];
                        // Establishment info
                        if (data.establishment){
                            heroTitle.textContent = data.establishment.tradeName || 'Loja Online';
                            storeTitle = data.establishment.tradeName || storeTitle;
                            if (!document.body.classList.contains('custom-page-mode')) {
                                setDocumentTitle('');
                            }
                            // Navbar brand
                            const navLogoImg = document.getElementById('nav-logo-img');
                            const navName = document.getElementById('nav-establishment-name');
                            const footerStoreName = document.getElementById('footer-store-name');
                            if (navLogoImg) navLogoImg.src = data.establishment.logo || '';
                            if (navName) navName.textContent = data.establishment.tradeName || 'Loja';
                            if (footerStoreName) footerStoreName.textContent = data.establishment.tradeName || 'Loja Online';
                            // Checkout brand
                            const coLogo = document.getElementById('checkout-logo');
                            const coName = document.getElementById('checkout-name');
                            const coAddr = document.getElementById('checkout-address');
                            if (coLogo) coLogo.src = data.establishment.logo || '';
                            if (coName) coName.textContent = data.establishment.tradeName || 'Loja';
                            if (coAddr) coAddr.textContent = data.establishment.address || '';
                            // Origem do frete
                            // 1) Override via window.CORREIOS_ORIGIN_CEP
                            if (window.CORREIOS_ORIGIN_CEP) {
                                state.originCep = String(window.CORREIOS_ORIGIN_CEP).replace(/\D/g,'').slice(0,8);
                            }
                            // 2) settings.values.originCep
                            if (!state.originCep && data.settings?.values?.originCep) {
                                state.originCep = String(data.settings.values.originCep).replace(/\D/g,'').slice(0,8);
                            }
                            // 3) estabelecimento.cep
                            if (!state.originCep && (data.establishment.cep || data.establishment.zip)) {
                                const v = data.establishment.cep || data.establishment.zip;
                                state.originCep = String(v).replace(/\D/g,'').slice(0,8);
                            }
                            // 4) Tentar extrair do endereço (8 dígitos)
                            if (!state.originCep) {
                                const addr = data.establishment.address || '';
                                const m = (addr.match(/(\d{5})[- ]?(\d{3})/) || []);
                                if (m && m.length >= 3) { state.originCep = `${m[1]}${m[2]}`; }
                            }
                        }
                        // Hours
                        updateStoreStatus(state.settings.hours);
                        renderCategories('all');
                        renderProducts(state.products);
                        renderPremiumHomeSections();
                        renderCatalogMasthead();
                        renderRecentlyViewed();
                        initProductRouting();
                        window.__lojaRoutingReady = true;
                        // Aplica Builder (ordem/visibilidade/tema/banner)
                        applyBuilderSettings();
                        // Aplica textos personalizados do Builder (se houver)
                        applyBuilderContent();
                        // Replace old functions with new ones
                        window.checkout = checkout;
                        window.openProductModal = (id)=> openProductDetailModal(String(id));
                        window.closeProductModal = closeProductModal;
                        window.addToCartFromModal = addToCartFromDetailModal;
                        window.addToCartFromDetailModal = addToCartFromDetailModal;
                        window.updateAddonQuantity = updateAddonQuantity;
                        window.updateAddon = (k,delta)=>updateAddonQuantity(k,delta);
                        window.updateQuantity = (d)=>changeMainQty(d);
                        window.increaseValue = increaseValue;
                        window.decreaseValue = decreaseValue;
                        window.simulateProductShipping = simulateProductShipping;
	                        window.removeFromCart = (cartId)=>{ const idx = state.cart.findIndex(i=>i.cartId===cartId); if(idx>-1){ const name=state.cart[idx].name; state.cart.splice(idx,1); updateCartDisplay(); showToast(`${name} removido.`);} };
                        window.filterProducts = filterAndRender;
	                        window.applyCollectionsFromBuilder = renderCollectionsSections;
	                        window.applyProductShowcaseFromBuilder = renderPremiumHomeSections;
	                        window.applyProductReviewsFromBuilder = applyProductReviewsFromBuilder;
	                        // Link do menu: Produtos abre a página (/produtos) sem scroll
	                        document.querySelector('a[data-nav="products"]')?.addEventListener('click', (ev)=>{
	                            ev.preventDefault();
	                            navigateToProductsIndex();
	                        });
	                        // Se estiver em /produtos, âncoras do menu voltam para a home e rolam até a seção
	                        document.querySelectorAll('#primary-menu a[href^="#"]').forEach(link=>{
	                            link.addEventListener('click', (ev)=>{
	                                if (!isProductsIndexRoute()) return;
	                                const href = link.getAttribute('href') || '';
	                                const id = href.replace(/^#/, '').trim();
	                                if (!id) return;
	                                ev.preventDefault();
	                                try { history.pushState({ view: 'home' }, '', `/#${encodeURIComponent(id)}`); } catch(e) { window.location.href = `/#${encodeURIComponent(id)}`; return; }
	                                handleRouteChange();
	                                setTimeout(()=> document.getElementById(id)?.scrollIntoView({ behavior:'smooth' }), 0);
	                            });
	                        });
	                        // Busca, filtros e modos de visualização do catálogo
                            const mainSearchInput = document.getElementById('search-input');
	                        mainSearchInput?.addEventListener('input', ()=>{
                                filterAndRender();
                                renderPredictiveSearch(mainSearchInput.value);
                            });
                            mainSearchInput?.addEventListener('focus', ()=>{
                                if (mainSearchInput.value.trim()) renderPredictiveSearch(mainSearchInput.value);
                            });
                            mainSearchInput?.addEventListener('keydown', handlePredictiveSearchKeydown);
	                        document.getElementById('product-sort')?.addEventListener('change', ()=> filterAndRender());
                            document.querySelectorAll('[data-catalog-filter]').forEach(button=>{
                                button.addEventListener('click', ()=>{
                                    setCatalogFilterMode(button.dataset.catalogFilter || 'all');
                                    filterAndRender();
                                });
                            });
                            const priceMinInput = document.getElementById('catalog-price-min');
                            const priceMaxInput = document.getElementById('catalog-price-max');
                            const updatePriceFilters = ()=>{
                                const minValue = Number(priceMinInput?.value);
                                const maxValue = Number(priceMaxInput?.value);
                                catalogPriceMin = priceMinInput?.value === '' || !Number.isFinite(minValue) ? null : Math.max(0, minValue);
                                catalogPriceMax = priceMaxInput?.value === '' || !Number.isFinite(maxValue) ? null : Math.max(0, maxValue);
                                filterAndRender();
                            };
                            priceMinInput?.addEventListener('input', updatePriceFilters);
                            priceMaxInput?.addEventListener('input', updatePriceFilters);
                            document.getElementById('catalog-clear-filters')?.addEventListener('click', clearCatalogFilters);
                            document.getElementById('catalog-mobile-filter')?.addEventListener('click', ()=>setCatalogSidebarOpen(true));
                            document.getElementById('catalog-sidebar-close')?.addEventListener('click', ()=>setCatalogSidebarOpen(false));
                            document.querySelectorAll('.catalog-filter-heading').forEach(button=>{
                                button.addEventListener('click', ()=>{
                                    const expanded = button.getAttribute('aria-expanded') !== 'false';
                                    button.setAttribute('aria-expanded', expanded ? 'false' : 'true');
                                    button.parentElement?.classList.toggle('is-collapsed', expanded);
                                });
                            });
                            document.getElementById('home-featured-all')?.addEventListener('click', navigateToProductsIndex);
                            document.querySelectorAll('[data-catalog-view]').forEach(button=>{
                                button.addEventListener('click', ()=>setCatalogView(button.dataset.catalogView));
                            });
                            setCatalogView(getSavedCatalogView(), { persist: false });
                            document.getElementById('predictive-search-all')?.addEventListener('click', ()=>{
                                closePredictiveSearch();
                                document.getElementById('produtos')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                            });
                            document.addEventListener('click', event=>{
                                if (!event.target.closest('.search-container[data-fixed-search]')) closePredictiveSearch();
                            });
	                            document.getElementById('clear-recently-viewed')?.addEventListener('click', ()=>{
                                try { localStorage.removeItem(getRecentlyViewedStorageKey()); } catch(e) { /* noop */ }
                                renderRecentlyViewed();
                            });
	                        bindCepHandlers();
                        // Auth handlers
                        const authModal = document.getElementById('auth-modal');
                        document.getElementById('login-btn')?.addEventListener('click', async ()=>{
                            const email = document.getElementById('login-email').value.trim();
                            const pass = document.getElementById('login-password').value;
                            try { await auth.signInWithEmailAndPassword(email, pass); authModal.classList.remove('active'); showToast('Bem-vindo!'); } catch(e){ showToast(e.message||'Erro no login'); }
                        });
                        document.getElementById('register-btn')?.addEventListener('click', async ()=>{
                            const email = document.getElementById('register-email').value.trim();
                            const pass = document.getElementById('register-password').value;
                            const name = document.getElementById('register-name').value.trim();
                            const phone = document.getElementById('register-phone').value.trim();
                            try { const cred = await auth.createUserWithEmailAndPassword(email, pass); await db.collection('users').doc(cred.user.uid).set({ name, phone, email, createdAt: firebase.firestore.FieldValue.serverTimestamp() }); authModal.classList.remove('active'); showToast('Conta criada!'); } catch(e){ showToast(e.message||'Erro ao cadastrar'); }
                        });
                        document.getElementById('google-login-btn')?.addEventListener('click', async ()=>{ try { await auth.signInWithPopup(new firebase.auth.GoogleAuthProvider()); authModal.classList.remove('active'); showToast('Logado com Google'); } catch(e){ showToast(e.message||'Erro no Google'); } });
                        // Remove comportamento antigo do menu "Sobre"; pedidos agora via dropdown da conta
                        // Input masks/formatters (email, telefone, CPF)
                        attachFormatters();
                        setupAccountArea(auth);
                    } catch(err){ console.error(err); productsGrid.innerHTML = '<p style="text-align:center;">Erro ao carregar cardápio.</p>'; }
                })();

                function updateStoreStatus(hours){
                    if(!hours){ statusBadge.textContent='Fechado'; statusBadge.style.background='#ef4444'; return; }
                    const now=new Date(); const day=['Domingo','Segunda','Terça','Quarta','Quinta','Sexta','Sábado'][now.getDay()]; const info=hours[day];
                    let open=false; if(info && info.status==='Aberto'){ const [oh,om]=info.opens.split(':').map(x=>+x); const [ch,cm]=info.closes.split(':').map(x=>+x); const o=new Date();o.setHours(oh,om,0,0);const c=new Date();c.setHours(ch,cm,0,0); open = now>=o && now<=c; }
                    if(open){ statusBadge.textContent='Aberto para pedidos'; statusBadge.style.background='#10b981'; } else { statusBadge.textContent='Fechado no momento'; statusBadge.style.background='#ef4444'; }
                }

                function resolveCategoryIcon(id, name){
                    const builderIcons = ((((state.settings || {}).builder || {}).categoryIcons) || []);
                    if (!Array.isArray(builderIcons) || !builderIcons.length) return null;
                    const normalizedId = (id || '').toString().trim().toLowerCase();
                    const normalizedName = (name || '').toString().trim().toLowerCase();
                    const match = builderIcons.find(icon => {
                        const key = (icon?.key || icon?.name || '').toString().trim().toLowerCase();
                        return key && (key === normalizedId || key === normalizedName);
                    });
                    return match && match.url ? match.url : null;
                }

                function notifyBuilderCategorySelection(categoryId, categoryName){
                    try {
                        if (window.parent && window.parent !== window) {
                            window.parent.postMessage({
                                type: 'builder-category-selection',
                                category: {
                                    id: categoryId || '',
                                    name: categoryName || ''
                                }
                            }, '*');
                        }
                    } catch(e){ /* noop */ }
                }

                function setCategoryPlaceholder(iconWrapper){
                    iconWrapper.className = 'category-icon is-placeholder';
                    iconWrapper.setAttribute('aria-hidden', 'true');
                    iconWrapper.innerHTML = `
                        <svg class="category-icon-placeholder" viewBox="0 0 24 24" fill="none">
                            <path d="M4.75 6.75A2 2 0 0 1 6.75 4.75h10.5a2 2 0 0 1 2 2v10.5a2 2 0 0 1-2 2H6.75a2 2 0 0 1-2-2V6.75Z" stroke="currentColor" stroke-width="1.5"/>
                            <path d="m6.5 16.75 3.2-3.4a1 1 0 0 1 1.45-.02l1.45 1.46 1.42-1.43a1 1 0 0 1 1.42 0l2.06 2.08M15.75 9.25h.01" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                        </svg>
                    `;
                }

                function renderCategories(forceActiveId = null, options = {}){
                    const { reapplyFilter = false } = options;
                    const uniq = new Map([['all','Todos']]);
                    state.products.forEach(p=>{ if(p.category_id && p.category_name) uniq.set(p.category_id,p.category_name); });
                    if (!categoriesContainer) return;
                    const prevActive = forceActiveId || (categoriesContainer.querySelector('.category-chip.active')?.dataset.id) || 'all';
                    categoriesContainer.innerHTML = '';
                    uniq.forEach((name,id)=>{
                        const b=document.createElement('button');
                        b.className='category-chip'+(id===prevActive?' active':'');
                        b.dataset.id=id;
                        const slug = id === 'all' ? '' : resolveCategorySlug(id, name);
                        if (slug) b.dataset.slug = slug;
                        const iconUrl = resolveCategoryIcon(id, name);
                        const iconWrapper = document.createElement('div');
                        iconWrapper.className = 'category-icon' + (iconUrl ? ' has-image' : '');
                        if (iconUrl) {
                            const img = document.createElement('img');
                            img.src = iconUrl;
                            img.alt = name || 'Categoria';
                            img.className = 'category-icon-image';
                            img.addEventListener('error', ()=>setCategoryPlaceholder(iconWrapper), { once: true });
                            iconWrapper.appendChild(img);
                        } else {
                            setCategoryPlaceholder(iconWrapper);
                        }
                        const label = document.createElement('span');
                        label.textContent = name;
                        b.appendChild(iconWrapper);
                        b.appendChild(label);
                        b.onclick=()=>{
                            document.querySelectorAll('.category-chip').forEach(x=>x.classList.remove('active'));
                            b.classList.add('active');
                            notifyBuilderCategorySelection(id, name);
                            if (id === 'all') {
                                navigateToProductsIndex();
                                return;
                            }
                            const nextSlug = b.dataset.slug || resolveCategorySlug(id, name);
                            if (!nextSlug) {
                                filterAndRender();
                                return;
                            }
                            try {
                                history.pushState({ view: 'category', categoryId: id }, '', `/${encodeURIComponent(nextSlug)}`);
                            } catch(e) {
                                window.location.href = `/${encodeURIComponent(nextSlug)}`;
                                return;
                            }
                            handleRouteChange();
                        };
                        categoriesContainer.appendChild(b);
                    });
                    if (reapplyFilter) {
                        filterAndRender();
                    }
                    const activeBtn = categoriesContainer.querySelector('.category-chip.active');
                    const activeId = activeBtn?.dataset.id || 'all';
                    const activeName = activeBtn?.querySelector('span')?.textContent || uniq.get(activeId) || activeId;
                    notifyBuilderCategorySelection(activeId, activeName);
                    renderCatalogSidebar(activeId);
                }

                // Helper: aplica links sociais
                function applySocialLinks(social){
                    const ensureUrl = (u)=>{
                        if(!u) return '';
                        const s = String(u).trim();
                        return /^(https?:)?\/\//i.test(s) ? (s.startsWith('http')?s:`https:${s}`) : `https://${s.replace(/^\/+/, '')}`;
                    };
                    const ig = document.getElementById('social-instagram');
                    if (ig) {
                        if (social.instagram) { ig.href = ensureUrl(social.instagram); ig.target = '_blank'; ig.rel = 'noopener'; ig.closest('li')?.style && (ig.closest('li').style.display = ''); }
                        else { ig.closest('li')?.style && (ig.closest('li').style.display = 'none'); }
                    }
                    const fb = document.getElementById('social-facebook');
                    if (fb) {
                        if (social.facebook) { fb.href = ensureUrl(social.facebook); fb.target = '_blank'; fb.rel = 'noopener'; fb.closest('li')?.style && (fb.closest('li').style.display = ''); }
                        else { fb.closest('li')?.style && (fb.closest('li').style.display = 'none'); }
                    }
                    const tw = document.getElementById('social-twitter');
                    if (tw) {
                        if (social.twitter) { tw.href = ensureUrl(social.twitter); tw.target = '_blank'; tw.rel = 'noopener'; tw.closest('li')?.style && (tw.closest('li').style.display = ''); }
                        else { tw.closest('li')?.style && (tw.closest('li').style.display = 'none'); }
                    }
                }

                function normalizeBuilderColor(value, fallback){
                    const raw = String(value || '').trim();
                    return /^#[0-9a-f]{6}$/i.test(raw) ? raw : fallback;
                }

                function sanitizeBuilderHref(value, fallback = '#'){
                    const raw = typeof value === 'string' ? value.trim().slice(0, 500) : '';
                    if (!raw) return fallback;
                    return /^(?:https?:\/\/|mailto:|tel:|\/(?!\/)|#)/i.test(raw) ? raw : fallback;
                }

                function sanitizeStorefrontHeader(raw = {}, legacyHeaderColor = '#ffffff'){
                    const defaults = {
                        visible: true,
                        sticky: true,
                        showTopbar: true,
                        showSearch: true,
                        showAccount: true,
                        showCart: true,
                        showMenu: true,
                        background: normalizeBuilderColor(legacyHeaderColor, '#ffffff'),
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
                    const links = Object.assign({}, defaults.links, raw?.links || {});
                    return {
                        visible: cfg.visible !== false,
                        sticky: cfg.sticky !== false,
                        showTopbar: cfg.showTopbar !== false,
                        showSearch: cfg.showSearch !== false,
                        showAccount: cfg.showAccount !== false,
                        showCart: cfg.showCart !== false,
                        showMenu: cfg.showMenu !== false,
                        background: normalizeBuilderColor(cfg.background, defaults.background),
                        text: normalizeBuilderColor(cfg.text, defaults.text),
                        topbarBackground: normalizeBuilderColor(cfg.topbarBackground, defaults.topbarBackground),
                        topbarText: normalizeBuilderColor(cfg.topbarText, defaults.topbarText),
                        logoSize: Math.min(96, Math.max(24, parseInt(cfg.logoSize, 10) || defaults.logoSize)),
                        searchPlaceholder: String(cfg.searchPlaceholder || defaults.searchPlaceholder).trim().slice(0, 80) || defaults.searchPlaceholder,
                        links: {
                            products: sanitizeBuilderHref(links.products, defaults.links.products),
                            categories: sanitizeBuilderHref(links.categories, defaults.links.categories),
                            about: sanitizeBuilderHref(links.about, defaults.links.about),
                            contact: sanitizeBuilderHref(links.contact, defaults.links.contact)
                        }
                    };
                }

                function sanitizeStorefrontFooter(raw = {}){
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
                        links[key] = sanitizeBuilderHref(rawLinks[key], defaults.links[key]);
                    });
                    return {
                        visible: cfg.visible !== false,
                        showConfidence: cfg.showConfidence !== false,
                        background: normalizeBuilderColor(cfg.background, defaults.background),
                        text: normalizeBuilderColor(cfg.text, defaults.text),
                        heading: normalizeBuilderColor(cfg.heading, defaults.heading),
                        links
                    };
                }

                function applyBuilderHeaderFooter(builder){
                    const header = sanitizeStorefrontHeader(builder.header || {}, builder.theme?.header || '#ffffff');
                    const footer = sanitizeStorefrontFooter(builder.footer || {});
                    builder.header = header;
                    builder.footer = footer;
                    const root = document.documentElement;
                    root.style.setProperty('--builder-header-bg', header.background);
                    root.style.setProperty('--builder-header-text', header.text);
                    root.style.setProperty('--builder-topbar-bg', header.topbarBackground);
                    root.style.setProperty('--builder-topbar-text', header.topbarText);
                    root.style.setProperty('--builder-logo-size', `${header.logoSize}px`);
                    root.style.setProperty('--builder-footer-bg', footer.background);
                    root.style.setProperty('--builder-footer-text', footer.text);
                    root.style.setProperty('--builder-footer-heading', footer.heading);

                    const topbar = document.querySelector('.topbar');
                    const navbar = document.querySelector('.navbar,.site-header,#site-header');
                    const search = document.querySelector('.nav-search');
                    const account = document.querySelector('.account-area');
                    const cart = document.querySelector('.cart-btn');
                    const menu = document.querySelector('.nav-search-bar');
                    if (topbar) topbar.style.display = header.visible && header.showTopbar ? '' : 'none';
                    if (navbar) {
                        navbar.style.display = header.visible ? '' : 'none';
                        navbar.style.background = header.background;
                        navbar.style.position = header.sticky ? '' : 'relative';
                        navbar.style.top = header.sticky ? '' : 'auto';
                    }
                    if (search) search.style.display = header.showSearch ? '' : 'none';
                    if (account) account.style.display = header.showAccount ? '' : 'none';
                    if (cart) cart.style.display = header.showCart ? '' : 'none';
                    if (menu) menu.style.display = header.showMenu ? '' : 'none';

                    const searchInput = document.getElementById('search-input');
                    if (searchInput) searchInput.placeholder = header.searchPlaceholder;
                    const headerLinks = {
                        products: document.getElementById('header-link-products'),
                        categories: document.getElementById('header-link-categories'),
                        about: document.getElementById('header-link-about'),
                        contact: document.getElementById('header-link-contact')
                    };
                    Object.keys(headerLinks).forEach(key => {
                        headerLinks[key]?.setAttribute('href', header.links[key]);
                    });

                    const footerElement = document.querySelector('.footer');
                    if (footerElement) {
                        footerElement.style.display = footer.visible ? '' : 'none';
                        footerElement.style.background = footer.background;
                    }
                    const confidence = document.querySelector('.footer-confidence');
                    if (confidence) confidence.style.display = footer.showConfidence ? '' : 'none';
                    const footerLinks = {
                        about: document.getElementById('footer-link-about'),
                        contact: document.getElementById('footer-link-contact'),
                        blog: document.getElementById('footer-link-blog'),
                        tracking: document.getElementById('footer-link-tracking'),
                        returns: document.getElementById('footer-link-returns'),
                        faq: document.getElementById('footer-link-faq'),
                        terms: document.getElementById('footer-link-terms'),
                        privacy: document.getElementById('footer-link-privacy'),
                        cookies: document.getElementById('footer-link-cookies')
                    };
                    Object.keys(footerLinks).forEach(key => {
                        footerLinks[key]?.setAttribute('href', footer.links[key]);
                    });
                }

                // Builder: aplica ordem das seções, visibilidade e tema
                function applyBuilderSettings(){
                    try {
                        if (!state.settings) state.settings = {};
                        const builder = state.settings.builder || {};
                        builder.installments = sanitizeInstallmentConfig(builder.installments || DEFAULT_INSTALLMENT_CONFIG);
                        builder.productShowcase = sanitizeProductShowcaseConfig(builder.productShowcase || {});
                        builder.productReviews = sanitizeProductReviewsConfig(builder.productReviews || {});
                        state.settings.builder = builder;
                        renderCollectionsSections(builder.collections || []);
                        renderPremiumHomeSections(builder.productShowcase);
                        let order = Array.isArray(builder.sections) && builder.sections.length
                            ? builder.sections.slice()
                            : ['hero','search','categories','products','collections'];
                        if (!order.includes('collections')) {
                            const productIndex = order.indexOf('products');
                            if (productIndex >= 0) order.splice(productIndex + 1, 0, 'collections');
                            else order.push('collections');
                        }
                        const productsIdx = order.indexOf('products');
                        const collectionsIdx = order.indexOf('collections');
                        if (productsIdx >= 0 && collectionsIdx >= 0 && collectionsIdx < productsIdx) {
                            order.splice(collectionsIdx, 1);
                            const newProductIndex = order.indexOf('products');
                            order.splice(newProductIndex + 1, 0, 'collections');
                        }
                        const visibility = Object.assign({ hero:true, search:true, categories:true }, builder.visibility || {});
                        const movableSearch = document.querySelector('.search-container:not([data-fixed-search])');
                        const collectionsContainer = ensureCollectionsContainer();

                        const secMap = {
                            hero: document.querySelector('.hero'),
                            search: movableSearch,
                            categories: document.querySelector('.categories'),
                            collections: collectionsContainer,
                            products: document.querySelector('.products-section')
                        };
                        const container = document.querySelector('.page-wrapper') || document.body;
                        const premiumSectionGroups = {
                            hero: [
                                secMap.hero,
                                document.querySelector('.store-assurance')
                            ],
                            search: [secMap.search],
                            categories: [secMap.categories],
                            products: [
                                document.getElementById('editorial-showcase'),
                                document.querySelector('.commerce-loop'),
                                document.getElementById('catalog-masthead'),
                                secMap.products
                            ],
                            collections: [secMap.collections]
                        };
                        order.forEach(key => {
                            (premiumSectionGroups[key] || []).forEach(el => {
                                if (!el || !el.parentNode) return;
                                if (key === 'search' && !el.closest('.page-wrapper')) return;
                                container.appendChild(el);
                            });
                        });

                        if (secMap.hero) secMap.hero.style.display = visibility.hero ? '' : 'none';
                        if (secMap.search) {
                            const isInsidePage = !!secMap.search.closest('.page-wrapper');
                            secMap.search.style.display = (isInsidePage ? (visibility.search ? '' : 'none') : '');
                        }
                        if (secMap.categories) secMap.categories.style.display = visibility.categories ? '' : 'none';

	                        // Tema
	                        if (builder.theme){
	                            const root = document.documentElement;
	                            if (builder.theme.primary) root.style.setProperty('--primary-color', builder.theme.primary);
	                            if (builder.theme.text) root.style.setProperty('--text-primary', builder.theme.text);
	                        }
                            applyBuilderHeaderFooter(builder);
	                        // Suporte (cores)
	                        try {
	                            const support = builder.support || {};
	                            const root = document.documentElement;
	                            if (support.accent) root.style.setProperty('--support-accent', support.accent);
	                            if (support.headerFrom) root.style.setProperty('--support-header-from', support.headerFrom);
	                            if (support.headerTo) root.style.setProperty('--support-header-to', support.headerTo);
	                        } catch(_){ /* noop */ }
                        // Banners rotativos
                        try {
                            const heroImages = Array.isArray(builder.banners)
                                ? builder.banners.map(val => typeof val === 'string' ? val.trim() : '').filter(Boolean)
                                : [];
                            if (!heroImages.length && builder.banner) heroImages.push(builder.banner);
                            initHeroSlider(heroImages, builder.banner || '');
                        } catch(_){
                            // Fallback para compatibilidade
                            if (builder.banner){
                                const hero = secMap.hero;
                                if (hero) hero.style.backgroundImage = `url('${builder.banner}')`;
                            }
                        }
                        if (categoriesContainer && categoriesContainer.childElementCount) {
                            renderCategories(null, { reapplyFilter: true });
                        } else if (productsGrid && state.products.length) {
                            filterAndRender();
                        }
                    } catch(e){ console.warn('Falha ao aplicar Builder na loja:', e); }
                }

                // Listener para receber atualizações do Builder via postMessage (cross-origin seguro)
                window.addEventListener('message', (event) => {
                    try {
                        const data = event.data || {};
                        if (data.type !== 'builder-apply') return;
                        const incoming = Object.assign({}, data.state || {});
                        if (incoming.installments) {
                            incoming.installments = sanitizeInstallmentConfig(incoming.installments);
                        }
                        if (incoming.productReviews) {
                            incoming.productReviews = sanitizeProductReviewsConfig(incoming.productReviews);
                        }
                        incoming.contentStyles = sanitizeStorefrontContentStyles(incoming.contentStyles || {});
                        if (window.__catalogState && window.__catalogState.settings) {
                            const merged = Object.assign({}, window.__catalogState.settings.builder || {}, incoming);
                            merged.installments = sanitizeInstallmentConfig(merged.installments || DEFAULT_INSTALLMENT_CONFIG);
                            merged.productReviews = sanitizeProductReviewsConfig(merged.productReviews || {});
                            window.__catalogState.settings.builder = merged;
                        }
                        // Aplica sociais, layout/tema/banner e conteúdo
                        if (incoming.socialLinks) applySocialLinks(incoming.socialLinks);
                        applyBuilderSettings();
                        applyBuilderContent();
                    } catch (e) { /* noop */ }
                });
                // Listener para alternar modo de edição inline (controlado pelo Dashboard)
                window.addEventListener('message', (event) => {
                    try {
                        const data = event.data || {};
                        if (data.type === 'builder-edit-mode') {
                            toggleInlineEdit(!!data.on);
                        } else if (data.type === 'builder-request-editable-selection' && selectedEditableContent) {
                            const key = selectedEditableContent.getAttribute('data-editable') || data.key || '';
                            selectStorefrontEditable(selectedEditableContent, key);
                        }
                    } catch(e){ /* noop */ }
                });

                // Listener para adicionar elementos na página customizada via Builder
                window.addEventListener('message', (event) => {
                    try {
                        const data = event.data || {};
                        if (data.type === 'builder-add-element' && data.element) {
                            appendCustomPageElement(data.element);
                        }
                    } catch(e){ /* noop */ }
                });
                window.addEventListener('message', (event) => {
                    try {
                        const data = event.data || {};
                        if (data.type === 'builder-update-element' && data.id && data.updates) {
                            updateCustomPageElement(data.id, data.updates);
                        }
                    } catch(e){ /* noop */ }
                });
                window.addEventListener('message', (event) => {
                    try {
                        const data = event.data || {};
                        if (data.type === 'builder-remove-element' && data.id) {
                            removeCustomPageElement(data.id);
                        }
                    } catch(e){ /* noop */ }
                });
                window.addEventListener('message', (event) => {
                    try {
                        const data = event.data || {};
                        if (data.type === 'builder-layer-element' && data.id) {
                            changeCustomPageElementLayer(data.id, data.direction);
                        } else if (data.type === 'builder-reset-element-position' && data.id) {
                            resetCustomPageElementPosition(data.id);
                        }
                    } catch(e){ /* noop */ }
                });
                window.addEventListener('message', (event) => {
                    try {
                        const data = event.data || {};
                        if (data.type === 'builder-request-page-html') {
                            notifyBuilderPageHtml(data.slug || '');
                        }
                    } catch(e){ /* noop */ }
                });

                if (isBuilderPreview && customPageContent) {
                    customPageContent.addEventListener('click', (event) => {
                        const wrapper = resolveCustomPageWrapper(event.target);
                        if (!wrapper) {
                            clearCustomPageElementSelection();
                            return;
                        }
                        if (wrapper.dataset.builderElementType === 'button') {
                            event.preventDefault();
                        }
                        selectCustomPageElement(wrapper);
                    });
                }

                if (isBuilderPreview) {
                    toggleInlineEdit(true);
                }

                // Sinaliza ao Dashboard que o preview está pronto e suporta edição de conteúdo
                try {
                    window.parent?.postMessage({
                        type: 'builder-ready',
                        rendererVersion: 3,
                        features: ['apply', 'content-edit', 'editable-style-v1', 'page-elements-v2']
                    }, '*');
                } catch(e){}

	                const BUILDER_EDIT_LIMITS = {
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

                function clampEditableText(key, value){
                    const str = value == null ? '' : String(value);
                    const limit = BUILDER_EDIT_LIMITS[key];
                    return limit ? str.slice(0, limit) : str;
                }

                function clampStorefrontBuilderNumber(value, min, max, fallback = ''){
                    if (value === '' || value == null) return fallback;
                    const number = Number(value);
                    if (!Number.isFinite(number)) return fallback;
                    return Math.max(min, Math.min(max, number));
                }

                function sanitizeStorefrontEditableWidth(value){
                    const raw = String(value || '').trim().toLowerCase();
                    if (!raw) return '';
                    const match = raw.match(/^(\d+(?:\.\d+)?)(px|%)$/);
                    if (!match) return '';
                    const amount = Math.max(0, Math.min(match[2] === '%' ? 100 : 2400, Number(match[1])));
                    return `${amount}${match[2]}`;
                }

                function sanitizeStorefrontContentStyle(raw = {}){
                    const style = {};
                    const fontSize = clampStorefrontBuilderNumber(raw.fontSize, 10, 160);
                    const lineHeight = clampStorefrontBuilderNumber(raw.lineHeight, .8, 3);
                    const letterSpacing = clampStorefrontBuilderNumber(raw.letterSpacing, -5, 30);
                    const opacity = clampStorefrontBuilderNumber(raw.opacity, 10, 100);
                    const rotation = clampStorefrontBuilderNumber(raw.rotation, -180, 180);
                    const marginTop = clampStorefrontBuilderNumber(raw.marginTop, 0, 300);
                    const marginBottom = clampStorefrontBuilderNumber(raw.marginBottom, 0, 300);
                    const textAlign = ['left', 'center', 'right'].includes(raw.textAlign) ? raw.textAlign : '';
                    const fontWeight = ['400', '500', '600', '700', '800', '900'].includes(String(raw.fontWeight || ''))
                        ? String(raw.fontWeight)
                        : '';
                    const color = normalizeBuilderColor(raw.color, '');
                    const width = sanitizeStorefrontEditableWidth(raw.width);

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

                function sanitizeStorefrontContentStyles(raw = {}){
                    const result = {};
                    Object.entries(raw || {}).forEach(([key, value]) => {
                        if (!key || typeof value !== 'object' || Array.isArray(value)) return;
                        const sanitized = sanitizeStorefrontContentStyle(value);
                        if (Object.keys(sanitized).length) result[String(key).slice(0, 120)] = sanitized;
                    });
                    return result;
                }

                function applyStorefrontContentStyles(rawStyles = {}){
                    const styles = sanitizeStorefrontContentStyles(rawStyles);
                    document.querySelectorAll('[data-editable]').forEach(el => {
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

                function storefrontColorToHex(value){
                    const direct = String(value || '').trim();
                    if (/^#[0-9a-f]{6}$/i.test(direct)) return direct.toLowerCase();
                    const match = direct.match(/rgba?\(\s*(\d+)\D+(\d+)\D+(\d+)/i);
                    if (!match) return '#111827';
                    return `#${match.slice(1, 4).map(channel => Math.max(0, Math.min(255, Number(channel))).toString(16).padStart(2, '0')).join('')}`;
                }

                function getStorefrontEditablePresentation(el, key){
                    const computed = window.getComputedStyle(el);
                    const fontSize = parseFloat(computed.fontSize) || 18;
                    const rawLineHeight = parseFloat(computed.lineHeight);
                    const saved = sanitizeStorefrontContentStyle(state.settings?.builder?.contentStyles?.[key] || {});
                    return Object.assign({
                        fontSize: Math.round(fontSize * 10) / 10,
                        textAlign: ['center', 'right'].includes(computed.textAlign) ? computed.textAlign : 'left',
                        color: storefrontColorToHex(computed.color),
                        fontWeight: ['400', '500', '600', '700', '800', '900'].includes(computed.fontWeight) ? computed.fontWeight : '400',
                        width: '',
                        lineHeight: rawLineHeight ? Math.round((rawLineHeight / fontSize) * 100) / 100 : 1.4,
                        letterSpacing: computed.letterSpacing === 'normal' ? 0 : (parseFloat(computed.letterSpacing) || 0),
                        opacity: Math.round((parseFloat(computed.opacity) || 1) * 100),
                        rotation: 0,
                        marginTop: 0,
                        marginBottom: 0
                    }, saved);
                }

                function selectStorefrontEditable(el, key){
                    if (!isBuilderPreview || !el || !key) return;
                    selectedEditableContent?.classList.remove('builder-editable-selected');
                    selectedEditableContent = el;
                    selectedEditableContent.classList.add('builder-editable-selected');
                    selectedCustomPageElement?.classList.remove('builder-element-selected');
                    selectedCustomPageElement = null;
                    window.parent?.postMessage({
                        type: 'builder-editable-selected',
                        editable: {
                            key,
                            text: el.textContent || '',
                            style: getStorefrontEditablePresentation(el, key)
                        }
                    }, '*');
                }

                // Builder: aplica textos personalizados
	                function applyBuilderContent(){
	                    try {
	                        const builderConfig = state.settings && state.settings.builder;
	                        const content = (builderConfig && builderConfig.content) || {};
	                        Object.keys(content).forEach(key => {
	                            const sanitized = clampEditableText(key, content[key]);
	                            if (builderConfig && builderConfig.content && sanitized !== content[key]) {
	                                builderConfig.content[key] = sanitized;
	                            }
	                            document.querySelectorAll(`[data-editable="${key}"]`).forEach(el => {
	                                el.textContent = sanitized;
	                            });
	                        });
	                        applyStorefrontContentStyles(builderConfig?.contentStyles || {});

	                        // Ajusta links do suporte quando textos são alterados
	                        const digitsOnly = (v) => (v || '').toString().replace(/\D/g, '');
	                        const phoneLink = document.getElementById('support-phone-link');
	                        const phoneText = document.querySelector('[data-editable="support.phone.number"]')?.textContent || '';
	                        const phoneDigits = digitsOnly(phoneText);
	                        if (phoneLink && phoneDigits) {
	                            phoneLink.href = `tel:${phoneDigits}`;
	                        }

	                        const waLink = document.getElementById('support-whatsapp-link');
	                        const waText = document.querySelector('[data-editable="support.whatsapp.number"]')?.textContent || '';
	                        let waDigits = digitsOnly(waText);
	                        if (waDigits) {
	                            if ((waDigits.length === 10 || waDigits.length === 11) && !waDigits.startsWith('55')) waDigits = `55${waDigits}`;
	                            let msg = 'Olá vim da sua loja!';
	                            try {
	                                const u = new URL(waLink?.href || '', location.href);
	                                const q = u.searchParams.get('text');
	                                if (q) msg = q;
	                            } catch(_) { /* noop */ }
	                            if (waLink) waLink.href = `https://wa.me/${waDigits}?text=${encodeURIComponent(msg)}`;
	                        }

	                        const emailLink = document.getElementById('support-email-link');
	                        const emailText = (document.querySelector('[data-editable="support.email.address"]')?.textContent || '').trim();
	                        if (emailLink && emailText) {
	                            emailLink.href = `mailto:${emailText}`;
	                        }
	                    } catch(e){ /* noop */ }
	                }
                // Edição inline controlada pelo Builder (quando solicitado via postMessage)
                function toggleInlineEdit(on){
                    try {
                        document.body.classList.toggle('builder-inline-editing', !!on);
                        // Torna o conteúdo do Hero visível durante a edição
                        const heroC = document.querySelector('.hero-content');
                        if (heroC) heroC.style.display = on ? 'block' : '';
                        const nodes = document.querySelectorAll('[data-editable]');
                        nodes.forEach(el => {
                            if (on) {
                                if (el.__editHandler) return;
                                el.contentEditable = 'true';
                                const key = el.getAttribute('data-editable');
                                const handler = () => {
                                    const raw = el.textContent || '';
                                    const val = clampEditableText(key, raw);
                                    if (val !== raw) {
                                        el.textContent = val;
                                        const selection = window.getSelection();
                                        if (selection) {
                                            selection.removeAllRanges();
                                            const range = document.createRange();
                                            range.selectNodeContents(el);
                                            range.collapse(false);
                                            selection.addRange(range);
                                        }
                                    }
                                    document.querySelectorAll(`[data-editable="${key}"]`).forEach(peer => {
                                        if (peer !== el && peer.textContent !== val) peer.textContent = val;
                                    });
                                    try { window.parent?.postMessage({ type:'builder-content-changed', key, value: val }, '*'); } catch(_){ }
                                };
                                const clickHandler = (event) => {
                                    event.stopPropagation();
                                    selectStorefrontEditable(el, key);
                                    if (el.closest('a,button')) {
                                        event.preventDefault();
                                        el.focus();
                                    }
                                };
                                el.__editHandler = handler;
                                el.__editClickHandler = clickHandler;
                                el.addEventListener('input', handler);
                                el.addEventListener('blur', handler);
                                el.addEventListener('click', clickHandler);
                            } else {
                                el.contentEditable = 'false';
                                if (el.__editHandler){
                                    el.removeEventListener('input', el.__editHandler);
                                    el.removeEventListener('blur', el.__editHandler);
                                    delete el.__editHandler;
                                }
                                if (el.__editClickHandler) {
                                    el.removeEventListener('click', el.__editClickHandler);
                                    delete el.__editClickHandler;
                                }
                                el.classList.remove('builder-editable-selected');
                                if (selectedEditableContent === el) selectedEditableContent = null;
                            }
                        });
                    } catch(e){ /* noop */ }
                }
                function normalizeProductSearchValue(value){
                    return String(value || '')
                        .normalize('NFD')
                        .replace(/[\u0300-\u036f]/g, '')
                        .toLowerCase()
                        .trim();
                }
                function getProductStock(p){
                    if (p?.productType === 'variable' && p?.stocks && typeof p.stocks === 'object') {
                        const values = Object.values(p.stocks).map(Number).filter(Number.isFinite);
                        return values.length ? values.reduce((total, value)=>total + Math.max(0, value), 0) : null;
                    }
                    if (p?.stock === null || p?.stock === undefined || p?.stock === '') return null;
                    const stock = Number(p?.stock);
                    return Number.isFinite(stock) ? Math.max(0, stock) : null;
                }
                function productHasOptions(p){
                    return p?.productType === 'variable'
                        || (Array.isArray(p?.modifiers) && p.modifiers.length > 0)
                        || (Array.isArray(p?.questions) && p.questions.length > 0);
                }
                function productMatchesSearch(p, rawTerm){
                    const term = normalizeProductSearchValue(rawTerm);
                    if (!term) return true;
                    return [p?.name, p?.description, p?.category_name, p?.ean]
                        .some(value=>normalizeProductSearchValue(value).includes(term));
                }
                function productMatchesCatalogFilter(p){
                    if (catalogFilterMode === 'configurable') return productHasOptions(p);
                    if (catalogFilterMode === 'available') return getProductStock(p) !== 0;
                    return true;
                }
                function productMatchesPriceFilter(p){
                    const price = getProductDisplayPrice(p);
                    if (catalogPriceMin !== null && price < catalogPriceMin) return false;
                    if (catalogPriceMax !== null && price > catalogPriceMax) return false;
                    return true;
                }
                function getFilteredProducts(){
                    const term = document.getElementById('search-input')?.value || '';
                    const activeCategory = document.querySelector('.category-chip.active');
                    const categoryId = activeCategory ? activeCategory.dataset.id : 'all';
                    return state.products.filter(product=>
                        (categoryId === 'all' || product.category_id === categoryId)
                        && productMatchesCatalogFilter(product)
                        && productMatchesPriceFilter(product)
                        && productMatchesSearch(product, term)
                    );
                }
                function filterAndRender(){
                    renderProducts(getFilteredProducts());
                }
                function setCatalogFilterMode(mode){
                    catalogFilterMode = ['available', 'configurable'].includes(mode) ? mode : 'all';
                    document.querySelectorAll('[data-catalog-filter], [data-sidebar-catalog-filter]').forEach(item=>{
                        const itemMode = item.dataset.catalogFilter || item.dataset.sidebarCatalogFilter || 'all';
                        const active = itemMode === catalogFilterMode;
                        item.classList.toggle('active', active);
                        item.setAttribute('aria-pressed', active ? 'true' : 'false');
                    });
                }
                function renderCatalogSidebar(activeCategoryId = null){
                    const container = document.getElementById('catalog-sidebar-categories');
                    if (!container || !Array.isArray(state.products)) return;
                    const categories = new Map([['all', 'Todos os produtos']]);
                    state.products.forEach(product=>{
                        if (product.category_id && product.category_name) {
                            categories.set(String(product.category_id), String(product.category_name));
                        }
                    });
                    const currentId = activeCategoryId || document.querySelector('.category-chip.active')?.dataset.id || 'all';
                    container.innerHTML = [...categories.entries()].map(([id, name])=>{
                        const count = id === 'all'
                            ? state.products.length
                            : state.products.filter(product=>String(product.category_id) === id).length;
                        return `
                            <button class="catalog-sidebar-option${id === currentId ? ' active' : ''}" type="button" data-sidebar-category="${htmlEscape(id)}" aria-pressed="${id === currentId ? 'true' : 'false'}">
                                <span>${htmlEscape(name)}</span>
                                <small>${count}</small>
                            </button>
                        `;
                    }).join('');
                    container.querySelectorAll('[data-sidebar-category]').forEach(button=>{
                        button.addEventListener('click', ()=>{
                            const target = categoriesContainer?.querySelector(`.category-chip[data-id="${cssEscape(button.dataset.sidebarCategory || 'all')}"]`);
                            if (target) target.click();
                            setCatalogSidebarOpen(false);
                        });
                    });
                    setCatalogFilterMode(catalogFilterMode);
                }
                function clearCatalogFilters(){
                    catalogPriceMin = null;
                    catalogPriceMax = null;
                    const minInput = document.getElementById('catalog-price-min');
                    const maxInput = document.getElementById('catalog-price-max');
                    if (minInput) minInput.value = '';
                    if (maxInput) maxInput.value = '';
                    setCatalogFilterMode('all');
                    const allCategory = categoriesContainer?.querySelector('.category-chip[data-id="all"]');
                    if (allCategory && !allCategory.classList.contains('active')) {
                        allCategory.click();
                        return;
                    }
                    filterAndRender();
                }
                function setCatalogSidebarOpen(open){
                    const sidebar = document.getElementById('catalog-sidebar');
                    const trigger = document.getElementById('catalog-mobile-filter');
                    if (!sidebar) return;
                    sidebar.classList.toggle('is-open', !!open);
                    document.body.classList.toggle('catalog-filter-open', !!open);
                    trigger?.setAttribute('aria-expanded', open ? 'true' : 'false');
                }
                function getProductDisplayPrice(p){
                    if (p?.productType === 'variable'){
                        const values = Object.values(p.prices || {}).map(Number).filter(value=>Number.isFinite(value) && value >= 0);
                        if (values.length) return Math.min(...values);
                    }
                    return Math.max(0, Number(p?.price || 0));
                }
                function sortProductsForDisplay(list){
                    const mode = document.getElementById('product-sort')?.value || 'featured';
                    const sorted = Array.isArray(list) ? [...list] : [];
                    if (mode === 'newest') sorted.sort((a,b)=>{
                        const aDate = Date.parse(a?.updatedAt || a?.createdAt || '') || 0;
                        const bDate = Date.parse(b?.updatedAt || b?.createdAt || '') || 0;
                        return bDate - aDate;
                    });
                    else if (mode === 'price-asc') sorted.sort((a,b)=>getProductDisplayPrice(a)-getProductDisplayPrice(b));
                    else if (mode === 'price-desc') sorted.sort((a,b)=>getProductDisplayPrice(b)-getProductDisplayPrice(a));
                    else if (mode === 'name-asc') sorted.sort((a,b)=>String(a?.name||'').localeCompare(String(b?.name||''), 'pt-BR'));
                    return sorted;
                }
                function getCatalogViewStorageKey(){
                    return `smartpoint-catalog-view:${window.location.hostname}`;
                }
                function getSavedCatalogView(){
                    try {
                        return localStorage.getItem(getCatalogViewStorageKey()) === 'list' ? 'list' : 'grid';
                    } catch(e) {
                        return 'grid';
                    }
                }
                function setCatalogView(mode, options = {}){
                    const view = mode === 'list' ? 'list' : 'grid';
                    productsGrid?.classList.toggle('is-list', view === 'list');
                    document.querySelectorAll('[data-catalog-view]').forEach(button=>{
                        const active = button.dataset.catalogView === view;
                        button.classList.toggle('active', active);
                        button.setAttribute('aria-pressed', active ? 'true' : 'false');
                    });
                    if (options.persist === false) return;
                    try { localStorage.setItem(getCatalogViewStorageKey(), view); } catch(e) { /* noop */ }
                }
                function closePredictiveSearch(){
                    const panel = document.getElementById('predictive-search');
                    if (panel) panel.hidden = true;
                    document.getElementById('search-input')?.setAttribute('aria-expanded', 'false');
                    predictiveSearchActiveIndex = -1;
                }
                function openPredictiveProduct(productId){
                    closePredictiveSearch();
                    openProductDetailModal(String(productId));
                }
                function renderPredictiveSearch(rawTerm){
                    const panel = document.getElementById('predictive-search');
                    const resultsEl = document.getElementById('predictive-search-results');
                    const countEl = document.getElementById('predictive-search-count');
                    if (!panel || !resultsEl) return;
                    const term = normalizeProductSearchValue(rawTerm);
                    if (!term) {
                        closePredictiveSearch();
                        return;
                    }
                    const matches = state.products.filter(product=>productMatchesSearch(product, term));
                    const visible = matches.slice(0, 5);
                    if (countEl) countEl.textContent = `${matches.length} ${matches.length === 1 ? 'item' : 'itens'}`;
                    predictiveSearchActiveIndex = -1;
                    if (!visible.length) {
                        resultsEl.innerHTML = `
                            <div class="predictive-search-empty">
                                <strong>Nenhum produto encontrado</strong>
                                <span>Tente buscar por outro nome, categoria ou código.</span>
                            </div>
                        `;
                    } else {
                        resultsEl.innerHTML = visible.map(product=>{
                            const name = htmlEscape(product.name || 'Produto');
                            const category = htmlEscape(product.category_name || 'Produto');
                            const image = htmlEscape(product.image || '');
                            const price = formatBRL(getProductDisplayPrice(product));
                            const imageMarkup = image
                                ? `<img src="${image}" alt="" loading="lazy">`
                                : `<span class="predictive-search-placeholder">${productImagePlaceholderMarkup()}</span>`;
                            return `
                                <button class="predictive-search-item" type="button" data-predictive-product="${htmlEscape(product.id)}">
                                    <span class="predictive-search-image">${imageMarkup}</span>
                                    <span class="predictive-search-copy">
                                        <small>${category}</small>
                                        <strong>${name}</strong>
                                        <span>${price}</span>
                                    </span>
                                    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>
                                </button>
                            `;
                        }).join('');
                        resultsEl.querySelectorAll('[data-predictive-product]').forEach(button=>{
                            button.addEventListener('click', ()=>openPredictiveProduct(button.dataset.predictiveProduct));
                        });
                    }
                    const allButton = document.getElementById('predictive-search-all');
                    if (allButton) allButton.hidden = !matches.length;
                    panel.hidden = false;
                    document.getElementById('search-input')?.setAttribute('aria-expanded', 'true');
                }
                function handlePredictiveSearchKeydown(event){
                    const panel = document.getElementById('predictive-search');
                    if (event.key === 'Escape') {
                        closePredictiveSearch();
                        event.currentTarget.blur();
                        return;
                    }
                    if (!panel || panel.hidden || !['ArrowDown', 'ArrowUp', 'Enter'].includes(event.key)) return;
                    const options = [...panel.querySelectorAll('.predictive-search-item')];
                    if (!options.length) return;
                    if (event.key === 'Enter' && predictiveSearchActiveIndex >= 0) {
                        event.preventDefault();
                        options[predictiveSearchActiveIndex].click();
                        return;
                    }
                    if (event.key === 'Enter') return;
                    event.preventDefault();
                    predictiveSearchActiveIndex += event.key === 'ArrowDown' ? 1 : -1;
                    if (predictiveSearchActiveIndex >= options.length) predictiveSearchActiveIndex = 0;
                    if (predictiveSearchActiveIndex < 0) predictiveSearchActiveIndex = options.length - 1;
                    options.forEach((option, index)=>option.classList.toggle('active', index === predictiveSearchActiveIndex));
                    options[predictiveSearchActiveIndex]?.scrollIntoView({ block: 'nearest' });
                }
                function getRecentlyViewedStorageKey(){
                    return `smartpoint-recently-viewed:${window.location.hostname}`;
                }
                function getRecentlyViewedIds(){
                    try {
                        const value = JSON.parse(localStorage.getItem(getRecentlyViewedStorageKey()) || '[]');
                        return Array.isArray(value) ? value.map(String).filter(Boolean).slice(0, 8) : [];
                    } catch(e) {
                        return [];
                    }
                }
                function rememberRecentlyViewed(productId){
                    const id = String(productId || '');
                    if (!id) return;
                    try {
                        const next = [id, ...getRecentlyViewedIds().filter(itemId=>itemId !== id)].slice(0, 8);
                        localStorage.setItem(getRecentlyViewedStorageKey(), JSON.stringify(next));
                    } catch(e) { /* armazenamento indisponível */ }
                }
                function buildProductCardHTML(p){
                    const priceBase = getProductDisplayPrice(p);
                    const priceText = p.productType==='variable'? `A partir de ${formatBRL(priceBase)}` : formatBRL(priceBase);
                    const installmentText = priceBase ? formatInstallmentText(priceBase) : '';
                    const pixText = priceBase ? `PIX ${formatBRL(priceBase * 0.95)} (5% OFF)` : '';
                    const productName = htmlEscape(p.name || 'Produto');
                    const productDescription = htmlEscape(p.description || '');
                    const productCategory = htmlEscape(p.category_name || '');
                    const imageUrl = htmlEscape(p.image || '');
                    const stock = getProductStock(p);
                    const isLowStock = stock !== null && stock > 0 && stock <= 5;
                    const isSoldOut = stock === 0;
                    const productBadges = [
                        productHasOptions(p) ? `<span class='product-card-badge'>Personalizável</span>` : '',
                        isLowStock ? `<span class='product-card-badge product-card-badge--warning'>Últimas unidades</span>` : '',
                        isSoldOut ? `<span class='product-card-badge product-card-badge--muted'>Sem estoque</span>` : ''
                    ].filter(Boolean).join('');
                    const availabilityText = stock === null
                        ? ''
                        : isSoldOut
                            ? 'Indisponível no momento'
                            : isLowStock
                                ? `Apenas ${Math.max(1, Math.floor(stock))} em estoque`
                                : 'Disponível em estoque';
                    const productOptionText = p.productType === 'variable'
                        ? 'Escolha o tamanho'
                        : productHasOptions(p)
                            ? 'Personalize seu pedido'
                            : '';
                    const secondaryImageUrl = (() => {
                        if (!Array.isArray(p.gallery)) return '';
                        const urls = p.gallery
                            .map(item=>typeof item === 'string' ? item : item?.url || item?.image || '')
                            .filter(Boolean);
                        return htmlEscape(urls.find(url=>url !== p.image) || '');
                    })();
                    const imageHtml = imageUrl
                        ? `<img class='product-image' src='${imageUrl}' alt='${productName}' loading='lazy' decoding='async' onerror=\"this.style.display='none';this.nextElementSibling.classList.remove('is-hidden')\">
                           <div class='product-image-fallback is-hidden' aria-hidden='true'>${productImagePlaceholderMarkup()}</div>`
                        : `<div class='product-image-fallback' aria-hidden='true'>${productImagePlaceholderMarkup()}</div>`;
                    return `<article class='product-card' onclick=\"openProductModal('${p.id}')">
                        <div class='product-media'>
                            ${imageHtml}
                            ${secondaryImageUrl ? `<img class='product-image product-image-secondary' src='${secondaryImageUrl}' alt='' loading='lazy' decoding='async'>` : ''}
                            <div class='product-card-badges'>${productBadges}</div>
                            <button type='button' class='product-card-quick' aria-label='Ver ${productName}' onclick=\"event.stopPropagation(); openProductModal('${p.id}')\">
                                <svg viewBox='0 0 24 24' aria-hidden='true'><path d='M12 5v14M5 12h14'/></svg>
                            </button>
                        </div>
                        <div class='product-info'>
                            ${productCategory ? `<span class='product-card-category'>${productCategory}</span>` : ''}
                            <h3 class='product-name'>${productName}</h3>
                            ${productDescription ? `<p class='product-description'>${productDescription}</p>` : ''}
                            <div class='product-pricing'>
                                <span class='product-price'>${priceText}</span>
                                ${installmentText ? `<span class='product-installment'>${installmentText}</span>` : ''}
                                ${pixText ? `<span class='product-pix'>${pixText}</span>` : ''}
                            </div>
                            ${(availabilityText || productOptionText) ? `<div class='product-commerce-meta'>
                                ${availabilityText ? `<span class='product-availability${isLowStock ? ' is-low' : ''}${isSoldOut ? ' is-out' : ''}'><i></i>${availabilityText}</span>` : ''}
                                ${productOptionText ? `<span class='product-options-hint'>${productOptionText}</span>` : ''}
                            </div>` : ''}
                            <div class='product-footer'>
                                <button class='add-to-cart-quick' onclick=\"event.stopPropagation(); openProductModal('${p.id}')\">
                                    <span>Ver produto</span>
                                    <svg viewBox='0 0 24 24' aria-hidden='true'><path d='m9 6 6 6-6 6'/></svg>
                                </button>
                            </div>
                        </div>
                    </article>`;
                }
                function productImagePlaceholderMarkup(){
                    return `<svg viewBox='0 0 48 48'><rect x='7' y='9' width='34' height='30' rx='4'/><circle cx='18' cy='20' r='3'/><path d='m11 34 9-9 6 6 4-4 7 7'/></svg><span>Imagem indisponível</span>`;
                }
                function renderProducts(list){
                    const ordered = sortProductsForDisplay(list);
                    const countEl = document.getElementById('products-result-count');
                    if (countEl) countEl.textContent = `${ordered.length} ${ordered.length === 1 ? 'produto encontrado' : 'produtos encontrados'}`;
                    const mastheadCount = document.getElementById('catalog-masthead-count');
                    if (mastheadCount) mastheadCount.textContent = `${ordered.length} ${ordered.length === 1 ? 'item disponível' : 'itens disponíveis'}`;
                    if (!ordered.length) {
                        productsGrid.innerHTML = `
                            <div class='products-empty'>
                                <div>${productImagePlaceholderMarkup()}</div>
                                <h3>Nenhum produto encontrado</h3>
                                <p>Tente outro termo ou selecione uma categoria diferente.</p>
                            </div>
                        `;
                        return;
                    }
                    productsGrid.innerHTML = ordered.map(buildProductCardHTML).join('');
                }
                function buildEditorialTileHTML(product, index){
                    const image = htmlEscape(product?.image || '');
                    const name = htmlEscape(product?.name || 'Produto');
                    const category = htmlEscape(product?.category_name || 'Seleção da loja');
                    const price = formatBRL(getProductDisplayPrice(product));
                    return `
                        <button class="editorial-tile editorial-tile--${index === 0 ? 'lead' : 'support'}" type="button" onclick="openProductModal('${htmlEscape(product.id)}')">
                            <span class="editorial-tile-media">
                                ${image
                                    ? `<img src="${image}" alt="" loading="lazy" decoding="async">`
                                    : `<span class="editorial-tile-placeholder">${productImagePlaceholderMarkup()}</span>`}
                            </span>
                            <span class="editorial-tile-shade" aria-hidden="true"></span>
                            <span class="editorial-tile-copy">
                                <small>${category}</small>
                                <strong>${name}</strong>
                                <span>${price} <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></span>
                            </span>
                        </button>
                    `;
                }
                function renderPremiumHomeSections(rawShowcaseConfig = null){
                    const featuredSection = document.getElementById('home-featured');
                    const featuredGrid = document.getElementById('home-featured-products');
                    const editorialSection = document.getElementById('editorial-showcase');
                    const editorialGrid = document.getElementById('editorial-grid');
                    const products = Array.isArray(state.products) ? state.products.filter(Boolean) : [];
                    const showcaseConfig = sanitizeProductShowcaseConfig(
                        rawShowcaseConfig || state.settings?.builder?.productShowcase || {}
                    );
                    if (featuredGrid) featuredGrid.innerHTML = '';
                    if (featuredSection) featuredSection.hidden = true;
                    if (editorialSection && editorialGrid) {
                        editorialSection.className = `editorial-showcase editorial-showcase--${showcaseConfig.layout}`;
                        editorialGrid.className = `editorial-grid editorial-grid--${showcaseConfig.layout}`;
                        if (!showcaseConfig.visible) {
                            editorialGrid.innerHTML = '';
                            editorialSection.hidden = true;
                            return;
                        }
                        const editorialProducts = showcaseConfig.layout === 'mosaic'
                            ? products.filter(product=>product.image).slice(0, Math.min(3, showcaseConfig.limit))
                            : products.slice(0, showcaseConfig.limit);
                        const hasEnoughProducts = showcaseConfig.layout === 'mosaic'
                            ? editorialProducts.length >= 2
                            : editorialProducts.length > 0;
                        if (!hasEnoughProducts) {
                            editorialGrid.innerHTML = '';
                            editorialSection.hidden = true;
                            return;
                        }
                        editorialGrid.innerHTML = showcaseConfig.layout === 'mosaic'
                            ? editorialProducts.map(buildEditorialTileHTML).join('')
                            : editorialProducts.map(buildProductCardHTML).join('');
                        editorialSection.hidden = false;
                    }
                }
                function renderCatalogMasthead(category = null){
                    const media = document.getElementById('catalog-masthead-media');
                    const count = document.getElementById('catalog-masthead-count');
                    const title = document.getElementById('catalog-masthead-title');
                    const description = document.getElementById('catalog-masthead-description');
                    if (title) title.textContent = category?.name || 'Encontre o produto ideal';
                    if (description) {
                        description.textContent = category?.name
                            ? `Explore os produtos da categoria ${category.name} e escolha a melhor opção para o seu pedido.`
                            : 'Explore todos os itens disponíveis e filtre por categoria, disponibilidade ou faixa de preço.';
                    }
                    if (count) {
                        const available = category?.id
                            ? state.products.filter(product=>String(product.category_id) === String(category.id))
                            : state.products;
                        count.textContent = `${available.length} ${available.length === 1 ? 'item disponível' : 'itens disponíveis'}`;
                    }
                    if (!media) return;
                    const visualProducts = state.products.filter(product=>product.image).slice(0, 2);
                    if (!visualProducts.length) {
                        media.innerHTML = `<div class="catalog-masthead-placeholder">${productImagePlaceholderMarkup()}</div>`;
                        return;
                    }
                    media.innerHTML = visualProducts.map((product, index)=>`
                        <span class="catalog-masthead-product catalog-masthead-product--${index + 1}">
                            <img src="${htmlEscape(product.image)}" alt="" loading="eager" decoding="async">
                        </span>
                    `).join('');
                }
                function renderRecentlyViewed(){
                    const section = document.getElementById('recently-viewed');
                    const grid = document.getElementById('recently-viewed-grid');
                    if (!section || !grid) return;
                    const products = getRecentlyViewedIds()
                        .map(id=>state.products.find(product=>String(product.id) === id))
                        .filter(Boolean)
                        .slice(0, 4);
                    if (!products.length) {
                        section.hidden = true;
                        grid.innerHTML = '';
                        return;
                    }
                    grid.innerHTML = products.map(buildProductCardHTML).join('');
                    section.hidden = false;
                }
                function normalizeCollectionIds(list){
                    if (!Array.isArray(list)) return [];
                    const seen = new Set();
                    const ids = [];
                    list.forEach(val => {
                        const id = String(val || '').trim();
                        if (!id || seen.has(id)) return;
                        seen.add(id);
                        ids.push(id);
                    });
                    return ids;
                }
                function normalizeCollectionEntry(raw = {}){
                    return {
                        id: raw.id ? String(raw.id) : '',
                        title: (raw.title || '').toString().trim() || 'Coleção',
                        subtitle: (raw.subtitle || '').toString().trim(),
                        productIds: Array.isArray(raw.productIds) ? raw.productIds.map(pid => String(pid)) : [],
                        dynamic: raw.dynamic === true
                    };
                }
                function getBestSellerScore(product = {}){
                    const candidates = [
                        product.salesCount,
                        product.sales_count,
                        product.soldCount,
                        product.sold_count,
                        product.totalSold,
                        product.total_sold,
                        product.quantitySold,
                        product.quantity_sold,
                        product.unitsSold,
                        product.units_sold
                    ];
                    const score = candidates
                        .map(value => Number(value))
                        .find(value => Number.isFinite(value) && value >= 0);
                    return score ?? 0;
                }
                function getBestSellerProducts(limit = 8){
                    return state.products
                        .map((product, index) => ({ product, index, score: getBestSellerScore(product) }))
                        .sort((left, right) => (right.score - left.score) || (left.index - right.index))
                        .slice(0, limit)
                        .map(entry => entry.product);
                }
                function ensureCollectionsContainer(){
                    let container = document.getElementById('collections-sections');
                    if (container) return container;
                    container = document.createElement('div');
                    container.id = 'collections-sections';
                    container.className = 'collections-section-group';
                    const categoriesEl = document.querySelector('.categories');
                    const productsEl = document.querySelector('.products-section');
                    const parent = document.querySelector('.page-wrapper') || document.body;
                    if (productsEl && productsEl.parentNode) {
                        productsEl.insertAdjacentElement('afterend', container);
                    } else if (categoriesEl && categoriesEl.parentNode) {
                        categoriesEl.insertAdjacentElement('afterend', container);
                    } else {
                        parent.appendChild(container);
                    }
                    return container;
                }
                function buildCollectionSectionHTML(collection, productsById){
                    const items = collection.id === BEST_SELLERS_COLLECTION_ID
                        ? getBestSellerProducts(8)
                        : (collection.productIds || [])
                            .map(id => productsById.get(String(id)))
                            .filter(Boolean);
                    const gridContent = items.length
                        ? items.map(buildProductCardHTML).join('')
                        : `<div class="collection-empty">Nenhum produto nesta coleção.</div>`;
                    return `
                        <section class="products-section collection-section" data-collection-id="${collection.id}">
                            <div class="section-header">
                                <div>
                                    <h2 class="section-title">${collection.title}</h2>
                                    ${collection.subtitle ? `<p class="collection-subtitle">${collection.subtitle}</p>` : ''}
                                </div>
                            </div>
                            <div class="products-grid">${gridContent}</div>
                        </section>
                    `;
                }
                function renderCollectionsSections(rawIds){
                    const container = ensureCollectionsContainer();
                    const ids = normalizeCollectionIds(rawIds);
                    if (!ids.length) {
                        container.innerHTML = '';
                        container.style.display = 'none';
                        return;
                    }
                    const normalized = Array.isArray(state.collections)
                        ? state.collections.map(normalizeCollectionEntry)
                        : [];
                    const collectionsById = new Map(normalized.map(c => [c.id, c]));
                    const productsById = new Map(state.products.map(p => [String(p.id), p]));
                    const sections = ids.map(id => {
                        const collection = id === BEST_SELLERS_COLLECTION_ID
                            ? BEST_SELLERS_COLLECTION
                            : collectionsById.get(id);
                        if (!collection) return '';
                        return buildCollectionSectionHTML(collection, productsById);
                    }).filter(Boolean);
                    if (!sections.length) {
                        container.innerHTML = '';
                        container.style.display = 'none';
                        return;
                    }
                    container.style.display = '';
                    container.innerHTML = sections.join('');
                }
                // CEP helpers (ViaCEP)
                state.cepData = null;
                let lastCepSearched = '';
                function normalizeCEP(v){ return (v||'').replace(/\D/g,'').slice(0,8); }
                async function lookupCEP(cepDigits){
                    if (!cepDigits || cepDigits.length!==8) return null;
                    try{ const r= await fetch(`https://viacep.com.br/ws/${cepDigits}/json/`); const d = await r.json(); if (d && !d.erro){ return d; } }catch(e){ }
                    return null;
                }
                function updateCepResult(d){ const el=document.getElementById('cep-result'); if (!el) return; if (!d){ el.textContent=''; return; } const line = `${d.logradouro||''}${d.bairro? ', '+d.bairro:''} — ${d.localidade||''}/${d.uf||''}`; el.textContent = line.trim(); }
                function fillAddressInputs(d){ if(!d) return; const s=document.getElementById('address-street'); const b=document.getElementById('address-neighborhood'); const c=document.getElementById('address-city'); const u=document.getElementById('address-uf'); if (s && !s.value) s.value = d.logradouro || ''; if (b && !b.value) b.value = d.bairro || ''; if (c && !c.value) c.value = d.localidade || ''; if (u && !u.value) u.value = (d.uf||'').toUpperCase(); }
                function bindCepHandlers(){ const cepEl=document.getElementById('cep'); if(!cepEl) return; cepEl.addEventListener('blur', async ()=>{ const digits=normalizeCEP(cepEl.value); if (digits.length===8){ const d= await lookupCEP(digits); state.cepData = d; updateCepResult(d); fillAddressInputs(d); if(!d) showToast('CEP não encontrado.'); renderOrFetchShippingOptions(digits); } }); cepEl.addEventListener('input', async ()=>{ const digits=normalizeCEP(cepEl.value); if (digits.length===8 && digits!==lastCepSearched){ lastCepSearched = digits; const d= await lookupCEP(digits); state.cepData = d; updateCepResult(d); fillAddressInputs(d); if(!d) showToast('CEP não encontrado.'); renderOrFetchShippingOptions(digits); } }); const uf=document.getElementById('address-uf'); if (uf){ uf.addEventListener('input', ()=>{ uf.value = (uf.value||'').toUpperCase().slice(0,2); }); } }
                async function composeDeliveryAddress(validate){ const isDelivery=(document.getElementById('delivery-type')?.value||'delivery')==='delivery'; if (!isDelivery) return 'Retirada'; const cepEl=document.getElementById('cep'); const numEl=document.getElementById('address-number'); const compEl=document.getElementById('address-complement'); const streetEl=document.getElementById('address-street'); const neighEl=document.getElementById('address-neighborhood'); const cityEl=document.getElementById('address-city'); const ufEl=document.getElementById('address-uf'); const digits = normalizeCEP(cepEl?.value||''); if (validate && digits.length!==8){ showToast('Informe um CEP válido.'); cepEl?.focus(); return null; } let data = state.cepData; if (!data && digits.length===8){ data = await lookupCEP(digits); state.cepData = data; updateCepResult(data); } if (validate && !data){ showToast('CEP não encontrado.'); cepEl?.focus(); return null; } const street=(streetEl?.value||data?.logradouro||'').trim(); const neigh=(neighEl?.value||data?.bairro||'').trim(); const city=(cityEl?.value||data?.localidade||'').trim(); const uf=(ufEl?.value||data?.uf||'').toUpperCase().trim(); const num = (numEl?.value||'').trim(); if (validate && !street){ showToast('Informe o logradouro.'); streetEl?.focus(); return null; } if (validate && !num){ showToast('Informe o número.'); numEl?.focus(); return null; } if (validate && (!city || !uf)){ showToast('Informe cidade e UF.'); (city? ufEl: cityEl)?.focus(); return null; } const comp = (compEl?.value||'').trim(); const parts = [ street, num, comp? `(${comp})`: '', neigh? `- ${neigh}`: '', city && uf ? `${city}/${uf}`: '' ].filter(Boolean); const cepMask = digits? `${digits.slice(0,5)}-${digits.slice(5)}`: ''; return `${parts.join(' ')}${cepMask? ` - CEP: ${cepMask}`:''}`.trim(); }

                // ===== Correios REST (frete/prazo) =====
                state.shipping = { options: [], selected: null };
                const CORREIOS_API = (window.CORREIOS_API || 'https://ws.correios.com.br/calculador/CalcPrecoPrazo.aspx');
                // Proxy padrão apontando para a API pública; se vier um caminho relativo, usa a base configurada
                const CORREIOS_PROXY_RAW = (window.CORREIOS_PROXY || `${window.PDV_CONFIG.apiBase}/public/correios/calcpreco`);
                const CORREIOS_PROXY = CORREIOS_PROXY_RAW.startsWith('/') ? `${window.PDV_CONFIG.apiBase}${CORREIOS_PROXY_RAW}` : CORREIOS_PROXY_RAW;
                function parseMoney(v){ if (typeof v==='number') return v; const s=String(v||'').trim(); if (!s) return 0; const n=s.replace(/[^\d,\.]/g,'').replace(/\.(?=\d{3,})/g,'').replace(',', '.'); const f=parseFloat(n); return isNaN(f)?0:f; }
                function estimatePackage(){
                    // Soma pesos; usa defaults se não existir
                    let weightKg = 0;
                    state.cart.forEach(it=>{ const w = Number(it.weight || it.productWeight || 0.3); weightKg += w * (it.quantity||1); });
                    // Dimensões mínimas exigidas pelos Correios (em cm)
                    const dims = { comprimento: 20, largura: 15, altura: 10 }; // valores padrão
                    return { weightKg: Math.max(0.3, +weightKg.toFixed(2)), ...dims };
                }
                function estimateProductPackage(product, quantity){
                    if (!product) return estimatePackage();
                    const qtyVal = Math.max(1, Number(quantity)||1);
                    const baseWeight = Number(product.weight || product.productWeight || 0.3);
                    const weight = Math.max(0.3, +(Math.max(0.3, baseWeight) * qtyVal).toFixed(2));
                    const comprimento = Math.max(16, Number(product.length || product.comprimento || 20) || 20);
                    const largura = Math.max(11, Number(product.width || product.largura || 15) || 15);
                    const altura = Math.max(2, Number(product.height || product.altura || 10) || 10);
                    return { weightKg: weight, comprimento, largura, altura };
                }
                // Helper de fetch com timeout (evita ficar "Calculando" para sempre)
                async function fetchJsonWithTimeout(url, ms){
                    const ctrl = (typeof AbortController!== 'undefined') ? new AbortController() : null;
                    const timer = ms ? setTimeout(()=>{ try{ ctrl?.abort(); }catch(e){} }, ms) : null;
                    try {
                        const resp = await fetch(url, { headers: { 'Accept': 'application/json' }, signal: ctrl?.signal });
                        const data = await resp.json().catch(()=>null);
                        return { ok: resp.ok, data };
                    } catch(e){
                        return { ok:false, data:null };
                    } finally { if (timer) clearTimeout(timer); }
                }
                async function fetchShippingQuotes(destCep, packageInfo){
                    const dest = (destCep||'').replace(/\D/g,'').slice(0,8);
                    if (!dest || dest.length!==8) throw new Error('INVALID_DEST_CEP');
                    const origin = (state.originCep || '').replace(/\D/g,'').slice(0,8);
                    if (!origin || origin.length!==8){
                        const err = new Error('ORIGIN_CEP_NOT_CONFIGURED');
                        throw err;
                    }
                    const pkg = packageInfo || estimatePackage();
                    const weightKg = Math.max(0.3, Number(pkg.weightKg || pkg.weight || 0.3));
                    const comprimento = Math.max(16, Number(pkg.comprimento || pkg.length || 20) || 20);
                    const largura = Math.max(11, Number(pkg.largura || pkg.width || 15) || 15);
                    const altura = Math.max(2, Number(pkg.altura || pkg.height || 10) || 10);
                    const services = [ { code: '04014', name: 'SEDEX' }, { code: '04510', name: 'PAC' } ];
                    const opts = [];
                    const TIMEOUT = window.CORREIOS_TIMEOUT_MS || 15000;
                    for (const s of services){
                        const params = new URLSearchParams({
                            nCdEmpresa: '',
                            sDsSenha: '',
                            nCdServico: s.code,
                            sCepOrigem: origin,
                            sCepDestino: dest,
                            nVlPeso: String(weightKg.toFixed(2)).replace('.', ','),
                            nCdFormato: '1',
                            nVlComprimento: String(comprimento),
                            nVlAltura: String(altura),
                            nVlLargura: String(largura),
                            nVlDiametro: '0',
                            sCdMaoPropria: 'N',
                            nVlValorDeclarado: '0',
                            sCdAvisoRecebimento: 'N',
                            StrRetorno: 'json'
                        });
                        const base = CORREIOS_PROXY ? CORREIOS_PROXY.replace(/\/$/, '') : CORREIOS_API;
                        const url = `${base}?${params.toString()}`;
                        try {
                            const { ok, data } = await fetchJsonWithTimeout(url, TIMEOUT);
                            if (!ok || !data) continue;
                            const list = data?.Servicos?.cServico || data?.cServico || [];
                            const arr = Array.isArray(list) ? list : [list];
                            const item = arr && arr[0] ? arr[0] : null;
                            if (item && String(item.Erro||'0') === '0'){
                                const price = parseMoney(item.Valor);
                                const prazo = Number(item.PrazoEntrega || 0) || 0;
                                if (price>0){ opts.push({ code: s.code, name: s.name, price, prazo }); }
                            }
                        } catch(_){
                            // Silencia erro individual; tentará próximo serviço
                        }
                    }
                    opts.sort((a,b)=> a.price-b.price);
                    return opts;
                }

                async function renderOrFetchShippingOptions(destCep, subtotal){
                    const box = document.getElementById('shipping-options'); if (!box) return;
                    box.innerHTML = `<div style='font-size:12px;color:var(--text-secondary);'>Calculando frete...</div>`;
                    try{
                        const opts = await fetchShippingQuotes(destCep);
                        if (!opts.length){ box.innerHTML = `<div style='font-size:12px;color:var(--text-secondary);'>Frete indisponível para o CEP informado.</div>`; state.shipping={options:[],selected:null}; renderCheckoutSummary(); return; }
                        state.shipping.options = opts;
                        state.shipping.selected = opts[0];
                        box.innerHTML = opts.map((o,i)=>`<label style='display:flex;justify-content:space-between;align-items:center;gap:8px;border:1px solid var(--border-color);border-radius:10px;padding:10px;margin-top:6px;cursor:pointer;'>
                            <span style='display:flex;align-items:center;gap:8px;'>
                                <input type='radio' name='shipping' value='${o.code}' ${i===0?'checked':''}>
                                ${o.name} <small style='color:var(--text-secondary)'>(${o.prazo||'-'} dia(s))</small>
                            </span>
                            <strong>${formatBRL(o.price)}</strong>
                        </label>`).join('');
                        box.querySelectorAll("input[name='shipping']").forEach(inp=>{
                            inp.addEventListener('change', ()=>{
                                const sel = state.shipping.options.find(x=> x.code===inp.value);
                                state.shipping.selected = sel || null;
                                updateSummaryTotals();
                            });
                        });
                        updateSummaryTotals();
                    } catch(e){
                        console.warn('Correios: erro ao calcular frete', e);
                        if (e && e.message === 'ORIGIN_CEP_NOT_CONFIGURED'){
                            box.innerHTML = `<div style='font-size:12px;color:var(--text-secondary);'>Configure o CEP de origem para calcular o frete.</div>`;
                        } else {
                            box.innerHTML = `<div style='font-size:12px;color:var(--text-secondary);'>Erro ao calcular frete. <button id="retry-shipping" style="margin-left:8px;border:none;background:#111827;color:#fff;border-radius:8px;padding:6px 10px;cursor:pointer;">Tentar novamente</button></div>`;
                            document.getElementById('retry-shipping')?.addEventListener('click', ()=> renderOrFetchShippingOptions(destCep, subtotal));
                        }
                    }
                }

                async function simulateProductShipping(){
                    const input = document.getElementById('simulator-cep-input');
                    const info = document.getElementById('simulator-shipping-info');
                    if (!input || !info) return;
                    const digits = normalizeCEP(input.value);
                    if (digits.length!==8){
                        info.textContent = 'Informe um CEP válido para calcular o frete.';
                        return;
                    }
                    info.textContent = 'Calculando frete...';
                    try{
                        const pkg = current ? estimateProductPackage(current, qty) : null;
                        const viaCepData = await lookupCEP(digits);
                        if (!viaCepData){
                            info.textContent = 'CEP não encontrado.';
                            return;
                        }
                        const addressLine = `${viaCepData.logradouro || ''}${viaCepData.bairro ? ` - ${viaCepData.bairro}` : ''}${viaCepData.localidade ? ` • ${viaCepData.localidade}/${viaCepData.uf||''}` : ''}`.trim();
                        const prazoTxt = '8 - 11 dias úteis';
                        info.innerHTML = `${addressLine ? `<div class='simulator-address'>${addressLine}</div>` : ''}<div><strong>Frete grátis</strong> • ${prazoTxt}</div>`;
                    } catch(err){
                        info.textContent = 'Não foi possível buscar o CEP. Tente novamente.';
                    }
                }
                function updateSummaryTotals(){
                    const dest = normalizeCEP(document.getElementById('cep')?.value||'');
                    const isDelivery = (document.getElementById('delivery-type')?.value||'delivery')==='delivery';
                    // Recalcula subtotal com base no cart atual
                    let subtotal = 0; state.cart.forEach(it=> subtotal += it.itemTotalPrice);
                    const discount = state.coupon ? Math.round(subtotal * (state.coupon.percent/100)) : 0;
                    const shipping = isDelivery ? (state.shipping?.selected || null) : null;
                    const deliveryFee = isDelivery ? (shipping?.price || state.settings.values?.deliveryFee || 0) : 0;
                    const total = subtotal - discount + deliveryFee;
                    const ss = document.getElementById('summary-subtotal-value'); if (ss) ss.textContent = formatBRL(subtotal);
                    const sd = document.getElementById('summary-discount-value'); if (sd) sd.textContent = `- ${formatBRL(discount)}`;
                    const se = document.getElementById('summary-delivery-value'); if (se) se.textContent = formatBRL(deliveryFee);
                    const st = document.getElementById('summary-total-value'); if (st) st.textContent = formatBRL(total);
                }

                // Detail modal
let current=null, qty=1, selectedAddons={};
let productOpenedFromRouting=false;
let routingInitialized=false;
const productReviewsCache = new Map();
const PRODUCT_REVIEWS_CACHE_MS = 60000;
let productReviewsAuthListenerBound = false;
                function cssEscape(s){ return String(s).replace(/[^a-zA-Z0-9_-]/g,'_'); }
                function htmlEscape(s){ return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
                function getProductReviewsConfig(){
                    return sanitizeProductReviewsConfig(state.settings?.builder?.productReviews || {});
                }
                function reviewStarsHTML(value, label){
                    const numeric = Math.max(0, Math.min(5, Number(value) || 0));
                    const width = `${(numeric / 5) * 100}%`;
                    return `
                        <span class="review-stars" role="img" aria-label="${htmlEscape(label || `${numeric.toFixed(1)} de 5 estrelas`)}">
                            <span class="review-stars-base" aria-hidden="true">★★★★★</span>
                            <span class="review-stars-fill" aria-hidden="true" style="width:${width}">★★★★★</span>
                        </span>
                    `;
                }
                function reviewDateLabel(value){
                    const date = value ? new Date(value) : null;
                    if (!date || Number.isNaN(date.getTime())) return '';
                    return new Intl.DateTimeFormat('pt-BR', {
                        day: '2-digit',
                        month: 'long',
                        year: 'numeric'
                    }).format(date);
                }
                function renderProductReviewsSection(product){
                    const config = getProductReviewsConfig();
                    if (!config.enabled) return '';
                    return `
                        <section class="product-reviews-section" id="product-reviews" data-product-id="${htmlEscape(product.id)}">
                            <div class="product-reviews-heading">
                                <div>
                                    <p class="section-eyebrow">Experiências reais</p>
                                    <h2>Avaliações deste produto</h2>
                                </div>
                                <span class="product-reviews-policy">Uma avaliação por cliente</span>
                            </div>
                            <div class="product-reviews-layout">
                                <aside class="product-reviews-summary" id="product-reviews-summary" aria-live="polite">
                                    <div class="reviews-loading-block"></div>
                                </aside>
                                <div class="product-reviews-content">
                                    <div id="product-review-compose" class="product-review-compose"></div>
                                    <div id="product-reviews-list" class="product-reviews-list" aria-live="polite">
                                        <div class="review-list-loading"><i></i><i></i><i></i></div>
                                    </div>
                                </div>
                            </div>
                        </section>
                    `;
                }
                function renderReviewComposer(product, config){
                    const container = document.getElementById('product-review-compose');
                    if (!container) return;
                    const user = auth.currentUser;
                    if (!user){
                        container.innerHTML = `
                            <div class="review-login-card">
                                <div>
                                    <strong>Já comprou este produto?</strong>
                                    <p>Entre na sua conta para deixar uma nota.</p>
                                </div>
                                <button type="button" class="review-login-button">Entrar para avaliar</button>
                            </div>
                        `;
                        container.querySelector('.review-login-button')?.addEventListener('click', ()=>{
                            document.getElementById('auth-modal')?.classList.add('active');
                        });
                        return;
                    }
                    container.innerHTML = `
                        <form class="product-review-form" id="product-review-form">
                            <div class="product-review-form-copy">
                                <strong>Conte como foi sua experiência</strong>
                                <p>Sua nova avaliação substitui a anterior neste produto.</p>
                            </div>
                            <fieldset class="review-rating-fieldset">
                                <legend>Sua nota</legend>
                                <div class="review-rating-input" role="radiogroup" aria-label="Escolha de 1 a 5 estrelas">
                                    ${[1,2,3,4,5].map(value=>`<button type="button" data-review-value="${value}" role="radio" aria-checked="false" aria-label="${value} ${value === 1 ? 'estrela' : 'estrelas'}">★</button>`).join('')}
                                </div>
                            </fieldset>
                            ${config.allowComments ? `
                                <label class="review-comment-field">
                                    <span>Comentário <small>opcional</small></span>
                                    <textarea id="product-review-comment" maxlength="1200" rows="4" placeholder="O que você mais gostou?"></textarea>
                                    <small><span id="product-review-comment-count">0</span>/1200</small>
                                </label>
                            ` : ''}
                            <div class="product-review-form-actions">
                                <span id="product-review-feedback" role="status"></span>
                                <button type="submit" class="product-review-submit" disabled>Publicar avaliação</button>
                            </div>
                        </form>
                    `;
                    const form = container.querySelector('#product-review-form');
                    const stars = Array.from(container.querySelectorAll('[data-review-value]'));
                    const submit = container.querySelector('.product-review-submit');
                    const comment = container.querySelector('#product-review-comment');
                    const commentCount = container.querySelector('#product-review-comment-count');
                    let selectedRating = 0;
                    const paintStars = value => {
                        stars.forEach(button=>{
                            const active = Number(button.dataset.reviewValue) <= value;
                            button.classList.toggle('active', active);
                            button.setAttribute('aria-checked', Number(button.dataset.reviewValue) === value ? 'true' : 'false');
                        });
                    };
                    stars.forEach(button=>{
                        button.addEventListener('mouseenter', ()=> paintStars(Number(button.dataset.reviewValue)));
                        button.addEventListener('focus', ()=> paintStars(Number(button.dataset.reviewValue)));
                        button.addEventListener('click', ()=>{
                            selectedRating = Number(button.dataset.reviewValue);
                            paintStars(selectedRating);
                            if (submit) submit.disabled = false;
                        });
                    });
                    container.querySelector('.review-rating-input')?.addEventListener('mouseleave', ()=> paintStars(selectedRating));
                    comment?.addEventListener('input', ()=>{
                        if (commentCount) commentCount.textContent = String(comment.value.length);
                    });
                    form?.addEventListener('submit', async event=>{
                        event.preventDefault();
                        const feedback = container.querySelector('#product-review-feedback');
                        const activeUser = auth.currentUser;
                        if (!activeUser){
                            document.getElementById('auth-modal')?.classList.add('active');
                            return;
                        }
                        if (!selectedRating){
                            if (feedback) feedback.textContent = 'Escolha uma nota de 1 a 5.';
                            return;
                        }
                        if (submit) {
                            submit.disabled = true;
                            submit.textContent = 'Publicando...';
                        }
                        if (feedback) feedback.textContent = '';
                        try {
                            const token = await activeUser.getIdToken();
                            const response = await fetch(`${window.PDV_CONFIG.apiBase}/ratings`, {
                                method: 'POST',
                                headers: {
                                    'Content-Type': 'application/json',
                                    'Authorization': `Bearer ${token}`
                                },
                                body: JSON.stringify({
                                    ownerId: state.ownerId,
                                    productId: String(product.id),
                                    productName: product.name || '',
                                    rating: selectedRating,
                                    comment: config.allowComments ? (comment?.value || '').trim() : null
                                })
                            });
                            const payload = await response.json().catch(()=>({}));
                            if (!response.ok) throw new Error(payload.error || 'Não foi possível publicar a avaliação.');
                            productReviewsCache.delete(String(product.id));
                            showToast('Avaliação publicada com sucesso.');
                            await loadProductReviews(product, { force: true });
                        } catch (error) {
                            if (feedback) feedback.textContent = error.message || 'Erro ao publicar avaliação.';
                            if (submit) submit.disabled = false;
                        } finally {
                            if (submit && document.body.contains(submit)) submit.textContent = 'Publicar avaliação';
                        }
                    });
                }
                function renderProductReviewsFeed(product, feed){
                    const config = getProductReviewsConfig();
                    const summary = feed?.summary || {};
                    const ratings = Array.isArray(feed?.ratings) ? feed.ratings : [];
                    const count = Math.max(0, Number(summary.count) || 0);
                    const average = count ? Math.max(0, Math.min(5, Number(summary.average) || 0)) : 0;
                    const distribution = summary.distribution || {};
                    const summaryContainer = document.getElementById('product-reviews-summary');
                    if (summaryContainer){
                        summaryContainer.innerHTML = `
                            <div class="product-reviews-score">
                                <strong>${count ? average.toFixed(1).replace('.', ',') : '—'}</strong>
                                <div>
                                    ${reviewStarsHTML(average, count ? `${average.toFixed(1)} de 5 estrelas` : 'Ainda sem avaliações')}
                                    <span>${count} ${count === 1 ? 'avaliação' : 'avaliações'}</span>
                                </div>
                            </div>
                            <div class="product-reviews-distribution">
                                ${[5,4,3,2,1].map(value=>{
                                    const amount = Math.max(0, Number(distribution[String(value)]) || 0);
                                    const percent = count ? Math.round((amount / count) * 100) : 0;
                                    return `
                                        <div class="review-distribution-row">
                                            <span>${value} ★</span>
                                            <i><b style="width:${percent}%"></b></i>
                                            <small>${amount}</small>
                                        </div>
                                    `;
                                }).join('')}
                            </div>
                        `;
                    }
                    renderReviewComposer(product, config);
                    const list = document.getElementById('product-reviews-list');
                    if (!list) return;
                    if (!ratings.length){
                        list.innerHTML = `
                            <div class="product-reviews-empty">
                                <span aria-hidden="true">☆</span>
                                <strong>Este produto ainda não foi avaliado</strong>
                                <p>Seja a primeira pessoa a compartilhar sua experiência.</p>
                            </div>
                        `;
                        return;
                    }
                    list.innerHTML = `
                        <div class="product-reviews-list-heading">
                            <strong>Avaliações mais recentes</strong>
                            <span>Exibindo até ${config.visibleCount}</span>
                        </div>
                        ${ratings.map(item=>{
                            const rating = Math.max(1, Math.min(5, Number(item.rating) || 0));
                            const date = reviewDateLabel(item.updatedAt || item.createdAt);
                            return `
                                <article class="product-review-card">
                                    <div class="product-review-card-head">
                                        <div>
                                            ${reviewStarsHTML(rating, `${rating} de 5 estrelas`)}
                                            <strong>Cliente da loja</strong>
                                        </div>
                                        ${date ? `<time>${htmlEscape(date)}</time>` : ''}
                                    </div>
                                    <p>${item.comment ? htmlEscape(item.comment) : 'Avaliação enviada sem comentário.'}</p>
                                </article>
                            `;
                        }).join('')}
                    `;
                }
                async function loadProductReviews(product, options={}){
                    const section = document.getElementById('product-reviews');
                    const config = getProductReviewsConfig();
                    if (!section || !config.enabled || !state.ownerId || !product?.id) return;
                    const cacheKey = String(product.id);
                    const cached = productReviewsCache.get(cacheKey);
                    if (!options.force && cached && (Date.now() - cached.savedAt) < PRODUCT_REVIEWS_CACHE_MS){
                        renderProductReviewsFeed(product, cached.feed);
                        return;
                    }
                    try {
                        const params = new URLSearchParams({
                            productId: String(product.id),
                            limit: String(config.visibleCount)
                        });
                        const response = await fetch(`${window.PDV_CONFIG.apiBase}/public/ratings/${encodeURIComponent(state.ownerId)}?${params}`);
                        const feed = await response.json().catch(()=>({}));
                        if (!response.ok) throw new Error(feed.error || 'Não foi possível carregar as avaliações.');
                        productReviewsCache.set(cacheKey, { savedAt: Date.now(), feed });
                        if (current?.id === product.id) renderProductReviewsFeed(product, feed);
                    } catch (error) {
                        const list = document.getElementById('product-reviews-list');
                        if (list) list.innerHTML = `<div class="product-reviews-error">${htmlEscape(error.message || 'Não foi possível carregar as avaliações.')}</div>`;
                        renderReviewComposer(product, config);
                    }
                }
                function bindProductReviews(product){
                    if (!document.getElementById('product-reviews')) return;
                    loadProductReviews(product);
                    if (!productReviewsAuthListenerBound){
                        productReviewsAuthListenerBound = true;
                        auth.onAuthStateChanged(()=>{
                            if (current && document.getElementById('product-reviews')) {
                                const cached = productReviewsCache.get(String(current.id));
                                if (cached) renderProductReviewsFeed(current, cached.feed);
                                else loadProductReviews(current);
                            }
                        });
                    }
                }
                function applyProductReviewsFromBuilder(config){
                    if (!state.settings) state.settings = {};
                    if (!state.settings.builder) state.settings.builder = {};
                    state.settings.builder.productReviews = sanitizeProductReviewsConfig(config || {});
                    if (!current || !document.body.classList.contains('product-page-mode')) return;
                    const scrollTop = window.scrollY;
                    openProductDetailModal(current.id, { skipHistory: true });
                    requestAnimationFrame(()=>window.scrollTo({ top: scrollTop, behavior: 'auto' }));
                }
function slugifyString(value){
                    return String(value||'')
                        .normalize('NFD').replace(/[\u0300-\u036f]/g,'')
                        .toLowerCase()
                        .replace(/[^a-z0-9]+/g,'-')
                        .replace(/^-+|-+$/g,'');
                }
                function buildCategoryEntries(){
                    const uniq = new Map();
                    state.products.forEach(p=>{ if(p.category_id && p.category_name) uniq.set(String(p.category_id), String(p.category_name)); });
                    const used = new Set();
                    const entries = [];
                    uniq.forEach((name,id)=>{
                        let slug = slugifyString(name || id);
                        if (!slug || used.has(slug)) slug = slugifyString(id || name);
                        if (!slug || used.has(slug)) return;
                        used.add(slug);
                        entries.push({ id, name, slug });
                    });
                    return entries;
                }
                function resolveCategorySlug(categoryId, categoryName){
                    const idStr = categoryId == null ? '' : String(categoryId);
                    const entries = buildCategoryEntries();
                    let entry = entries.find(e=> String(e.id) === idStr);
                    if (!entry && categoryName) entry = entries.find(e=> e.name === categoryName);
                    return entry ? entry.slug : slugifyString(categoryName || idStr);
                }
                function resolveCategoryFromSlug(slug){
                    const safeSlug = slugifyString(slug);
                    if (!safeSlug) return null;
                    const entries = buildCategoryEntries();
                    return entries.find(e=> e.slug === safeSlug) || null;
                }
                function getProductSlug(product){
                    if (!product) return '';
                    if (product.slug) return slugifyString(product.slug);
                    if (product.permalink){
                        const pieces = String(product.permalink).split('/').filter(Boolean);
                        return slugifyString(pieces[pieces.length-1] || product.name || product.id);
                    }
                    return slugifyString(product.name || product.id);
                }
                function getSlugFromURL(){
                    const parts = window.location.pathname.split('/').filter(Boolean);
                    if (parts.length>=2 && parts[0]==='produtos'){
                        return decodeURIComponent(parts.slice(1).join('/'));
                    }
                    return null;
                }
                function getCategorySlugFromURL(){
                    const parts = window.location.pathname.split('/').filter(Boolean);
                    if (parts.length === 1 && parts[0] !== 'produtos'){
                        return decodeURIComponent(parts[0]);
                    }
                    return null;
                }
                function getCustomPageSlugFromURL(){
                    const params = new URLSearchParams(window.location.search || '');
                    const querySlug = params.get('page') || params.get('pagina');
                    if (querySlug) return querySlug;
                    const parts = window.location.pathname.split('/').filter(Boolean);
                    if (parts.length >= 2 && parts[0] === 'pagina') {
                        return decodeURIComponent(parts.slice(1).join('/'));
                    }
                    return '';
                }
                function normalizeCustomPage(entry = {}){
                    const title = typeof entry.title === 'string' ? entry.title.trim() : '';
                    const rawSlug = typeof entry.slug === 'string' ? entry.slug.trim() : (typeof entry.id === 'string' ? entry.id.trim() : '');
                    const slug = slugifyString(rawSlug || title);
                    if (!slug) return null;
                    return {
                        slug,
                        title,
                        favicon: typeof entry.favicon === 'string' ? entry.favicon.trim() : '',
                        html: typeof entry.html === 'string' ? entry.html : ''
                    };
                }
                function getCustomPages(){
                    if (!Array.isArray(state.settings?.pages)) return [];
                    return state.settings.pages.map(normalizeCustomPage).filter(Boolean);
                }
                function resolveCustomPage(slugValue){
                    const slug = slugifyString(slugValue || '');
                    if (!slug) return null;
                    const pages = getCustomPages();
                    return pages.find(page => slugifyString(page.slug || page.title) === slug) || null;
                }
                function setDocumentTitle(pageTitle = ''){
                    const baseTitle = storeTitle || defaultDocTitle;
                    if (pageTitle) {
                        document.title = `${pageTitle} | ${baseTitle}`;
                    } else {
                        document.title = baseTitle;
                    }
                }
                function applyCustomPage(page, options = {}){
                    if (!customPageSection || !customPageContent) return false;
                    const isMissing = !!options.missing;
                    const html = isMissing
                        ? `<div class="custom-page-empty">Página não encontrada.</div>`
                        : (page?.html || '');
                    currentCustomPageSlug = page?.slug || currentCustomPageSlug;
                    customPageContent.innerHTML = html;
                    customPageContent.style.position = 'relative';
                    const elements = customPageContent.querySelectorAll('.custom-page-block, .custom-page-media');
                    elements.forEach(wrapper => {
                        if (isBuilderPreview) ensureCustomPageMetadata(wrapper);
                        const posX = wrapper.dataset.builderPosX;
                        const posY = wrapper.dataset.builderPosY;
                        const hasPosition = posX !== undefined || posY !== undefined || wrapper.style.left || wrapper.style.top;
                        if (hasPosition) {
                            wrapper.classList.add('custom-page-positioned');
                            wrapper.style.position = 'absolute';
                            if (posX !== undefined && posX !== '') wrapper.style.left = `${parseFloat(posX)}px`;
                            if (posY !== undefined && posY !== '') wrapper.style.top = `${parseFloat(posY)}px`;
                        }
                        if (isBuilderPreview) {
                            enableCustomPageElementEditing(wrapper);
                            ensureCustomPageResizeHandle(wrapper);
                        }
                    });
                    if (customPageEmpty) {
                        customPageEmpty.style.display = (!isMissing && !html.trim()) ? 'block' : 'none';
                    }
                    if (pageFavicon) {
                        pageFavicon.setAttribute('href', page?.favicon || defaultFaviconHref || '');
                    }
                    customPageSection.hidden = false;
                    document.body.classList.add('custom-page-mode');
                    setDocumentTitle(isMissing ? 'Página não encontrada' : (page?.title || ''));
                    window.scrollTo({ top: 0, behavior: 'auto' });
                    if (isBuilderPreview) initCustomPageDrag();
                    syncCustomPageCanvasHeight();
                    return true;
                }
                function clearCustomPage(){
                    if (customPageSection) customPageSection.hidden = true;
                    if (customPageContent) customPageContent.innerHTML = '';
                    if (customPageEmpty) customPageEmpty.style.display = 'none';
                    document.body.classList.remove('custom-page-mode');
                    if (pageFavicon) {
                        pageFavicon.setAttribute('href', defaultFaviconHref || '');
                    }
                    currentCustomPageSlug = '';
                    setDocumentTitle('');
                }
                function normalizeInlineSize(value){
                    const raw = String(value || '').trim();
                    if (!raw) return '';
                    const numeric = raw.replace(/[^\d.]/g, '');
                    if (!numeric) return '';
                    if (/px$/i.test(raw)) return `${parseFloat(numeric)}px`;
                    if (/%$/.test(raw)) return `${parseFloat(numeric)}%`;
                    return `${parseFloat(numeric)}px`;
                }
                function buildCustomPageHtmlForSave(){
                    if (!customPageContent) return '';
                    const clone = customPageContent.cloneNode(true);
                    clone.querySelectorAll('[contenteditable]').forEach(el => el.removeAttribute('contenteditable'));
                    clone.querySelectorAll('[data-builder-editable]').forEach(el => el.removeAttribute('data-builder-editable'));
                    clone.querySelectorAll('.builder-resize-handle').forEach(el => el.remove());
                    clone.querySelectorAll('.builder-element-selected').forEach(el => el.classList.remove('builder-element-selected'));
                    return clone.innerHTML;
                }
                function notifyBuilderPageHtml(forceSlug = ''){
                    if (!isBuilderPreview || !customPageContent) return;
                    const slug = forceSlug || currentCustomPageSlug || getCustomPageSlugFromURL() || '';
                    if (!slug) return;
                    try {
                        window.parent?.postMessage({
                            type: 'builder-page-html',
                            slug,
                            html: buildCustomPageHtmlForSave()
                        }, '*');
                    } catch (_) { /* noop */ }
                }
                let pageHtmlSyncTimer = null;
                function schedulePageHtmlSync(){
                    if (!isBuilderPreview) return;
                    clearTimeout(pageHtmlSyncTimer);
                    pageHtmlSyncTimer = setTimeout(() => {
                        notifyBuilderPageHtml();
                    }, 400);
                }
                function resolveCustomPageWrapper(node){
                    if (!node) return null;
                    return node.closest('.custom-page-block, .custom-page-media');
                }
                function getCustomPageElementById(id){
                    if (!customPageContent || !id) return null;
                    const match = customPageContent.querySelector(`[data-builder-element-id="${id}"]`);
                    if (!match) return null;
                    return resolveCustomPageWrapper(match) || match;
                }
                function ensureCustomPageMetadata(wrapper){
                    if (!wrapper) return;
                    wrapper.classList.add('custom-page-item');
                    const innerWithData = wrapper.querySelector('[data-builder-element-type], [data-builder-text-type], [data-builder-text-size], [data-builder-image-width]');
                    if (innerWithData) {
                        if (!wrapper.dataset.builderElementType && innerWithData.dataset.builderElementType) {
                            wrapper.dataset.builderElementType = innerWithData.dataset.builderElementType;
                        }
                        if (!wrapper.dataset.builderTextType && innerWithData.dataset.builderTextType) {
                            wrapper.dataset.builderTextType = innerWithData.dataset.builderTextType;
                        }
                        if (!wrapper.dataset.builderTextSize && innerWithData.dataset.builderTextSize) {
                            wrapper.dataset.builderTextSize = innerWithData.dataset.builderTextSize;
                        }
                        if (!wrapper.dataset.builderImageWidth && innerWithData.dataset.builderImageWidth) {
                            wrapper.dataset.builderImageWidth = innerWithData.dataset.builderImageWidth;
                        }
                    }
                    if (!wrapper.dataset.builderElementId) {
                        const innerWithId = wrapper.querySelector('[data-builder-element-id]');
                        if (innerWithId?.dataset.builderElementId) {
                            wrapper.dataset.builderElementId = innerWithId.dataset.builderElementId;
                        }
                    }
                    if (!wrapper.dataset.builderElementId) {
                        wrapper.dataset.builderElementId = `el_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
                    }
                    if (!wrapper.dataset.builderElementType) {
                        wrapper.dataset.builderElementType = wrapper.classList.contains('custom-page-media') ? 'image' : 'text';
                    }
                    if (wrapper.dataset.builderElementType === 'text') {
                        const textEl = wrapper.querySelector('h1, h2, p');
                        if (textEl) {
                            if (!wrapper.dataset.builderTextType) {
                                const tag = textEl.tagName.toLowerCase();
                                wrapper.dataset.builderTextType = tag === 'h1' ? 'title' : tag === 'h2' ? 'subtitle' : 'text';
                            }
                            if (!wrapper.dataset.builderTextSize && textEl.style.fontSize) {
                                wrapper.dataset.builderTextSize = textEl.style.fontSize.replace('px', '');
                            }
                        }
                    } else if (wrapper.dataset.builderElementType === 'image') {
                        const img = wrapper.querySelector('img');
                        if (img && !wrapper.dataset.builderImageWidth && img.style.width) {
                            wrapper.dataset.builderImageWidth = img.style.width.replace('px', '');
                        }
                        if (img && wrapper.dataset.builderImageWidth && !wrapper.style.width) {
                            wrapper.style.width = normalizeInlineSize(wrapper.dataset.builderImageWidth) || '100%';
                            wrapper.style.maxWidth = '100%';
                            img.style.width = '100%';
                        }
                    }
                }
                function enableCustomPageElementEditing(wrapper){
                    if (!isBuilderPreview || !wrapper) return;
                    ensureCustomPageMetadata(wrapper);
                    const type = wrapper.dataset.builderElementType;
                    const target = type === 'text'
                        ? wrapper.querySelector('h1, h2, p')
                        : type === 'button'
                            ? wrapper.querySelector('a')
                            : null;
                    if (!target || target.dataset.builderEditable === '1') return;
                    target.contentEditable = 'true';
                    target.dataset.builderEditable = '1';
                    const sync = () => {
                        schedulePageHtmlSync();
                        selectCustomPageElement(wrapper);
                    };
                    target.addEventListener('input', sync);
                    target.addEventListener('blur', sync);
                }
                let customPageResizeState = null;
                let customPageResizeEventsBound = false;
                function ensureCustomPageResizeHandle(wrapper){
                    if (!isBuilderPreview || !wrapper || wrapper.querySelector(':scope > .builder-resize-handle')) return;
                    const handle = document.createElement('button');
                    handle.type = 'button';
                    handle.className = 'builder-resize-handle';
                    handle.setAttribute('aria-label', 'Redimensionar elemento');
                    handle.title = 'Arraste para redimensionar';
                    handle.addEventListener('mousedown', (event) => {
                        event.preventDefault();
                        event.stopPropagation();
                        const rect = wrapper.getBoundingClientRect();
                        customPageResizeState = {
                            wrapper,
                            type: wrapper.dataset.builderElementType || '',
                            startX: event.clientX,
                            startY: event.clientY,
                            startWidth: rect.width,
                            startHeight: rect.height
                        };
                        document.body.classList.add('custom-page-resizing');
                        selectCustomPageElement(wrapper);
                    });
                    wrapper.appendChild(handle);
                    if (customPageResizeEventsBound) return;
                    customPageResizeEventsBound = true;
                    document.addEventListener('mousemove', (event) => {
                        if (!customPageResizeState || !customPageContent) return;
                        event.preventDefault();
                        const { wrapper: target, type, startX, startY, startWidth, startHeight } = customPageResizeState;
                        if (type === 'spacer') {
                            const height = Math.max(8, Math.min(500, Math.round(startHeight + event.clientY - startY)));
                            target.style.height = `${height}px`;
                            target.dataset.builderSpacerHeight = height;
                        } else {
                            const containerRect = customPageContent.getBoundingClientRect();
                            const left = target.getBoundingClientRect().left - containerRect.left;
                            const maxWidth = Math.max(80, customPageContent.clientWidth - Math.max(0, left));
                            const width = Math.max(60, Math.min(maxWidth, Math.round(startWidth + event.clientX - startX)));
                            target.style.width = `${width}px`;
                            target.style.maxWidth = '100%';
                            if (type === 'text') target.dataset.builderTextWidth = `${width}px`;
                            if (type === 'image') target.dataset.builderImageWidth = `${width}px`;
                            if (type === 'button') {
                                target.dataset.builderButtonWidth = `${width}px`;
                                const link = target.querySelector('a');
                                if (link) link.style.width = '100%';
                            }
                            if (type === 'divider') target.dataset.builderDividerWidth = `${width}px`;
                        }
                        syncCustomPageCanvasHeight();
                    });
                    document.addEventListener('mouseup', () => {
                        if (!customPageResizeState) return;
                        const resized = customPageResizeState.wrapper;
                        customPageResizeState = null;
                        document.body.classList.remove('custom-page-resizing');
                        syncCustomPageCanvasHeight();
                        schedulePageHtmlSync();
                        selectCustomPageElement(resized);
                    });
                }
                let selectedCustomPageElement = null;
                function getCustomPageElementState(wrapper){
                    if (!wrapper) return null;
                    ensureCustomPageMetadata(wrapper);
                    const type = wrapper.dataset.builderElementType || '';
                    const element = {
                        id: wrapper.dataset.builderElementId || '',
                        type,
                        posX: wrapper.dataset.builderPosX || '',
                        posY: wrapper.dataset.builderPosY || '',
                        zIndex: wrapper.style.zIndex || '0',
                        opacity: wrapper.dataset.builderOpacity || Math.round((Number(wrapper.style.opacity) || 1) * 100),
                        rotation: wrapper.dataset.builderRotation || '0',
                        marginTop: wrapper.dataset.builderMarginTop || parseFloat(wrapper.style.marginTop || '') || 0,
                        marginBottom: wrapper.dataset.builderMarginBottom || parseFloat(wrapper.style.marginBottom || '') || 0
                    };
                    if (type === 'text') {
                        const textEl = wrapper.querySelector('h1, h2, p');
                        Object.assign(element, {
                            text: textEl?.textContent || '',
                            textType: wrapper.dataset.builderTextType || 'text',
                            textSize: wrapper.dataset.builderTextSize || '',
                            textAlign: wrapper.dataset.builderTextAlign || textEl?.style.textAlign || 'left',
                            textColor: wrapper.dataset.builderTextColor || textEl?.style.color || '#111827',
                            textWeight: wrapper.dataset.builderTextWeight || textEl?.style.fontWeight || '400',
                            textWidth: wrapper.dataset.builderTextWidth || wrapper.style.width || '100%',
                            textLineHeight: wrapper.dataset.builderTextLineHeight || textEl?.style.lineHeight || '1.4',
                            textLetterSpacing: wrapper.dataset.builderTextLetterSpacing || parseFloat(textEl?.style.letterSpacing || '') || 0
                        });
                    } else if (type === 'image') {
                        const img = wrapper.querySelector('img');
                        Object.assign(element, {
                            imageUrl: img?.getAttribute('src') || '',
                            imageWidth: wrapper.dataset.builderImageWidth || wrapper.style.width || '100%',
                            imageRadius: wrapper.dataset.builderImageRadius || parseFloat(img?.style.borderRadius || '') || 0,
                            imageAspect: wrapper.dataset.builderImageAspect || img?.style.aspectRatio || 'auto',
                            imageFit: wrapper.dataset.builderImageFit || img?.style.objectFit || 'cover',
                            imageAlt: img?.getAttribute('alt') || '',
                            imageBorderWidth: wrapper.dataset.builderImageBorderWidth || parseFloat(img?.style.borderWidth || '') || 0,
                            imageBorderColor: wrapper.dataset.builderImageBorderColor || '#d1d5db'
                        });
                    } else if (type === 'button') {
                        const link = wrapper.querySelector('a');
                        Object.assign(element, {
                            buttonText: link?.textContent || 'Saiba mais',
                            buttonUrl: link?.getAttribute('href') || '#',
                            buttonStyle: wrapper.dataset.builderButtonStyle || 'primary',
                            buttonAlign: wrapper.dataset.builderButtonAlign || wrapper.style.textAlign || 'left',
                            buttonRadius: wrapper.dataset.builderButtonRadius || parseFloat(link?.style.borderRadius || '') || 12,
                            buttonWidth: wrapper.dataset.builderButtonWidth || wrapper.style.width || 'auto',
                            buttonFontSize: wrapper.dataset.builderButtonFontSize || parseFloat(link?.style.fontSize || '') || 16,
                            buttonPadding: wrapper.dataset.builderButtonPadding || parseFloat(link?.style.paddingTop || '') || 14
                        });
                    } else if (type === 'divider') {
                        const divider = wrapper.querySelector('hr');
                        Object.assign(element, {
                            dividerColor: wrapper.dataset.builderDividerColor || '#d1d5db',
                            dividerThickness: wrapper.dataset.builderDividerThickness || parseFloat(divider?.style.borderTopWidth || '') || 1,
                            dividerWidth: wrapper.dataset.builderDividerWidth || wrapper.style.width || '100%',
                            dividerStyle: wrapper.dataset.builderDividerStyle || divider?.style.borderTopStyle || 'solid'
                        });
                    } else if (type === 'spacer') {
                        element.spacerHeight = wrapper.dataset.builderSpacerHeight || parseFloat(wrapper.style.height || '') || 48;
                    }
                    return element;
                }
                function selectCustomPageElement(wrapper){
                    if (!isBuilderPreview || !wrapper) return;
                    selectedEditableContent?.classList.remove('builder-editable-selected');
                    selectedEditableContent = null;
                    enableCustomPageElementEditing(wrapper);
                    ensureCustomPageResizeHandle(wrapper);
                    customPageContent?.querySelectorAll('.builder-element-selected').forEach(item => {
                        if (item !== wrapper) item.classList.remove('builder-element-selected');
                    });
                    selectedCustomPageElement = wrapper;
                    wrapper.classList.add('builder-element-selected');
                    const element = getCustomPageElementState(wrapper);
                    if (!element?.id || !element.type) return;
                    window.parent?.postMessage({ type: 'builder-element-selected', element }, '*');
                }
                function clearCustomPageElementSelection(){
                    if (!isBuilderPreview) return;
                    selectedCustomPageElement?.classList.remove('builder-element-selected');
                    selectedCustomPageElement = null;
                    window.parent?.postMessage({ type: 'builder-element-cleared' }, '*');
                }
                function syncCustomPageCanvasHeight(){
                    if (!customPageContent) return;
                    const items = customPageContent.querySelectorAll('.custom-page-block, .custom-page-media');
                    if (!items.length) {
                        customPageContent.style.minHeight = '';
                        return;
                    }
                    const containerRect = customPageContent.getBoundingClientRect();
                    let maxBottom = 0;
                    items.forEach(item => {
                        const rect = item.getBoundingClientRect();
                        const bottom = rect.bottom - containerRect.top;
                        if (bottom > maxBottom) maxBottom = bottom;
                    });
                    const nextHeight = Math.max(0, Math.ceil(maxBottom + 32));
                    customPageContent.style.minHeight = `${nextHeight}px`;
                }
                let customPageDragReady = false;
                let customPageDragCandidate = null;
                let customPageDragState = null;
                function startCustomPageDrag(wrapper, event){
                    if (!customPageContent || !wrapper) return;
                    customPageContent.style.position = 'relative';
                    ensureCustomPageMetadata(wrapper);
                    const containerRect = customPageContent.getBoundingClientRect();
                    const rect = wrapper.getBoundingClientRect();
                    const offsetX = event.clientX - rect.left;
                    const offsetY = event.clientY - rect.top;
                    const left = rect.left - containerRect.left;
                    const top = rect.top - containerRect.top;
                    wrapper.classList.add('custom-page-positioned');
                    wrapper.style.position = 'absolute';
                    wrapper.style.left = `${Math.round(left)}px`;
                    wrapper.style.top = `${Math.round(top)}px`;
                    wrapper.dataset.builderPosX = Math.round(left);
                    wrapper.dataset.builderPosY = Math.round(top);
                    customPageDragState = { wrapper, offsetX, offsetY };
                    document.body.classList.add('custom-page-dragging');
                }
                function updateCustomPageDrag(event){
                    if (!customPageDragState || !customPageContent) return;
                    const { wrapper, offsetX, offsetY } = customPageDragState;
                    const containerRect = customPageContent.getBoundingClientRect();
                    let left = event.clientX - containerRect.left - offsetX;
                    let top = event.clientY - containerRect.top - offsetY;
                    if (left < 0) left = 0;
                    if (top < 0) top = 0;
                    const maxLeft = customPageContent.clientWidth - wrapper.offsetWidth;
                    if (maxLeft >= 0) left = Math.min(left, maxLeft);
                    wrapper.style.left = `${Math.round(left)}px`;
                    wrapper.style.top = `${Math.round(top)}px`;
                    wrapper.dataset.builderPosX = Math.round(left);
                    wrapper.dataset.builderPosY = Math.round(top);
                }
                function finishCustomPageDrag(){
                    if (customPageDragCandidate) customPageDragCandidate = null;
                    if (!customPageDragState) return;
                    const movedWrapper = customPageDragState.wrapper;
                    customPageDragState = null;
                    document.body.classList.remove('custom-page-dragging');
                    syncCustomPageCanvasHeight();
                    schedulePageHtmlSync();
                    selectCustomPageElement(movedWrapper);
                }
                function positionCustomPageElementForKeyboard(wrapper){
                    if (!customPageContent || !wrapper) return;
                    if (wrapper.classList.contains('custom-page-positioned')) return;
                    const containerRect = customPageContent.getBoundingClientRect();
                    const rect = wrapper.getBoundingClientRect();
                    const left = Math.max(0, Math.round(rect.left - containerRect.left));
                    const top = Math.max(0, Math.round(rect.top - containerRect.top));
                    wrapper.classList.add('custom-page-positioned');
                    wrapper.style.position = 'absolute';
                    wrapper.style.left = `${left}px`;
                    wrapper.style.top = `${top}px`;
                    wrapper.dataset.builderPosX = left;
                    wrapper.dataset.builderPosY = top;
                }
                function initCustomPageDrag(){
                    if (!isBuilderPreview || customPageDragReady || !customPageContent) return;
                    customPageDragReady = true;
                    customPageContent.addEventListener('mousedown', (event) => {
                        if (event.button !== 0) return;
                        if (event.target.closest('[contenteditable="true"], .builder-resize-handle, input, textarea, select')) return;
                        const wrapper = resolveCustomPageWrapper(event.target);
                        if (!wrapper || !customPageContent.contains(wrapper)) return;
                        customPageDragCandidate = {
                            wrapper,
                            startX: event.clientX,
                            startY: event.clientY
                        };
                    });
                    document.addEventListener('mousemove', (event) => {
                        if (!customPageDragCandidate && !customPageDragState) return;
                        if (customPageDragCandidate && !customPageDragState) {
                            const dx = event.clientX - customPageDragCandidate.startX;
                            const dy = event.clientY - customPageDragCandidate.startY;
                            if (Math.hypot(dx, dy) < 4) return;
                            startCustomPageDrag(customPageDragCandidate.wrapper, event);
                            customPageDragCandidate = null;
                        }
                        if (!customPageDragState) return;
                        event.preventDefault();
                        updateCustomPageDrag(event);
                    });
                    document.addEventListener('mouseup', () => {
                        finishCustomPageDrag();
                    });
                    document.addEventListener('keydown', (event) => {
                        if (!selectedCustomPageElement || !customPageContent?.contains(selectedCustomPageElement)) return;
                        if (event.target.closest?.('[contenteditable="true"], input, textarea, select')) return;
                        if (event.key === 'Escape') {
                            clearCustomPageElementSelection();
                            return;
                        }
                        if (event.key === 'Delete' || event.key === 'Backspace') {
                            event.preventDefault();
                            removeCustomPageElement(selectedCustomPageElement.dataset.builderElementId || '');
                            return;
                        }
                        if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(event.key)) return;
                        event.preventDefault();
                        const wrapper = selectedCustomPageElement;
                        positionCustomPageElementForKeyboard(wrapper);
                        const step = event.shiftKey ? 10 : 1;
                        let left = Number.parseFloat(wrapper.dataset.builderPosX || wrapper.style.left || '0') || 0;
                        let top = Number.parseFloat(wrapper.dataset.builderPosY || wrapper.style.top || '0') || 0;
                        if (event.key === 'ArrowLeft') left -= step;
                        if (event.key === 'ArrowRight') left += step;
                        if (event.key === 'ArrowUp') top -= step;
                        if (event.key === 'ArrowDown') top += step;
                        left = Math.max(0, Math.min(left, Math.max(0, customPageContent.clientWidth - wrapper.offsetWidth)));
                        top = Math.max(0, top);
                        wrapper.style.left = `${Math.round(left)}px`;
                        wrapper.style.top = `${Math.round(top)}px`;
                        wrapper.dataset.builderPosX = Math.round(left);
                        wrapper.dataset.builderPosY = Math.round(top);
                        syncCustomPageCanvasHeight();
                        schedulePageHtmlSync();
                    });
                }
                function appendCustomPageElement(payload = {}){
                    if (!customPageContent) return;
                    customPageContent.style.position = 'relative';
                    const type = payload.type;
                    const id = payload.id || `el_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
                    const existing = getCustomPageElementById(id);
                    if (existing) {
                        selectCustomPageElement(existing);
                        return;
                    }
                    let wrapper = null;
                    if (type === 'text') {
                        wrapper = document.createElement('div');
                        wrapper.className = 'custom-page-block custom-page-item';
                        wrapper.dataset.builderElementId = id;
                        wrapper.dataset.builderElementType = 'text';
                        const tag = payload.textType === 'title'
                            ? 'h1'
                            : payload.textType === 'subtitle'
                                ? 'h2'
                                : 'p';
                        const el = document.createElement(tag);
                        el.textContent = payload.text || 'Texto';
                        wrapper.appendChild(el);
                    } else if (type === 'image') {
                        const src = String(payload.imageUrl || '').trim();
                        if (!src) return;
                        wrapper = document.createElement('div');
                        wrapper.className = 'custom-page-media custom-page-item';
                        wrapper.dataset.builderElementId = id;
                        wrapper.dataset.builderElementType = 'image';
                        const img = document.createElement('img');
                        img.src = src;
                        img.addEventListener('load', syncCustomPageCanvasHeight, { once: true });
                        wrapper.appendChild(img);
                    } else if (type === 'button') {
                        wrapper = document.createElement('div');
                        wrapper.className = 'custom-page-block custom-page-item custom-page-action';
                        wrapper.dataset.builderElementId = id;
                        wrapper.dataset.builderElementType = 'button';
                        const link = document.createElement('a');
                        link.className = 'custom-page-button';
                        link.href = '#';
                        wrapper.appendChild(link);
                    } else if (type === 'divider') {
                        wrapper = document.createElement('div');
                        wrapper.className = 'custom-page-block custom-page-item custom-page-divider';
                        wrapper.dataset.builderElementId = id;
                        wrapper.dataset.builderElementType = 'divider';
                        wrapper.appendChild(document.createElement('hr'));
                    } else if (type === 'spacer') {
                        wrapper = document.createElement('div');
                        wrapper.className = 'custom-page-block custom-page-item custom-page-spacer';
                        wrapper.dataset.builderElementId = id;
                        wrapper.dataset.builderElementType = 'spacer';
                        wrapper.setAttribute('aria-hidden', 'true');
                    } else {
                        return;
                    }
                    customPageContent.appendChild(wrapper);
                    updateCustomPageElement(id, payload);
                    if (customPageEmpty) customPageEmpty.style.display = 'none';
                    if (isBuilderPreview) initCustomPageDrag();
                    enableCustomPageElementEditing(wrapper);
                    ensureCustomPageResizeHandle(wrapper);
                    syncCustomPageCanvasHeight();
                    schedulePageHtmlSync();
                    selectCustomPageElement(wrapper);
                }
                function clampBuilderNumber(value, min, max, fallback){
                    const parsed = Number(value);
                    if (!Number.isFinite(parsed)) return fallback;
                    return Math.max(min, Math.min(max, parsed));
                }
                function updateCustomPageElement(id, updates = {}){
                    if (!customPageContent || !id) return;
                    const wrapper = getCustomPageElementById(id);
                    if (!wrapper) return;
                    ensureCustomPageMetadata(wrapper);
                    const type = wrapper.dataset.builderElementType;
                    if (type === 'text') {
                        const current = wrapper.querySelector('h1, h2, p');
                        const text = updates.text != null ? String(updates.text) : (current?.textContent || '');
                        const textType = updates.textType || wrapper.dataset.builderTextType || 'text';
                        const textSize = updates.textSize != null ? updates.textSize : wrapper.dataset.builderTextSize || '';
                        const textAlign = ['left', 'center', 'right'].includes(updates.textAlign)
                            ? updates.textAlign
                            : (wrapper.dataset.builderTextAlign || 'left');
                        const textWeight = updates.textWeight != null
                            ? String(updates.textWeight)
                            : (wrapper.dataset.builderTextWeight || '400');
                        const textColor = /^#[0-9a-f]{6}$/i.test(updates.textColor || '')
                            ? updates.textColor
                            : (wrapper.dataset.builderTextColor || '#111827');
                        const textWidth = updates.textWidth != null
                            ? updates.textWidth
                            : (wrapper.dataset.builderTextWidth || '100%');
                        const textLineHeight = clampBuilderNumber(
                            updates.textLineHeight != null ? updates.textLineHeight : wrapper.dataset.builderTextLineHeight,
                            .8,
                            3,
                            1.4
                        );
                        const textLetterSpacing = clampBuilderNumber(
                            updates.textLetterSpacing != null ? updates.textLetterSpacing : wrapper.dataset.builderTextLetterSpacing,
                            -5,
                            30,
                            0
                        );
                        const tag = textType === 'title' ? 'h1' : textType === 'subtitle' ? 'h2' : 'p';
                        let target = current;
                        if (!current || current.tagName.toLowerCase() !== tag) {
                            const next = document.createElement(tag);
                            next.textContent = text;
                            if (current) {
                                current.replaceWith(next);
                            } else {
                                wrapper.appendChild(next);
                            }
                            target = next;
                        } else if (updates.text != null) {
                            current.textContent = text;
                        }
                        const size = normalizeInlineSize(textSize || '');
                        target.style.fontSize = size || '';
                        target.style.textAlign = textAlign;
                        target.style.fontWeight = textWeight;
                        target.style.color = textColor;
                        target.style.lineHeight = String(textLineHeight);
                        target.style.letterSpacing = `${textLetterSpacing}px`;
                        const width = normalizeInlineSize(textWidth || '') || '100%';
                        wrapper.style.width = width;
                        wrapper.style.maxWidth = '100%';
                        wrapper.dataset.builderTextType = textType;
                        wrapper.dataset.builderTextSize = textSize || '';
                        wrapper.dataset.builderTextAlign = textAlign;
                        wrapper.dataset.builderTextWeight = textWeight;
                        wrapper.dataset.builderTextColor = textColor;
                        wrapper.dataset.builderTextWidth = textWidth || '100%';
                        wrapper.dataset.builderTextLineHeight = textLineHeight;
                        wrapper.dataset.builderTextLetterSpacing = textLetterSpacing;
                    } else if (type === 'image') {
                        const img = wrapper.querySelector('img');
                        if (!img) return;
                        const imageUrl = updates.imageUrl != null ? String(updates.imageUrl).trim() : img.getAttribute('src') || '';
                        const imageWidth = updates.imageWidth != null
                            ? updates.imageWidth
                            : (wrapper.dataset.builderImageWidth || '100%');
                        const imageRadius = clampBuilderNumber(
                            updates.imageRadius != null ? updates.imageRadius : wrapper.dataset.builderImageRadius,
                            0,
                            200,
                            16
                        );
                        const imageAspect = ['auto', '16/9', '4/3', '1/1'].includes(updates.imageAspect)
                            ? updates.imageAspect
                            : (wrapper.dataset.builderImageAspect || 'auto');
                        const imageFit = ['contain', 'cover'].includes(updates.imageFit)
                            ? updates.imageFit
                            : (wrapper.dataset.builderImageFit || 'cover');
                        const imageBorderWidth = clampBuilderNumber(
                            updates.imageBorderWidth != null ? updates.imageBorderWidth : wrapper.dataset.builderImageBorderWidth,
                            0,
                            24,
                            0
                        );
                        const imageBorderColor = /^#[0-9a-f]{6}$/i.test(updates.imageBorderColor || '')
                            ? updates.imageBorderColor
                            : (wrapper.dataset.builderImageBorderColor || '#d1d5db');
                        if (imageUrl && imageUrl !== img.getAttribute('src')) {
                            img.addEventListener('load', syncCustomPageCanvasHeight, { once: true });
                            img.src = imageUrl;
                        }
                        if (updates.imageAlt != null) img.alt = String(updates.imageAlt);
                        const width = normalizeInlineSize(imageWidth || '') || '100%';
                        wrapper.style.width = width;
                        wrapper.style.maxWidth = '100%';
                        wrapper.style.aspectRatio = imageAspect === 'auto' ? '' : imageAspect;
                        img.style.width = '100%';
                        img.style.maxWidth = '100%';
                        img.style.borderRadius = `${imageRadius}px`;
                        img.style.border = `${imageBorderWidth}px solid ${imageBorderColor}`;
                        img.style.objectFit = imageFit;
                        if (imageAspect === 'auto') {
                            img.style.height = 'auto';
                        } else {
                            img.style.height = '100%';
                        }
                        wrapper.dataset.builderImageWidth = imageWidth || '100%';
                        wrapper.dataset.builderImageRadius = imageRadius;
                        wrapper.dataset.builderImageAspect = imageAspect;
                        wrapper.dataset.builderImageFit = imageFit;
                        wrapper.dataset.builderImageBorderWidth = imageBorderWidth;
                        wrapper.dataset.builderImageBorderColor = imageBorderColor;
                    } else if (type === 'button') {
                        const link = wrapper.querySelector('a');
                        if (!link) return;
                        const buttonText = updates.buttonText != null ? String(updates.buttonText) : (link.textContent || 'Saiba mais');
                        const buttonUrl = updates.buttonUrl != null ? String(updates.buttonUrl).trim() : (link.getAttribute('href') || '#');
                        const buttonStyle = ['primary', 'outline', 'link'].includes(updates.buttonStyle)
                            ? updates.buttonStyle
                            : (wrapper.dataset.builderButtonStyle || 'primary');
                        const buttonAlign = ['left', 'center', 'right'].includes(updates.buttonAlign)
                            ? updates.buttonAlign
                            : (wrapper.dataset.builderButtonAlign || 'left');
                        const buttonRadius = clampBuilderNumber(
                            updates.buttonRadius != null ? updates.buttonRadius : wrapper.dataset.builderButtonRadius,
                            0,
                            80,
                            12
                        );
                        const rawButtonWidth = updates.buttonWidth != null
                            ? String(updates.buttonWidth)
                            : (wrapper.dataset.builderButtonWidth || 'auto');
                        const buttonWidth = rawButtonWidth.trim().toLowerCase() === 'auto'
                            ? 'auto'
                            : (normalizeInlineSize(rawButtonWidth) || 'auto');
                        const buttonFontSize = clampBuilderNumber(
                            updates.buttonFontSize != null ? updates.buttonFontSize : wrapper.dataset.builderButtonFontSize,
                            10,
                            48,
                            16
                        );
                        const buttonPadding = clampBuilderNumber(
                            updates.buttonPadding != null ? updates.buttonPadding : wrapper.dataset.builderButtonPadding,
                            4,
                            48,
                            14
                        );
                        link.textContent = buttonText;
                        link.setAttribute('href', buttonUrl || '#');
                        link.className = `custom-page-button custom-page-button-${buttonStyle}`;
                        link.style.borderRadius = `${buttonRadius}px`;
                        link.style.fontSize = `${buttonFontSize}px`;
                        link.style.padding = `${buttonPadding}px ${Math.round(buttonPadding * 1.5)}px`;
                        link.style.width = buttonWidth === 'auto' ? '' : '100%';
                        wrapper.style.textAlign = buttonAlign;
                        wrapper.style.width = buttonWidth;
                        wrapper.style.maxWidth = '100%';
                        wrapper.dataset.builderButtonStyle = buttonStyle;
                        wrapper.dataset.builderButtonAlign = buttonAlign;
                        wrapper.dataset.builderButtonRadius = buttonRadius;
                        wrapper.dataset.builderButtonWidth = rawButtonWidth || 'auto';
                        wrapper.dataset.builderButtonFontSize = buttonFontSize;
                        wrapper.dataset.builderButtonPadding = buttonPadding;
                    } else if (type === 'divider') {
                        const divider = wrapper.querySelector('hr');
                        if (!divider) return;
                        const dividerColor = /^#[0-9a-f]{6}$/i.test(updates.dividerColor || '')
                            ? updates.dividerColor
                            : (wrapper.dataset.builderDividerColor || '#d1d5db');
                        const dividerThickness = clampBuilderNumber(
                            updates.dividerThickness != null ? updates.dividerThickness : wrapper.dataset.builderDividerThickness,
                            1,
                            20,
                            1
                        );
                        const dividerWidth = updates.dividerWidth != null
                            ? updates.dividerWidth
                            : (wrapper.dataset.builderDividerWidth || '100%');
                        const dividerStyle = ['solid', 'dashed', 'dotted'].includes(updates.dividerStyle)
                            ? updates.dividerStyle
                            : (wrapper.dataset.builderDividerStyle || 'solid');
                        wrapper.style.width = normalizeInlineSize(dividerWidth || '') || '100%';
                        wrapper.style.maxWidth = '100%';
                        divider.style.border = '0';
                        divider.style.borderTop = `${dividerThickness}px ${dividerStyle} ${dividerColor}`;
                        divider.style.margin = '0';
                        wrapper.dataset.builderDividerColor = dividerColor;
                        wrapper.dataset.builderDividerThickness = dividerThickness;
                        wrapper.dataset.builderDividerWidth = dividerWidth || '100%';
                        wrapper.dataset.builderDividerStyle = dividerStyle;
                    } else if (type === 'spacer') {
                        const spacerHeight = clampBuilderNumber(
                            updates.spacerHeight != null ? updates.spacerHeight : wrapper.dataset.builderSpacerHeight,
                            8,
                            500,
                            48
                        );
                        wrapper.style.height = `${spacerHeight}px`;
                        wrapper.dataset.builderSpacerHeight = spacerHeight;
                    }

                    if (updates.opacity != null) {
                        const opacity = clampBuilderNumber(updates.opacity, 10, 100, 100);
                        wrapper.style.opacity = String(opacity / 100);
                        wrapper.dataset.builderOpacity = opacity;
                    }
                    if (updates.rotation != null) {
                        const rotation = clampBuilderNumber(updates.rotation, -180, 180, 0);
                        wrapper.style.transform = rotation ? `rotate(${rotation}deg)` : '';
                        wrapper.dataset.builderRotation = rotation;
                    }
                    if (updates.marginTop != null) {
                        const marginTop = clampBuilderNumber(updates.marginTop, 0, 300, 0);
                        wrapper.style.marginTop = `${marginTop}px`;
                        wrapper.dataset.builderMarginTop = marginTop;
                    }
                    if (updates.marginBottom != null) {
                        const marginBottom = clampBuilderNumber(updates.marginBottom, 0, 300, 0);
                        wrapper.style.marginBottom = `${marginBottom}px`;
                        wrapper.dataset.builderMarginBottom = marginBottom;
                    }
                    if (updates.posX != null || updates.posY != null) {
                        const rawX = updates.posX != null ? String(updates.posX).trim() : String(wrapper.dataset.builderPosX || '');
                        const rawY = updates.posY != null ? String(updates.posY).trim() : String(wrapper.dataset.builderPosY || '');
                        if (!rawX && !rawY) {
                            wrapper.classList.remove('custom-page-positioned');
                            wrapper.style.position = '';
                            wrapper.style.left = '';
                            wrapper.style.top = '';
                            delete wrapper.dataset.builderPosX;
                            delete wrapper.dataset.builderPosY;
                        } else {
                            const x = clampBuilderNumber(rawX, 0, Math.max(0, customPageContent.clientWidth - wrapper.offsetWidth), 0);
                            const y = clampBuilderNumber(rawY, 0, 10000, 0);
                            wrapper.classList.add('custom-page-positioned');
                            wrapper.style.position = 'absolute';
                            wrapper.style.left = `${x}px`;
                            wrapper.style.top = `${y}px`;
                            wrapper.dataset.builderPosX = x;
                            wrapper.dataset.builderPosY = y;
                        }
                    }
                    enableCustomPageElementEditing(wrapper);
                    ensureCustomPageResizeHandle(wrapper);
                    syncCustomPageCanvasHeight();
                    schedulePageHtmlSync();
                }
                function changeCustomPageElementLayer(id, direction = 'forward'){
                    const wrapper = getCustomPageElementById(id);
                    if (!wrapper) return;
                    const current = Number.parseInt(wrapper.style.zIndex || '0', 10) || 0;
                    wrapper.style.zIndex = String(direction === 'backward' ? Math.max(-100, current - 1) : Math.min(100, current + 1));
                    schedulePageHtmlSync();
                    selectCustomPageElement(wrapper);
                }
                function resetCustomPageElementPosition(id){
                    const wrapper = getCustomPageElementById(id);
                    if (!wrapper) return;
                    wrapper.classList.remove('custom-page-positioned');
                    wrapper.style.position = '';
                    wrapper.style.left = '';
                    wrapper.style.top = '';
                    delete wrapper.dataset.builderPosX;
                    delete wrapper.dataset.builderPosY;
                    syncCustomPageCanvasHeight();
                    schedulePageHtmlSync();
                    selectCustomPageElement(wrapper);
                }
                function removeCustomPageElement(id){
                    if (!customPageContent || !id) return;
                    const wrapper = getCustomPageElementById(id);
                    if (!wrapper) return;
                    if (selectedCustomPageElement === wrapper) {
                        selectedCustomPageElement = null;
                        window.parent?.postMessage({ type: 'builder-element-cleared' }, '*');
                    }
                    wrapper.remove();
                    if (customPageEmpty) {
                        const hasItems = !!customPageContent.querySelector('.custom-page-block, .custom-page-media');
                        customPageEmpty.style.display = hasItems ? 'none' : 'block';
                    }
                    syncCustomPageCanvasHeight();
                    schedulePageHtmlSync();
                }
                function initProductRouting(){
                    if (routingInitialized) {
                        handleRouteChange();
                        return;
                    }
                    routingInitialized = true;
                    window.addEventListener('popstate', handleRouteChange);
                    handleRouteChange();
                }
                function isProductsIndexRoute(){
                    const parts = window.location.pathname.split('/').filter(Boolean);
                    return parts.length === 1 && parts[0] === 'produtos';
                }
                function applyCategoryRoute(entry){
                    if (!entry) return false;
                    if (document.body.classList.contains('product-page-mode')) {
                        closeProductModal({ skipHistory: true });
                    }
                    renderCategories(entry.id, { reapplyFilter: true });
                    renderCatalogMasthead(entry);
                    window.scrollTo({ top: 0, behavior: 'auto' });
                    return true;
                }
                function handleRouteChange(){
                    const customPageSlug = getCustomPageSlugFromURL();
                    if (customPageSlug) {
                        document.body.classList.remove('products-index-mode');
                        if (document.body.classList.contains('product-page-mode')) {
                            closeProductModal({ skipHistory: true });
                        }
                        const customPage = resolveCustomPage(customPageSlug);
                        if (customPage) {
                            applyCustomPage(customPage);
                        } else {
                            applyCustomPage({}, { missing: true });
                        }
                        return;
                    }
                    const pathParts = window.location.pathname.split('/').filter(Boolean);
                    if (pathParts.length === 1 && pathParts[0] !== 'produtos') {
                        const candidate = pathParts[0];
                        const customPage = resolveCustomPage(candidate);
                        if (customPage) {
                            document.body.classList.remove('products-index-mode');
                            if (document.body.classList.contains('product-page-mode')) {
                                closeProductModal({ skipHistory: true });
                            }
                            applyCustomPage(customPage);
                            return;
                        }
                    }
                    currentCustomPageSlug = '';
                    if (document.body.classList.contains('custom-page-mode')) {
                        clearCustomPage();
                    }
                    const categorySlug = getCategorySlugFromURL();
                    const productsIndex = isProductsIndexRoute();
                    let categoryEntry = categorySlug ? resolveCategoryFromSlug(categorySlug) : null;
                    const isCategoryRoute = !!categorySlug;
                    document.body.classList.toggle('products-index-mode', productsIndex || isCategoryRoute);
                    if (productsIndex) {
                        // Garante que o modal de produto esteja fechado ao abrir a página de listagem.
                        if (document.body.classList.contains('product-page-mode')) {
                            closeProductModal({ skipHistory: true });
                        }
                        renderCategories('all', { reapplyFilter: true });
                        renderCatalogMasthead();
                        window.scrollTo({ top: 0, behavior: 'auto' });
                        return;
                    }
                    if (isCategoryRoute && !categoryEntry) {
                        const safeSlug = slugifyString(categorySlug);
                        const entries = buildCategoryEntries();
                        categoryEntry = entries.find(e=> slugifyString(e.slug || e.name || e.id) === safeSlug) || null;
                    }
                    if (categoryEntry) {
                        applyCategoryRoute(categoryEntry);
                        return;
                    }
                    if (isCategoryRoute) {
                        window.scrollTo({ top: 0, behavior: 'auto' });
                        return;
                    }

                    const slug = getSlugFromURL();
                    if (slug){
                        tryOpenProductFromURL(slug);
                    } else if (document.body.classList.contains('product-page-mode')){
                        closeProductModal({ skipHistory: true });
                        renderCategories('all', { reapplyFilter: true });
                    } else {
                        renderCategories('all', { reapplyFilter: true });
                    }
                }
                function tryOpenProductFromURL(slugValue){
                    const slug = slugValue || getSlugFromURL();
                    if (!slug) return false;
                    if (!Array.isArray(state.products)) return false;
                    const product = state.products.find(p=> getProductSlug(p) === slug);
                    if (!product) return false;
                    if (current && current.id === product.id && document.body.classList.contains('product-page-mode')) return true;
                    openProductDetailModal(product.id, { skipHistory:true, fromURL:true });
                    return true;
                }
                function openProductDetailModal(id, options={}){
                    const p=state.products.find(x=>x.id===id); if(!p) return; current=p; qty=1; selectedAddons={};
                    rememberRecentlyViewed(p.id);
                    renderRecentlyViewed();
                    const container=document.getElementById('product-detail'); const modal=document.getElementById('product-modal');
                    const brandName = document.getElementById('nav-establishment-name')?.textContent?.trim() || 'Loja';
                    const brandInfo = document.getElementById('hero-subtitle')?.textContent?.trim() || 'Experiências digitais premium.';
                    const contactValues = state.settings?.values || {};
                    const phone = contactValues.whatsapp || contactValues.phone || '';
                    const email = contactValues.email || contactValues.contactEmail || '';
                    const galleryRaw = Array.isArray(p.gallery) ? p.gallery.slice() : [];
                    if (p.image) galleryRaw.unshift(p.image);
                    const gallery = [...new Set(galleryRaw.filter(Boolean))];
                    if (!gallery.length) gallery.push('https://via.placeholder.com/600x600.png?text=Produto');
                    let sizeHtml=''; if(p.productType==='variable' && p.sizeGroupId){ const g=state.sizeGroups.find(sg=>sg.id===p.sizeGroupId); if(g&&g.sizes){ sizeHtml = `<div class='size-selector'><div class='section-label'>Tamanho</div><div class='size-options'>`+Object.entries(g.sizes).map(([abbr,name],i)=>`<div class='size-option'><input type='radio' id='size-${abbr}' name='product-size' value='${abbr}' ${i===0?'checked':''}><label for='size-${abbr}'>${name}</label></div>`).join('')+`</div></div>`; } }
                    const galleryThumbs = gallery.map((img,i)=>`<button class='product-thumb ${i===0?'active':''}' data-img='${htmlEscape(img)}'><img src='${htmlEscape(img)}' alt='${htmlEscape(p.name||'Produto')} miniatura ${i+1}'></button>`).join('');
                    const currentBasePrice = getProductDisplayPrice(p);
                    const rawComparePrice = Number(p.comparePrice);
                    const comparePrice = Number.isFinite(rawComparePrice) && rawComparePrice > currentBasePrice
                        ? rawComparePrice
                        : 0;
                    const discountPercent = comparePrice
                        ? Math.max(0, Math.round((1 - (currentBasePrice / comparePrice)) * 100))
                        : null;
                    const detailStock = getProductStock(p);
                    const detailAvailabilityHTML = detailStock === null
                        ? ''
                        : detailStock === 0
                            ? `<span class='product-availability is-out'><i></i>Indisponível no momento</span>`
                            : detailStock <= 5
                                ? `<span class='product-availability is-low'><i></i>Apenas ${Math.max(1, Math.floor(detailStock))} em estoque</span>`
                                : `<span class='product-availability'><i></i>Disponível em estoque</span>`;
                    const topbarClone = document.querySelector('.topbar')?.cloneNode(true);
                    const configuredTopbarMessage = state.settings?.builder?.content?.['topbar.message'];
                    if (topbarClone && configuredTopbarMessage) {
                        const messageElement = topbarClone.querySelector('[data-editable="topbar.message"]');
                        if (messageElement) messageElement.textContent = clampEditableText('topbar.message', configuredTopbarMessage);
                    }
                    const topbarHTML = topbarClone?.outerHTML || '';
                    let navbarHTML = document.querySelector('.navbar')?.outerHTML || '';
                    let newsletterHTML = document.querySelector('.newsletter')?.outerHTML || '';
                    if (newsletterHTML){
                        newsletterHTML = newsletterHTML.replace('id="contato"', 'id="contato-detail"');
                    }
                    const headerIdMap = {
                        'nav-brand': 'nav-brand-modal',
                        'nav-logo-img': 'nav-logo-img-modal',
                        'nav-establishment-name': 'nav-establishment-name-modal',
                        'search-input': 'search-input-modal',
                        'predictive-search': 'predictive-search-modal',
                        'predictive-search-count': 'predictive-search-count-modal',
                        'predictive-search-results': 'predictive-search-results-modal',
                        'predictive-search-all': 'predictive-search-all-modal',
                        'account-area': 'account-area-modal',
                        'account-guest-btn': 'account-guest-btn-modal',
                        'account-logged-btn': 'account-logged-btn-modal',
                        'account-user-email': 'account-user-email-modal',
                        'account-dropdown': 'account-dropdown-modal',
                        'account-orders-btn': 'account-orders-btn-modal',
                        'account-profile-btn': 'account-profile-btn-modal',
                        'cart-count': 'cart-count-modal',
                        'primary-menu': 'primary-menu-modal'
                    };
                    Object.entries(headerIdMap).forEach(([orig,target])=>{
                        const regex = new RegExp(`id="${orig}"`, 'g');
                        navbarHTML = navbarHTML.replace(regex, `id="${target}"`);
                    });
                    navbarHTML = navbarHTML.replace(/aria-controls="primary-menu"/g, 'aria-controls="primary-menu-modal"');
                    navbarHTML = navbarHTML.replace(/aria-controls="predictive-search"/g, 'aria-controls="predictive-search-modal"');
	                    const footerHTML = document.querySelector('footer')?.outerHTML || '';
	                    const basePrice = currentBasePrice;
	                    const pixValue = (basePrice * 0.95) || 0;
	                    const pixSavings = Math.max(0, basePrice - pixValue);
	                    const installmentCfg = getInstallmentConfig();
	                    const installmentMax = Math.max(1, installmentCfg.max);
	                    const installmentIsFree = installmentCfg.allInterestFree || installmentCfg.interestRate === 0 || installmentMax <= installmentCfg.interestFree;
	                    const installmentPer = installmentIsFree ? (basePrice / installmentMax) : calculateInstallmentValue(basePrice, installmentMax, installmentCfg.interestRate);
		                    const installmentValue = formatBRL(installmentPer);
		                    const installmentNote = installmentIsFree ? ' sem juros' : ' com juros';
		                    const boletoValue = formatBRL(basePrice);
                            const relatedProducts = [
                                ...state.products.filter(item=>item.id !== p.id && item.category_id && item.category_id === p.category_id),
                                ...state.products.filter(item=>item.id !== p.id && item.category_id !== p.category_id)
                            ].filter((item, index, list)=>list.findIndex(candidate=>candidate.id === item.id) === index).slice(0, 4);
                            const relatedProductsHTML = relatedProducts.length
                                ? `
                                    <section class="pdp-related">
                                        <div class="premium-section-heading">
                                            <div>
                                                <p class="section-eyebrow">Continue explorando</p>
                                                <h2>Você também pode gostar</h2>
                                            </div>
                                        </div>
                                        <div class="pdp-related-grid">
                                            ${relatedProducts.map(buildProductCardHTML).join('')}
                                        </div>
                                    </section>
                                `
                                : '';
		                    const productReviewsHTML = renderProductReviewsSection(p);
		                    const detailHTML = `
                        <div class='product-page-view'>
                            ${topbarHTML}
                            ${navbarHTML}
                            <section class='product-detail-shell'>
                                <button class='product-back-button' type='button' onclick='closeProductModal()' aria-label='Voltar para a loja'>
                                    <svg viewBox='0 0 24 24' aria-hidden='true'><path d='M15 18l-6-6 6-6' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/></svg>
                                    <span>Voltar para a loja</span>
                                </button>
                            <div class='product-layout'>
                                <div class='product-gallery-column'>
                                    <div class='product-gallery-card'>
                                        <div class='gallery-thumbs'>${galleryThumbs}</div>
                                        <div class='gallery-main'>
                                            <img id='product-main-image' src='${htmlEscape(gallery[0])}' alt='${htmlEscape(p.name||'Produto')}'>
                                        </div>
                                    </div>
                                    <p class='product-gallery__zoom-notice'>Passe o mouse sobre a foto para ampliar</p>
                                </div>
                                <div class='product-info-column'>
                                    <div class='product-info-card'>
                                        <div class='product-meta__vendor verification__stamp'>${htmlEscape(brandName)}</div>
                                        <h1 class='product-meta__title heading h2'>${htmlEscape(p.name||'')}</h1>
                                        <p class='quantitysell'></p>
	                                        <div class='price-list'>
	                                            ${comparePrice ? `<span class='price price--compare'>${formatBRL(comparePrice)}</span>` : ''}
	                                            <span class='price price--highlight' id='product-detail-price'>${formatBRL(basePrice)}</span>
	                                        </div>
                                            ${detailAvailabilityHTML ? `<div class='product-detail-availability'>${detailAvailabilityHTML}</div>` : ''}
	                                        <div class='product-price-installment'>
	                                            <div class='installment-container'>
	                                                <span class='price-installment'>ou até <strong id='installment-count'>${installmentMax}x</strong> de <strong id='installment-value'>${installmentValue}</strong><span id='installment-note'>${installmentNote}</span></span>
	                                                <button class='payment-trigger' id='payment-trigger' type='button' aria-expanded='false' aria-controls='installment-table' onclick='mostrarPagamentos();'>
	                                                    <svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32' aria-hidden='true'><path d='M 5 6 C 3.355469 6 2 7.355469 2 9 L 2 23 C 2 24.644531 3.355469 26 5 26 L 27 26 C 28.644531 26 30 24.644531 30 23 L 30 9 C 30 7.355469 28.644531 6 27 6 Z M 5 8 L 27 8 C 27.566406 8 28 8.433594 28 9 L 28 11 L 5 11 L 5 13 L 28 13 L 28 23 C 28 23.566406 27.566406 24 27 24 L 5 24 C 4.433594 24 4 23.566406 4 23 L 4 9 C 4 8.433594 4.433594 8 5 8 Z'></path></svg>
	                                                    <span class='more-payments'>Mais formas de pagamento</span>
	                                                </button>
                                            </div>
                                            <div class='evolution-payments' id='installment-table'>
                                                <div class='payments-container'>
                                                    <div class='payment-box payment-box--installments' onclick='mostrarParcelas();'>
                                                        <div class='payment-items'>
                                                            <svg class='payment-list__item' viewBox='0 0 38 24' role='img' aria-labelledby='pi-master'><title id='pi-master'>Mastercard</title><path opacity='.07' d='M35 0H3C1.3 0 0 1.3 0 3v18c0 1.7 1.4 3 3 3h32c1.7 0 3-1.3 3-3V3c0-1.7-1.4-3-3-3z'></path><path fill='#fff' d='M35 1c1.1 0 2 .9 2 2v18c0 1.1-.9 2-2 2H3c-1.1 0-2-.9-2-2V3c0-1.1.9-2 2-2h32'></path><circle fill='#EB001B' cx='15' cy='12' r='7'></circle><circle fill='#F79E1B' cx='23' cy='12' r='7'></circle><path fill='#FF5F00' d='M22 12c0-2.4-1.2-4.5-3-5.7-1.8 1.3-3 3.4-3 5.7s1.2 4.5 3 5.7c1.8-1.2 3-3.3 3-5.7z'></path></svg>
                                                            <svg class='payment-list__item' viewBox='0 0 38 24' xmlns='http://www.w3.org/2000/svg' role='img' width='38' height='24' aria-labelledby='pi-visa'><title id='pi-visa'>Visa</title><path opacity='.07' d='M35 0H3C1.3 0 0 1.3 0 3v18c0 1.7 1.4 3 3 3h32c1.7 0 3-1.3 3-3V3c0-1.7-1.4-3-3-3z'></path><path fill='#fff' d='M35 1c1.1 0 2 .9 2 2v18c0 1.1-.9 2-2 2H3c-1.1 0-2-.9-2-2V3c0-1.1.9-2 2-2h32'></path><path d='M28.3 10.1H28c-.4 1-.7 1.5-1 3h1.9c-.3-1.5-.3-2.2-.6-3zm2.9 5.9h-1.7c-.1 0-.1 0-.2-.1l-.2-.9-.1-.2h-2.4c-.1 0-.2 0-.2.2l-.3.9c0 .1-.1.1-.1.1h-2.1l.2-.5L27 8.7c0-.5.3-.7.8-.7h1.5c.1 0 .2 0 .2.2l1.4 6.5c.1.4.2.7.2 1.1.1.1.1.1.1.2zm-13.4-.3l.4-1.8c.1 0 .2.1.2.1.7.3 1.4.5 2.1.4.2 0 .5-.1.7-.2.5-.2.5-.7.1-1.1-.2-.2-.5-.3-.8-.5-.4-.2-.8-.4-1.1-.7-1.2-1-.8-2.4-.1-3.1.6-.4.9-.8 1.7-.8 1.2 0 2.5 0 3.1.2h.1c-.1.6-.2 1.1-.4 1.7-.5-.2-1-.4-1.5-.4-.3 0-.6 0-.9.1-.2 0-.3.1-.4.2-.2.2-.2.5 0 .7l.5.4c.4.2.8.4 1.1.6.5.3 1 .8 1.1 1.4.2.9-.1 1.7-.9 2.3-.5.4-.7.6-1.4.6-1.4 0-2.5.1-3.4-.2-.1.2-.1.2-.2.1zm-3.5.3c.1-.7.1-.7.2-1 .5-2.2 1-4.5 1.4-6.7.1-.2.1-.3.3-.3H18c-.2 1.2-.4 2.1-.7 3.2-.3 1.5-.6 3-1 4.5 0 .2-.1.2-.3.2M5 8.2c0-.1.2-.2.3-.2h3.4c.5 0 .9.3 1 .8l.9 4.4c0 .1 0 .1.1.2 0-.1.1-.1.1-.1l2.1-5.1c-.1-.1 0-.2.1-.2h2.1c0 .1 0 .1-.1.2l-3.1 7.3c-.1.2-.1.3-.2.4-.1.1-.3 0-.5 0H9.7c-.1 0-.2 0-.2-.2L7.9 9.5c-.2-.2-.5-.5-.9-.6-.6-.3-1.7-.5-1.9-.5L5 8.2z' fill='#142688'></path></svg>
                                                            <svg class='payment-list__item' role='img' aria-labelledby='pi-elo' width='38' height='24' xmlns='http://www.w3.org/2000/svg' viewBox='0 0 38 24'><title id='pi-elo'>Elo</title><g fill-rule='nonzero' fill='none'><path d='M35 0H3C1.3 0 0 1.3 0 3v18c0 1.7 1.4 3 3 3h32c1.7 0 3-1.3 3-3V3c0-1.7-1.4-3-3-3z' fill='#000' opacity='.07'></path><path d='M35 1c1.1 0 2 .9 2 2v18c0 1.1-.9 2-2 2H3c-1.1 0-2-.9-2-2V3c0-1.1.9-2 2-2h32' fill='#FFF'></path><g fill='#000'><path d='M13.3 15.5c-.6.6-1.4.9-2.3.9-.6 0-1.2-.2-1.6-.5l-1.2 1.9c.8.6 1.8.9 2.8.9 1.5 0 2.9-.6 3.9-1.6l-1.6-1.6zm-2.1-7.7c-3 0-5.5 2.4-5.5 5.4 0 1.1.3 2.2.9 3.1l9.8-4.2c-.6-2.5-2.7-4.3-5.2-4.3zm-3.3 5.8v-.4c0-1.8 1.5-3.2 3.2-3.2 1 0 1.8.5 2.4 1.1l-5.6 2.5zm11.6-8.3v10.5l1.8.8-.9 2.1-1.8-.8c-.4-.2-.7-.4-.9-.7-.2-.3-.3-.7-.3-1.3V5.3h2.1zM26 10.2c.3-.1.7-.2 1-.2 1.5 0 2.8 1.1 3.1 2.6l2.2-.4c-.5-2.5-2.7-4.4-5.3-4.4-.6 0-1.2.1-1.7.3l.7 2.1zm-2.6 7.1l1.5-1.7c-.7-.6-1.1-1.4-1.1-2.4s.4-1.8 1.1-2.4l-1.5-1.7c-1.1 1-1.8 2.5-1.8 4.1 0 1.7.7 3.1 1.8 4.1zm6.7-3.4c-.3 1.5-1.6 2.6-3.1 2.6-.4 0-.7-.1-1-.2l-.7 2.1c.5.2 1.1.3 1.7.3 2.6 0 4.8-1.9 5.3-4.4l-2.2-.4z'></path></g></g></svg>
                                                            <svg class='payment-list__item' role='img' aria-labelledby='pi-hypercard' viewBox='0 0 38 24' width='38' height='24' xmlns='http://www.w3.org/2000/svg'><title id='pi-hypercard'>Hypercard</title><g fill='none' fill-rule='evenodd'><path d='M35 0H3C1.3 0 0 1.3 0 3v18c0 1.7 1.4 3 3 3h32c1.7 0 3-1.3 3-3V3c0-1.7-1.4-3-3-3z' fill='#000' opacity='.07'></path><path d='M35 1c1.1 0 2 .9 2 2v18c0 1.1-.9 2-2 2H3c-1.1 0-2-.9-2-2V3c0-1.1.9-2 2-2h32' fill='#FFF' fill-rule='nonzero'></path><path d='M11.9 5.1H8.6c-1.4.1-2.6.6-2.9 1.8-.2.6-.3 1.3-.4 2-.7 3.3-1.3 6.7-2 9.9h25.4c2 0 3.3-.4 3.7-2 .2-.7.3-1.5.5-2.3.6-3.1 1.3-6.2 1.9-9.4H11.9z' fill='#B3131B' fill-rule='nonzero'></path><path d='M6.38 9.31h.605v1.827h2.3V9.31h.605v4.421h-.605v-2.067h-2.3v2.067h-.604v-4.42zm4.364 1.213h.551v3.208h-.55v-3.208zm0-1.213h.551v.614h-.55V9.31zm3.36 3.74c.168-.212.252-.528.252-.95 0-.257-.037-.477-.111-.662-.14-.355-.398-.533-.77-.533-.376 0-.633.188-.771.563a2.23 2.23 0 00-.112.765c0 .248.037.46.112.635.14.333.397.5.77.5a.773.773 0 00.63-.318zm-2.032-2.527h.526v.428c.109-.147.227-.26.355-.34.183-.12.398-.181.644-.181.366 0 .676.14.93.42.255.28.383.68.383 1.2 0 .701-.184 1.203-.551 1.504a1.25 1.25 0 01-.813.286c-.242 0-.446-.053-.61-.16a1.408 1.408 0 01-.323-.31v1.646h-.541v-4.493zm5.477.074c.215.107.378.246.49.417.109.162.181.352.217.569.032.148.048.385.048.71h-2.362c.01.327.087.59.232.787.144.197.368.296.67.296.284 0 .51-.093.678-.28a.944.944 0 00.205-.376h.532c-.014.119-.06.25-.14.396a1.432 1.432 0 01-.266.357c-.165.16-.368.268-.61.325a1.873 1.873 0 01-.443.048c-.402 0-.742-.146-1.02-.438-.28-.292-.419-.7-.419-1.227 0-.517.14-.938.421-1.26.281-.324.648-.485 1.102-.485.229 0 .45.054.665.16zm.199 1.265a1.403 1.403 0 00-.154-.562c-.148-.261-.396-.392-.743-.392a.824.824 0 00-.626.27c-.169.18-.258.408-.268.684h1.79zm1.237-1.354h.514v.557c.042-.108.146-.24.31-.396a.804.804 0 01.62-.23l.124.012v.572a.81.81 0 00-.178-.015c-.273 0-.482.088-.629.263a.92.92 0 00-.22.607v1.853h-.541v-3.223zm4.166.172c.228.176.365.48.411.912h-.526a.972.972 0 00-.22-.495c-.115-.132-.298-.198-.55-.198-.346 0-.593.169-.741.506-.097.219-.145.489-.145.81 0 .323.068.594.205.815.136.22.351.331.644.331.225 0 .403-.068.534-.206.132-.137.222-.325.273-.564h.526c-.06.427-.21.74-.451.937-.241.198-.549.297-.924.297-.422 0-.758-.154-1.008-.462-.251-.308-.377-.693-.377-1.154 0-.566.138-1.007.413-1.322a1.332 1.332 0 011.05-.472c.363 0 .659.088.886.265zm1.54 2.564c.114.09.25.135.406.135.19 0 .375-.044.554-.132a.745.745 0 00.451-.72v-.436a.927.927 0 01-.256.106 2.18 2.18 0 01-.307.06l-.328.042a1.255 1.255 0 00-.442.123c-.167.095-.25.245-.25.452 0 .156.057.28.172.37zm1.14-1.466c.125-.016.208-.068.25-.156a.476.476 0 00.036-.208c0-.185-.065-.318-.197-.402-.131-.083-.32-.125-.564-.125-.283 0-.484.077-.602.23a.752.752 0 00-.13.375h-.505c.01-.397.139-.673.387-.829a1.59 1.59 0 01.862-.233c.38 0 .687.072.924.217.235.144.352.369.352.674v1.857c0 .056.012.101.035.135.023.034.071.051.146.051a.824.824 0 00.177-.018v.4c-.084.025-.148.04-.192.046a1.408 1.408 0 01-.181.009c-.187 0-.322-.067-.406-.199a.767.767 0 01-.094-.298c-.11.145-.269.27-.475.376a1.47 1.47 0 01-.683.16c-.3 0-.544-.091-.733-.273a.905.905 0 01-.285-.681c0-.3.094-.531.28-.695.187-.165.432-.266.735-.304l.863-.109zm1.716-1.27h.514v.557c.043-.108.146-.24.31-.396a.804.804 0 01.62-.23l.124.012v.572a.81.81 0 00-.178-.015c-.273 0-.482.088-.629.263a.92.92 0 00-.22.607v1.853h-.541v-3.223zm2.6 2.516c.147.233.381.35.704.35a.745.745 0 00.619-.324c.161-.216.242-.525.242-.929 0-.407-.083-.708-.25-.904a.78.78 0 00-.617-.294.814.814 0 00-.663.313c-.17.21-.255.516-.255.921 0 .345.074.634.22.867zm1.216-2.417c.096.06.206.166.328.316V9.295h.52v4.436h-.487v-.448a1.172 1.172 0 01-.448.43c-.173.089-.37.133-.593.133-.36 0-.67-.151-.933-.453-.263-.302-.394-.704-.394-1.206 0-.469.12-.876.36-1.22.239-.344.582-.516 1.027-.516.247 0 .453.052.62.156z' fill='#FFF'></path></g></svg>
                                                            <svg class='payment-list__item' xmlns='http://www.w3.org/2000/svg' role='img' viewBox='0 0 38 24' width='38' height='24' aria-labelledby='pi-american_express'><title id='pi-american_express'>American Express</title><g fill='none'><path fill='#000' d='M35,0 L3,0 C1.3,0 0,1.3 0,3 L0,21 C0,22.7 1.4,24 3,24 L35,24 C36.7,24 38,22.7 38,21 L38,3 C38,1.3 36.6,0 35,0 Z' opacity='.07'></path><path fill='#006FCF' d='M35,1 C36.1,1 37,1.9 37,3 L37,21 C37,22.1 36.1,23 35,23 L3,23 C1.9,23 1,22.1 1,21 L1,3 C1,1.9 1.9,1 3,1 L35,1'></path><path fill='#FFF' d='M8.971,10.268 L9.745,12.144 L8.203,12.144 L8.971,10.268 Z M25.046,10.346 L22.069,10.346 L22.069,11.173 L24.998,11.173 L24.998,12.412 L22.075,12.412 L22.075,13.334 L25.052,13.334 L25.052,14.073 L27.129,11.828 L25.052,9.488 L25.046,10.346 L25.046,10.346 Z M10.983,8.006 L14.978,8.006 L15.865,9.941 L16.687,8 L27.057,8 L28.135,9.19 L29.25,8 L34.013,8 L30.494,11.852 L33.977,15.68 L29.143,15.68 L28.065,14.49 L26.94,15.68 L10.03,15.68 L9.536,14.49 L8.406,14.49 L7.911,15.68 L4,15.68 L7.286,8 L10.716,8 L10.983,8.006 Z M19.646,9.084 L17.407,9.084 L15.907,12.62 L14.282,9.084 L12.06,9.084 L12.06,13.894 L10,9.084 L8.007,9.084 L5.625,14.596 L7.18,14.596 L7.674,13.406 L10.27,13.406 L10.764,14.596 L13.484,14.596 L13.484,10.661 L15.235,14.602 L16.425,14.602 L18.165,10.673 L18.165,14.603 L19.623,14.603 L19.647,9.083 L19.646,9.084 Z M28.986,11.852 L31.517,9.084 L29.695,9.084 L28.094,10.81 L26.546,9.084 L20.652,9.084 L20.652,14.602 L26.462,14.602 L28.076,12.864 L29.624,14.602 L31.499,14.602 L28.987,11.852 L28.986,11.852 Z'></path></g></svg>
                                                            <svg class='payment-list__item' viewBox='0 0 38 24' xmlns='http://www.w3.org/2000/svg' role='img' width='38' height='24' aria-labelledby='pi-diners_club'><title id='pi-diners_club'>Diners Club</title><path opacity='.07' d='M35 0H3C1.3 0 0 1.3 0 3v18c0 1.7 1.4 3 3 3h32c1.7 0 3-1.3 3-3V3c0-1.7-1.4-3-3-3z'></path><path fill='#fff' d='M35 1c1.1 0 2 .9 2 2v18c0 1.1-.9 2-2 2H3c-1.1 0-2-.9-2-2V3c0-1.1.9-2 2-2h32'></path><path d='M12 12v3.7c0 .3-.2.3-.5.2-1.9-.8-3-3.3-2.3-5.4.4-1.1 1.2-2 2.3-2.4.4-.2.5-.1.5.2V12zm2 0V8.3c0-.3 0-.3.3-.2 2.1.8 3.2 3.3 2.4 5.4-.4 1.1-1.2 2-2.3 2.4-.4.2-.4.1-.4-.2V12zm7.2-7H13c3.8 0 6.8 3.1 6.8 7s-3 7-6.8 7h8.2c3.8 0 6.8-3.1 6.8-7s-3-7-6.8-7z' fill='#3086C8'></path></svg>
                                                            <div class='payment-methods-note'>
                                                                <p>Parcele suas compras nas melhores bandeiras</p>
                                                            </div>
                                                        </div>
                                                        <div class='payment-box-title'>
                                                            <span>Parcelas</span>
                                                            <p>▾</p>
                                                        </div>
                                                    </div>
	                                                    <div class='payment-content'>
	                                                        <div class='payment-content__inner'>
	                                                            <ul id='installments-list-left' style='padding-bottom: 10px;'></ul>
	                                                            <ul id='installments-list-right'></ul>
	                                                        </div>
	                                                    </div>
                                                    <div class='payment-box'>
                                                        <div class='payment-items payment-items--single'>
                                                            <svg class='payment-list__item' viewBox='0 0 38 24' xmlns='http://www.w3.org/2000/svg' role='img' width='38' height='24' aria-labelledby='pi-boleto'><title id='pi-boleto'>Boleto</title><path fill='#fff' d='M35.7 23.965H2.3a2.307 2.307 0 0 1-2.3-2.3v-19.4C0 1 1.035-.035 2.3-.035h33.4c1.265 0 2.3 1.035 2.3 2.3v19.4c0 1.265-1.035 2.3-2.3 2.3z'></path><path fill='#A7A8AB' d='M35.564 23.965H2.436c-1.344 0-2.436-1.077-2.436-2.4v-19.2c0-1.323 1.092-2.4 2.436-2.4h33.128c1.344 0 2.436 1.077 2.436 2.4v19.2c0 1.323-1.092 2.4-2.436 2.4zM2.436.925c-.806 0-1.462.646-1.462 1.44v19.2c0 .794.656 1.44 1.462 1.44h33.128c.806 0 1.462-.646 1.462-1.44v-19.2c0-.794-.656-1.44-1.462-1.44H2.436z' opacity='.25'></path><path fill='#221F1F' d='M8.079 4.945h.7v6.298h-.7zm-1.83 0h.7v6.298h-.7zm7.256 0h1.901v6.298h-1.901zm9.715 0h.95v6.298h-.95zm2.324 0h.95v6.298h-.95zm3.804 0h1.221v6.298h-1.221zm-1.375 0h.395v6.298h-.395zm-6.389 0h.395v6.298h-.395zm-.845 0h.395v6.298h-.395zm-2.746 0h.395v6.298h-.395zm-6.31 0h.395v6.298h-.395zm-1.163 0h.733v6.298h-.733zM6.249 19.3v-6.478H8.68c.495 0 .891.065 1.191.196.299.131.532.333.701.606.17.271.255.556.255.855 0 .276-.075.537-.225.781a1.604 1.604 0 0 1-.679.593c.392.115.694.311.903.588.211.276.317.603.317.98 0 .305-.065.587-.193.847a1.644 1.644 0 0 1-.475.603c-.189.14-.425.247-.709.32a4.328 4.328 0 0 1-1.046.109H6.248zm.86-3.755H8.51c.38 0 .653-.026.817-.075a.903.903 0 0 0 .493-.324.936.936 0 0 0 .166-.567 1.03 1.03 0 0 0-.155-.568c-.103-.164-.25-.278-.442-.338s-.52-.09-.985-.09H7.109v1.963zm0 2.995h1.614c.277 0 .472-.011.585-.032.196-.035.362-.094.495-.176a.946.946 0 0 0 .327-.362c.086-.158.128-.341.128-.547 0-.243-.062-.452-.187-.632a.978.978 0 0 0-.516-.377c-.219-.072-.535-.109-.947-.109H7.109v2.235zm4.813-1.588c0-.867.241-1.509.725-1.927.403-.347.896-.52 1.476-.52.644 0 1.172.211 1.582.633.409.421.614 1.004.614 1.748 0 .603-.09 1.077-.271 1.422a1.92 1.92 0 0 1-.792.805 2.292 2.292 0 0 1-1.132.286c-.657 0-1.188-.21-1.594-.63-.406-.421-.608-1.027-.608-1.817zm.814.002c0 .6.131 1.05.394 1.347.264.299.594.448.994.448.395 0 .724-.149.988-.449.262-.3.394-.757.394-1.371 0-.579-.133-1.018-.397-1.315a1.261 1.261 0 0 0-.985-.448c-.4 0-.73.148-.994.445-.262.297-.394.745-.394 1.344zm4.498 2.346v-6.478h.796V19.3h-.796zm5.231-1.52l.823.109c-.128.478-.368.85-.718 1.114-.35.264-.796.397-1.341.397-.685 0-1.227-.211-1.629-.633-.401-.421-.602-1.013-.602-1.775 0-.787.202-1.399.608-1.834.406-.436.932-.653 1.579-.653.626 0 1.137.213 1.534.639.397.427.596 1.027.596 1.8l-.004.211h-3.497c.03.514.175.909.437 1.182a1.3 1.3 0 0 0 .979.41c.291 0 .54-.077.745-.231.207-.154.369-.4.49-.737zm-2.606-1.276h2.615c-.035-.395-.136-.691-.3-.888a1.216 1.216 0 0 0-.983-.46c-.365 0-.671.122-.92.366-.247.244-.385.572-.412.982zm6.164 2.086l.109.703a2.951 2.951 0 0 1-.599.071c-.288 0-.511-.045-.671-.137-.158-.092-.27-.211-.335-.36s-.097-.463-.097-.941v-2.705h-.588v-.615h.588v-1.161l.796-.478v1.639h.796v.615h-.796v2.751c0 .228.014.374.042.439a.324.324 0 0 0 .136.155.53.53 0 0 0 .271.057l.347-.032zm.487-1.638c0-.867.241-1.509.725-1.927.403-.347.896-.52 1.476-.52.644 0 1.172.211 1.582.633.409.421.614 1.004.614 1.748 0 .603-.09 1.077-.271 1.422a1.92 1.92 0 0 1-.792.805 2.292 2.292 0 0 1-1.132.286c-.657 0-1.188-.21-1.594-.63-.406-.421-.608-1.027-.608-1.817zm.814.002c0 .6.131 1.05.394 1.347.264.299.594.448.994.448.395 0 .724-.149.988-.449.262-.3.394-.757.394-1.371 0-.579-.133-1.018-.397-1.315a1.261 1.261 0 0 0-.985-.448c-.4 0-.73.148-.994.445-.262.297-.394.745-.394 1.344z'></path></svg>
                                                        </div>
                                                        <div class='payment-box-title ticket'>
                                                            <span><strong id='boleto-value'>${boletoValue}</strong></span>
                                                        </div>
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                        <div class='product-pix-bloco'>
                                            <svg class='product-pix-icon' version='1.0' viewBox='0 0 901.000000 900.000000' xmlns='http://www.w3.org/2000/svg' aria-hidden='true'><g transform='translate(0 900) scale(.1 -.1)'><path d='m4265 8986c-216-42-357-99-536-217-83-54-204-172-1001-968-500-498-908-909-908-913 0-5 92-8 204-8 288 0 449-33 646-132 186-94 194-101 985-889 413-411 766-755 785-765 49-26 181-26 230 0 19 10 368 350 775 755 642 640 752 746 834 800 241 159 431 218 735 228l178 6-888 889c-489 489-920 913-959 943-157 121-324 202-519 252-88 22-127 26-296 29-136 2-216-1-265-10z'></path><path d='m861 5935c-485-487-577-584-630-664-102-154-154-272-199-450-25-99-27-121-27-321 0-191 3-225 24-310 49-199 134-377 256-535 30-38 299-315 598-614l544-543 359 1c403 2 467 8 607 55 204 69 179 48 1022 887 759 756 760 756 845 798 197 96 409 94 603-5 66-35 130-95 812-774 446-444 766-756 807-784 79-56 187-107 289-137 68-20 102-23 419-29 190-3 352-9 360-13 11-5 167 145 586 565 488 490 580 587 633 667 34 52 73 116 87 142 195 385 195 873 0 1258-14 26-53 90-87 142-53 80-145 177-633 667-419 420-575 570-586 565-8-4-170-10-360-13-317-6-351-9-419-29-102-30-210-81-289-137-40-28-364-343-812-789-802-798-778-776-930-823-175-53-368-27-525 70-29 18-367 347-805 782-837 833-813 812-1017 882-136 46-219 54-616 56l-348 3-568-570z'></path><path d='m4465 3913c-47-14-101-65-805-767-796-793-804-800-990-894-196-99-359-132-647-132-112 0-203-3-203-8 0-4 408-415 908-913 797-796 918-914 1001-968 154-102 272-154 450-199 99-25 121-27 321-27 191 0 225 3 310 24 199 49 377 134 535 256 39 30 470 454 959 943l888 889-178 6c-304 10-494 69-735 228-82 54-193 161-839 805-722 719-747 743-799 758-67 19-110 19-176-1z'></path></g></svg>
                                            <div class='pix-container'>
                                                <div class='pix-value'>
                                                    <strong id='pix-price'>${formatBRL(pixValue)}</strong>
                                                    <span>no pix</span>
                                                    <div>5% de desconto</div>
                                                </div>
                                                <span class='pix-discount' id='pix-savings-text'>Pague com pix e economize ${formatBRL(pixSavings)}</span>
                                            </div>
                                        </div>
                                        ${sizeHtml}
                                        <div class='product-form__payment-container'>
                                            <label class='evolution-quantity-selector'>
                                                <input name='quantity' id='number' aria-label='Quantidade' class='evolution-quantity-selector__value qty' inputmode='numeric' value='1' size='3'>
                                                <div class='evolution-quantity-container'>
                                                    <button type='button' onclick='increaseValue()' class='evolution-quantity-selector__button qty-up' aria-label='Aumentar quantidade em 1'><svg viewBox='0 0 12 12' role='presentation'><path d='M6.75 5.25h4.5v1.5h-4.5v4.5h-1.5v-4.5h-4.5v-1.5h4.5v-4.5h1.5z' fill='currentColor'/></svg></button>
                                                    <button type='button' onclick='decreaseValue()' class='evolution-quantity-selector__button qty-down' aria-label='Diminuir quantidade em 1'><svg viewBox='0 0 12 2' role='presentation'><path d='M11.25 0v1.5h-10.5V0z' fill='currentColor'/></svg></button>
                                                </div>
                                            </label>
                                            <button id='add-to-cart-detail-btn' class='product-form__add-button button button--primary' type='button' onclick='addToCartFromDetailModal()'>
                                                <svg viewBox='0 0 24 24' role='img' aria-hidden='true'>
                                                    <path d='M7 8V7a5 5 0 0 1 10 0v1h3.5a.5.5 0 0 1 .49.61l-2 9.5A2.5 2.5 0 0 1 16.53 20H7.47a2.5 2.5 0 0 1-2.46-1.89l-2-9.5A.5.5 0 0 1 3.5 8zm1.5 0h7V7a3.5 3.5 0 0 0-7 0zM6.28 18.53a1 1 0 0 0 .97.77h9.08a1 1 0 0 0 .97-.77L19.1 9.5H4.9zM9 22a1 1 0 1 1-2 0 1 1 0 0 1 2 0zm8 0a1 1 0 1 1-2 0 1 1 0 0 1 2 0z' fill='currentColor'></path>
                                                </svg>
                                                <span>Comprar agora</span>
                                            </button>
                                        </div>
                                        <div class='payment-list pd'>
                                            <svg class='payment-list__item' viewBox='0 0 38 24' role='img' aria-labelledby='pi-master'><title id='pi-master'>Mastercard</title><path opacity='.07' d='M35 0H3C1.3 0 0 1.3 0 3v18c0 1.7 1.4 3 3 3h32c1.7 0 3-1.3 3-3V3c0-1.7-1.4-3-3-3z'></path><path fill='#fff' d='M35 1c1.1 0 2 .9 2 2v18c0 1.1-.9 2-2 2H3c-1.1 0-2-.9-2-2V3c0-1.1.9-2 2-2h32'></path><circle fill='#EB001B' cx='15' cy='12' r='7'></circle><circle fill='#F79E1B' cx='23' cy='12' r='7'></circle><path fill='#FF5F00' d='M22 12c0-2.4-1.2-4.5-3-5.7-1.8 1.3-3 3.4-3 5.7s1.2 4.5 3 5.7c1.8-1.2 3-3.3 3-5.7z'></path></svg>
                                            <svg class='payment-list__item' viewBox='0 0 38 24' xmlns='http://www.w3.org/2000/svg' role='img' width='38' height='24' aria-labelledby='pi-visa'><title id='pi-visa'>Visa</title><path opacity='.07' d='M35 0H3C1.3 0 0 1.3 0 3v18c0 1.7 1.4 3 3 3h32c1.7 0 3-1.3 3-3V3c0-1.7-1.4-3-3-3z'></path><path fill='#fff' d='M35 1c1.1 0 2 .9 2 2v18c0 1.1-.9 2-2 2H3c-1.1 0-2-.9-2-2V3c0-1.1.9-2 2-2h32'></path><path d='M28.3 10.1H28c-.4 1-.7 1.5-1 3h1.9c-.3-1.5-.3-2.2-.6-3zm2.9 5.9h-1.7c-.1 0-.1 0-.2-.1l-.2-.9-.1-.2h-2.4c-.1 0-.2 0-.2.2l-.3.9c0 .1-.1.1-.1.1h-2.1l.2-.5L27 8.7c0-.5.3-.7.8-.7h1.5c.1 0 .2 0 .2.2l1.4 6.5c.1.4.2.7.2 1.1.1.1.1.1.1.2zm-13.4-.3l.4-1.8c.1 0 .2.1.2.1.7.3 1.4.5 2.1.4.2 0 .5-.1.7-.2.5-.2.5-.7.1-1.1-.2-.2-.5-.3-.8-.5-.4-.2-.8-.4-1.1-.7-1.2-1-.8-2.4-.1-3.1.6-.4.9-.8 1.7-.8 1.2 0 2.5 0 3.1.2h.1c-.1.6-.2 1.1-.4 1.7-.5-.2-1-.4-1.5-.4-.3 0-.6 0-.9.1-.2 0-.3.1-.4.2-.2.2-.2.5 0 .7l.5.4c.4.2.8.4 1.1.6.5.3 1 .8 1.1 1.4.2.9-.1 1.7-.9 2.3-.5.4-.7.6-1.4.6-1.4 0-2.5.1-3.4-.2-.1.2-.1.2-.2.1zm-3.5.3c.1-.7.1-.7.2-1 .5-2.2 1-4.5 1.4-6.7.1-.2.1-.3.3-.3H18c-.2 1.2-.4 2.1-.7 3.2-.3 1.5-.6 3-1 4.5 0 .2-.1.2-.3.2M5 8.2c0-.1.2-.2.3-.2h3.4c.5 0 .9.3 1 .8l.9 4.4c0 .1 0 .1.1.2 0-.1.1-.1.1-.1l2.1-5.1c-.1-.1 0-.2.1-.2h2.1c0 .1 0 .1-.1.2l-3.1 7.3c-.1.2-.1.3-.2.4-.1.1-.3 0-.5 0H9.7c-.1 0-.2 0-.2-.2L7.9 9.5c-.2-.2-.5-.5-.9-.6-.6-.3-1.7-.5-1.9-.5L5 8.2z' fill='#142688'></path></svg>
                                            <svg class='payment-list__item' role='img' aria-labelledby='pi-elo' width='38' height='24' xmlns='http://www.w3.org/2000/svg' viewBox='0 0 38 24'><title id='pi-elo'>Elo</title><g fill-rule='nonzero' fill='none'><path d='M35 0H3C1.3 0 0 1.3 0 3v18c0 1.7 1.4 3 3 3h32c1.7 0 3-1.3 3-3V3c0-1.7-1.4-3-3-3z' fill='#000' opacity='.07'></path><path d='M35 1c1.1 0 2 .9 2 2v18c0 1.1-.9 2-2 2H3c-1.1 0-2-.9-2-2V3c0-1.1.9-2 2-2h32' fill='#FFF'></path><g fill='#000'><path d='M13.3 15.5c-.6.6-1.4.9-2.3.9-.6 0-1.2-.2-1.6-.5l-1.2 1.9c.8.6 1.8.9 2.8.9 1.5 0 2.9-.6 3.9-1.6l-1.6-1.6zm-2.1-7.7c-3 0-5.5 2.4-5.5 5.4 0 1.1.3 2.2.9 3.1l9.8-4.2c-.6-2.5-2.7-4.3-5.2-4.3zm-3.3 5.8v-.4c0-1.8 1.5-3.2 3.2-3.2 1 0 1.8.5 2.4 1.1l-5.6 2.5zm11.6-8.3v10.5l1.8.8-.9 2.1-1.8-.8c-.4-.2-.7-.4-.9-.7-.2-.3-.3-.7-.3-1.3V5.3h2.1zM26 10.2c.3-.1.7-.2 1-.2 1.5 0 2.8 1.1 3.1 2.6l2.2-.4c-.5-2.5-2.7-4.4-5.3-4.4-.6 0-1.2.1-1.7.3l.7 2.1zm-2.6 7.1l1.5-1.7c-.7-.6-1.1-1.4-1.1-2.4s.4-1.8 1.1-2.4l-1.5-1.7c-1.1 1-1.8 2.5-1.8 4.1 0 1.7.7 3.1 1.8 4.1zm6.7-3.4c-.3 1.5-1.6 2.6-3.1 2.6-.4 0-.7-.1-1-.2l-.7 2.1c.5.2 1.1.3 1.7.3 2.6 0 4.8-1.9 5.3-4.4l-2.2-.4z'></path></g></g></svg>
                                            <svg class='payment-list__item' role='img' aria-labelledby='pi-hypercard' viewBox='0 0 38 24' width='38' height='24' xmlns='http://www.w3.org/2000/svg'><title id='pi-hypercard'>Hypercard</title><g fill='none' fill-rule='evenodd'><path d='M35 0H3C1.3 0 0 1.3 0 3v18c0 1.7 1.4 3 3 3h32c1.7 0 3-1.3 3-3V3c0-1.7-1.4-3-3-3z' fill='#000' fill-rule='nonzero' opacity='.07'></path><path d='M35 1c1.1 0 2 .9 2 2v18c0 1.1-.9 2-2 2H3c-1.1 0-2-.9-2-2V3c0-1.1.9-2 2-2h32' fill='#FFF' fill-rule='nonzero'></path><path d='M11.9 5.1H8.6c-1.4.1-2.6.6-2.9 1.8-.2.6-.3 1.3-.4 2-.7 3.3-1.3 6.7-2 9.9h25.4c2 0 3.3-.4 3.7-2 .2-.7.3-1.5.5-2.3.6-3.1 1.3-6.2 1.9-9.4H11.9z' fill='#B3131B' fill-rule='nonzero'></path><path d='M6.38 9.31h.605v1.827h2.3V9.31h.605v4.421h-.605v-2.067h-2.3v2.067h-.604v-4.42zm4.364 1.213h.551v3.208h-.55v-3.208zm0-1.213h.551v.614h-.55V9.31zm3.36 3.74c.168-.212.252-.528.252-.95 0-.257-.037-.477-.111-.662-.14-.355-.398-.533-.77-.533-.376 0-.633.188-.771.563a2.23 2.23 0 00-.112.765c0 .248.037.46.112.635.14.333.397.5.77.5a.773.773 0 00.63-.318zm-2.032-2.527h.526v.428c.109-.147.227-.26.355-.34.183-.12.398-.181.644-.181.366 0 .676.14.93.42.255.28.383.68.383 1.2 0 .701-.184 1.203-.551 1.504a1.25 1.25 0 01-.813.286c-.242 0-.446-.053-.61-.16a1.408 1.408 0 01-.323-.31v1.646h-.541v-4.493zm5.477.074c.215.107.378.246.49.417.109.162.181.352.217.569.032.148.048.385.048.71h-2.362c.01.327.087.59.232.787.144.197.368.296.67.296.284 0 .51-.093.678-.28a.944.944 0 00.205-.376h.532c-.014.119-.06.25-.14.396a1.432 1.432 0 01-.266.357c-.165.16-.368.268-.61.325a1.873 1.873 0 01-.443.048c-.402 0-.742-.146-1.02-.438-.28-.292-.419-.7-.419-1.227 0-.517.14-.938.421-1.26.281-.324.648-.485 1.102-.485.229 0 .45.054.665.16zm.199 1.265a1.403 1.403 0 00-.154-.562c-.148-.261-.396-.392-.743-.392a.824.824 0 00-.626.27c-.169.18-.258.408-.268.684h1.79zm1.237-1.354h.514v.557c.042-.108.146-.24.31-.396a.804.804 0 01.62-.23l.124.012v.572a.81.81 0 00-.178-.015c-.273 0-.482.088-.629.263a.92.92 0 00-.22.607v1.853h-.541v-3.223zm4.166.172c.228.176.365.48.411.912h-.526a.972.972 0 00-.22-.495c-.115-.132-.298-.198-.55-.198-.346 0-.593.169-.741.506-.097.219-.145.489-.145.81 0 .323.068.594.205.815.136.22.351.331.644.331.225 0 .403-.068.534-.206.132-.137.222-.325.273-.564h.526c-.06.427-.21.74-.451.937-.241.198-.549.297-.924.297-.422 0-.758-.154-1.008-.462-.251-.308-.377-.693-.377-1.154 0-.566.138-1.007.413-1.322a1.332 1.332 0 011.05-.472c.363 0 .659.088.886.265zm1.54 2.564c.114.09.25.135.406.135.19 0 .375-.044.554-.132a.745.745 0 00.451-.72v-.436a.927.927 0 01-.256.106 2.18 2.18 0 01-.307.06l-.328.042a1.255 1.255 0 00-.442.123c-.167.095-.25.245-.25.452 0 .156.057.28.172.37zm1.14-1.466c.125-.016.208-.068.25-.156a.476.476 0 00.036-.208c0-.185-.065-.318-.197-.402-.131-.083-.32-.125-.564-.125-.283 0-.484.077-.602.23a.752.752 0 00-.13.375h-.505c.01-.397.139-.673.387-.829a1.59 1.59 0 01.862-.233c.38 0 .687.072.924.217.235.144.352.369.352.674v1.857c0 .056.012.101.035.135.023.034.071.051.146.051a.824.824 0 00.177-.018v.4c-.084.025-.148.04-.192.046a1.408 1.408 0 01-.181.009c-.187 0-.322-.067-.406-.199a.767.767 0 01-.094-.298c-.11.145-.269.27-.475.376a1.47 1.47 0 01-.683.16c-.3 0-.544-.091-.733-.273a.905.905 0 01-.285-.681c0-.3.094-.531.28-.695.187-.165.432-.266.735-.304l.863-.109zm1.716-1.27h.514v.557c.043-.108.146-.24.31-.396a.804.804 0 01.62-.23l.124.012v.572a.81.81 0 00-.178-.015c-.273 0-.482.088-.629.263a.92.92 0 00-.22.607v1.853h-.541v-3.223zm2.6 2.516c.147.233.381.35.704.35a.745.745 0 00.619-.324c.161-.216.242-.525.242-.929 0-.407-.083-.708-.25-.904a.78.78 0 00-.617-.294.814.814 0 00-.663.313c-.17.21-.255.516-.255.921 0 .345.074.634.22.867zm1.216-2.417c.096.06.206.166.328.316V9.295h.52v4.436h-.487v-.448a1.172 1.172 0 01-.448.43c-.173.089-.37.133-.593.133-.36 0-.67-.151-.933-.453-.263-.302-.394-.704-.394-1.206 0-.469.12-.876.36-1.22.239-.344.582-.516 1.027-.516.247 0 .453.052.62.156z' fill='#FFF'></path></g></svg>
                                            <svg class='payment-list__item' xmlns='http://www.w3.org/2000/svg' role='img' viewBox='0 0 38 24' width='38' height='24' aria-labelledby='pi-american_express'><title id='pi-american_express'>American Express</title><g fill='none'><path fill='#000' d='M35,0 L3,0 C1.3,0 0,1.3 0,3 L0,21 C0,22.7 1.4,24 3,24 L35,24 C36.7,24 38,22.7 38,21 L38,3 C38,1.3 36.6,0 35,0 Z' opacity='.07'></path><path fill='#006FCF' d='M35,1 C36.1,1 37,1.9 37,3 L37,21 C37,22.1 36.1,23 35,23 L3,23 C1.9,23 1,22.1 1,21 L1,3 C1,1.9 1.9,1 3,1 L35,1'></path><path fill='#FFF' d='M8.971,10.268 L9.745,12.144 L8.203,12.144 L8.971,10.268 Z M25.046,10.346 L22.069,10.346 L22.069,11.173 L24.998,11.173 L24.998,12.412 L22.075,12.412 L22.075,13.334 L25.052,13.334 L25.052,14.073 L27.129,11.828 L25.052,9.488 L25.046,10.346 L25.046,10.346 Z M10.983,8.006 L14.978,8.006 L15.865,9.941 L16.687,8 L27.057,8 L28.135,9.19 L29.25,8 L34.013,8 L30.494,11.852 L33.977,15.68 L29.143,15.68 L28.065,14.49 L26.94,15.68 L10.03,15.68 L9.536,14.49 L8.406,14.49 L7.911,15.68 L4,15.68 L7.286,8 L10.716,8 L10.983,8.006 Z M19.646,9.084 L17.407,9.084 L15.907,12.62 L14.282,9.084 L12.06,9.084 L12.06,13.894 L10,9.084 L8.007,9.084 L5.625,14.596 L7.18,14.596 L7.674,13.406 L10.27,13.406 L10.764,14.596 L13.484,14.596 L13.484,10.661 L15.235,14.602 L16.425,14.602 L18.165,10.673 L18.165,14.603 L19.623,14.603 L19.647,9.083 L19.646,9.084 Z M28.986,11.852 L31.517,9.084 L29.695,9.084 L28.094,10.81 L26.546,9.084 L20.652,9.084 L20.652,14.602 L26.462,14.602 L28.076,12.864 L29.624,14.602 L31.499,14.602 L28.987,11.852 L28.986,11.852 Z'></path></g></svg>
                                            <svg class='payment-list__item' viewBox='0 0 38 24' xmlns='http://www.w3.org/2000/svg' role='img' width='38' height='24' aria-labelledby='pi-diners_club'><title id='pi-diners_club'>Diners Club</title><path opacity='.07' d='M35 0H3C1.3 0 0 1.3 0 3v18c0 1.7 1.4 3 3 3h32c1.7 0 3-1.3 3-3V3c0-1.7-1.4-3-3-3z'></path><path fill='#fff' d='M35 1c1.1 0 2 .9 2 2v18c0 1.1-.9 2-2 2H3c-1.1 0-2-.9-2-2V3c0-1.1.9-2 2-2h32'></path><path d='M12 12v3.7c0 .3-.2.3-.5.2-1.9-.8-3-3.3-2.3-5.4.4-1.1 1.2-2 2.3-2.4.4-.2.5-.1.5.2V12zm2 0V8.3c0-.3 0-.3.3-.2 2.1.8 3.2 3.3 2.4 5.4-.4 1.1-1.2 2-2.3 2.4-.4.2-.4.1-.4-.2V12zm7.2-7H13c3.8 0 6.8 3.1 6.8 7s-3 7-6.8 7h8.2c3.8 0 6.8-3.1 6.8-7s-3-7-6.8-7z' fill='#3086C8'></path></svg>
                                            <div style='width:100%;background-color:#f6f6f8;border-radius:10px;margin-top:3px;'><p style='margin:0;padding:0;text-align:center;font-size:10px;'><b style='color:#3A2A2F;'>PARCELE SUAS COMPRAS NAS MELHORES BANDEIRAS</b></p></div>
                                        </div>
                                        <div id='badges-product'>
                                            <div class='badge'>
                                                <div class='badge-icon'><svg viewBox='0 0 24 24' aria-hidden='true'><rect x='5' y='10' width='14' height='10' rx='2'/><path d='M8 10V7a4 4 0 0 1 8 0v3'/></svg></div>
                                                <div class='badge-text'><p class='highlight-text'>Compra segura</p><p>Pagamento protegido com criptografia.</p></div>
                                            </div>
                                            ${phone ? `<div class='badge'><div class='badge-icon'><svg viewBox='0 0 24 24' aria-hidden='true'><path d='M8.2 4.5 10 8 8.3 9.8c1.1 2.2 2.9 4 5.1 5.1l1.8-1.7 3.5 1.8v2.5c0 1.1-.9 2-2 2C10 19.5 4.5 14 4.5 7.3c0-1.1.9-2 2-2h1.7Z'/></svg></div><div class='badge-text'><p class='highlight-text'>Atendimento direto</p><p>${htmlEscape(phone)}</p></div></div>`:''}
                                            ${email ? `<div class='badge'><div class='badge-icon'><svg viewBox='0 0 24 24' aria-hidden='true'><rect x='3.5' y='5.5' width='17' height='13' rx='2'/><path d='m5 8 7 5 7-5'/></svg></div><div class='badge-text'><p class='highlight-text'>E-mail de suporte</p><p>${htmlEscape(email)}</p></div></div>`:''}
                                        </div>
                                        <div id='simulator-shipping'>
                                            <strong>Calcule o frete</strong>
                                            <div class='ss_form'>
                                                <input type='text' id='simulator-cep-input' placeholder='Digite seu CEP'>
                                                <button type='button' class='search_zipcode' onclick='simulateProductShipping()'>Calcular</button>
                                            </div>
                                            <div class='sr_title' id='simulator-shipping-info'>Informe o CEP para visualizar prazo e valor.</div>
                                        </div>
                                        <div class='pdp-accordions'>
                                            <details open>
                                                <summary><span>Descrição do produto</span><i></i></summary>
                                                <p class='product-detail-description'>${htmlEscape(p.description||'Descrição indisponível no momento.')}</p>
                                            </details>
                                            <details>
                                                <summary><span>Entrega e retirada</span><i></i></summary>
                                                <p>Consulte o prazo usando seu CEP. As opções disponíveis são apresentadas antes da confirmação do pedido.</p>
                                            </details>
                                            <details>
                                                <summary><span>Pagamento</span><i></i></summary>
                                                <p>Escolha a forma de pagamento disponível no checkout. Os valores e condições são confirmados antes da finalização.</p>
                                            </details>
                                        </div>
                                    </div>
                                </div>
                            </div>
                            </section>
                            ${productReviewsHTML}
                            ${relatedProductsHTML}
                            ${newsletterHTML}
                            ${footerHTML}
                        </div>
                    `;
                    container.innerHTML = detailHTML;
                    const modalMenuToggle = container.querySelector('.menu-toggle');
                    const modalNavMenu = container.querySelector('#primary-menu-modal');
                    if (modalMenuToggle && modalNavMenu){
                        const closeModalMenu = ()=>{
                            modalNavMenu.classList.remove('open');
                            modalMenuToggle.setAttribute('aria-expanded', 'false');
                        };
                        modalMenuToggle.addEventListener('click', ()=>{
                            const isOpen = modalNavMenu.classList.toggle('open');
                            modalMenuToggle.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
                        });
                        modalNavMenu.querySelectorAll('a').forEach(link=>{
                            link.addEventListener('click', closeModalMenu);
                        });
                    }
                    const qtyInput = container.querySelector('#number');
                    if (qtyInput){
                        qtyInput.value = qty;
                        qtyInput.addEventListener('input', (ev)=> setQuantityFromInput(ev.target.value));
                        qtyInput.addEventListener('blur', (ev)=> setQuantityFromInput(ev.target.value));
                    }
                    const modalSearchInput = document.getElementById('search-input-modal');
                    if (modalSearchInput){
                        const primarySearch = document.getElementById('search-input');
                        if (primarySearch) modalSearchInput.value = primarySearch.value;
                        modalSearchInput.addEventListener('input', (ev)=>{
                            const main = document.getElementById('search-input');
                            if (main) main.value = ev.target.value;
                            filterAndRender();
                        });
                        modalSearchInput.addEventListener('keyup', (ev)=>{ if (ev.key === 'Enter') filterAndRender(); });
                    }
                    setupAccountArea(auth, {
                        areaId: 'account-area-modal',
                        guestBtnId: 'account-guest-btn-modal',
                        loggedBtnId: 'account-logged-btn-modal',
                        dropdownId: 'account-dropdown-modal',
                        ordersBtnId: 'account-orders-btn-modal',
                        profileBtnId: 'account-profile-btn-modal',
                        emailId: 'account-user-email-modal'
                    });
                    bindProductReviews(p);
                    const mainImageEl = document.getElementById('product-main-image');
                    container.querySelectorAll('.product-thumb').forEach(btn=>{
                        btn.addEventListener('click', ()=>{
                            const img = btn.dataset.img;
                            if (img && mainImageEl) mainImageEl.src = img;
                            container.querySelectorAll('.product-thumb').forEach(b=> b.classList.remove('active'));
                            btn.classList.add('active');
                        });
                    });
                    updateDetailPrice();
                    initStickyCTA();
                    modal.classList.add('active');
                    document.body.classList.add('product-page-mode');
                    document.getElementById('overlay')?.classList.remove('active');
                    window.scrollTo({ top: 0, behavior: 'auto' });
                    if (!options.skipHistory){
                        const slug = getProductSlug(p);
                        const stateObj = { view: 'product', productId: p.id };
                        if (options.fromURL){
                            history.replaceState(stateObj, '', `/produtos/${slug}`);
                            productOpenedFromRouting = false;
                        } else {
                            history.pushState(stateObj, '', `/produtos/${slug}`);
                            productOpenedFromRouting = true;
                        }
                    } else if (options.fromURL){
                        const slug = getProductSlug(p);
                        history.replaceState({ view:'product', productId:p.id }, '', `/produtos/${slug}`);
                        productOpenedFromRouting = false;
                    }
                }
function closeProductModal(options={}){
    teardownStickyCTA();
    document.body.classList.remove('product-page-mode');
    document.getElementById('product-modal').classList.remove('active');
    document.getElementById('overlay').classList.remove('active');
    window.scrollTo({ top: 0, behavior: 'smooth' });
    if (!options.skipHistory && window.location.pathname.startsWith('/produtos/')){
        if (productOpenedFromRouting){
            productOpenedFromRouting = false;
            history.back();
        } else {
            history.replaceState({}, '', '/');
        }
    }
}

                // Navegação: link "Produtos" vira página (/produtos) sem scroll até a seção.
                function navigateToProductsIndex(){
                    try {
                        history.pushState({ view: 'products' }, '', '/produtos');
                    } catch(e) {
                        // Fallback: navega normal
                        window.location.href = '/produtos';
                        return;
                    }
                    handleRouteChange();
                }
                function updateAddonQuantity(name,delta){ selectedAddons[name]=Math.max(0,(selectedAddons[name]||0)+delta); const span=document.getElementById(`addon-qty-${cssEscape(name)}`); if(span) span.textContent=selectedAddons[name]; updateDetailPrice(); }
                function syncQuantityInput(){ const el=document.getElementById('number'); if(el) el.value = qty; }
                function changeMainQty(d){
                    qty = Math.max(1, qty + d);
                    syncQuantityInput();
                    updateDetailPrice();
                }
                function setQuantityFromInput(val){
                    const parsed = Math.max(1, parseInt(val, 10) || 1);
                    qty = parsed;
                    syncQuantityInput();
                    updateDetailPrice();
                }
                function increaseValue(){ changeMainQty(1); }
                function decreaseValue(){ changeMainQty(-1); }
                function updateDetailPrice(){
                    if(!current) return;
                    let base=0;
                    if(current.productType==='variable'){
                        const sel=document.querySelector('input[name="product-size"]:checked');
                        if(sel) base=Number(current.prices?.[sel.value]||0);
                    } else base=Number(current.price||0);
                    let add=0;
                    (current.modifiers||[]).forEach(a=>{
                        const q=selectedAddons[a.name]||0;
                        add += (a.price||0)*q;
                    });
                    let qTot=0;
                    document.querySelectorAll('.product-question-group input:checked').forEach(i=> qTot += Number(i.dataset.price||0));
                    const unit=base+add+qTot;
                    const total=unit*qty;
                    const btn=document.getElementById('add-to-cart-detail-btn');
                    if(btn){
                        const priceLabel = btn.querySelector('.cta-price');
                        if(priceLabel) priceLabel.textContent = formatBRL(total);
                        btn.setAttribute('data-total', formatBRL(total));
                    }
                    const price=document.getElementById('product-detail-price');
                    if(price) price.textContent=formatBRL(unit);
                    updatePaymentHighlights(unit);
                }
	                function updatePaymentHighlights(unitPrice){
	                    const pixValue = unitPrice * 0.95;
	                    const pixEl = document.getElementById('pix-price');
	                    if (pixEl) pixEl.textContent = formatBRL(pixValue);
	                    const pixSavingsEl = document.getElementById('pix-savings-text');
	                    if (pixSavingsEl) pixSavingsEl.textContent = `Pague com pix e economize ${formatBRL(unitPrice - pixValue)}`;
	                    const cfg = getInstallmentConfig();
	                    const max = Math.max(1, cfg.max);
	                    const enabled = !!cfg.enabled && unitPrice > 0 && max > 1;
	                    const summaryEl = document.querySelector('.price-installment');
	                    if (summaryEl) summaryEl.style.display = enabled ? '' : 'none';

	                    const countEl = document.getElementById('installment-count');
	                    if (countEl) countEl.textContent = `${max}x`;

	                    const valueEl = document.getElementById('installment-value');
	                    const noteEl = document.getElementById('installment-note');
	                    const maxIsFree = cfg.allInterestFree || cfg.interestRate === 0 || max <= cfg.interestFree;
	                    if (valueEl) {
	                        const perMax = maxIsFree ? (unitPrice / max) : calculateInstallmentValue(unitPrice, max, cfg.interestRate);
	                        valueEl.textContent = formatBRL(perMax);
	                    }
	                    if (noteEl) noteEl.textContent = enabled ? (maxIsFree ? ' sem juros' : ' com juros') : '';

	                    const left = document.getElementById('installments-list-left');
	                    const right = document.getElementById('installments-list-right');
	                    if (left && right) {
	                        left.innerHTML = '';
	                        right.innerHTML = '';
	                        if (!enabled) {
	                            left.innerHTML = `<li><span>Parcelamento indisponível</span></li>`;
	                        } else {
	                            const split = Math.ceil(max / 2);
	                            for (let n = 1; n <= max; n++) {
	                                const isFree = cfg.allInterestFree || cfg.interestRate === 0 || n <= cfg.interestFree;
	                                const per = isFree ? (unitPrice / n) : calculateInstallmentValue(unitPrice, n, cfg.interestRate);
	                                const note = isFree ? 'sem juros' : 'com juros';
	                                const liHtml = `<li data-installment='${n}'><span><strong>${n}x</strong> de <span class='installment-amount'>${formatBRL(per)}</span> <span>${note}</span></span></li>`;
	                                (n <= split ? left : right).insertAdjacentHTML('beforeend', liHtml);
	                            }
	                        }
	                    }
	                    const boletoEl = document.getElementById('boleto-value');
	                    if (boletoEl) boletoEl.textContent = formatBRL(unitPrice);
	                }
                function addToCartFromDetailModal(){ if(!current) return; // validate
                    let valid=true; const answers=[]; document.querySelectorAll('.product-question-group').forEach(g=>{ const req=g.dataset.required==='true'; const min=parseInt(g.dataset.min||'0',10); const ch=g.querySelectorAll('input:checked'); if(req && ch.length<min) valid=false; ch.forEach(i=> answers.push({question:g.querySelector('h3').innerText.replace(' Obrigatório',''), answer:i.value, price:Number(i.dataset.price||0)})); }); if(!valid){ showToast('Responda as opções obrigatórias.'); return; }
                    let sizeAbbr=null, sizeName=null, base=0, name=current.name; if(current.productType==='variable'){ const sel=document.querySelector('input[name="product-size"]:checked'); if(!sel){ showToast('Selecione um tamanho.'); return; } sizeAbbr=sel.value; const g=state.sizeGroups.find(sg=>sg.id===current.sizeGroupId); sizeName=g? g.sizes[sizeAbbr] : sizeAbbr; base=Number(current.prices?.[sizeAbbr]||0); name = `${current.name} (${sizeName})`; } else base=Number(current.price||0);
                    const addonsSel=[]; let addTot=0; (current.modifiers||[]).forEach(a=>{ const q=selectedAddons[a.name]||0; if(q>0){ addonsSel.push({...a,quantity:q}); addTot += (a.price||0)*q; }});
                    const qTot = answers.reduce((s,a)=> s+Number(a.price||0),0);
                    const unit = base+addTot+qTot; const itemTotal=unit*qty; const cartItemId = sizeAbbr? `${current.id}_${sizeAbbr}`: current.id;
                    const obs=(document.getElementById('product-detail-observations')?.value||'').trim();
                    const existing = state.cart.findIndex(i=> i.cartItemId===cartItemId && JSON.stringify(i.selectedAddons||[])===JSON.stringify(addonsSel) && JSON.stringify(i.selectedAnswers||[])===JSON.stringify(answers) && (i.observations||'')===obs);
                    if (existing>-1){ state.cart[existing].quantity += qty; state.cart[existing].itemTotalPrice += itemTotal; }
                    else { state.cart.push({ cartItemId, id: current.id, name, image:current.image || '', basePrice:base, quantity:qty, selectedAddons:addonsSel, selectedAnswers:answers, observations:obs, unitPrice:unit, itemTotalPrice:itemTotal, sizeAbbr, sizeName, cartId: Date.now()+Math.random() }); }
                    updateCartDisplay(); closeProductModal(); showToast(`${name} adicionado ao carrinho.`);
                }

                function initStickyCTA(){
                    const stickyBtn=document.getElementById('product-sticky-cta');
                    if(!stickyBtn) return;
                    stickyBtn.onclick = ()=> addToCartFromDetailModal();
                    stickyBtn.classList.remove('visible');
                    stickyBtn.setAttribute('hidden','hidden');
                    if(stickyCTAObserver){ stickyCTAObserver.disconnect(); stickyCTAObserver=null; }
                    const target=document.querySelector('.product-form__payment-container');
                    if(!target) return;
                    stickyBtn.removeAttribute('hidden');
                    stickyCTAObserver=new IntersectionObserver((entries)=>{
                        const isVisible = entries.some(entry=> entry.isIntersecting);
                        stickyBtn.classList.toggle('visible', !isVisible);
                    }, { threshold: 0.25 });
                    stickyCTAObserver.observe(target);
                }

                function teardownStickyCTA(){
                    if(stickyCTAObserver){
                        stickyCTAObserver.disconnect();
                        stickyCTAObserver=null;
                    }
                    const stickyBtn=document.getElementById('product-sticky-cta');
                    if(stickyBtn){
                        stickyBtn.classList.remove('visible');
                        stickyBtn.setAttribute('hidden','hidden');
                    }
                }

                function updateCartDisplay(){
                    const cont=document.getElementById('cart-items'); const countEl=document.getElementById('cart-count'); const totalEl=document.getElementById('cart-total'); const modalCountEl=document.getElementById('cart-count-modal');
                    let totalItems=0, grand=0;
                    if (!state.cart.length){
                        cont.innerHTML = `
                            <div class="cart-empty-state">
                                <span class="cart-empty-icon">
                                    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 8V7a5 5 0 0 1 10 0v1h3l-1.7 10.1A2.3 2.3 0 0 1 16 20H8a2.3 2.3 0 0 1-2.3-1.9L4 8h3Zm1.5 0h7V7a3.5 3.5 0 0 0-7 0v1Z"/></svg>
                                </span>
                                <strong>Seu carrinho está vazio</strong>
                                <span>Adicione produtos para continuar o pedido.</span>
                            </div>
                        `;
                    } else {
                        cont.innerHTML = state.cart.map((it,idx)=>{
                            totalItems += it.quantity;
                            grand += it.itemTotalPrice;
                            const product = state.products.find(product=>String(product.id) === String(it.id));
                            const image = htmlEscape(it.image || product?.image || '');
                            const addonsHtml = (it.selectedAddons?.length)
                                ? `<div class="cart-item-options">${it.selectedAddons.map(a=> `${a.quantity}x ${htmlEscape(a.name)} (+ ${formatBRL(a.price)})`).join('<br>')}</div>`
                                : '';
                            const answersHtml = (it.selectedAnswers?.length)
                                ? `<div class="cart-item-options">${it.selectedAnswers.map(a=> `${htmlEscape(a.question)}: ${htmlEscape(a.answer)} ${a.price>0?`(+ ${formatBRL(a.price)})`:''}`).join('<br>')}</div>`
                                : '';
                            const observationsHtml = it.observations
                                ? `<div class="cart-item-options">Obs: ${htmlEscape(it.observations)}</div>`
                                : '';
                            const per = it.unitPrice || (it.itemTotalPrice/it.quantity);
                            return `
                                <article class="cart-item">
                                    <div class="cart-item-media">
                                        ${image
                                            ? `<img src="${image}" alt="" loading="lazy">`
                                            : `<span>${productImagePlaceholderMarkup()}</span>`}
                                    </div>
                                    <div class="cart-item-info">
                                        <div class="cart-item-heading">
                                            <div>
                                                <div class="cart-item-name">${htmlEscape(it.name)}</div>
                                                <div class="cart-item-unit">${formatBRL(per)} cada</div>
                                            </div>
                                            <button class="cart-item-remove" type="button" onclick="__rm(${idx})" aria-label="Remover ${htmlEscape(it.name)}">×</button>
                                        </div>
                                        ${addonsHtml}${answersHtml}${observationsHtml}
                                        <div class="cart-item-bottom">
                                            <div class="cart-item-quantity">
                                                <button type="button" onclick="__qty(${idx},-1)" aria-label="Diminuir quantidade">−</button>
                                                <span>${it.quantity}</span>
                                                <button type="button" onclick="__qty(${idx},1)" aria-label="Aumentar quantidade">+</button>
                                            </div>
                                            <strong>${formatBRL(it.itemTotalPrice)}</strong>
                                        </div>
                                    </div>
                                </article>
                            `;
                        }).join('');
                    }
                    countEl.textContent = totalItems; if (modalCountEl) modalCountEl.textContent = totalItems; totalEl.textContent = formatBRL(grand);
                    const titleCount = document.getElementById('cart-title-count');
                    if (titleCount) titleCount.textContent = `${totalItems} ${totalItems === 1 ? 'item' : 'itens'}`;
                    // If order modal open, refresh summary
                    if (document.getElementById('order-form-modal')?.classList.contains('active')) {
                        renderCheckoutSummary();
                    }
                }
                window.__qty = function(idx,d){ const it=state.cart[idx]; if(!it) return; it.quantity+=d; if(it.quantity<=0) state.cart.splice(idx,1); else it.itemTotalPrice = it.unitPrice*it.quantity; updateCartDisplay(); };
                window.__rm = function(idx){ if(!state.cart[idx]) return; const n=state.cart[idx].name; state.cart.splice(idx,1); updateCartDisplay(); showToast(`${n} removido.`); };

                // Checkout
                const orderFormModal=document.getElementById('order-form-modal');
                document.getElementById('close-order-form')?.addEventListener('click', ()=> orderFormModal.classList.remove('active'));
                document.getElementById('submit-order')?.addEventListener('click', submitOrder);
                document.getElementById('delivery-type')?.addEventListener('change', (e)=>{ const isDelivery=e.target.value==='delivery'; const g=document.getElementById('address-group'); if (g) g.style.display=isDelivery?'block':'none'; const ids=['cep','address-street','address-neighborhood','address-city','address-uf','address-number','address-complement']; ids.forEach(id=>{ const el=document.getElementById(id); if (el){ el.required = isDelivery && (id==='cep' || id==='address-number'); if(!isDelivery) el.value=''; }}); const cr=document.getElementById('cep-result'); if (cr && !isDelivery) cr.textContent=''; state.cepData = isDelivery ? state.cepData : null; renderCheckoutSummary(); });
                // Steps logic
                let checkoutStep = 1;
                function setStep(n){ checkoutStep=n; ['step-1','step-2','step-3'].forEach((id,i)=>{ const el=document.getElementById(id); if(!el) return; if (i+1>n) el.classList.add('disabled'); else el.classList.remove('disabled'); }); }
                setStep(1);
                document.getElementById('to-shipping-btn')?.addEventListener('click', ()=>{
                    if (!document.getElementById('customer-name').value.trim()) return showToast('Informe seu nome.');
                    if (!document.getElementById('customer-email').value.trim()) return showToast('Informe seu e-mail.');
                    const cpfVal = document.getElementById('customer-cpf').value.trim();
                    if (!cpfVal) return showToast('Informe seu CPF.');
                    if (!isValidCPF(cpfVal)) { showToast('CPF inválido.'); document.getElementById('customer-cpf').focus(); return; }
                    if (!document.getElementById('customer-phone').value.replace(/\D/g,'').length) return showToast('Informe seu WhatsApp.');
                    setStep(2);
                });
                document.getElementById('to-payment-btn')?.addEventListener('click', async ()=>{
                    const isDelivery=(document.getElementById('delivery-type')?.value||'delivery')==='delivery';
                    if (isDelivery){
                        const addressStr = await composeDeliveryAddress(true);
                        if (!addressStr) return; // composeDeliveryAddress se encarrega dos toasts
                    }
                    setStep(3);
                });
                // Coupon
                state.coupon=null;
                document.getElementById('coupon-apply-btn')?.addEventListener('click', ()=>{
                    const code=(document.getElementById('coupon-input')?.value||'').trim().toUpperCase();
                    if (!code){ showToast('Informe um cupom.'); return; }
                    const accepted=['10OFF','OFF10','DESCONTO10'];
                    if (!accepted.includes(code)) { showToast('Cupom inválido'); return; }
                    state.coupon = { code, percent: 10 };
                    renderCheckoutSummary();
                    showToast('Cupom aplicado!');
                });
                function checkout(){
                    if(!state.cart.length){ showToast('Seu carrinho está vazio!'); return; }
                    // Fecha o carrinho/overlay antes de abrir o checkout
                    try { document.getElementById('cart-sidebar')?.classList.remove('active'); } catch(e){}
                    try { document.getElementById('overlay')?.classList.remove('active'); } catch(e){}
                    renderCheckoutSummary(); setStep(1); orderFormModal.classList.add('active');
                }
                function renderCheckoutSummary(){
                    const list = state.cart;
                    const wrap = document.getElementById('checkout-summary'); if (!wrap) return;
                    if (!list.length){ wrap.innerHTML = '<p style="color:var(--text-secondary);">Seu carrinho está vazio.</p>'; return; }
                    let subtotal=0; wrap.innerHTML = list.map((it,idx)=>{
                        subtotal += it.itemTotalPrice;
                        const left = `<div><div style='font-weight:600'>${it.name}</div><div style='font-size:12px;color:var(--text-secondary)'>${formatBRL(it.unitPrice)} cada</div></div>`;
                        const right = `<div style='display:flex;align-items:center;gap:8px;'>
                            <button class='addon-btn' onclick='__qty(${idx},-1)'>-</button>
                            <span class='addon-quantity'>${it.quantity}</span>
                            <button class='addon-btn' onclick='__qty(${idx},1)'>+</button>
                            <div style='min-width:80px;text-align:right;font-weight:700;'>${formatBRL(it.itemTotalPrice)}</div>
                        </div>`;
                        return `<div class='order-summary-item' style='align-items:center;'>${left}${right}</div>`;
                    }).join('');
                    const isDelivery = (document.getElementById('delivery-type')?.value||'delivery')==='delivery';
                    // Frete via Correios (se disponível) ou taxa fixa
                    const shipping = state.shipping?.selected || null;
                    const deliveryFee = isDelivery ? (shipping?.price || state.settings.values?.deliveryFee || 0) : 0;
                    const discount = state.coupon ? Math.round(subtotal * (state.coupon.percent/100)) : 0;
                    const total = subtotal - discount + deliveryFee;
                    wrap.innerHTML += `<div class='order-summary-item'><div>Subtotal</div><div id='summary-subtotal-value'>${formatBRL(subtotal)}</div></div>`;
                    if (discount>0) wrap.innerHTML += `<div class='order-summary-item'><div>Desconto (${state.coupon.percent}%)</div><div id='summary-discount-value'>- ${formatBRL(discount)}</div></div>`;
                    // Shipping UI
                    wrap.innerHTML += `<div class='order-summary-item'><div>Entrega</div><div id='summary-delivery-value'>${formatBRL(deliveryFee)}</div></div>`;
                    wrap.innerHTML += `<div id='shipping-options' style='margin-top:8px;'></div>`;
                    wrap.innerHTML += `<div class='order-summary-total'><div>Total</div><div id='summary-total-value'>${formatBRL(total)}</div></div>`;

                    // Render shipping options if we have destination CEP
                    const dest = normalizeCEP(document.getElementById('cep')?.value||'');
                    if (isDelivery && dest.length===8) {
                        renderOrFetchShippingOptions(dest, subtotal);
                    }
                }
                async function submitOrder(){
                    const name=(document.getElementById('customer-name')?.value||'').trim();
                    const phone=(document.getElementById('customer-phone')?.value||'').replace(/\D/g,'');
                    const dt=document.getElementById('delivery-type')?.value||'delivery';
                    const isDelivery=dt==='delivery';
                    const address=isDelivery? (await composeDeliveryAddress(true)) : 'Retirada';
        const pm=(document.querySelector('input[name="pm"]:checked')?.value) || (document.getElementById('payment-method')?.value) || 'money';
                    if(!name){ showToast('Informe seu nome.'); return; }
                    if(!phone){ showToast('Informe seu telefone.'); return; }
                    if(isDelivery && !address){ showToast('Informe o endereço.'); return; }
                    const emailVal = auth.currentUser?.email || (document.getElementById('customer-email')?.value||'').trim();
                    if ((pm==='pix'||pm==='card') && !emailVal){ showToast('Informe um e-mail para pagamento online.'); return; }
                    const cpfDigitsSub = (document.getElementById('customer-cpf')?.value||'').replace(/\D/g,'');
                    if (!isValidCPF(cpfDigitsSub)) { showToast('CPF inválido.'); document.getElementById('customer-cpf')?.focus(); return; }
                    const shippingSel = isDelivery ? (state.shipping?.selected || null) : null;
                    const deliveryFeeVal = isDelivery ? (shippingSel?.price || state.settings.values?.deliveryFee || 0) : 0;
        const orderData = { customerName:name, phone, deliveryType:dt, address, paymentMethod:pm, items: state.cart, deliveryFee: deliveryFeeVal, ownerId: state.ownerId, payerEmail: emailVal, payerCpf: cpfDigitsSub, couponCode: (state.coupon?.code||''), shipping: shippingSel ? { serviceCode: shippingSel.code, serviceName: shippingSel.name, price: shippingSel.price, etaDays: shippingSel.prazo } : null };
                    try {
                        let res;
                        if (auth.currentUser){ const tok=await auth.currentUser.getIdToken(); const r=await fetch(`${window.PDV_CONFIG.apiBase}/orders`,{method:'POST', headers:{'Content-Type':'application/json','Authorization':`Bearer ${tok}`}, body:JSON.stringify(orderData)}); res=await r.json(); if(!r.ok) throw new Error(res.error||'Erro no servidor'); }
                        else { const r=await fetch(`${window.PDV_CONFIG.apiBase}/public/orders`,{method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(orderData)}); res=await r.json(); if(!r.ok) throw new Error(res.error||'Erro no servidor'); }
                        await handleOrderSuccess(res, pm);
                    } catch(e){ console.error(e); showToast(`Erro ao enviar o pedido: ${e.message||e}`); }
                }
                async function handleOrderSuccess(result, pm){
                    const confirmation=document.getElementById('confirmation-modal'); const details=document.getElementById('confirmation-details');
                    orderFormModal.classList.remove('active');
                    const orderId=result.orderId; const total=result.orderTotal || state.cart.reduce((s,i)=>s+i.itemTotalPrice,0) + (state.settings.values?.deliveryFee||0);
                    if (pm==='pix' || pm==='card'){
                        const cfg = await getMPConfig();
                        if (!cfg.mp_connected){ confirmation.classList.add('active'); details.innerHTML = `<strong>Pedido:</strong> ${orderId}`; state.cart=[]; updateCartDisplay(); showToast('Pedido enviado! Pagamento na entrega/retirada.'); return; }
                        // open payment
                        openPayment(pm, orderId, total, cfg);
                    } else {
                        confirmation.classList.add('active'); details.innerHTML = `<strong>Pedido:</strong> ${orderId}`; state.cart=[]; updateCartDisplay(); showToast('Pedido enviado com sucesso!');
                    }
                }

                // Orders modal
                function openMyOrdersModal(){ const user=auth.currentUser; if(!user){ document.getElementById('auth-modal')?.classList.add('active'); return; } const modal=document.getElementById('my-orders-modal'); const list=document.getElementById('my-orders-list'); list.innerHTML='<p style="padding:20px;">Carregando...</p>'; modal.classList.add('active'); fetchAndRenderUserOrders(user.uid); }
                document.getElementById('close-my-orders-btn')?.addEventListener('click', ()=>{ document.getElementById('my-orders-modal')?.classList.remove('active'); });
                window.openMyOrdersModal = openMyOrdersModal;
                async function fetchAndRenderUserOrders(uid){ try{ const snap = await db.collection('orders').where('userId','==',uid).where('ownerId','==',state.ownerId).orderBy('createdAt','desc').get(); const list=document.getElementById('my-orders-list'); if (snap.empty){ list.innerHTML='<p style="padding:20px;">Você ainda não fez pedidos.</p>'; return; } list.innerHTML=''; snap.docs.forEach(doc=>{ const o={ id:doc.id, ...doc.data() }; const date=o.createdAt?.toDate ? o.createdAt.toDate().toLocaleString('pt-BR',{dateStyle:'short', timeStyle:'short'}) : ''; const items=(o.items||[]).map(i=> `${i.quantity}x ${i.name}`).join(', '); const status=(o.status||'pending'); const el=document.createElement('div'); el.style.padding='16px 20px'; el.style.borderBottom='1px solid var(--border-color)'; el.innerHTML = `<div style=\"display:flex;justify-content:space-between;align-items:center;\"><strong>${date}</strong><span style=\"font-size:12px;\">${status}</span></div><div style=\"margin-top:6px;\">${items}</div><div style=\"margin-top:6px;font-weight:600;\">Total: ${formatBRL(o.total||0)}</div>`; list.appendChild(el); }); } catch(e){ document.getElementById('my-orders-list').innerHTML='<p style="padding:20px;">Erro ao carregar pedidos.</p>'; }
                }

                // Payment
                const paymentModal = document.getElementById('payment-modal');
                const pixSection = document.getElementById('pix-section');
                const pixImg = document.getElementById('pix-qr-img');
                const pixStatus = document.getElementById('pix-status');
                const pixTicket = document.getElementById('pix-ticket-link');
                const cardSection = document.getElementById('card-section');
                const cardStatus = document.getElementById('card-status');
                const paymentUnavailable = document.getElementById('payment-unavailable');
                let mpConfigCache = null;
                let mpConfigExpiresAt = 0;
                let mpInstance = null;
                let mpInstancePublicKey = '';
                let cardBrickController = null;
                let cardStatusScreenController = null;
                let paymentPollTimer = null;

                function paymentErrorMessage(data, fallback) {
                    return String(data?.details || data?.message || data?.error || fallback || 'Falha no pagamento.');
                }

                function cardRejectionMessage(detail) {
                    const code = String(detail || '').toLowerCase();
                    const messages = {
                        cc_rejected_high_risk: 'Pagamento recusado pela análise de segurança. Não repita imediatamente: aguarde alguns minutos e tente outro cartão ou PIX.',
                        cc_rejected_bad_filled_card_number: 'Número do cartão inválido. Revise os dados e tente novamente.',
                        cc_rejected_bad_filled_date: 'Data de vencimento inválida. Revise os dados e tente novamente.',
                        cc_rejected_bad_filled_security_code: 'Código de segurança inválido. Revise os dados e tente novamente.',
                        cc_rejected_insufficient_amount: 'Saldo ou limite insuficiente para concluir o pagamento.',
                        cc_rejected_call_for_authorize: 'O banco emissor precisa autorizar esta compra. Entre em contato com o banco e tente novamente.',
                        cc_rejected_card_disabled: 'O cartão está desabilitado. Entre em contato com o banco emissor.',
                    };
                    return messages[code] || `Pagamento não aprovado${code ? ` (${code})` : ''}. Tente outro cartão ou PIX.`;
                }

                function stopPaymentPolling() {
                    if (paymentPollTimer) clearInterval(paymentPollTimer);
                    paymentPollTimer = null;
                }

                async function destroyCardBrick() {
                    const controller = cardBrickController;
                    cardBrickController = null;
                    if (controller && typeof controller.unmount === 'function') {
                        try { await controller.unmount(); } catch (_) {}
                    }
                    const container = document.getElementById('card-payment-brick-container');
                    if (container) {
                        container.innerHTML = '';
                        container.style.display = 'block';
                    }
                }

                async function destroyCardStatusScreen() {
                    const controller = cardStatusScreenController;
                    cardStatusScreenController = null;
                    if (controller && typeof controller.unmount === 'function') {
                        try { await controller.unmount(); } catch (_) {}
                    }
                    const container = document.getElementById('card-status-screen-container');
                    if (container) {
                        container.innerHTML = '';
                        container.style.display = 'none';
                    }
                }

                async function closeOnlinePayment() {
                    stopPaymentPolling();
                    await destroyCardBrick();
                    await destroyCardStatusScreen();
                    paymentModal?.classList.remove('active');
                }

                function showPaymentUnavailable(message) {
                    pixSection.style.display = 'none';
                    cardSection.style.display = 'none';
                    paymentUnavailable.style.display = 'block';
                    const text = paymentUnavailable.querySelector('p');
                    if (text) text.textContent = message;
                }

                async function getMPConfig(force = false) {
                    if (!force && mpConfigCache && Date.now() < mpConfigExpiresAt) return mpConfigCache;
                    const response = await fetch(`${window.PDV_CONFIG.apiBase}/public/mercado-pago/config/${encodeURIComponent(state.ownerId)}`, { cache: 'no-store' });
                    const data = await response.json().catch(() => ({}));
                    if (!response.ok) throw new Error(paymentErrorMessage(data, 'Falha ao carregar o Mercado Pago.'));
                    mpConfigCache = Object.assign({ mp_connected: false, mp_pix_enabled: false, card_enabled: false, public_key: '' }, data);
                    mpConfigExpiresAt = Date.now() + 30000;
                    return mpConfigCache;
                }

                function checkoutPayer() {
                    const fullName = (document.getElementById('customer-name')?.value || '').trim();
                    const names = fullName.split(/\s+/).filter(Boolean);
                    const cpf = (document.getElementById('customer-cpf')?.value || '').replace(/\D/g, '');
                    const phone = (document.getElementById('customer-phone')?.value || '').replace(/\D/g, '');
                    const payer = {
                        email: auth.currentUser?.email || (document.getElementById('customer-email')?.value || '').trim(),
                        first_name: names.shift() || '',
                        last_name: names.join(' '),
                    };
                    if (cpf.length === 11) payer.identification = { type: 'CPF', number: cpf };
                    if (phone.length >= 10) payer.phone = { area_code: phone.slice(0, 2), number: phone.slice(2) };
                    return payer;
                }

                function checkoutReceiverAddress() {
                    const deliveryType = document.getElementById('delivery-type')?.value || 'delivery';
                    if (deliveryType !== 'delivery') return {};
                    const zipCode = (document.getElementById('cep')?.value || '').replace(/\D/g, '');
                    const address = {
                        street_name: (document.getElementById('address-street')?.value || '').trim(),
                        street_number: (document.getElementById('address-number')?.value || '').trim(),
                        apartment: (document.getElementById('address-complement')?.value || '').trim(),
                        city_name: (document.getElementById('address-city')?.value || '').trim(),
                        state_name: (document.getElementById('address-uf')?.value || '').trim().toUpperCase(),
                    };
                    if (zipCode.length === 8) address.zip_code = zipCode;
                    return Object.fromEntries(Object.entries(address).filter(([, value]) => value));
                }

                async function getMPDeviceId() {
                    try {
                        if (mpInstance && typeof mpInstance.getDeviceId === 'function') {
                            const id = await mpInstance.getDeviceId();
                            if (id) return id;
                        }
                    } catch (_) {}
                    return window.MP_DEVICE_SESSION_ID || window.deviceId || document.getElementById('deviceId')?.value || '';
                }

                async function ensureMPInstance(publicKey) {
                    if (typeof window.MercadoPago !== 'function') throw new Error('O módulo seguro do Mercado Pago não carregou. Atualize a página.');
                    if (!mpInstance || mpInstancePublicKey !== publicKey) {
                        await destroyCardBrick();
                        mpInstance = new window.MercadoPago(publicKey, { locale: 'pt-BR' });
                        mpInstancePublicKey = publicKey;
                    }
                    return mpInstance;
                }

                async function renderCardChallenge(mp, payment, orderId) {
                    const info = payment?.three_ds_info || {};
                    const externalResourceURL = info.external_resource_url || info.externalResourceURL;
                    const creq = info.creq;
                    if (!payment?.id || !externalResourceURL || !creq) {
                        cardStatus.textContent = 'O banco solicitou autenticação, mas não retornou os dados necessários. Tente novamente.';
                        return;
                    }
                    const cardContainer = document.getElementById('card-payment-brick-container');
                    const statusContainer = document.getElementById('card-status-screen-container');
                    if (cardContainer) cardContainer.style.display = 'none';
                    if (statusContainer) statusContainer.style.display = 'block';
                    cardStatus.textContent = 'Confirme sua identidade na tela segura do banco.';
                    await destroyCardStatusScreen();
                    if (statusContainer) statusContainer.style.display = 'block';
                    cardStatusScreenController = await mp.bricks().create('statusScreen', 'card-status-screen-container', {
                        initialization: {
                            paymentId: payment.id,
                            additionalInfo: { externalResourceURL, creq },
                        },
                        callbacks: {
                            onReady: () => { cardStatus.textContent = 'Conclua a autenticação solicitada pelo banco.'; },
                            onError: (error) => {
                                console.error('Mercado Pago 3DS:', error);
                                cardStatus.textContent = 'Não foi possível abrir a autenticação do banco. Tente novamente.';
                            },
                        },
                    });
                    pollPaymentStatus(payment.id, orderId, 'cartão', cardStatus);
                }

                function completeOnlinePayment(orderId, methodLabel) {
                    stopPaymentPolling();
                    closeOnlinePayment();
                    document.getElementById('confirmation-modal')?.classList.add('active');
                    const details = document.getElementById('confirmation-details');
                    if (details) details.innerHTML = `<strong>Pedido:</strong> ${htmlEscape(orderId)} — Pagamento aprovado no ${methodLabel}`;
                    state.cart = [];
                    updateCartDisplay();
                }

                function pollPaymentStatus(paymentId, orderId, methodLabel, statusElement) {
                    stopPaymentPolling();
                    let attempts = 0;
                    paymentPollTimer = setInterval(async () => {
                        attempts += 1;
                        try {
                            const response = await fetch(`${window.PDV_CONFIG.apiBase}/public/mercado-pago/payment-status/${encodeURIComponent(paymentId)}`, { cache: 'no-store' });
                            const data = await response.json().catch(() => ({}));
                            if (!response.ok) throw new Error(paymentErrorMessage(data, 'Falha ao consultar o pagamento.'));
                            const status = String(data.status || '').toLowerCase();
                            if (status === 'approved') {
                                completeOnlinePayment(orderId, methodLabel);
                            } else if (['rejected', 'cancelled', 'refunded', 'charged_back'].includes(status)) {
                                stopPaymentPolling();
                                statusElement.textContent = cardRejectionMessage(data.status_detail || status);
                            } else {
                                statusElement.textContent = 'Aguardando confirmação do Mercado Pago...';
                            }
                        } catch (error) {
                            if (attempts % 5 === 0) statusElement.textContent = error.message;
                        }
                        if (attempts >= 120) {
                            stopPaymentPolling();
                            statusElement.textContent = 'Pagamento ainda em processamento. Consulte o pedido em alguns instantes.';
                        }
                    }, 5000);
                }

                async function openPayment(pm, orderId, total, cfg) {
                    stopPaymentPolling();
                    paymentModal.classList.add('active');
                    paymentUnavailable.style.display = 'none';
                    pixSection.style.display = 'none';
                    cardSection.style.display = 'none';
                    await destroyCardStatusScreen();
                    if (!cfg.mp_connected) return showPaymentUnavailable('A conta Mercado Pago deste estabelecimento não está conectada.');
                    if (pm === 'pix') {
                        if (!cfg.mp_pix_enabled) return showPaymentUnavailable('O PIX Mercado Pago está desativado nas configurações do estabelecimento.');
                        return startPix(orderId, cfg.public_key);
                    }
                    if (pm === 'card') {
                        if (!cfg.card_enabled || !cfg.public_key) return showPaymentUnavailable('O pagamento por cartão Mercado Pago não está configurado.');
                        return startCard(orderId, total, cfg.public_key);
                    }
                    showPaymentUnavailable('Forma de pagamento online indisponível.');
                }

                async function startPix(orderId, publicKey) {
                    try {
                        pixSection.style.display = 'block';
                        pixImg.src = '';
                        pixStatus.textContent = 'Gerando QR Code...';
                        pixTicket.style.display = 'none';
                        if (publicKey) await ensureMPInstance(publicKey);
                        const payer = checkoutPayer();
                        const response = await fetch(`${window.PDV_CONFIG.apiBase}/public/mercado-pago/pix/${encodeURIComponent(orderId)}`, {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ payer, device_id: await getMPDeviceId() }),
                        });
                        const data = await response.json().catch(() => ({}));
                        if (!response.ok) throw new Error(paymentErrorMessage(data, 'Falha ao gerar o PIX.'));
                        const base64 = data.qr_code_base64 || data.qr_base64 || '';
                        if (base64) pixImg.src = base64.startsWith('data:') ? base64 : `data:image/png;base64,${base64}`;
                        if (data.ticket_url) {
                            pixTicket.style.display = 'inline-block';
                            pixTicket.href = data.ticket_url;
                        }
                        if (!base64 && !data.ticket_url) throw new Error('O Mercado Pago não retornou o QR Code.');
                        pixStatus.textContent = 'Aguardando confirmação do Mercado Pago...';
                        pollPaymentStatus(data.id, orderId, 'PIX', pixStatus);
                    } catch (error) {
                        console.error('Mercado Pago PIX:', error);
                        showPaymentUnavailable(error.message || 'Não foi possível gerar o PIX.');
                    }
                }

                async function startCard(orderId, total, publicKey) {
                    try {
                        cardSection.style.display = 'block';
                        cardStatus.textContent = 'Carregando ambiente seguro...';
                        const amount = Math.round(Number(total) * 100) / 100;
                        if (!Number.isFinite(amount) || amount <= 0) throw new Error('Valor do pedido inválido.');
                        const mp = await ensureMPInstance(publicKey);
                        await destroyCardBrick();
                        await destroyCardStatusScreen();
                        const payerFallback = checkoutPayer();
                        cardBrickController = await mp.bricks().create('cardPayment', 'card-payment-brick-container', {
                            initialization: { amount, payer: { email: payerFallback.email } },
                            callbacks: {
                                onReady: () => { cardStatus.textContent = ''; },
                                onSubmit: async (formData) => {
                                    try {
                                        cardStatus.textContent = 'Processando pagamento...';
                                        const payerData = formData?.payer || {};
                                        const payload = {
                                            orderId,
                                            ownerId: state.ownerId,
                                            token: formData?.token,
                                            payment_method_id: formData?.payment_method_id || formData?.paymentMethodId,
                                            issuer_id: formData?.issuer_id || formData?.issuerId,
                                            installments: formData?.installments || 1,
                                            device_id: await getMPDeviceId(),
                                            receiver_address: checkoutReceiverAddress(),
                                            payer: {
                                                email: payerData.email || payerFallback.email,
                                                identification: payerData.identification || payerFallback.identification,
                                                first_name: payerData.first_name || payerData.firstName || payerFallback.first_name,
                                                last_name: payerData.last_name || payerData.lastName || payerFallback.last_name,
                                                phone: payerData.phone || payerFallback.phone,
                                            },
                                        };
                                        if (!payload.token || !payload.payment_method_id) throw new Error('Não foi possível tokenizar o cartão. Revise os dados informados.');
                                        const response = await fetch(`${window.PDV_CONFIG.apiBase}/public/mercado-pago/card-pay`, {
                                            method: 'POST',
                                            headers: { 'Content-Type': 'application/json' },
                                            body: JSON.stringify(payload),
                                        });
                                        const data = await response.json().catch(() => ({}));
                                        if (!response.ok) throw new Error(paymentErrorMessage(data, 'Falha no pagamento com cartão.'));
                                        const status = String(data.status || '').toLowerCase();
                                        if (status === 'approved') {
                                            completeOnlinePayment(orderId, 'cartão');
                                        } else if (status === 'pending' && String(data.status_detail || '').toLowerCase() === 'pending_challenge') {
                                            await renderCardChallenge(mp, data, orderId);
                                        } else if (['pending', 'in_process', 'authorized'].includes(status)) {
                                            cardStatus.textContent = 'Pagamento em processamento...';
                                            pollPaymentStatus(data.id, orderId, 'cartão', cardStatus);
                                        } else {
                                            cardStatus.textContent = cardRejectionMessage(data.status_detail || status);
                                        }
                                    } catch (error) {
                                        console.error('Mercado Pago cartão:', error);
                                        cardStatus.textContent = `Erro: ${error.message || error}`;
                                        throw error;
                                    }
                                },
                                onError: (error) => {
                                    console.error('Mercado Pago Brick:', error);
                                    cardStatus.textContent = 'Não foi possível carregar o formulário seguro do cartão.';
                                },
                            },
                        });
                    } catch (error) {
                        console.error('Mercado Pago cartão:', error);
                        showPaymentUnavailable(error.message || 'Não foi possível carregar o cartão.');
                    }
                }

                document.getElementById('close-payment')?.addEventListener('click', closeOnlinePayment);
            } catch(e){ console.error('Falha na integração do cardápio', e); }
        }
    })();

// Helpers de formatação (CPF, telefone, e-mail)
    function maskCPF(value){
        const v = (value||'').replace(/\D/g,'').slice(0,11);
        let out = '';
        if (v.length > 0) out = v.slice(0,3);
        if (v.length >= 4) out += '.' + v.slice(3,6);
        if (v.length >= 7) out += '.' + v.slice(6,9);
        if (v.length >= 10) out += '-' + v.slice(9,11);
        return out;
    }
    function maskCEP(value){
        const v = (value||'').replace(/\D/g,'').slice(0,8);
        if (v.length <= 5) return v;
        return v.slice(0,5) + '-' + v.slice(5);
    }
    function maskPhoneBR(value){
        const d = (value||'').replace(/\D/g,'').slice(0,11);
        const dd = d.slice(0,2);
        const nine = d.length > 10; // 11 dígitos
        if (nine){
            const p1 = d.slice(2,7);
            const p2 = d.slice(7,11);
            return dd ? `(${dd}) ${p1}${p2? '-' + p2:''}` : d;
        } else {
            const p1 = d.slice(2,6);
            const p2 = d.slice(6,10);
            return dd ? `(${dd}) ${p1}${p2? '-' + p2:''}` : d;
        }
    }
    function attachMask(el, fn, maxLen){ if(!el) return; if (maxLen) el.setAttribute('maxlength', String(maxLen)); el.addEventListener('input', ()=> { const caretToEnd = document.activeElement===el; el.value = fn(el.value); if (caretToEnd){ el.selectionStart = el.selectionEnd = el.value.length; } }); }
    function isValidCPF(v){
        const cpf = String(v||'').replace(/\D/g,'');
        if (cpf.length !== 11) return false;
        if (/^(\d)\1{10}$/.test(cpf)) return false;
        let sum = 0; for (let i=0;i<9;i++) sum += parseInt(cpf.charAt(i)) * (10 - i);
        let rev = 11 - (sum % 11); if (rev === 10 || rev === 11) rev = 0; if (rev !== parseInt(cpf.charAt(9))) return false;
        sum = 0; for (let i=0;i<10;i++) sum += parseInt(cpf.charAt(i)) * (11 - i);
        rev = 11 - (sum % 11); if (rev === 10 || rev === 11) rev = 0; if (rev !== parseInt(cpf.charAt(10))) return false;
        return true;
    }
    function attachFormatters(){
        try {
            // Checkout inputs
            const cpfEl = document.getElementById('customer-cpf');
            attachMask(cpfEl, maskCPF, 14);
            if (cpfEl){
                cpfEl.addEventListener('blur', ()=>{
                    const digits = cpfEl.value.replace(/\D/g,'');
                    if (cpfEl.value && !isValidCPF(digits)){
                        cpfEl.style.borderColor = '#ef4444';
                        try { showToast('CPF inválido.'); } catch(e){}
                    } else {
                        cpfEl.style.borderColor = '';
                    }
                });
            }
            attachMask(document.getElementById('customer-phone'), maskPhoneBR, 15);
            const ce = document.getElementById('customer-email'); if (ce){ ce.addEventListener('blur', ()=> ce.value = ce.value.trim().toLowerCase()); ce.setAttribute('inputmode','email'); ce.setAttribute('autocomplete','email'); ce.setAttribute('pattern','[^\s@]+@[^\s@]+\.[^\s@]+'); }

            // Auth modal inputs
            const le = document.getElementById('login-email'); if (le){ le.addEventListener('blur', ()=> le.value = le.value.trim().toLowerCase()); le.setAttribute('inputmode','email'); le.setAttribute('autocomplete','email'); }
            const re = document.getElementById('register-email'); if (re){ re.addEventListener('blur', ()=> re.value = re.value.trim().toLowerCase()); re.setAttribute('inputmode','email'); re.setAttribute('autocomplete','email'); }
            attachMask(document.getElementById('register-phone'), maskPhoneBR, 15);
            // CEP
            attachMask(document.getElementById('cep'), maskCEP, 9);
        } catch(e) { /* noop */ }
    }

    function setupAccountArea(authInstance, customIds){
        const defaults = {
            areaId: 'account-area',
            guestBtnId: 'account-guest-btn',
            loggedBtnId: 'account-logged-btn',
            dropdownId: 'account-dropdown',
            ordersBtnId: 'account-orders-btn',
            profileBtnId: 'account-profile-btn',
            emailId: 'account-user-email'
        };
        const ids = Object.assign({}, defaults, customIds || {});
        const area = document.getElementById(ids.areaId);
        if (!area) return;
        const guestBtn = document.getElementById(ids.guestBtnId);
        const loggedBtn = document.getElementById(ids.loggedBtnId);
        const dropdown = document.getElementById(ids.dropdownId);
        const ordersBtn = document.getElementById(ids.ordersBtnId);
        const profileBtn = document.getElementById(ids.profileBtnId);
        const accountEmail = document.getElementById(ids.emailId);
        const authModal = document.getElementById('auth-modal');

        guestBtn?.addEventListener('click', ()=> authModal?.classList.add('active'));
        loggedBtn?.addEventListener('click', ()=> dropdown?.classList.toggle('open'));
        ordersBtn?.addEventListener('click', ()=> { dropdown?.classList.remove('open'); openMyOrdersModal(); });
        profileBtn?.addEventListener('click', ()=> {
            dropdown?.classList.remove('open');
            const user = authInstance?.currentUser || (firebase?.auth()?.currentUser);
            if (!user){ authModal?.classList.add('active'); return; }
            const info = user.providerData?.[0] || {};
            const profileMsg = `
Telefone: ${info.phoneNumber || user.phoneNumber || 'Não informado'}
E-mail: ${user.email || info.email || 'Não informado'}
Endereço: ${user.address || 'Atualize seu cadastro'}`.trim();
            alert(profileMsg);
        });
        document.addEventListener('click', (event) => {
            if (dropdown && !area.contains(event.target)) dropdown.classList.remove('open');
        });

        const authToUse = authInstance || (window.firebase ? firebase.auth() : null);
        authToUse?.onAuthStateChanged(user=>{
            if (user){
                area.classList.add('logged');
                area.classList.remove('guest');
                if (accountEmail) accountEmail.textContent = user.displayName || user.email || 'Minha conta';
            } else {
                area.classList.add('guest');
                area.classList.remove('logged');
                dropdown?.classList.remove('open');
                if (accountEmail) accountEmail.textContent = 'Minha conta';
            }
        });
    }

     function mostrarPagamentos(force){
                    const table = document.getElementById('installment-table');
                    if (!table) return;
                    const trigger = document.getElementById('payment-trigger');
                    const isOpen = table.classList.contains('open');
                    let shouldOpen;
                    if (force === true) shouldOpen = true;
                    else if (force === false) shouldOpen = false;
                    else shouldOpen = !isOpen;
                if (shouldOpen){
                        table.classList.add('open');
                        trigger?.setAttribute('aria-expanded', 'true');
                        table.querySelectorAll('.payment-content').forEach(content=> content.classList.add('open'));
                    } else {
                        table.classList.remove('open');
                        trigger?.setAttribute('aria-expanded', 'false');
                        table.querySelectorAll('.payment-content').forEach(content=> content.classList.remove('open'));
                    }
                }
                function mostrarParcelas(){
                    const table = document.getElementById('installment-table');
                    if (!table) return;
                    if (!table.classList.contains('open')){
                        table.classList.add('open');
                        document.getElementById('payment-trigger')?.setAttribute('aria-expanded', 'true');
                    }
                    table.querySelectorAll('.payment-content').forEach(content=>{
                        content.classList.toggle('open');
                    });
                }
                function openClose(force){
                    const popup = document.getElementById('support-popup');
                    const toggle = document.getElementById('support-toggle');
                    if (!popup) return;
                    const isOpen = popup.classList.contains('open');
                    const shouldOpen = typeof force === 'boolean' ? force : !isOpen;
                    if (shouldOpen){
                        popup.classList.add('open');
                        toggle?.setAttribute('aria-expanded','true');
                    } else {
                        popup.classList.remove('open');
                        toggle?.setAttribute('aria-expanded','false');
                    }
                }

document.addEventListener('DOMContentLoaded', () => {
            const menuToggle = document.querySelector('.menu-toggle');
            const navMenu = document.getElementById('primary-menu');
            if (!menuToggle || !navMenu) return;

            const closeMenu = () => {
                navMenu.classList.remove('open');
                menuToggle.setAttribute('aria-expanded', 'false');
                document.body.classList.remove('menu-open');
            };

            menuToggle.addEventListener('click', () => {
                const isOpen = navMenu.classList.toggle('open');
                menuToggle.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
                document.body.classList.toggle('menu-open', isOpen);
            });

            navMenu.querySelectorAll('a').forEach(link => {
                link.addEventListener('click', () => closeMenu());
            });

            window.addEventListener('resize', () => {
                if (window.innerWidth > 768) {
                    closeMenu();
                }
            });
        });

document.addEventListener('DOMContentLoaded', () => {
            const loginPanel = document.getElementById('login-form-container');
            const registerPanel = document.getElementById('register-form-container');
            const authTitle = document.getElementById('auth-modal-title');

            document.getElementById('show-register-form')?.addEventListener('click', () => {
                loginPanel?.classList.add('auth-panel-hidden');
                registerPanel?.classList.remove('auth-panel-hidden');
                if (authTitle) authTitle.textContent = 'Criar conta';
            });

            document.getElementById('show-login-form')?.addEventListener('click', () => {
                registerPanel?.classList.add('auth-panel-hidden');
                loginPanel?.classList.remove('auth-panel-hidden');
                if (authTitle) authTitle.textContent = 'Login';
            });
        });

document.addEventListener('DOMContentLoaded', () => {
            const backToTop = document.getElementById('back-to-top');
            const footerYear = document.getElementById('footer-year');
            if (footerYear) footerYear.textContent = String(new Date().getFullYear());

            const updateScrollDetails = () => {
                const isScrolled = window.scrollY > 20;
                document.querySelectorAll('.navbar').forEach(nav=>nav.classList.toggle('is-scrolled', isScrolled));
                backToTop?.classList.toggle('visible', window.scrollY > 640);
            };

            window.addEventListener('scroll', updateScrollDetails, { passive: true });
            updateScrollDetails();

            backToTop?.addEventListener('click', () => {
                window.scrollTo({ top: 0, behavior: 'smooth' });
            });

            document.addEventListener('keydown', (event) => {
                const target = event.target;
                const isTyping = target instanceof HTMLInputElement
                    || target instanceof HTMLTextAreaElement
                    || target?.isContentEditable;
                if (event.key !== '/' || isTyping || event.ctrlKey || event.metaKey || event.altKey) return;
                const searchInput = document.getElementById('search-input');
                if (!searchInput) return;
                event.preventDefault();
                searchInput.focus();
                searchInput.select();
            });
        });

if ('serviceWorker' in navigator) {
            window.addEventListener('load', () => {
                const hadController = !!navigator.serviceWorker.controller;
                navigator.serviceWorker.addEventListener('controllerchange', () => {
                    if (!hadController || sessionStorage.getItem('smartpoint-sw-reloaded') === '1') return;
                    sessionStorage.setItem('smartpoint-sw-reloaded', '1');
                    window.location.reload();
                });
                navigator.serviceWorker.register('/sw.js').then(() => {
                    sessionStorage.removeItem('smartpoint-sw-reloaded');
                }).catch(console.error);
            });
        }
