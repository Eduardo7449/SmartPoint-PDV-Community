import threading
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from urllib.parse import urlparse, parse_qs

import customtkinter as ctk

from auth_utils import load_user_data, save_user_data
from mercado_pago_oauth import MercadoPagoOAuth, OAuthResult
from pagbank_oauth import PagBankOAuth
import os
import json
import requests
from datetime import datetime, timezone

# Prefer project ID from env; fallback to app default
FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", "")


def _to_firestore_value(val):
    """Convert Python value to Firestore REST typed value."""
    if val is None:
        return {"nullValue": None}
    if isinstance(val, bool):
        return {"booleanValue": val}
    if isinstance(val, int) and not isinstance(val, bool):
        return {"integerValue": str(val)}
    if isinstance(val, float):
        return {"doubleValue": float(val)}
    if isinstance(val, str):
        return {"stringValue": val}
    if isinstance(val, list):
        return {"arrayValue": {"values": [
            _to_firestore_value(v) for v in val
        ]}}
    if isinstance(val, dict):
        return {"mapValue": {"fields": {
            str(k): _to_firestore_value(v) for k, v in val.items()
        }}}
    # Fallback: store as string
    try:
        return {"stringValue": json.dumps(val, ensure_ascii=False)}
    except Exception:
        return {"stringValue": str(val)}


def _from_firestore_value(typed):
    """Convert Firestore REST typed value to Python value."""
    if not isinstance(typed, dict):
        return typed
    if "nullValue" in typed:
        return None
    if "booleanValue" in typed:
        return bool(typed["booleanValue"])
    if "integerValue" in typed:
        try:
            return int(typed["integerValue"])
        except Exception:
            return int(str(typed["integerValue"]))
    if "doubleValue" in typed:
        return float(typed["doubleValue"])
    if "stringValue" in typed:
        return typed["stringValue"]
    if "arrayValue" in typed:
        vals = typed["arrayValue"].get("values") or []
        return [_from_firestore_value(v) for v in vals]
    if "mapValue" in typed:
        fields = typed["mapValue"].get("fields") or {}
        return {k: _from_firestore_value(v) for k, v in fields.items()}
    return typed


def _get_user_doc(user_id: str, id_token: str):
    url = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/users/{user_id}"
    headers = {"Authorization": f"Bearer {id_token}", "Content-Type": "application/json"}
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass
    return None


def _patch_user_fields(user_id: str, id_token: str, fields: dict):
    """Patch specific fields in user doc via Firestore REST."""
    url = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/users/{user_id}"
    headers = {"Authorization": f"Bearer {id_token}", "Content-Type": "application/json"}
    body = {"fields": fields}
    # Build updateMask from provided fields' top-level keys
    mask = ",".join(fields.keys())
    try:
        resp = requests.patch(f"{url}?updateMask.fieldPaths={mask}", headers=headers, data=json.dumps(body))
        return resp.status_code in (200, 201)
    except Exception:
        return False


def _clear_local_mp_field():
    """Remove o campo 'mercado_pago' do user_data.json se existir."""
    try:
        user = load_user_data() or {}
        if "mercado_pago" in user:
            user.pop("mercado_pago", None)
            save_user_data(user)
    except Exception:
        pass


def _clear_local_pb_field():
    """Remove o campo 'pagbank' do user_data.json se existir."""
    try:
        user = load_user_data() or {}
        if "pagbank" in user:
            user.pop("pagbank", None)
            save_user_data(user)
    except Exception:
        pass


