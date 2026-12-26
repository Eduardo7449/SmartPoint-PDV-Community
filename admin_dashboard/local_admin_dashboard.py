#!/usr/bin/env python3
import argparse
import json
import mimetypes
import os
import secrets
import sys
import threading
import webbrowser
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

try:
    import firebase_admin
    from firebase_admin import credentials, firestore
except Exception as exc:
    firebase_admin = None
    credentials = None
    firestore = None
    FIREBASE_IMPORT_ERROR = exc
else:
    FIREBASE_IMPORT_ERROR = None


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_COLLECTION_LIMIT = 120
METRIC_DOC_LIMIT = 5000

# Dashboard local: coloque a credencial Admin SDK em um destes caminhos.
# O primeiro caminho e o principal usado por padrao.
LOCAL_CREDENTIAL_FILES = [
    BASE_DIR / "service-account.json",
    BASE_DIR / "firebase-adminsdk.json",
    BASE_DIR.parent / "service-account.json",
    BASE_DIR.parent / "firebase-adminsdk.json",
]

OWNER_COLLECTIONS = {
    "products": {"label": "Produtos", "owner_field": "ownerId", "order": "name"},
    "categories": {"label": "Categorias", "owner_field": "ownerId", "order": "name"},
    "modifiers": {"label": "Modificadores", "owner_field": "ownerId", "order": "name"},
    "questions": {"label": "Perguntas", "owner_field": "ownerId", "order": "name"},
    "size_groups": {"label": "Grupos de tamanho", "owner_field": "ownerId", "order": "name"},
    "vendors": {"label": "Vendedores", "owner_field": "ownerId", "order": "name"},
    "suppliers": {"label": "Fornecedores", "owner_field": "ownerId", "order": "name"},
    "customers": {"label": "Clientes", "owner_field": "ownerId", "order": "name"},
    "tables": {"label": "Mesas", "owner_field": "ownerId", "order": "name"},
    "orders": {"label": "Pedidos online", "owner_field": "ownerId", "order": "createdAt"},
    "sales": {"label": "Vendas", "owner_field": "userId", "order": "date"},
    "pre_sales": {"label": "Pre-vendas", "owner_field": "userId", "order": "createdAt"},
    "cash_control": {"label": "Caixas", "owner_field": "userId", "order": "openDate"},
    "catalog_settings": {"label": "Configuracoes do catalogo", "owner_field": "ownerId", "order": "updatedAt"},
    "debts": {"label": "Fiado / dividas", "owner_field": "ownerId", "order": "createdAt"},
}

SENSITIVE_USER_FIELDS = {
    "stripe.customer_id",
    "lastDeviceToken",
    "deviceTokens",
}


def _load_credentials():
    if firebase_admin is None:
        raise RuntimeError(
            "firebase-admin nao esta instalado. Rode: python3 -m pip install firebase-admin"
        ) from FIREBASE_IMPORT_ERROR

    if firebase_admin._apps:
        return

    for local_file in LOCAL_CREDENTIAL_FILES:
        if local_file.exists():
            firebase_admin.initialize_app(credentials.Certificate(str(local_file)))
            print(f"Firebase Admin SDK usando credencial local: {local_file}")
            return

    file_path = os.getenv("ADMIN_DASHBOARD_FIREBASE_CREDENTIALS_FILE") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    inline_json = os.getenv("FIREBASE_CREDENTIALS")

    if file_path:
        firebase_admin.initialize_app(credentials.Certificate(file_path))
        return

    if inline_json:
        firebase_admin.initialize_app(credentials.Certificate(json.loads(inline_json)))
        return

    firebase_admin.initialize_app(credentials.ApplicationDefault())


def _db():
    _load_credentials()
    return firestore.client()


def _json_safe(value):
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if hasattr(value, "to_datetime"):
        try:
            return value.to_datetime().astimezone(timezone.utc).isoformat()
        except Exception:
            return str(value)
    return value


def _parse_datetime(value):
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        timestamp = float(value)
        if timestamp > 1e12:
            timestamp = timestamp / 1000
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(raw)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except Exception:
            return None
    return None


def _to_float(value):
    try:
        if value is None:
            return 0.0
        if isinstance(value, str):
            raw = value.replace("R$", "").strip()
            if "," in raw:
                raw = raw.replace(".", "").replace(",", ".")
            value = raw
        return float(value)
    except Exception:
        return 0.0


def _doc_payload(doc):
    data = doc.to_dict() or {}
    data["id"] = doc.id
    return data


