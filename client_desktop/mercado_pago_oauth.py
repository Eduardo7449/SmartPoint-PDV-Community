import os
import json
import base64
import hashlib
import threading
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode
import requests


class OAuthResult:
    def __init__(self, success: bool, data=None, error=None):
        self.success = success
        self.data = data or {}
        self.error = error

class MercadoPagoOAuth:
    """
    Minimal OAuth2 helper for Mercado Pago Authorization Code flow in a desktop app.
    - Uses a local loopback HTTP server to capture the redirect (127.0.0.1).
    - Requires MERCADOPAGO_CLIENT_ID and MERCADOPAGO_CLIENT_SECRET env vars.
    - Optionally MERCADOPAGO_REDIRECT_PORT (default 8765).
    - If the provider requires HTTPS redirects, set MERCADOPAGO_PUBLIC_REDIRECT_URI
      to a public HTTPS URL you control (registered in Mercado Pago) and have it
      forward the query to the local loopback (127.0.0.1).
    """

    AUTH_URL = "https://auth.mercadopago.com/authorization"
    TOKEN_URL = "https://api.mercadopago.com/oauth/token"
    ME_URL = "https://api.mercadopago.com/users/me"

    def __init__(self):
        # Read credentials strictly from environment (no hardcoded defaults)
        self.client_id = os.getenv("MERCADOPAGO_CLIENT_ID") or ""
        self.client_secret = os.getenv("MERCADOPAGO_CLIENT_SECRET") or ""
        self.redirect_port = int(os.getenv("MERCADOPAGO_REDIRECT_PORT", "8765"))
        self.redirect_path = os.getenv("MERCADOPAGO_REDIRECT_PATH", "/mercado-pago/callback")
        self.redirect_uri_local = f"http://127.0.0.1:{self.redirect_port}{self.redirect_path}"
        self.public_redirect_uri = os.getenv("MERCADOPAGO_PUBLIC_REDIRECT_URI") or os.getenv("MERCADOPAGO_AUTH_REDIRECT_URI")

        # Prefer local loopback if no public redirect is configured.
        # Can be forced via MERCADOPAGO_PREFER_LOCAL[_LOOPBACK]=1/0
        _prefer_env = os.getenv("MERCADOPAGO_PREFER_LOCAL_LOOPBACK") or os.getenv("MERCADOPAGO_PREFER_LOCAL")
        if _prefer_env is None:
            prefer_local = not bool(self.public_redirect_uri)
        else:
            prefer_local = _prefer_env.lower() not in ("0", "false", "no")
        if prefer_local:
            self._auth_redirect_uri = self.redirect_uri_local
        else:
            self._auth_redirect_uri = self.public_redirect_uri or self.redirect_uri_local

        self._server = None  # type: HTTPServer | None
        self._last_query = None  # type: dict | None
        self._code_verifier = None  # PKCE verifier
        self._code_challenge = None  # PKCE challenge
        # optional UI logger
        self._logger = None
        self._logger = None  # optional callable for logging strings

    def set_logger(self, logger_fn):
        # logger_fn: callable(str) -> None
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
        if not (self.client_id and self.client_secret):
            return False
        # Public HTTPS redirect is optional if using local loopback
        return True

    def apply_config(self, cfg: dict):
        """Apply remote configuration fetched from backend.
        Expected keys: client_id, public_redirect_uri, redirect_port, redirect_path, prefer_local
        """
        try:
            if not isinstance(cfg, dict):
                return
            self.client_id = str(cfg.get("client_id") or self.client_id or "")
            port = cfg.get("redirect_port")
            path = cfg.get("redirect_path")
            if isinstance(port, int):
                self.redirect_port = port
            if isinstance(path, str) and path:
                self.redirect_path = path
            self.redirect_uri_local = f"http://127.0.0.1:{self.redirect_port}{self.redirect_path}"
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
            # Log summary
            self._log(f"Config aplicada (prefer_local={prefer_local}, public={self.public_redirect_uri})")
        except Exception:
            pass

    def build_authorize_url(self, state: str = "state-pdv") -> str:
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self._auth_redirect_uri,
            # Optionally include platform_id or other hints if needed
            # "platform_id": "mp",
            "state": state,
        }
        if self._code_challenge:
            params["code_challenge"] = self._code_challenge
            params["code_challenge_method"] = "S256"
        url = f"{self.AUTH_URL}?{urlencode(params)}"
        self._log(f"Auth URL pronta (redirect_uri={self._auth_redirect_uri})")
        return url

    def _generate_pkce(self):
        # RFC 7636 S256
        verifier = base64.urlsafe_b64encode(os.urandom(64)).decode("ascii").rstrip("=")
        digest = hashlib.sha256(verifier.encode("ascii")).digest()
        challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        self._code_verifier = verifier
        self._code_challenge = challenge

    def _make_handler(self):
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)

                # Accept any path as long as it contains OAuth result parameters
                if not ("code" in query or "error" in query):
                    outer._log(f"Callback recebido sem code/error em path={parsed.path}")
                    self.send_response(404)
                    self.end_headers()
                    self.wfile.write(b"Not found")
                    return

                code_dbg = (query.get("code") or [""])[0]
                if code_dbg:
                    code_dbg = (code_dbg[:8] + "...") if len(code_dbg) > 8 else code_dbg
                outer._log(f"Callback recebido path={parsed.path} code={code_dbg} state={(query.get('state') or [''])[0]}")
                outer._last_query = query

                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                # Header Refresh como fallback adicional para alguns navegadores
                self.send_header("Refresh", "1")
                self.end_headers()
                html = (
                    "<html><head>\n"
                    "<meta charset=\"utf-8\">\n"
                    "<title>Mercado Pago</title>\n"
                    # Meta refresh como fallback (recarrega a mesma pagina uma vez)
                    "<meta http-equiv=\"refresh\" content=\"1\">\n"
                    # JS principal com trava via hash para evitar loop infinito
                    "<script>(function(){try{\n"
                    "  if(location.hash!=='#ok'){\n"
                    "    location.hash='#ok';\n"
                    "    setTimeout(function(){ try{ location.reload(); }catch(e){} }, 600);\n"
                    "  }\n"
                    "}catch(e){}})();</script>\n"
                    "<style>body{font-family:sans-serif;padding:16px;color:#111}</style>\n"
                    "</head><body>\n"
                    "<h2>Mercado Pago</h2>\n"
                    "<p>Conexao concluida. Esta pagina atualizara automaticamente e voce pode voltar ao app.</p>\n"
                    "</body></html>\n"
                )
                try:
                    self.wfile.write(html.encode("utf-8"))
                    self.wfile.flush()
                except Exception:
                    pass

            def log_message(self, format, *args):
                # Silence default logging to stderr
                return

        return Handler

    def _start_server(self):
        handler = self._make_handler()
        # Bind exactly to the configured port to match your public redirect forward.
        # If binding fails, raise a clear error instead of silently changing the port.
        try:
            self._server = HTTPServer(("127.0.0.1", self.redirect_port), handler)
        except OSError as e:
            raise RuntimeError(
                f"Nao foi possivel iniciar o servidor local em 127.0.0.1:{self.redirect_port}. "
                f"Detalhes: {e}. Libere a porta ou ajuste MERCADOPAGO_REDIRECT_PORT para coincidir com o forward do seu dominio."
            )
        self._log(f"Servidor local aguardando em {self.redirect_uri_local}")

        thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        thread.start()

    def _stop_server(self):
        if self._server:
            try:
                self._server.shutdown()
            except Exception:
                pass
            self._server.server_close()
            self._server = None

    def run_login_flow(self, state: str = "state-pdv", timeout_sec: int = 180, authorize_url: str | None = None, open_browser: bool = True) -> OAuthResult:
        if not self.is_configured():
            return OAuthResult(False, error="Configuracao do OAuth incompleta: defina MERCADOPAGO_CLIENT_ID e MERCADOPAGO_CLIENT_SECRET.")

        # Start loopback server
        try:
            self._start_server()
        except Exception as e:
            return OAuthResult(False, error=f"Erro iniciando servidor local: {e}")
        try:
            # Generate PKCE only if not already prepared and we are going to build the URL here
            if not self._code_challenge and not authorize_url:
                self._generate_pkce()
            url = authorize_url or self.build_authorize_url(state)
            if open_browser:
                self._log("Abrindo navegador para autorizacao...")
                webbrowser.open(url)

            # Wait for callback until timeout
            waited = 0
            interval = 0.5
            while waited < timeout_sec:
                if self._last_query is not None:
                    break
                threading.Event().wait(interval)
                waited += interval

            if not self._last_query:
                hint = (
                    "Tempo esgotado aguardando redirecionamento do OAuth. "
                    "Se voce usa uma URL publica de retorno, configure-a para redirecionar automaticamente para "
                    f"{self.redirect_uri_local} incluindo os parametros da query (code, state)."
                )
                self._log("Timeout aguardando callback do OAuth")
                return OAuthResult(False, error=hint)

            if "error" in self._last_query:
                self._log(f"Erro no callback: {self._last_query.get('error', ['unknown'])[0]}")
                return OAuthResult(False, error=self._last_query.get("error", ["unknown"]) [0])

            code = (self._last_query.get("code") or [None])[0]
            if not code:
                self._log("Callback sem code")
                return OAuthResult(False, error="Codigo de autorizacao nao encontrado.")

            self._log("Trocando code por token...")
            token_res = self.exchange_code_for_token(code)
            if not token_res.success:
                self._log(f"Falha ao trocar token: {token_res.error}")
                return token_res

            # Try to get user info
            access_token = token_res.data.get("access_token")
            self._log("Buscando informacoes da conta...")
            account = self.get_account_info(access_token) if access_token else None
            result_data = {
                **token_res.data,
                "account": account or {},
            }
            self._log("Conexao concluida com sucesso.")
            return OAuthResult(True, data=result_data)

        finally:
            self._stop_server()

    def exchange_code_for_token(self, code: str) -> OAuthResult:
        try:
            data = {
                "grant_type": "authorization_code",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "code": code,
                # IMPORTANT: Must match EXACTLY the redirect_uri used in the authorization request.
                # We always send self._auth_redirect_uri to mirror build_authorize_url().
                # Using a different value (e.g., forcing public when we authorized with local) causes invalid_grant.
                "redirect_uri": self._auth_redirect_uri,
            }
            if self._code_verifier:
                data["code_verifier"] = self._code_verifier
            # Some providers require HTTP Basic with client_id:client_secret
            b64 = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode("utf-8")).decode("ascii")
            headers = {
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Basic {b64}",
            }
            self._log(f"POST token (redirect_uri={self._auth_redirect_uri})")
            resp = requests.post(self.TOKEN_URL, data=data, headers=headers, timeout=30)
            if resp.status_code >= 400:
                err = resp.text
                self._log(f"Token HTTP {resp.status_code}: {err[:200]}")
                return OAuthResult(False, error=f"Token error {resp.status_code}: {err}")
            return OAuthResult(True, data=resp.json())
        except Exception as e:
            self._log(f"Excecao na troca do token: {e}")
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
            headers = {"Authorization": f"Bearer {access_token}"}
            resp = requests.get(self.ME_URL, headers=headers, timeout=30)
            if resp.status_code >= 400:
                return None
            return resp.json()
        except Exception:
            return None
