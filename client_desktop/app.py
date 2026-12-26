import os
import unicodedata
import hashlib
import hmac
import smtplib
import time
import random
from email.message import EmailMessage
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, List, Optional
from flask import Flask, request, jsonify, g, send_from_directory, Response, redirect
from flask_cors import CORS
from functools import wraps
from firebase_admin import auth, storage, messaging
try:
    from dotenv import load_dotenv
except Exception:
    def load_dotenv(*args, **kwargs):
        return False
import uuid
from datetime import datetime, timezone, timedelta
import json
import requests
from requests.auth import HTTPBasicAuth
import re
try:
    import stripe
except Exception:
    stripe = None
load_dotenv()
# Importa após carregar variáveis de ambiente para garantir
# que o firestore_service consiga ler as credenciais
from firestore_service import (
    FirestoreService,
    ensure_firebase,
    firestore_read_monitor_set_request_context,
    firestore_read_monitor_clear_request_context,
    firestore_read_monitor_get_total,
    firestore_read_monitor_pop_request_total,
)


class FocusNFeError(Exception):
    """Erro genérico para integrações com a Focus NFe."""


def _only_digits(value: Optional[str]) -> str:
    return re.sub(r"\D", "", value or "")


def _clean_payment_text(value: Any, max_length: int) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())[:max_length]


def _mp_receiver_address(body: Dict[str, Any], order: Dict[str, Any]) -> Dict[str, Any]:
    raw = body.get('receiver_address') if isinstance(body, dict) else None
    raw = raw if isinstance(raw, dict) else {}
    limits = {
        'zip_code': 8,
        'street_name': 200,
        'street_number': 20,
        'floor': 20,
        'apartment': 20,
        'city_name': 100,
        'state_name': 100,
    }
    result = {
        key: _clean_payment_text(raw.get(key), limit)
        for key, limit in limits.items()
        if raw.get(key)
    }
    zip_code = _only_digits(result.get('zip_code'))
    if len(zip_code) == 8:
        result['zip_code'] = zip_code
    else:
        result.pop('zip_code', None)
    street_number = _only_digits(result.get('street_number'))
    if street_number and int(street_number) > 0:
        result['street_number'] = int(street_number)
    else:
        result.pop('street_number', None)
    if not result.get('street_name'):
        address = _clean_payment_text(order.get('address'), 200)
        if address and address.lower() != 'retirada':
            result['street_name'] = address
            match = re.search(r"(\d{5}-?\d{3})", address)
            if match:
                result['zip_code'] = _only_digits(match.group(1))
    return result


def _strip_accents(value: str) -> str:
    nfkd = unicodedata.normalize("NFD", value or "")
    return "".join(ch for ch in nfkd if unicodedata.category(ch) != "Mn")


def _decimal(value: Any, places: str) -> Decimal:
    quant = Decimal(places)
    try:
        raw = str(value)
        if raw.strip() == "":
            raw = "0"
        dec_value = Decimal(raw)
    except Exception:
        dec_value = Decimal("0")
    return dec_value.quantize(quant, rounding=ROUND_HALF_UP)


@dataclass
class FocusNFeConfig:
    api_token: str
    base_url: str
    environment: str
    nature_operation: str
    presenca_comprador: int
    consumidor_final: int
    modalidade_frete: int
    finalidade_emissao: int
    tipo_documento: int
    local_destino: int
    timezone_offset: int
    tax_regime: int
    emitter_cnpj: str
    emitter_ie: str
    emitter_im: Optional[str]
    emitter_razao: str
    emitter_fantasia: str
    emitter_cnae: Optional[str]
    emitter_email: Optional[str]
    emitter_address: Dict[str, str]
    csc_id: str
    csc: str
    default_ncm: str
    default_cfop: str
    default_unit: str
    default_icms_origin: int
    default_icms_cst: str
    default_pis_cst: str
    default_cofins_cst: str
    default_icms_aliquota: Decimal
    informacoes_adicionais: Optional[str]
    card_integration_type: int
    print_type: int
    reference_prefix: str

    @classmethod
    def from_env(cls, establishment: Optional[Dict[str, Any]] = None) -> "FocusNFeConfig":
        establishment = establishment or {}
        env = os.getenv

        def _est_value(key: str) -> str:
            value = establishment.get(key, "")
            if isinstance(value, str):
                return value.strip()
            if value is None:
                return ""
            return str(value).strip()

        token = env("FOCUS_NFE_API_KEY") or env("FOCUS_NFE_API_TOKEN")
        if not token:
            raise FocusNFeError("Configure FOCUS_NFE_API_KEY para emitir NFC-e.")

        environment = (env("FOCUS_NFE_ENV") or "homologacao").lower()
        if environment.startswith("homolog"):
            base_url = (env("FOCUS_NFE_BASE_URL") or "https://homologacao.focusnfe.com.br").rstrip("/")
        else:
            base_url = (env("FOCUS_NFE_BASE_URL") or "https://api.focusnfe.com.br").rstrip("/")

        def _get_value(env_key: str, est_keys: List[str], *, required: bool = False, label: str = "") -> str:
            value = (env(env_key) or "").strip()
            if not value:
                for key in est_keys:
                    value = _est_value(key)
                    if value:
                        break
            if required and not value:
                raise FocusNFeError(f"Configure '{label or env_key}' nas informações do estabelecimento.")
            return value

        emitter_cnpj = _get_value("FOCUS_NFE_EMITENTE_CNPJ", ["cnpj"], required=True, label="CNPJ")
        emitter_razao = _get_value("FOCUS_NFE_EMITENTE_RAZAO_SOCIAL", ["corporateName"], required=True, label="Razão social")
        emitter_fantasia = _get_value("FOCUS_NFE_EMITENTE_FANTASIA", ["tradeName"], required=True, label="Nome fantasia")

        ie_isento_env = (env("FOCUS_NFE_EMITENTE_ISENTO") or "").strip().lower()
        ie_isento_est = str(establishment.get("stateRegistrationIsento") or "").strip().lower()
        is_isento = ie_isento_env in ("1", "true", "yes", "sim") or ie_isento_est in ("1", "true", "yes", "sim")
        emitter_ie = _get_value("FOCUS_NFE_EMITENTE_IE", ["stateRegistration"], required=not is_isento, label="Inscrição Estadual")

        rua = _get_value("FOCUS_NFE_EMITENTE_LOGRADOURO", ["addressStreet"], required=True, label="Logradouro")
        numero = _get_value("FOCUS_NFE_EMITENTE_NUMERO", ["addressNumber"], required=True, label="Número")
        bairro = _get_value("FOCUS_NFE_EMITENTE_BAIRRO", ["addressNeighborhood"], required=True, label="Bairro")
        cidade = _get_value("FOCUS_NFE_EMITENTE_MUNICIPIO", ["addressCity"], required=True, label="Município")
        codigo_municipio = _get_value("FOCUS_NFE_EMITENTE_CODIGO_MUNICIPIO", ["addressCityCode"], required=True, label="Código IBGE do município")
        uf = _get_value("FOCUS_NFE_EMITENTE_UF", ["addressState"], required=True, label="UF")
        cep = _get_value("FOCUS_NFE_EMITENTE_CEP", ["addressZip"], required=True, label="CEP")

        emitter_address = {
            "logradouro": rua,
            "numero": numero,
            "complemento": _get_value("FOCUS_NFE_EMITENTE_COMPLEMENTO", ["addressComplement"]),
            "bairro": bairro,
            "codigo_municipio": codigo_municipio,
            "descricao_municipio": cidade,
            "uf": uf,
            "cep": _only_digits(cep),
            "codigo_pais": _get_value("FOCUS_NFE_EMITENTE_CODIGO_PAIS", ["addressCountryCode"]) or "1058",
            "descricao_pais": _get_value("FOCUS_NFE_EMITENTE_PAIS", ["addressCountry"]) or "Brasil",
            "telefone": _only_digits(env("FOCUS_NFE_EMITENTE_TELEFONE") or _est_value("phone")),
        }

        csc_id = (env("FOCUS_NFE_CSC_ID") or _est_value("nfceCscId")).strip()
        csc = (env("FOCUS_NFE_CSC") or _est_value("nfceCsc")).strip()
        if not csc_id or not csc:
            raise FocusNFeError("Informe CSC ID e CSC nas configurações do estabelecimento.")

        timezone_offset = int(env("FOCUS_NFE_TZ_OFFSET") or "-3")
        tax_regime = int(env("FOCUS_NFE_REGIME_TRIBUTARIO") or establishment.get("taxRegime") or 1)

        emitter_im = env("FOCUS_NFE_EMITENTE_IM") or _est_value("municipalRegistration")
        emitter_cnae = (env("FOCUS_NFE_EMITENTE_CNAE") or _est_value("cnae")).strip()
        emitter_email = (env("FOCUS_NFE_EMITENTE_EMAIL") or _est_value("email")).strip()

        default_ncm = (env("FOCUS_NFE_DEFAULT_NCM") or _est_value("defaultNcm") or "61091000").strip()
        default_cfop = (env("FOCUS_NFE_DEFAULT_CFOP") or _est_value("defaultCfop") or "5102").strip()
        default_unit = (env("FOCUS_NFE_DEFAULT_UNIDADE") or _est_value("defaultUnit") or "UN").strip()
        default_icms_origin = int(env("FOCUS_NFE_DEFAULT_ORIGEM") or establishment.get("defaultIcmsOrigin") or 0)
        default_icms_cst = (env("FOCUS_NFE_DEFAULT_ICMS_CST") or _est_value("defaultIcmsCst") or "102").strip()
        default_pis_cst = (env("FOCUS_NFE_DEFAULT_PIS_CST") or _est_value("defaultPisCst") or "49").strip()
        default_cofins_cst = (env("FOCUS_NFE_DEFAULT_COFINS_CST") or _est_value("defaultCofinsCst") or "49").strip()
        default_icms_aliquota = _decimal(env("FOCUS_NFE_DEFAULT_ICMS_ALIQUOTA") or establishment.get("defaultIcmsAliquota") or "0.00", "0.01")

        return cls(
            api_token=token,
            base_url=base_url,
            environment="homologacao" if environment.startswith("homolog") else "producao",
            nature_operation=env("FOCUS_NFE_NATUREZA_OPERACAO") or "VENDA AO CONSUMIDOR",
            presenca_comprador=int(env("FOCUS_NFE_PRESENCA_COMPRADOR") or "1"),
            consumidor_final=int(env("FOCUS_NFE_CONSUMIDOR_FINAL") or "1"),
            modalidade_frete=int(env("FOCUS_NFE_MODALIDADE_FRETE") or "9"),
            finalidade_emissao=int(env("FOCUS_NFE_FINALIDADE") or "1"),
            tipo_documento=int(env("FOCUS_NFE_TIPO_DOCUMENTO") or "1"),
            local_destino=int(env("FOCUS_NFE_LOCAL_DESTINO") or "1"),
            timezone_offset=timezone_offset,
            tax_regime=tax_regime,
            emitter_cnpj=_only_digits(emitter_cnpj),
            emitter_ie=_only_digits(emitter_ie) if emitter_ie else "",
            emitter_im=_only_digits(emitter_im) if emitter_im else "",
            emitter_razao=emitter_razao,
            emitter_fantasia=emitter_fantasia,
            emitter_cnae=emitter_cnae,
            emitter_email=emitter_email,
            emitter_address=emitter_address,
            csc_id=csc_id,
            csc=csc,
            default_ncm=default_ncm,
            default_cfop=default_cfop,
            default_unit=default_unit,
            default_icms_origin=default_icms_origin,
            default_icms_cst=default_icms_cst,
            default_pis_cst=default_pis_cst,
            default_cofins_cst=default_cofins_cst,
            default_icms_aliquota=default_icms_aliquota,
            informacoes_adicionais=(env("FOCUS_NFE_INFO_ADICIONAL") or "").strip(),
            card_integration_type=int(env("FOCUS_NFE_CARD_INTEGRATION_TYPE") or "2"),
            print_type=int(env("FOCUS_NFE_PRINT_TYPE") or "0"),
            reference_prefix=(env("FOCUS_NFE_REFERENCE_PREFIX") or "").strip(),
        )

    def build_reference(self, sale: Dict[str, Any]) -> str:
        base = sale.get("saleNumber") or sale.get("id") or str(int(datetime.now().timestamp()))
        base = re.sub(r"[^0-9A-Za-z_-]", "", str(base))
        reference = f"{self.reference_prefix}{base}" if self.reference_prefix else base
        return reference[:60]