def _sanitize_user_doc(data):
    clean = {}
    for key, value in (data or {}).items():
        if key in SENSITIVE_USER_FIELDS:
            continue
        if key == "mercado_pago" and isinstance(value, dict):
            clean[key] = {
                "connected": bool(value.get("access_token") or value.get("refresh_token") or value.get("public_key") or value.get("user_id")),
                "user_id": value.get("user_id"),
                "live_mode": value.get("live_mode"),
                "mp_pix_enabled": value.get("mp_pix_enabled"),
            }
            continue
        if key == "pagbank" and isinstance(value, dict):
            clean[key] = {
                "connected": bool(value.get("access_token") or value.get("refresh_token") or value.get("account") or value.get("token_type")),
                "account": value.get("account") if isinstance(value.get("account"), (str, int, float, bool)) else None,
            }
            continue
        if key == "stripe" and isinstance(value, dict):
            clean[key] = {
                "status": value.get("status"),
                "subscription_id": value.get("subscription_id"),
                "connected": bool(value.get("subscription_id") or value.get("customer_id")),
            }
            continue
        clean[key] = value
    return clean


def _count_query(query):
    try:
        results = query.count().get()
        for result in results:
            for aggregation in result:
                return int(aggregation.value or 0)
    except Exception:
        pass

    total = 0
    for _ in query.stream():
        total += 1
    return total


def _ordered_query(query, field_name, descending=True):
    if not field_name:
        return query
    try:
        direction = firestore.Query.DESCENDING if descending else firestore.Query.ASCENDING
        return query.order_by(field_name, direction=direction)
    except Exception:
        return query


def _query_owner_docs(db, collection_name, owner_id, limit=DEFAULT_COLLECTION_LIMIT):
    cfg = OWNER_COLLECTIONS.get(collection_name)
    if not cfg:
        raise ValueError("Colecao nao permitida.")

    owner_field = cfg["owner_field"]
    base_query = db.collection(collection_name).where(owner_field, "==", owner_id)
    query = _ordered_query(base_query, cfg.get("order"), descending=True)
    try:
        query = query.limit(int(limit))
    except Exception:
        query = query.limit(DEFAULT_COLLECTION_LIMIT)

    try:
        docs = [_doc_payload(doc) for doc in query.stream()]
    except Exception:
        docs = [_doc_payload(doc) for doc in base_query.limit(int(limit)).stream()]

    if collection_name == "debts" and not docs:
        docs = _debts_by_customer_fallback(db, owner_id, limit)

    return docs


def _debts_by_customer_fallback(db, owner_id, limit):
    result = []
    customers = db.collection("customers").where("ownerId", "==", owner_id).limit(250).stream()
    for customer_doc in customers:
        if len(result) >= limit:
            break
        debts = (
            db.collection("debts")
            .where("customerId", "==", customer_doc.id)
            .limit(max(1, int(limit) - len(result)))
            .stream()
        )
        for debt_doc in debts:
            debt = _doc_payload(debt_doc)
            debt["customerId"] = debt.get("customerId") or customer_doc.id
            result.append(debt)
            if len(result) >= limit:
                break
    return result


def _collection_count(db, collection_name, owner_id):
    cfg = OWNER_COLLECTIONS.get(collection_name)
    if not cfg:
        return 0
    query = db.collection(collection_name).where(cfg["owner_field"], "==", owner_id)
    count = _count_query(query)
    if collection_name == "debts" and count == 0:
        count = len(_debts_by_customer_fallback(db, owner_id, 500))
    return count


def _global_collection_count(db, collection_name):
    try:
        return _count_query(db.collection(collection_name))
    except Exception:
        return 0


def _first_datetime(data, fields):
    for field in fields:
        parsed = _parse_datetime((data or {}).get(field))
        if parsed:
            return parsed
    return None


def _count_by(items, field_name, default="sem_status"):
    result = {}
    for item in items or []:
        raw = item.get(field_name)
        key = str(raw if raw not in (None, "") else default).strip().lower()
        result[key] = result.get(key, 0) + 1
    return result


def _sum_field(items, field_name):
    return round(sum(_to_float(item.get(field_name)) for item in items or []), 2)


def _payment_method_metrics(sales):
    methods = {}
    for sale in sales or []:
        payments = sale.get("paymentMethods") or sale.get("payments") or []
        if isinstance(payments, dict):
            payments = [payments]
        if not payments:
            method = sale.get("paymentMethod") or sale.get("payment") or "Nao informado"
            amount = _to_float(sale.get("total"))
            methods.setdefault(method, {"method": method, "count": 0, "amount": 0.0})
            methods[method]["count"] += 1
            methods[method]["amount"] += amount
            continue

        for payment in payments:
            if not isinstance(payment, dict):
                continue
            method = payment.get("method") or payment.get("paymentMethod") or "Nao informado"
            amount = _to_float(payment.get("amount") or payment.get("total") or sale.get("total"))
            methods.setdefault(method, {"method": method, "count": 0, "amount": 0.0})
            methods[method]["count"] += 1
            methods[method]["amount"] += amount

    return sorted(
        (
            {"method": key, "count": value["count"], "amount": round(value["amount"], 2)}
            for key, value in methods.items()
        ),
        key=lambda item: item["amount"],
        reverse=True,
    )


