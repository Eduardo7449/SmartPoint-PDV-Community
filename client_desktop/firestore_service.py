import firebase_admin
from firebase_admin import credentials, firestore, messaging
from datetime import datetime, time, timezone, timedelta
import logging
from typing import List, Dict, Optional, Any, Tuple
from copy import deepcopy
import json
import hashlib
import os
import threading
import time as monotonic_time
import uuid

"""
Inicialização centralizada do Firebase Admin SDK

Este módulo garante que o Firebase seja inicializado UMA única vez,
usando credenciais fornecidas via variável de ambiente, antes de qualquer
uso (incluindo auth, firestore, messaging, storage) em toda a aplicação.
"""

_FIREBASE_APP_INITIALIZED = False


def _env_as_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return bool(default)
    return str(raw).strip().lower() not in ("0", "false", "off", "no")


_FIRESTORE_READ_MONITOR_ENABLED = _env_as_bool("FIRESTORE_READ_MONITOR", True)
_FIRESTORE_READ_MONITOR_VERBOSE = _env_as_bool("FIRESTORE_READ_MONITOR_VERBOSE", True)
_FIRESTORE_READ_MONITOR_LOCK = threading.Lock()
_FIRESTORE_READ_MONITOR_TOTAL = 0
_FIRESTORE_READ_MONITOR_BY_REQUEST: Dict[str, int] = {}
_FIRESTORE_READ_MONITOR_LOCAL = threading.local()


def _sanitize_order_email(value: Any) -> str:
    email = str(value or "").strip().lower()[:254]
    if " " in email or email.count("@") != 1:
        return ""
    local, domain = email.split("@", 1)
    return email if local and "." in domain else ""


def _sanitize_order_tax_id(value: Any) -> str:
    digits = "".join(char for char in str(value or "") if char.isdigit())
    return digits if len(digits) in (11, 14) else ""


def firestore_read_monitor_set_request_context(request_id: str) -> None:
    if not _FIRESTORE_READ_MONITOR_ENABLED:
        return
    setattr(_FIRESTORE_READ_MONITOR_LOCAL, "request_id", str(request_id or "").strip())


def firestore_read_monitor_clear_request_context() -> None:
    if hasattr(_FIRESTORE_READ_MONITOR_LOCAL, "request_id"):
        delattr(_FIRESTORE_READ_MONITOR_LOCAL, "request_id")


def firestore_read_monitor_get_total() -> int:
    with _FIRESTORE_READ_MONITOR_LOCK:
        return int(_FIRESTORE_READ_MONITOR_TOTAL)


def firestore_read_monitor_pop_request_total(request_id: Optional[str]) -> int:
    if not request_id:
        return 0
    with _FIRESTORE_READ_MONITOR_LOCK:
        return int(_FIRESTORE_READ_MONITOR_BY_REQUEST.pop(str(request_id), 0))


def _firestore_read_monitor_increment(amount: int, source: str) -> None:
    global _FIRESTORE_READ_MONITOR_TOTAL
    if not _FIRESTORE_READ_MONITOR_ENABLED:
        return
    try:
        amount = int(amount)
    except Exception:
        amount = 0
    if amount <= 0:
        return

    req_id = getattr(_FIRESTORE_READ_MONITOR_LOCAL, "request_id", None)
    with _FIRESTORE_READ_MONITOR_LOCK:
        _FIRESTORE_READ_MONITOR_TOTAL += amount
        total = int(_FIRESTORE_READ_MONITOR_TOTAL)
        req_total = None
        if req_id:
            key = str(req_id)
            _FIRESTORE_READ_MONITOR_BY_REQUEST[key] = int(_FIRESTORE_READ_MONITOR_BY_REQUEST.get(key, 0)) + amount
            req_total = int(_FIRESTORE_READ_MONITOR_BY_REQUEST[key])

    if _FIRESTORE_READ_MONITOR_VERBOSE:
        if req_id:
            print(
                f"[FIRESTORE-READ] +{amount} doc(s) | source={source} | "
                f"req={req_id} req_total={req_total} global_total={total}"
            )
        else:
            print(f"[FIRESTORE-READ] +{amount} doc(s) | source={source} | global_total={total}")


def _install_firestore_read_hooks() -> None:
    if not _FIRESTORE_READ_MONITOR_ENABLED:
        return
    try:
        from google.cloud.firestore_v1.document import DocumentReference
        from google.cloud.firestore_v1.query import Query
    except Exception as e:
        print(f"Monitor de leituras Firestore indisponível: {e}")
        return

    if getattr(DocumentReference.get, "_smartpoint_reads_wrapped", False):
        return

    original_doc_get = DocumentReference.get
    original_query_stream = Query.stream

    def wrapped_doc_get(self, *args, **kwargs):
        snap = original_doc_get(self, *args, **kwargs)
        # Leitura pontual de documento conta 1 leitura (inclusive quando inexistente).
        _firestore_read_monitor_increment(1, "DocumentReference.get")
        return snap

    class _ReadCountingStream:
        def __init__(self, inner_stream):
            self._inner_stream = inner_stream

        def __iter__(self):
            for doc in self._inner_stream:
                _firestore_read_monitor_increment(1, "Query.stream")
                yield doc

        def __getattr__(self, name):
            return getattr(self._inner_stream, name)

    def wrapped_query_stream(self, *args, **kwargs):
        stream = original_query_stream(self, *args, **kwargs)
        return _ReadCountingStream(stream)

    wrapped_doc_get._smartpoint_reads_wrapped = True  # type: ignore[attr-defined]
    wrapped_query_stream._smartpoint_reads_wrapped = True  # type: ignore[attr-defined]

    DocumentReference.get = wrapped_doc_get  # type: ignore[assignment]
    Query.stream = wrapped_query_stream  # type: ignore[assignment]
    print("[FIRESTORE-READ] Monitor de leituras ativado.")

def _load_credentials_dict() -> dict:
    """Carrega as credenciais inline da variável FIREBASE_CREDENTIALS (JSON inline).

    Observações:
    - Não suporte a caminho de arquivo. Forneça o JSON completo na env.
    - Garanta que as quebras de linha da private_key estejam como \n no JSON.
    """
    env_value = os.environ.get("FIREBASE_CREDENTIALS")
    if not env_value:
        raise Exception("❌ FIREBASE_CREDENTIALS não definida. Defina com o JSON completo da conta de serviço.")

    try:
        # Espera um JSON válido (string iniciando com '{')
        val = str(env_value).strip()
        if not val.startswith("{"):
            raise Exception("FIREBASE_CREDENTIALS deve conter JSON inline, não caminho de arquivo.")
        return json.loads(val)
    except json.JSONDecodeError as e:
        raise Exception("❌ FIREBASE_CREDENTIALS contém JSON inválido. Verifique aspas e \n na private_key.") from e


def _ensure_firebase_initialized() -> None:
    global _FIREBASE_APP_INITIALIZED
    if _FIREBASE_APP_INITIALIZED:
        return

    # Evita reinicializar caso outro módulo já tenha feito (defensivo)
    if firebase_admin._apps:
        _FIREBASE_APP_INITIALIZED = True
        return

    if os.environ.get("FIREBASE_CREDENTIALS"):
        cred = credentials.Certificate(_load_credentials_dict())
    elif os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        cred = credentials.Certificate(os.environ["GOOGLE_APPLICATION_CREDENTIALS"])
    else:
        raise RuntimeError("Configure GOOGLE_APPLICATION_CREDENTIALS ou FIREBASE_CREDENTIALS.")


    # Opcional: bucket de Storage (para upload/serve de arquivos)
    options = {}
    bucket = os.environ.get("FIREBASE_STORAGE_BUCKET")
    if bucket:
        options["storageBucket"] = bucket

    if options:
        firebase_admin.initialize_app(cred, options)
    else:
        firebase_admin.initialize_app(cred)

    _FIREBASE_APP_INITIALIZED = True


def ensure_firebase():
    """Função pública para garantir inicialização do Firebase sob demanda."""
    _ensure_firebase_initialized()


_install_firestore_read_hooks()