class IntegrationsPanel(ctk.CTkFrame):
    def __init__(self, master, api_client=None, pdv_main=None):
        super().__init__(master, fg_color="#FFFFFF")
        self.api_client = api_client
        self.pdv_main = pdv_main

        self._oauth_current = None
        self._oauth_result = None  # usado pelo polling para concluir no main thread

        self._mp_status_var = tk.StringVar(value="Desconectado")
        self._mp_detail_var = tk.StringVar(value="")

        self._mp_auth_url = ""
        self._mp_connect_btn: ttk.Button | None = None
        self._mp_disconnect_btn: ttk.Button | None = None
        self._mp_paste_btn: ttk.Button | None = None
        self._mp_copy_url_btn: ttk.Button | None = None

        # PagBank controls
        self._pb_status_var = tk.StringVar(value="Desconectado")
        self._pb_detail_var = tk.StringVar(value="")
        self._pb_auth_url = ""
        self._pb_oauth_state = ""
        self._pb_connect_btn: ttk.Button | None = None
        self._pb_disconnect_btn: ttk.Button | None = None
        self._pb_paste_btn: ttk.Button | None = None
        self._pb_copy_url_btn: ttk.Button | None = None
        self._pb_token_btn: ttk.Button | None = None

        self._build_ui()
        self._load_initial_state()

    def _build_ui(self):
        title = ctk.CTkLabel(
            self,
            text="Integrações",
            font=("Montserrat", 16, "bold"),
            text_color="#111827",
        )
        title.pack(anchor="w", padx=16, pady=(16, 8))

        section_mp = ctk.CTkFrame(self, fg_color="#FFFFFF")
        section_mp.pack(fill="x", padx=16, pady=12)

        ctk.CTkLabel(section_mp, text="Mercado Pago", font=("Montserrat", 13, "bold"),
                     text_color="#111827").grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(section_mp, text="Conecte sua conta do Mercado Pago.", font=("Montserrat", 10),
                     text_color="#374151").grid(row=1, column=0, sticky="w", pady=(2, 10))

        status_frame = ctk.CTkFrame(section_mp, fg_color="#FFFFFF")
        status_frame.grid(row=2, column=0, sticky="w")
        ctk.CTkLabel(status_frame, text="Status:", font=("Montserrat", 10, "bold"),
                     text_color="#111827").pack(side="left")
        ctk.CTkLabel(status_frame, textvariable=self._mp_status_var, font=("Montserrat", 10),
                     text_color="#111827").pack(side="left", padx=(6, 0))

        ctk.CTkLabel(section_mp, textvariable=self._mp_detail_var, font=("Montserrat", 9),
                     text_color="#6B7280").grid(row=3, column=0, sticky="w", pady=(2, 2))

        buttons = ctk.CTkFrame(section_mp, fg_color="#FFFFFF")
        buttons.grid(row=4, column=0, sticky="w", pady=(4, 0))
        self._mp_connect_btn = ctk.CTkButton(buttons, text="Conectar conta Mercado Pago",
                                             command=self._connect_mp_async)
        self._mp_connect_btn.pack(side="left")
        self._mp_disconnect_btn = ctk.CTkButton(buttons, text="Desconectar", command=self._disconnect_mp)
        self._mp_disconnect_btn.pack(side="left", padx=(8, 0))
        self._mp_paste_btn = ctk.CTkButton(buttons, text="Colar URL do callback", command=self._paste_mp_callback)
        self._mp_paste_btn.pack(side="left", padx=(8, 0))
        self._mp_paste_btn.configure(state="disabled")
        self._mp_copy_url_btn = ctk.CTkButton(buttons, text="Copiar link de autorização",
                                              command=self._copy_mp_authorize_url)
        self._mp_copy_url_btn.pack(side="left", padx=(8, 0))
        self._mp_copy_url_btn.configure(state="disabled")

        # PagBank section
        section_pb = ctk.CTkFrame(self, fg_color="#FFFFFF")
        section_pb.pack(fill="x", padx=16, pady=12)

        ctk.CTkLabel(section_pb, text="PagBank (PagSeguro)", font=("Montserrat", 13, "bold"),
                     text_color="#111827").grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(section_pb, text="Conecte sua conta do PagBank.", font=("Montserrat", 10),
                     text_color="#374151").grid(row=1, column=0, sticky="w", pady=(2, 10))

        status_frame_pb = ctk.CTkFrame(section_pb, fg_color="#FFFFFF")
        status_frame_pb.grid(row=2, column=0, sticky="w")
        ctk.CTkLabel(status_frame_pb, text="Status:", font=("Montserrat", 10, "bold"),
                     text_color="#111827").pack(side="left")
        ctk.CTkLabel(status_frame_pb, textvariable=self._pb_status_var, font=("Montserrat", 10),
                     text_color="#111827").pack(side="left", padx=(6, 0))

        ctk.CTkLabel(section_pb, textvariable=self._pb_detail_var, font=("Montserrat", 9),
                     text_color="#6B7280").grid(row=3, column=0, sticky="w", pady=(2, 2))

        buttons_pb = ctk.CTkFrame(section_pb, fg_color="#FFFFFF")
        buttons_pb.grid(row=4, column=0, sticky="w", pady=(4, 0))
        self._pb_connect_btn = ctk.CTkButton(buttons_pb, text="Conectar conta PagBank",
                                             command=self._connect_pb_async)
        self._pb_connect_btn.pack(side="left")
        self._pb_disconnect_btn = ctk.CTkButton(buttons_pb, text="Desconectar", command=self._disconnect_pb)
        self._pb_disconnect_btn.pack(side="left", padx=(8, 0))
        self._pb_paste_btn = ctk.CTkButton(buttons_pb, text="Colar URL do callback",
                                           command=self._paste_pb_callback)
        self._pb_paste_btn.pack(side="left", padx=(8, 0))
        self._pb_paste_btn.configure(state="disabled")
        self._pb_copy_url_btn = ctk.CTkButton(buttons_pb, text="Copiar link de autorização",
                                              command=self._copy_pb_authorize_url)
        self._pb_copy_url_btn.pack(side="left", padx=(8, 0))
        self._pb_copy_url_btn.configure(state="disabled")
        # Sandbox quick path: informar token manualmente
        self._pb_token_btn = ctk.CTkButton(buttons_pb, text="Informar token sandbox",
                                           command=self._set_pb_sandbox_token)
        self._pb_token_btn.pack(side="left", padx=(8, 0))

    def _load_initial_state(self):
        # Prefer Firestore data for Mercado Pago
        try:
            user_obj = getattr(self.pdv_main, "user", None) or (load_user_data() or {})
            user_id = (user_obj or {}).get("userId") or (user_obj or {}).get("localId")
            id_token = (self.api_client.id_token if self.api_client else None) or (user_obj or {}).get("idToken")
            mp = {}
            pb = {}
            if user_id and id_token:
                doc = _get_user_doc(user_id, id_token)
                fields = (doc or {}).get("fields", {})
                if "mercado_pago" in fields:
                    mp = _from_firestore_value(fields.get("mercado_pago")) or {}
                if "pagbank" in fields:
                    pb = _from_firestore_value(fields.get("pagbank")) or {}
            needs_reconnect = str(mp.get("connection_status") or "").lower() == "reauthorization_required"
            if mp.get("access_token") and not needs_reconnect:
                self._mp_status_var.set("Conectado")
                name = mp.get("account", {}).get("nickname") or mp.get("account", {}).get("email") or "Conta vinculada"
                self._mp_detail_var.set(name)
                self._mp_connect_btn.configure(state="disabled")  # type: ignore
                self._mp_disconnect_btn.configure(state="normal")  # type: ignore
                self._mp_paste_btn.configure(state="disabled")  # type: ignore
            elif needs_reconnect:
                self._mp_status_var.set("Reconexão necessária")
                self._mp_detail_var.set("A autorização expirou. Conecte novamente.")
                self._mp_connect_btn.configure(state="normal")  # type: ignore
                self._mp_disconnect_btn.configure(state="normal")  # type: ignore
                self._mp_paste_btn.configure(state="disabled")  # type: ignore
            else:
                self._mp_status_var.set("Desconectado")
                self._mp_detail_var.set("")
                self._mp_connect_btn.configure(state="normal")  # type: ignore
                self._mp_disconnect_btn.configure(state="disabled")  # type: ignore
                self._mp_paste_btn.configure(state="disabled")  # type: ignore
            # Sempre garanta que o user_data.json não retenha credenciais locais
            _clear_local_mp_field()

            # PagBank state
            if pb.get("access_token"):
                self._pb_status_var.set("Conectado")
                # PagBank account payload can vary; try common fields
                name = pb.get("account", {}).get("name") or pb.get("account", {}).get("email") or "Conta vinculada"
                self._pb_detail_var.set(name)
                self._pb_connect_btn.configure(state="disabled")  # type: ignore
                self._pb_disconnect_btn.configure(state="normal")  # type: ignore
                self._pb_paste_btn.configure(state="disabled")  # type: ignore
            else:
                self._pb_status_var.set("Desconectado")
                self._pb_detail_var.set("")
                self._pb_connect_btn.configure(state="normal")  # type: ignore
                self._pb_disconnect_btn.configure(state="disabled")  # type: ignore
                self._pb_paste_btn.configure(state="disabled")  # type: ignore
            _clear_local_pb_field()
        except Exception:
            # Fallback to disconnected state
            self._mp_status_var.set("Desconectado")
            self._mp_detail_var.set("")
            try:
                self._mp_connect_btn.configure(state="normal")  # type: ignore
                self._mp_disconnect_btn.configure(state="disabled")  # type: ignore
                self._mp_paste_btn.configure(state="disabled")  # type: ignore
            except Exception:
                pass

    def _connect_mp_async(self):
        oauth = MercadoPagoOAuth()
        # Primeiro tenta buscar a config segura no backend
        try:
            if self.api_client:
                cfg = self.api_client.get_mp_oauth_config()
                if isinstance(cfg, dict):
                    oauth.apply_config(cfg)
        except Exception:
            pass
        if not oauth.is_configured():
            messagebox.showwarning(
                "Configuração necessária",
                "Configuração do Mercado Pago ausente. Configure no backend."
            )
            return

        self._mp_connect_btn.configure(state="disabled")  # type: ignore
        self._mp_detail_var.set("Abrindo navegador e aguardando autorização...")
        self.update_idletasks()

        self._oauth_current = oauth

        # Prepara PKCE e URL de autorização (para copiar/ou abrir via fluxo)
        try:
            if getattr(oauth, "_code_challenge", None) is None:
                oauth._generate_pkce()  # type: ignore[attr-defined]
            self._mp_auth_url = oauth.build_authorize_url()
            if self._mp_copy_url_btn:
                self._mp_copy_url_btn.configure(state="normal")  # type: ignore
        except Exception:
            self._mp_auth_url = ""

        # Mostra local aguardando callback e habilita colar URL manual
        try:
            self._mp_detail_var.set("Aguardando autorização no navegador...")
        except Exception:
            pass
        if self._mp_paste_btn:
            self._mp_paste_btn.configure(state="normal")  # type: ignore

        def worker():
            result = oauth.run_login_flow(timeout_sec=300, authorize_url=self._mp_auth_url, open_browser=True)
            # guarda para processamento no main thread
            self._oauth_result = result
            # também agenda a finalização na UI
            try:
                self.after(0, lambda: self._on_mp_oauth_result(result))
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()
        # fallback: polling do resultado para garantir conclusão na UI
        self._poll_oauth_result()

    def _connect_pb_async(self):
        oauth = PagBankOAuth()
        cfg = None
        try:
            if self.api_client:
                cfg = self.api_client.get_pagbank_oauth_config()
                if isinstance(cfg, dict):
                    oauth.apply_config(cfg)
        except Exception:
            pass
        if not oauth.is_configured():
            env_name = ""
            try:
                env_name = str((cfg or {}).get("environment") or "").strip().lower()
            except Exception:
                env_name = ""

            # Em sandbox, permite seguir só com token manual sem exigir OAuth app.
            if env_name in ("sandbox", ""):
                try:
                    self._pb_detail_var.set("OAuth ausente. Informe o token sandbox para conectar.")
                except Exception:
                    pass
                self._set_pb_sandbox_token()
                return

            messagebox.showwarning(
                "Configuração necessária",
                "Configuração do PagBank ausente. Defina PAGBANK_CLIENT_ID e PAGBANK_CLIENT_SECRET no backend."
            )
            return

        self._pb_connect_btn.configure(state="disabled")  # type: ignore
        self._pb_detail_var.set("Abrindo navegador e aguardando autorização...")
        self.update_idletasks()

        self._oauth_current = oauth
        try:
            if getattr(oauth, "_code_challenge", None) is None:
                oauth._generate_pkce()  # type: ignore[attr-defined]
            self._pb_oauth_state = oauth.generate_state()
            self._pb_auth_url = oauth.build_authorize_url(state=self._pb_oauth_state)
            if self._pb_copy_url_btn:
                self._pb_copy_url_btn.configure(state="normal")  # type: ignore
        except Exception:
            self._pb_oauth_state = ""
            self._pb_auth_url = ""

        self._pb_detail_var.set("Aguardando autorização no navegador...")
        if self._pb_paste_btn:
            self._pb_paste_btn.configure(state="normal")  # type: ignore

        def worker():
            result = oauth.run_login_flow(
                state=self._pb_oauth_state or "state-pdv",
                timeout_sec=300,
                authorize_url=self._pb_auth_url,
                open_browser=True,
            )
            try:
                self.after(0, lambda: self._on_pb_oauth_result(result))
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _on_mp_oauth_result(self, result):
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return

        if not result or not getattr(result, "success", False):
            error_text = (getattr(result, "error", None) or "")
            self._mp_connect_btn.configure(state="normal")  # type: ignore
            self._mp_detail_var.set("")
            messagebox.showerror("Falha na conexão", (error_text or "Erro desconhecido"))
            return

        # Persistência no Firestore
        user_obj = getattr(self.pdv_main, "user", None) or (load_user_data() or {})
        user_id = (user_obj or {}).get("userId") or (user_obj or {}).get("localId")
        id_token = (self.api_client.id_token if self.api_client else None) or (user_obj or {}).get("idToken")
        if not user_id or not id_token:
            self._mp_connect_btn.configure(state="normal")  # type: ignore
            self._mp_status_var.set("Desconectado")
            self._mp_detail_var.set("")
            messagebox.showerror(
                "Sessão inválida",
                "Não foi possível identificar sua sessão para salvar a conexão. Entre novamente no PDV e repita a autorização.",
            )
            return
        if user_id and id_token:
            connected_data = dict(result.data or {})
            connected_data.update({
                "connection_status": "connected",
                "connection_error_code": "",
                "connected_at": datetime.now(timezone.utc).isoformat(),
            })
            fields = {"mercado_pago": _to_firestore_value(connected_data)}
            ok = _patch_user_fields(user_id, id_token, fields)
            if not ok:
                self._mp_connect_btn.configure(state="normal")  # type: ignore
                self._mp_status_var.set("Desconectado")
                self._mp_detail_var.set("")
                messagebox.showerror(
                    "Falha ao salvar conexão",
                    "O Mercado Pago autorizou a conta, mas o PDV não conseguiu salvar as credenciais. Tente conectar novamente.",
                )
                return
            result.data = connected_data
        # Limpa qualquer cópia local
        _clear_local_mp_field()

        # UI conectada
        self._mp_status_var.set("Conectado")
        acc = (result.data or {}).get("account", {})
        name = acc.get("nickname") or acc.get("email") or "Conta vinculada"
        self._mp_detail_var.set(name)
        self._mp_disconnect_btn.configure(state="normal")  # type: ignore
        if self._mp_paste_btn:
            try:
                self._mp_paste_btn.configure(state="disabled")  # type: ignore
            except Exception:
                pass
        if self._mp_copy_url_btn:
            try:
                self._mp_copy_url_btn.configure(state="disabled")  # type: ignore
            except Exception:
                pass

    def _paste_mp_callback(self):
        pasted = simpledialog.askstring(
            "URL de callback",
            "Cole a URL completa de redirecionamento (contendo '?code=...'):\n\nEx.: https://example.test/mp-callback?code=...&state=..."
        )
        if not pasted:
            return
        try:
            parsed = urlparse(pasted)
            qs = parse_qs(parsed.query)
            code = (qs.get("code") or [None])[0]
            if not code:
                raise ValueError("URL sem parametro 'code'.")
            oauth = self._oauth_current or MercadoPagoOAuth()
            token_res = oauth.exchange_code_for_token(code)
            if not token_res.success:
                raise RuntimeError(token_res.error or "Falha ao trocar o codigo por token")
            access_token = token_res.data.get("access_token")
            account = oauth.get_account_info(access_token) if access_token else None
            final = OAuthResult(True, data={**token_res.data, "account": account or {}})
            self._on_mp_oauth_result(final)
        except Exception as e:
            messagebox.showerror("Falha na conexão", f"Não foi possível concluir com a URL informada: {e}")

    def _on_pb_oauth_result(self, result):
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return

        if not result or not getattr(result, "success", False):
            error_text = (getattr(result, "error", None) or "")
            self._pb_connect_btn.configure(state="normal")  # type: ignore
            self._pb_detail_var.set("")
            messagebox.showerror("Falha na conexão", (error_text or "Erro desconhecido"))
            return

        user_obj = getattr(self.pdv_main, "user", None) or (load_user_data() or {})
        user_id = (user_obj or {}).get("userId") or (user_obj or {}).get("localId")
        id_token = (self.api_client.id_token if self.api_client else None) or (user_obj or {}).get("idToken")
        if user_id and id_token:
            fields = {"pagbank": _to_firestore_value(result.data)}
            ok = _patch_user_fields(user_id, id_token, fields)
            if not ok:
                try:
                    messagebox.showwarning("Aviso", "Conexão feita, mas falhou ao salvar no Firestore.")
                except Exception:
                    pass
        _clear_local_pb_field()

        self._pb_status_var.set("Conectado")
        acc = (result.data or {}).get("account", {})
        name = acc.get("name") or acc.get("email") or "Conta vinculada"
        self._pb_detail_var.set(name)
        self._pb_disconnect_btn.configure(state="normal")  # type: ignore
        if self._pb_paste_btn:
            try:
                self._pb_paste_btn.configure(state="disabled")  # type: ignore
            except Exception:
                pass
        if self._pb_copy_url_btn:
            try:
                self._pb_copy_url_btn.configure(state="disabled")  # type: ignore
            except Exception:
                pass
        self._pb_auth_url = ""
        self._pb_oauth_state = ""

    def _disconnect_mp(self):
        # Limpa o campo em Firestore
        user_obj = getattr(self.pdv_main, "user", None) or (load_user_data() or {})
        user_id = (user_obj or {}).get("userId") or (user_obj or {}).get("localId")
        id_token = (self.api_client.id_token if self.api_client else None) or (user_obj or {}).get("idToken")
        if user_id and id_token:
            fields = {"mercado_pago": _to_firestore_value(None)}
            _patch_user_fields(user_id, id_token, fields)
        # E também remove do arquivo local
        _clear_local_mp_field()
        self._mp_status_var.set("Desconectado")
        self._mp_detail_var.set("")
        self._mp_connect_btn.configure(state="normal")  # type: ignore
        self._mp_disconnect_btn.configure(state="disabled")  # type: ignore
        if self._mp_paste_btn:
            try:
                self._mp_paste_btn.configure(state="disabled")  # type: ignore
            except Exception:
                pass
        if self._mp_copy_url_btn:
            try:
                self._mp_copy_url_btn.configure(state="disabled")  # type: ignore
            except Exception:
                pass
        self._mp_auth_url = ""

    def _paste_pb_callback(self):
        pasted = simpledialog.askstring(
            "URL de callback",
            "Cole a URL completa de redirecionamento (contendo '?code=...'):\n\nEx.: https://seu-dominio.com.br/public/pagbank/callback?code=...&state=..."
        )
        if not pasted:
            return
        try:
            parsed = urlparse(pasted)
            qs = parse_qs(parsed.query)
            code = (qs.get("code") or [None])[0]
            cb_state = (qs.get("state") or [None])[0]
            if not code:
                raise ValueError("URL sem parametro 'code'.")
            oauth = self._oauth_current or PagBankOAuth()
            expected_state = self._pb_oauth_state or getattr(oauth, "_expected_state", None)
            if expected_state:
                try:
                    oauth._expected_state = expected_state  # type: ignore[attr-defined]
                except Exception:
                    pass
            if expected_state and not oauth.validate_callback_state(cb_state):
                raise ValueError("State inválido no callback. Gere um novo link e tente novamente.")
            token_res = oauth.exchange_code_for_token(code)
            if not token_res.success:
                raise RuntimeError(token_res.error or "Falha ao trocar o codigo por token")
            access_token = token_res.data.get("access_token")
            account = oauth.get_account_info(access_token) if access_token else None
            final = OAuthResult(True, data={**token_res.data, "account": account or {}})
            self._on_pb_oauth_result(final)
        except Exception as e:
            messagebox.showerror("Falha na conexão", f"Não foi possível concluir com a URL informada: {e}")

    def _disconnect_pb(self):
        user_obj = getattr(self.pdv_main, "user", None) or (load_user_data() or {})
        user_id = (user_obj or {}).get("userId") or (user_obj or {}).get("localId")
        id_token = (self.api_client.id_token if self.api_client else None) or (user_obj or {}).get("idToken")
        if user_id and id_token:
            fields = {"pagbank": _to_firestore_value(None)}
            _patch_user_fields(user_id, id_token, fields)
        _clear_local_pb_field()
        self._pb_status_var.set("Desconectado")
        self._pb_detail_var.set("")
        self._pb_connect_btn.configure(state="normal")  # type: ignore
        self._pb_disconnect_btn.configure(state="disabled")  # type: ignore
        if self._pb_paste_btn:
            try:
                self._pb_paste_btn.configure(state="disabled")  # type: ignore
            except Exception:
                pass
        if self._pb_copy_url_btn:
            try:
                self._pb_copy_url_btn.configure(state="disabled")  # type: ignore
            except Exception:
                pass
        self._pb_auth_url = ""
        self._pb_oauth_state = ""

    def _copy_pb_authorize_url(self):
        url = self._pb_auth_url
        if not url:
            try:
                oauth = self._oauth_current or PagBankOAuth()
                if not self._pb_oauth_state:
                    self._pb_oauth_state = oauth.generate_state()
                url = oauth.build_authorize_url(state=self._pb_oauth_state)
            except Exception:
                url = ""
        if not url:
            messagebox.showwarning("Autorização", "Não foi possível gerar a URL de autorização.")
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(url)
            self.update()
            messagebox.showinfo("Autorização", "Link de autorização copiado para a área de transferência.")
        except Exception as e:
            messagebox.showerror("Autorização", f"Falha ao copiar link: {e}")

    def _finalize_pb_with_token(self, token: str):
        try:
            user_obj = getattr(self.pdv_main, "user", None) or (load_user_data() or {})
            user_id = (user_obj or {}).get("userId") or (user_obj or {}).get("localId")
            id_token = (self.api_client.id_token if self.api_client else None) or (user_obj or {}).get("idToken")
            if user_id and id_token:
                # Minimal structure mirrors OAuth result
                result_data = {"access_token": token, "token_type": "Bearer", "account": {}}
                fields = {"pagbank": _to_firestore_value(result_data)}
                ok = _patch_user_fields(user_id, id_token, fields)
                if not ok:
                    try:
                        messagebox.showwarning("Aviso", "Token salvo localmente, mas falhou ao salvar no Firestore.")
                    except Exception:
                        pass
            _clear_local_pb_field()
            # UI
            self._pb_status_var.set("Conectado")
            self._pb_detail_var.set("Token sandbox configurado")
            try:
                self._pb_disconnect_btn.configure(state="normal")  # type: ignore
            except Exception:
                pass
        except Exception as e:
            try:
                messagebox.showerror("PagBank", f"Falha ao salvar token: {e}")
            except Exception:
                pass

    def _set_pb_sandbox_token(self):
        token = simpledialog.askstring(
            "Token Sandbox PagBank",
            "Cole o token exibido no ambiente de testes do PagBank (Sandbox):"
        )
        if not token:
            return
        self._finalize_pb_with_token(token.strip())

    def _copy_mp_authorize_url(self):
        url = self._mp_auth_url
        if not url:
            try:
                oauth = self._oauth_current or MercadoPagoOAuth()
                url = oauth.build_authorize_url()
            except Exception:
                url = ""
        if not url:
            messagebox.showwarning("Autorização", "Não foi possível gerar a URL de autorização.")
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(url)
            self.update()
            messagebox.showinfo("Autorização", "Link de autorização copiado para a área de transferência.")
        except Exception as e:
            messagebox.showerror("Autorização", f"Falha ao copiar link: {e}")

    def _poll_oauth_result(self):
        try:
            res = self._oauth_result
            if res is None:
                self.after(200, self._poll_oauth_result)
                return
            self._oauth_result = None
            self._on_mp_oauth_result(res)
        except Exception:
            return