def _sales_window_metrics(sales, start, end=None):
    selected = []
    for sale in sales or []:
        sale_dt = _first_datetime(sale, ("date", "createdAt", "updatedAt"))
        if not sale_dt:
            continue
        if sale_dt >= start and (end is None or sale_dt < end):
            selected.append(sale)
    revenue = _sum_field(selected, "total")
    return {
        "count": len(selected),
        "revenue": revenue,
        "averageTicket": round(revenue / len(selected), 2) if selected else 0,
    }


def _daily_sales_series(sales, days=14):
    now = datetime.now(timezone.utc)
    start_date = (now - timedelta(days=days - 1)).date()
    buckets = {}
    for idx in range(days):
        day = start_date + timedelta(days=idx)
        buckets[day.isoformat()] = {"date": day.isoformat(), "count": 0, "revenue": 0.0}

    for sale in sales or []:
        sale_dt = _first_datetime(sale, ("date", "createdAt", "updatedAt"))
        if not sale_dt:
            continue
        key = sale_dt.astimezone(timezone.utc).date().isoformat()
        if key not in buckets:
            continue
        buckets[key]["count"] += 1
        buckets[key]["revenue"] += _to_float(sale.get("total"))

    return [
        {"date": item["date"], "count": item["count"], "revenue": round(item["revenue"], 2)}
        for item in buckets.values()
    ]


def _product_metrics(products):
    total = len(products or [])
    visible = 0
    with_image = 0
    without_category = 0
    low_stock = 0
    out_of_stock = 0
    variable = 0
    simple = 0
    total_stock = 0.0
    catalog_value = 0.0
    categories = set()

    for product in products or []:
        if product.get("show_on_online_menu") or product.get("showOnOnlineMenu"):
            visible += 1
        if product.get("image") or product.get("imageURL") or product.get("photo"):
            with_image += 1
        if not (product.get("category") or product.get("categoryName") or product.get("remoteCategoryId")):
            without_category += 1
        category = product.get("category") or product.get("categoryName")
        if category:
            categories.add(str(category))

        product_type = str(product.get("productType") or product.get("type") or "simple").lower()
        if product_type in ("variable", "variavel", "size", "sizes"):
            variable += 1
        else:
            simple += 1

        stock_value = 0.0
        if isinstance(product.get("stocks"), dict):
            stock_value = sum(_to_float(value) for value in product.get("stocks", {}).values())
        else:
            stock_value = _to_float(product.get("stock"))
        total_stock += stock_value
        price = _to_float(product.get("price") or product.get("salePrice"))
        catalog_value += max(stock_value, 0) * price
        if stock_value <= 0:
            out_of_stock += 1
        elif stock_value <= 5:
            low_stock += 1

    return {
        "totalProducts": total,
        "visibleOnline": visible,
        "withImage": with_image,
        "withoutImage": max(0, total - with_image),
        "withoutCategory": without_category,
        "distinctCategoriesInProducts": len(categories),
        "simpleProducts": simple,
        "variableProducts": variable,
        "totalStockUnits": round(total_stock, 2),
        "lowStock": low_stock,
        "outOfStock": out_of_stock,
        "estimatedStockValue": round(catalog_value, 2),
    }


def _customer_metrics(customers):
    total = len(customers or [])
    with_phone = 0
    with_email = 0
    with_debt = 0
    debt_total = 0.0
    for customer in customers or []:
        if customer.get("phone"):
            with_phone += 1
        if customer.get("email"):
            with_email += 1
        debt = _to_float(customer.get("totalDebt"))
        if debt > 0:
            with_debt += 1
            debt_total += debt
    return {
        "totalCustomers": total,
        "withPhone": with_phone,
        "withEmail": with_email,
        "withDebt": with_debt,
        "customerDebtTotal": round(debt_total, 2),
    }


def _debt_metrics(debts):
    pending = []
    paid = []
    overdue_like = 0
    now = datetime.now(timezone.utc)
    for debt in debts or []:
        status = str(debt.get("status") or "pending").lower()
        total = _to_float(debt.get("total"))
        if status == "paid" or total <= 0:
            paid.append(debt)
        else:
            pending.append(debt)
        created = _first_datetime(debt, ("createdAt", "date"))
        if status != "paid" and created and (now - created).days >= 30:
            overdue_like += 1

    return {
        "pendingDebts": len(pending),
        "paidDebts": len(paid),
        "pendingDebtAmount": round(sum(_to_float(item.get("total")) for item in pending), 2),
        "paidDebtAmount": round(sum(_to_float(item.get("total")) for item in paid), 2),
        "pendingDebtsOver30Days": overdue_like,
    }