class FirestoreService:
    _tables_cache_lock = threading.Lock()
    _tables_cache: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}
    _products_cache_lock = threading.Lock()
    _products_cache: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}
    _entity_cache_lock = threading.Lock()
    _entity_cache: Dict[str, Tuple[float, Any]] = {}

    def __init__(self, user_id, id_token=None):
        self.id_token = id_token
        self.user_id = user_id
        # Endpoints públicos não passam pelo decorator de autenticação, então
        # também precisam inicializar o Admin SDK em um processo recém-subido.
        _ensure_firebase_initialized()
        self.db = firestore.client()

    @staticmethod
    def _safe_float(value: Any, default: float = 0.0) -> float:
        try:
            if value is None:
                return float(default)
            if isinstance(value, str):
                value = value.replace(",", ".").strip()
            return float(value)
        except Exception:
            return float(default)

    @staticmethod
    def _coerce_timestamp(value: Any) -> float:
        if isinstance(value, datetime):
            return value.timestamp()
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return 0.0
            try:
                if raw.endswith("Z"):
                    raw = raw[:-1] + "+00:00"
                return datetime.fromisoformat(raw).timestamp()
            except Exception:
                return 0.0
        return 0.0

    def _serialize_dates(self, value: Any) -> Any:
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, list):
            return [self._serialize_dates(item) for item in value]
        if isinstance(value, dict):
            return {key: self._serialize_dates(item) for key, item in value.items()}
        return value

    def _tables_cache_ttl(self) -> float:
        try:
            return max(0.0, float(os.environ.get("TABLES_CACHE_TTL_SECONDS", "2.5")))
        except Exception:
            return 2.5

    def _get_tables_from_cache(self) -> Optional[List[Dict[str, Any]]]:
        now = monotonic_time.monotonic()
        with self._tables_cache_lock:
            cached = self._tables_cache.get(self.user_id)
            if not cached:
                return None
            expires_at, payload = cached
            if now >= expires_at:
                self._tables_cache.pop(self.user_id, None)
                return None
            return deepcopy(payload)

    def _set_tables_cache(self, tables: List[Dict[str, Any]]) -> None:
        ttl = self._tables_cache_ttl()
        if ttl <= 0:
            self._invalidate_tables_cache()
            return
        with self._tables_cache_lock:
            self._tables_cache[self.user_id] = (
                monotonic_time.monotonic() + ttl,
                deepcopy(tables or []),
            )

    def _invalidate_tables_cache(self) -> None:
        with self._tables_cache_lock:
            self._tables_cache.pop(self.user_id, None)

    def _products_cache_ttl(self) -> float:
        try:
            return max(0.0, float(os.environ.get("PRODUCTS_CACHE_TTL_SECONDS", "90")))
        except Exception:
            return 90.0

    def _get_products_from_cache(self, owner_id: str) -> Optional[List[Dict[str, Any]]]:
        owner_key = str(owner_id or "").strip()
        if not owner_key:
            return None
        now = monotonic_time.monotonic()
        with self._products_cache_lock:
            cached = self._products_cache.get(owner_key)
            if not cached:
                return None
            expires_at, payload = cached
            if now >= expires_at:
                self._products_cache.pop(owner_key, None)
                return None
            return deepcopy(payload)

    def _set_products_cache(self, owner_id: str, products: List[Dict[str, Any]]) -> None:
        owner_key = str(owner_id or "").strip()
        if not owner_key:
            return
        ttl = self._products_cache_ttl()
        if ttl <= 0:
            self._invalidate_products_cache(owner_key)
            return
        with self._products_cache_lock:
            self._products_cache[owner_key] = (
                monotonic_time.monotonic() + ttl,
                deepcopy(products or []),
            )

    def _invalidate_products_cache(self, owner_id: Optional[str] = None) -> None:
        owner_key = str(owner_id or "").strip()
        with self._products_cache_lock:
            if owner_key:
                self._products_cache.pop(owner_key, None)
                return
            self._products_cache.clear()

    @staticmethod
    def _cache_ttl_from_env(env_name: str, default_seconds: float) -> float:
        try:
            return max(0.0, float(os.environ.get(env_name, str(default_seconds))))
        except Exception:
            return float(default_seconds)

    def _get_entity_from_cache(self, cache_key: str) -> Optional[Any]:
        key = str(cache_key or "").strip()
        if not key:
            return None
        now = monotonic_time.monotonic()
        with self._entity_cache_lock:
            cached = self._entity_cache.get(key)
            if not cached:
                return None
            expires_at, payload = cached
            if now >= expires_at:
                self._entity_cache.pop(key, None)
                return None
            return deepcopy(payload)

    def _set_entity_cache(self, cache_key: str, payload: Any, ttl_seconds: float) -> None:
        key = str(cache_key or "").strip()
        if not key:
            return
        ttl = max(0.0, float(ttl_seconds or 0.0))
        if ttl <= 0:
            self._invalidate_entity_cache(cache_key=key)
            return
        with self._entity_cache_lock:
            self._entity_cache[key] = (monotonic_time.monotonic() + ttl, deepcopy(payload))

    def _invalidate_entity_cache(self, cache_key: Optional[str] = None, prefix: Optional[str] = None) -> None:
        key = str(cache_key or "").strip()
        prefix_key = str(prefix or "").strip()
        with self._entity_cache_lock:
            if key:
                self._entity_cache.pop(key, None)
                return
            if prefix_key:
                for existing in list(self._entity_cache.keys()):
                    if existing.startswith(prefix_key):
                        self._entity_cache.pop(existing, None)
                return
            self._entity_cache.clear()

    def _normalize_stock_settings(self, raw: Optional[Dict[str, Any]]) -> Dict[str, bool]:
        data = raw if isinstance(raw, dict) else {}
        enabled = bool(data.get("enabled", True))
        allow_negative = bool(data.get("allowNegativeStock", False))
        block_on_insufficient = bool(data.get("blockOnInsufficient", True))
        if allow_negative:
            block_on_insufficient = False
        return {
            "enabled": enabled,
            "allowNegativeStock": allow_negative,
            "blockOnInsufficient": block_on_insufficient,
        }

    def get_stock_settings(self) -> Dict[str, bool]:
        """
        Configuração de estoque por usuário.
        Defaults:
          - enabled=True
          - blockOnInsufficient=True
          - allowNegativeStock=False
        """
        try:
            user_doc = self.get_user_doc() or {}
            return self._normalize_stock_settings(user_doc.get("stockSettings"))
        except Exception:
            return self._normalize_stock_settings({})

    @staticmethod
    def _table_item_key(item: Dict[str, Any]) -> str:
        return str(item.get("id_in_order") or item.get("id") or item.get("productId") or "")

    def _extract_item_size_key(self, item: Dict[str, Any], product_id: str) -> Optional[str]:
        if not isinstance(item, dict):
            return None

        for key in ("size", "sizeAbbr", "sizeCode"):
            raw = item.get(key)
            if isinstance(raw, str) and raw.strip():
                return raw.strip()

        item_key = self._table_item_key(item)
        prefix = f"{product_id}_"
        if product_id and item_key.startswith(prefix) and len(item_key) > len(prefix):
            return item_key[len(prefix):]
        return None

    def _collect_stock_movements(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Agrega quantidade por produto+tamanho para reduzir leituras e garantir consistência.
        """
        aggregated: Dict[Tuple[str, str], float] = {}
        for item in items or []:
            if not isinstance(item, dict):
                continue

            product_id = str(item.get("productId") or item.get("id") or "").strip()
            if not product_id:
                continue

            qty = self._safe_float(item.get("quantity"), 0.0)
            if qty <= 0:
                continue

            size_key = self._extract_item_size_key(item, product_id) or ""
            k = (product_id, size_key)
            aggregated[k] = aggregated.get(k, 0.0) + qty

        return [
            {"productId": pid, "sizeKey": size_key or None, "quantity": qty}
            for (pid, size_key), qty in aggregated.items()
        ]

    def _prepare_stock_update_ops(
        self,
        transaction,
        movements: List[Dict[str, Any]],
        *,
        increase: bool,
        block_on_insufficient: bool,
        allow_negative_stock: bool,
        ignore_missing_products: bool = False,
    ) -> List[Tuple[Any, Dict[str, Any]]]:
        """
        IMPORTANTE: apenas lê e prepara operações.
        Não faz writes para preservar a regra "todas leituras antes das escritas".
        """
        ops: List[Tuple[Any, Dict[str, Any]]] = []
        now = datetime.now(timezone.utc)

        for movement in movements or []:
            product_id = str(movement.get("productId") or "").strip()
            if not product_id:
                continue

            qty = self._safe_float(movement.get("quantity"), 0.0)
            if qty <= 0:
                continue

            size_key = movement.get("sizeKey")
            if isinstance(size_key, str):
                size_key = size_key.strip() or None
            else:
                size_key = None

            product_ref = self.db.collection("products").document(product_id)
            product_snap = product_ref.get(transaction=transaction)

            if not product_snap.exists:
                if ignore_missing_products:
                    continue
                raise ValueError(f"Produto '{product_id}' não encontrado para atualizar estoque.")

            product_data = product_snap.to_dict() or {}
            product_name = product_data.get("name", product_id)

            delta = qty if increase else -qty

            if size_key and isinstance(product_data.get("stocks"), dict):
                stocks = dict(product_data.get("stocks") or {})
                current = self._safe_float(stocks.get(size_key), 0.0)
                updated = current + delta

                if (
                    not increase
                    and block_on_insufficient
                    and not allow_negative_stock
                    and updated < 0
                ):
                    raise ValueError(
                        f"Estoque insuficiente para '{product_name}' ({size_key}). "
                        f"Disponível: {current:.2f}, solicitado: {qty:.2f}."
                    )

                stocks[size_key] = updated
                ops.append((product_ref, {"stocks": stocks, "updatedAt": now}))
                continue

            current = self._safe_float(product_data.get("stock"), 0.0)
            updated = current + delta

            if (
                not increase
                and block_on_insufficient
                and not allow_negative_stock
                and updated < 0
            ):
                raise ValueError(
                    f"Estoque insuficiente para '{product_name}'. "
                    f"Disponível: {current:.2f}, solicitado: {qty:.2f}."
                )

            ops.append((product_ref, {"stock": updated, "updatedAt": now}))

        return ops

    # --- FUNÇÃO DE SALVAR VENDA CORRIGIDA ---
    def save_sale(self, sale_data):
        """
        Salva uma nova venda, gerando o saleNumber no servidor, e retorna o
        documento completo da venda recém-criada.
        """
        try:
            sale_data = dict(sale_data or {})
            # Garante que a data e o userId sejam definidos pelo servidor
            sale_data['userId'] = self.user_id
            sale_data['date'] = datetime.now(timezone.utc)

            # Gera um saleNumber único e confiável no servidor
            sale_data['saleNumber'] = str(int(datetime.now(timezone.utc).timestamp() * 1000))

            sale_data.setdefault("status", "completed")

            settings = self.get_stock_settings()
            movements = self._collect_stock_movements(sale_data.get("items") or [])
            stock_enabled = bool(settings.get("enabled", True))
            block_on_insufficient = bool(settings.get("blockOnInsufficient", True))
            allow_negative = bool(settings.get("allowNegativeStock", False))

            sale_data["stockMovementApplied"] = bool(stock_enabled and movements)

            doc_ref = self.db.collection('sales').document()
            transaction = self.db.transaction()

            @firestore.transactional
            def create_sale_transaction(txn, sale_reference):
                stock_ops: List[Tuple[Any, Dict[str, Any]]] = []
                if stock_enabled and movements:
                    stock_ops = self._prepare_stock_update_ops(
                        txn,
                        movements,
                        increase=False,
                        block_on_insufficient=block_on_insufficient,
                        allow_negative_stock=allow_negative,
                        ignore_missing_products=False,
                    )

                for ref, payload in stock_ops:
                    txn.update(ref, payload)

                txn.set(sale_reference, sale_data)

            create_sale_transaction(transaction, doc_ref)
            self._invalidate_products_cache(self.user_id)
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")

            # Busca o documento que acabamos de criar para ter certeza dos dados
            new_sale_doc = doc_ref.get()
            if new_sale_doc.exists:
                full_sale_data = new_sale_doc.to_dict()
                full_sale_data['id'] = new_sale_doc.id
                return full_sale_data  # Retorna o objeto completo!
            else:
                return None
        except ValueError:
            # Erros de validação de estoque sobem para o endpoint retornar 409.
            raise
        except Exception as e:
            print(f"Erro ao salvar venda: {e}")
            return None

    def save_pre_sale(self, pre_sale_data):
        """Salva uma pré-venda (orçamento/pedido pendente) e retorna o documento criado."""
        try:
            data = dict(pre_sale_data or {})
            items = data.get("items") or []
            if not isinstance(items, list) or not items:
                raise ValueError("Itens da pré-venda são obrigatórios.")

            now = datetime.now(timezone.utc)
            data["userId"] = self.user_id
            data["createdAt"] = now
            data["updatedAt"] = now
            data["date"] = now
            data["status"] = "open"
            data["preSaleNumber"] = f"PRE-{int(now.timestamp() * 1000)}"
            data["subtotal"] = self._safe_float(data.get("subtotal"), 0.0)
            data["discount"] = self._safe_float(data.get("discount"), 0.0)
            data["surcharge"] = self._safe_float(data.get("surcharge"), 0.0)
            data["total"] = self._safe_float(data.get("total"), 0.0)

            doc_ref = self.db.collection("pre_sales").document()
            doc_ref.set(data)

            saved_doc = doc_ref.get()
            if not saved_doc.exists:
                return None

            payload = saved_doc.to_dict() or {}
            payload["id"] = saved_doc.id
            return self._serialize_dates(payload)
        except ValueError:
            raise
        except Exception as e:
            print(f"Erro ao salvar pré-venda: {e}")
            return None

    def get_pre_sales(self, status: Optional[str] = "open", limit: int = 100):
        """Retorna pré-vendas do usuário, opcionalmente filtradas por status."""
        try:
            query = self.db.collection("pre_sales").where("userId", "==", self.user_id)
            if status:
                query = query.where("status", "==", status)

            docs = query.stream()
            pre_sales = []
            for doc in docs:
                pre_sale = doc.to_dict() or {}
                pre_sale["id"] = doc.id
                pre_sales.append(pre_sale)

            pre_sales.sort(
                key=lambda item: self._coerce_timestamp(
                    item.get("createdAt") or item.get("updatedAt") or item.get("date")
                ),
                reverse=True,
            )

            if isinstance(limit, int) and limit > 0:
                pre_sales = pre_sales[:limit]

            return [self._serialize_dates(item) for item in pre_sales]
        except Exception as e:
            print(f"Erro ao buscar pré-vendas: {e}")
            return []

    def get_pre_sale_by_id(self, pre_sale_id: str):
        """Busca uma pré-venda específica pelo ID do documento."""
        try:
            if not pre_sale_id:
                return None
            doc = self.db.collection("pre_sales").document(pre_sale_id).get()
            if not doc.exists:
                return None
            pre_sale = doc.to_dict() or {}
            if pre_sale.get("userId") != self.user_id:
                return None
            pre_sale["id"] = doc.id
            return self._serialize_dates(pre_sale)
        except Exception as e:
            print(f"Erro ao buscar pré-venda por ID: {e}")
            return None

    def convert_pre_sale_to_sale(self, pre_sale_id: str, sale_data: Dict[str, Any]):
        """Converte uma pré-venda aberta em venda final."""
        try:
            if not pre_sale_id:
                raise ValueError("ID da pré-venda é obrigatório.")

            pre_sale_ref = self.db.collection("pre_sales").document(pre_sale_id)
            pre_sale_doc = pre_sale_ref.get()
            if not pre_sale_doc.exists:
                raise ValueError("Pré-venda não encontrada.")

            pre_sale = pre_sale_doc.to_dict() or {}
            if pre_sale.get("userId") != self.user_id:
                raise ValueError("Pré-venda não encontrada.")

            status = str(pre_sale.get("status") or "").lower()
            if status == "converted":
                raise ValueError("Esta pré-venda já foi convertida.")
            if status == "cancelled":
                raise ValueError("Esta pré-venda está cancelada.")

            payload = dict(sale_data or {})
            payload["sourcePreSaleId"] = pre_sale_id
            payload["sourcePreSaleNumber"] = pre_sale.get("preSaleNumber")

            saved_sale = self.save_sale(payload)
            if not saved_sale:
                return None

            now = datetime.now(timezone.utc)
            pre_sale_ref.update(
                {
                    "status": "converted",
                    "updatedAt": now,
                    "convertedAt": now,
                    "convertedSaleId": saved_sale.get("id"),
                    "convertedSaleNumber": saved_sale.get("saleNumber"),
                }
            )
            return saved_sale
        except ValueError:
            raise
        except Exception as e:
            print(f"Erro ao converter pré-venda {pre_sale_id}: {e}")
            return None

    # --- NOVA FUNÇÃO ADICIONADA ---
    def get_sale_by_number(self, sale_number):
        """Busca uma venda específica pelo seu saleNumber."""
        try:
            query = self.db.collection('sales').where('userId', '==', self.user_id).where('saleNumber', '==', sale_number).limit(1)
            docs = query.stream()
            for doc in docs:
                sale = doc.to_dict()
                sale['id'] = doc.id
                return sale
            return None
        except Exception as e:
            print(f"Erro ao buscar venda por número: {e}")
            return None

    def get_sale_by_id(self, sale_id):
        """Busca uma venda pelo ID do documento (document ID)."""
        try:
            doc = self.db.collection('sales').document(sale_id).get()
            if doc.exists:
                sale = doc.to_dict()
                sale['id'] = doc.id
                # Converte timestamps para iso se necessário
                if 'date' in sale and isinstance(sale['date'], datetime):
                    sale['date'] = sale['date'].isoformat()
                return sale
            return None
        except Exception as e:
            print(f"Erro ao buscar venda por ID: {e}")
            return None

    def attach_nfce_to_sale(self, sale_id: str, nfce_data: dict) -> bool:
        """Salva ou atualiza os dados de NFC-e associados a uma venda."""
        try:
            if not sale_id:
                return False
            payload = dict(nfce_data or {})
            payload.setdefault('updatedAt', datetime.now(timezone.utc))
            sale_ref = self.db.collection('sales').document(sale_id)
            sale_ref.set({'nfce': payload}, merge=True)
            return True
        except Exception as e:
            print(f"Erro ao registrar NFC-e na venda {sale_id}: {e}")
            return False

    def get_products(self, force_refresh: bool = False):
        try:
            owner_id = str(self.user_id or "").strip()
            if not owner_id:
                return []

            if not force_refresh:
                cached_products = self._get_products_from_cache(owner_id)
                if cached_products is not None:
                    return cached_products

            query = self.db.collection('products').where('ownerId', '==', owner_id)
            docs = query.get()
            products = []
            for doc in docs:
                product = doc.to_dict()
                product['id'] = doc.id
                products.append(product)
            self._set_products_cache(owner_id, products)
            return products
        except Exception as e:
            print(f"Erro ao buscar produtos: {e}")
            return []

    def get_establishment_info(self, force_refresh: bool = False):
        try:
            owner_id = str(self.user_id or "").strip()
            if not owner_id:
                return None

            cache_key = f"establishment:{owner_id}"
            if not force_refresh:
                cached_info = self._get_entity_from_cache(cache_key)
                if cached_info is not None:
                    return cached_info

            docs = self.db.collection('establishment').where('ownerId', '==', owner_id).limit(1).get()
            for doc in docs:
                establishment = doc.to_dict()
                establishment['id'] = doc.id
                ttl = self._cache_ttl_from_env("ESTABLISHMENT_CACHE_TTL_SECONDS", 120.0)
                self._set_entity_cache(cache_key, establishment, ttl)
                return establishment
            ttl = self._cache_ttl_from_env("ESTABLISHMENT_CACHE_TTL_SECONDS", 120.0)
            self._set_entity_cache(cache_key, {}, ttl)
            return None
        except Exception as e:
            print(f"Erro ao buscar informações do estabelecimento: {e}")
            return None

    def save_establishment_info(self, establishment_data):
        try:
            doc_ref = self.db.collection('establishment').document()
            establishment_data['ownerId'] = self.user_id
            doc_ref.set(establishment_data)
            self._invalidate_entity_cache(prefix=f"establishment:{self.user_id}")
            self._invalidate_entity_cache(prefix="establishment:list_all")
            return True
        except Exception as e:
            print(f"Erro ao salvar informações do estabelecimento: {e}")
            return False

    def update_establishment_info(self, doc_id, updated_data):

        try:
            doc_ref = self.db.collection('establishment').document(doc_id)

            doc_ref.update(updated_data)
            self._invalidate_entity_cache(prefix=f"establishment:{self.user_id}")
            self._invalidate_entity_cache(prefix="establishment:list_all")
            print(f"Informações do estabelecimento {doc_id} atualizadas com sucesso.")
            return True
        except Exception as e:
            print(f"Erro ao atualizar informações do estabelecimento {doc_id}: {e}")
            return False

    def list_all_establishments(self):
        """
        Retorna todos os estabelecimentos da coleção 'establishment'
        já formatados para uso no SmartPoint App.
        """
        try:
            cache_key = "establishment:list_all"
            cached = self._get_entity_from_cache(cache_key)
            if cached is not None:
                return cached

            docs = self.db.collection('establishment').stream()
            establishments = []

            for doc in docs:
                data = doc.to_dict() or {}

                est = {
                    "id": doc.id,
                    "ownerId": data.get("ownerId"),
                    "tradeName": data.get("tradeName"),          # Nome fantasia (SmartPoint PDV)
                    "corporateName": data.get("corporateName"),  # Razão social
                    "cnpj": data.get("cnpj"),
                    "address": data.get("address"),
                    "phone": data.get("phone"),
                    "logo": data.get("logo"),
                    # Se tiver bannerUrl vazio mas banner preenchido, usa banner
                    "banner": data.get("banner") or data.get("bannerUrl") or None,
                    "eventMode": data.get("eventMode", False),
                    "pixKey": data.get("pixKey"),
                    "pixName": data.get("pixName"),
                    "pixCity": data.get("pixCity"),
                }

                updated_at = data.get("updatedAt")
                if isinstance(updated_at, datetime):
                    est["updatedAt"] = updated_at.isoformat()
                elif updated_at:
                    est["updatedAt"] = str(updated_at)

                establishments.append(est)

            ttl = self._cache_ttl_from_env("ESTABLISHMENT_LIST_CACHE_TTL_SECONDS", 45.0)
            self._set_entity_cache(cache_key, establishments, ttl)
            return establishments

        except Exception as e:
            print(f"Erro ao listar estabelecimentos: {e}")
            return []

    def list_products_by_owner(self, owner_id: str, force_refresh: bool = False):
        try:
            if not owner_id:
                return []
            owner_key = str(owner_id).strip()
            if not owner_key:
                return []

            if not force_refresh:
                cached_products = self._get_products_from_cache(owner_key)
                if cached_products is not None:
                    return cached_products
            query = self.db.collection('products').where('ownerId', '==', owner_key)
            # Se tiver flag pública, pode filtrar aqui
            # query = query.where('show_on_online_menu', '==', True)
            docs = query.stream()
            products = []
            for doc in docs:
                data = doc.to_dict() or {}
                data['id'] = doc.id
                products.append(data)
            self._set_products_cache(owner_key, products)
            return products
        except Exception as e:
            print(f"Erro ao listar produtos por ownerId: {e}")
            return []

    def get_vendors(self, force_refresh: bool = False):
        try:
            owner_id = str(self.user_id or "").strip()
            if not owner_id:
                return []

            cache_key = f"vendors:{owner_id}"
            if not force_refresh:
                cached_vendors = self._get_entity_from_cache(cache_key)
                if cached_vendors is not None:
                    return cached_vendors

            query = self.db.collection('vendors').where('ownerId', '==', owner_id)
            docs = query.get()
            vendors = []
            for doc in docs:
                vendor = doc.to_dict()
                vendor['id'] = doc.id
                vendors.append(vendor)
            ttl = self._cache_ttl_from_env("VENDORS_CACHE_TTL_SECONDS", 60.0)
            self._set_entity_cache(cache_key, vendors, ttl)
            return vendors
        except Exception as e:
            print(f"Erro ao buscar vendedores: {e}")
            return []

    def register_vendor(self, vendor_data):
        try:
            doc_ref = self.db.collection('vendors').document()
            vendor_data['ownerId'] = self.user_id
            doc_ref.set(vendor_data)
            self._invalidate_entity_cache(prefix=f"vendors:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao cadastrar vendedor: {e}")
            return False

    # ------- Fornecedores (Suppliers) -------
    def get_suppliers(self, force_refresh: bool = False):
        try:
            owner_id = str(self.user_id or "").strip()
            if not owner_id:
                return []

            cache_key = f"suppliers:{owner_id}"
            if not force_refresh:
                cached_suppliers = self._get_entity_from_cache(cache_key)
                if cached_suppliers is not None:
                    return cached_suppliers

            query = self.db.collection('suppliers').where('ownerId', '==', owner_id)
            docs = query.get()
            suppliers = []
            for doc in docs:
                s = doc.to_dict() or {}
                s['id'] = doc.id
                suppliers.append(s)
            ttl = self._cache_ttl_from_env("SUPPLIERS_CACHE_TTL_SECONDS", 60.0)
            self._set_entity_cache(cache_key, suppliers, ttl)
            return suppliers
        except Exception as e:
            print(f"Erro ao buscar fornecedores: {e}")
            return []

    def register_supplier(self, supplier_data):
        try:
            doc_ref = self.db.collection('suppliers').document()
            supplier_data = dict(supplier_data or {})
            supplier_data['ownerId'] = self.user_id
            supplier_data.setdefault('registration_date', datetime.now(timezone.utc).strftime('%Y-%m-%d'))
            doc_ref.set(supplier_data)
            self._invalidate_entity_cache(prefix=f"suppliers:{self.user_id}")
            return doc_ref.id
        except Exception as e:
            print(f"Erro ao cadastrar fornecedor: {e}")
            return None

    def update_supplier(self, supplier_id, updated_data):
        try:
            doc_ref = self.db.collection('suppliers').document(supplier_id)
            doc_ref.update(updated_data or {})
            self._invalidate_entity_cache(prefix=f"suppliers:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao atualizar fornecedor: {e}")
            return False

    def delete_supplier(self, supplier_id):
        try:
            self.db.collection('suppliers').document(supplier_id).delete()
            self._invalidate_entity_cache(prefix=f"suppliers:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao deletar fornecedor: {e}")
            return False

    def update_vendor(self, vendor_id, updated_data):
        try:
            doc_ref = self.db.collection('vendors').document(vendor_id)
            doc_ref.update({
                'name': updated_data['name'],
                'email': updated_data['email'],
                'phone': updated_data['phone']
            })
            self._invalidate_entity_cache(prefix=f"vendors:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao atualizar vendedor: {e}")
            return False

    def delete_vendor(self, vendor_id):
        try:
            self.db.collection('vendors').document(vendor_id).delete()
            self._invalidate_entity_cache(prefix=f"vendors:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao deletar vendedor: {e}")
            return False

    def get_product_by_ean(self, ean_code):
        try:
            query = self.db.collection('products').where('ean', '==', ean_code).where('ownerId', '==', self.user_id)
            docs = query.get()
            for doc in docs:
                product = doc.to_dict()
                product['id'] = doc.id
                return product
            return None
        except Exception as e:
            print(f"Erro ao buscar produto por EAN: {e}")
            return None

    def register_product(self, product_data):
        """
        Salva um novo produto. Agora suporta 'productType' para diferenciar
        produtos simples de produtos com variação.
        """
        try:
            doc_ref = self.db.collection('products').document()
            product_data['ownerId'] = self.user_id
            product_data['createdAt'] = datetime.now(timezone.utc) # Adiciona data de criação
            doc_ref.set(product_data)
            self._invalidate_products_cache(self.user_id)
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao cadastrar produto: {e}")
            return False

    def update_product(self, product_id, updated_data):
        """
        Atualiza um produto existente. Também suporta a nova estrutura
        de produtos com variação.
        """
        try:
            doc_ref = self.db.collection('products').document(product_id)
            payload = dict(updated_data or {})
            payload['updatedAt'] = datetime.now(timezone.utc)
            doc_ref.update(payload)
            self._invalidate_products_cache(self.user_id)
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
            updated_owner = str(payload.get('ownerId') or "").strip()
            if updated_owner and updated_owner != str(self.user_id):
                self._invalidate_products_cache(updated_owner)
            return True
        except Exception as e:
            print(f"Erro ao atualizar produto: {e}")
            return False

    def delete_product(self, product_id: str) -> bool:
        """
        Exclui um produto pelo ID, garantindo que pertença ao usuário atual.
        Retorna True em caso de sucesso, False em caso de falha.
        """
        try:
            doc_ref = self.db.collection('products').document(product_id)
            snapshot = doc_ref.get()
            if not snapshot.exists:
                print(f"Produto {product_id} não encontrado para exclusão.")
                return False
            data = snapshot.to_dict() or {}
            owner = data.get('ownerId')
            if owner and owner != self.user_id:
                print(f"Permissão negada para excluir produto {product_id}: ownerId diferente.")
                return False

            # Se necessário, futuras verificações de referências (ex.: combos) podem ser adicionadas aqui.
            doc_ref.delete()
            if owner:
                self._invalidate_products_cache(str(owner))
            self._invalidate_products_cache(self.user_id)
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao excluir produto {product_id}: {e}")
            return False

    def get_sales(self):
        try:
            # 1. Define o fuso horário do Brasil (UTC-3)
            br_timezone = timezone(timedelta(hours=-3))

            # 2. Obtém a hora atual em UTC e a converte para o fuso horário do Brasil
            now_br = datetime.now(timezone.utc).astimezone(br_timezone)

            # 3. Calcula o início e o fim do dia COM BASE NA DATA DO BRASIL
            start_of_day_br = datetime.combine(now_br.date(), time.min, tzinfo=br_timezone)
            end_of_day_br = datetime.combine(now_br.date(), time.max, tzinfo=br_timezone)

            print(f"DEBUG (BRT): Buscando vendas entre {start_of_day_br} e {end_of_day_br}")

            # A query continua a mesma, mas agora com os limites de tempo corretos.
            # O Firestore irá lidar com a conversão interna para UTC.
            query = (self.db.collection('sales')
                    .where('userId', '==', self.user_id)
                    .where('date', '>=', start_of_day_br)
                    .where('date', '<=', end_of_day_br))

            docs = query.get()
            sales = []
            for doc in docs:
                sale = doc.to_dict()
                sale['id'] = doc.id
                sales.append(sale)

            print("DEBUG total vendas do dia:", len(sales))
            return sales
        except Exception as e:
            print(f"Erro ao buscar vendas: {e}")
            return []

    def get_customers(self, force_refresh: bool = False):
        try:
            owner_id = str(self.user_id or "").strip()
            if not owner_id:
                return []

            cache_key = f"customers:{owner_id}"
            if not force_refresh:
                cached_customers = self._get_entity_from_cache(cache_key)
                if cached_customers is not None:
                    return cached_customers

            query = self.db.collection('customers').where('ownerId', '==', owner_id)
            docs = query.get()
            customers = []
            for doc in docs:
                customer = doc.to_dict()
                customer['id'] = doc.id
                customers.append(customer)
            ttl = self._cache_ttl_from_env("CUSTOMERS_CACHE_TTL_SECONDS", 45.0)
            self._set_entity_cache(cache_key, customers, ttl)
            return customers
        except Exception as e:
            print(f"Erro ao buscar clientes: {e}")
            return []

    def register_customer(self, customer_data):
        try:
            doc_ref = self.db.collection('customers').document()
            customer_data['ownerId'] = self.user_id
            doc_ref.set(customer_data)
            self._invalidate_entity_cache(prefix=f"customers:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"customers_debt:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao cadastrar cliente: {e}")
            return False

    def add_rating(self, data: Dict) -> Dict:
        """
        Cria uma avaliação na coleção 'ratings'.

        Espera em data:
          - ownerId (str): ID do estabelecimento avaliado. (obrigatório)
          - userId (str): ID do usuário que avaliou. (obrigatório)
          - rating (int/float): nota de 1 a 5. (obrigatório)
          - productId (str, opcional para compatibilidade)
          - productName (str, opcional)
          - comment (str, opcional)
          - orderId (str, opcional)

        Retorna:
          { "success": True, "rating": {...} }
          ou
          { "success": False, "error": "..." }
        """
        try:
            owner_id = str(data.get("ownerId") or "").strip()
            user_id = str(data.get("userId") or "").strip()
            rating_value = data.get("rating")

            if not owner_id or not user_id or rating_value is None:
                return {
                    "success": False,
                    "error": "ownerId, userId e rating são obrigatórios."
                }

            # garante numérico
            try:
                rating_value = float(rating_value)
            except (TypeError, ValueError):
                return {
                    "success": False,
                    "error": "rating precisa ser numérico."
                }

            # força range 1–5
            if rating_value < 1:
                rating_value = 1.0
            if rating_value > 5:
                rating_value = 5.0

            product_id = str(data.get("productId") or "").strip() or None
            product_name = str(data.get("productName") or "").strip() or None
            comment = str(data.get("comment") or "").strip() or None
            order_id = str(data.get("orderId") or "").strip() or None

            payload = {
                "ownerId": owner_id,
                "userId": user_id,
                "rating": rating_value,
                "comment": comment,
                "orderId": order_id,
                "updatedAt": firestore.SERVER_TIMESTAMP,
            }
            if product_id:
                payload["productId"] = product_id
            if product_name:
                payload["productName"] = product_name

            if product_id:
                # Um documento estável evita avaliações duplicadas do mesmo
                # cliente para o mesmo produto e permite editar a nota depois.
                raw_key = f"{owner_id}\x1f{product_id}\x1f{user_id}".encode("utf-8")
                doc_id = hashlib.sha256(raw_key).hexdigest()
                doc_ref = self.db.collection("ratings").document(doc_id)
                try:
                    previous = doc_ref.get()
                    previous_data = previous.to_dict() or {} if previous.exists else {}
                except Exception:
                    previous_data = {}
                payload["createdAt"] = previous_data.get("createdAt") or firestore.SERVER_TIMESTAMP
                doc_ref.set(payload, merge=True)
                stored = dict(payload)
                stored["createdAt"] = previous_data.get("createdAt") or datetime.now(timezone.utc)
                stored["updatedAt"] = datetime.now(timezone.utc)
            else:
                # Mantém o comportamento antigo para integrações que ainda
                # registram uma avaliação geral do estabelecimento.
                payload["createdAt"] = firestore.SERVER_TIMESTAMP
                doc_ref = self.db.collection("ratings").document()
                doc_ref.set(payload)
                stored = dict(payload)
                stored["createdAt"] = datetime.now(timezone.utc)
                stored["updatedAt"] = datetime.now(timezone.utc)

            for field in ("createdAt", "updatedAt"):
                value = stored.get(field)
                if hasattr(value, "to_datetime"):
                    value = value.to_datetime()
                if isinstance(value, datetime):
                    stored[field] = value.isoformat()
                else:
                    stored.pop(field, None)

            stored["id"] = doc_ref.id
            self._invalidate_entity_cache(prefix=f"ratings:{owner_id}:")

            return {
                "success": True,
                "rating": stored
            }

        except Exception as e:
            logging.error(f"Erro ao criar avaliação: {e}")
            return {
                "success": False,
                "error": "Erro interno ao salvar avaliação."
            }

    def get_ratings_feed(
        self,
        owner_id: str,
        limit: int = 20,
        product_id: Optional[str] = None,
    ) -> Dict:
        """
        Busca uma vez e retorna avaliações + resumo. Quando product_id é
        informado, somente avaliações daquele produto entram no resultado.
        """
        try:
            owner_id = str(owner_id or "").strip()
            product_id = str(product_id or "").strip() or None
            cache_key = f"ratings:{owner_id}:{product_id or '__all__'}"
            cached_feed = self._get_entity_from_cache(cache_key)
            if cached_feed is not None:
                cached_feed["ratings"] = cached_feed.get("ratings", [])[:limit]
                return cached_feed
            query = self.db.collection("ratings").where("ownerId", "==", owner_id)
            if product_id:
                query = query.where("productId", "==", product_id)
            docs = query.stream()
            ratings: List[Dict] = []
            total = 0.0
            count = 0
            distribution = {str(value): 0 for value in range(1, 6)}

            for doc in docs:
                d = doc.to_dict() or {}
                d["id"] = doc.id
                try:
                    numeric_rating = float(d.get("rating"))
                except (TypeError, ValueError):
                    continue
                if numeric_rating < 1 or numeric_rating > 5:
                    continue
                d["rating"] = numeric_rating
                total += numeric_rating
                count += 1
                distribution[str(int(round(numeric_rating)))] += 1
                for field in ("createdAt", "updatedAt"):
                    value = d.get(field)
                    if hasattr(value, "to_datetime"):
                        value = value.to_datetime()
                    if isinstance(value, datetime):
                        d[field] = value.isoformat()
                    else:
                        d.pop(field, None)
                ratings.append(d)

            ratings.sort(
                key=lambda item: item.get("updatedAt") or item.get("createdAt") or "",
                reverse=True,
            )
            summary = {
                "ownerId": owner_id,
                "average": round(total / count, 2) if count else 0.0,
                "count": count,
                "distribution": distribution,
            }
            if product_id:
                summary["productId"] = product_id
            full_feed = {"summary": summary, "ratings": ratings}
            ttl = self._cache_ttl_from_env("RATINGS_CACHE_TTL_SECONDS", 30.0)
            self._set_entity_cache(cache_key, full_feed, ttl)
            return {"summary": summary, "ratings": ratings[:limit]}

        except Exception as e:
            logging.error(f"Erro ao buscar avaliações: {e}")
            summary = {
                "ownerId": owner_id,
                "average": 0.0,
                "count": 0,
                "distribution": {str(value): 0 for value in range(1, 6)},
            }
            if product_id:
                summary["productId"] = product_id
            return {"summary": summary, "ratings": []}

    def get_ratings_for_owner(
        self,
        owner_id: str,
        limit: int = 20,
        product_id: Optional[str] = None,
    ) -> List[Dict]:
        return self.get_ratings_feed(owner_id, limit=limit, product_id=product_id)["ratings"]

    def get_owner_rating_summary(
        self,
        owner_id: str,
        product_id: Optional[str] = None,
    ) -> Dict:
        return self.get_ratings_feed(owner_id, limit=0, product_id=product_id)["summary"]

    def get_orders(self, user_id=None, owner_id=None):
        try:
            if user_id:
                query = self.db.collection('orders').where('userId', '==', user_id)
            else:
                query = self.db.collection('orders').where('ownerId', '==', owner_id or self.user_id)

            docs = query.get()
            orders = []

            for doc in docs:
                order = doc.to_dict()
                order['id'] = doc.id

                order.setdefault('customerName', 'N/A')
                order.setdefault('address', 'N/A')
                order.setdefault('phone', 'N/A')
                order.setdefault('deliveryType', 'pickup')
                order.setdefault('deliveryFee', 0.0)
                order.setdefault('paymentMethod', 'N/A')
                order.setdefault('tableNumber', 'Nenhuma')
                order.setdefault('subtotal', 0.0)
                order.setdefault('total', 0.0)
                order.setdefault('status', 'pending')
                order.setdefault('createdAt', None)
                order.setdefault('items', [])

                normalized_items = []
                for item in order['items']:
                    normalized_items.append({
                        'id': item.get('id', None),
                        'name': item.get('name') or item.get('productName', 'N/A'),
                        'quantity': item.get('quantity') or item.get('qty', 0),
                        'price': item.get('price') or item.get('unitPrice', 0.0),
                        'subtotal': item.get('subtotal') or item.get('total', 0.0)
                    })
                order['items'] = normalized_items

                if not isinstance(order['deliveryFee'], (int, float)):
                    order['deliveryFee'] = 0.0
                if not isinstance(order['total'], (int, float)):
                    order['total'] = order.get('subtotal', 0.0)
                if not isinstance(order['subtotal'], (int, float)):
                    order['subtotal'] = 0.0

                orders.append(order)

            return orders

        except Exception as e:
            print(f"Erro ao obter pedidos: {e}")
            return []

    def update_order(self, order_id, updated_data):
        try:
            doc_ref = self.db.collection('orders').document(order_id)
            doc_ref.update({'status': updated_data['status']})
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao atualizar pedido: {e}")
            return False

    def update_order_fields(self, order_id: str, updates: dict) -> bool:
        """Atualiza campos arbitrários do pedido (uso interno em pagamentos)."""
        try:
            if not isinstance(updates, dict):
                return False
            updates = dict(updates)
            # Atribui timestamp de atualização se fizer sentido
            updates.setdefault('updatedAt', datetime.now(timezone.utc))
            self.db.collection('orders').document(order_id).update(updates)
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao atualizar campos do pedido {order_id}: {e}")
            return False

    def get_order_by_id(self, order_id: str):
        """Busca um pedido por ID (sem exigir user_id)."""
        try:
            doc = self.db.collection('orders').document(order_id).get()
            if not doc.exists:
                return None
            data = doc.to_dict() or {}
            data['id'] = doc.id
            return data
        except Exception as e:
            print(f"Erro ao buscar pedido por ID: {e}")
            return None

    def refresh_token(self):
        # Método mantido para compatibilidade, mas não necessário com SDK
        print("Token refresh não é necessário com Firebase Admin SDK.")
        return True

    def open_cash(self, initial_amount):
        try:
            doc_ref = self.db.collection('cash_control').document()
            cash_data = {
                'userId': self.user_id,
                'openDate': datetime.now(timezone.utc), # Padronizado
                'initialAmount': initial_amount,
                'status': 'open'
            }
            doc_ref.set(cash_data)
            self._invalidate_entity_cache(prefix=f"cash_open:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"cash_history:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
            return doc_ref.id
        except Exception as e:
            logging.error(f"Erro ao abrir caixa: {e}")
            return None

    # 🚀 MELHORIA: Padronização de datas para UTC
    def close_cash(self, cash_id, final_amount):
        try:
            doc_ref = self.db.collection('cash_control').document(cash_id)
            doc_ref.update({
                'status': 'closed',
                'closeDate': datetime.now(timezone.utc), # Padronizado
                'finalAmount': final_amount
            })
            self._invalidate_entity_cache(prefix=f"cash_open:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"cash_history:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"cash_movements:{cash_id}")
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
            return True
        except Exception as e:
            logging.error(f"Erro ao fechar caixa: {e}")
            return False

    def get_open_cash(self, force_refresh: bool = False):
        try:
            user_id = str(self.user_id or "").strip()
            if not user_id:
                return None

            cache_key = f"cash_open:{user_id}"
            if not force_refresh:
                cached_cash = self._get_entity_from_cache(cache_key)
                if cached_cash is not None:
                    return cached_cash or None

            query = self.db.collection('cash_control').where('userId', '==', self.user_id).where('status', '==', 'open')
            docs = query.get()
            for doc in docs:
                cash = doc.to_dict()
                cash['id'] = doc.id
                ttl = self._cache_ttl_from_env("CASH_OPEN_CACHE_TTL_SECONDS", 5.0)
                self._set_entity_cache(cache_key, cash, ttl)
                return cash
            ttl = self._cache_ttl_from_env("CASH_OPEN_CACHE_TTL_SECONDS", 5.0)
            self._set_entity_cache(cache_key, {}, ttl)
            return None
        except Exception as e:
            print(f"Erro ao buscar caixa aberto: {e}")
            return None

    def add_cash_movement(self, cash_id, movement_data):
        try:
            doc_ref = self.db.collection('cash_control').document(cash_id).collection('movements').document()
            movement_data['date'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            doc_ref.set(movement_data)
            self._invalidate_entity_cache(prefix=f"cash_movements:{cash_id}")
            self._invalidate_entity_cache(prefix=f"cash_history:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao registrar movimentação: {e}")
            return False

    def get_cash_movements(self, cash_id, force_refresh: bool = False):
        try:
            cash_key = str(cash_id or "").strip()
            if not cash_key:
                return []

            cache_key = f"cash_movements:{cash_key}"
            if not force_refresh:
                cached_movements = self._get_entity_from_cache(cache_key)
                if cached_movements is not None:
                    return cached_movements

            docs = self.db.collection('cash_control').document(cash_id).collection('movements').get()
            movements = []
            for doc in docs:
                movement = doc.to_dict()
                movement['id'] = doc.id
                movements.append(movement)
            ttl = self._cache_ttl_from_env("CASH_MOVEMENTS_CACHE_TTL_SECONDS", 8.0)
            self._set_entity_cache(cache_key, movements, ttl)
            return movements
        except Exception as e:
            print(f"Erro ao buscar movimentações: {e}")
            return []

    def get_cash_history(self, force_refresh: bool = False):
        try:
            user_id = str(self.user_id or "").strip()
            if not user_id:
                return []

            cache_key = f"cash_history:{user_id}"
            if not force_refresh:
                cached_history = self._get_entity_from_cache(cache_key)
                if cached_history is not None:
                    return cached_history

            query = self.db.collection('cash_control').where('userId', '==', self.user_id)
            docs = query.get()
            cash_records = []
            for doc in docs:
                cash = doc.to_dict()
                cash['id'] = doc.id
                cash_records.append(cash)
            ttl = self._cache_ttl_from_env("CASH_HISTORY_CACHE_TTL_SECONDS", 15.0)
            self._set_entity_cache(cache_key, cash_records, ttl)
            return cash_records
        except Exception as e:
            print(f"Erro ao buscar histórico de caixas: {e}")
            return []

    def save_debt(self, debt_data):
        try:
            debt_ref = self.db.collection("debts").document()
            debt_data["id"] = debt_ref.id
            debt_data["createdAt"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            debt_data["status"] = "pending"
            debt_ref.set(debt_data)

            # 🔹 Atualiza totalDebt no cliente
            customer_id = debt_data.get("customerId") or debt_data.get("customer_id")
            if customer_id:
                customer_ref = self.db.collection("customers").document(customer_id)
                snapshot = customer_ref.get()
                if snapshot.exists:
                    current = snapshot.to_dict().get("totalDebt", 0.0)
                    new_total = float(current) + float(debt_data.get("total", 0.0))
                    customer_ref.update({"totalDebt": new_total})

            self._invalidate_entity_cache(prefix=f"customers:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"customers_debt:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao salvar dívida: {e}")
            return False

    def get_debts_by_customer(self, customer_id: str) -> list:
        try:
            # Query agora filtra por status
            debts_query = self.db.collection("debts").where("customerId", "==", customer_id).where("status", "==", "pending")
            debts = debts_query.get()

            result = []
            for debt in debts:
                data = debt.to_dict()
                # Converte o timestamp do Firestore para uma string ISO para ser enviada via JSON
                if 'date' in data and isinstance(data['date'], datetime):
                    data['date'] = data['date'].isoformat()

                result.append({
                    'id': debt.id,
                    'saleId': data.get('saleId'),
                    'date': data.get('date'),
                    'total': float(data.get('total', 0.0)),
                    'status': data.get('status', 'pending')
                })
            return result
        except Exception as e:
            print(f"Erro ao buscar dívidas: {e}")
            return []

    def update_debt(self, debt_id, updates):
        try:
            debt_ref = self.db.collection("debts").document(debt_id)
            debt_ref.update(updates)
            return True
        except Exception as e:
            print(f"Erro ao atualizar dívida: {e}")
            return False

    def record_debt_payment(self, debt_id: str, payment_amount: float, payment_date: str, method: str = None) -> bool:
        try:
            debt_ref = self.db.collection("debts").document(debt_id)
            debt = debt_ref.get()
            if not debt.exists:
                print(f"Dívida {debt_id} não encontrada.")
                return False
            data = debt.to_dict()
            current = float(data.get('total', 0.0))
            new_total = current - payment_amount
            debt_ref.update({
                'total': new_total,
                'lastPaymentDate': payment_date,
                'status': 'paid' if new_total <= 0 else 'pending'
            })
            # Registrar pagamento na subcoleção
            payment_ref = debt_ref.collection('payments').document()
            payment_ref.set({
                'amount': float(payment_amount),
                'date': payment_date,
                'debtId': debt_id,
                'method': method or 'Não especificado'
            })
            return True
        except Exception as e:
            print(f"Erro em record_debt_payment: {e}")
            return False

    def pay_customer_debts(self, customer_id, payment_amount, payment_date, payment_method):
        """
        Paga as dívidas de um cliente em ordem cronológica e atualiza o campo totalDebt no documento do cliente.
        - customer_id: str -> ID do cliente
        - payment_amount: float -> Valor total pago
        - payment_date: str -> Data do pagamento (YYYY-MM-DD HH:MM:SS)
        - payment_method: str -> Método de pagamento
        """
        try:
            # Buscar todas as dívidas pendentes do cliente, em ordem de criação
            debts = self.db.collection("debts") \
                .where("customerId", "==", customer_id) \
                .where("status", "==", "pending") \
                .order_by("createdAt") \
                .get()

            remaining_payment = float(payment_amount)
            updated_debts = []

            for debt in debts:
                if remaining_payment <= 0:
                    break

                debt_id = debt.id
                debt_data = debt.to_dict()
                current_total = float(debt_data.get("total", 0.0))

                # Se a dívida já está zerada por algum motivo, pula
                if current_total <= 0:
                    continue

                # Calcula quanto pagar nessa dívida
                payment_for_debt = min(remaining_payment, current_total)
                new_total = current_total - payment_for_debt

                # Atualiza a dívida
                updates = {
                    "total": new_total,
                    "lastPaymentDate": payment_date,
                    "status": "paid" if new_total <= 0 else "pending"
                }
                debt_ref = self.db.collection("debts").document(debt_id)
                debt_ref.update(updates)

                # Registrar pagamento na subcoleção payments
                payment_ref = debt_ref.collection("payments").document()
                payment_ref.set({
                    "amount": float(payment_for_debt),
                    "date": payment_date,
                    "debtId": debt_id,
                    "method": payment_method or "Não especificado"
                })

                # Subtrai do pagamento restante
                remaining_payment -= payment_for_debt
                updated_debts.append(debt_id)

            # 🔹 Atualiza totalDebt no documento do cliente
            if updated_debts:
                customer_ref = self.db.collection("customers").document(customer_id)
                snapshot = customer_ref.get()
                if snapshot.exists:
                    current_total_debt = float(snapshot.to_dict().get("totalDebt", 0.0))
                    # Garante que não fique negativo
                    new_total_debt = max(0.0, current_total_debt - float(payment_amount))
                    customer_ref.update({"totalDebt": new_total_debt})
                self._invalidate_entity_cache(prefix=f"customers:{self.user_id}")
                self._invalidate_entity_cache(prefix=f"customers_debt:{self.user_id}")
                return True
            else:
                print(f"Nenhuma dívida pendente encontrada para o cliente {customer_id}.")
                return False

        except Exception as e:
            print(f"Erro ao processar pagamento de dívidas do cliente: {e}")
            return False


    def get_payments_by_customer(self, customer_id: str) -> list:
        # Histórico global de pagamentos (coleção 'payments')
        try:
            payments = []
            docs = self.db.collection('payments').where('customerId', '==', customer_id).order_by('date', direction=firestore.Query.DESCENDING).get()
            for doc in docs:
                d = doc.to_dict()
                payments.append({ 'id': doc.id, **d })
            return payments
        except Exception as e:
            print(f"Erro ao obter pagamentos globais: {e}")
            return []

    def get_sales_by_period(self, start_date, end_date):
        """
        Busca vendas em um período específico.
        start_date e end_date devem estar no formato 'YYYY-MM-DD'.
        As queries são feitas no campo 'date', que é um Timestamp do Firestore.
        """
        try:
            # Converte as datas string para objetos datetime com fuso horário UTC
            start_datetime = datetime.strptime(start_date, '%Y-%m-%d').replace(tzinfo=timezone.utc)
            # Garante que a data final inclua todo o dia até 23:59:59
            end_datetime = datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)

            # A query correta para campos de timestamp no Firestore
            query = self.db.collection('sales') \
                        .where('userId', '==', self.user_id) \
                        .where('date', '>=', start_datetime) \
                        .where('date', '<=', end_datetime)

            docs = query.stream()
            sales = []
            for doc in docs:
                sale_data = doc.to_dict()
                sale_data['id'] = doc.id
                # Converte o timestamp do Firestore para uma string ISO para ser enviada via JSON
                if 'date' in sale_data and isinstance(sale_data['date'], datetime):
                    sale_data['date'] = sale_data['date'].isoformat()
                sales.append(sale_data)

            return sales

        except Exception as e:
            print(f"Erro ao buscar vendas por período: {e}")
            import traceback
            traceback.print_exc()
            return []

    def get_product_by_id(self, product_id):
        try:
            doc = self.db.collection('products').document(product_id).get()
            if doc.exists:
                return doc.to_dict()
            return {'name': 'Desconhecido'}  # Fallback if product not found
        except Exception as e:
            print(f"Error fetching product {product_id}: {e}")
            return {'name': 'Desconhecido'}

    def get_vendor_by_id(self, vendor_id):
        try:
            doc = self.db.collection('vendors').document(vendor_id).get()
            if doc.exists:
                return doc.to_dict()
            return {'name': 'Sem Vendedor'}  # Fallback if vendor not found
        except Exception as e:
            print(f"Error fetching vendor {vendor_id}: {e}")
            return {'name': 'Sem Vendedor'}

    def register_table(self, table_data):
        try:
            doc_ref = self.db.collection('tables').document()
            table_data['ownerId'] = self.user_id
            doc_ref.set(table_data)
            self._invalidate_tables_cache()
            return True
        except Exception as e:
            print(f"Erro ao cadastrar mesa: {e}")
            return False

    def get_tables(self, force_refresh: bool = False):
        try:
            if not force_refresh:
                cached_tables = self._get_tables_from_cache()
                if cached_tables is not None:
                    return cached_tables

            query = self.db.collection('tables').where('ownerId', '==', self.user_id)
            docs = query.get()
            tables = []
            for doc in docs:
                table = doc.to_dict()
                table['id'] = doc.id
                tables.append(table)
            self._set_tables_cache(tables)
            return tables
        except Exception as e:
            print(f"Erro ao buscar mesas: {e}")
            return []

    def update_table(self, table_id, updated_data):
        try:
            doc_ref = self.db.collection('tables').document(table_id)
            doc_ref.update(updated_data)
            self._invalidate_tables_cache()
            return True
        except Exception as e:
            print(f"Erro ao atualizar mesa: {e}")
            return False

    def delete_table(self, table_id):
        try:
            self.db.collection('tables').document(table_id).delete()
            self._invalidate_tables_cache()
            return True
        except Exception as e:
            print(f"Erro ao deletar mesa: {e}")
            return False

    @staticmethod
    def _clone_item(item: Dict[str, Any]) -> Dict[str, Any]:
        return dict(item or {})

    def _merge_item_into_order(self, order: List[Dict[str, Any]], item_to_add: Dict[str, Any]) -> None:
        item_to_add = dict(item_to_add or {})
        key_to_add = self._table_item_key(item_to_add)
        qty_to_add = self._safe_float(item_to_add.get("quantity"), 0.0)
        if not key_to_add or qty_to_add <= 0:
            return

        def _norm_qty(raw: float):
            return int(raw) if abs(raw - int(raw)) < 1e-9 else raw

        for existing in order:
            if self._table_item_key(existing) == key_to_add:
                existing_qty = self._safe_float(existing.get("quantity"), 0.0)
                merged_qty = existing_qty + qty_to_add
                existing["quantity"] = _norm_qty(merged_qty)
                existing["subtotal"] = self._safe_float(existing.get("price"), 0.0) * self._safe_float(existing.get("quantity"), 0.0)
                return

        item_to_add["quantity"] = _norm_qty(qty_to_add)
        item_to_add["subtotal"] = self._safe_float(item_to_add.get("price"), 0.0) * qty_to_add
        order.append(item_to_add)

    @staticmethod
    def _status_for_order(order: List[Dict[str, Any]]) -> str:
        return "em atendimento" if (order or []) else "livre"

    def transfer_table_item(self, source_table_id: str, target_table_id: str, item_key: str, quantity: int) -> Dict[str, Any]:
        """
        Move um item (ou parte da quantidade) entre mesas de forma transacional.
        """
        try:
            source_table_id = str(source_table_id or "").strip()
            target_table_id = str(target_table_id or "").strip()
            item_key = str(item_key or "").strip()
            qty = int(quantity or 0)

            if not source_table_id or not target_table_id or not item_key:
                return {"success": False, "error": "Parâmetros obrigatórios ausentes."}
            if source_table_id == target_table_id:
                return {"success": False, "error": "Selecione mesas diferentes para transferência."}
            if qty <= 0:
                return {"success": False, "error": "Quantidade inválida para transferência."}

            source_ref = self.db.collection("tables").document(source_table_id)
            target_ref = self.db.collection("tables").document(target_table_id)
            transaction = self.db.transaction()

            @firestore.transactional
            def _txn(txn):
                source_snap = source_ref.get(transaction=txn)
                target_snap = target_ref.get(transaction=txn)

                if not source_snap.exists or not target_snap.exists:
                    raise ValueError("Mesa de origem ou destino não encontrada.")

                source_data = source_snap.to_dict() or {}
                target_data = target_snap.to_dict() or {}

                if source_data.get("ownerId") != self.user_id or target_data.get("ownerId") != self.user_id:
                    raise ValueError("Permissão negada para transferir entre essas mesas.")

                source_order = [self._clone_item(i) for i in (source_data.get("currentOrder") or [])]
                target_order = [self._clone_item(i) for i in (target_data.get("currentOrder") or [])]

                source_item = next((i for i in source_order if self._table_item_key(i) == item_key), None)
                if not source_item:
                    raise ValueError("Item não encontrado na mesa de origem.")

                source_qty = int(self._safe_float(source_item.get("quantity"), 0.0))
                if source_qty <= 0:
                    raise ValueError("Item da origem está com quantidade inválida.")
                if qty > source_qty:
                    raise ValueError("Quantidade solicitada maior que disponível na mesa de origem.")

                moved_item = self._clone_item(source_item)
                moved_item["quantity"] = qty
                moved_item["subtotal"] = self._safe_float(moved_item.get("price"), 0.0) * qty

                remaining_qty = source_qty - qty
                if remaining_qty <= 0:
                    source_order = [i for i in source_order if self._table_item_key(i) != item_key]
                else:
                    source_item["quantity"] = remaining_qty
                    source_item["subtotal"] = self._safe_float(source_item.get("price"), 0.0) * remaining_qty

                self._merge_item_into_order(target_order, moved_item)

                source_status = self._status_for_order(source_order)
                target_status = self._status_for_order(target_order)
                now = datetime.now(timezone.utc)

                txn.update(source_ref, {"currentOrder": source_order, "status": source_status, "updatedAt": now})
                txn.update(target_ref, {"currentOrder": target_order, "status": target_status, "updatedAt": now})

                source_data["currentOrder"] = source_order
                source_data["status"] = source_status
                source_data["id"] = source_snap.id
                target_data["currentOrder"] = target_order
                target_data["status"] = target_status
                target_data["id"] = target_snap.id
                return source_data, target_data

            source_data, target_data = _txn(transaction)
            self._invalidate_tables_cache()
            return {"success": True, "sourceTable": source_data, "targetTable": target_data}
        except ValueError as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            print(f"Erro ao transferir item entre mesas: {e}")
            return {"success": False, "error": "Falha interna ao transferir item entre mesas."}

    def merge_tables(self, source_table_id: str, target_table_id: str) -> Dict[str, Any]:
        """
        Une duas mesas de forma transacional:
          - Itens da origem são agregados no destino.
          - Mesa de origem permanece cadastrada, porém é liberada.
        """
        try:
            source_table_id = str(source_table_id or "").strip()
            target_table_id = str(target_table_id or "").strip()

            if not source_table_id or not target_table_id:
                return {"success": False, "error": "Parâmetros obrigatórios ausentes."}
            if source_table_id == target_table_id:
                return {"success": False, "error": "Selecione mesas diferentes para unir."}

            source_ref = self.db.collection("tables").document(source_table_id)
            target_ref = self.db.collection("tables").document(target_table_id)
            transaction = self.db.transaction()

            @firestore.transactional
            def _txn(txn):
                source_snap = source_ref.get(transaction=txn)
                target_snap = target_ref.get(transaction=txn)

                if not source_snap.exists or not target_snap.exists:
                    raise ValueError("Mesa de origem ou destino não encontrada.")

                source_data = source_snap.to_dict() or {}
                target_data = target_snap.to_dict() or {}

                if source_data.get("ownerId") != self.user_id or target_data.get("ownerId") != self.user_id:
                    raise ValueError("Permissão negada para unir essas mesas.")

                source_order = [self._clone_item(i) for i in (source_data.get("currentOrder") or [])]
                target_order = [self._clone_item(i) for i in (target_data.get("currentOrder") or [])]

                for item in source_order:
                    self._merge_item_into_order(target_order, item)

                now = datetime.now(timezone.utc)
                merge_record = {
                    "id": str(uuid.uuid4()),
                    "sourceTableId": source_snap.id,
                    "sourceTableName": source_data.get("name"),
                    "targetTableId": target_snap.id,
                    "targetTableName": target_data.get("name"),
                    "itemCountMoved": len(source_order),
                    "createdAt": now.isoformat(),
                }

                target_history = list(target_data.get("mergeHistory") or [])
                target_history.append(merge_record)

                txn.update(target_ref, {
                    "currentOrder": target_order,
                    "status": self._status_for_order(target_order),
                    "mergeHistory": target_history,
                    "updatedAt": now,
                })

                txn.update(source_ref, {
                    "currentOrder": [],
                    "status": "livre",
                    "lastMergedIntoTableId": target_snap.id,
                    "lastMergedAt": now,
                    "updatedAt": now,
                })

                target_data["currentOrder"] = target_order
                target_data["status"] = self._status_for_order(target_order)
                target_data["id"] = target_snap.id
                source_data["currentOrder"] = []
                source_data["status"] = "livre"
                source_data["id"] = source_snap.id
                return source_data, target_data, merge_record

            source_data, target_data, merge_record = _txn(transaction)
            self._invalidate_tables_cache()
            return {
                "success": True,
                "sourceTable": source_data,
                "targetTable": target_data,
                "mergeRecord": merge_record,
            }
        except ValueError as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            print(f"Erro ao unir mesas: {e}")
            return {"success": False, "error": "Falha interna ao unir mesas."}

    def split_table_bill(self, table_id: str, people_count: int) -> Dict[str, Any]:
        """
        Divide a conta da mesa por quantidade de pessoas e registra histórico no documento da mesa.
        """
        try:
            table_id = str(table_id or "").strip()
            people_count = int(people_count or 0)

            if not table_id:
                return {"success": False, "error": "table_id é obrigatório."}
            if people_count < 2:
                return {"success": False, "error": "A divisão por pessoas exige ao menos 2 pessoas."}

            table_ref = self.db.collection("tables").document(table_id)
            table_snap = table_ref.get()
            if not table_snap.exists:
                return {"success": False, "error": "Mesa não encontrada."}

            table_data = table_snap.to_dict() or {}
            if table_data.get("ownerId") != self.user_id:
                return {"success": False, "error": "Permissão negada para dividir esta mesa."}

            order_items = table_data.get("currentOrder") or []
            total = sum(
                self._safe_float(i.get("price"), 0.0) * self._safe_float(i.get("quantity"), 0.0)
                for i in order_items
                if isinstance(i, dict)
            )

            if total <= 0:
                return {"success": False, "error": "A mesa está sem itens para dividir."}

            per_person = round(total / people_count, 2)
            amounts = [per_person] * people_count
            delta = round(total - sum(amounts), 2)
            if amounts:
                amounts[0] = round(amounts[0] + delta, 2)

            now = datetime.now(timezone.utc)
            split_record = {
                "id": str(uuid.uuid4()),
                "peopleCount": people_count,
                "total": round(total, 2),
                "amounts": amounts,
                "createdAt": now.isoformat(),
                "status": "created",
            }

            table_ref.update({
                "splitHistory": firestore.ArrayUnion([split_record]),
                "updatedAt": now,
            })
            self._invalidate_tables_cache()

            return {
                "success": True,
                "tableId": table_id,
                "tableName": table_data.get("name"),
                "split": split_record,
            }
        except Exception as e:
            print(f"Erro ao dividir conta por pessoas: {e}")
            return {"success": False, "error": "Falha interna ao dividir conta por pessoas."}

    def cancel_sale(self, sale_id):
        """
        Cancela uma venda e, se for uma venda a prazo (fiado), cancela a dívida
        correspondente e ajusta o saldo devedor do cliente.
        A lógica de transação foi reestruturada para seguir a regra de "leituras primeiro".
        """
        transaction = self.db.transaction()
        sale_ref = self.db.collection('sales').document(sale_id)

        @firestore.transactional
        def cancel_sale_transaction(transaction, sale_ref):
            # --- ETAPA 1: LEITURA DE TODOS OS DADOS ---

            # 1.1. Lê os dados da venda
            sale_snapshot = sale_ref.get(transaction=transaction)
            if not sale_snapshot.exists:
                raise Exception("Venda não encontrada.")

            sale_data = sale_snapshot.to_dict()
            if sale_data.get('status') == 'cancelled':
                raise Exception("Esta venda já foi cancelada.")

            # 1.2. Se for fiado, lê os dados da dívida e do cliente ANTES de escrever
            debt_to_cancel_ref = None
            customer_ref = None
            debt_amount = 0.0

            is_fiado = any(pm.get('method') == 'FIADO' for pm in sale_data.get('paymentMethods', []))
            if is_fiado:
                sale_number = sale_data.get('saleNumber')
                if sale_number:
                    debts_ref = self.db.collection('debts')
                    query = debts_ref.where('saleId', '==', sale_number).where('userId', '==', self.user_id).limit(1)
                    debts_stream = query.stream(transaction=transaction)
                    debt_snapshot = next(debts_stream, None)

                    if debt_snapshot and debt_snapshot.exists:
                        debt_to_cancel_ref = debt_snapshot.reference
                        debt_data = debt_snapshot.to_dict()
                        debt_amount = float(debt_data.get('total', 0.0))

                        customer_id = debt_data.get('customerId')
                        if customer_id:
                            customer_ref = self.db.collection('customers').document(customer_id)

            restock_ops: List[Tuple[Any, Dict[str, Any]]] = []
            if sale_data.get("stockMovementApplied"):
                stock_movements = self._collect_stock_movements(sale_data.get("items") or [])
                if stock_movements:
                    restock_ops = self._prepare_stock_update_ops(
                        transaction,
                        stock_movements,
                        increase=True,
                        block_on_insufficient=False,
                        allow_negative_stock=True,
                        ignore_missing_products=True,
                    )

            # --- ETAPA 2: ESCRITA DE TODAS AS ALTERAÇÕES ---

            # 2.1. Escreve a atualização da venda
            transaction.update(sale_ref, {
                'status': 'cancelled',
                'cancelledAt': datetime.now(timezone.utc)
            })

            # 2.2. Se encontrou uma dívida e um cliente, escreve as atualizações neles
            if debt_to_cancel_ref:
                transaction.update(debt_to_cancel_ref, {'status': 'cancelled'})

            if customer_ref and debt_amount > 0:
                transaction.update(customer_ref, {
                    'totalDebt': firestore.Increment(-debt_amount)
                })

            for ref, payload in restock_ops:
                transaction.update(ref, payload)

        # Executa a transação com a nova lógica
        cancel_sale_transaction(transaction, sale_ref)
        self._invalidate_products_cache(self.user_id)
        self._invalidate_entity_cache(prefix=f"customers:{self.user_id}")
        self._invalidate_entity_cache(prefix=f"customers_debt:{self.user_id}")
        self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
        return True

    def get_total_debt(self, customer_id: str) -> float:
        """
        Retorna o total de dívida pendente registrado no documento do cliente (campo 'totalDebt').
        Se o campo não existir, soma as dívidas individuais pendentes como fallback.
        """
        try:
            cust_ref = self.db.collection('customers').document(customer_id)
            doc = cust_ref.get()
            if doc.exists:
                data = doc.to_dict()
                if 'totalDebt' in data:
                    return float(data.get('totalDebt', 0.0))
                else:
                    # Fallback: soma dívidas pendentes individuais
                    debts = self.get_debts_by_customer(customer_id)
                    return sum(float(d.get('total', 0.0)) for d in debts if d.get('status') == 'pending')
            return 0.0
        except Exception as e:
            print(f"Erro ao obter totalDebt: {e}")
            return 0.0

    def pay_customer_total(self, customer_id: str, amount: float, date_str: str, method: str) -> bool:
        """
        Deduz o valor 'amount' apenas do campo totalDebt do cliente e registra o pagamento em 'payments'.
        Usa transação correta via decorator firestore.transactional.
        """
        try:
            cust_ref = self.db.collection('customers').document(customer_id)

            @firestore.transactional
            def update_total(transaction, ref):
                snapshot = ref.get(transaction=transaction)
                data = snapshot.to_dict() or {}
                # Determina valor atual
                if 'totalDebt' in data:
                    current = float(data.get('totalDebt', 0.0))
                else:
                    debts = self.get_debts_by_customer(customer_id)
                    current = sum(float(d.get('total', 0.0)) for d in debts if d.get('status') == 'pending')
                new_total = current - amount
                if new_total < 0:
                    raise ValueError('Pagamento excede o total de dívida')
                transaction.update(ref, {'totalDebt': new_total})

            # Executa a transação
            transaction = self.db.transaction()
            update_total(transaction, cust_ref)

            # Registrar pagamento global
            payments_ref = self.db.collection('payments')
            payments_ref.add({
                'customerId': customer_id,
                'amount': float(amount),
                'date': date_str,
                'method': method or 'Não especificado'
            })
            self._invalidate_entity_cache(prefix=f"customers:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"customers_debt:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro no pay_customer_total: {e}")
            return False

    def add_category(self, category_data):
        try:
            category_data['ownerId'] = self.user_id  # Add ownerId
            category_data['createdAt'] = datetime.now()
            doc_ref = self.db.collection('categories').add(category_data)
            self._invalidate_entity_cache(prefix=f"categories:{self.user_id}")
            return doc_ref[1].id  # Return the ID of the new document
        except Exception as e:
            print(f"Error adding category: {e}")
            return None

    def get_categories(self, force_refresh: bool = False):
        try:
            owner_id = str(self.user_id or "").strip()
            if not owner_id:
                return []

            cache_key = f"categories:{owner_id}"
            if not force_refresh:
                cached_categories = self._get_entity_from_cache(cache_key)
                if cached_categories is not None:
                    return cached_categories

            categories_ref = self.db.collection('categories').where('ownerId', '==', owner_id).order_by('name')
            docs = categories_ref.stream()
            categories = []
            for doc in docs:
                category = doc.to_dict()
                category['id'] = doc.id
                categories.append(category)
            ttl = self._cache_ttl_from_env("CATEGORIES_CACHE_TTL_SECONDS", 90.0)
            self._set_entity_cache(cache_key, categories, ttl)
            return categories
        except Exception as e:
            print(f"Error getting categories: {e}")
            return []

    def update_category(self, category_id, data):
        try:
            # Ensure ownerId is not accidentally changed or ensure the user owns this category
            category_ref = self.db.collection('categories').document(category_id)

            # Optional: Check if the document belongs to the user before updating
            doc = category_ref.get()
            if doc.exists and doc.to_dict().get('ownerId') == self.user_id:
                data['updatedAt'] = datetime.now()
                category_ref.update(data)
                self._invalidate_entity_cache(prefix=f"categories:{self.user_id}")
                return True
            else:
                return False

        except Exception as e:
            print(f"Error updating category {category_id}: {e}")
            return False

    def delete_category(self, category_id):
        try:
            # Ensure the user owns this category before deleting
            category_ref = self.db.collection('categories').document(category_id)

            # Optional: Check ownership
            doc = category_ref.get()
            if doc.exists and doc.to_dict().get('ownerId') == self.user_id:
                category_ref.delete()
                self._invalidate_entity_cache(prefix=f"categories:{self.user_id}")
                return True
            else:
                return False

        except Exception as e:
            print(f"Error deleting category {category_id}: {e}")
            return False

    def add_collection(self, collection_data):
        try:
            payload = {
                "ownerId": self.user_id,
                "title": (collection_data.get("title") or "").strip(),
                "subtitle": (collection_data.get("subtitle") or "").strip(),
                "productIds": [str(pid) for pid in (collection_data.get("productIds") or []) if pid],
                "createdAt": datetime.now(timezone.utc),
                "updatedAt": datetime.now(timezone.utc),
            }
            doc_ref = self.db.collection('collections').document()
            doc_ref.set(payload)
            return doc_ref.id
        except Exception as e:
            print(f"Error adding collection: {e}")
            return None

    def get_collections(self):
        try:
            collections_ref = self.db.collection('collections').where('ownerId', '==', self.user_id).order_by('title')
            docs = collections_ref.stream()
            collections = []
            for doc in docs:
                collection = doc.to_dict()
                collection['id'] = doc.id
                collections.append(collection)
            return collections
        except Exception as e:
            print(f"Error getting collections: {e}")
            return []

    def update_collection(self, collection_id, data):
        try:
            collection_ref = self.db.collection('collections').document(collection_id)
            doc = collection_ref.get()
            if doc.exists and doc.to_dict().get('ownerId') == self.user_id:
                payload = {
                    "title": (data.get("title") or "").strip(),
                    "subtitle": (data.get("subtitle") or "").strip(),
                    "productIds": [str(pid) for pid in (data.get("productIds") or []) if pid],
                    "updatedAt": datetime.now(timezone.utc),
                }
                collection_ref.update(payload)
                return True
            return False
        except Exception as e:
            print(f"Error updating collection {collection_id}: {e}")
            return False

    def delete_collection(self, collection_id):
        try:
            collection_ref = self.db.collection('collections').document(collection_id)
            doc = collection_ref.get()
            if doc.exists and doc.to_dict().get('ownerId') == self.user_id:
                collection_ref.delete()
                return True
            return False
        except Exception as e:
            print(f"Error deleting collection {collection_id}: {e}")
            return False

    def search_customers(self, user_id, search_term):
        '''Busca clientes por termo de pesquisa.'''
        try:
            customers_ref = self.db.collection('customers')
            query = customers_ref.where('user_id', '==', user_id)

            docs = query.stream()
            customers = []

            for doc in docs:
                customer_data = doc.to_dict()
                customer_data['id'] = doc.id

                # Filtra pelo termo de busca no nome
                if search_term.lower() in customer_data.get('name', '').lower():
                    customers.append(customer_data)

            return customers

        except Exception as e:
            print(f"Erro ao buscar clientes: {e}")
            return []

    def get_customer_by_name(self, user_id, name):
        '''Busca cliente pelo nome exato.'''
        try:
            customers_ref = self.db.collection('customers')
            query = customers_ref.where('user_id', '==', user_id)

            docs = query.stream()

            for doc in docs:
                customer_data = doc.to_dict()
                if customer_data.get('name', '').lower().strip() == name.lower().strip():
                    customer_data['id'] = doc.id
                    return customer_data

            return None

        except Exception as e:
            print(f"Erro ao buscar cliente por nome: {e}")
            return None

    def get_customers_with_total_debt(self, user_id):
        '''Busca clientes que já têm o campo totalDebt calculado.'''
        try:
            owner_id = str(user_id or "").strip()
            if not owner_id:
                return []

            cache_key = f"customers_debt:{owner_id}"
            cached_rows = self._get_entity_from_cache(cache_key)
            if cached_rows is not None:
                return cached_rows

            query = self.db.collection('customers') \
                        .where('ownerId', '==', owner_id) \
                        .where('totalDebt', '>', 0)
            docs = query.stream()

            customers = []
            for doc in docs:
                data = doc.to_dict()
                customers.append({
                    'id': doc.id,
                    'name': data.get('name', ''),
                    'phone': data.get('phone', ''),
                    'total_debt': float(data.get('totalDebt', 0.0))
                })
            ttl = self._cache_ttl_from_env("CUSTOMERS_DEBT_CACHE_TTL_SECONDS", 20.0)
            self._set_entity_cache(cache_key, customers, ttl)
            return customers
        except Exception as e:
            print(f"Erro ao buscar clientes com totalDebt: {e}")
            return []

    def get_customer_by_id(self, customer_id: str):
        """Retorna os dados completos de um cliente pelo ID."""
        try:
            if not customer_id:
                return None
            doc = self.db.collection('customers').document(customer_id).get()
            if doc.exists:
                data = doc.to_dict() or {}
                data['id'] = doc.id
                return data
            return None
        except Exception as e:
            print(f"Erro ao buscar cliente {customer_id}: {e}")
            return None

    def create_debts_bulk(self, user_id, debts_list):
        '''Cria múltiplas dívidas em lote.'''
        try:
            batch = self.db.batch()
            created_count = 0

            for debt_data in debts_list:
                debt_data['user_id'] = user_id
                debt_data['created_at'] = firestore.SERVER_TIMESTAMP

                debt_ref = self.db.collection('debts').document()
                batch.set(debt_ref, debt_data)
                created_count += 1

            batch.commit()

            return {
                'success': True,
                'created_count': created_count,
                'total': len(debts_list)
            }

        except Exception as e:
            print(f"Erro ao criar dívidas em lote: {e}")
            return {'success': False, 'error': str(e)}

    def update_customer(self, customer_id, customer_data):
        """Atualiza um documento de cliente existente no Firestore."""
        try:
            doc_ref = self.db.collection('customers').document(customer_id)
            # Garante que o ownerId não seja sobrescrito e adiciona data de atualização
            customer_data.pop('ownerId', None) # Remove para segurança
            customer_data['updatedAt'] = datetime.now(timezone.utc)
            doc_ref.update(customer_data)
            self._invalidate_entity_cache(prefix=f"customers:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"customers_debt:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao atualizar cliente {customer_id}: {e}")
            return False

    def delete_customer(self, customer_id):
        """Exclui um documento de cliente do Firestore."""
        try:
            self.db.collection('customers').document(customer_id).delete()
            self._invalidate_entity_cache(prefix=f"customers:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"customers_debt:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"dashboard:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao excluir cliente {customer_id}: {e}")
            return False

    def get_modifiers(self):
        try:
            query = self.db.collection('modifiers').where('ownerId', '==', self.user_id)
            docs = query.get()
            modifiers = []
            for doc in docs:
                modifier = doc.to_dict()
                modifier['id'] = doc.id
                modifiers.append(modifier)
            return modifiers
        except Exception as e:
            print(f"Erro ao buscar modificadores: {e}")
            return []

    def add_modifier(self, data):
        try:
            doc_ref = self.db.collection('modifiers').document()
            data['ownerId'] = self.user_id
            doc_ref.set(data)
            return doc_ref.id
        except Exception as e:
            print(f"Erro ao adicionar modificador: {e}")
            return None

    def update_modifier(self, modifier_id, data):
        try:
            doc_ref = self.db.collection('modifiers').document(modifier_id)
            doc_ref.update(data)
            return True
        except Exception as e:
            print(f"Erro ao atualizar modificador {modifier_id}: {e}")
            return False

    def delete_modifier(self, modifier_id):
        try:
            self.db.collection('modifiers').document(modifier_id).delete()
            return True
        except Exception as e:
            print(f"Erro ao excluir modificador {modifier_id}: {e}")
            return False

    def get_catalog_settings(self, force_refresh: bool = False):
        """Busca as configurações do catálogo pelo campo 'ownerId'."""
        try:
            owner_id = str(self.user_id or "").strip()
            if not owner_id:
                return None

            cache_key = f"catalog_settings:{owner_id}"
            if not force_refresh:
                cached_settings = self._get_entity_from_cache(cache_key)
                if cached_settings is not None:
                    return cached_settings or None

            # Query para encontrar o documento pelo campo 'ownerId'
            query = self.db.collection('catalog_settings').where('ownerId', '==', owner_id).limit(1).stream()

            # Itera sobre o resultado (deve haver apenas um)
            for doc in query:
                data = doc.to_dict() or {}
                ttl = self._cache_ttl_from_env("CATALOG_SETTINGS_CACHE_TTL_SECONDS", 60.0)
                self._set_entity_cache(cache_key, data, ttl)
                return data

            # Se o loop terminar sem encontrar, retorna None
            ttl = self._cache_ttl_from_env("CATALOG_SETTINGS_CACHE_TTL_SECONDS", 60.0)
            self._set_entity_cache(cache_key, {}, ttl)
            return None
        except Exception as e:
            print(f"Erro ao buscar configurações do catálogo: {e}")
            return None

    def save_or_update_catalog_settings(self, settings_data):
        """
        Verifica se as configurações existem. Se sim, atualiza.
        Se não, cria um novo documento com ID automático e o campo 'ownerId'.
        """
        try:
            settings_data['updatedAt'] = datetime.now(timezone.utc)

            # Procura por um documento de configuração existente para este usuário
            query = self.db.collection('catalog_settings').where('ownerId', '==', self.user_id).limit(1).stream()
            existing_docs = list(query)

            if existing_docs:
                # Se um documento já existe, atualiza ele
                doc_ref = existing_docs[0].reference
                doc_ref.update(settings_data)
            else:
                # Se não existe, cria um novo com um ID gerado automaticamente
                doc_ref = self.db.collection('catalog_settings').document()
                settings_data['ownerId'] = self.user_id # Adiciona o ownerId ao campo
                doc_ref.set(settings_data)
            self._invalidate_entity_cache(prefix=f"catalog_settings:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao salvar configurações do catálogo: {e}")
            return

    def get_dashboard_summary(self, force_refresh: bool = False):
        """Retorna os indicadores operacionais em uma carga agregada e cacheada."""
        try:
            owner_id = str(self.user_id or "").strip()
            if not owner_id:
                return {}

            cache_key = f"dashboard:{owner_id}"
            if not force_refresh:
                cached_summary = self._get_entity_from_cache(cache_key)
                if cached_summary is not None:
                    return cached_summary

            br_timezone = timezone(timedelta(hours=-3))
            now_br = datetime.now(timezone.utc).astimezone(br_timezone)
            start_today = datetime.combine(now_br.date(), time.min, tzinfo=br_timezone)
            start_yesterday = start_today - timedelta(days=1)
            start_period = start_today - timedelta(days=6)

            labels = []
            weekly_totals: Dict[str, float] = {}
            weekly_counts: Dict[str, int] = {}
            for days_ago in range(6, -1, -1):
                day = now_br - timedelta(days=days_ago)
                key = day.strftime("%Y-%m-%d")
                labels.append(day.strftime("%d/%m"))
                weekly_totals[key] = 0.0
                weekly_counts[key] = 0

            payment_totals: Dict[str, float] = {}
            product_totals: Dict[str, Dict[str, Any]] = {}
            sales_today_total = 0.0
            sales_yesterday_total = 0.0
            sales_today_count = 0
            cancelled_today = 0

            sales_stream = (
                self.db.collection("sales")
                .where("userId", "==", owner_id)
                .where("date", ">=", start_period)
                .stream()
            )
            for sale_doc in sales_stream:
                sale = sale_doc.to_dict() or {}
                sale_date = sale.get("date")
                if not isinstance(sale_date, datetime):
                    continue
                sale_date_br = sale_date.astimezone(br_timezone)
                status = str(sale.get("status") or "").strip().lower()
                total = self._safe_float(sale.get("total"), 0.0)

                if status == "cancelled":
                    if sale_date_br >= start_today:
                        cancelled_today += 1
                    continue

                day_key = sale_date_br.strftime("%Y-%m-%d")
                if day_key in weekly_totals:
                    weekly_totals[day_key] += total
                    weekly_counts[day_key] += 1

                if sale_date_br >= start_today:
                    sales_today_total += total
                    sales_today_count += 1
                elif sale_date_br >= start_yesterday:
                    sales_yesterday_total += total

                for payment in sale.get("paymentMethods") or []:
                    if not isinstance(payment, dict):
                        continue
                    method = str(payment.get("method") or "Outro").strip() or "Outro"
                    amount = self._safe_float(payment.get("amount"), 0.0)
                    payment_totals[method] = payment_totals.get(method, 0.0) + amount
                if not sale.get("paymentMethods") and sale.get("paymentMethod"):
                    method = str(sale.get("paymentMethod") or "Outro").strip() or "Outro"
                    payment_totals[method] = payment_totals.get(method, 0.0) + total

                for item in sale.get("items") or []:
                    if not isinstance(item, dict):
                        continue
                    product_id = str(item.get("id") or item.get("productId") or item.get("name") or "").strip()
                    if not product_id:
                        continue
                    quantity = self._safe_float(item.get("quantity", item.get("qty")), 0.0)
                    price = self._safe_float(item.get("price", item.get("unitPrice")), 0.0)
                    entry = product_totals.setdefault(product_id, {
                        "id": product_id,
                        "name": item.get("name") or item.get("productName") or "Produto",
                        "quantity": 0.0,
                        "revenue": 0.0,
                    })
                    entry["quantity"] += quantity
                    entry["revenue"] += quantity * price

            orders_today_count = 0
            orders_yesterday_count = 0
            order_statuses: Dict[str, int] = {}
            orders_stream = (
                self.db.collection("orders")
                .where("ownerId", "==", owner_id)
                .where("createdAt", ">=", start_yesterday)
                .stream()
            )
            for order_doc in orders_stream:
                order = order_doc.to_dict() or {}
                created_at = order.get("createdAt")
                if not isinstance(created_at, datetime):
                    continue
                created_at_br = created_at.astimezone(br_timezone)
                if created_at_br >= start_today:
                    orders_today_count += 1
                    status = str(order.get("status") or "pending").strip().lower()
                    order_statuses[status] = order_statuses.get(status, 0) + 1
                elif created_at_br >= start_yesterday:
                    orders_yesterday_count += 1

            recent_orders = []
            recent_orders_stream = (
                self.db.collection("orders")
                .where("ownerId", "==", owner_id)
                .order_by("createdAt", direction=firestore.Query.DESCENDING)
                .limit(6)
                .stream()
            )
            for order_doc in recent_orders_stream:
                order = order_doc.to_dict() or {}
                order["id"] = order_doc.id
                recent_orders.append(order)

            customers = self.get_customers()
            products = self.get_products()
            open_cash = self.get_open_cash()

            active_products = 0
            low_stock_products = []
            out_of_stock_products = []
            for product in products:
                if product.get("available", product.get("active", True)):
                    active_products += 1
                stock_value = product.get("stock", 0)
                if isinstance(product.get("stocks"), dict):
                    stock_value = sum(self._safe_float(value, 0.0) for value in product["stocks"].values())
                stock = self._safe_float(stock_value, 0.0)
                minimum = self._safe_float(
                    product.get("minStock", product.get("minimumStock", product.get("stockMinimum", 5))),
                    5.0,
                )
                stock_entry = {
                    "id": product.get("id"),
                    "name": product.get("name") or "Produto",
                    "stock": stock,
                    "minimum": minimum,
                }
                if stock <= 0:
                    out_of_stock_products.append(stock_entry)
                elif stock <= minimum:
                    low_stock_products.append(stock_entry)

            top_products = sorted(
                product_totals.values(),
                key=lambda item: (item.get("revenue", 0), item.get("quantity", 0)),
                reverse=True,
            )[:6]
            payment_breakdown = [
                {"method": method, "total": total}
                for method, total in sorted(payment_totals.items(), key=lambda item: item[1], reverse=True)
            ]

            yesterday_change = 0.0
            if sales_yesterday_total > 0:
                yesterday_change = ((sales_today_total - sales_yesterday_total) / sales_yesterday_total) * 100
            elif sales_today_total > 0:
                yesterday_change = 100.0

            order_change = 0.0
            if orders_yesterday_count > 0:
                order_change = ((orders_today_count - orders_yesterday_count) / orders_yesterday_count) * 100
            elif orders_today_count > 0:
                order_change = 100.0

            weekly_values = list(weekly_totals.values())
            weekly_total = sum(weekly_values)
            cash_payload = None
            if open_cash:
                cash_payload = {
                    "id": open_cash.get("id"),
                    "status": open_cash.get("status", "open"),
                    "openDate": open_cash.get("openDate"),
                    "initialAmount": self._safe_float(open_cash.get("initialAmount"), 0.0),
                    "currentAmount": self._safe_float(
                        open_cash.get("currentAmount", open_cash.get("balance", open_cash.get("initialAmount"))),
                        0.0,
                    ),
                }

            summary = {
                "generatedAt": datetime.now(timezone.utc),
                "salesToday": sales_today_total,
                "salesTodayCount": sales_today_count,
                "salesYesterday": sales_yesterday_total,
                "salesChange": round(yesterday_change, 1),
                "ticketAverage": sales_today_total / sales_today_count if sales_today_count else 0.0,
                "cancelledToday": cancelled_today,
                "ordersToday": orders_today_count,
                "ordersYesterday": orders_yesterday_count,
                "ordersChange": round(order_change, 1),
                "orderStatuses": order_statuses,
                "customersTotal": len(customers),
                "productsTotal": len(products),
                "activeProducts": active_products,
                "lowStockCount": len(low_stock_products),
                "outOfStockCount": len(out_of_stock_products),
                "lowStockProducts": (out_of_stock_products + low_stock_products)[:6],
                "recentOrders": recent_orders,
                "weeklySales": {
                    "labels": labels,
                    "data": weekly_values,
                    "counts": list(weekly_counts.values()),
                    "total": weekly_total,
                    "dailyAverage": weekly_total / 7,
                    "bestDay": labels[weekly_values.index(max(weekly_values))] if weekly_values and max(weekly_values) > 0 else None,
                },
                "paymentBreakdown": payment_breakdown,
                "topProducts": top_products,
                "openCash": cash_payload,
            }
            serialized_summary = self._serialize_dates(summary)
            ttl = self._cache_ttl_from_env("DASHBOARD_CACHE_TTL_SECONDS", 20.0)
            self._set_entity_cache(cache_key, serialized_summary, ttl)
            return serialized_summary
        except Exception as e:
            logging.error(f"Erro ao gerar resumo do dashboard: {e}")
            return {}

    def get_top_products_analytics(self, sort_by='revenue', date_range='all_time'):
        """
        Calcula os produtos mais vendidos com filtros de data e ordenação,
        respeitando o fuso horário local (Brasil).
        """
        print(f"\n--- [BACKEND] Iniciando get_top_products_analytics (Período: {date_range}, Ordenação: {sort_by}) ---")

        try:
            query = self.db.collection('sales').where('userId', '==', self.user_id)

            # Lógica para determinar o período do filtro de data com base no fuso do Brasil
            br_timezone = timezone(timedelta(hours=-3))
            now_br = datetime.now(timezone.utc).astimezone(br_timezone)

            if date_range == 'today':
                start_of_day = datetime.combine(now_br.date(), time.min, tzinfo=br_timezone)
                query = query.where('date', '>=', start_of_day)

            elif date_range == 'last_7_days':
                seven_days_ago = now_br - timedelta(days=7)
                start_of_period = datetime.combine(seven_days_ago.date(), time.min, tzinfo=br_timezone)
                query = query.where('date', '>=', start_of_period)

            elif date_range == 'this_month':
                first_day_of_month = now_br.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                query = query.where('date', '>=', first_day_of_month)

            product_sales = {}
            sales_stream = query.stream()

            for sale in sales_stream:
                sale_data = sale.to_dict()
                if sale_data.get('status') == 'cancelled':
                    continue

                items = sale_data.get('items', [])
                for item in items:
                    try:
                        product_id = item.get('id')
                        if not product_id: continue
                        quantity = float(item.get('quantity', 0))
                        price = float(item.get('price', 0))
                        if product_id not in product_sales:
                            product_sales[product_id] = {'productName': item.get('name', 'Produto Inválido'), 'totalQuantitySold': 0, 'totalRevenue': 0}
                        product_sales[product_id]['totalQuantitySold'] += quantity
                        product_sales[product_id]['totalRevenue'] += quantity * price
                    except (ValueError, TypeError):
                        continue

            top_products_list = list(product_sales.values())

            key_to_sort = 'totalQuantitySold' if sort_by == 'quantity' else 'totalRevenue'
            sorted_list = sorted(top_products_list, key=lambda p: p[key_to_sort], reverse=True)

            print(f"--- [BACKEND] Análise concluída. Enviando {len(sorted_list)} produtos.")
            return sorted_list

        except Exception as e:
            logging.error(f"Erro ao calcular produtos mais vendidos: {e}")
            return []

    def get_settings_by_urlname(self, urlname):
        """Busca as configurações do catálogo pelo nome da URL (subdomínio)."""
        try:
            query = self.db.collection('catalog_settings').where('urlname', '==', urlname).limit(1).stream()
            for doc in query:
                return doc.to_dict()
            return None
        except Exception as e:
            print(f"Erro ao buscar configurações por urlname: {e}")
            return None

    # ------- Payment Methods (User settings) -------
    def get_payment_methods_enabled(self) -> list:
        """Return the list of enabled payment methods for this user.
        Stored in users/{userId}.payment_methods_enabled (array of strings).
        Defaults to ["DINHEIRO","PIX","DEBITO","CREDITO","FIADO"].
        """
        try:
            if not self.user_id:
                return ["DINHEIRO", "PIX", "DEBITO", "CREDITO", "FIADO"]
            data = self.get_user_doc(self.user_id) or {}
            if not data:
                return ["DINHEIRO", "PIX", "DEBITO", "CREDITO", "FIADO"]
            methods = data.get('payment_methods_enabled') or []
            if isinstance(methods, list):
                # Ensure items are strings
                return [str(m).upper() for m in methods if isinstance(m, (str, int, float))]
            return ["DINHEIRO", "PIX", "DEBITO", "CREDITO", "FIADO"]
        except Exception as e:
            print(f"Erro ao buscar formas de pagamento habilitadas: {e}")
            return ["DINHEIRO", "PIX", "DEBITO", "CREDITO", "FIADO"]

    def save_payment_methods_enabled(self, methods: list) -> bool:
        """Save enabled payment methods list into users/{userId}.payment_methods_enabled.
        Creates or merges the user doc if missing.
        """
        try:
            if not self.user_id:
                return False
            safe_list = []
            for m in (methods or []):
                try:
                    safe_list.append(str(m).upper())
                except Exception:
                    continue
            doc_ref = self.db.collection('users').document(self.user_id)
            doc_ref.set({'payment_methods_enabled': safe_list}, merge=True)
            self._invalidate_entity_cache(prefix=f"user_doc:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao salvar formas de pagamento habilitadas: {e}")
            return False

    # ------- Mercado Pago user data -------
    def get_user_mp_data(self, force_refresh: bool = False) -> dict:
        """Return Mercado Pago OAuth data stored under users/{userId}.mercado_pago"""
        try:
            if not self.user_id:
                return {}
            data = self.get_user_doc(self.user_id, force_refresh=force_refresh) or {}
            mp = data.get('mercado_pago') or {}
            if isinstance(mp, dict):
                return mp
            return {}
        except Exception as e:
            print(f"Erro ao buscar dados do Mercado Pago: {e}")
            return {}

    def save_user_mp_data(self, updates: dict) -> bool:
        """Merge refreshed Mercado Pago OAuth data into the connected account."""
        try:
            if not self.user_id or not isinstance(updates, dict):
                return False
            # OAuth refresh rotates the refresh_token. Do not merge against a
            # cached copy because that could restore a token already consumed.
            current = self.get_user_mp_data(force_refresh=True) or {}
            merged = dict(current)
            merged.update({key: value for key, value in updates.items() if value is not None})
            self.db.collection('users').document(self.user_id).set(
                {'mercado_pago': merged},
                merge=True,
            )
            self._invalidate_entity_cache(prefix=f"user_doc:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao atualizar dados do Mercado Pago: {e}")
            return False

    def get_mp_pix_enabled(self) -> bool:
        """Return if Mercado Pago Pix is enabled for this user (users/{userId}.mp_pix_enabled)."""
        try:
            if not self.user_id:
                return False
            data = self.get_user_doc(self.user_id) or {}
            val = data.get('mp_pix_enabled')
            return bool(val)
        except Exception as e:
            print(f"Erro ao buscar mp_pix_enabled: {e}")
            return False

    def save_mp_pix_enabled(self, enabled: bool) -> bool:
        try:
            if not self.user_id:
                return False
            self.db.collection('users').document(self.user_id).set({'mp_pix_enabled': bool(enabled)}, merge=True)
            self._invalidate_entity_cache(prefix=f"user_doc:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao salvar mp_pix_enabled: {e}")
            return False

    # ------- Mercado Pago Payments collection -------
    def init_mp_payment(self, mp_payment_id: str, payload: dict) -> bool:
        try:
            doc_id = str(mp_payment_id)
            data = dict(payload or {})
            if self.user_id:
                data['userId'] = self.user_id
            data.setdefault('status', 'pending')
            data.setdefault('createdAt', datetime.now(timezone.utc))
            data['updatedAt'] = datetime.now(timezone.utc)
            self.db.collection('mp_payments').document(doc_id).set(data)
            return True
        except Exception as e:
            print(f"Erro ao criar doc mp_payment: {e}")
            return False

    def update_mp_payment(self, mp_payment_id: str, updates: dict) -> bool:
        try:
            doc_id = str(mp_payment_id)
            updates = dict(updates or {})
            updates['updatedAt'] = datetime.now(timezone.utc)
            self.db.collection('mp_payments').document(doc_id).set(updates, merge=True)
            return True
        except Exception as e:
            print(f"Erro ao atualizar mp_payment: {e}")
            return False

    def get_mp_payment(self, mp_payment_id: str):
        try:
            doc = self.db.collection('mp_payments').document(str(mp_payment_id)).get()
            if doc.exists:
                data = doc.to_dict() or {}
                data['id'] = doc.id
                return data
            return None
        except Exception as e:
            print(f"Erro ao buscar mp_payment: {e}")
            return None

    def get_public_establishment_info(self, owner_id):
        """Busca informações públicas do estabelecimento pelo ownerId."""
        try:
            owner_key = str(owner_id or "").strip()
            if not owner_key:
                return None

            cache_key = f"establishment:{owner_key}"
            cached_establishment = self._get_entity_from_cache(cache_key)
            if cached_establishment is not None:
                return cached_establishment or None

            query = self.db.collection('establishment').where('ownerId', '==', owner_key).limit(1).stream()
            for doc in query:
                establishment = doc.to_dict()
                establishment['id'] = doc.id
                ttl = self._cache_ttl_from_env("ESTABLISHMENT_CACHE_TTL_SECONDS", 120.0)
                self._set_entity_cache(cache_key, establishment, ttl)
                return establishment
            ttl = self._cache_ttl_from_env("ESTABLISHMENT_CACHE_TTL_SECONDS", 120.0)
            self._set_entity_cache(cache_key, {}, ttl)
            return None
        except Exception as e:
            print(f"Erro ao buscar info pública do estabelecimento: {e}")
            return None

    def get_public_products(self, owner_id):
        """
        Busca produtos públicos de um estabelecimento pelo ownerId e anexa os
        dados completos das perguntas associadas.
        """
        try:
            query = self.db.collection('products').where('ownerId', '==', owner_id).where('show_on_online_menu', '==', True)
            docs = query.stream()
            products = []

            for doc in docs:
                product = doc.to_dict()
                product['id'] = doc.id

                # Pega a lista de IDs das perguntas do produto
                question_ids = product.get("question_ids", [])

                # Se houver IDs, busca os dados completos das perguntas
                if question_ids:
                    # Usa o novo método para buscar todas as perguntas de uma vez
                    questions_data = self.get_questions_by_ids(question_ids)
                    # Adiciona a lista de perguntas completas a um novo campo no produto
                    product['questions'] = questions_data
                else:
                    # Se não houver perguntas, adiciona uma lista vazia
                    product['questions'] = []

                products.append(product)

            return products
        except Exception as e:
            print(f"Erro ao buscar produtos públicos: {e}")
            return []

	# >>> INÍCIO DA NOVA FUNÇÃO ADICIONADA <<<
    def create_order_with_validation(self, order_data):
        """
        Cria um pedido no Firestore após validar os preços no servidor.
        Esta é a forma segura de processar pedidos.
        """
        try:
            cart_items = order_data.get("items", [])
            if not cart_items:
                raise ValueError("O carrinho não pode estar vazio.")

            sanitized_items = []
            server_calculated_subtotal = 0.0

            # Determina o ownerId da loja de forma confiável
            owner_id = None
            try:
                # 1) Tenta pelo primeiro item do carrinho (dono do produto)
                first_item = cart_items[0] if cart_items else None
                if first_item and first_item.get("id"):
                    product_ref = self.db.collection('products').document(first_item['id'])
                    product_doc = product_ref.get()
                    if product_doc.exists:
                        owner_id = (product_doc.to_dict() or {}).get('ownerId')
                # 2) Se não achou, tenta pelo payload
                if not owner_id:
                    owner_id = order_data.get('ownerId')
                # 3) Fallback final: self.user_id (mantém compatibilidade)
                if not owner_id:
                    owner_id = self.user_id
            except Exception:
                owner_id = order_data.get('ownerId') or self.user_id

            # Para cada item no carrinho vindo do frontend...
            for item in cart_items:
                product_id = item.get("id")
                if not product_id:
                    continue # Pula itens sem ID

                # ...buscamos o produto original no banco de dados para obter o preço real.
                product_ref = self.db.collection('products').document(product_id)
                product_doc = product_ref.get()

                if not product_doc.exists:
                    # Se um produto não existe, podemos pular ou retornar um erro.
                    # Por segurança, vamos pular.
                    print(f"Alerta: Produto com ID {product_id} não encontrado no banco de dados.")
                    continue

                product_data = product_doc.to_dict()
                # Garante que todos os itens pertençam ao mesmo ownerId
                item_owner = product_data.get("ownerId")
                if item_owner and item_owner != owner_id:
                    owner_id = item_owner
                real_price = float(product_data.get("price", 0.0))
                quantity = int(item.get("quantity", 0))

                # Recalculamos o subtotal do item no servidor
                item_subtotal = real_price * quantity
                server_calculated_subtotal += item_subtotal

                # Criamos um item "limpo" com dados do servidor
                sanitized_item = {
                    "id": product_id,
                    "name": product_data.get("name", "Nome não encontrado"),
                    "quantity": quantity,
                    "price": real_price, # Usando o preço do servidor!
                    "subtotal": item_subtotal
                    # Adicionais e observações podem ser mantidos do frontend
                    # "selectedAddons": item.get("selectedAddons", []),
                    # "observations": item.get("observations", "")
                }
                sanitized_items.append(sanitized_item)

            # Monta o objeto final do pedido com os dados validados
            final_order = {
                "ownerId": owner_id, # Dono do estabelecimento (servidor garante)
                "userId": order_data.get("userId"), # Usuário que fez o pedido
                "customerName": order_data.get("customerName"),
                "phone": order_data.get("phone"),
                "payerEmail": _sanitize_order_email(order_data.get("payerEmail")),
                "payerCpf": _sanitize_order_tax_id(order_data.get("payerCpf")),
                "deliveryType": order_data.get("deliveryType"),
                "address": order_data.get("address"),
                "paymentMethod": order_data.get("paymentMethod"),
                "items": sanitized_items, # A lista de itens limpa e validada
                "subtotal": server_calculated_subtotal,
                "deliveryFee": float(order_data.get("deliveryFee", 0.0)),
                "total": server_calculated_subtotal + float(order_data.get("deliveryFee", 0.0)),
                "status": "pending",
                "createdAt": datetime.now(timezone.utc)
            }

            # Salva o pedido validado no banco de dados
            order_ref = self.db.collection('orders').document()
            order_ref.set(final_order)
            self._invalidate_entity_cache(prefix=f"dashboard:{owner_id}")

            return {"success": True, "order_id": order_ref.id, "order_total": float(final_order.get("total", 0.0))}

        except Exception as e:
            print(f"Erro CRÍTICO ao validar e criar pedido: {e}")
            return {"success": False, "error": str(e)}
# >>> FIM DA NOVA FUNÇÃO ADICIONADA <<<

# >>> INÍCIO DA NOVA FUNÇÃO PARA PEDIDOS DE VISITANTES <<<
    def create_guest_order_with_validation(self, owner_id, order_data):
        """
        Cria um pedido de um visitante (não logado) após validar os preços.
        """
        try:
            cart_items = order_data.get("items", [])
            if not cart_items:
                raise ValueError("O carrinho não pode estar vazio.")

            sanitized_items = []
            server_calculated_subtotal = 0.0

            for item in cart_items:
                product_id = item.get("id")
                if not product_id: continue

                # Busca o produto no banco de dados para obter o preço real
                product_ref = self.db.collection('products').document(product_id)
                product_doc = product_ref.get()

                if not product_doc.exists or product_doc.to_dict().get('ownerId') != owner_id:
                    print(f"Alerta: Produto {product_id} não encontrado para o dono {owner_id}.")
                    continue

                product_data = product_doc.to_dict()
                real_price = float(product_data.get("price", 0.0))
                quantity = int(item.get("quantity", 0))

                item_subtotal = real_price * quantity
                server_calculated_subtotal += item_subtotal

                sanitized_items.append({
                    "id": product_id,
                    "name": product_data.get("name"),
                    "quantity": quantity,
                    "price": real_price,
                    "subtotal": item_subtotal
                })

            final_order = {
                "ownerId": owner_id,
                "userId": "guest", # Identifica que é um pedido de visitante
                "customerName": order_data.get("customerName"),
                "phone": order_data.get("phone"),
                "payerEmail": _sanitize_order_email(order_data.get("payerEmail")),
                "payerCpf": _sanitize_order_tax_id(order_data.get("payerCpf")),
                "deliveryType": order_data.get("deliveryType"),
                "address": order_data.get("address"),
                "paymentMethod": order_data.get("paymentMethod"),
                "items": sanitized_items,
                "subtotal": server_calculated_subtotal,
                "deliveryFee": float(order_data.get("deliveryFee", 0.0)),
                "total": server_calculated_subtotal + float(order_data.get("deliveryFee", 0.0)),
                "status": "pending",
                "createdAt": datetime.now(timezone.utc)
            }

            order_ref = self.db.collection('orders').document()
            order_ref.set(final_order)
            self._invalidate_entity_cache(prefix=f"dashboard:{owner_id}")

            return {"success": True, "order_id": order_ref.id, "order_total": float(final_order.get("total", 0.0))}

        except Exception as e:
            print(f"Erro CRÍTICO ao criar pedido de visitante: {e}")
            return {"success": False, "error": str(e)}
# >>> FIM DA NOVA FUNÇÃO <<<

    def get_size_groups(self, force_refresh: bool = False):
        """Busca todos os grupos de tamanho do usuário logado."""
        try:
            owner_id = str(self.user_id or "").strip()
            if not owner_id:
                return []

            cache_key = f"size_groups:{owner_id}"
            if not force_refresh:
                cached_groups = self._get_entity_from_cache(cache_key)
                if cached_groups is not None:
                    return cached_groups

            docs = self.db.collection('size_groups').where('ownerId', '==', owner_id).stream()
            groups = []
            for doc in docs:
                group = doc.to_dict()
                group['id'] = doc.id
                groups.append(group)
            ttl = self._cache_ttl_from_env("SIZE_GROUPS_CACHE_TTL_SECONDS", 120.0)
            self._set_entity_cache(cache_key, groups, ttl)
            return groups
        except Exception as e:
            print(f"Erro ao buscar grupos de tamanho: {e}")
            return []

    def save_size_group(self, group_data):
        """Salva um novo grupo de tamanho."""
        try:
            group_data['ownerId'] = self.user_id
            doc_ref = self.db.collection('size_groups').document()
            doc_ref.set(group_data)
            self._invalidate_entity_cache(prefix=f"size_groups:{self.user_id}")
            return doc_ref.id
        except Exception as e:
            print(f"Erro ao salvar grupo de tamanho: {e}")
            return None

    def update_size_group(self, group_id, group_data):
        """Atualiza um grupo de tamanho existente."""
        try:
            self.db.collection('size_groups').document(group_id).update(group_data)
            self._invalidate_entity_cache(prefix=f"size_groups:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao atualizar grupo de tamanho: {e}")
            return False

    def delete_size_group(self, group_id):
        """Exclui um grupo de tamanho."""
        try:
            self.db.collection('size_groups').document(group_id).delete()
            self._invalidate_entity_cache(prefix=f"size_groups:{self.user_id}")
            return True
        except Exception as e:
            print(f"Erro ao excluir grupo de tamanho: {e}")
            return False

    def get_public_size_groups(self, owner_id):
        """Busca os grupos de tamanho públicos de um estabelecimento."""
        try:
            owner_key = str(owner_id or "").strip()
            if not owner_key:
                return []

            cache_key = f"size_groups:{owner_key}"
            cached_groups = self._get_entity_from_cache(cache_key)
            if cached_groups is not None:
                return cached_groups

            docs = self.db.collection('size_groups').where('ownerId', '==', owner_key).stream()
            groups = []
            for doc in docs:
                group = doc.to_dict()
                group['id'] = doc.id
                groups.append(group)
            ttl = self._cache_ttl_from_env("SIZE_GROUPS_CACHE_TTL_SECONDS", 120.0)
            self._set_entity_cache(cache_key, groups, ttl)
            return groups
        except Exception as e:
            print(f"Erro ao buscar grupos de tamanho públicos: {e}")
            return []

    def get_size_group_by_id(self, group_id):
        """Busca um único grupo de tamanho pelo seu ID de documento."""
        try:
            doc = self.db.collection('size_groups').document(group_id).get()
            if doc.exists:
                group = doc.to_dict()
                group['id'] = doc.id
                return group
            return None
        except Exception as e:
            print(f"Erro ao buscar grupo de tamanho por ID: {e}")
            return None


    def get_public_categories(self, owner_id):
        """Busca as categorias de forma pública, usando o ownerId."""
        try:
            owner_key = str(owner_id or "").strip()
            if not owner_key:
                return []

            cache_key = f"categories:{owner_key}"
            cached_categories = self._get_entity_from_cache(cache_key)
            if cached_categories is not None:
                return cached_categories

            query = self.db.collection('categories').where('ownerId', '==', owner_key).order_by('name')
            docs = query.stream()
            categories = []
            for doc in docs:
                category = doc.to_dict()
                category['id'] = doc.id
                categories.append(category)
            ttl = self._cache_ttl_from_env("CATEGORIES_CACHE_TTL_SECONDS", 90.0)
            self._set_entity_cache(cache_key, categories, ttl)
            return categories
        except Exception as e:
            print(f"Erro ao buscar categorias públicas: {e}")
            return []

    def get_public_collections(self, owner_id):
        """Busca as coleções de forma pública, usando o ownerId."""
        try:
            query = self.db.collection('collections').where('ownerId', '==', owner_id).order_by('title')
            docs = query.stream()
            collections = []
            for doc in docs:
                collection = doc.to_dict()
                collection['id'] = doc.id
                collections.append(collection)
            return collections
        except Exception as e:
            print(f"Erro ao buscar coleções públicas: {e}")
            return []
    def get_questions(self, force_refresh: bool = False) -> List[Dict]:
        try:
            owner_id = str(self.user_id or "").strip()
            if not owner_id:
                return []

            cache_key = f"questions:{owner_id}"
            if not force_refresh:
                cached_questions = self._get_entity_from_cache(cache_key)
                if cached_questions is not None:
                    return cached_questions

            query = self.db.collection('questions').where('ownerId', '==', owner_id).order_by('name')
            docs = query.get()
            questions = []
            for doc in docs:
                q = doc.to_dict() or {}
                q['id'] = doc.id
                q['required'] = bool(q.get('required', False))
                questions.append(q)
                per_id_ttl = self._cache_ttl_from_env("QUESTION_DOC_CACHE_TTL_SECONDS", 120.0)
                self._set_entity_cache(f"question_by_id:{doc.id}", q, per_id_ttl)
            ttl = self._cache_ttl_from_env("QUESTIONS_CACHE_TTL_SECONDS", 90.0)
            self._set_entity_cache(cache_key, questions, ttl)
            return questions
        except Exception as e:
            print(f"Error fetching questions: {str(e)}")  # Or use logging.error
            return []

    def get_question_by_id(self, question_id: str) -> Optional[Dict]:
        """
        Retorna um documento de pergunta por id.
        """
        try:
            question_key = str(question_id or "").strip()
            if not question_key:
                return None

            cache_key = f"question_by_id:{question_key}"
            cached_question = self._get_entity_from_cache(cache_key)
            if cached_question is not None:
                return cached_question

            doc = self.db.collection('questions').document(question_id).get()
            if not doc.exists:
                return None
            q = doc.to_dict() or {}
            q['id'] = doc.id
            q['required'] = bool(q.get('required', False))
            ttl = self._cache_ttl_from_env("QUESTION_DOC_CACHE_TTL_SECONDS", 120.0)
            self._set_entity_cache(cache_key, q, ttl)
            return q
        except Exception:
            return None

    def save_question(self, question_data: Dict) -> Optional[Dict]:
        """
        Salva uma nova pergunta associada ao ownerId (self.user_id).
        Retorna o documento salvo (dict com 'id') ou None em falha.
        """
        try:
            doc_ref = self.db.collection('questions').document()
            payload = {
                "ownerId": self.user_id,
                "name": question_data.get("name"),
                "type": question_data.get("type", "Observação"),
                "required": bool(question_data.get("required", False)),
                "options": question_data.get("options", []),  # Novo: lista de opções
                "createdAt": datetime.now(timezone.utc)
            }
            # copia outros campos se existirem
            for k, v in question_data.items():
                if k not in ("name", "type", "required", "options"):
                    payload[k] = v
            doc_ref.set(payload)
            self._invalidate_entity_cache(prefix=f"questions:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"question_by_id:{doc_ref.id}")
            # busca e retorna o documento completo com id
            saved = self.get_question_by_id(doc_ref.id)
            return saved
        except Exception:
            return None

    def update_question(self, question_id: str, updates: Dict) -> bool:
        """
        Atualiza campos da pergunta (somente owner).
        """
        try:
            doc_ref = self.db.collection('questions').document(question_id)
            doc = doc_ref.get()
            if not doc.exists:
                return False
            data = doc.to_dict() or {}
            if data.get('ownerId') != self.user_id:
                return False
            payload = {}
            if 'name' in updates:
                payload['name'] = updates['name']
            if 'type' in updates:
                payload['type'] = updates['type']
            if 'required' in updates:
                payload['required'] = bool(updates['required'])
            if 'options' in updates:  # Novo: atualiza opções
                payload['options'] = updates['options']
            # merge extras
            for k, v in updates.items():
                if k not in ('name', 'type', 'required', 'options'):
                    payload[k] = v
            payload['updatedAt'] = datetime.now(timezone.utc)
            doc_ref.update(payload)
            self._invalidate_entity_cache(prefix=f"questions:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"question_by_id:{question_id}")
            return True
        except Exception:
            return False

    def delete_question(self, question_id: str) -> bool:
        """
        Exclui uma pergunta se o owner for o usuário atual.
        """
        try:
            doc_ref = self.db.collection('questions').document(question_id)
            doc = doc_ref.get()
            if not doc.exists:
                return False
            if (doc.to_dict() or {}).get('ownerId') != self.user_id:
                return False
            doc_ref.delete()
            self._invalidate_entity_cache(prefix=f"questions:{self.user_id}")
            self._invalidate_entity_cache(prefix=f"question_by_id:{question_id}")
            return True
        except Exception:
            return False

    def get_questions_by_ids(self, question_ids):
        """Busca múltiplos documentos de perguntas usando uma lista de IDs."""
        if not question_ids:
            return []

        try:
            requested_ids = [str(qid).strip() for qid in question_ids if str(qid or "").strip()]
            if not requested_ids:
                return []

            questions_by_id: Dict[str, Dict] = {}
            missing_ids: List[str] = []
            for qid in requested_ids:
                cached_q = self._get_entity_from_cache(f"question_by_id:{qid}")
                if cached_q is not None:
                    questions_by_id[qid] = cached_q
                else:
                    missing_ids.append(qid)

            if missing_ids:
                refs = [self.db.collection('questions').document(qid) for qid in missing_ids]
                question_docs = self.db.get_all(refs)
                per_id_ttl = self._cache_ttl_from_env("QUESTION_DOC_CACHE_TTL_SECONDS", 120.0)
                for doc in question_docs:
                    if not doc.exists:
                        continue
                    question_data = doc.to_dict() or {}
                    question_data['id'] = doc.id
                    question_data['required'] = bool(question_data.get('required', False))
                    questions_by_id[doc.id] = question_data
                    self._set_entity_cache(f"question_by_id:{doc.id}", question_data, per_id_ttl)

            return [questions_by_id[qid] for qid in requested_ids if qid in questions_by_id]
        except Exception as e:
            print(f"Erro ao buscar perguntas por IDs: {e}")
            return []

    def get_sales_stats(self, date_range: str = 'all_time', start_date: str = None, end_date: str = None) -> dict:
        """
        Retorna um resumo com:
          - salesCount: quantidade de vendas no período
          - itemsSold: soma das quantidades dos itens vendidos no período

        Parâmetros:
          - date_range: 'today' | 'last_7_days' | 'this_month' | 'all_time'
          - start_date, end_date: strings 'YYYY-MM-DD' (se informadas, têm prioridade)

        Observações:
          - Considera fuso horário do Brasil (UTC-3).
          - Ignora vendas com status == 'cancelled'.
        """
        try:
            br_tz = timezone(timedelta(hours=-3))
            now_br = datetime.now(timezone.utc).astimezone(br_tz)

            # Base query: vendas do usuário
            query = self.db.collection('sales').where('userId', '==', self.user_id)

            # Filtro explícito por datas (tem prioridade se ambos presentes)
            if start_date and end_date:
                try:
                    sd = datetime.strptime(start_date, '%Y-%m-%d')
                    ed = datetime.strptime(end_date,   '%Y-%m-%d')
                except ValueError:
                    return {"error": "Datas inválidas. Use YYYY-MM-DD."}

                start_dt = datetime.combine(sd.date(), time.min, tzinfo=br_tz)
                end_dt   = datetime.combine(ed.date(), time.max, tzinfo=br_tz)

                query = (query
                         .where('date', '>=', start_dt)
                         .where('date', '<=', end_dt))
            else:
                # Filtro por intervalos pré-definidos
                if date_range == 'today':
                    start_of_day = datetime.combine(now_br.date(), time.min, tzinfo=br_tz)
                    end_of_day   = datetime.combine(now_br.date(), time.max, tzinfo=br_tz)
                    query = (query
                             .where('date', '>=', start_of_day)
                             .where('date', '<=', end_of_day))
                elif date_range == 'last_7_days':
                    seven_days_ago = now_br - timedelta(days=7)
                    start_period = datetime.combine(seven_days_ago.date(), time.min, tzinfo=br_tz)
                    query = query.where('date', '>=', start_period)
                elif date_range == 'this_month':
                    first_day = now_br.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                    query = query.where('date', '>=', first_day)
                elif date_range == 'all_time':
                    pass
                else:
                    return {"error": "Parâmetro 'date_range' inválido."}

            # Agrega resultados
            sales_count = 0
            items_sold = 0

            for snap in query.stream():
                sale = snap.to_dict() or {}
                if sale.get('status') == 'cancelled':
                    continue

                sales_count += 1

                # Soma quantidades dos itens
                for item in sale.get('items', []):
                    qty = item.get('quantity')
                    if qty is None:
                        qty = item.get('qty', 0)
                    try:
                        items_sold += int(qty)
                    except (ValueError, TypeError):
                        try:
                            items_sold += int(float(qty or 0))
                        except Exception:
                            pass

            return {
                "salesCount": sales_count,
                "itemsSold": items_sold
            }

        except Exception as e:
            print(f"Erro em get_sales_stats: {e}")
            return {"salesCount": 0, "itemsSold": 0}

    def save_device_token(self, token: str, platform: str = "ios", user_id: Optional[str] = None) -> bool:
        try:
            uid = user_id or self.user_id
            if not uid or not token:
                return False

            # users/{uid}/deviceTokens/{token}
            ref = self.db.collection("users").document(uid).collection("deviceTokens").document(token)
            ref.set({
                "token": token,
                "platform": platform or "ios",
                "updatedAt": firestore.SERVER_TIMESTAMP
            }, merge=True)

            # Opcional: também grava no documento principal do usuário
            self.db.collection("users").document(uid).set({
                "lastDeviceToken": token,
                "lastPlatform": platform or "ios",
                "updatedAt": firestore.SERVER_TIMESTAMP
            }, merge=True)

            return True

        except Exception as e:
            print(f"Erro ao salvar device token: {e}")
            return False


    def list_device_tokens(self, user_id: Optional[str] = None) -> List[str]:
        try:
            uid = user_id or self.user_id
            if not uid:
                return []

            coll = self.db.collection("users").document(uid).collection("deviceTokens")
            return [doc.id for doc in coll.stream() if doc.id]

        except Exception as e:
            print(f"Erro ao listar tokens: {e}")
            return []


    def send_order_push(self, owner_id: str, order_id: str, customer_name: Optional[str] = None) -> int:
        try:
            tokens = self.list_device_tokens(owner_id)
            if not tokens:
                return 0

            title = "Novo pedido"
            body = f"Novo pedido de {customer_name}." if customer_name else "Você recebeu um novo pedido."

            apns = messaging.APNSConfig(
                headers={
                    "apns-push-type": "alert",
                    "apns-priority": "10",
                    "apns-topic": "org.example.pdv"
                },
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(sound="default")
                )
            )

            msg = messaging.MulticastMessage(
                tokens=tokens,
                notification=messaging.Notification(title=title, body=body),
                data={"orderId": str(order_id)},
                apns=apns
            )

            res = messaging.send_multicast(msg)

            # Limpa tokens inválidos
            invalid = [
                tokens[i] for i, r in enumerate(res.responses)
                if not r.success and "registration-token-not-registered" in str(getattr(r, "exception", ""))
            ]

            if invalid:
                batch = self.db.batch()
                for t in invalid:
                    batch.delete(
                        self.db.collection("users").document(owner_id).collection("deviceTokens").document(t)
                    )
                batch.commit()

            return res.success_count

        except Exception as e:
            print(f"Erro ao enviar push de pedido: {e}")
            return 0

    def list_device_tokens(self, user_id: Optional[str] = None) -> List[str]:
        """Retorna os FCM tokens salvos em users/{uid}/deviceTokens."""
        try:
            uid = user_id or self.user_id
            if not uid:
                return []

            coll = self.db.collection("users").document(uid).collection("deviceTokens")
            return [doc.id for doc in coll.stream() if doc.id]

        except Exception as e:
            print(f"Erro ao listar tokens: {e}")
            return []

    def send_order_push(self, owner_id: str, order_id: str, customer_name: Optional[str] = None) -> int:
        tokens = self.list_device_tokens(owner_id)
        if not tokens:
            return 0

        title = "Novo pedido"
        body = f"Novo pedido de {customer_name}." if customer_name else "Você recebeu um novo pedido."

        apns = messaging.APNSConfig(
            headers={
                "apns-push-type": "alert",
                "apns-priority": "10",
                "apns-topic": "org.example.pdv"
            },
            payload=messaging.APNSPayload(
                aps=messaging.Aps(sound="default")
            )
        )

        # Até 500 tokens por chamada
        msg = messaging.MulticastMessage(
            tokens=tokens,
            notification=messaging.Notification(title=title, body=body),
            data={"orderId": str(order_id)},
            apns=apns
        )

        res = messaging.send_multicast(msg)

        # Limpa tokens inválidos
        invalid = [
            tokens[i]
            for i, r in enumerate(res.responses)
            if not r.success and "registration-token-not-registered" in str(getattr(r, "exception", ""))
        ]

        if invalid:
            batch = self.db.batch()
            for t in invalid:
                batch.delete(
                    self.db.collection("users")
                    .document(owner_id)
                    .collection("deviceTokens")
                    .document(t)
                )
            batch.commit()

        return res.success_count

    def get_user_doc(self, user_id: Optional[str] = None, force_refresh: bool = False) -> Optional[Dict]:
        """
        Lê um documento em 'users'.
        Se 'user_id' não for fornecido, usa self.user_id.
        Retorna o dicionário com 'id' ou None se não existir.
        """
        try:
            uid = user_id or self.user_id
            if not uid:
                return None

            cache_key = f"user_doc:{uid}"
            if not force_refresh:
                cached = self._get_entity_from_cache(cache_key)
                if cached is not None:
                    return cached

            doc = self.db.collection('users').document(uid).get()
            if not doc.exists:
                return None

            data = doc.to_dict() or {}
            data['id'] = doc.id
            self._set_entity_cache(
                cache_key,
                data,
                self._cache_ttl_from_env("USER_DOC_CACHE_TTL_SECONDS", 5.0),
            )
            return data

        except Exception as e:
            print(f"Erro ao buscar documento do usuário: {e}")
            return None

    def get_user_doc_by_id(self, uid: str):
        doc = self.db.collection("users").document(uid).get()
        return doc.to_dict() if doc.exists else None

    def save_user_doc(self, data: Dict, user_id: Optional[str] = None, merge: bool = True) -> bool:
        try:
            uid = user_id or self.user_id
            if not uid or not isinstance(data, dict):
                return False

            payload = dict(data)

            # Campos que NUNCA devem ser gravados pelo cliente
            RESERVED = {
                "id", "uid",
                "createdAt", "updatedAt",
                "role",
                "hasPaidPlan", "pdvActiveUntil", "pdvTrialStartAt",
                "stripe", "mercado_pago", "pagbank",
                "billing", "limits", "plan", "subscription",
            }
            for k in RESERVED:
                payload.pop(k, None)

            now = datetime.now(timezone.utc)
            doc_ref = self.db.collection('users').document(uid)
            snap = doc_ref.get()

            if not snap.exists:
                payload.setdefault('createdAt', now)

            payload['updatedAt'] = now
            doc_ref.set(payload, merge=bool(merge))
            self._invalidate_entity_cache(prefix=f"user_doc:{uid}")
            return True

        except Exception as e:
            print(f"Erro ao salvar documento do usuário: {e}")
            return False

            # ------- PagBank user data -------
    def get_user_pb_data(self) -> dict:
        """Return PagBank OAuth/Sandbox data stored under users/{userId}.pagbank"""
        try:
            if not self.user_id:
                return {}
            data = self.get_user_doc(self.user_id) or {}
            pb = data.get('pagbank') or {}
            if isinstance(pb, dict):
                return pb
            return {}
        except Exception as e:
            print(f"Erro ao buscar dados do PagBank: {e}")
            return {}
