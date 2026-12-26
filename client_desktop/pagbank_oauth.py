import os
import json
import base64
import hashlib
import threading
import secrets
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode
import requests


class OAuthResult:
    def __init__(self, success: bool, data=None, error=None):
        self.success = success
        self.data = data or {}
        self.error = error


class PagBankOAuth:
    """
    OAuth2 helper for PagBank (PagSeguro) Authorization Code flow in a desktop app.
    - Uses a local loopback HTTP server to capture the redirect (127.0.0.1).
    - Requires PAGBANK_CLIENT_ID and PAGBANK_CLIENT_SECRET env vars or backend config.
    - Optional: PAGBANK_PUBLIC_REDIRECT_URI (HTTPS), otherwise uses local loopback.
    - Endpoints can be overridden via config to adapt to API changes.
    """

    AUTH_URL = os.getenv("PAGBANK_AUTH_URL", "https://connect.pagseguro.uol.com.br/oauth2/authorize")
    TOKEN_URL = os.getenv("PAGBANK_TOKEN_URL", "https://connect.pagseguro.uol.com.br/oauth2/token")
    ME_URL = os.getenv("PAGBANK_ME_URL", "")

    def __init__(self):
        self.client_id = os.getenv("PAGBANK_CLIENT_ID") or ""
        self.client_secret = os.getenv("PAGBANK_CLIENT_SECRET") or ""
        self.redirect_host = os.getenv("PAGBANK_REDIRECT_HOST", "localhost")
        self.redirect_port = int(os.getenv("PAGBANK_REDIRECT_PORT", "8766"))
        self.redirect_path = os.getenv("PAGBANK_REDIRECT_PATH", "/pagbank/callback")
        self.redirect_uri_local = f"http://{self.redirect_host}:{self.redirect_port}{self.redirect_path}"
        self.public_redirect_uri = os.getenv("PAGBANK_PUBLIC_REDIRECT_URI") or os.getenv("PAGBANK_AUTH_REDIRECT_URI")
        self.scope = os.getenv("PAGBANK_SCOPE", "")

        # Determine which redirect to use for the auth request
        _prefer_env = os.getenv("PAGBANK_PREFER_LOCAL_LOOPBACK") or os.getenv("PAGBANK_PREFER_LOCAL")
        if _prefer_env is None:
            prefer_local = not bool(self.public_redirect_uri)
        else:
            prefer_local = _prefer_env.lower() not in ("0", "false", "no")
        if prefer_local:
            self._auth_redirect_uri = self.redirect_uri_local
        else:
            self._auth_redirect_uri = self.public_redirect_uri or self.redirect_uri_local

        self._server = None
        self._last_query = None
        self._code_verifier = None
        self._code_challenge = None
        self._expected_state = None
        self._logger = None

    def set_logger(self, logger_fn):
        try:
            self._logger = logger_fn
        except Exception:
            self._logger = None

    def _log(self, msg: str):
        try:
            if self._logger:
                self._logger(msg)
        except Exception:
            pass

    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    def apply_config(self, cfg: dict):
        try:
            if not isinstance(cfg, dict):
                return
            self.client_id = str(cfg.get("client_id") or self.client_id or "")
            host = cfg.get("redirect_host")
            port = cfg.get("redirect_port")
            path = cfg.get("redirect_path")
            if isinstance(host, str) and host:
                self.redirect_host = host
            if isinstance(port, int):
                self.redirect_port = port
            if isinstance(path, str) and path:
                self.redirect_path = path
            self.redirect_uri_local = f"http://{self.redirect_host}:{self.redirect_port}{self.redirect_path}"
            pub = cfg.get("public_redirect_uri")
            if isinstance(pub, str) and pub:
                self.public_redirect_uri = pub
            prefer_local = cfg.get("prefer_local")
            if prefer_local is None:
                prefer_local = not bool(self.public_redirect_uri)
            if prefer_local:
                self._auth_redirect_uri = self.redirect_uri_local
            else:
                self._auth_redirect_uri = self.public_redirect_uri or self.redirect_uri_local
            # Endpoints & scope can be overridden
            a = cfg.get("auth_url"); t = cfg.get("token_url"); m = cfg.get("me_url"); s = cfg.get("scope")
            if isinstance(a, str) and a:
                self.AUTH_URL = a
            if isinstance(t, str) and t:
                self.TOKEN_URL = t
            if isinstance(m, str):
                self.ME_URL = m
            if isinstance(s, str):
                self.scope = s
            self._log(f"PagBank config aplicada (prefer_local={prefer_local})")
        except Exception:
            pass

    def _generate_pkce(self):
        verifier = base64.urlsafe_b64encode(os.urandom(40)).decode("utf-8").rstrip("=")
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("utf-8")).digest()).decode("utf-8").rstrip("=")
        self._code_verifier = verifier
        self._code_challenge = challenge

    def generate_state(self) -> str:
        return f"pb_{secrets.token_urlsafe(18)}"

    def validate_callback_state(self, received_state: str | None) -> bool:
        expected = str(self._expected_state or "").strip()
        received = str(received_state or "").strip()
        if not expected:
            return True
        return received == expected

    def build_authorize_url(self, state: str = "state-pdv") -> str:
        self._expected_state = str(state or "").strip() or "state-pdv"
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self._auth_redirect_uri,
            "state": self._expected_state,
        }
        if self._code_challenge:
            params["code_challenge"] = self._code_challenge
            params["code_challenge_method"] = "S256"
        if self.scope:
            params["scope"] = self.scope
        return f"{self.AUTH_URL}?{urlencode(params)}"

    def _make_handler(self):
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urlparse(self.path)
                # Tolerante ao caminho: aceita qualquer path que traga code/state
                query = parse_qs(parsed.query)
                if parsed.path != outer.redirect_path and not ("code" in query or "state" in query):
                    self.send_response(404)
                    self.end_headers()
                    return
                outer._last_query = query
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                html = (
                    "<html><head><meta charset='utf-8'><title>PagBank</title></head>"
                    "<body><h2>PagBank</h2><p>Conexão concluída. Você pode voltar ao app.</p></body></html>"
                )
                try:
                    self.wfile.write(html.encode("utf-8"))
                except Exception:
                    pass

            def log_message(self, format, *args):
                return

        return Handler

    def _start_server(self):
        handler = self._make_handler()
        try:
            self._server = HTTPServer(("127.0.0.1", self.redirect_port), handler)
        except OSError as e:
            raise RuntimeError(
                f"Nao foi possivel iniciar o servidor local em 127.0.0.1:{self.redirect_port}. Detalhes: {e}"
            )
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def _stop_server(self):
        if self._server:
            try:
                self._server.shutdown()
            except Exception:
                pass
            self._server.server_close()
            self._server = None

    def exchange_code_for_token(self, code: str) -> OAuthResult:
        try:
            data = {
                "grant_type": "authorization_code",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "code": code,
                "redirect_uri": self._auth_redirect_uri,
            }
            if self._code_verifier:
                data["code_verifier"] = self._code_verifier
            b64 = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode("utf-8")).decode("ascii")
            headers = {
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Basic {b64}",
            }
            resp = requests.post(self.TOKEN_URL, data=data, headers=headers, timeout=30)
            if resp.status_code >= 400:
                return OAuthResult(False, error=f"Token error {resp.status_code}: {resp.text}")
            return OAuthResult(True, data=resp.json())
        except Exception as e:
            return OAuthResult(False, error=str(e))

    def refresh_token(self, refresh_token: str) -> OAuthResult:
        try:
            data = {
                "grant_type": "refresh_token",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "refresh_token": refresh_token,
            }
            b64 = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode("utf-8")).decode("ascii")
            headers = {
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Basic {b64}",
            }
            resp = requests.post(self.TOKEN_URL, data=data, headers=headers, timeout=30)
            if resp.status_code >= 400:
                return OAuthResult(False, error=f"Refresh error {resp.status_code}: {resp.text}")
            return OAuthResult(True, data=resp.json())
        except Exception as e:
            return OAuthResult(False, error=str(e))

    def get_account_info(self, access_token: str):
        try:
            if not self.ME_URL:
                return None
            headers = {"Authorization": f"Bearer {access_token}"}
            resp = requests.get(self.ME_URL, headers=headers, timeout=30)
            if resp.status_code >= 400:
                return None
            return resp.json()
        except Exception:
            return None

    def run_login_flow(self, state: str = "state-pdv", timeout_sec: int = 180, authorize_url: str | None = None, open_browser: bool = True) -> OAuthResult:
        if not self.is_configured():
            return OAuthResult(False, error="Configuracao do OAuth incompleta: defina PAGBANK_CLIENT_ID e PAGBANK_CLIENT_SECRET.")
        self._last_query = None
        self._expected_state = str(state or "").strip() or "state-pdv"
        try:
            self._start_server()
        except Exception as e:
            return OAuthResult(False, error=f"Erro iniciando servidor local: {e}")
        try:
            if not self._code_challenge and not authorize_url:
                self._generate_pkce()
            url = authorize_url or self.build_authorize_url(state)
            if open_browser:
                self._log("Abrindo navegador para autorizacao (PagBank)...")
                webbrowser.open(url)

            waited = 0
            interval = 0.5
            while waited < timeout_sec:
                if self._last_query is not None:
                    break
                threading.Event().wait(interval)
                waited += interval
            if not self._last_query:
                return OAuthResult(False, error="Tempo esgotado aguardando redirecionamento do OAuth.")
            if "error" in self._last_query:
                return OAuthResult(False, error=self._last_query.get("error", ["unknown"])[0])

            callback_state = (self._last_query.get("state") or [None])[0]
            if not self.validate_callback_state(callback_state):
                return OAuthResult(False, error="State OAuth inválido. Tente conectar novamente.")

            code = (self._last_query.get("code") or [None])[0]
            if not code:
                return OAuthResult(False, error="Codigo de autorizacao nao encontrado.")
            token_res = self.exchange_code_for_token(code)
            if not token_res.success:
                return token_res
            access_token = token_res.data.get("access_token")
            account = self.get_account_info(access_token) if access_token else None
            data = {**token_res.data, "account": account or {}}
            return OAuthResult(True, data=data)
        finally:
            self._stop_server()