def _order_metrics(orders):
    now = datetime.now(timezone.utc)
    today_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    last_7 = now - timedelta(days=7)
    last_30 = now - timedelta(days=30)

    today = []
    week = []
    month = []
    for order in orders or []:
        order_dt = _first_datetime(order, ("createdAt", "date", "updatedAt"))
        if not order_dt:
            continue
        if order_dt >= today_start:
            today.append(order)
        if order_dt >= last_7:
            week.append(order)
        if order_dt >= last_30:
            month.append(order)

    return {
        "ordersToday": len(today),
        "orders7Days": len(week),
        "orders30Days": len(month),
        "orders30DaysRevenue": _sum_field(month, "total"),
        "orderStatusCounts": _count_by(orders, "status"),
        "deliveryTypeCounts": _count_by(orders, "deliveryType"),
        "paymentMethodCounts": _count_by(orders, "paymentMethod"),
    }


def _table_metrics(tables):
    occupied = 0
    open_amount = 0.0
    open_items = 0
    for table in tables or []:
        status = str(table.get("status") or "").lower()
        items = table.get("items") or table.get("order") or []
        total = _to_float(table.get("total") or table.get("subtotal"))
        has_items = isinstance(items, list) and len(items) > 0
        if status in ("occupied", "ocupada", "open", "aberta") or total > 0 or has_items:
            occupied += 1
        if isinstance(items, list):
            open_items += len(items)
        open_amount += total
    return {
        "totalTables": len(tables or []),
        "occupiedTables": occupied,
        "freeTables": max(0, len(tables or []) - occupied),
        "openTableItems": open_items,
        "openTableAmount": round(open_amount, 2),
        "tableStatusCounts": _count_by(tables, "status"),
    }


def _cash_metrics(cash_records):
    open_records = [item for item in cash_records or [] if str(item.get("status") or "").lower() == "open"]
    closed_records = [item for item in cash_records or [] if str(item.get("status") or "").lower() == "closed"]
    balance = 0.0
    for cash in open_records:
        balance += _to_float(cash.get("currentBalance") or cash.get("balance") or cash.get("openingAmount"))
    return {
        "openCashRegisters": len(open_records),
        "closedCashRegisters": len(closed_records),
        "openCashBalance": round(balance, 2),
        "cashStatusCounts": _count_by(cash_records, "status"),
    }


def _catalog_metrics(settings_docs, products):
    settings = settings_docs[0] if settings_docs else {}
    urlname = settings.get("urlname") or settings.get("catalogName")
    payment_methods = settings.get("paymentMethods") or settings.get("methods") or []
    hours = settings.get("hours") if isinstance(settings.get("hours"), dict) else {}
    values = settings.get("values") if isinstance(settings.get("values"), dict) else {}
    visible = sum(1 for product in products or [] if product.get("show_on_online_menu") or product.get("showOnOnlineMenu"))
    return {
        "hasCatalogUrl": bool(urlname),
        "catalogUrlName": urlname,
        "catalogPaymentMethods": len(payment_methods) if isinstance(payment_methods, list) else 0,
        "configuredOpeningDays": len([day for day, data in hours.items() if data]),
        "visibleOnlineProducts": visible,
        "deliveryEnabled": bool(values.get("delivery")),
        "pickupEnabled": bool(values.get("pickup")),
        "minimumOrder": _to_float(values.get("minOrder")),
        "deliveryFee": _to_float(values.get("deliveryFee")),
    }


def _integration_metrics(user_doc):
    mp = user_doc.get("mercado_pago") if isinstance(user_doc.get("mercado_pago"), dict) else {}
    pb = user_doc.get("pagbank") if isinstance(user_doc.get("pagbank"), dict) else {}
    st = user_doc.get("stripe") if isinstance(user_doc.get("stripe"), dict) else {}
    return {
        "mercadoPagoConnected": bool(mp.get("connected")),
        "mercadoPagoPixEnabled": bool(mp.get("mp_pix_enabled")),
        "pagBankConnected": bool(pb.get("connected")),
        "stripeConnected": bool(st.get("connected")),
        "stripeStatus": st.get("status"),
    }


