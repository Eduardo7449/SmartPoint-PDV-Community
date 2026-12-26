import requests
import json
import os
import threading
import time
from typing import Optional, Any, Dict, List
from requests.adapters import HTTPAdapter

FIREBASE_API_KEY = os.getenv("FIREBASE_API_KEY", "")

class ApiClient:
    """
    Cliente autossuficiente para a API. Gerencia e renova o próprio token.
    """
    def __init__(self, base_url, id_token, refresh_token):
        """
        Agora recebe também o refreshToken para poder se auto-renovar.
        """
        if not base_url.endswith('/'):
            base_url += '/'
        self.base_url = base_url
        self.id_token = id_token
        self.refresh_token = refresh_token
        self.timeout = float(os.environ.get("API_TIMEOUT_SECONDS", "15"))
        self._thread_local = threading.local()

        self._token_refresh_lock = threading.Lock()
        self._cache_lock = threading.Lock()
        self._cache: Dict[str, tuple[float, Any]] = {}

    def _get_session(self) -> requests.Session:
        # Session por thread evita contenção e problemas de thread-safety.
        session = getattr(self._thread_local, "session", None)
        if session is None:
            session = requests.Session()
            adapter = HTTPAdapter(pool_connections=20, pool_maxsize=40)
            session.mount("http://", adapter)
            session.mount("https://", adapter)
            self._thread_local.session = session
        return session

    def _normalize_endpoint(self, endpoint: str) -> str:
        return str(endpoint or "").lstrip("/")

    def _cache_ttl_for_endpoint(self, endpoint: str) -> int:
        endpoint = self._normalize_endpoint(endpoint).split("?", 1)[0]

        ttl_map = {
            "products": 20,
            "customers": 20,
            "orders": 4,
            "tables": 4,
            "vendors": 30,
            "payment-methods": 30,
            "establishment": 45,
            "size-groups": 45,
            "categories": 30,
            "collections": 30,
            "catalog-settings": 30,
            "modifiers": 30,
            "cash/open": 5,
        }
        for prefix, ttl in ttl_map.items():
            if endpoint == prefix or endpoint.startswith(prefix + "/"):
                return ttl
        return 0

    def _cache_key(self, method: str, endpoint: str, params: Optional[dict]) -> str:
        try:
            params_key = json.dumps(params or {}, sort_keys=True, separators=(",", ":"))
        except Exception:
            params_key = str(params)
        return f"{method.upper()}::{self._normalize_endpoint(endpoint)}::{params_key}"

    def _get_cached_response(self, method: str, endpoint: str, params: Optional[dict]):
        if method.upper() != "GET":
            return None

        ttl = self._cache_ttl_for_endpoint(endpoint)
        if ttl <= 0:
            return None

        key = self._cache_key(method, endpoint, params)
        now = time.monotonic()
        with self._cache_lock:
            cached = self._cache.get(key)
            if not cached:
                return None
            expires_at, payload = cached
            if now >= expires_at:
                self._cache.pop(key, None)
                return None
            return payload

    def _set_cached_response(self, method: str, endpoint: str, params: Optional[dict], payload):
        if method.upper() != "GET":
            return

        ttl = self._cache_ttl_for_endpoint(endpoint)
        if ttl <= 0:
            return

        key = self._cache_key(method, endpoint, params)
        expires_at = time.monotonic() + ttl
        with self._cache_lock:
            self._cache[key] = (expires_at, payload)

    def _invalidate_get_cache(self):
        with self._cache_lock:
            self._cache.clear()

    def _refresh_token(self, failed_token=None):
        """
        Usa o refreshToken para obter um novo idToken.
        Esta lógica agora vive dentro da classe.
        """
        with self._token_refresh_lock:
            # Outra thread já renovou o token.
            if failed_token and self.id_token and self.id_token != failed_token:
                return True
            try:
                url = f"https://securetoken.googleapis.com/v1/token?key={FIREBASE_API_KEY}"
                payload = {"grant_type": "refresh_token", "refresh_token": self.refresh_token}
                response = self._get_session().post(url, data=json.dumps(payload), timeout=self.timeout)
                response.raise_for_status()
                data = response.json()

                # Atualiza os tokens internos da classe
                self.id_token = data.get("id_token")
                self.refresh_token = data.get("refresh_token") # Guarda o novo refresh token

                print("Token renovado com sucesso dentro do ApiClient!")
                return True
            except requests.exceptions.RequestException as e:
                print(f"Falha na renovação do token: {e}")
                return False

    def _get_headers(self):
        """Retorna os cabeçalhos com o token mais recente."""
        return {
            "Authorization": f"Bearer {self.id_token}",
            "Content-Type": "application/json"
        }

    def _request(self, method, endpoint, data=None, files=None, params=None, is_retry=False, use_cache=True):
        """
        Função de requisição que tenta renovar o token em caso de falha de autorização.
        """
        endpoint = self._normalize_endpoint(endpoint)
        cached = self._get_cached_response(method, endpoint, params) if use_cache else None
        if cached is not None:
            return cached

        url = self.base_url + endpoint
        request_token = self.id_token
        try:
            kwargs = {
                "headers": self._get_headers(),
                "params": params,
                "timeout": self.timeout,
            }
            if files:
                kwargs["files"] = files
                kwargs["data"] = data
            elif data is not None:
                kwargs["json"] = data

            response = self._get_session().request(method, url, **kwargs)

            # Se a autorização falhar e ainda não for uma tentativa, renova o token
            if response.status_code in [401, 403] and not is_retry:
                print("Token inválido ou expirado. ApiClient tentando renovar...")
                if self._refresh_token(failed_token=request_token):
                    print("Renovação bem-sucedida. Refazendo a requisição...")
                    # Tenta a requisição novamente com o novo token
                    return self._request(
                        method,
                        endpoint,
                        data=data,
                        files=files,
                        params=params,
                        is_retry=True,
                        use_cache=use_cache,
                    )
                else:
                    print("Falha na renovação. A requisição não será refeita.")
                    return None

            response.raise_for_status()
            if not response.content:
                payload = True
            else:
                try:
                    payload = response.json()
                except ValueError:
                    payload = response.text

            if method.upper() == "GET" and use_cache:
                self._set_cached_response(method, endpoint, params, payload)
            else:
                self._invalidate_get_cache()

            return payload

        except requests.exceptions.HTTPError as err:
            print(f"Erro HTTP: {err.response.status_code} - {err.response.text}")
            return None
        except requests.exceptions.RequestException as e:
            print(f"Erro de Conexão: {e}")
            return None

    def upload_image(self, file_path, folder_name):
        """Envia um arquivo de imagem para o endpoint de upload do backend."""
        url = self.base_url + "upload-image"
        try:
            with open(file_path, 'rb') as f:
                # Usamos 'files' para enviar multipart/form-data, não JSON
                files = {'image': (os.path.basename(file_path), f)}
                # Dados adicionais podem ir no 'data'
                data = {'folder': folder_name}

                # Note que não enviamos Content-Type: application/json aqui
                # A biblioteca requests cuida disso para multipart/form-data
                headers = {"Authorization": f"Bearer {self.id_token}"}

                response = self._get_session().post(
                    url,
                    headers=headers,
                    files=files,
                    data=data,
                    timeout=self.timeout,
                )
                response.raise_for_status()
                self._invalidate_get_cache()
                return response.json()
        except requests.exceptions.HTTPError as err:
            print(f"Erro de API ao enviar imagem: {err.response.status_code} - {err.response.text}")
            return None
        except Exception as e:
            print(f"Erro ao enviar arquivo de imagem: {e}")
            return None

    def get_establishment_info(self):
        return self._request("GET", "establishment")

    def save_establishment_info(self, data):
        return self._request("POST", "establishment", data=data)

    def get_products(self, use_cache=True):
        return self._request("GET", "products", use_cache=use_cache) or []

    def register_product(self, product_data):
        return self._request("POST", "products", data=product_data)

    def get_product_by_id(self, product_id):
        """Busca um produto específico pelo ID."""
        return self._request("GET", f"products/{product_id}")

    def delete_product(self, product_id):
        """Solicita a exclusão de um produto."""
        return self._request("DELETE", f"products/{product_id}")

    def update_product(self, product_id, updated_data):
        """Envia os dados de atualização de um produto para o backend."""
        # Faz uma requisição PUT para o endpoint específico do produto,
        # enviando os novos dados no corpo da requisição.
        return self._request("PUT", f"products/{product_id}", data=updated_data)

    def get_customers(self):
        return self._request("GET", "customers") or []

    def save_sale(self, sale_data):
        return self._request("POST", "sales", data=sale_data)

    def save_pre_sale(self, pre_sale_data):
        return self._request("POST", "pre-sales", data=pre_sale_data)

    def get_pre_sales(self, status="open", limit=100, use_cache=False):
        params = {}
        if status:
            params["status"] = status
        if isinstance(limit, int) and limit > 0:
            params["limit"] = limit
        return self._request("GET", "pre-sales", params=params, use_cache=use_cache) or []

    def get_pre_sale_by_id(self, pre_sale_id):
        return self._request("GET", f"pre-sales/{pre_sale_id}")

    def convert_pre_sale_to_sale(self, pre_sale_id, sale_data):
        return self._request("POST", f"pre-sales/{pre_sale_id}/convert", data=sale_data)

    def get_orders(self, use_cache=True):
        return self._request("GET", "orders", use_cache=use_cache) or []

    def update_order(self, order_id, updated_data):
        return self._request("PUT", f"orders/{order_id}", data=updated_data)

    def get_whatsapp_qr(self):
        """
        GET /whatsapp-qr

        Retorna algo como:
        - {"status": "CONNECTED"} quando já está conectado
        - {"status":"QR","qr":"data:image/png;base64,...."} quando precisa escanear
        """
        # Lógica descontinuada: conexão via WebView dentro do app
        return None

    def get_categories(self):
        """Busca as categorias do usuário no backend."""
        return self._request("GET", "categories") or []

    def add_category(self, category_data):
        """Envia dados de uma nova categoria para o backend."""
        return self._request("POST", "categories", data=category_data)

    def update_category(self, category_id, category_data):
        """Envia dados de atualização de uma categoria para o backend."""
        return self._request("PUT", f"categories/{category_id}", data=category_data)

    def delete_category(self, category_id):
        """Solicita a exclusão de uma categoria ao backend."""
        return self._request("DELETE", f"categories/{category_id}")

    def get_collections(self):
        """Busca as coleções do usuário no backend."""
        return self._request("GET", "collections") or []

    def add_collection(self, collection_data):
        """Envia dados de uma nova coleção para o backend."""
        return self._request("POST", "collections", data=collection_data)

    def update_collection(self, collection_id, collection_data):
        """Envia dados de atualização de uma coleção para o backend."""
        return self._request("PUT", f"collections/{collection_id}", data=collection_data)

    def delete_collection(self, collection_id):
        """Solicita a exclusão de uma coleção ao backend."""
        return self._request("DELETE", f"collections/{collection_id}")

    def get_debts_by_customer(self, customer_id):
        """Busca as dívidas de um cliente específico."""
        return self._request("GET", f"customers/{customer_id}/debts") or []

    def get_total_debt(self, customer_id):
        """Busca o total da dívida de um cliente."""
        # A API retorna um dicionário, ex: {"total_debt": 123.45}
        return self._request("GET", f"customers/{customer_id}/debt-total")

    def get_payments_by_customer(self, customer_id):
        """Busca os pagamentos de um cliente."""
        return self._request("GET", f"customers/{customer_id}/payments") or []

    def pay_customer_total(self, customer_id, amount, date_str, method):
        """Envia um pagamento para abater do total da dívida do cliente."""
        payment_data = {
            "amount": amount,
            "date": date_str,
            "method": method
        }
        return self._request("POST", f"customers/{customer_id}/pay-total", data=payment_data)

    def get_product_by_ean(self, ean_code):
        """Busca um produto pelo EAN através da API."""
        return self._request("GET", f"products/ean/{ean_code}")

    def get_vendors(self):
        """Busca a lista de vendedores do backend."""
        return self._request("GET", "vendors") or []

    def register_vendor(self, vendor_data):
        """Envia dados de um novo vendedor para o backend."""
        return self._request("POST", "vendors", data=vendor_data)

    # FUNÇÃO ADICIONADA
    def update_vendor(self, vendor_id, vendor_data):
        """Envia dados de atualização de um vendedor para o backend."""
        return self._request("PUT", f"vendors/{vendor_id}", data=vendor_data)

    # FUNÇÃO ADICIONADA
    def delete_vendor(self, vendor_id):
        """Solicita a exclusão de um vendedor ao backend."""
        return self._request("DELETE", f"vendors/{vendor_id}")

    # ------- Fornecedores (Suppliers) -------
    def get_suppliers(self):
        """Busca a lista de fornecedores do backend."""
        return self._request("GET", "suppliers") or []

    def register_supplier(self, supplier_data):
        """Envia dados de um novo fornecedor para o backend."""
        return self._request("POST", "suppliers", data=supplier_data)

    def update_supplier(self, supplier_id, supplier_data):
        """Atualiza dados de um fornecedor no backend."""
        return self._request("PUT", f"suppliers/{supplier_id}", data=supplier_data)

    def delete_supplier(self, supplier_id):
        """Solicita a exclusão de um fornecedor ao backend."""
        return self._request("DELETE", f"suppliers/{supplier_id}")

    def get_open_cash(self):
        """Verifica se há um caixa aberto."""
        return self._request("GET", "cash/open")

    def save_debt(self, debt_data):
        """Envia os dados de uma nova dívida para o backend."""
        return self._request("POST", "debts", data=debt_data)

    def get_sales(self):
        """Busca a lista completa de vendas do usuário no backend."""
        return self._request("GET", "sales") or []

    def get_sale_details(self, sale_id):
        """Busca os detalhes completos de uma venda específica pelo ID do documento."""
        return self._request("GET", f"sales/{sale_id}")

    # --- FUNÇÃO CORRIGIDA ---
    def get_sale_by_number(self, sale_number):
        """Busca os detalhes de uma venda pelo seu sale_number usando parâmetros de busca."""
        try:
            params = {"saleNumber": sale_number}
            # A API deve retornar uma lista de vendas que correspondem ao número
            sales_found = self._request("GET", "sales", params=params)

            # Se a lista não estiver vazia, retorna o primeiro elemento
            if sales_found:
                return sales_found[0]

            # Se não, retorna None
            return None
        except Exception as e:
            print(f"Erro ao buscar venda por número: {e}")
            return None

    def cancel_sale(self, sale_id):
        """Envia uma requisição para o backend para cancelar uma venda."""
        return self._request("POST", f"sales/{sale_id}/cancel")

    def get_tables(self):
        """Busca todas as mesas do backend."""
        return self._request("GET", "tables") or []

    def register_table(self, table_data):
        """Registra uma nova mesa no backend."""
        return self._request("POST", "tables", data=table_data)

    def update_table(self, table_id, table_data):
        """Atualiza os dados de uma mesa no backend."""
        return self._request("PUT", f"tables/{table_id}", data=table_data)

    def delete_table(self, table_id):
        """Solicita a exclusão de uma mesa ao backend."""
        return self._request("DELETE", f"tables/{table_id}")

    def transfer_table_item(self, source_table_id, target_table_id, item_key, quantity):
        """Move item (ou quantidade parcial) entre mesas."""
        payload = {
            "sourceTableId": source_table_id,
            "targetTableId": target_table_id,
            "itemKey": item_key,
            "quantity": quantity,
        }
        return self._request("POST", "tables/transfer-item", data=payload)

    def merge_tables(self, source_table_id, target_table_id):
        """Une duas mesas, movendo itens da origem para a destino."""
        payload = {
            "sourceTableId": source_table_id,
            "targetTableId": target_table_id,
        }
        return self._request("POST", "tables/merge", data=payload)

    def split_table_bill(self, table_id, people_count):
        """Divide a conta da mesa por quantidade de pessoas e registra histórico."""
        payload = {"peopleCount": int(people_count)}
        return self._request("POST", f"tables/{table_id}/split-bill", data=payload)

    def register_customer(self, customer_data):
        """Envia os dados de um novo cliente para serem cadastrados no backend."""
        return self._request("POST", "customers", data=customer_data)

    def get_open_cash(self):
        """Busca o caixa aberto do usuário no backend."""
        return self._request("GET", "cash/open")

    def open_cash(self, initial_amount):
        """Envia requisição para abrir um novo caixa."""
        return self._request("POST", "cash/open", data={"initialAmount": initial_amount})

    def close_cash(self, cash_id, final_amount):
        """Envia requisição para fechar o caixa."""
        return self._request("POST", "cash/close", data={"cash_id": cash_id, "finalAmount": final_amount})

    def add_cash_movement(self, cash_id, movement_data):
        """Registra uma nova movimentação de caixa."""
        payload = {"cash_id": cash_id, **movement_data}
        return self._request("POST", "cash/movements", data=payload)

    def get_cash_movements(self, cash_id):
        """Busca as movimentações de um caixa específico."""
        return self._request("GET", f"cash/{cash_id}/movements") or []

    def get_cash_history(self):
        """Busca o histórico de caixas do usuário."""
        return self._request("GET", "cash/history") or []

    def get_sales_by_period(self, start_date, end_date):
        """Busca vendas em um período específico através da API."""
        params = {
            'start_date': start_date,
            'end_date': end_date
        }
        return self._request("GET", "sales/by-period", params=params) or []

    def get_vendor_by_id(self, vendor_id):
        """Busca um vendedor específico pelo ID."""
        return self._request("GET", f"vendors/{vendor_id}")

    def get_customers_with_total_debt(self):
        """Busca todos os clientes com saldo devedor positivo já calculado pelo backend."""
        return self._request("GET", "customers/with-debt-summary") or []

    def get_customer_by_name(self, name):
        """
        Busca cliente pelo nome exato.
        Usa o endpoint de busca de clientes e filtra pelo nome.
        """
        try:
            params = {"search": name}
            customers = self._request("GET", "customers", params=params) or []

            for customer in customers:
                if customer.get("name", "").lower().strip() == name.lower().strip():
                    return customer
            return None
        except Exception as e:
            print(f"Erro ao buscar cliente por nome: {e}")
            return None

    def get_customers_basic(self):
        """
        Retorna lista básica de clientes com apenas id, name e phone.
        Serve para carregamento rápido na tela de fiado.
        """
        try:
            customers = self.get_customers()
            basic_list = []
            for c in customers:
                basic_list.append({
                    "id": c.get("id"),
                    "name": c.get("name", ""),
                    "phone": c.get("phone", "")
                })
            return basic_list
        except Exception as e:
            print(f"Erro ao buscar clientes básicos: {e}")
            return []

    def create_customer(self, customer_data):
        """
        Cria um novo cliente.
        Reutiliza o método register_customer que você já tem.
        """
        return self.register_customer(customer_data)

    def create_debt(self, debt_data):
        """
        Cria uma nova dívida/venda a fiado.
        Reutiliza o método save_debt que você já tem.
        """
        try:
            result = self.save_debt(debt_data)
            return bool(result)  # Converte para boolean
        except Exception as e:
            print(f"Erro ao criar dívida: {e}")
            return False

    def search_customers(self, search_term):
        """
        Busca clientes por termo de pesquisa.
        Útil para verificar se um cliente já existe antes de criar.
        """
        try:
            params = {"search": search_term}
            return self._request("GET", "customers", params=params) or []
        except Exception as e:
            print(f"Erro ao buscar clientes: {e}")
            return []

    def bulk_create_debts(self, debts_list):
        """
        Cria múltiplas dívidas em lote (se o backend suportar).
        Caso contrário, cria uma por vez.
        """
        try:
            # Tenta criar em lote primeiro (se o backend suportar)
            bulk_result = self._request("POST", "debts/bulk", data={"debts": debts_list})
            if bulk_result:
                return bulk_result

            # Fallback: cria uma por vez
            results = []
            for debt_data in debts_list:
                result = self.create_debt(debt_data)
                results.append(result)

            return {
                "success": sum(1 for r in results if r),
                "errors": sum(1 for r in results if not r),
                "total": len(results)
            }

        except Exception as e:
            print(f"Erro ao criar dívidas em lote: {e}")
            return None

    def validate_customer_data(self, customer_data):
        """
        Valida dados do cliente antes de criar.
        Verifica campos obrigatórios e formatos.
        """
        try:
            # Validações básicas
            if not customer_data.get("name", "").strip():
                return False, "Nome do cliente é obrigatório"

            # Valida telefone se fornecido
            phone = customer_data.get("phone", "").strip()
            if phone and len(phone) < 8:
                return False, "Telefone deve ter pelo menos 8 dígitos"

            return True, "Dados válidos"

        except Exception as e:
            return False, f"Erro na validação: {str(e)}"

    def validate_debt_data(self, debt_data):
        """
        Valida dados da dívida antes de criar.
        """
        try:
            # Verifica campos obrigatórios
            if not debt_data.get("customer_id"):
                return False, "ID do cliente é obrigatório"

            # Verifica valor
            total = debt_data.get("total", 0)
            if not isinstance(total, (int, float)) or total <= 0:
                return False, "Valor da dívida deve ser maior que zero"

            return True, "Dados válidos"

        except Exception as e:
            return False, f"Erro na validação: {str(e)}"

    def get_import_statistics(self):
        """
        Busca estatísticas para importação (opcional).
        Pode ser usado para dashboards ou relatórios.
        """
        try:
            # Busca dados básicos
            total_customers = len(self.get_customers())
            customers_with_debt = len(self.get_customers_with_total_debt())

            return {
                "total_customers": total_customers,
                "customers_with_debt": customers_with_debt,
                "debt_percentage": (customers_with_debt / total_customers * 100) if total_customers > 0 else 0
            }
        except Exception as e:
            print(f"Erro ao buscar estatísticas: {e}")
            return {"total_customers": 0, "customers_with_debt": 0, "debt_percentage": 0}

    def get_sale_by_id(self, sale_id):
        return self._request("GET", f"sales/{sale_id}")

    def get_questions(self) -> List[Dict]:
        """
        Get all questions for current user. Returns list (possibly empty).
        """
        resp = self._request("GET", "questions")
        if isinstance(resp, list):
            return resp
        return []

    def save_question(self, payload: Dict) -> Optional[Dict]:
        """
        Create a new question. Returns the saved object (dict with 'id') on success, else None.
        """
        # Adicione 'options' ao payload se necessário, mas como é passado, só envia
        resp = self._request("POST", "questions", data=payload)
        if isinstance(resp, dict):
            return resp
        return None

    def update_question(self, question_id: str, payload: Dict) -> bool:
        """
        Update a question. Returns True if success.
        """
        # Adicione 'options' ao payload
        resp = self._request("PUT", f"questions/{question_id}", data=payload)
        return resp is not None

    def delete_question(self, question_id: str) -> bool:
        """
        Delete a question. Returns True if success (204 or JSON).
        """
        resp = self._request("DELETE", f"questions/{question_id}")
        return resp is not None

    def update_customer(self, customer_id, customer_data):
        """Envia dados de atualização de um cliente para o backend."""
        return self._request("PUT", f"customers/{customer_id}", data=customer_data)

    def delete_customer(self, customer_id):
        """Solicita a exclusão de um cliente ao backend."""
        return self._request("DELETE", f"customers/{customer_id}")

    def get_modifiers(self):
        return self._request("GET", "modifiers") or []

    def add_modifier(self, modifier_data):
        return self._request("POST", "modifiers", data=modifier_data)

    def update_modifier(self, modifier_id, modifier_data):
        return self._request("PUT", f"modifiers/{modifier_id}", data=modifier_data)

    def delete_modifier(self, modifier_id):
        return self._request("DELETE", f"modifiers/{modifier_id}")

    def get_catalog_settings(self):
        """Busca as configurações do catálogo online no backend."""
        return self._request("GET", "catalog-settings")

    def save_catalog_settings(self, settings_data):
        """Envia as configurações do catálogo para serem salvas no backend."""
        return self._request("POST", "catalog-settings", data=settings_data)

    def get_size_groups(self):
        return self._request("GET", "size-groups") or []

    def save_size_group(self, group_data):
        return self._request("POST", "size-groups", data=group_data)

    def update_size_group(self, group_id, group_data):
        return self._request("PUT", f"size-groups/{group_id}", data=group_data)

    def delete_size_group(self, group_id):
        return self._request("DELETE", f"size-groups/{group_id}")

    def get_size_group_by_id(self, group_id):
        """Busca um grupo de tamanho específico pelo seu ID."""
        return self._request("GET", f"size-groups/{group_id}")

    # ------- Integracoes: Mercado Pago -------
    def get_mp_oauth_config(self):
        """Obtem do backend as credenciais/configuracoes do OAuth do Mercado Pago."""
        return self._request("GET", "integrations/mercado-pago/config")

    # ------- Integracoes: PagBank -------
    def get_pagbank_oauth_config(self):
        """Obtem do backend as credenciais/configuracoes do OAuth do PagBank."""
        return self._request("GET", "integrations/pagbank/config")

    # ------- Payment Methods Settings -------
    def get_payment_settings(self):
        """Retorna dict com methods e mp_pix_enabled."""
        resp = self._request("GET", "payment-methods")
        if isinstance(resp, dict):
            return resp
        return {"methods": ["DINHEIRO", "PIX", "DEBITO", "CREDITO", "FIADO"], "mp_pix_enabled": False}

    def save_payment_settings(self, methods_list, mp_pix_enabled=False):
        payload = {"methods": list(methods_list or []), "mp_pix_enabled": bool(mp_pix_enabled)}
        resp = self._request("POST", "payment-methods", data=payload)
        return bool(resp)

    # Backwards-compat shim
    def get_payment_methods(self):
        return (self.get_payment_settings() or {}).get('methods', ["DINHEIRO", "PIX", "DEBITO", "CREDITO", "FIADO"])

    def save_payment_methods(self, methods_list):
        return self.save_payment_settings(methods_list, False)

    # Mercado Pago - criar PIX dinâmico
    def create_mp_pix_payment(self, amount: float, description: str = "PDV - Pagamento PIX", payer: dict | None = None):
        payload = {"amount": float(amount), "description": description, "payer": payer or {}}
        return self._request("POST", "integrations/mercado-pago/pix", data=payload)

    # PagBank - criar PIX dinâmico
    def create_pagbank_pix_payment(
        self,
        amount: float,
        description: str = "PDV - Pagamento PIX",
        payer: dict | None = None,
        customer: dict | None = None,
        items: list | None = None,
        qr_codes: list | None = None,
        shipping: dict | None = None,
        notification_urls: list | None = None,
        reference_id: str | None = None,
        expiration_date: str | None = None,
    ):
        payload = {"amount": float(amount), "description": description}
        if isinstance(customer, dict) and customer:
            payload["customer"] = customer
        elif isinstance(payer, dict) and payer:
            payload["payer"] = payer

        if isinstance(items, list) and items:
            payload["items"] = items
        if isinstance(qr_codes, list) and qr_codes:
            payload["qr_codes"] = qr_codes
        if isinstance(shipping, dict) and shipping:
            payload["shipping"] = shipping
        if isinstance(notification_urls, list) and notification_urls:
            payload["notification_urls"] = notification_urls
        if reference_id:
            payload["reference_id"] = reference_id
        if expiration_date:
            payload["expiration_date"] = expiration_date

        return self._request("POST", "integrations/pagbank/pix", data=payload, use_cache=False)

    # PagBank - consultar status da cobrança
    def get_pagbank_charge_status(self, charge_id: str):
        return self._request("GET", f"integrations/pagbank/charge/{charge_id}", use_cache=False)
    # --- Trial endpoints ---
    def init_trial(self) -> bool:
        resp = self._request("POST", "users/init-trial")
        return isinstance(resp, dict)

    def get_trial_status(self):
        resp = self._request("GET", "trial/status")
        return resp if isinstance(resp, dict) else None