class FocusNFeClient:
    """Cliente HTTP usando Basic Auth (token como usuário)."""

    def __init__(self, config: FocusNFeConfig):
        self.config = config
        self.base_headers = {"Content-Type": "application/json"}
        self.auth = HTTPBasicAuth(config.api_token, "")

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        url = f"{self.config.base_url}{path}"
        headers = dict(self.base_headers)
        headers.update(kwargs.pop("headers", {}))
        response = requests.request(method, url, headers=headers, auth=self.auth, **kwargs)
        return response

    def issue_nfce(self, reference: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        response = self._request("POST", f"/v2/nfce?ref={reference}", json=payload, timeout=30)
        return self._parse_response(response)

    def consult_nfce(self, reference: str) -> Dict[str, Any]:
        response = self._request("GET", f"/v2/nfce/{reference}", timeout=20)
        return self._parse_response(response)

    def download_danfe_pdf(self, reference: str) -> bytes:
        response = self._request("GET", f"/v2/nfce/{reference}/pdf", timeout=30)
        if response.status_code >= 400:
            raise FocusNFeError(f"Falha ao baixar DANF-e: {response.text}")
        return response.content

    @staticmethod
    def _parse_response(response: requests.Response) -> Dict[str, Any]:
        try:
            data = response.json()
        except ValueError:
            data = {"raw": response.text}
        if response.status_code >= 400:
            message = data.get("mensagem") or data.get("erro") or response.text
            raise FocusNFeError(message)
        return data


PAYMENT_METHOD_MAP = {
    "DINHEIRO": "01",
    "CHEQUE": "02",
    "CREDITO": "03",
    "CARTAO DE CREDITO": "03",
    "CARTAO CREDITO": "03",
    "DEBITO": "04",
    "CARTAO DE DEBITO": "04",
    "CARTAO DEBITO": "04",
    "FIADO": "05",
    "CREDITO LOJA": "05",
    "BOLETO": "15",
    "PIX": "16",
    "DEPOSITO": "16",
    "TRANSFERENCIA": "17",
    "FIDELIDADE": "18",
    "OUTROS": "90",
}

CARD_PAYMENT_CODES = {"03", "04"}


def build_nfce_payload(
    sale: Dict[str, Any],
    establishment: Dict[str, Any],
    config: FocusNFeConfig,
    customer: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    items = sale.get("items") or []
    if not items:
        raise FocusNFeError("A venda não possui itens para emissão da NFC-e.")

    tz = timezone(timedelta(hours=config.timezone_offset))
    sale_date = sale.get("date")
    if isinstance(sale_date, str):
        try:
            if sale_date.endswith("Z"):
                sale_date = sale_date[:-1] + "+00:00"
            sale_date = datetime.fromisoformat(sale_date)
        except Exception:
            sale_date = datetime.now(timezone.utc)
    elif not isinstance(sale_date, datetime):
        sale_date = datetime.now(timezone.utc)
    sale_date = sale_date.astimezone(tz)

    item_payload: List[Dict[str, Any]] = []
    items_total = Decimal("0.00")
    for idx, item in enumerate(items, start=1):
        price = _decimal(item.get("price"), "0.01")
        qty = _decimal(item.get("quantity") or 1, "0.0001")
        subtotal = _decimal(item.get("subtotal") or (price * qty), "0.01")
        items_total += subtotal
        item_payload.append(
            {
                "numero_item": idx,
                "codigo_produto": str(item.get("productId") or item.get("id") or idx),
                "descricao": item.get("name") or f"Item {idx}",
                "ncm": item.get("ncm") or config.default_ncm,
                "cfop": item.get("cfop") or config.default_cfop,
                "unidade_comercial": item.get("unit") or config.default_unit,
                "unidade_tributavel": item.get("unit") or config.default_unit,
                "quantidade_comercial": float(qty),
                "quantidade_tributavel": float(qty),
                "valor_unitario_comercial": float(price),
                "valor_unitario_tributavel": float(price),
                "valor_bruto": float(subtotal),
                "origem": int(item.get("origin") or config.default_icms_origin),
                "icms_situacao_tributaria": item.get("icms_cst") or config.default_icms_cst,
                "icms_aliquota": float(config.default_icms_aliquota),
                "pis_situacao_tributaria": item.get("pis_cst") or config.default_pis_cst,
                "cofins_situacao_tributaria": item.get("cofins_cst") or config.default_cofins_cst,
                "inclui_no_total": True,
            }
        )

    discount = _decimal(sale.get("discount"), "0.01")
    surcharge = _decimal(sale.get("surcharge"), "0.01")
    sale_total = _decimal(sale.get("total"), "0.01")
    if sale_total <= Decimal("0.00"):
        sale_total = items_total - discount + surcharge
    sale_total = sale_total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    payments_raw = sale.get("paymentMethods") or []
    payments_payload: List[Dict[str, Any]] = []
    sum_payments = Decimal("0.00")
    for pm in payments_raw:
        amount = _decimal(pm.get("amount"), "0.01")
        if amount <= Decimal("0.00"):
            continue
        method_name = _strip_accents((pm.get("method") or "").upper())
        code = PAYMENT_METHOD_MAP.get(method_name, PAYMENT_METHOD_MAP["OUTROS"])
        payment_entry = {
            "forma_pagamento": code,
            "valor_pagamento": float(amount),
        }
        if code in CARD_PAYMENT_CODES:
            payment_entry["tipo_integra"] = config.card_integration_type
        payments_payload.append(payment_entry)
        sum_payments += amount

    if not payments_payload:
        payments_payload.append(
            {
                "forma_pagamento": PAYMENT_METHOD_MAP["DINHEIRO"],
                "valor_pagamento": float(sale_total),
            }
        )
        sum_payments = sale_total

    change_amount = Decimal("0.00")
    if sum_payments > sale_total:
        change_amount = (sum_payments - sale_total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    emitente = {
        "cnpj": config.emitter_cnpj,
        "inscricao_estadual": config.emitter_ie or "ISENTO",
        "inscricao_municipal": config.emitter_im,
        "nome_razao_social": config.emitter_razao,
        "nome_fantasia": config.emitter_fantasia,
        "regime_tributario": config.tax_regime,
        "cnae_fiscal": config.emitter_cnae,
        "email": config.emitter_email or establishment.get("email"),
        "telefone": config.emitter_address.get("telefone"),
        "endereco": config.emitter_address,
    }
    emitente = {k: v for k, v in emitente.items() if v}

    destinatario: Optional[Dict[str, Any]] = None
    if customer or sale.get("customerName"):
        destinatario = {
            "nome": (customer or {}).get("name") or sale.get("customerName"),
            "cpf": _only_digits((customer or {}).get("cpf") or sale.get("customerDocument") or ""),
            "email": (customer or {}).get("email"),
            "telefone": _only_digits((customer or {}).get("phone") or ""),
        }
        address = (customer or {}).get("address") or {}
        if address:
            destinatario["endereco"] = {
                "logradouro": address.get("street"),
                "numero": address.get("number"),
                "complemento": address.get("complement"),
                "bairro": address.get("neighborhood"),
                "codigo_municipio": address.get("ibge") or address.get("code") or "",
                "descricao_municipio": address.get("city"),
                "uf": address.get("state"),
                "cep": _only_digits(address.get("cep")),
            }
        destinatario = {k: v for k, v in destinatario.items() if v}
        if destinatario.get("endereco"):
            destinatario["endereco"] = {k: v for k, v in destinatario["endereco"].items() if v}
        if not destinatario:
            destinatario = None

    info_lines: List[str] = []
    if config.informacoes_adicionais:
        info_lines.append(config.informacoes_adicionais)
    sale_number = sale.get("saleNumber")
    if sale_number:
        info_lines.append(f"Venda PDV nº {sale_number}")
    if sale.get("observation"):
        info_lines.append(str(sale["observation"]))

    payload: Dict[str, Any] = {
        "natureza_operacao": config.nature_operation,
        "data_emissao": sale_date.isoformat(),
        "tipo_documento": config.tipo_documento,
        "finalidade_emissao": config.finalidade_emissao,
        "local_destino": config.local_destino,
        "consumidor_final": config.consumidor_final,
        "presenca_comprador": config.presenca_comprador,
        "modalidade_frete": config.modalidade_frete,
        "emitente": emitente,
        "itens": item_payload,
        "formas_pagamento": payments_payload,
        "totais": {
            "valor_produtos": float(items_total),
            "valor_desconto": float(discount),
            "valor_acrescimo": float(surcharge),
            "valor_total": float(sale_total),
            "valor_troco": float(change_amount),
        },
        "configuracoes": {
            "ambiente": config.environment,
            "id_csc": config.csc_id,
            "csc": config.csc,
            "impressao": config.print_type,
        },
    }

    if destinatario:
        payload["destinatario"] = destinatario

    if info_lines:
        payload["informacoes_adicionais_contribuinte"] = " | ".join(info_lines)

    return payload


def build_focus_emitente_payload(config: FocusNFeConfig, establishment: Dict[str, Any]) -> Dict[str, Any]:
    """Estrutura os dados do emitente para cadastro automático via API."""
    endereco = dict(config.emitter_address)
    emitente_payload = {
        "cnpj": config.emitter_cnpj,
        "inscricao_estadual": config.emitter_ie or "ISENTO",
        "inscricao_municipal": config.emitter_im or "",
        "razao_social": config.emitter_razao,
        "nome_fantasia": config.emitter_fantasia,
        "regime_tributario": config.tax_regime,
        "cnae_fiscal": config.emitter_cnae,
        "email": config.emitter_email or establishment.get("email"),
        "telefone": endereco.get("telefone"),
        "endereco": {
            "logradouro": endereco.get("logradouro"),
            "numero": endereco.get("numero"),
            "complemento": endereco.get("complemento"),
            "bairro": endereco.get("bairro"),
            "codigo_municipio": endereco.get("codigo_municipio"),
            "descricao_municipio": endereco.get("descricao_municipio"),
            "uf": endereco.get("uf"),
            "cep": endereco.get("cep"),
            "codigo_pais": endereco.get("codigo_pais"),
            "descricao_pais": endereco.get("descricao_pais"),
        },
        "configuracoes": {
            "ambiente": config.environment,
            "id_csc": config.csc_id,
            "csc": config.csc,
        }
    }
    return emitente_payload

# --- Inicialização e Configuração ---

app = Flask(__name__)
CORS(app, origins=os.getenv("WEB_ORIGINS", "http://localhost:8000").split(","))


@app.before_request
def _firestore_reads_before_request():
    try:
        request_id = f"{request.method} {request.path} #{uuid.uuid4().hex[:8]}"
        g._firestore_reads_request_id = request_id
        g._firestore_reads_start_total = firestore_read_monitor_get_total()
        firestore_read_monitor_set_request_context(request_id)
    except Exception:
        pass


@app.after_request
def _firestore_reads_after_request(response):
    try:
        request_id = getattr(g, "_firestore_reads_request_id", None)
        start_total = int(getattr(g, "_firestore_reads_start_total", 0) or 0)
        end_total = firestore_read_monitor_get_total()
        delta_total = max(0, int(end_total) - start_total)
        req_total = firestore_read_monitor_pop_request_total(request_id) if request_id else delta_total
        if req_total == 0:
            req_total = delta_total

        print(
            f"[FIRESTORE-READ][REQ] {request.method} {request.path} "
            f"status={response.status_code} reads={req_total} global_total={end_total}"
        )
    except Exception:
        pass
    finally:
        firestore_read_monitor_clear_request_context()
    return response

SMTP_SERVER = os.environ["SMTP_SERVER"]
SMTP_PORT = int(os.environ.get("SMTP_PORT", 587))
SMTP_USER = os.environ["SMTP_USER"]
SMTP_PASS = os.environ["SMTP_PASS"]
VERIFICATION_CODE_SECRET = os.environ["VERIFICATION_CODE_SECRET"]

VERIFICATIONS = {}  # email -> {hash, expires_at, attempts}
COOLDOWNS = {}      # email -> timestamp of last request

# A inicialização do Firebase agora ocorre centralmente em firestore_service.py
# ao importar FirestoreService, o Firebase Admin SDK é inicializado uma única vez
# --- Decorator de Autenticação (O "Porteiro" da nossa API) ---

def token_required(f):
    """
    Este decorator garante que qualquer endpoint que o utilize só pode ser
    acessado por um usuário com um token de autenticação válido do Firebase.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = None
        # O token é esperado no cabeçalho 'Authorization' no formato 'Bearer <token>'
        if 'Authorization' in request.headers:
            try:
                token = request.headers['Authorization'].split(' ')[1]
            except IndexError:
                return jsonify({"error": "Formato de token inválido. Use 'Bearer <token>'."}), 401

        if not token:
            return jsonify({"error": "Token de autorização ausente."}), 401

        try:
            # Garante inicialização do Firebase antes de verificar o token
            ensure_firebase()
            # O Firebase Admin SDK verifica a validade do token com os servidores do Google
            decoded_token = auth.verify_id_token(token)
            # Anexamos o user_id (uid) do usuário à requisição para uso posterior no endpoint
            g.user_id = decoded_token['uid']
        except auth.InvalidIdTokenError:
            return jsonify({"error": "Token inválido."}), 403
        except Exception as e:
            return jsonify({"error": "Erro na verificação do token.", "details": str(e)}), 500

        return f(*args, **kwargs)
    return decorated_function


# --- Endpoints da API (As "Portas de Entrada" do nosso sistema) ---

@app.route("/")
def index():
    """Endpoint de boas-vindas para verificar se a API está online."""
    return "API do Smart Point PDV está online e funcionando!"

@app.route('/catalog-settings', methods=['GET'])
@token_required
def get_catalog_settings_endpoint():
    """Retorna as configurações do catálogo online para o usuário logado."""
    fs = FirestoreService(user_id=g.user_id)
    settings = fs.get_catalog_settings()
    if settings:
        return jsonify(settings), 200
    return jsonify({"message": "Nenhuma configuração de catálogo encontrada"}), 404

@app.route('/catalog-settings', methods=['POST'])
@token_required
def save_catalog_settings_endpoint():
    """Salva ou atualiza as configurações do catálogo online."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "Dados de configuração ausentes"}), 400

    fs = FirestoreService(user_id=g.user_id)
    success = fs.save_or_update_catalog_settings(data)

    if success:
        return jsonify({"message": "Configurações do catálogo salvas com sucesso"}), 200

    return jsonify({"error": "Falha ao salvar as configurações do catálogo"}), 500

# --- Endpoints de Produtos ---
@app.route('/products', methods=['GET'])
@token_required
def get_products():
    fs = FirestoreService(user_id=g.user_id)
    owner_id = request.args.get('ownerId')

    # SmartPoint App: passou ownerId -> produtos daquele estabelecimento
    if owner_id:
        raw_products = fs.list_products_by_owner(owner_id)

        products = [{
            "id": p.get("id"),
            "ownerId": p.get("ownerId"),
            "name": p.get("name"),
            "description": p.get("description"),
            "price": p.get("price"),
            "prices": p.get("prices"),
            "productType": p.get("productType"),
            "sizeGroupId": p.get("sizeGroupId"),
            "category": p.get("category"),
            "category_id": p.get("category_id"),
            "category_name": p.get("category_name"),
            "stocks": p.get("stocks"),
            "cost_prices": p.get("cost_prices"),
            "image": p.get("image"),
            "available": p.get("available", True),
            "show_on_online_menu": p.get("show_on_online_menu", True),
            "modifiers": p.get("modifiers", []),
        } for p in raw_products]

        return jsonify(products), 200

    # PDV: sem ownerId -> produtos do próprio dono logado (mantém como já está)
    raw_products = fs.get_products()
    return jsonify(raw_products), 200

@app.route('/products', methods=['POST'])
@token_required
def add_product():
    data = request.get_json()
    if not data: return jsonify({"error": "Dados do produto ausentes"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.register_product(data):
        return jsonify({"message": "Produto cadastrado com sucesso"}), 201
    return jsonify({"error": "Falha ao cadastrar o produto"}), 500

@app.route('/products/<string:product_id>', methods=['GET'])
@token_required
def get_product_by_id_endpoint(product_id):
    """Retorna os dados de um produto específico pelo seu ID."""
    fs = FirestoreService(user_id=g.user_id)
    product = fs.get_product_by_id(product_id)
    if product:
        return jsonify(product), 200
    return jsonify({"error": "Produto não encontrado"}), 404

@app.route('/products/<string:product_id>', methods=['DELETE'])
@token_required
def delete_product_endpoint(product_id):
    """Exclui um produto específico."""
    fs = FirestoreService(user_id=g.user_id)
    if fs.delete_product(product_id):
        return jsonify({"message": "Produto excluído com sucesso"}), 200
    return jsonify({"error": "Falha ao excluir produto"}), 500

@app.route('/products/<string:product_id>', methods=['PUT'])
@token_required
def update_product_endpoint(product_id):
    """Atualiza os dados de um produto existente."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "Dados para atualização ausentes"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.update_product(product_id, data):
        return jsonify({"message": "Produto atualizado com sucesso"}), 200

    return jsonify({"error": "Falha ao atualizar produto"}), 500

@app.route('/products/ean/<string:ean_code>', methods=['GET'])
@token_required
def get_product_by_ean(ean_code):
    """Busca um produto pelo seu código EAN."""
    fs = FirestoreService(user_id=g.user_id)
    product = fs.get_product_by_ean(ean_code)
    if product:
        return jsonify(product), 200
    return jsonify({"error": "Produto não encontrado"}), 404

# --- Endpoints de Clientes ---
@app.route('/customers', methods=['GET'])
@token_required
def get_customers():
    fs = FirestoreService(user_id=g.user_id)
    customers = fs.get_customers()
    return jsonify(customers), 200

@app.route('/customers', methods=['POST'])
@token_required
def register_customer_endpoint():
    """Endpoint para registrar um novo cliente."""
    data = request.get_json()
    if not data or 'name' not in data:
        return jsonify({"error": "O nome do cliente é obrigatório"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.register_customer(data):
        return jsonify({"message": "Cliente cadastrado com sucesso"}), 201

    return jsonify({"error": "Falha ao cadastrar cliente"}), 500

@app.route('/customers/with-debt-summary', methods=['GET'])
@token_required
def get_customers_with_debt_summary():
    """
    Retorna uma lista de clientes com o total da dívida atual.
    Esta versão é otimizada e busca diretamente os clientes com dívidas
    a partir do campo 'totalDebt' pré-calculado no Firestore.
    """
    fs = FirestoreService(user_id=g.user_id)

    # Substituímos o loop ineficiente por uma única chamada à função otimizada.
    customers_with_debts = fs.get_customers_with_total_debt(g.user_id)

    return jsonify(customers_with_debts), 200

@app.route('/customers/<string:customer_id>/debts', methods=['GET'])
@token_required
def get_customer_debts(customer_id):
    """Retorna todas as dívidas de um cliente específico."""
    fs = FirestoreService(user_id=g.user_id)
    debts = fs.get_debts_by_customer(customer_id)
    return jsonify(debts), 200

@app.route('/customers/<string:customer_id>/debt-total', methods=['GET'])
@token_required
def get_customer_total_debt(customer_id):
    """Retorna o valor total da dívida pendente de um cliente."""
    fs = FirestoreService(user_id=g.user_id)
    total_debt = fs.get_total_debt(customer_id)
    return jsonify({"total_debt": total_debt}), 200

@app.route('/customers/<string:customer_id>/payments', methods=['GET'])
@token_required
def get_customer_payments(customer_id):
    """Retorna o histórico de pagamentos de um cliente."""
    fs = FirestoreService(user_id=g.user_id)
    payments = fs.get_payments_by_customer(customer_id)
    return jsonify(payments), 200

@app.route('/customers/<string:customer_id>/pay-total', methods=['POST'])
@token_required
def pay_customer_total_debts(customer_id):
    """Registra um pagamento que abate o valor total da dívida do cliente."""
    data = request.get_json()
    if not data or 'amount' not in data or 'date' not in data:
        return jsonify({"error": "Dados de pagamento incompletos (requer amount, date)"}), 400

    fs = FirestoreService(user_id=g.user_id)
    success = fs.pay_customer_total(
        customer_id=customer_id,
        amount=float(data['amount']),
        date_str=data['date'],
        method=data.get('method', 'Não especificado')
    )
    if success:
        return jsonify({"message": "Pagamento registrado com sucesso"}), 200
    return jsonify({"error": "Falha ao registrar pagamento"}), 500

# --- Endpoints de Dívidas (Fiado) ---
@app.route('/debts', methods=['POST'])
@token_required
def save_debt():
    """Salva uma nova dívida (fiado)."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "Dados da dívida ausentes"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.save_debt(data):
        return jsonify({"message": "Dívida registrada com sucesso"}), 201
    return jsonify({"error": "Falha ao registrar dívida"}), 500

@app.route('/customers/<string:customer_id>', methods=['PUT'])
@token_required
def update_customer_endpoint(customer_id):
    """Endpoint para atualizar um cliente existente."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "Dados para atualização ausentes"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.update_customer(customer_id, data):
        return jsonify({"message": "Cliente atualizado com sucesso"}), 200

    return jsonify({"error": "Falha ao atualizar cliente"}), 500

@app.route('/customers/<string:customer_id>', methods=['DELETE'])
@token_required
def delete_customer_endpoint(customer_id):
    """Endpoint para excluir um cliente."""
    fs = FirestoreService(user_id=g.user_id)
    if fs.delete_customer(customer_id):
        return jsonify({"message": "Cliente excluído com sucesso"}), 200

    return jsonify({"error": "Falha ao excluir cliente"}), 500

# --- Endpoints de Vendas e Pedidos ---
@app.route('/sales', methods=['POST'])
@token_required
def save_sale():
    """Salva uma nova venda e retorna o documento completo criado."""
    data = request.json
    if not data:
        return jsonify({"error": "Dados da venda não enviados"}), 400

    try:
        fs = FirestoreService(user_id=g.user_id)
        new_sale_document = fs.save_sale(data)

        if new_sale_document:
            return jsonify(new_sale_document), 201
        else:
            return jsonify({"error": "Falha ao salvar a venda no serviço"}), 500
    except ValueError as e:
        # Erros de estoque/validação de domínio
        return jsonify({"error": str(e)}), 409
    except Exception as e:
        print("Erro no endpoint /sales POST:", e)
        return jsonify({"error": str(e)}), 500

@app.route('/sales', methods=['GET'])
@token_required
def get_sales():
    sale_number_query = request.args.get('saleNumber')
    fs = FirestoreService(user_id=g.user_id)
    if sale_number_query:
        sale = fs.get_sale_by_number(sale_number_query)
        if sale:
            return jsonify([sale]), 200
        else:
            return jsonify([]), 200
    else:
        sales = fs.get_sales()
        return jsonify(sales), 200

@app.route('/sales/<string:sale_id>/cancel', methods=['POST'])
@token_required
def cancel_sale_endpoint(sale_id):
    """
    Endpoint para cancelar uma venda. A lógica no serviço cuidará
    de cancelar a dívida associada, se houver.
    """
    try:
        fs = FirestoreService(user_id=g.user_id)
        fs.cancel_sale(sale_id)
        return jsonify({"message": "Venda cancelada com sucesso"}), 200
    except Exception as e:
        # Retorna a mensagem de erro específica (ex: "Venda já cancelada")
        return jsonify({"error": str(e)}), 400

@app.route('/sales/by-period', methods=['GET'])
@token_required
def get_sales_by_period_endpoint():
    """Retorna vendas dentro de um período de datas especificado."""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    if not start_date or not end_date:
        return jsonify({"error": "start_date e end_date são parâmetros obrigatórios"}), 400

    fs = FirestoreService(user_id=g.user_id)
    sales = fs.get_sales_by_period(start_date, end_date)
    return jsonify(sales), 200


# --- Endpoints de Pré-venda ---
@app.route('/pre-sales', methods=['POST'])
@token_required
def save_pre_sale_endpoint():
    data = request.get_json(silent=True) or {}
    if not data:
        return jsonify({"error": "Dados da pré-venda não enviados"}), 400

    try:
        fs = FirestoreService(user_id=g.user_id)
        new_pre_sale = fs.save_pre_sale(data)
        if new_pre_sale:
            return jsonify(new_pre_sale), 201
        return jsonify({"error": "Falha ao salvar pré-venda no serviço"}), 500
    except ValueError as e:
        return jsonify({"error": str(e)}), 409
    except Exception as e:
        print("Erro no endpoint /pre-sales POST:", e)
        return jsonify({"error": str(e)}), 500


@app.route('/pre-sales', methods=['GET'])
@token_required
def get_pre_sales_endpoint():
    status = request.args.get("status", "open")
    limit = request.args.get("limit", default=100, type=int)
    fs = FirestoreService(user_id=g.user_id)
    pre_sales = fs.get_pre_sales(status=status, limit=limit)
    return jsonify(pre_sales), 200


@app.route('/pre-sales/<string:pre_sale_id>', methods=['GET'])
@token_required
def get_pre_sale_by_id_endpoint(pre_sale_id):
    fs = FirestoreService(user_id=g.user_id)
    pre_sale = fs.get_pre_sale_by_id(pre_sale_id)
    if not pre_sale:
        return jsonify({"error": "Pré-venda não encontrada"}), 404
    return jsonify(pre_sale), 200


@app.route('/pre-sales/<string:pre_sale_id>/convert', methods=['POST'])
@token_required
def convert_pre_sale_endpoint(pre_sale_id):
    data = request.get_json(silent=True) or {}
    if not data:
        return jsonify({"error": "Dados da venda não enviados"}), 400

    try:
        fs = FirestoreService(user_id=g.user_id)
        converted_sale = fs.convert_pre_sale_to_sale(pre_sale_id, data)
        if converted_sale:
            return jsonify(converted_sale), 201
        return jsonify({"error": "Falha ao converter pré-venda em venda"}), 500
    except ValueError as e:
        return jsonify({"error": str(e)}), 409
    except Exception as e:
        print("Erro no endpoint /pre-sales/<id>/convert POST:", e)
        return jsonify({"error": str(e)}), 500

# --- Focus NFe / NFC-e ---

def _load_sale_for_nfce(fs: FirestoreService, sale_id=None, sale_number=None):
    sale = None
    if sale_id:
        sale = fs.get_sale_by_id(sale_id)
    if not sale and sale_number:
        sale = fs.get_sale_by_number(sale_number)
    return sale


def _serialize_nfce_record(record):
    serialized = dict(record or {})
    updated_at = serialized.get('updatedAt')
    if isinstance(updated_at, datetime):
        serialized['updatedAt'] = updated_at.isoformat()
    return serialized


@app.route('/focus-nfe/nfce/issue', methods=['POST'])
@token_required
def issue_nfce_for_sale():
    data = request.get_json(silent=True) or {}
    sale_id = data.get('saleId')
    sale_number = data.get('saleNumber')
    reference = data.get('reference')
    force = bool(data.get('force'))

    fs = FirestoreService(user_id=g.user_id)
    sale = _load_sale_for_nfce(fs, sale_id, sale_number)
    if not sale:
        return jsonify({"error": "Venda não encontrada."}), 404

    sale_doc_id = sale.get('id') or sale_id
    sale_number = sale.get('saleNumber') or sale_number

    existing_nfce = sale.get('nfce') or {}
    if existing_nfce and not force:
        status = existing_nfce.get('status')
        if status and status not in ('cancelado', 'rejeitado', 'erro'):
            return jsonify({"message": "Esta venda já possui uma NFC-e vinculada.", "nfce": existing_nfce}), 200

    establishment = fs.get_establishment_info() or {}
    customer_doc = None
    customer_id = sale.get('customerId')
    if customer_id:
        customer_doc = fs.get_customer_by_id(customer_id)

    try:
        focus_config = FocusNFeConfig.from_env(establishment)
    except FocusNFeError as exc:
        return jsonify({"error": "Configuração inválida da Focus NFe", "message": str(exc)}), 500

    if not reference:
        reference = focus_config.build_reference(sale)

    try:
        payload = build_nfce_payload(sale, establishment, focus_config, customer=customer_doc)
    except FocusNFeError as exc:
        return jsonify({"error": "Falha na preparação dos dados da NFC-e", "message": str(exc)}), 400

    client = FocusNFeClient(focus_config)
    try:
        focus_response = client.issue_nfce(reference, payload)
    except FocusNFeError as exc:
        return jsonify({"error": "Falha ao enviar NFC-e para a Focus", "message": str(exc)}), 502

    nfce_record = dict(existing_nfce)
    nfce_record.update({
        "reference": reference,
        "environment": focus_config.environment,
        "saleNumber": sale_number,
        "status": focus_response.get('status'),
        "chave": focus_response.get('chave'),
        "numero": focus_response.get('numero'),
        "serie": focus_response.get('serie'),
        "url_consulta": focus_response.get('url_consulta_nfce') or focus_response.get('url_consulta'),
        "qrcode_url": focus_response.get('url_qrcode') or focus_response.get('qrcode_url'),
        "lastResponse": focus_response,
        "payloadSnapshot": {
            "total": payload.get('totais', {}).get('valor_total'),
            "items": len(payload.get('itens') or []),
            "payments": payload.get('formas_pagamento', []),
        }
    })

    stored_record = dict(nfce_record)
    stored_record['updatedAt'] = datetime.now(timezone.utc)
    fs.attach_nfce_to_sale(sale_doc_id, stored_record)

    return jsonify({
        "message": "NFC-e enviada com sucesso para a Focus NFe.",
        "nfce": _serialize_nfce_record(stored_record),
        "focus": focus_response
    }), 200


@app.route('/focus-nfe/nfce/<string:reference>', methods=['GET'])
@token_required
def consult_nfce(reference):
    sale_id = request.args.get('saleId')
    sale_number = request.args.get('saleNumber')
    fs = FirestoreService(user_id=g.user_id)
    sale = _load_sale_for_nfce(fs, sale_id, sale_number)
    establishment = fs.get_establishment_info() or {}

    try:
        focus_config = FocusNFeConfig.from_env(establishment)
    except FocusNFeError as exc:
        return jsonify({"error": "Configuração inválida da Focus NFe", "message": str(exc)}), 500

    client = FocusNFeClient(focus_config)
    try:
        focus_response = client.consult_nfce(reference)
    except FocusNFeError as exc:
        return jsonify({"error": "Falha ao consultar NFC-e na Focus", "message": str(exc)}), 502

    if sale and sale.get('id'):
        nfce_record = dict(sale.get('nfce') or {})
        nfce_record.update({
            "reference": reference,
            "environment": focus_config.environment,
            "saleNumber": sale.get('saleNumber') or sale_number,
            "status": focus_response.get('status', nfce_record.get('status')),
            "chave": focus_response.get('chave', nfce_record.get('chave')),
            "numero": focus_response.get('numero', nfce_record.get('numero')),
            "serie": focus_response.get('serie', nfce_record.get('serie')),
            "url_consulta": focus_response.get('url_consulta_nfce') or focus_response.get('url_consulta') or nfce_record.get('url_consulta'),
            "qrcode_url": focus_response.get('url_qrcode') or focus_response.get('qrcode_url') or nfce_record.get('qrcode_url'),
            "lastResponse": focus_response,
        })
        stored_record = dict(nfce_record)
        stored_record['updatedAt'] = datetime.now(timezone.utc)
        fs.attach_nfce_to_sale(sale.get('id'), stored_record)
        nfce_payload = _serialize_nfce_record(stored_record)
    else:
        nfce_payload = focus_response

    return jsonify({"nfce": nfce_payload}), 200


@app.route('/focus-nfe/nfce/<string:reference>/danfe', methods=['GET'])
@token_required
def download_nfce_pdf(reference):
    sale_id = request.args.get('saleId')
    sale_number = request.args.get('saleNumber')
    fs = FirestoreService(user_id=g.user_id)
    sale = _load_sale_for_nfce(fs, sale_id, sale_number)
    establishment = fs.get_establishment_info() or {}

    try:
        focus_config = FocusNFeConfig.from_env(establishment)
    except FocusNFeError as exc:
        return jsonify({"error": "Configuração inválida da Focus NFe", "message": str(exc)}), 500

    client = FocusNFeClient(focus_config)
    try:
        pdf_bytes = client.download_danfe_pdf(reference)
    except FocusNFeError as exc:
        return jsonify({"error": "Falha ao baixar o DANF-e na Focus", "message": str(exc)}), 502

    filename = sale_number or (sale.get('saleNumber') if sale else None) or reference
    response = Response(pdf_bytes, mimetype='application/pdf')
    response.headers['Content-Disposition'] = f'attachment; filename="nfce-{filename}.pdf"'
    return response


@app.route('/focus-nfe/emitente/sync', methods=['POST'])
@token_required
def sync_focus_emitente():
    fs = FirestoreService(user_id=g.user_id)
    establishment = fs.get_establishment_info()
    if not establishment:
        return jsonify({"error": "Cadastre os dados do estabelecimento antes de sincronizar."}), 400

    try:
        focus_config = FocusNFeConfig.from_env(establishment)
    except FocusNFeError as exc:
        return jsonify({"error": "Configuração inválida da Focus NFe", "message": str(exc)}), 400

    payload = build_focus_emitente_payload(focus_config, establishment)
    client = FocusNFeClient(focus_config)
    try:
        response = client._request("POST", "/v2/empresas", json=payload, timeout=30)
        if response.status_code >= 400:
            raise FocusNFeError(response.text)
        data = response.json()
    except FocusNFeError as exc:
        return jsonify({"error": "Falha ao sincronizar emitente", "message": str(exc)}), 502
    except Exception as exc:
        return jsonify({"error": "Falha ao sincronizar emitente", "message": str(exc)}), 502

    try:
        doc_id = establishment.get('id')
        if doc_id:
            fs.db.collection('establishment').document(doc_id).set({
                'focusEmitterSyncedAt': datetime.now(timezone.utc),
                'focusEmitterResponse': data
            }, merge=True)
    except Exception:
        pass

    return jsonify({"message": "Emitente sincronizado na Focus NFe.", "focus": data}), 200


@app.route('/focus-nfe/certificate', methods=['POST'])
@token_required
def upload_focus_certificate():
    if 'certificate' not in request.files:
        return jsonify({"error": "Envie o arquivo do certificado (.pfx/.p12)."}), 400
    password = request.form.get('password', '')
    if not password:
        return jsonify({"error": "Informe a senha do certificado."}), 400

    certificate_file = request.files['certificate']
    file_bytes = certificate_file.read()
    if not file_bytes:
        return jsonify({"error": "Arquivo de certificado inválido."}), 400

    fs = FirestoreService(user_id=g.user_id)
    establishment = fs.get_establishment_info()
    if not establishment:
        return jsonify({"error": "Cadastre o estabelecimento antes de enviar o certificado."}), 400

    try:
        focus_config = FocusNFeConfig.from_env(establishment)
    except FocusNFeError as exc:
        return jsonify({"error": "Configuração inválida da Focus NFe", "message": str(exc)}), 400

    client = FocusNFeClient(focus_config)
    files = {
        'certificado': (certificate_file.filename or 'certificado.pfx', file_bytes, 'application/x-pkcs12')
    }
    data = {
        'senha': password,
        'cnpj': focus_config.emitter_cnpj
    }
    try:
        response = client._request("POST", "/v2/certificado", files=files, data=data, timeout=60)
        if response.status_code >= 400:
            raise FocusNFeError(response.text)
        focus_response = response.json()
    except FocusNFeError as exc:
        return jsonify({"error": "Falha ao enviar certificado", "message": str(exc)}), 502
    except Exception as exc:
        return jsonify({"error": "Falha ao enviar certificado", "message": str(exc)}), 502

    try:
        doc_id = establishment.get('id')
        if doc_id:
            fs.db.collection('establishment').document(doc_id).set({
                'focusCertificateUploadedAt': datetime.now(timezone.utc),
                'focusCertificateInfo': {
                    'fileName': certificate_file.filename,
                    'uploadedBytes': len(file_bytes),
                    'focusResponse': focus_response
                }
            }, merge=True)
    except Exception:
        pass

    return jsonify({"message": "Certificado enviado para a Focus NFe.", "focus": focus_response}), 200

@app.route('/ratings', methods=['POST'])
@token_required
def create_rating_endpoint():
    """
    Cria uma avaliação na coleção 'ratings'.

    Requer:
      - Header Authorization: Bearer <ID_TOKEN_FIREBASE>

    Body JSON:
    {
      "ownerId": "ID_DA_LOJA",
      "productId": "ID_DO_PRODUTO",
      "productName": "Nome do produto",
      "rating": 5,
      "comment": "Opcional",
      "orderId": "Opcional"
    }
    """
    data = request.get_json() or {}

    owner_id = str(data.get("ownerId") or "").strip()
    product_id = str(data.get("productId") or "").strip() or None
    product_name = str(data.get("productName") or "").strip() or None
    comment = str(data.get("comment") or "").strip() or None
    rating_value = data.get("rating")

    if not owner_id:
        return jsonify({"error": "ownerId é obrigatório."}), 400
    if len(owner_id) > 128:
        return jsonify({"error": "ownerId inválido."}), 400
    if product_id and len(product_id) > 200:
        return jsonify({"error": "productId inválido."}), 400
    if product_name and len(product_name) > 200:
        return jsonify({"error": "productName deve ter no máximo 200 caracteres."}), 400
    if comment and len(comment) > 1200:
        return jsonify({"error": "comment deve ter no máximo 1200 caracteres."}), 400

    if rating_value is None:
        return jsonify({"error": "rating é obrigatório."}), 400

    try:
        rating_value = float(rating_value)
    except (TypeError, ValueError):
        return jsonify({"error": "rating precisa ser numérico."}), 400

    if rating_value < 1 or rating_value > 5:
        return jsonify({"error": "rating deve estar entre 1 e 5."}), 400

    fs = FirestoreService(user_id=g.user_id)

    result = fs.add_rating({
        "ownerId": owner_id,
        "userId": g.user_id,
        "productId": product_id,
        "productName": product_name,
        "rating": rating_value,
        "comment": comment,
        "orderId": data.get("orderId")
    })

    if not result.get("success"):
        return jsonify({"error": result.get("error", "Falha ao salvar avaliação.")}), 500

    return jsonify(result["rating"]), 201

@app.route('/ratings/<string:owner_id>', methods=['GET'])
@token_required
def list_ratings_for_owner_endpoint(owner_id):
    """
    Retorna as avaliações de um estabelecimento + resumo.

    Uso:
      GET /ratings/<ownerId>?limit=20&productId=<productId>

    Requer:
      - Header Authorization: Bearer <ID_TOKEN_FIREBASE>

    Resposta:
    {
      "summary": {
        "ownerId": "...",
        "average": 4.8,
        "count": 123
      },
      "ratings": [
        {
          "id": "...",
          "ownerId": "...",
          "userId": "...",
          "rating": 5,
          "comment": "Perfeito",
          "orderId": "...",
          "createdAt": "2025-11-10T00:00:00"
        }
      ]
    }
    """
    try:
        limit = request.args.get("limit", default=20, type=int)
    except Exception:
        limit = 20

    if limit <= 0:
        limit = 20
    if limit > 100:
        limit = 100

    product_id = str(request.args.get("productId") or "").strip() or None
    fs = FirestoreService(user_id=g.user_id)
    return jsonify(fs.get_ratings_feed(owner_id, limit=limit, product_id=product_id)), 200


@app.route('/public/ratings/<string:owner_id>', methods=['GET'])
def list_public_product_ratings_endpoint(owner_id):
    """Retorna avaliações públicas de um produto sem dados do cliente."""
    owner_id = str(owner_id or "").strip()
    product_id = str(request.args.get("productId") or "").strip()
    if not owner_id or len(owner_id) > 128:
        return jsonify({"error": "ownerId inválido."}), 400
    if not product_id or len(product_id) > 200:
        return jsonify({"error": "productId é obrigatório."}), 400

    limit = request.args.get("limit", default=20, type=int) or 20
    limit = max(1, min(limit, 50))
    fs = FirestoreService(user_id=owner_id)
    feed = fs.get_ratings_feed(owner_id, limit=limit, product_id=product_id)
    public_ratings = []
    for item in feed.get("ratings", []):
        public_ratings.append({
            "id": item.get("id"),
            "rating": item.get("rating"),
            "comment": item.get("comment"),
            "createdAt": item.get("createdAt"),
            "updatedAt": item.get("updatedAt"),
        })
    return jsonify({"summary": feed.get("summary", {}), "ratings": public_ratings}), 200

@app.route('/orders', methods=['GET'])
@token_required
def get_orders():
    fs = FirestoreService(user_id=g.user_id)
    user_id = request.args.get('userId')
    orders = fs.get_orders(user_id=user_id, owner_id=g.user_id)
    return jsonify(orders), 200

@app.route('/orders/<string:order_id>', methods=['PUT'])
@token_required
def update_order_endpoint(order_id):
    """Atualiza o status de um pedido existente."""
    data = request.get_json()
    if not data or 'status' not in data:
        return jsonify({"error": "O novo status é obrigatório"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.update_order(order_id, data):
        return jsonify({"message": "Pedido atualizado com sucesso"}), 200

    return jsonify({"error": "Falha ao atualizar pedido"}), 500

@app.route('/orders', methods=['POST'])
@token_required
def create_order_endpoint():
    """
    Endpoint seguro para criar um novo pedido (usuário logado).
    - Valida e cria o pedido via FirestoreService.
    - Garante ownerId correto.
    - Dispara push para o dono da loja (mesmo padrão do /public/orders),
      funcionando com o app fechado.
    """
    from firebase_admin import messaging

    data = request.get_json() or {}

    if not data.get('items'):
        return jsonify({"error": "Dados do pedido incompletos"}), 400

    # usuário autenticado que está fazendo o pedido
    data['userId'] = g.user_id

    # Tenta pegar o ownerId enviado pelo app
    owner_id = data.get('ownerId')

    # Se não tiver ou estiver zoado, tenta descobrir pelo primeiro produto
    try:
        items = data.get('items') or []
        first_item = items[0] if items else None
        candidate_owner = None

        if first_item and first_item.get('id'):
            temp_fs = FirestoreService(user_id=None)
            prod_doc = temp_fs.db.collection('products').document(first_item['id']).get()
            if prod_doc.exists:
                candidate_owner = (prod_doc.to_dict() or {}).get('ownerId')

        if candidate_owner and (not owner_id or owner_id != candidate_owner):
            owner_id = candidate_owner
    except Exception as e:
        print("[ORDER] erro ao resolver ownerId:", e)

    if not owner_id:
        return jsonify({"error": "Não foi possível determinar o ownerId da loja"}), 400

    # Usa o ownerId da loja para operações de pedido
    fs = FirestoreService(user_id=owner_id)

    # Cria pedido + valida preços/regra de negócio
    result = fs.create_order_with_validation(data)

    if not result.get("success"):
        return jsonify({
            "error": "Falha ao processar o pedido",
            "details": result.get("error", "Erro interno")
        }), 500

    order_id = result.get("order_id")
    order_total = result.get("order_total")

    # ---------------- PUSH NOTIFICATION (MESMO PADRÃO DO /public/orders) ----------------
    push = {
        "tokensFound": 0,
        "sent": 0,
        "failed": 0,
        "errors": [],
        "invalidCleaned": 0,
        "mode": ""
    }

    try:
        # Busca tokens do dono da loja
        tok_docs = (
            fs.db.collection("users")
            .document(owner_id)
            .collection("deviceTokens")
            .stream()
        )
        tokens = [d.id for d in tok_docs if d.id]
        push["tokensFound"] = len(tokens)

        if tokens:
            def chunks(lst, n):
                for i in range(0, len(lst), n):
                    yield lst[i:i + n]

            title = "Novo pedido"
            body = (
                f"Novo pedido de {data.get('customerName')}."
                if data.get("customerName")
                else "Você recebeu um novo pedido."
            )

            has_multicast = hasattr(messaging, "send_multicast") and hasattr(messaging, "MulticastMessage")
            has_send_all = hasattr(messaging, "send_all")
            invalid = []

            # APNS config para notificação em background no iOS
            apns = messaging.APNSConfig(
                headers={
                    "apns-push-type": "alert",
                    "apns-priority": "10",
                    "apns-topic": "org.example.pdv"
                },
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        sound="default"
                    )
                )
            )

            # ---- Modo multicast
            if has_multicast:
                push["mode"] = "multicast"
                for batch in chunks(tokens, 500):
                    msg = messaging.MulticastMessage(
                        tokens=batch,
                        notification=messaging.Notification(title=title, body=body),
                        data={"orderId": str(order_id)},
                        apns=apns
                    )
                    res = messaging.send_multicast(msg)
                    sc = getattr(res, "success_count", getattr(res, "successCount", 0))
                    fc = getattr(res, "failure_count", getattr(res, "failureCount", 0))
                    push["sent"] += sc
                    push["failed"] += fc

                    for i, r in enumerate(res.responses):
                        if not r.success:
                            err = str(getattr(r, "exception", ""))
                            push["errors"].append({"token": batch[i], "error": err})
                            if any(x in err for x in ["registration-token-not-registered", "NotRegistered", "UNREGISTERED"]):
                                invalid.append(batch[i])

            # ---- Modo send_all
            elif has_send_all:
                push["mode"] = "send_all"
                messages = [
                    messaging.Message(
                        token=t,
                        notification=messaging.Notification(title=title, body=body),
                        data={"orderId": str(order_id)},
                        apns=apns
                    )
                    for t in tokens
                ]
                for batch in chunks(messages, 500):
                    res = messaging.send_all(batch)
                    sc = getattr(res, "success_count", getattr(res, "successCount", 0))
                    fc = getattr(res, "failure_count", getattr(res, "failureCount", 0))
                    push["sent"] += sc
                    push["failed"] += fc

                    for i, r in enumerate(res.responses):
                        if not r.success:
                            err = str(getattr(r, "exception", ""))
                            push["errors"].append({"token": batch[i].token, "error": err})
                            if any(x in err for x in ["registration-token-not-registered", "NotRegistered", "UNREGISTERED"]):
                                invalid.append(batch[i].token)

            # ---- Fallback: send individual
            else:
                push["mode"] = "send_per_token"
                for t in tokens:
                    try:
                        msg = messaging.Message(
                            token=t,
                            notification=messaging.Notification(title=title, body=body),
                            data={"orderId": str(order_id)},
                            apns=apns
                        )
                        messaging.send(msg)
                        push["sent"] += 1
                    except Exception as e:
                        err = str(e)
                        push["failed"] += 1
                        push["errors"].append({"token": t, "error": err})
                        if any(x in err for x in ["registration-token-not-registered", "NotRegistered", "UNREGISTERED"]):
                            invalid.append(t)

            # Limpa tokens inválidos
            if invalid:
                batch = fs.db.batch()
                for t in invalid:
                    batch.delete(
                        fs.db.collection("users")
                        .document(owner_id)
                        .collection("deviceTokens")
                        .document(t)
                    )
                batch.commit()
                push["invalidCleaned"] = len(invalid)

    except Exception as e:
        print("[PUSH][LOGGED_ORDER] erro ao enviar push:", e)

    # Resposta para o app
    return jsonify({
        "message": "Pedido criado com sucesso",
        "orderId": order_id,
        "orderTotal": order_total,
        "ownerId": owner_id,
        "push": push
    }), 201

# >>> FIM DO NOVO ENDPOINT DE PEDIDOS <<<

# >>> INÍCIO DO NOVO ENDPOINT PÚBLICO DE PEDIDOS <<<
@app.route('/public/orders', methods=['POST'])
def create_guest_order_endpoint():
    """
    Cria pedido público, salva no Firestore e dispara push ao dono.
    Retorna diagnóstico do push (tokensFound/sent/failed/errors/invalidCleaned).
    Compatível com quaisquer versões do firebase_admin (multicast → send_all → send).
    """
    try:
        data = request.get_json() or {}
        owner_id = data.get("ownerId")
        items = data.get("items") or []

        if not owner_id or not items:
            return jsonify({"error": "ownerId e items são obrigatórios"}), 400

        fs = FirestoreService(user_id=None)
        establishment = fs.get_public_establishment_info(owner_id)
        if not establishment:
            return jsonify({"error": "Estabelecimento inválido"}), 404

        # Recalcula preços no servidor
        sanitized_items = []
        subtotal = 0.0

        for item in items:
            product_id = item.get("id")
            quantity = int(item.get("quantity", 1) or 1)
            if not product_id:
                continue

            product = fs.get_product_by_id(product_id)
            if not product or product.get("ownerId") != owner_id:
                continue

            price = float(product.get("price", 0.0))
            sub = price * quantity
            subtotal += sub

            sanitized_items.append({
                "id": product_id,
                "name": product.get("name", "Produto"),
                "quantity": quantity,
                "price": price,
                "subtotal": sub
            })

        if not sanitized_items:
            return jsonify({"error": "Nenhum produto válido encontrado"}), 400

        delivery_fee = float(data.get("deliveryFee") or 0.0)
        total = subtotal + delivery_fee
        payer_email = _clean_payment_text(data.get("payerEmail"), 254).lower()
        if payer_email.count('@') != 1 or ' ' in payer_email:
            payer_email = ''
        payer_tax_id = _only_digits(str(data.get("payerCpf") or ''))
        if len(payer_tax_id) not in (11, 14):
            payer_tax_id = ''

        # Salva pedido
        order = {
            "ownerId": owner_id,
            "userId": "guest",
            "customerName": data.get("customerName"),
            "phone": data.get("phone"),
            "payerEmail": payer_email,
            "payerCpf": payer_tax_id,
            "deliveryType": data.get("deliveryType"),
            "address": data.get("address"),
            "paymentMethod": data.get("paymentMethod"),
            "items": sanitized_items,
            "subtotal": subtotal,
            "deliveryFee": delivery_fee,
            "total": total,
            "status": "pending",
            "createdAt": datetime.now(timezone.utc)
        }

        order_ref = fs.db.collection("orders").document()
        order_ref.set(order)

        # Coleta tokens do dono
        tokens = []
        try:
            tok_docs = (
                fs.db.collection("users")
                .document(owner_id)
                .collection("deviceTokens")
                .stream()
            )
            tokens = [d.id for d in tok_docs if d.id]
        except Exception as e:
            print(f"[FCM] erro ao buscar tokens: {e}")

        push = {
            "tokensFound": len(tokens),
            "sent": 0,
            "failed": 0,
            "errors": [],
            "invalidCleaned": 0,
            "mode": ""
        }

        if tokens:
            from firebase_admin import messaging

            title = "Novo pedido"
            body = (
                f"Novo pedido de {data.get('customerName')}."
                if data.get("customerName")
                else "Você recebeu um novo pedido."
            )

            def chunks(lst, n):
                for i in range(0, len(lst), n):
                    yield lst[i:i + n]

            has_multicast = hasattr(messaging, "send_multicast") and hasattr(messaging, "MulticastMessage")
            has_send_all = hasattr(messaging, "send_all")
            invalid = []

            # ---- Modo multicast (Firebase Admin >= 5.0)
            if has_multicast:
                push["mode"] = "multicast"
                apns = messaging.APNSConfig(
                    headers={
                        "apns-push-type": "alert",
                        "apns-priority": "10",
                        "apns-topic": "org.example.pdv"
                    },
                    payload=messaging.APNSPayload(aps=messaging.Aps(sound="default"))
                )

                for batch in chunks(tokens, 500):
                    msg = messaging.MulticastMessage(
                        tokens=batch,
                        notification=messaging.Notification(title=title, body=body),
                        data={"orderId": str(order_ref.id)},
                        apns=apns
                    )
                    res = messaging.send_multicast(msg)
                    sc = getattr(res, "success_count", getattr(res, "successCount", 0))
                    fc = getattr(res, "failure_count", getattr(res, "failureCount", 0))
                    push["sent"] += sc
                    push["failed"] += fc

                    for i, r in enumerate(res.responses):
                        if not r.success:
                            err = str(getattr(r, "exception", ""))
                            push["errors"].append({"token": batch[i], "error": err})
                            if any(x in err for x in ["registration-token-not-registered", "NotRegistered", "UNREGISTERED"]):
                                invalid.append(batch[i])

            # ---- Modo send_all (Firebase Admin 4.x)
            elif has_send_all:
                push["mode"] = "send_all"
                apns = messaging.APNSConfig(
                    headers={
                        "apns-push-type": "alert",
                        "apns-priority": "10",
                        "apns-topic": "org.example.pdv"
                    },
                    payload=messaging.APNSPayload(aps=messaging.Aps(sound="default"))
                )

                messages = [
                    messaging.Message(
                        token=t,
                        notification=messaging.Notification(title=title, body=body),
                        data={"orderId": str(order_ref.id)},
                        apns=apns
                    )
                    for t in tokens
                ]

                for batch in chunks(messages, 500):
                    res = messaging.send_all(batch)
                    sc = getattr(res, "success_count", getattr(res, "successCount", 0))
                    fc = getattr(res, "failure_count", getattr(res, "failureCount", 0))
                    push["sent"] += sc
                    push["failed"] += fc

                    for i, r in enumerate(res.responses):
                        if not r.success:
                            err = str(getattr(r, "exception", ""))
                            push["errors"].append({"token": batch[i].token, "error": err})
                            if any(x in err for x in ["registration-token-not-registered", "NotRegistered", "UNREGISTERED"]):
                                invalid.append(batch[i].token)

            # ---- Fallback (send por token individual)
            else:
                push["mode"] = "send_per_token"
                for t in tokens:
                    try:
                        msg = messaging.Message(
                            token=t,
                            notification=messaging.Notification(title=title, body=body),
                            data={"orderId": str(order_ref.id)}
                        )
                        messaging.send(msg)
                        push["sent"] += 1
                    except Exception as e:
                        err = str(e)
                        push["failed"] += 1
                        push["errors"].append({"token": t, "error": err})
                        if any(x in err for x in ["registration-token-not-registered", "NotRegistered", "UNREGISTERED"]):
                            invalid.append(t)

            # Limpa tokens inválidos
            if invalid:
                batch = fs.db.batch()
                for t in invalid:
                    batch.delete(
                        fs.db.collection("users")
                        .document(owner_id)
                        .collection("deviceTokens")
                        .document(t)
                    )
                batch.commit()
                push["invalidCleaned"] = len(invalid)

        return jsonify({
            "success": True,
            "orderId": order_ref.id,
            "total": total,
            "ownerId": owner_id,
            "push": push
        }), 201

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": "internal", "details": str(e)}), 500

# >>> FIM DO NOVO ENDPOINT PÚBLICO DE PEDIDOS <<<

# --- Endpoints de Upload e Estabelecimento ---

@app.route('/upload-image', methods=['POST'])
@token_required
def upload_image():
    """
    Recebe um arquivo de imagem do cliente, faz o upload para o Firebase Storage
    e retorna a URL pública da imagem.
    """
    if 'image' not in request.files:
        return jsonify({"error": "Nenhum arquivo de imagem enviado"}), 400

    file_to_upload = request.files['image']
    folder = request.form.get('folder', 'uploads_gerais')

    if file_to_upload.filename == '':
        return jsonify({"error": "Nome de arquivo inválido"}), 400

    try:
        bucket = storage.bucket()
        file_extension = os.path.splitext(file_to_upload.filename)[1]
        unique_filename = f"{str(uuid.uuid4())}{file_extension}"
        destination_blob_name = f"{folder}/{unique_filename}"

        blob = bucket.blob(destination_blob_name)

        blob.upload_from_file(file_to_upload, content_type=file_to_upload.content_type)
        blob.make_public()

        return jsonify({"secure_url": blob.public_url}), 200

    except Exception as e:
        return jsonify({"error": "Falha no upload para o Firebase Storage", "details": str(e)}), 500

@app.route('/establishment', methods=['GET'])
@token_required
def get_establishment_info_endpoint():
    fs = FirestoreService(user_id=g.user_id)
    info = fs.get_establishment_info()
    if info:
        return jsonify(info), 200
    return jsonify({"message": "Nenhuma informação de estabelecimento encontrada"}), 404

@app.route('/establishment', methods=['POST'])
@token_required
def save_establishment_info_endpoint():
    """Salva ou atualiza as informações do estabelecimento."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "Dados ausentes"}), 400

    fs = FirestoreService(user_id=g.user_id)

    existing_info = fs.get_establishment_info(force_refresh=True)
    if existing_info and existing_info.get('id'):
        success = fs.update_establishment_info(existing_info.get('id'), data)
    else:
        success = fs.save_establishment_info(data)

    if success:
        return jsonify({"message": "Informações salvas com sucesso"}), 201

    return jsonify({"error": "Falha ao salvar as informações"}), 500

@app.route('/establishments/list', methods=['GET'])
@token_required
def list_establishments():
    """
    Lista todos os estabelecimentos cadastrados.
    Requer token válido (usuário logado no SmartPoint App).
    Retorna os campos padronizados para o app.
    """
    try:
        fs = FirestoreService(user_id=g.user_id)
        establishments = fs.list_all_establishments()
        return jsonify({"establishments": establishments}), 200

    except Exception as e:
        print(f"Erro ao listar estabelecimentos: {e}")
        return jsonify({"error": "Falha ao buscar estabelecimentos"}), 500

# --- Endpoints de Categorias ---

@app.route('/categories', methods=['GET'])
@token_required
def get_categories():
    """Retorna todas as categorias do usuário logado."""
    fs = FirestoreService(user_id=g.user_id)
    categories = fs.get_categories()
    return jsonify(categories), 200

@app.route('/categories', methods=['POST'])
@token_required
def add_category():
    """Adiciona uma nova categoria."""
    data = request.get_json()
    if not data or 'name' not in data:
        return jsonify({"error": "O nome da categoria é obrigatório"}), 400

    fs = FirestoreService(user_id=g.user_id)
    category_id = fs.add_category(data)
    if category_id:
        new_category = {"id": category_id, **data}
        return jsonify(new_category), 201
    return jsonify({"error": "Falha ao adicionar a categoria"}), 500

@app.route('/categories/<string:category_id>', methods=['PUT'])
@token_required
def update_category(category_id):
    """Atualiza uma categoria existente."""
    data = request.get_json()
    if not data or 'name' not in data:
        return jsonify({"error": "O nome da categoria é obrigatório"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.update_category(category_id, data):
        return jsonify({"message": "Categoria atualizada com sucesso"}), 200
    return jsonify({"error": "Falha ao atualizar a categoria ou categoria não encontrada"}), 500

@app.route('/categories/<string:category_id>', methods=['DELETE'])
@token_required
def delete_category(category_id):
    """Exclui uma categoria."""
    fs = FirestoreService(user_id=g.user_id)
    if fs.delete_category(category_id):
        return '', 204 # Resposta padrão para delete bem-sucedido
    return jsonify({"error": "Falha ao excluir a categoria ou categoria não encontrada"}), 500

# --- Endpoints de Coleções ---

@app.route('/collections', methods=['GET'])
@token_required
def get_collections():
    """Retorna todas as coleções do usuário logado."""
    fs = FirestoreService(user_id=g.user_id)
    collections = fs.get_collections()
    return jsonify(collections), 200

@app.route('/collections', methods=['POST'])
@token_required
def add_collection():
    """Adiciona uma nova coleção."""
    data = request.get_json() or {}
    if not data.get('title'):
        return jsonify({"error": "O título da coleção é obrigatório"}), 400

    fs = FirestoreService(user_id=g.user_id)
    collection_id = fs.add_collection(data)
    if collection_id:
        new_collection = {"id": collection_id, **data}
        return jsonify(new_collection), 201
    return jsonify({"error": "Falha ao adicionar a coleção"}), 500

@app.route('/collections/<string:collection_id>', methods=['PUT'])
@token_required
def update_collection(collection_id):
    """Atualiza uma coleção existente."""
    data = request.get_json() or {}
    if not data.get('title'):
        return jsonify({"error": "O título da coleção é obrigatório"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.update_collection(collection_id, data):
        return jsonify({"message": "Coleção atualizada com sucesso"}), 200
    return jsonify({"error": "Falha ao atualizar a coleção ou coleção não encontrada"}), 500

@app.route('/collections/<string:collection_id>', methods=['DELETE'])
@token_required
def delete_collection(collection_id):
    """Exclui uma coleção."""
    fs = FirestoreService(user_id=g.user_id)
    if fs.delete_collection(collection_id):
        return '', 204
    return jsonify({"error": "Falha ao excluir a coleção ou coleção não encontrada"}), 500

# --- Endpoints de Modificadores (Adicionais) ---
@app.route('/modifiers', methods=['GET'])
@token_required
def get_modifiers():
    fs = FirestoreService(user_id=g.user_id)
    modifiers = fs.get_modifiers()
    return jsonify(modifiers), 200

@app.route('/modifiers', methods=['POST'])
@token_required
def add_modifier():
    data = request.get_json()
    if not data or 'name' not in data or 'price' not in data:
        return jsonify({"error": "Nome e preço do modificador são obrigatórios"}), 400

    fs = FirestoreService(user_id=g.user_id)
    modifier_id = fs.add_modifier(data)
    if modifier_id:
        return jsonify({"id": modifier_id, **data}), 201
    return jsonify({"error": "Falha ao adicionar modificador"}), 500

@app.route('/modifiers/<string:modifier_id>', methods=['PUT'])
@token_required
def update_modifier(modifier_id):
    data = request.get_json()
    if not data:
        return jsonify({"error": "Dados para atualização ausentes"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.update_modifier(modifier_id, data):
        return jsonify({"message": "Modificador atualizado com sucesso"}), 200
    return jsonify({"error": "Falha ao atualizar modificador"}), 500

@app.route('/modifiers/<string:modifier_id>', methods=['DELETE'])
@token_required
def delete_modifier(modifier_id):
    fs = FirestoreService(user_id=g.user_id)
    if fs.delete_modifier(modifier_id):
        return jsonify({"message": "Modificador excluído com sucesso"}), 200
    return jsonify({"error": "Falha ao excluir modificador"}), 500

# --- Endpoints de Vendedores ---
@app.route('/vendors', methods=['GET'])
@token_required
def get_vendors():
    """Retorna a lista de vendedores do usuário."""
    fs = FirestoreService(user_id=g.user_id)
    vendors = fs.get_vendors()
    return jsonify(vendors), 200

@app.route('/vendors/<string:vendor_id>', methods=['GET'])
@token_required
def get_vendor_by_id_endpoint(vendor_id):
    """Retorna os dados de um vendedor específico."""
    fs = FirestoreService(user_id=g.user_id)
    vendor = fs.get_vendor_by_id(vendor_id)
    if vendor:
        return jsonify(vendor), 200
    return jsonify({"name": "Vendedor Não Encontrado"}), 404

@app.route('/vendors', methods=['POST'])
@token_required
def add_vendor():
    """Adiciona um novo vendedor."""
    data = request.get_json()
    if not data or 'name' not in data:
        return jsonify({"error": "O nome do vendedor é obrigatório"}), 400

    fs = FirestoreService(user_id=g.user_id)
    vendor_id = fs.register_vendor(data)
    if vendor_id:
        new_vendor = {"id": vendor_id, **data}
        return jsonify(new_vendor), 201
    return jsonify({"error": "Falha ao cadastrar vendedor"}), 500

@app.route('/vendors/<string:vendor_id>', methods=['PUT'])
@token_required
def update_vendor(vendor_id):
    """Atualiza um vendedor existente."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "Dados para atualização ausentes"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.update_vendor(vendor_id, data):
        return jsonify({"message": "Vendedor atualizado com sucesso"}), 200
    return jsonify({"error": "Falha ao atualizar o vendedor"}), 500

@app.route('/vendors/<string:vendor_id>', methods=['DELETE'])
@token_required
def delete_vendor(vendor_id):
    """Exclui um vendedor."""
    fs = FirestoreService(user_id=g.user_id)
    if fs.delete_vendor(vendor_id):
        return jsonify({"message": "Vendedor excluído com sucesso"}), 200
    return jsonify({"error": "Falha ao excluir o vendedor"}), 500

# --- Endpoints de Fornecedores ---
@app.route('/suppliers', methods=['GET'])
@token_required
def get_suppliers():
    fs = FirestoreService(user_id=g.user_id)
    suppliers = fs.get_suppliers()
    return jsonify(suppliers), 200

@app.route('/suppliers', methods=['POST'])
@token_required
def add_supplier():
    data = request.get_json() or {}
    if not data.get('name'):
        return jsonify({"error": "O nome do fornecedor é obrigatório"}), 400
    fs = FirestoreService(user_id=g.user_id)
    supplier_id = fs.register_supplier(data)
    if supplier_id:
        return jsonify({"id": supplier_id, **data}), 201
    return jsonify({"error": "Falha ao cadastrar fornecedor"}), 500

@app.route('/suppliers/<string:supplier_id>', methods=['PUT'])
@token_required
def update_supplier(supplier_id):
    data = request.get_json() or {}
    fs = FirestoreService(user_id=g.user_id)
    if fs.update_supplier(supplier_id, data):
        return jsonify({"message": "Fornecedor atualizado com sucesso"}), 200
    return jsonify({"error": "Falha ao atualizar fornecedor"}), 500

@app.route('/suppliers/<string:supplier_id>', methods=['DELETE'])
@token_required
def delete_supplier(supplier_id):
    fs = FirestoreService(user_id=g.user_id)
    if fs.delete_supplier(supplier_id):
        return jsonify({"message": "Fornecedor excluído com sucesso"}), 200
    return jsonify({"error": "Falha ao excluir fornecedor"}), 500

# --- Endpoints de Caixa ---

@app.route('/cash/open', methods=['GET'])
@token_required
def get_open_cash_endpoint():
    """Retorna o caixa aberto do usuário, se houver."""
    fs = FirestoreService(user_id=g.user_id)
    cash = fs.get_open_cash()
    return jsonify(cash), 200

@app.route('/cash/open', methods=['POST'])
@token_required
def open_cash_endpoint():
    """Abre um novo caixa para o usuário."""
    data = request.get_json()
    if data is None or 'initialAmount' not in data:
        return jsonify({"error": "O valor inicial é obrigatório"}), 400

    fs = FirestoreService(user_id=g.user_id)
    cash_id = fs.open_cash(float(data['initialAmount']))
    if cash_id:
        return jsonify({"message": "Caixa aberto com sucesso", "cash_id": cash_id}), 201
    return jsonify({"error": "Falha ao abrir caixa"}), 500

@app.route('/cash/close', methods=['POST'])
@token_required
def close_cash_endpoint():
    """Fecha o caixa aberto do usuário."""
    data = request.get_json()
    if data is None or 'cash_id' not in data or 'finalAmount' not in data:
        return jsonify({"error": "cash_id e finalAmount são obrigatórios"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.close_cash(data['cash_id'], float(data['finalAmount'])):
        return jsonify({"message": "Caixa fechado com sucesso"}), 200
    return jsonify({"error": "Falha ao fechar o caixa"}), 500

@app.route('/cash/movements', methods=['POST'])
@token_required
def add_cash_movement_endpoint():
    """Adiciona uma movimentação (entrada/saída) ao caixa."""
    data = request.get_json()
    if data is None or 'cash_id' not in data or 'type' not in data or 'amount' not in data:
        return jsonify({"error": "Dados da movimentação incompletos"}), 400

    fs = FirestoreService(user_id=g.user_id)
    cash_id = data.pop('cash_id')
    if fs.add_cash_movement(cash_id, data):
        return jsonify({"message": "Movimentação registrada"}), 201
    return jsonify({"error": "Falha ao registrar movimentação"}), 500

@app.route('/cash/<string:cash_id>/movements', methods=['GET'])
@token_required
def get_cash_movements_endpoint(cash_id):
    """Retorna as movimentações de um caixa específico."""
    fs = FirestoreService(user_id=g.user_id)
    movements = fs.get_cash_movements(cash_id)
    return jsonify(movements), 200

@app.route('/cash/history', methods=['GET'])
@token_required
def get_cash_history_endpoint():
    """Retorna o histórico de todos os caixas do usuário."""
    fs = FirestoreService(user_id=g.user_id)
    history = fs.get_cash_history()
    return jsonify(history), 200

# --- Endpoints de Mesas ---
@app.route('/tables', methods=['GET'])
@token_required
def get_tables():
    """Retorna todas as mesas do usuário logado."""
    fs = FirestoreService(user_id=g.user_id)
    tables = fs.get_tables()
    return jsonify(tables), 200

@app.route('/tables', methods=['POST'])
@token_required
def add_table():
    """Adiciona uma nova mesa."""
    data = request.get_json()
    if not data or 'name' not in data:
        return jsonify({"error": "O nome da mesa é obrigatório"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.register_table(data):
        return jsonify({"message": "Mesa cadastrada com sucesso"}), 201
    return jsonify({"error": "Falha ao cadastrar mesa"}), 500

@app.route('/tables/<string:table_id>', methods=['PUT'])
@token_required
def update_table(table_id):
    """Atualiza uma mesa existente (ex: status, pedido)."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "Dados para atualização ausentes"}), 400

    fs = FirestoreService(user_id=g.user_id)
    if fs.update_table(table_id, data):
        return jsonify({"message": "Mesa atualizada com sucesso"}), 200
    return jsonify({"error": "Falha ao atualizar a mesa"}), 500

@app.route('/tables/<string:table_id>', methods=['DELETE'])
@token_required
def delete_table(table_id):
    """Exclui uma mesa."""
    fs = FirestoreService(user_id=g.user_id)
    if fs.delete_table(table_id):
        return jsonify({"message": "Mesa excluída com sucesso"}), 200
    return jsonify({"error": "Falha ao excluir a mesa"}), 500

@app.route('/tables/transfer-item', methods=['POST'])
@token_required
def transfer_table_item():
    """
    Move item (ou quantidade parcial) entre mesas.
    Payload:
      - sourceTableId
      - targetTableId
      - itemKey (id_in_order/id/productId)
      - quantity
    """
    data = request.get_json() or {}
    source_table_id = data.get("sourceTableId")
    target_table_id = data.get("targetTableId")
    item_key = data.get("itemKey")
    quantity = data.get("quantity")

    if not source_table_id or not target_table_id or not item_key:
        return jsonify({"error": "sourceTableId, targetTableId e itemKey são obrigatórios."}), 400

    fs = FirestoreService(user_id=g.user_id)
    result = fs.transfer_table_item(source_table_id, target_table_id, item_key, quantity)
    if result.get("success"):
        return jsonify(result), 200
    return jsonify({"error": result.get("error", "Falha ao transferir item entre mesas.")}), 400

@app.route('/tables/merge', methods=['POST'])
@token_required
def merge_tables():
    """
    Une duas mesas:
      - sourceTableId (origem)
      - targetTableId (destino)
    """
    data = request.get_json() or {}
    source_table_id = data.get("sourceTableId")
    target_table_id = data.get("targetTableId")

    if not source_table_id or not target_table_id:
        return jsonify({"error": "sourceTableId e targetTableId são obrigatórios."}), 400

    fs = FirestoreService(user_id=g.user_id)
    result = fs.merge_tables(source_table_id, target_table_id)
    if result.get("success"):
        return jsonify(result), 200
    return jsonify({"error": result.get("error", "Falha ao unir mesas.")}), 400

@app.route('/tables/<string:table_id>/split-bill', methods=['POST'])
@token_required
def split_table_bill(table_id):
    """
    Gera divisão por pessoa e salva histórico na mesa.
    Payload:
      - peopleCount (int >= 2)
    """
    data = request.get_json() or {}
    people_count = data.get("peopleCount")
    if people_count is None:
        return jsonify({"error": "peopleCount é obrigatório."}), 400

    fs = FirestoreService(user_id=g.user_id)
    result = fs.split_table_bill(table_id, people_count)
    if result.get("success"):
        return jsonify(result), 200
    return jsonify({"error": result.get("error", "Falha ao dividir conta.")}), 400

@app.route('/summary/today', methods=['GET'])
@token_required
def get_dashboard_summary():
    """
    Endpoint otimizado que retorna todos os dados necessários
    para o dashboard em uma única chamada.
    """
    try:
        fs = FirestoreService(user_id=g.user_id)
        force_refresh = str(request.args.get("force", "")).strip().lower() in ("1", "true", "yes")
        summary_data = fs.get_dashboard_summary(force_refresh=force_refresh)
        return jsonify(summary_data), 200
    except Exception as e:
        print(f"Erro ao gerar resumo do dashboard: {e}")
        return jsonify({"error": "Falha ao buscar dados do resumo", "details": str(e)}), 500

@app.route('/products/top-selling', methods=['GET'])
@token_required
def get_top_selling_products():
    """
    Endpoint que retorna uma lista de produtos ordenados por performance de venda.
    Aceita parâmetros 'sort_by' e 'date_range'.
    """
    sort_by = request.args.get('sort_by', 'revenue')
    # NOVO: Captura o parâmetro de período
    date_range = request.args.get('date_range', 'all_time')

    if sort_by not in ['revenue', 'quantity']:
        return jsonify({"error": "Parâmetro 'sort_by' inválido."}), 400
    if date_range not in ['today', 'last_7_days', 'this_month', 'all_time']:
         return jsonify({"error": "Parâmetro 'date_range' inválido."}), 400

    try:
        fs = FirestoreService(user_id=g.user_id)
        # NOVO: Passa o parâmetro para a função
        products = fs.get_top_products_analytics(sort_by=sort_by, date_range=date_range)
        return jsonify(products), 200
    except Exception as e:
        print(f"Erro no endpoint get_top_selling_products: {e}")
        return jsonify({"error": "Falha ao buscar análise de produtos"}), 500

@app.route('/public/catalog/<string:urlname>', methods=['GET'])
def get_public_catalog_data(urlname):
    """
    Este endpoint busca todos os dados necessários para o cardápio público
    de uma só vez, baseado no subdomínio (urlname).
    Ele NÃO requer autenticação.
    """
    if not urlname:
        return jsonify({"error": "Nome do catálogo não especificado"}), 400

    fs = FirestoreService(user_id=None)

    settings = fs.get_settings_by_urlname(urlname)
    if not settings or 'ownerId' not in settings:
        return jsonify({"error": "Cardápio não encontrado"}), 404

    owner_id = settings['ownerId']

    establishment_info = fs.get_public_establishment_info(owner_id)
    products = fs.get_public_products(owner_id)

    categories = fs.get_public_categories(owner_id)

    collections = fs.get_public_collections(owner_id)

    size_groups = fs.get_public_size_groups(owner_id)

    catalog_data = {
        "settings": settings,
        "establishment": establishment_info,
        "products": products,
        "categories": categories,
        "collections": collections,
        "size_groups": size_groups
    }

    return jsonify(catalog_data), 200

@app.route('/size-groups', methods=['GET'])
@token_required
def get_size_groups_endpoint():
    fs = FirestoreService(user_id=g.user_id)
    groups = fs.get_size_groups()
    return jsonify(groups), 200

@app.route('/size-groups', methods=['POST'])
@token_required
def save_size_group_endpoint():
    data = request.get_json()
    if not data or 'name' not in data or 'sizes' not in data:
        return jsonify({"error": "Dados incompletos"}), 400
    fs = FirestoreService(user_id=g.user_id)
    group_id = fs.save_size_group(data)
    if group_id:
        return jsonify({"id": group_id, **data}), 201
    return jsonify({"error": "Falha ao salvar"}), 500

@app.route('/size-groups/<string:group_id>', methods=['PUT'])
@token_required
def update_size_group_endpoint(group_id):
    data = request.get_json()
    fs = FirestoreService(user_id=g.user_id)
    if fs.update_size_group(group_id, data):
        return jsonify({"message": "Atualizado com sucesso"}), 200
    return jsonify({"error": "Falha ao atualizar"}), 500

@app.route('/size-groups/<string:group_id>', methods=['DELETE'])
@token_required
def delete_size_group_endpoint(group_id):
    fs = FirestoreService(user_id=g.user_id)
    if fs.delete_size_group(group_id):
        return jsonify({"message": "Excluído com sucesso"}), 200
    return jsonify({"error": "Falha ao excluir"}), 500

@app.route('/size-groups/<string:group_id>', methods=['GET'])
@token_required
def get_size_group_by_id_endpoint(group_id):
    fs = FirestoreService(user_id=g.user_id)
    group = fs.get_size_group_by_id(group_id)
    if group:
        return jsonify(group), 200
    return jsonify({"error": "Grupo de tamanho não encontrado"}), 404

@app.route('/updates/latest', methods=['GET'])
def get_latest_version():
    # Serve o arquivo version.json que está na raiz do app
    return send_from_directory('/app', 'version.json')

# 2. Rota que permite o download do arquivo de atualização
@app.route('/static/updates/<path:filename>')
def download_update(filename):
    # Serve o arquivo de dentro da pasta /app/static/updates
    return send_from_directory('/app/static/updates', filename)

# --- Integrações: PagBank ---
@app.route('/integrations/pagbank/config', methods=['GET'])
@token_required
def get_pagbank_config():
    try:
        cfg = {
            "client_id": os.getenv("PAGBANK_CLIENT_ID", ""),
            "redirect_host": os.getenv("PAGBANK_REDIRECT_HOST", "localhost"),
            "public_redirect_uri": os.getenv("PAGBANK_PUBLIC_REDIRECT_URI") or os.getenv("PAGBANK_AUTH_REDIRECT_URI") or "",
            "redirect_port": int(os.getenv("PAGBANK_REDIRECT_PORT", "8766")),
            "redirect_path": os.getenv("PAGBANK_REDIRECT_PATH", "/pagbank/callback"),
            "prefer_local": (os.getenv("PAGBANK_PREFER_LOCAL_LOOPBACK") or os.getenv("PAGBANK_PREFER_LOCAL") or "").lower() not in ("0", "false", "no"),
            # Allow overriding endpoints and scope if PagBank changes URLs
            "auth_url": os.getenv("PAGBANK_AUTH_URL", "https://connect.pagseguro.uol.com.br/oauth2/authorize"),
            "token_url": os.getenv("PAGBANK_TOKEN_URL", "https://connect.pagseguro.uol.com.br/oauth2/token"),
            "me_url": os.getenv("PAGBANK_ME_URL", ""),
            "scope": os.getenv("PAGBANK_SCOPE", ""),
            # Sandbox support
            "environment": os.getenv("PAGBANK_ENV", "sandbox"),
        }
        return jsonify(cfg), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

        # --- PagBank (público): Callback bridge ---
@app.route('/public/pagbank/callback', methods=['GET'])
def public_pagbank_callback_bridge():
    """
    Página pública para usar como redirect_uri cadastrado no PagBank.
    Ela redireciona o navegador para o loopback local (localhost) mantendo os parâmetros (code/state).
    Configure PAGBANK_REDIRECT_HOST, PAGBANK_REDIRECT_PORT, PAGBANK_REDIRECT_PATH para definir o destino local.
    """
    try:
        host = os.getenv('PAGBANK_REDIRECT_HOST', 'localhost')
        port = int(os.getenv('PAGBANK_REDIRECT_PORT', '8766'))
        path = os.getenv('PAGBANK_REDIRECT_PATH', '/pagbank/callback') or '/pagbank/callback'
        qs = request.query_string.decode('utf-8') if request.query_string else ''
        target = f"http://{host}:{port}{path}"
        if qs:
            connector = '&' if '?' in target else '?'
            target = f"{target}{connector}{qs}"

        html = f"""
        <html><head>
          <meta charset="utf-8" />
          <title>PagBank</title>
          <meta http-equiv="refresh" content="0; url={target}">
          <script>try{{window.location.replace('{target}')}}catch(e){{window.location='{target}'}}</script>
          <style>body{{font-family:sans-serif;padding:16px;color:#111}}</style>
        </head><body>
          <h2>PagBank</h2>
          <p>Redirecionando para o aplicativo...</p>
          <p><a href="{target}">Clique aqui se não for redirecionado.</a></p>
        </body></html>
        """
        return html, 200, {"Content-Type": "text/html; charset=utf-8"}
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def _pb_api_charges_url() -> str:
    override = os.getenv('PAGBANK_API_CHARGES_URL') or ''
    if override:
        return override.rstrip('/')
    return f"{_pb_api_base_url()}/charges"


def _pb_api_orders_url() -> str:
    override = os.getenv('PAGBANK_API_ORDERS_URL') or ''
    if override:
        return override.rstrip('/')
    return f"{_pb_api_base_url()}/orders"


def _pb_api_base_url() -> str:
    override = os.getenv('PAGBANK_API_BASE_URL') or ''
    if override:
        return override.rstrip('/')
    env = (os.getenv('PAGBANK_ENV') or 'sandbox').lower()
    return 'https://api.pagseguro.com' if env == 'production' else 'https://sandbox.api.pagseguro.com'


def _pb_refresh_access_token(pb_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    try:
        refresh_tok = str((pb_data or {}).get('refresh_token') or "").strip()
        client_id = str(os.getenv("PAGBANK_CLIENT_ID") or "").strip()
        client_secret = str(os.getenv("PAGBANK_CLIENT_SECRET") or "").strip()
        if not refresh_tok or not client_id or not client_secret:
            return None

        token_url = os.getenv("PAGBANK_TOKEN_URL", "https://connect.pagseguro.uol.com.br/oauth2/token")
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        payload = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_tok,
            "client_id": client_id,
            "client_secret": client_secret,
        }
        resp = requests.post(token_url, data=payload, headers=headers, auth=HTTPBasicAuth(client_id, client_secret), timeout=20)
        if resp.status_code >= 400:
            return None
        refreshed = resp.json() or {}
        if not isinstance(refreshed, dict) or not refreshed.get("access_token"):
            return None

        merged = dict(pb_data or {})
        merged.update(refreshed)
        merged["updatedAt"] = datetime.now(timezone.utc)
        return merged
    except Exception:
        return None


def _pb_save_user_data(user_id: str, pb_data: Dict[str, Any]) -> None:
    try:
        if not user_id:
            return
        FirestoreService(user_id=user_id).db.collection('users').document(user_id).set(
            {'pagbank': dict(pb_data or {})},
            merge=True
        )
    except Exception:
        pass


def _pb_request_with_refresh(fs: FirestoreService, user_id: str, method: str, url: str, *, headers: Optional[Dict[str, str]] = None, json_payload: Optional[Dict[str, Any]] = None, timeout: int = 30):
    pb = fs.get_user_pb_data() or {}
    token = str(pb.get('access_token') or os.getenv('PAGBANK_ACCESS_TOKEN') or os.getenv('PAGBANK_SANDBOX_TOKEN') or "").strip()
    if not token:
        return None, None

    req_headers = {'Authorization': f'Bearer {token}'}
    if headers:
        req_headers.update(headers)
    resp = requests.request(method, url, headers=req_headers, json=json_payload, timeout=timeout)

    if resp.status_code in (401, 403):
        refreshed = _pb_refresh_access_token(pb)
        if refreshed and refreshed.get('access_token'):
            _pb_save_user_data(user_id, refreshed)
            token = str(refreshed.get('access_token') or "").strip()
            req_headers['Authorization'] = f'Bearer {token}'
            resp = requests.request(method, url, headers=req_headers, json=json_payload, timeout=timeout)

    return resp, token


def _pb_extract_qr_payload(data: Dict[str, Any], token: Optional[str] = None) -> Dict[str, Optional[str]]:
    qr_text: Optional[str] = None
    qr_b64: Optional[str] = None
    try:
        qrs = data.get('qr_codes') or data.get('qrCodes') or []
        if isinstance(qrs, list) and qrs:
            q0 = qrs[0] or {}
            if isinstance(q0, dict):
                qr_b64 = q0.get('base64') or (q0.get('image') or {}).get('base64')
                qr_text = q0.get('emv') or q0.get('qr_code') or q0.get('text') or q0.get('content')
                if not qr_b64:
                    links = q0.get('links') or []
                    if isinstance(links, list):
                        for link in links:
                            rel = str((link or {}).get('rel') or "").upper()
                            href = str((link or {}).get('href') or "").strip()
                            if not href:
                                continue
                            if (not qr_b64) and ("BASE64" in rel):
                                try:
                                    h = {'Authorization': f'Bearer {token}'} if token else {}
                                    rr = requests.get(href, headers=h, timeout=15)
                                    if rr.status_code < 400:
                                        txt = (rr.text or "").strip()
                                        if txt.startswith("{"):
                                            parsed = rr.json() or {}
                                            qr_b64 = parsed.get('base64') or parsed.get('qr_code_base64') or qr_b64
                                        else:
                                            qr_b64 = txt
                                except Exception:
                                    pass
                            if (not qr_text) and ("QRCODE" in rel or "EMV" in rel or "PAYLOAD" in rel):
                                try:
                                    h = {'Authorization': f'Bearer {token}'} if token else {}
                                    rr = requests.get(href, headers=h, timeout=15)
                                    if rr.status_code < 400:
                                        txt = (rr.text or "").strip()
                                        if txt:
                                            qr_text = txt
                                except Exception:
                                    pass
        if not qr_b64:
            qr_b64 = data.get('qr_code_base64') or data.get('base64')
        if not qr_text:
            qr_text = data.get('qr_code') or data.get('emv') or data.get('content')
    except Exception:
        pass
    return {'qr_code_base64': qr_b64, 'qr_code': qr_text}

@app.route('/integrations/pagbank/pix', methods=['POST'])
@token_required
def create_pagbank_pix():
    """Cria uma cobrança PIX no PagBank (orders API) e retorna dados do QR."""
    try:
        body = request.get_json(force=True) or {}
        if not isinstance(body, dict):
            body = {}
        description = str(body.get('description') or 'PDV - PagBank PIX').strip() or 'PDV - PagBank PIX'

        fs = FirestoreService(user_id=g.user_id)
        charges_url = _pb_api_charges_url()
        orders_url = _pb_api_orders_url()

        idem = body.get('idempotency_key') or str(uuid.uuid4())
        headers = {
            'Content-Type': 'application/json',
            'X-Idempotency-Key': idem,
        }
        raw_amount = body.get('amount')
        cents = 0
        try:
            if raw_amount is not None:
                cents = int(round(float(raw_amount) * 100))
        except Exception:
            cents = 0

        raw_customer = body.get('customer')
        if not isinstance(raw_customer, dict):
            raw_customer = body.get('payer')
        if not isinstance(raw_customer, dict):
            raw_customer = {}

        customer_name = str(raw_customer.get('name') or body.get('customerName') or "Cliente PDV").strip() or "Cliente PDV"
        customer_email = str(raw_customer.get('email') or body.get('customerEmail') or "").strip()
        if not customer_email:
            # E-mail sintético para cumprir payload mínimo quando o PDV não tem cadastro do cliente.
            customer_email = f"cliente+{idem[:8]}@example.test"
        pb_env = (os.getenv('PAGBANK_ENV') or 'sandbox').lower()
        customer_tax_id = _only_digits(
            raw_customer.get('tax_id')
            or raw_customer.get('document')
            or raw_customer.get('cpf')
            or body.get('customerTaxId')
            or os.getenv('PAGBANK_DEFAULT_CUSTOMER_TAX_ID')
            or ""
        )
        if len(customer_tax_id) not in (11, 14):
            # Para sandbox, envia CPF de teste quando o PDV não tiver cliente identificado.
            if pb_env != 'production':
                customer_tax_id = "12345678909"
            else:
                customer_tax_id = ""

        customer_phones = []
        raw_phones = raw_customer.get("phones")
        if isinstance(raw_phones, list):
            for ph in raw_phones:
                if not isinstance(ph, dict):
                    continue
                country = _only_digits(ph.get("country") or "55")
                area = _only_digits(ph.get("area") or "")
                number = _only_digits(ph.get("number") or "")
                ph_type = str(ph.get("type") or "MOBILE").strip().upper() or "MOBILE"
                if ph_type not in ("MOBILE", "HOME", "BUSINESS"):
                    ph_type = "MOBILE"
                if country and area and number:
                    customer_phones.append(
                        {
                            "country": country[:4],
                            "area": area[:4],
                            "number": number[:12],
                            "type": ph_type,
                        }
                    )

        customer_payload = {
            "name": customer_name[:120],
            "email": customer_email[:160],
        }
        if len(customer_tax_id) in (11, 14):
            customer_payload["tax_id"] = customer_tax_id
        if customer_phones:
            customer_payload["phones"] = customer_phones

        reference_seed = f"{g.user_id}:{idem}"
        raw_reference_id = str(body.get("reference_id") or "").strip()
        if raw_reference_id:
            safe_reference_id = re.sub(r"[^A-Za-z0-9_-]", "-", raw_reference_id).strip("-_")
            reference_id = (safe_reference_id or f"pdv_{hashlib.sha1(reference_seed.encode('utf-8')).hexdigest()[:60]}")[:64]
        else:
            reference_id = f"pdv_{hashlib.sha1(reference_seed.encode('utf-8')).hexdigest()[:60]}"

        items_payload: List[Dict[str, Any]] = []
        raw_items = body.get("items")
        if isinstance(raw_items, list):
            for raw_item in raw_items:
                if not isinstance(raw_item, dict):
                    continue
                try:
                    quantity = int(raw_item.get("quantity") or 1)
                except Exception:
                    quantity = 1
                quantity = max(1, quantity)

                try:
                    unit_amount = int(raw_item.get("unit_amount") or 0)
                except Exception:
                    unit_amount = 0
                if unit_amount <= 0:
                    continue

                item_name = str(raw_item.get("name") or description or "Pedido PDV").strip() or "Pedido PDV"
                items_payload.append(
                    {
                        "name": item_name[:120],
                        "quantity": quantity,
                        "unit_amount": unit_amount,
                    }
                )

        if not items_payload and cents > 0:
            items_payload = [
                {
                    "name": str(description)[:120] or "Pedido PDV",
                    "quantity": 1,
                    "unit_amount": cents,
                }
            ]

        if cents <= 0 and items_payload:
            cents = sum(int(i.get("quantity", 0)) * int(i.get("unit_amount", 0)) for i in items_payload)

        if cents <= 0:
            return jsonify({'error': 'invalid_amount'}), 400

        expiration_date = None
        raw_qr_codes = body.get("qr_codes")
        if isinstance(raw_qr_codes, list) and raw_qr_codes and isinstance(raw_qr_codes[0], dict):
            expiration_date = str(raw_qr_codes[0].get("expiration_date") or "").strip() or None
        if not expiration_date:
            expiration_date = str(body.get("expiration_date") or "").strip() or None
        if not expiration_date:
            try:
                exp_minutes = int(body.get("expiration_minutes") or os.getenv("PAGBANK_PIX_EXPIRATION_MINUTES") or "30")
            except Exception:
                exp_minutes = 30
            exp_minutes = min(max(exp_minutes, 5), 1440)
            expiration_date = (datetime.now().astimezone() + timedelta(minutes=exp_minutes)).isoformat(timespec="seconds")

        shipping_payload = None
        raw_shipping = body.get("shipping")
        if isinstance(raw_shipping, dict):
            raw_addr = raw_shipping.get("address")
            if isinstance(raw_addr, dict):
                addr = {
                    "street": str(raw_addr.get("street") or "").strip(),
                    "number": str(raw_addr.get("number") or "").strip(),
                    "complement": str(raw_addr.get("complement") or "").strip(),
                    "locality": str(raw_addr.get("locality") or "").strip(),
                    "city": str(raw_addr.get("city") or "").strip(),
                    "region_code": str(raw_addr.get("region_code") or "").strip().upper(),
                    "country": str(raw_addr.get("country") or "BRA").strip().upper(),
                    "postal_code": _only_digits(raw_addr.get("postal_code") or ""),
                }
                has_required = all(
                    [
                        addr["street"],
                        addr["number"],
                        addr["locality"],
                        addr["city"],
                        addr["region_code"],
                        addr["country"],
                        addr["postal_code"],
                    ]
                )
                if has_required:
                    if not addr["complement"]:
                        addr.pop("complement", None)
                    shipping_payload = {"address": addr}

        notification_urls = []
        raw_notification_urls = body.get("notification_urls")
        if isinstance(raw_notification_urls, list):
            for raw_url in raw_notification_urls:
                url = str(raw_url or "").strip()
                if url.lower().startswith(("http://", "https://")):
                    notification_urls.append(url)
        if not notification_urls:
            env_urls = str(os.getenv("PAGBANK_NOTIFICATION_URLS") or os.getenv("PAGBANK_NOTIFICATION_URL") or "").strip()
            if env_urls:
                for part in env_urls.split(","):
                    url = part.strip()
                    if url.lower().startswith(("http://", "https://")):
                        notification_urls.append(url)

        payload_order = {
            "reference_id": reference_id,
            "customer": customer_payload,
            "items": items_payload,
            "qr_codes": [
                {
                    "amount": {"value": cents},
                    "expiration_date": expiration_date,
                }
            ],
        }
        if shipping_payload:
            payload_order["shipping"] = shipping_payload
        if notification_urls:
            payload_order["notification_urls"] = notification_urls

        payload_charge = {
            'reference_id': reference_id,
            'description': description,
            'amount': { 'value': cents, 'currency': 'BRL' },
            'payment_method': {
                'type': 'PIX',
                'pix': {'expiration_date': expiration_date},
            },
            'customer': customer_payload,
        }
        if notification_urls:
            payload_charge['notification_urls'] = notification_urls

        resp, token = _pb_request_with_refresh(
            fs,
            g.user_id,
            "POST",
            orders_url,
            headers=headers,
            json_payload=payload_order,
            timeout=30,
        )
        data = {}
        charge_source = "orders"

        if resp is None:
            return jsonify({'error': 'pagbank_not_connected'}), 400

        if resp.status_code >= 400:
            order_details = ""
            try:
                order_details = (resp.text or "")[:800]
            except Exception:
                order_details = ""

            # Só faz fallback para charges quando a API orders não está disponível.
            if resp.status_code not in (404, 405, 501):
                return jsonify({'error': f'pb_orders_error_{resp.status_code}', 'details': order_details}), 502

            # Fallback: alguns ambientes legados aceitam apenas a API de charges.
            resp_charge, token = _pb_request_with_refresh(
                fs,
                g.user_id,
                "POST",
                charges_url,
                headers=headers,
                json_payload=payload_charge,
                timeout=30,
            )
            if resp_charge is None or resp_charge.status_code >= 400:
                details = ""
                try:
                    charge_details = (resp_charge.text if resp_charge is not None else "")[:800]
                    details = f"orders={order_details} | charges={charge_details}"
                except Exception:
                    pass
                status_code = resp_charge.status_code if resp_charge is not None else resp.status_code
                return jsonify({'error': f'pb_error_{status_code}', 'details': details}), 502
            data = resp_charge.json() or {}
            charge_source = "charges"
        else:
            data = resp.json() or {}

        status_value = data.get('status')
        if not status_value and isinstance(data.get('charges'), list) and data.get('charges'):
            try:
                status_value = (data.get('charges')[0] or {}).get('status')
            except Exception:
                status_value = None

        result_id = data.get('id') or data.get('charge_id') or data.get('code') or data.get('order_id')
        if not result_id and isinstance(data.get('charges'), list) and data.get('charges'):
            try:
                result_id = (data.get('charges')[0] or {}).get('id')
            except Exception:
                result_id = None

        qr_data = _pb_extract_qr_payload(data, token=token)
        result = {
            'id': result_id,
            'status': status_value,
            'qr_code_base64': qr_data.get('qr_code_base64'),
            'qr_code': qr_data.get('qr_code'),
            'source': charge_source,
        }
        if not result.get('qr_code_base64') and not result.get('qr_code'):
            return jsonify({'error': 'pb_qr_not_found', 'details': data}), 502
        return jsonify(result), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/integrations/pagbank/charge/<string:charge_id>', methods=['GET'])
@token_required
def get_pagbank_charge_status(charge_id: str):
    """Consulta status de uma cobrança no PagBank."""
    try:
        fs = FirestoreService(user_id=g.user_id)
        charge_id = str(charge_id or "").strip()
        if not charge_id:
            return jsonify({'error': 'invalid_charge_id'}), 400

        base = _pb_api_base_url()
        headers = {'Content-Type': 'application/json'}

        # Se for order_id (ORDE_*), consulta em /orders primeiro.
        url = f"{base}/orders/{charge_id}" if charge_id.upper().startswith("ORDE") else f"{base}/charges/{charge_id}"
        resp, _ = _pb_request_with_refresh(
            fs,
            g.user_id,
            "GET",
            url,
            headers=headers,
            timeout=20,
        )
        if resp is None:
            return jsonify({'error': 'pagbank_not_connected'}), 400
        if resp.status_code >= 400 and not charge_id.upper().startswith("ORDE"):
            # fallback: tenta /orders/{id} caso venha um id de order.
            resp_alt, _ = _pb_request_with_refresh(
                fs,
                g.user_id,
                "GET",
                f"{base}/orders/{charge_id}",
                headers=headers,
                timeout=20,
            )
            if resp_alt is not None and resp_alt.status_code < 400:
                resp = resp_alt
        if resp.status_code >= 400:
            return jsonify({'error': f'pb_error_{resp.status_code}', 'details': resp.text[:300]}), 502

        data = resp.json() or {}
        order_status = str(data.get('status') or "").strip().upper()

        charge_status = ""
        charge_id_resp = None
        if isinstance(data.get('charges'), list) and data.get('charges'):
            try:
                c0 = (data.get('charges')[0] or {})
                charge_status = str(c0.get('status') or "").strip().upper()
                charge_id_resp = c0.get('id') or c0.get('charge_id') or c0.get('code')
                if not charge_status:
                    pm_resp = c0.get('payment_response')
                    if isinstance(pm_resp, dict):
                        charge_status = str(pm_resp.get('status') or "").strip().upper()
            except Exception:
                charge_status = ""
                charge_id_resp = None

        status_raw = charge_status or order_status
        paid = status_raw in ('PAID', 'COMPLETED')

        return jsonify(
            {
                'id': data.get('id') or charge_id_resp or charge_id,
                'status': status_raw,
                'order_status': order_status or None,
                'charge_status': charge_status or None,
                'paid': paid,
                'environment': (os.getenv('PAGBANK_ENV') or 'sandbox').lower(),
            }
        ), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# --- Integrações: Mercado Pago ---
_MP_FINAL_PAYMENT_STATUSES = frozenset({'approved', 'rejected', 'cancelled', 'refunded', 'charged_back'})
_MP_REAUTH_STATUS = 'reauthorization_required'


def _mp_public_key(mp_data):
    """Prefer the key returned by OAuth and fall back to the platform key."""
    if isinstance(mp_data, dict):
        stored_key = str(mp_data.get('public_key') or '').strip()
        if stored_key:
            return stored_key
    return str(os.getenv('MERCADOPAGO_PUBLIC_KEY') or '').strip()


def _mp_error_details(response):
    try:
        payload = response.json() or {}
        message = payload.get('message') or payload.get('error')
        causes = payload.get('cause') or payload.get('causes') or []
        if not message and isinstance(causes, list) and causes:
            cause = causes[0] if isinstance(causes[0], dict) else {}
            message = cause.get('description') or cause.get('code')
        if message:
            return str(message)[:300]
    except Exception:
        pass
    return str(getattr(response, 'text', '') or 'Falha na comunicação com o Mercado Pago')[:300]


def _mp_requires_reauthorization(mp_data):
    return str((mp_data or {}).get('connection_status') or '').strip().lower() == _MP_REAUTH_STATUS


def _mp_connection_update(status, error_code=''):
    return {
        'connection_status': status,
        'connection_error_code': error_code,
        'connection_checked_at': datetime.now(timezone.utc).isoformat(),
    }


def _mp_mark_reauthorization_if_current(fs_owner, attempted_data, error_code):
    """Mark an account stale only if another worker did not rotate its token."""
    latest = fs_owner.get_user_mp_data(force_refresh=True) or {}
    attempted_access = str((attempted_data or {}).get('access_token') or '')
    attempted_refresh = str((attempted_data or {}).get('refresh_token') or '')
    latest_access = str(latest.get('access_token') or '')
    latest_refresh = str(latest.get('refresh_token') or '')
    if latest_access != attempted_access or latest_refresh != attempted_refresh:
        return latest

    fs_owner.save_user_mp_data(_mp_connection_update(_MP_REAUTH_STATUS, error_code))
    return None


def _mp_reconnect_response():
    return jsonify({
        'error': 'mp_reconnect_required',
        'details': 'A autorização do Mercado Pago expirou. Reconecte a conta em Integrações no PDV.',
    }), 409


def _mp_refresh_access_token(fs_owner, mp_data):
    refresh_token = str((mp_data or {}).get('refresh_token') or '').strip()
    client_id = str(os.getenv('MERCADOPAGO_CLIENT_ID') or '').strip()
    client_secret = str(os.getenv('MERCADOPAGO_CLIENT_SECRET') or '').strip()
    if not refresh_token or not client_id or not client_secret:
        return None

    response = requests.post(
        'https://api.mercadopago.com/oauth/token',
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        data={
            'grant_type': 'refresh_token',
            'client_id': client_id,
            'client_secret': client_secret,
            'refresh_token': refresh_token,
        },
        timeout=30,
    )
    if response.status_code >= 400:
        details = _mp_error_details(response)
        app.logger.warning('Mercado Pago OAuth refresh falhou: HTTP %s - %s', response.status_code, details)
        # Another Gunicorn worker may have refreshed the same single-use token.
        # If Firestore already has a new pair, use it instead of forcing reconnect.
        concurrent_refresh = _mp_mark_reauthorization_if_current(
            fs_owner,
            mp_data,
            'oauth_refresh_rejected',
        )
        return concurrent_refresh

    refreshed = response.json() or {}
    if not refreshed.get('access_token'):
        return None
    refreshed['refreshed_at'] = datetime.now(timezone.utc).isoformat()
    refreshed.update(_mp_connection_update('connected'))
    if not fs_owner.save_user_mp_data(refreshed):
        app.logger.error('Mercado Pago OAuth renovado, mas não foi possível persistir o novo token.')
    merged = dict(mp_data or {})
    merged.update(refreshed)
    return merged


def _mp_request(fs_owner, mp_data, method, url, *, headers=None, **kwargs):
    """Call Mercado Pago once and transparently renew an expired OAuth token."""
    current_mp = dict(mp_data or {})
    request_headers = dict(headers or {})
    request_headers['Authorization'] = f"Bearer {current_mp.get('access_token') or ''}"
    response = requests.request(method, url, headers=request_headers, **kwargs)
    if response.status_code != 401:
        return response, current_mp

    # Bypass the short user-doc cache before consuming a refresh token. This
    # also picks up credentials rotated by another worker/request.
    latest = fs_owner.get_user_mp_data(force_refresh=True) or {}
    if (
        latest.get('access_token') != current_mp.get('access_token')
        or latest.get('refresh_token') != current_mp.get('refresh_token')
    ):
        current_mp = latest
        request_headers['Authorization'] = f"Bearer {current_mp.get('access_token') or ''}"
        response = requests.request(method, url, headers=request_headers, **kwargs)
        if response.status_code != 401:
            return response, current_mp

    refreshed = _mp_refresh_access_token(fs_owner, current_mp)
    if not refreshed:
        return response, current_mp
    request_headers['Authorization'] = f"Bearer {refreshed.get('access_token')}"
    response = requests.request(method, url, headers=request_headers, **kwargs)
    if response.status_code == 401:
        replacement = _mp_mark_reauthorization_if_current(
            fs_owner,
            refreshed,
            'access_token_rejected',
        )
        if replacement:
            refreshed = replacement
            request_headers['Authorization'] = f"Bearer {refreshed.get('access_token') or ''}"
            response = requests.request(method, url, headers=request_headers, **kwargs)
    return response, refreshed


def _mp_sync_payment_status(payment_id, payment_doc=None):
    """Fetch the authoritative MP status and mirror transitions to Firestore."""
    fs_generic = FirestoreService(user_id=None)
    doc = payment_doc or fs_generic.get_mp_payment(payment_id)
    if not doc or not doc.get('userId'):
        return doc

    current_status = str(doc.get('status') or '').lower()
    if current_status in _MP_FINAL_PAYMENT_STATUSES:
        return doc

    owner_id = str(doc.get('userId'))
    fs_owner = FirestoreService(user_id=owner_id)
    mp = fs_owner.get_user_mp_data() or {}
    if not mp.get('access_token'):
        return doc

    response, _ = _mp_request(
        fs_owner,
        mp,
        'GET',
        f'https://api.mercadopago.com/v1/payments/{payment_id}',
        timeout=20,
    )
    if response.status_code >= 400:
        app.logger.warning('Consulta Mercado Pago %s falhou: HTTP %s - %s', payment_id, response.status_code, _mp_error_details(response))
        return doc

    body = response.json() or {}
    updates = {
        'status': body.get('status'),
        'status_detail': body.get('status_detail'),
        'transaction_amount': body.get('transaction_amount'),
        'payment_method_id': body.get('payment_method_id'),
        'date_approved': body.get('date_approved'),
    }
    changed = any(doc.get(key) != value for key, value in updates.items() if value is not None)
    if changed:
        fs_generic.update_mp_payment(payment_id, {key: value for key, value in updates.items() if value is not None})

    new_status = str(body.get('status') or '').lower()
    order_id = doc.get('orderId')
    if new_status == 'approved' and current_status != 'approved' and order_id:
        fs_owner.update_order_fields(order_id, {'status': 'paid', 'paymentStatus': 'approved'})

    merged = dict(doc)
    merged.update({key: value for key, value in updates.items() if value is not None})
    return merged


@app.route('/integrations/mercado-pago/config', methods=['GET'])
@token_required
def get_mercadopago_config():
    try:
        cfg = {
            "client_id": os.getenv("MERCADOPAGO_CLIENT_ID", ""),
            "public_redirect_uri": os.getenv("MERCADOPAGO_PUBLIC_REDIRECT_URI") or os.getenv("MERCADOPAGO_AUTH_REDIRECT_URI") or "",
            "redirect_port": int(os.getenv("MERCADOPAGO_REDIRECT_PORT", "8765")),
            "redirect_path": os.getenv("MERCADOPAGO_REDIRECT_PATH", "/mercado-pago/callback"),
            "prefer_local": (os.getenv("MERCADOPAGO_PREFER_LOCAL_LOOPBACK") or os.getenv("MERCADOPAGO_PREFER_LOCAL") or "").lower() not in ("0", "false", "no"),
            "public_key": os.getenv("MERCADOPAGO_PUBLIC_KEY", ""),
        }
        return jsonify(cfg), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/public/mercado-pago/public-key/<string:owner_id>', methods=['GET'])
def public_mp_key(owner_id):
    fs = FirestoreService(user_id=None)
    user_doc = fs.get_user_doc_by_id(owner_id)
    mp = (user_doc or {}).get('mercado_pago') or {}
    key = _mp_public_key(mp)
    if not key:
        return jsonify({"error": "not_found"}), 404
    return jsonify({"public_key": key}), 200

# --- Mercado Pago (público) ---
@app.route('/public/mercado-pago/config/<string:owner_id>', methods=['GET'])
def get_public_mp_config(owner_id):
    """Config pública para o cardápio: indica se o dono conectou MP e retorna flags e public_key para o Brick."""
    try:
        fs = FirestoreService(user_id=owner_id)
        mp = fs.get_user_mp_data() or {}
        mp_connected = bool(mp.get('access_token')) and not _mp_requires_reauthorization(mp)
        mp_pix_enabled = bool(fs.get_mp_pix_enabled())
        public_key = _mp_public_key(mp)
        return jsonify({
            'mp_connected': mp_connected,
            'mp_pix_enabled': bool(mp_connected and mp_pix_enabled),
            'card_enabled': bool(mp_connected and public_key),
            'requires_reconnect': _mp_requires_reauthorization(mp),
            'public_key': public_key,
        }), 200
    except Exception as e:
        return jsonify({'mp_connected': False, 'mp_pix_enabled': False, 'card_enabled': False, 'requires_reconnect': False, 'public_key': '', 'error': str(e)}), 200

    # --- Endpoints de Perguntas (Questions) ---
@app.route('/questions', methods=['GET'])
@token_required
def get_questions_endpoint():
    try:
        fs = FirestoreService(user_id=g.user_id)
        questions = fs.get_questions()
        if questions is None:
            questions = []
        return jsonify(questions), 200
    except Exception as exc:
        app.logger.error(f"Erro interno em GET /questions: {str(exc)}")
        return jsonify([]), 200

# --- Payment Methods Settings ---
@app.route('/payment-methods', methods=['GET'])
@token_required
def get_payment_methods_enabled_endpoint():
    try:
        fs = FirestoreService(user_id=g.user_id)
        methods = fs.get_payment_methods_enabled() or []
        mp_pix_enabled = fs.get_mp_pix_enabled()
        return jsonify({"methods": methods, "mp_pix_enabled": bool(mp_pix_enabled)}), 200
    except Exception as e:
        return jsonify({
            "methods": ["DINHEIRO", "PIX", "DEBITO", "CREDITO", "FIADO"],
            "mp_pix_enabled": False
        }), 200

@app.route('/payment-methods', methods=['POST'])
@token_required
def save_payment_methods_enabled_endpoint():
    data = request.get_json() or {}
    methods = data.get('methods')
    if not isinstance(methods, list):
        return jsonify({"error": "Campo 'methods' deve ser uma lista."}), 400
    fs = FirestoreService(user_id=g.user_id)
    ok = fs.save_payment_methods_enabled(methods)
    mp_pix_enabled = bool(data.get('mp_pix_enabled', False))
    ok2 = fs.save_mp_pix_enabled(mp_pix_enabled)
    if ok and ok2:
        return jsonify({"message": "Formas de pagamento atualizadas"}), 200
    return jsonify({"error": "Falha ao salvar"}), 500

# --- Mercado Pago: criar pagamento PIX dinâmico ---
@app.route('/integrations/mercado-pago/pix', methods=['POST'])
@token_required
def create_mercadopago_pix_payment():
    """Cria um pagamento PIX dinâmico no Mercado Pago e retorna os dados do QR."""
    try:
        data = request.get_json() or {}
        amount = float(data.get('amount') or 0)
        description = data.get('description') or 'PDV - Pagamento PIX'
        payer = data.get('payer') or {}

        if amount <= 0:
            return jsonify({"error": "Valor inválido"}), 400

        fs = FirestoreService(user_id=g.user_id)
        mp = fs.get_user_mp_data() or {}
        access_token = mp.get('access_token')
        if not access_token:
            return jsonify({"error": "Conta do Mercado Pago não conectada"}), 400
        if _mp_requires_reauthorization(mp):
            return _mp_reconnect_response()

        url = 'https://api.mercadopago.com/v1/payments'
        idem_key = data.get('idempotency_key') or str(uuid.uuid4())
        headers = {
            'Content-Type': 'application/json',
            'X-Idempotency-Key': idem_key,
        }

        device_id = data.get('device_id') or data.get('deviceId')
        if device_id:
            headers['X-meli-session-id'] = str(device_id)
            headers['X-Device-Id'] = str(device_id)

        payer_payload = {}
        if isinstance(payer, dict):
            email = payer.get('email')
            if isinstance(email, str) and email.strip():
                payer_payload['email'] = email.strip()
            for key in ('first_name', 'last_name'):
                val = payer.get(key) or (payer.get('firstName') if key == 'first_name' else payer.get('lastName'))
                if isinstance(val, str) and val.strip():
                    payer_payload[key] = val.strip()
            ident = payer.get('identification')
            if isinstance(ident, dict):
                itype = ident.get('type')
                inum = ident.get('number')
                if itype and inum:
                    payer_payload['identification'] = {'type': str(itype), 'number': str(inum)}

        if 'email' not in payer_payload:
            payer_payload['email'] = 'guest@example.com'

        try:
            fs_pub = FirestoreService(user_id=None)
            est = fs_pub.get_public_establishment_info(g.user_id) or {}
            desc_name = (est.get('tradeName') or est.get('corporateName') or 'SMARTPOINT')
            desc_name = re.sub(r'[^A-Za-z0-9 ]+', '', str(desc_name).upper())[:22]
        except Exception:
            desc_name = None

        payload = {
            'transaction_amount': round(float(amount), 2),
            'description': description,
            'payment_method_id': 'pix',
            'payer': payer_payload,
            'external_reference': f"{g.user_id}:{idem_key}",
            'metadata': {'userId': g.user_id}
        }
        if desc_name:
            payload['statement_descriptor'] = desc_name

        resp, _ = _mp_request(fs, mp, 'POST', url, headers=headers, json=payload, timeout=30)
        if resp.status_code >= 400:
            if resp.status_code == 401:
                return _mp_reconnect_response()
            details = _mp_error_details(resp)
            app.logger.warning('PIX Mercado Pago do PDV falhou: HTTP %s - %s', resp.status_code, details)
            return jsonify({"error": "Não foi possível gerar o PIX.", "details": details}), 502

        body = resp.json() or {}
        poi = (body.get('point_of_interaction') or {}).get('transaction_data') or {}

        try:
            mp_id = body.get('id')
            fs.init_mp_payment(mp_id, {
                'transaction_amount': body.get('transaction_amount'),
                'status': body.get('status'),
                'status_detail': body.get('status_detail'),
                'description': description,
                'idempotency_key': idem_key,
                'external_reference': body.get('external_reference') or payload.get('external_reference'),
            })
        except Exception:
            pass

        result = {
            'id': body.get('id'),
            'status': body.get('status'),
            'status_detail': body.get('status_detail'),
            'qr_code': poi.get('qr_code'),
            'qr_code_base64': poi.get('qr_code_base64'),
            'ticket_url': poi.get('ticket_url'),
        }
        return jsonify(result), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- Mercado Pago: fluxo público (PIX por pedido) ---
@app.route('/public/mercado-pago/pix/<string:order_id>', methods=['POST'])
def create_public_mp_pix(order_id):
    """Cria um pagamento PIX para um pedido público (cardápio)."""
    try:
        body = request.get_json(silent=True) or {}
        # Descobre pedido e loja
        fs_generic = FirestoreService(user_id=None)
        order = fs_generic.get_order_by_id(order_id)
        if not order:
            return jsonify({'error': 'order_not_found'}), 404
        owner_id = order.get('ownerId')
        amount = float(order.get('total') or 0)
        if amount <= 0 or not owner_id:
            return jsonify({'error': 'invalid_order'}), 400

        fs_owner = FirestoreService(user_id=owner_id)
        mp = fs_owner.get_user_mp_data() or {}
        access_token = mp.get('access_token')
        if not access_token:
            return jsonify({'error': 'mp_not_connected'}), 400
        if _mp_requires_reauthorization(mp):
            return _mp_reconnect_response()

        url = 'https://api.mercadopago.com/v1/payments'
        # Reabrir o pagamento do mesmo pedido não deve criar cobranças duplicadas.
        idem_key = str(uuid.uuid5(uuid.NAMESPACE_URL, f'smartpoint:mercado-pago:pix:{owner_id}:{order_id}'))
        headers = {
            'Content-Type': 'application/json',
            'X-Idempotency-Key': idem_key,
        }
        payer = body.get('payer') or {}
        payer_payload = {}
        if isinstance(payer, dict):
            email = payer.get('email')
            if isinstance(email, str) and email.strip():
                payer_payload['email'] = email.strip()
            fn = payer.get('first_name') or payer.get('firstName')
            ln = payer.get('last_name') or payer.get('lastName')
            if isinstance(fn, str) and fn.strip():
                payer_payload['first_name'] = fn.strip()
            if isinstance(ln, str) and ln.strip():
                payer_payload['last_name'] = ln.strip()
            ident = payer.get('identification')
            if isinstance(ident, dict):
                t = ident.get('type'); n = ident.get('number')
                if t and n:
                    payer_payload['identification'] = {'type': str(t), 'number': str(n)}
            # Optional phone from body
            phone = payer.get('phone')
            if isinstance(phone, dict):
                ac = phone.get('area_code'); num = phone.get('number')
                if ac and num:
                    payer_payload['phone'] = {'area_code': str(ac), 'number': str(num)}
        # SERVER-SIDE FALLBACK: derive names from order.customerName when missing
        try:
            if 'first_name' not in payer_payload or 'last_name' not in payer_payload:
                full_name = str(order.get('customerName') or '').strip()
                if full_name:
                    parts = full_name.split()
                    if 'first_name' not in payer_payload and parts:
                        payer_payload['first_name'] = parts[0]
                    if 'last_name' not in payer_payload:
                        payer_payload['last_name'] = ' '.join(parts[1:]) or parts[0]
        except Exception:
            pass
        # additional_info.items from order
        add_items = []
        try:
            for it in (order.get('items') or []):
                add_items.append({
                    'id': str(it.get('id') or ''),
                    'title': str(it.get('name') or ''),
                    'description': str(it.get('name') or ''),
                    'category_id': str(it.get('category_id') or 'others'),
                    'quantity': int(it.get('quantity') or 1),
                    'unit_price': float(it.get('price') or 0.0),
                })
        except Exception:
            add_items = []

        # additional_info.payer (reforço para diagnóstico do MP)
        add_payer = {}
        try:
            if 'first_name' in payer_payload:
                add_payer['first_name'] = payer_payload.get('first_name')
            if 'last_name' in payer_payload:
                add_payer['last_name'] = payer_payload.get('last_name')
            # fallback do nome do pedido
            if 'first_name' not in add_payer or 'last_name' not in add_payer:
                full_name = str(order.get('customerName') or '').strip()
                if full_name:
                    parts = full_name.split()
                    if 'first_name' not in add_payer and parts:
                        add_payer['first_name'] = parts[0]
                    if 'last_name' not in add_payer:
                        add_payer['last_name'] = ' '.join(parts[1:]) or parts[0]
        except Exception:
            add_payer = {}

        # Statement descriptor from establishment name
        statement_descriptor = None
        try:
            est = fs_generic.get_public_establishment_info(owner_id) or {}
            name = (est.get('tradeName') or est.get('corporateName') or 'SMARTPOINT')
            name = re.sub(r'[^A-Za-z0-9 ]+', '', str(name).upper())[:22]
            if name:
                statement_descriptor = name
        except Exception:
            pass

        # shipments.receiver_address from order/address
        receiver_address = {}
        try:
            addr_str = str(order.get('address') or '').strip()
            if addr_str:
                receiver_address['street_name'] = addr_str
                # Try extract zip code (CEP) 00000-000 or 00000000
                m = re.search(r"(\d{5}-?\d{3})", addr_str)
                if m:
                    receiver_address['zip_code'] = m.group(1).replace('-', '')
            # Fallback phone from order
            if 'phone' not in payer_payload or not isinstance(payer_payload.get('phone'), dict):
                phone_digits = re.sub(r"\D", "", str(order.get('phone') or ''))
                if len(phone_digits) >= 10:
                    payer_payload['phone'] = {
                        'area_code': phone_digits[:2],
                        'number': phone_digits[2:]
                    }
        except Exception:
            pass

        # Merge receiver_address passed from front if present
        try:
            ra = body.get('receiver_address')
            if isinstance(ra, dict):
                receiver_address.update({k: v for k, v in ra.items() if v})
        except Exception:
            pass

        # Ensure payer carries first/last name even if built via add_payer
        final_payer = dict(payer_payload or {})
        try:
            if 'first_name' not in final_payer and add_payer.get('first_name'):
                final_payer['first_name'] = add_payer['first_name']
            if 'last_name' not in final_payer and add_payer.get('last_name'):
                final_payer['last_name'] = add_payer['last_name']
        except Exception:
            pass
        if not final_payer.get('email'):
            order_email = str(order.get('payerEmail') or order.get('customerEmail') or '').strip()
            final_payer['email'] = order_email or f'cliente-{str(owner_id)[:12]}@example.test'

        payload = {
            'transaction_amount': round(amount, 2),
            'description': f'PDV - Pedido {order_id}',
            'payment_method_id': 'pix',
            'payer': final_payer,
            'external_reference': str(order_id),
            'metadata': {'orderId': str(order_id), 'ownerId': str(owner_id)},
            'notification_url': os.getenv('MERCADOPAGO_NOTIFICATION_URL', 'http://127.0.0.1:5000/webhooks/mercado-pago'),
            'additional_info': {
                **({'items': add_items} if add_items else {}),
                **({'payer': add_payer} if add_payer else {}),
                **({'shipments': {'receiver_address': receiver_address}} if receiver_address else {})
            },
        }
        if statement_descriptor:
            payload['statement_descriptor'] = statement_descriptor
        # Optional: Device ID header from frontend
        device_id = body.get('device_id') or body.get('deviceId')
        if device_id:
            headers['X-meli-session-id'] = str(device_id)
        resp, _ = _mp_request(fs_owner, mp, 'POST', url, headers=headers, json=payload, timeout=30)
        if resp.status_code >= 400:
            if resp.status_code == 401:
                return _mp_reconnect_response()
            details = _mp_error_details(resp)
            app.logger.warning('PIX Mercado Pago do pedido %s falhou: HTTP %s - %s', order_id, resp.status_code, details)
            return jsonify({'error': 'Não foi possível gerar o PIX.', 'details': details}), 502
        data = resp.json() or {}
        poi = (data.get('point_of_interaction') or {}).get('transaction_data') or {}
        payment_id = data.get('id')
        # Inicializa doc de pagamento
        try:
            fs_owner.init_mp_payment(payment_id, {
                'userId': owner_id,
                'orderId': order_id,
                'status': data.get('status'),
                'status_detail': data.get('status_detail'),
                'amount': amount,
                'method': 'pix',
                'idempotency_key': idem_key,
                'external_reference': payload.get('external_reference'),
            })
            fs_owner.update_order_fields(order_id, {
                'paymentMethod': 'MERCADO_PAGO_PIX',
                'paymentStatus': data.get('status'),
                'mpPaymentId': str(payment_id),
            })
        except Exception:
            pass
        return jsonify({
            'id': payment_id,
            'status': data.get('status'),
            'status_detail': data.get('status_detail'),
            'qr_code': poi.get('qr_code'),
            'qr_code_base64': poi.get('qr_code_base64'),
            'qr_base64': poi.get('qr_code_base64'),
            'ticket_url': poi.get('ticket_url'),
        }), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/public/mercado-pago/payment-status/<string:payment_id>', methods=['GET'])
def public_mp_payment_status(payment_id):
    """Consulta status do pagamento salvo em mp_payments (sem autenticação)."""
    try:
        fs = FirestoreService(user_id=None)
        doc = fs.get_mp_payment(payment_id)
        if not doc:
            return jsonify({'error': 'not_found'}), 404
        doc = _mp_sync_payment_status(payment_id, doc) or doc
        # Serializa timestamps
        if isinstance(doc.get('createdAt'), datetime):
            doc['createdAt'] = doc['createdAt'].isoformat()
        if isinstance(doc.get('updatedAt'), datetime):
            doc['updatedAt'] = doc['updatedAt'].isoformat()
        # Retorna apenas campos úteis ao público
        public_fields = {
            'id': doc.get('id'),
            'status': doc.get('status'),
            'status_detail': doc.get('status_detail'),
            'orderId': doc.get('orderId'),
            'updatedAt': doc.get('updatedAt'),
        }
        return jsonify(public_fields), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# --- Mercado Pago: Checkout Transparente (Cartão) público ---
@app.route('/public/mercado-pago/card-pay', methods=['POST'])
def public_mp_card_pay():
    """Recebe os dados do Brick (token do cartão) e cria o pagamento para o pedido."""
    try:
        body = request.get_json(force=True) or {}
        order_id = str(body.get('orderId') or '')
        owner_id = str(body.get('ownerId') or '')
        token = body.get('token')
        payment_method_id = body.get('payment_method_id')
        issuer_id = body.get('issuer_id')
        try:
            installments = max(1, min(int(body.get('installments') or 1), 24))
        except (TypeError, ValueError):
            return jsonify({'error': 'invalid_installments'}), 400
        payer = body.get('payer') or {}
        device_id = body.get('device_id') or body.get('deviceId')
        if not order_id or not owner_id or not token or not payment_method_id:
            return jsonify({'error': 'missing_fields'}), 400

        fs_generic = FirestoreService(user_id=None)
        order = fs_generic.get_order_by_id(order_id)
        if not order or order.get('ownerId') != owner_id:
            return jsonify({'error': 'order_not_found'}), 404
        amount = float(order.get('total') or 0)
        if amount <= 0:
            return jsonify({'error': 'invalid_amount'}), 400

        fs_owner = FirestoreService(user_id=owner_id)
        mp = fs_owner.get_user_mp_data() or {}
        access_token = mp.get('access_token')
        if not access_token:
            return jsonify({'error': 'mp_not_connected'}), 400
        if _mp_requires_reauthorization(mp):
            return _mp_reconnect_response()

        url = 'https://api.mercadopago.com/v1/payments'
        token_fingerprint = hashlib.sha256(str(token).encode('utf-8')).hexdigest()
        idem_key = str(uuid.uuid5(
            uuid.NAMESPACE_URL,
            f'smartpoint:mercado-pago:card:{owner_id}:{order_id}:{token_fingerprint}',
        ))
        headers = {
            'Content-Type': 'application/json',
            'X-Idempotency-Key': idem_key,
        }
        if device_id:
            headers['X-meli-session-id'] = str(device_id)
        # additional_info.items from order
        add_items = []
        try:
            for it in (order.get('items') or []):
                add_items.append({
                    'id': str(it.get('id') or ''),
                    'title': str(it.get('name') or ''),
                    'description': str(it.get('name') or ''),
                    'category_id': str(it.get('category_id') or 'others'),
                    'quantity': int(it.get('quantity') or 1),
                    'unit_price': float(it.get('price') or 0.0),
                })
        except Exception:
            add_items = []

        # Statement descriptor
        statement_descriptor = None
        try:
            est = fs_generic.get_public_establishment_info(owner_id) or {}
            name = (est.get('tradeName') or est.get('corporateName') or 'SMARTPOINT')
            name = re.sub(r'[^A-Za-z0-9 ]+', '', str(name).upper())[:22]
            if name:
                statement_descriptor = name
        except Exception:
            pass
        # Build payer payload with server-side fallbacks
        payer_payload = {}
        try:
            if isinstance(payer, dict):
                em = _clean_payment_text(payer.get('email'), 254).lower()
                if em and em.count('@') == 1 and ' ' not in em:
                    payer_payload['email'] = em
                fn = payer.get('first_name') or payer.get('firstName')
                ln = payer.get('last_name') or payer.get('lastName')
                if _clean_payment_text(fn, 100):
                    payer_payload['first_name'] = _clean_payment_text(fn, 100)
                if _clean_payment_text(ln, 100):
                    payer_payload['last_name'] = _clean_payment_text(ln, 100)
                ident = payer.get('identification')
                if isinstance(ident, dict):
                    ident_type = _clean_payment_text(ident.get('type'), 10).upper()
                    ident_number = _only_digits(str(ident.get('number') or ''))
                    if ident_type in ('CPF', 'CNPJ') and len(ident_number) in (11, 14):
                        payer_payload['identification'] = {'type': ident_type, 'number': ident_number}
                phone = payer.get('phone')
                if isinstance(phone, dict):
                    area_code = _only_digits(str(phone.get('area_code') or ''))[:2]
                    number = _only_digits(str(phone.get('number') or ''))[:9]
                    if len(area_code) == 2 and len(number) in (8, 9):
                        payer_payload['phone'] = {'area_code': area_code, 'number': number}
        except Exception:
            pass
        # Fallback from order.customerName
        try:
            if 'first_name' not in payer_payload or 'last_name' not in payer_payload:
                full_name = str(order.get('customerName') or '').strip()
                if full_name:
                    parts = full_name.split()
                    if 'first_name' not in payer_payload and parts:
                        payer_payload['first_name'] = parts[0]
                    if 'last_name' not in payer_payload:
                        payer_payload['last_name'] = ' '.join(parts[1:]) or parts[0]
        except Exception:
            pass
        if not payer_payload.get('email'):
            payer_payload['email'] = str(order.get('payerEmail') or order.get('customerEmail') or '').strip()
        if not payer_payload.get('email'):
            return jsonify({'error': 'payer_email_required', 'details': 'Informe um e-mail válido para pagar com cartão.'}), 400
        if not payer_payload.get('identification'):
            order_cpf = _only_digits(str(order.get('payerCpf') or ''))
            if len(order_cpf) == 11:
                payer_payload['identification'] = {'type': 'CPF', 'number': order_cpf}
        if not payer_payload.get('phone'):
            order_phone = _only_digits(str(order.get('phone') or ''))
            if order_phone.startswith('55') and len(order_phone) in (12, 13):
                order_phone = order_phone[2:]
            if len(order_phone) in (10, 11):
                payer_payload['phone'] = {
                    'area_code': order_phone[:2],
                    'number': order_phone[2:],
                }

        receiver_address = _mp_receiver_address(body, order)
        additional_payer = {
            key: payer_payload[key]
            for key in ('first_name', 'last_name', 'phone')
            if payer_payload.get(key)
        }
        if receiver_address:
            payer_address = {
                key: receiver_address[key]
                for key in ('zip_code', 'street_name', 'street_number')
                if receiver_address.get(key)
            }
            if payer_address:
                additional_payer['address'] = payer_address
        payer_api_payload = dict(payer_payload)
        payer_api_payload.pop('phone', None)

        payload = {
            'transaction_amount': round(amount, 2),
            'token': token,
            'description': f'PDV - Pedido {order_id}',
            'installments': installments,
            'payment_method_id': payment_method_id,
            'three_d_secure_mode': 'optional',
            'payer': payer_api_payload,
            'external_reference': str(order_id),
            'metadata': {'orderId': str(order_id), 'ownerId': str(owner_id)},
            'notification_url': os.getenv('MERCADOPAGO_NOTIFICATION_URL', 'http://127.0.0.1:5000/webhooks/mercado-pago'),
            'additional_info': {
                **({'items': add_items} if add_items else {}),
                **({'payer': additional_payer} if additional_payer else {}),
                **({'shipments': {'receiver_address': receiver_address}} if receiver_address else {}),
            },
        }
        if statement_descriptor:
            payload['statement_descriptor'] = statement_descriptor
        if issuer_id:
            payload['issuer_id'] = issuer_id
        resp, _ = _mp_request(fs_owner, mp, 'POST', url, headers=headers, json=payload, timeout=40)
        if resp.status_code >= 400:
            if resp.status_code == 401:
                return _mp_reconnect_response()
            details = _mp_error_details(resp)
            app.logger.warning('Cartão Mercado Pago do pedido %s falhou: HTTP %s - %s', order_id, resp.status_code, details)
            return jsonify({'error': 'Pagamento não autorizado pelo Mercado Pago.', 'details': details}), 502
        data = resp.json() or {}
        payment_id = data.get('id')
        app.logger.info(
            'Cartão Mercado Pago pedido=%s payment=%s status=%s detail=%s device_id=%s payer_id=%s phone=%s address=%s',
            order_id,
            payment_id,
            data.get('status'),
            data.get('status_detail'),
            bool(device_id),
            bool(payer_payload.get('identification')),
            bool(payer_payload.get('phone')),
            bool(receiver_address),
        )
        # Persistência básica
        try:
            fs_owner.init_mp_payment(payment_id, {
                'userId': owner_id,
                'orderId': order_id,
                'status': data.get('status'),
                'status_detail': data.get('status_detail'),
                'amount': amount,
                'method': 'card',
                'idempotency_key': idem_key,
                'external_reference': payload.get('external_reference'),
            })
            fs_owner.update_order_fields(order_id, {
                'paymentMethod': 'MERCADO_PAGO_CARD',
                'paymentStatus': data.get('status'),
                'mpPaymentId': str(payment_id),
            })
            # Aprovação imediata
            if str(data.get('status')) == 'approved':
                fs_owner.update_order_fields(order_id, {'status': 'paid'})
        except Exception:
            pass
        three_ds = data.get('three_ds_info') if isinstance(data.get('three_ds_info'), dict) else {}
        return jsonify({
            'id': payment_id,
            'status': data.get('status'),
            'status_detail': data.get('status_detail'),
            'three_ds_info': {
                'external_resource_url': three_ds.get('external_resource_url'),
                'creq': three_ds.get('creq'),
            } if three_ds else None,
        }), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Mercado Pago Webhook (pagamentos)
@app.route('/webhooks/mercado-pago', methods=['POST'])
def mercadopago_webhook():
    try:
        # MP can send either JSON or form-encoded
        payment_id = None
        payload = {}
        try:
            payload = request.get_json(force=True, silent=True) or {}
        except Exception:
            payload = {}
        if isinstance(payload, dict):
            # Newer format
            data = payload.get('data') or {}
            payment_id = data.get('id') or payload.get('id')
        # Fallback to args
        if not payment_id:
            payment_id = request.args.get('id')
        if not payment_id:
            return jsonify({"status": "ignored"}), 200

        # Get owner/user and token from stored doc
        fs_generic = FirestoreService(user_id=None)
        doc = fs_generic.get_mp_payment(payment_id)
        if not doc or not doc.get('userId'):
            # Unknown payment id to our system
            return jsonify({"status": "unknown_payment"}), 200
        _mp_sync_payment_status(payment_id, doc)
        return jsonify({"status": "ok"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Consultar status de um PIX (para polling do app desktop)
@app.route('/integrations/mercado-pago/pix/<payment_id>', methods=['GET'])
@token_required
def get_mp_pix_status(payment_id):
    try:
        fs = FirestoreService(user_id=None)
        doc = fs.get_mp_payment(payment_id)
        if not doc or doc.get('userId') != g.user_id:
            return jsonify({"error": "not_found"}), 404
        doc = _mp_sync_payment_status(payment_id, doc) or doc
        # Serialize timestamps
        if isinstance(doc.get('createdAt'), datetime):
            doc['createdAt'] = doc['createdAt'].isoformat()
        if isinstance(doc.get('updatedAt'), datetime):
            doc['updatedAt'] = doc['updatedAt'].isoformat()
        return jsonify(doc), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- Stripe: Checkout & Webhook ---
@app.route('/integrations/stripe/checkout', methods=['POST'])
@token_required
def stripe_create_checkout():
    try:
        if stripe is None:
            return jsonify({'error': 'stripe_library_missing'}), 500
        secret = os.getenv('STRIPE_SECRET_KEY')
        price_id = (request.get_json(silent=True) or {}).get('price_id') or os.getenv('STRIPE_PRICE_ID')
        success_url = os.getenv('STRIPE_SUCCESS_URL', 'https://example.test/sucesso')
        cancel_url = os.getenv('STRIPE_CANCEL_URL', 'https://example.test/cancelado')
        if not secret or not price_id:
            return jsonify({'error': 'missing_stripe_config'}), 400
        stripe.api_key = secret

        # Optionally attach email if present
        customer_email = None
        try:
            fs = FirestoreService(user_id=g.user_id)
            user_doc = fs.get_user_doc() or {}
            customer_email = user_doc.get('email')
        except Exception:
            pass

        session = stripe.checkout.Session.create(
            mode='subscription',
            line_items=[{'price': price_id, 'quantity': 1}],
            success_url=f"{success_url}?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=cancel_url,
            client_reference_id=g.user_id,
            metadata={'userId': g.user_id},
            subscription_data={'metadata': {'userId': g.user_id}},
            customer_email=customer_email
        )
        return jsonify({'url': session.url}), 200
    except Exception as e:
        return jsonify({'error': 'stripe_error', 'details': str(e)}), 500

@app.route('/integrations/stripe/checkout-url', methods=['GET'])
def stripe_checkout_via_url():
    try:
        if stripe is None:
            return jsonify({'error': 'stripe_library_missing'}), 500
        token = request.args.get('token')
        if not token:
            return jsonify({'error': 'missing_token'}), 401
        try:
            ensure_firebase()
            decoded = auth.verify_id_token(token)
            uid = decoded['uid']
        except Exception as e:
            return jsonify({'error': 'invalid_token', 'details': str(e)}), 401

        secret = os.getenv('STRIPE_SECRET_KEY')
        price_id = os.getenv('STRIPE_PRICE_ID')
        success_url = os.getenv('STRIPE_SUCCESS_URL', 'https://example.test/sucesso')
        cancel_url = os.getenv('STRIPE_CANCEL_URL', 'https://example.test/cancelado')
        if not secret or not price_id:
            return jsonify({'error': 'missing_stripe_config'}), 400
        stripe.api_key = secret

        customer_email = None
        try:
            fs = FirestoreService(user_id=uid)
            user_doc = fs.get_user_doc() or {}
            customer_email = user_doc.get('email')
        except Exception:
            pass

        session = stripe.checkout.Session.create(
            mode='subscription',
            line_items=[{'price': price_id, 'quantity': 1}],
            success_url=f"{success_url}?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=cancel_url,
            client_reference_id=uid,
            metadata={'userId': uid},
            subscription_data={'metadata': {'userId': uid}},
            customer_email=customer_email
        )
        return redirect(session.url, code=303)
    except Exception as e:
        return jsonify({'error': 'stripe_error', 'details': str(e)}), 500

@app.route('/webhooks/stripe', methods=['POST'])
def stripe_webhook():
    try:
        if stripe is None:
            return ('', 200)
        payload = request.get_data(as_text=True)
        sig_header = request.headers.get('Stripe-Signature')
        endpoint_secret = os.getenv('STRIPE_WEBHOOK_SECRET')
        event = None
        if endpoint_secret:
            try:
                event = stripe.Webhook.construct_event(
                    payload=payload, sig_header=sig_header, secret=endpoint_secret
                )
            except Exception as e:
                return ('invalid signature', 400)
        else:
            event = json.loads(payload)

        def _set_user_paid_until(uid: str, dt_utc: datetime, extra: dict | None = None):
            fs = FirestoreService(user_id=uid)
            doc_ref = fs.db.collection('users').document(uid)
            data = {'pdvActiveUntil': dt_utc, 'hasPaidPlan': True, 'updatedAt': datetime.now(timezone.utc)}
            if extra:
                data.update(extra)
            doc_ref.set(data, merge=True)

        obj = event.get('data', {}).get('object', {}) if isinstance(event, dict) else event['data']['object']
        etype = event.get('type') if isinstance(event, dict) else event['type']

        if etype == 'checkout.session.completed':
            uid = obj.get('client_reference_id') or (obj.get('metadata') or {}).get('userId')
            sub_id = obj.get('subscription')
            customer_id = obj.get('customer')
            paid_until = None
            # Tenta obter o período atual da assinatura; se falhar, usa +30 dias
            try:
                if sub_id:
                    secret = os.getenv('STRIPE_SECRET_KEY')
                    stripe.api_key = secret
                    sub = stripe.Subscription.retrieve(sub_id)
                    # Fallback para metadata se uid não veio no session
                    if not uid:
                        try:
                            uid = (sub.get('metadata') or {}).get('userId') or uid
                        except Exception:
                            pass
                    cpe = sub.get('current_period_end')
                    if cpe:
                        paid_until = datetime.fromtimestamp(int(cpe), tz=timezone.utc)
            except Exception:
                paid_until = None
            if not paid_until:
                # Fallback pragmático: 30 dias a partir de agora
                paid_until = datetime.now(timezone.utc) + timedelta(days=30)
            if uid:
                # Sempre grava o mapeamento stripe no user
                extra = {'stripe': {'subscription_id': sub_id, 'customer_id': customer_id, 'status': 'active'}}
                _set_user_paid_until(uid, paid_until, extra)
        elif etype == 'invoice.payment_succeeded':
            sub_id = obj.get('subscription')
            customer_id = obj.get('customer')
            lines = (obj.get('lines') or {}).get('data') or []
            paid_until = None
            try:
                if lines:
                    period = (lines[0].get('period') or {})
                    end_ts = period.get('end')
                    if end_ts:
                        paid_until = datetime.fromtimestamp(int(end_ts), tz=timezone.utc)
            except Exception:
                pass
            # Fallback: se não obter o período, usa +30 dias
            if not paid_until:
                paid_until = datetime.now(timezone.utc) + timedelta(days=30)
            # Find user by subscription id mapping; se não achar, tenta via Subscription.metadata
            uid = None
            try:
                fs = FirestoreService(user_id=None)
                q = fs.db.collection('users').where('stripe.subscription_id', '==', sub_id).limit(1).stream()
                for d in q:
                    uid = d.id
                    break
            except Exception:
                uid = None
            if not uid:
                try:
                    secret = os.getenv('STRIPE_SECRET_KEY')
                    stripe.api_key = secret
                    sub = stripe.Subscription.retrieve(sub_id)
                    uid = (sub.get('metadata') or {}).get('userId')
                except Exception:
                    uid = None
            if uid:
                _set_user_paid_until(uid, paid_until, {'stripe': {'subscription_id': sub_id, 'customer_id': customer_id, 'status': 'active'}})
        elif etype in ('customer.subscription.deleted', 'invoice.payment_failed'):
            # Optionally mark as not paid going forward. Do not unset pdvActiveUntil retroactively.
            try:
                sub_id = obj.get('subscription') or obj.get('id')
                fs = FirestoreService(user_id=None)
                q = fs.db.collection('users').where('stripe.subscription_id', '==', sub_id).limit(1).stream()
                for d in q:
                    uid = d.id
                    fs.db.collection('users').document(uid).set({'stripe': {'status': 'canceled'}}, merge=True)
                    break
            except Exception:
                pass

        return ('', 200)
    except Exception:
        return ('', 200)

@app.route('/questions', methods=['POST'])
@token_required
def create_question_endpoint():
    data = request.get_json() or {}
    if 'name' not in data or not str(data.get('name')).strip():
        return jsonify({"error": "O nome da pergunta é obrigatório"}), 400
    # Novo: valida options se presente
    if 'options' in data and not isinstance(data['options'], list):
        return jsonify({"error": "Options deve ser uma lista"}), 400
    fs = FirestoreService(user_id=g.user_id)
    saved = fs.save_question(data)
    if saved:
        return jsonify(saved), 201
    return jsonify({"error": "Falha ao salvar a pergunta"}), 500

@app.route('/questions/<string:question_id>', methods=['PUT'])
@token_required
def update_question_endpoint(question_id):
    data = request.get_json() or {}
    if not data:
        return jsonify({"error": "Dados para atualização ausentes"}), 400
    # Novo: valida options se presente
    if 'options' in data and not isinstance(data['options'], list):
        return jsonify({"error": "Options deve ser uma lista"}), 400
    fs = FirestoreService(user_id=g.user_id)
    ok = fs.update_question(question_id, data)
    if ok:
        return jsonify({"message": "Pergunta atualizada", "id": question_id}), 200
    return jsonify({"error": "Falha ao atualizar a pergunta ou permissão negada"}), 403

@app.route('/questions/<string:question_id>', methods=['DELETE'])
@token_required
def delete_question_endpoint(question_id):
    fs = FirestoreService(user_id=g.user_id)
    ok = fs.delete_question(question_id)
    if ok:
        return '', 204
    return jsonify({"error": "Falha ao excluir a pergunta ou permissão negada"}), 403

@app.route("/users/<uid>/check", methods=["GET"])
@token_required
def check_user(uid):
    try:
        if uid != request.uid:
            return jsonify({"error": "Acesso negado"}), 403

        fs = FirestoreService(user_id=uid)
        user_ref = fs.db.collection("users").document(uid)
        user_doc = user_ref.get()

        # Se o usuário ainda não existir → cria estrutura base
        if not user_doc.exists:
            # 1️⃣ Documento "users"
            user_ref.set({
                "uid": uid,
                "email": request.user_email,
                "name": request.user_name or "",
                "role": "pdv",
                "createdAt": datetime.utcnow(),
            })

            # 2️⃣ Documento "establishments"
            fs.db.collection("establishments").document(uid).set({
                "ownerId": uid,
                "tradeName": "",
                "corporateName": "",
                "cnpj": "",
                "phone": "",
                "address": "",
                "pixKey": "",
                "pixName": "",
                "pixCity": "",
                "banner": "",
                "bannerUrl": "",
                "logo": "",
                "eventMode": False,
                "updatedAt": datetime.utcnow(),
            })

            # 3️⃣ Documento "catalog_settings"
            fs.db.collection("catalog_settings").document(uid).set({
                "ownerId": uid,
                "urlname": "",
                "paymentMethods": ["Dinheiro", "Cartão de Crédito", "Cartão de Débito", "Pix"],
                "values": {
                    "delivery": True,
                    "deliveryFee": 0,
                    "pickup": True,
                    "minOrder": 0,
                    "prepTime": "15-30 min",
                },
                "colors": {
                    "headerColor": "#FFFFFF",
                    "buttonColor": "#0080FF",
                    "textColor": "#000000",
                },
                "customCss": "",
                "hours": {},
                "updatedAt": datetime.utcnow(),
            })

            return jsonify({
                "exists": False,
                "message": "Novo usuário — estrutura base criada"
            }), 200

        # Se o usuário já existir
        else:
            return jsonify({
                "exists": True,
                "message": "Usuário já cadastrado"
            }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ----------------------------------------------------------------------
# [POST] Salva as informações reais após o mini tutorial
# Atualiza establishments e catalog_settings
# ----------------------------------------------------------------------
@app.route("/users/<uid>/setup", methods=["POST"])
@token_required
def setup_user(uid):
    """
    Exemplo de body esperado:
    {
      "tradeName": "SmartPoint PDV",
      "corporateName": "SmartPoint",
      "cnpj": "00.000.000/0000-00",
      "phone": "(99) 12345-6789",
      "address": "Rua Exemplo, 123",
      "pixKey": "pix@example.test",
      "pixName": "Loja Exemplo",
      "pixCity": "Cidade Exemplo",
      "category": "Lanchonete",
      "catalog_name": "bomdia",
      "colors": {
        "headerColor": "#FFFFFF",
        "buttonColor": "#0080FF",
        "textColor": "#000000"
      }
    }
    """
    try:
        if uid != request.uid:
            return jsonify({"error": "Acesso negado"}), 403

        data = request.get_json(force=True)

        # Atualiza "establishments"
        fs = FirestoreService(user_id=uid)
        fs.db.collection("establishments").document(uid).set({
            "tradeName": data.get("tradeName", ""),
            "corporateName": data.get("corporateName", ""),
            "cnpj": data.get("cnpj", ""),
            "phone": data.get("phone", ""),
            "address": data.get("address", ""),
            "pixKey": data.get("pixKey", ""),
            "pixName": data.get("pixName", ""),
            "pixCity": data.get("pixCity", ""),
            "category": data.get("category", ""),
            "updatedAt": datetime.utcnow()
        }, merge=True)

        # Atualiza "catalog_settings"
        fs.db.collection("catalog_settings").document(uid).set({
            "urlname": data.get("catalog_name", ""),
            "colors": data.get("colors", {}),
            "updatedAt": datetime.utcnow()
        }, merge=True)

        return jsonify({"success": True, "message": "Configuração inicial salva com sucesso"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- Trial de 7 dias (Users) ---
def _ensure_user_trial(user_id: str):
    fs = FirestoreService(user_id=user_id)
    doc_ref = fs.db.collection('users').document(user_id)
    snap = doc_ref.get()
    now = datetime.now(timezone.utc)
    if not snap.exists:
        doc_ref.set({
            'createdAt': now,
            'pdvTrialStartAt': now,
            'pdvActiveUntil': now + timedelta(days=7),
        }, merge=True)
        return True
    data = snap.to_dict() or {}
    to_update = {}
    if 'pdvTrialStartAt' not in data:
        to_update['pdvTrialStartAt'] = now
    if 'pdvActiveUntil' not in data:
        to_update['pdvActiveUntil'] = now + timedelta(days=7)
    if to_update:
        doc_ref.set(to_update, merge=True)
        return True
    return False

@app.route('/users/init-trial', methods=['POST'])
@token_required
def init_user_trial():
    try:
        changed = _ensure_user_trial(g.user_id)
        return jsonify({'initialized': changed}), 200
    except Exception as e:
        return jsonify({'error': 'failed_to_init_trial', 'details': str(e)}), 500

@app.route('/trial/status', methods=['GET'])
@token_required
def trial_status():
    try:
        _ensure_user_trial(g.user_id)
        fs = FirestoreService(user_id=g.user_id)
        snap = fs.db.collection('users').document(g.user_id).get()
        if not snap.exists:
            return jsonify({'active': False, 'days_left': 0}), 200
        data = snap.to_dict() or {}
        active_until = data.get('pdvActiveUntil')
        au = None
        if isinstance(active_until, datetime):
            au = active_until if active_until.tzinfo else active_until.replace(tzinfo=timezone.utc)
        elif isinstance(active_until, (int, float)):
            ts = float(active_until)
            if ts > 1e12:
                ts = ts/1000.0
            au = datetime.fromtimestamp(ts, tz=timezone.utc)
        elif isinstance(active_until, str):
            s = active_until.strip()
            if s.endswith('Z'):
                s = s[:-1] + '+00:00'
            try:
                au = datetime.fromisoformat(s)
                if au and not au.tzinfo:
                    au = au.replace(tzinfo=timezone.utc)
            except Exception:
                au = None
        now = datetime.now(timezone.utc)
        if not au:
            return jsonify({'active': False, 'days_left': 0}), 200
        secs = (au - now).total_seconds()
        days_left = int((secs + 86399)//86400) if secs > 0 else 0
        return jsonify({'active': secs >= 0, 'days_left': days_left, 'active_until': au.isoformat()}), 200
    except Exception as e:
        return jsonify({'error': 'failed_to_get_status', 'details': str(e)}), 500

@app.route('/devices/register-token', methods=['POST'])
@token_required
def register_device_token():
    try:
        payload = request.get_json(silent=True) or {}
        token = (payload.get('token') or '').strip()
        platform = (payload.get('platform') or 'ios').strip().lower()

        if not token:
            return jsonify({'error': 'missing token'}), 400

        fs = FirestoreService(user_id=g.user_id)
        ok = fs.save_device_token(token=token, platform=platform)

        if ok:
            return ('', 204)

        return jsonify({'error': 'failed_to_save'}), 500

    except Exception as e:
        app.logger.error(f'/devices/register-token error: {e}')
        return jsonify({'error': 'server_error'}), 500

def _serialize(obj: Any) -> Any:
    """Converte datetime (e estruturas) para JSON-safe."""
    if isinstance(obj, datetime):
        return obj.astimezone(timezone.utc).isoformat()
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize(v) for v in obj]
    return obj

def sanitize_user_me_doc(user_doc: Dict[str, Any]) -> Dict[str, Any]:
    """
    Remove segredos (tokens) e dados enormes.
    Devolve um doc enxuto e seguro pro app.
    """
    doc = dict(user_doc or {})

    # Campos de perfil que você quer expor pro app
    allowed_top = {
        "name",
        "phone",
        "role",                 # OK retornar (somente leitura)
        "address",
        "addresses",
        "lastDeviceToken",
        "lastPlatform",
        "payment_methods_enabled",
        "stockSettings",

        # Status não-secreto (apenas leitura)
        "hasPaidPlan",
        "pdvActiveUntil",
        "pdvTrialStartAt",
        "createdAt",
        "updatedAt",
    }

    safe: Dict[str, Any] = {k: doc.get(k) for k in allowed_top if k in doc}

    # -------- integrações (resumo seguro) --------
    integrations: Dict[str, Any] = {}

    # Mercado Pago: só o que é seguro/público
    mp = doc.get("mercado_pago") if isinstance(doc.get("mercado_pago"), dict) else {}
    mp_public_key = mp.get("public_key")
    mp_user_id = mp.get("user_id")
    mp_connected = (bool(mp_public_key) or bool(mp_user_id)) and not _mp_requires_reauthorization(mp)

    integrations["mercado_pago"] = {
        "connected": mp_connected,
        "public_key": mp_public_key,   # pode expor (é pra tokenização)
        "user_id": mp_user_id,         # opcional, se você usa
        "live_mode": mp.get("live_mode"),
        "mp_pix_enabled": mp.get("mp_pix_enabled"),
        "connection_status": mp.get("connection_status"),
    }

    # Stripe: também só resumo
    st = doc.get("stripe") if isinstance(doc.get("stripe"), dict) else {}
    integrations["stripe"] = {
        "connected": bool(st.get("subscription_id") or st.get("customer_id")),
        "status": st.get("status"),
        "subscription_id": st.get("subscription_id"),  # opcional
        "customer_id": st.get("customer_id"),          # opcional
    }

    # PagBank: resumo
    pb = doc.get("pagbank") if isinstance(doc.get("pagbank"), dict) else {}
    integrations["pagbank"] = {
        "connected": bool(pb.get("access_token") or pb.get("refresh_token") or pb.get("account") or pb.get("token_type")),
    }

    safe["integrations"] = integrations

    # Garante JSON-safe (timestamps etc.)
    return _serialize(safe)

# -------- endpoint --------

@app.route('/users/me', methods=['GET'])
@token_required
def get_current_user_doc():
    """Retorna um documento SANITIZADO do usuário atual (sem tokens)."""
    fs = FirestoreService(user_id=g.user_id)
    user_doc = fs.get_user_doc() or {}
    safe = sanitize_user_me_doc(user_doc)
    return jsonify(safe), 200

ALLOWED_USER_FIELDS = {
    "name",
    "phone",
    "address",
    "addresses",
    "lastDeviceToken",
    "lastPlatform",
    "payment_methods_enabled",
    "stockSettings",
}

def sanitize_user_me_payload(data: dict) -> dict:
    # whitelist top-level
    safe = {k: data[k] for k in data.keys() if k in ALLOWED_USER_FIELDS}

    # opcional: saneamento leve de address
    if "address" in safe and isinstance(safe["address"], dict):
        addr_allowed = {"bairro", "city", "line1", "state", "zip"}
        safe["address"] = {k: safe["address"].get(k) for k in addr_allowed if k in safe["address"]}

    # opcional: saneamento leve de addresses (array)
    if "addresses" in safe and isinstance(safe["addresses"], list):
        cleaned = []
        for item in safe["addresses"]:
            if not isinstance(item, dict):
                continue
            obj = {
                "id": item.get("id"),          # ok manter, mas não confie pra permissão
                "label": item.get("label"),
                "createdAt": item.get("createdAt"),  # se quiser, melhor setar no backend
                "address": item.get("address") if isinstance(item.get("address"), dict) else {},
            }
            # limpa address dentro do array
            addr_allowed = {"bairro", "city", "line1", "state", "zip"}
            obj["address"] = {k: obj["address"].get(k) for k in addr_allowed if k in obj["address"]}
            cleaned.append(obj)
        safe["addresses"] = cleaned

    # saneamento de configuração de estoque
    if "stockSettings" in safe:
        raw = safe.get("stockSettings")
        if not isinstance(raw, dict):
            safe.pop("stockSettings", None)
        else:
            safe["stockSettings"] = {
                "enabled": bool(raw.get("enabled", True)),
                "blockOnInsufficient": bool(raw.get("blockOnInsufficient", True)),
                "allowNegativeStock": bool(raw.get("allowNegativeStock", False)),
            }
            if safe["stockSettings"]["allowNegativeStock"]:
                safe["stockSettings"]["blockOnInsufficient"] = False

    return safe

@app.route('/users/me', methods=['POST'])
@token_required
def save_current_user_doc():
    data = request.get_json() or {}
    if not isinstance(data, dict):
        return jsonify({"error": "Dados inválidos"}), 400

    safe_data = sanitize_user_me_payload(data)

    fs = FirestoreService(user_id=g.user_id)
    ok = fs.save_user_doc(safe_data, merge=True)

    if ok:
        return jsonify({"message": "Usuário salvo com sucesso"}), 200
    return jsonify({"error": "Falha ao salvar usuário"}), 500

def send_verification_code_email(email, code):
    msg = EmailMessage()
    msg["Subject"] = "Seu código de verificação"
    msg["From"] = SMTP_USER
    msg["To"] = email

    # fallback texto simples (obrigatório)
    msg.set_content(
        f"Seu código de verificação é: {code}\n\n"
        "Este código expira em 10 minutos.\n"
        "SmartPoint PDV"
    )

    # HTML bonito
    html = f"""
    <!DOCTYPE html>
    <html>
      <body style="margin:0;padding:0;background-color:#f4f6f8;font-family:Arial,Helvetica,sans-serif;">
        <table width="100%" cellpadding="0" cellspacing="0">
          <tr>
            <td align="center" style="padding:40px 0;">
              <table width="480" cellpadding="0" cellspacing="0"
                     style="background:#ffffff;border-radius:10px;box-shadow:0 4px 12px rgba(0,0,0,0.08);padding:32px;">

                <tr>
                  <td align="center" style="padding-bottom:20px;">
                    <h2 style="margin:0;color:#0a5cff;">SmartPoint PDV</h2>
                  </td>
                </tr>

                <tr>
                  <td style="color:#333333;font-size:15px;padding-bottom:16px;">
                    Olá,<br><br>
                    Use o código abaixo para verificar sua conta:
                  </td>
                </tr>

                <tr>
                  <td align="center" style="padding:20px 0;">
                    <div style="
                      font-size:32px;
                      letter-spacing:6px;
                      font-weight:bold;
                      color:#0a5cff;
                      background:#f0f5ff;
                      padding:16px 24px;
                      border-radius:8px;
                      display:inline-block;
                    ">
                      {code}
                    </div>
                  </td>
                </tr>

                <tr>
                  <td style="color:#77777;font-size:14px;padding-top:10px;">
                    Este código expira em <strong>10 minutos</strong>.
                  </td>
                </tr>

                <tr>
                  <td style="color:#999999;font-size:12px;padding-top:24px;border-top:1px solid #eeeeee;">
                    Se você não solicitou este código, pode ignorar este email.
                  </td>
                </tr>

              </table>

              <div style="font-size:11px;color:#aaaaaa;margin-top:16px;">
                © SmartPoint PDV
              </div>
            </td>
          </tr>
        </table>
      </body>
    </html>
    """

    msg.add_alternative(html, subtype="html")

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)

def _hash_code(email, code):
    data = f"{email}:{code}:{VERIFICATION_CODE_SECRET}".encode("utf-8")
    return hashlib.sha256(data).hexdigest()

@app.route('/auth/request-verification-code', methods=['POST'])
def request_verification_code():
    try:
        payload = request.get_json(silent=True) or {}
        email = (payload.get("email") or "").strip().lower()
        if not email:
            return jsonify({"error": "missing_email"}), 400

        ip = request.headers.get("X-Forwarded-For", request.remote_addr) or "unknown"
        key = f"{ip}:{email}"
        now = int(time.time())

        last = COOLDOWNS.get(key)
        if last and now - last < 60:
            return jsonify({"error": "cooldown"}), 429

        code = f"{random.randint(0, 999999):06d}"

        VERIFICATIONS[email] = {
            "hash": _hash_code(email, code),
            "expires_at": now + 600,
            "attempts": 0
        }

        COOLDOWNS[key] = now

        send_verification_code_email(email, code)
        return ("", 204)

    except Exception as e:
        return jsonify({
            "error": "internal_error",
            "detail": repr(e)
        }), 500

@app.route('/auth/verify-code', methods=['POST'])
def verify_code():
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    code = (payload.get("code") or "").strip()

    if not email or not code:
        return jsonify({"error": "missing_fields"}), 400

    rec = VERIFICATIONS.get(email)
    if not rec:
        return jsonify({"error": "invalid_code"}), 400

    now = int(time.time())

    if now > rec["expires_at"]:
        VERIFICATIONS.pop(email, None)
        return jsonify({"error": "code_expired"}), 400

    if rec["attempts"] >= 5:
        return jsonify({"error": "too_many_attempts"}), 429

    incoming = _hash_code(email, code)
    if not hmac.compare_digest(incoming, rec["hash"]):
        rec["attempts"] += 1
        return jsonify({
            "error": "invalid_code",
            "attempts_remaining": 5 - rec["attempts"]
        }), 400

    VERIFICATIONS.pop(email, None)
    return ("", 204)

# --- Bloco de Execução Principal ---

if __name__ == '__main__':
    app.run(host="127.0.0.1", port=5000, debug=False)