def _owner_operational_metrics(db, owner_id, user_doc):
    products = _query_owner_docs(db, "products", owner_id, limit=METRIC_DOC_LIMIT)
    customers = _query_owner_docs(db, "customers", owner_id, limit=METRIC_DOC_LIMIT)
    orders = _query_owner_docs(db, "orders", owner_id, limit=METRIC_DOC_LIMIT)
    debts = _query_owner_docs(db, "debts", owner_id, limit=METRIC_DOC_LIMIT)
    tables = _query_owner_docs(db, "tables", owner_id, limit=METRIC_DOC_LIMIT)
    cash_records = _query_owner_docs(db, "cash_control", owner_id, limit=METRIC_DOC_LIMIT)
    settings_docs = _query_owner_docs(db, "catalog_settings", owner_id, limit=5)

    return {
        "products": _product_metrics(products),
        "customers": _customer_metrics(customers),
        "orders": _order_metrics(orders),
        "debts": _debt_metrics(debts),
        "tables": _table_metrics(tables),
        "cash": _cash_metrics(cash_records),
        "catalog": _catalog_metrics(settings_docs, products),
        "integrations": _integration_metrics(user_doc),
    }


def _get_user(db, owner_id):
    snap = db.collection("users").document(owner_id).get()
    if not snap.exists:
        return {}
    return _sanitize_user_doc(snap.to_dict() or {})


def _classify_account(user_doc):
    now = datetime.now(timezone.utc)
    active_until = _parse_datetime(user_doc.get("pdvActiveUntil"))
    trial_start = _parse_datetime(user_doc.get("pdvTrialStartAt"))
    stripe_data = user_doc.get("stripe") if isinstance(user_doc.get("stripe"), dict) else {}
    stripe_status = str(stripe_data.get("status") or "").lower()
    has_paid = bool(user_doc.get("hasPaidPlan")) or stripe_status in {"active", "trialing"}

    days_left = None
    if active_until:
        seconds_left = (active_until - now).total_seconds()
        days_left = int((seconds_left + 86399) // 86400) if seconds_left > 0 else 0

    if has_paid and (not active_until or active_until >= now):
        status = "paid_active"
        label = "Assinatura ativa"
    elif active_until and active_until >= now and trial_start:
        status = "trial_active"
        label = "Teste gratis"
    elif active_until and active_until < now:
        status = "expired"
        label = "Expirado"
    else:
        status = "unknown"
        label = "Sem status"

    return {
        "status": status,
        "label": label,
        "daysLeft": days_left,
        "activeUntil": active_until,
        "trialStartAt": trial_start,
        "hasPaidPlan": has_paid,
        "stripeStatus": stripe_status or None,
    }


def _load_establishments(db):
    establishments = {}

    for collection_name in ("establishment", "establishments"):
        try:
            for doc in db.collection(collection_name).stream():
                data = _doc_payload(doc)
                owner_id = data.get("ownerId") or (doc.id if collection_name == "establishments" else None)
                if not owner_id:
                    continue
                current = establishments.get(owner_id, {})
                current.update(data)
                current["id"] = current.get("id") or doc.id
                current["ownerId"] = owner_id
                current["_sourceCollection"] = collection_name
                establishments[owner_id] = current
        except Exception:
            continue

    return list(establishments.values())


def _sales_metrics(db, owner_id, days=90):
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)
    today_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    yesterday_start = today_start - timedelta(days=1)
    seven_start = now - timedelta(days=7)
    thirty_start = now - timedelta(days=30)
    ninety_start = now - timedelta(days=90)

    query = db.collection("sales").where("userId", "==", owner_id).where("date", ">=", start)
    try:
        sales = [_doc_payload(doc) for doc in query.stream()]
    except Exception:
        sales = [
            _doc_payload(doc)
            for doc in db.collection("sales").where("userId", "==", owner_id).limit(METRIC_DOC_LIMIT).stream()
        ]

    total_period = sum(_to_float(s.get("total")) for s in sales)
    today_total = 0.0
    total_discount = 0.0
    total_surcharge = 0.0
    total_items = 0.0
    highest_sale = None
    top_products = {}
    recent_sales = []

    for sale in sales:
        sale_dt = _parse_datetime(sale.get("date"))
        if sale_dt and sale_dt >= today_start:
            today_total += _to_float(sale.get("total"))
        recent_sales.append(sale)
        total_discount += _to_float(sale.get("discount"))
        total_surcharge += _to_float(sale.get("surcharge"))
        sale_total = _to_float(sale.get("total"))
        if highest_sale is None or sale_total > _to_float(highest_sale.get("total")):
            highest_sale = sale
        for item in sale.get("items") or []:
            if not isinstance(item, dict):
                continue
            name = item.get("name") or item.get("productName") or item.get("productId") or "Item"
            qty = _to_float(item.get("quantity") or 1)
            revenue = _to_float(item.get("subtotal") or (_to_float(item.get("price")) * qty))
            total_items += qty
            entry = top_products.setdefault(name, {"name": name, "quantity": 0.0, "revenue": 0.0})
            entry["quantity"] += qty
            entry["revenue"] += revenue

    recent_sales.sort(key=lambda item: _parse_datetime(item.get("date")) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    top = sorted(top_products.values(), key=lambda item: item["revenue"], reverse=True)[:8]
    today = _sales_window_metrics(sales, today_start)
    yesterday = _sales_window_metrics(sales, yesterday_start, today_start)
    last_7 = _sales_window_metrics(sales, seven_start)
    last_30 = _sales_window_metrics(sales, thirty_start)
    last_90 = _sales_window_metrics(sales, ninety_start)

    return {
        "loadedPeriodDays": days,
        "loadedSales": len(sales),
        "todayRevenue": round(today_total, 2),
        "periodRevenue": round(total_period, 2),
        "salesCount": len(sales),
        "averageTicket": round(total_period / len(sales), 2) if sales else 0,
        "today": today,
        "yesterday": yesterday,
        "last7Days": last_7,
        "last30Days": last_30,
        "last90Days": last_90,
        "totalDiscount": round(total_discount, 2),
        "totalSurcharge": round(total_surcharge, 2),
        "itemsSold": round(total_items, 2),
        "itemsPerSale": round(total_items / len(sales), 2) if sales else 0,
        "highestSale": highest_sale,
        "paymentMethods": _payment_method_metrics(sales),
        "statusCounts": _count_by(sales, "status"),
        "dailySeries": _daily_sales_series(sales, days=14),
        "topProducts": top,
        "recentSales": recent_sales[:8],
    }


def _establishment_summary(db, establishment, include_counts=True):
    owner_id = establishment.get("ownerId")
    user_doc = _get_user(db, owner_id) if owner_id else {}
    account = _classify_account(user_doc)
    counts = {}
    if include_counts and owner_id:
        for collection_name in OWNER_COLLECTIONS:
            counts[collection_name] = _collection_count(db, collection_name, owner_id)

    trade_name = establishment.get("tradeName") or establishment.get("name") or establishment.get("corporateName")
    return {
        "id": establishment.get("id"),
        "ownerId": owner_id,
        "tradeName": trade_name or "Sem nome",
        "corporateName": establishment.get("corporateName"),
        "cnpj": establishment.get("cnpj"),
        "phone": establishment.get("phone"),
        "address": establishment.get("address"),
        "category": establishment.get("category"),
        "urlname": establishment.get("urlname"),
        "logo": establishment.get("logo"),
        "banner": establishment.get("banner") or establishment.get("bannerUrl"),
        "eventMode": bool(establishment.get("eventMode")),
        "updatedAt": establishment.get("updatedAt"),
        "sourceCollection": establishment.get("_sourceCollection"),
        "account": account,
        "counts": counts,
        "user": user_doc,
    }


def _global_recent_sales_metrics(db):
    now = datetime.now(timezone.utc)
    today_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    seven_start = now - timedelta(days=7)
    thirty_start = now - timedelta(days=30)
    try:
        docs = db.collection("sales").where("date", ">=", thirty_start).stream()
        sales = [_doc_payload(doc) for doc in docs]
    except Exception:
        sales = [_doc_payload(doc) for doc in db.collection("sales").limit(METRIC_DOC_LIMIT).stream()]

    today = _sales_window_metrics(sales, today_start)
    last_7 = _sales_window_metrics(sales, seven_start)
    last_30 = _sales_window_metrics(sales, thirty_start)
    return {
        "salesToday": today["count"],
        "revenueToday": today["revenue"],
        "sales7Days": last_7["count"],
        "revenue7Days": last_7["revenue"],
        "sales30Days": last_30["count"],
        "revenue30Days": last_30["revenue"],
        "averageTicket30Days": last_30["averageTicket"],
        "paymentMethods30Days": _payment_method_metrics(sales),
    }


def _global_recent_orders_metrics(db):
    now = datetime.now(timezone.utc)
    today_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    thirty_start = now - timedelta(days=30)
    try:
        docs = db.collection("orders").where("createdAt", ">=", thirty_start).stream()
        orders = [_doc_payload(doc) for doc in docs]
    except Exception:
        orders = [_doc_payload(doc) for doc in db.collection("orders").limit(METRIC_DOC_LIMIT).stream()]

    today = [item for item in orders if (_first_datetime(item, ("createdAt", "date", "updatedAt")) or datetime.min.replace(tzinfo=timezone.utc)) >= today_start]
    return {
        "ordersToday": len(today),
        "orders30Days": len(orders),
        "orders30DaysRevenue": _sum_field(orders, "total"),
        "orderStatusCounts30Days": _count_by(orders, "status"),
    }


def _global_debt_metrics(db):
    try:
        debts = [_doc_payload(doc) for doc in db.collection("debts").where("status", "==", "pending").limit(METRIC_DOC_LIMIT).stream()]
    except Exception:
        debts = [_doc_payload(doc) for doc in db.collection("debts").limit(METRIC_DOC_LIMIT).stream()]
        debts = [item for item in debts if str(item.get("status") or "pending").lower() != "paid" and _to_float(item.get("total")) > 0]
    return {
        "pendingDebts": len(debts),
        "pendingDebtAmount": _sum_field(debts, "total"),
    }


def _global_user_integration_metrics(db):
    result = {
        "users": 0,
        "mercadoPagoConnected": 0,
        "pagBankConnected": 0,
        "stripeConnected": 0,
        "stripeActive": 0,
    }
    try:
        docs = db.collection("users").limit(METRIC_DOC_LIMIT).stream()
        for doc in docs:
            result["users"] += 1
            data = doc.to_dict() or {}
            mp = data.get("mercado_pago") if isinstance(data.get("mercado_pago"), dict) else {}
            pb = data.get("pagbank") if isinstance(data.get("pagbank"), dict) else {}
            st = data.get("stripe") if isinstance(data.get("stripe"), dict) else {}
            if mp.get("access_token") or mp.get("refresh_token") or mp.get("public_key") or mp.get("user_id"):
                result["mercadoPagoConnected"] += 1
            if pb.get("access_token") or pb.get("refresh_token") or pb.get("account") or pb.get("token_type"):
                result["pagBankConnected"] += 1
            if st.get("subscription_id") or st.get("customer_id"):
                result["stripeConnected"] += 1
            if str(st.get("status") or "").lower() in {"active", "trialing"}:
                result["stripeActive"] += 1
    except Exception:
        pass
    return result


def _global_catalog_metrics(db, establishments):
    active_catalogs = 0
    configured_delivery = 0
    configured_pickup = 0
    settings_count = 0
    try:
        for doc in db.collection("catalog_settings").limit(METRIC_DOC_LIMIT).stream():
            settings_count += 1
            data = doc.to_dict() or {}
            if data.get("urlname"):
                active_catalogs += 1
            values = data.get("values") if isinstance(data.get("values"), dict) else {}
            if values.get("delivery"):
                configured_delivery += 1
            if values.get("pickup"):
                configured_pickup += 1
    except Exception:
        pass
    return {
        "catalogSettings": settings_count,
        "activeCatalogs": active_catalogs,
        "deliveryEnabledCatalogs": configured_delivery,
        "pickupEnabledCatalogs": configured_pickup,
        "eventModeEstablishments": sum(1 for est in establishments if bool(est.get("eventMode"))),
    }


def api_summary():
    db = _db()
    establishments = _load_establishments(db)
    summaries = [_establishment_summary(db, est, include_counts=False) for est in establishments]

    counters = {
        "totalEstablishments": len(summaries),
        "trialActive": 0,
        "trialExpired": 0,
        "paidActive": 0,
        "unknown": 0,
        "endingSoon": 0,
    }

    for item in summaries:
        status = item["account"]["status"]
        if status == "trial_active":
            counters["trialActive"] += 1
            days_left = item["account"].get("daysLeft")
            if days_left is not None and days_left <= 2:
                counters["endingSoon"] += 1
        elif status == "paid_active":
            counters["paidActive"] += 1
        elif status == "expired":
            counters["trialExpired"] += 1
        else:
            counters["unknown"] += 1

    global_counts = {
        "users": _global_collection_count(db, "users"),
        "products": _global_collection_count(db, "products"),
        "customers": _global_collection_count(db, "customers"),
        "sales": _global_collection_count(db, "sales"),
        "orders": _global_collection_count(db, "orders"),
        "tables": _global_collection_count(db, "tables"),
        "preSales": _global_collection_count(db, "pre_sales"),
        "cashRegisters": _global_collection_count(db, "cash_control"),
    }
    global_metrics = {
        "counts": global_counts,
        "sales": _global_recent_sales_metrics(db),
        "orders": _global_recent_orders_metrics(db),
        "debts": _global_debt_metrics(db),
        "integrations": _global_user_integration_metrics(db),
        "catalog": _global_catalog_metrics(db, establishments),
    }

    summaries.sort(key=lambda item: (item.get("tradeName") or "").lower())
    return {
        "summary": counters,
        "globalMetrics": global_metrics,
        "establishments": summaries[:50],
        "collections": {
            key: {"label": value["label"], "ownerField": value["owner_field"]}
            for key, value in OWNER_COLLECTIONS.items()
        },
    }


def api_establishments(query_params):
    db = _db()
    search = (query_params.get("search") or [""])[0].strip().lower()
    status_filter = (query_params.get("status") or ["all"])[0]
    include_counts = (query_params.get("counts") or ["1"])[0] != "0"

    items = []
    for est in _load_establishments(db):
        item = _establishment_summary(db, est, include_counts=include_counts)
        if status_filter != "all" and item["account"]["status"] != status_filter:
            continue
        haystack = " ".join(
            str(item.get(key) or "")
            for key in ("tradeName", "corporateName", "cnpj", "phone", "ownerId")
        ).lower()
        if search and search not in haystack:
            continue
        items.append(item)

    items.sort(key=lambda item: (item.get("tradeName") or "").lower())
    return {"establishments": items}


def api_establishment_detail(owner_id):
    db = _db()
    establishments = [est for est in _load_establishments(db) if est.get("ownerId") == owner_id]
    if not establishments:
        return {"error": "Estabelecimento nao encontrado."}, 404

    item = _establishment_summary(db, establishments[0], include_counts=True)
    item["salesMetrics"] = _sales_metrics(db, owner_id)
    item["operationalMetrics"] = _owner_operational_metrics(db, owner_id, item.get("user") or {})
    return item


def api_collection_docs(owner_id, query_params):
    db = _db()
    collection_name = (query_params.get("collection") or ["products"])[0]
    limit_raw = (query_params.get("limit") or [str(DEFAULT_COLLECTION_LIMIT)])[0]
    try:
        limit = max(1, min(500, int(limit_raw)))
    except Exception:
        limit = DEFAULT_COLLECTION_LIMIT

    docs = _query_owner_docs(db, collection_name, owner_id, limit=limit)
    return {
        "collection": collection_name,
        "label": OWNER_COLLECTIONS[collection_name]["label"],
        "count": len(docs),
        "items": docs,
    }


class AdminDashboardHandler(BaseHTTPRequestHandler):
    server_version = "SmartPointAdminDashboard/1.0"

    def _send_json(self, payload, status=200):
        body = json.dumps(_json_safe(payload), ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path):
        if not path.exists() or not path.is_file():
            self.send_error(404)
            return
        body = path.read_bytes()
        content_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self, parsed):
        params = parse_qs(parsed.query)
        token = self.headers.get("X-Local-Admin-Token") or (params.get("local_token") or [""])[0]
        return secrets.compare_digest(str(token), self.server.local_token)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path.startswith("/api/"):
            if not self._authorized(parsed):
                self._send_json({"error": "Token local invalido."}, 401)
                return
            try:
                params = parse_qs(parsed.query)
                if path == "/api/summary":
                    self._send_json(api_summary())
                    return
                if path == "/api/establishments":
                    self._send_json(api_establishments(params))
                    return
                if path.startswith("/api/establishments/") and path.endswith("/data"):
                    owner_id = path.split("/")[3]
                    self._send_json(api_collection_docs(owner_id, params))
                    return
                if path.startswith("/api/establishments/"):
                    owner_id = path.split("/")[3]
                    payload = api_establishment_detail(owner_id)
                    if isinstance(payload, tuple):
                        self._send_json(payload[0], payload[1])
                    else:
                        self._send_json(payload)
                    return
                self._send_json({"error": "Endpoint nao encontrado."}, 404)
            except Exception as exc:
                self._send_json({"error": "Falha na dashboard local.", "details": repr(exc)}, 500)
            return

        if path in ("/", "/index.html"):
            self._send_file(STATIC_DIR / "index.html")
            return

        safe_name = path.lstrip("/")
        target = (STATIC_DIR / safe_name).resolve()
        if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
            self.send_error(403)
            return
        self._send_file(target)

    def log_message(self, fmt, *args):
        print(f"[admin-dashboard] {self.address_string()} - {fmt % args}")


def main():
    parser = argparse.ArgumentParser(description="Dashboard local administrativa do SmartPoint PDV")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.getenv("ADMIN_DASHBOARD_PORT", "8765")))
    parser.add_argument("--open", action="store_true", help="Abrir no navegador automaticamente")
    args = parser.parse_args()

    try:
        _load_credentials()
    except Exception as exc:
        print("Nao foi possivel inicializar o Firebase Admin SDK.")
        print(f"Erro: {exc}")
        print("")
        print("Coloque o JSON da conta de servico em um destes caminhos:")
        for local_file in LOCAL_CREDENTIAL_FILES:
            print(f"  {local_file}")
        return 1

    local_token = secrets.token_urlsafe(24)
    server = ThreadingHTTPServer((args.host, args.port), AdminDashboardHandler)
    server.local_token = local_token

    url = f"http://{args.host}:{args.port}/?local_token={local_token}"
    print("Dashboard administrativa local iniciada.")
    print(f"URL: {url}")
    print("Acesso restrito a este token local e ao host configurado.")

    if args.open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando dashboard administrativa.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
