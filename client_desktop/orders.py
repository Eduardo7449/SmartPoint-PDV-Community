import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk
import os
import json
import threading
import webbrowser
from datetime import datetime, timezone
from typing import Dict, List, Optional, Callable
import logging
import re
from urllib.parse import urlparse, parse_qs, unquote
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from email.utils import parsedate_to_datetime

# Helper: normaliza e converte o método de pagamento para exibição e uso interno
def payment_display_name(method_value: Optional[str]) -> str:
    """
    Aceita valores como 'cash', 'card', 'pix', 'MERCADO_PAGO_PIX',
    'mercado_pago pix' (com espaço) etc., e retorna um rótulo conhecido.
    """
    if not method_value:
        return "N/A"
    norm = str(method_value).strip().lower().replace(" ", "_")
    mapping = {
        # padrões
        "cash": "Dinheiro",
        "dinheiro": "Dinheiro",
        "card": "Cartão",
        "cartao": "Cartão",
        "cartão": "Cartão",
        "credito": "Cartão",
        "crédito": "Cartão",
        "debito": "Cartão",
        "débito": "Cartão",
        "pix": "Pix",
        # Mercado Pago
        "mercado_pago_pix": "Pix",
        "mercado_pago_card": "Cartão",
        "mercado_pago_cartao": "Cartão",
    }
    return mapping.get(norm, "N/A")


class _KDSLocalBridge:
    """
    Servidor HTTP local para o KDS.
    - Bind em 127.0.0.1
    - Serve /kds (HTML local)
    - Exponibiliza /kds/api/orders e /kds/api/orders/<id>/status
    """

    def __init__(self, api_client, html_path: str):
        self.api_client = api_client
        self.html_path = html_path
        self._host = "127.0.0.1"
        self._port: Optional[int] = None
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    @staticmethod
    def _safe_float(value, default: float = 0.0) -> float:
        try:
            if isinstance(value, str):
                value = value.replace(",", ".").strip()
            return float(value)
        except Exception:
            return float(default)

    @staticmethod
    def _parse_iso_datetime(value) -> Optional[datetime]:
        if not value:
            return None
        if isinstance(value, (int, float)):
            try:
                return datetime.fromtimestamp(float(value), tz=timezone.utc)
            except Exception:
                return None
        if isinstance(value, dict):
            # Compatibilidade com formatos comuns de timestamp serializado
            for key in ("_seconds", "seconds", "epochSeconds", "timestamp"):
                if key in value:
                    try:
                        return datetime.fromtimestamp(float(value.get(key)), tz=timezone.utc)
                    except Exception:
                        continue
            return None
        if isinstance(value, datetime):
            dt = value
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            else:
                dt = dt.astimezone(timezone.utc)
            return dt
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return None
            if raw.endswith("Z"):
                raw = raw[:-1] + "+00:00"
            try:
                dt = datetime.fromisoformat(raw)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                else:
                    dt = dt.astimezone(timezone.utc)
                return dt
            except Exception:
                pass
            # Ex.: "Tue, 11 Feb 2025 18:10:33 GMT"
            try:
                dt = parsedate_to_datetime(raw)
                if dt is not None:
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    else:
                        dt = dt.astimezone(timezone.utc)
                    return dt
            except Exception:
                pass
            # Ex.: "2025-02-11 18:10:33"
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f"):
                try:
                    dt = datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc)
                    return dt
                except Exception:
                    continue
            return None
        return None

    @classmethod
    def _serialize_order(cls, order: Dict) -> Dict:
        data = dict(order or {})
        items = data.get("items") or []
        normalized_items = []
        for item in items:
            if not isinstance(item, dict):
                continue
            quantity = item.get("quantity", item.get("qty", 0))
            price = item.get("price", item.get("unitPrice", 0.0))
            subtotal = item.get("subtotal", item.get("total", 0.0))
            normalized_items.append({
                "id": item.get("id"),
                "name": item.get("name") or item.get("productName") or "Item",
                "quantity": cls._safe_float(quantity, 0.0),
                "price": cls._safe_float(price, 0.0),
                "subtotal": cls._safe_float(subtotal, 0.0),
                "observation": item.get("observation") or "",
            })

        def _iso(v):
            dt = cls._parse_iso_datetime(v)
            return dt.isoformat() if dt else None

        status = str(data.get("status") or "pending").strip().lower()
        return {
            "id": data.get("id"),
            "ownerId": data.get("ownerId"),
            "userId": data.get("userId"),
            "customerName": data.get("customerName") or "Cliente",
            "phone": data.get("phone") or "",
            "deliveryType": data.get("deliveryType") or "pickup",
            "address": data.get("address") or "",
            "paymentMethod": data.get("paymentMethod") or "N/A",
            "subtotal": cls._safe_float(data.get("subtotal"), 0.0),
            "deliveryFee": cls._safe_float(data.get("deliveryFee"), 0.0),
            "total": cls._safe_float(data.get("total"), 0.0),
            "status": status,
            "createdAt": _iso(data.get("createdAt")),
            "updatedAt": _iso(data.get("updatedAt")),
            "acceptedAt": _iso(data.get("acceptedAt")),
            "preparingAt": _iso(data.get("preparingAt")),
            "readyAt": _iso(data.get("readyAt")),
            "completedAt": _iso(data.get("completedAt")),
            "canceledAt": _iso(data.get("canceledAt")),
            "items": normalized_items,
            "notes": data.get("observation") or data.get("notes") or "",
        }

    @classmethod
    def _matches_filters(cls, order: Dict, search_term: str, delivery_filter: str) -> bool:
        if delivery_filter and delivery_filter != "all":
            order_delivery = str(order.get("deliveryType") or "pickup").strip().lower()
            if order_delivery != delivery_filter:
                return False

        if search_term:
            parts = [
                str(order.get("id") or ""),
                str(order.get("customerName") or ""),
                str(order.get("phone") or ""),
                str(order.get("address") or ""),
            ]
            for item in order.get("items") or []:
                if isinstance(item, dict):
                    parts.append(str(item.get("name") or ""))
            haystack = " ".join(parts).lower()
            if search_term not in haystack:
                return False

        return True

    @classmethod
    def _build_summary(cls, orders: List[Dict]) -> Dict:
        counts = {
            "pending": 0,
            "accepted": 0,
            "preparing": 0,
            "out_for_delivery": 0,
            "completed": 0,
            "canceled": 0,
        }
        now = datetime.now(timezone.utc)
        wait_minutes = []

        for order in orders:
            status = str(order.get("status") or "pending")
            if status not in counts:
                status = "pending"
            counts[status] += 1

            if status in ("completed", "canceled"):
                continue
            created_at = cls._parse_iso_datetime(order.get("createdAt"))
            if created_at:
                elapsed = max((now - created_at).total_seconds() / 60.0, 0.0)
                wait_minutes.append(elapsed)

        avg = round(sum(wait_minutes) / len(wait_minutes), 1) if wait_minutes else 0.0
        mx = round(max(wait_minutes), 1) if wait_minutes else 0.0

        return {
            "total": len(orders),
            "active": counts["pending"] + counts["accepted"] + counts["preparing"] + counts["out_for_delivery"],
            "pending": counts["pending"],
            "accepted": counts["accepted"],
            "preparing": counts["preparing"],
            "out_for_delivery": counts["out_for_delivery"],
            "completed": counts["completed"],
            "canceled": counts["canceled"],
            "averageWaitMinutes": avg,
            "maxWaitMinutes": mx,
        }

    def _get_orders_payload(self, query_params: Dict[str, List[str]]) -> Dict:
        include_closed = str((query_params.get("includeClosed") or ["0"])[0]).strip().lower() in ("1", "true", "yes", "sim")
        delivery_filter = str((query_params.get("deliveryType") or ["all"])[0]).strip().lower()
        search_term = str((query_params.get("q") or [""])[0]).strip().lower()
        try:
            limit = int((query_params.get("limit") or ["500"])[0])
        except Exception:
            limit = 500
        if limit <= 0:
            limit = 500
        limit = min(limit, 1000)

        raw_orders = self.api_client.get_orders(use_cache=False) or []
        filtered = []
        for order in raw_orders:
            status = str(order.get("status") or "pending").strip().lower()
            if not include_closed and status in ("completed", "canceled"):
                continue
            if not self._matches_filters(order, search_term=search_term, delivery_filter=delivery_filter):
                continue
            filtered.append(order)

        def sort_key(order_data: Dict):
            parsed = self._parse_iso_datetime(order_data.get("createdAt"))
            if parsed:
                return parsed
            return datetime.max.replace(tzinfo=timezone.utc)

        filtered.sort(key=sort_key)
        filtered = filtered[:limit]
        serialized = [self._serialize_order(o) for o in filtered]
        return {
            "orders": serialized,
            "summary": self._build_summary(serialized),
            "serverTime": datetime.now(timezone.utc).isoformat(),
        }

    def _build_handler(self):
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def _send_json(self, payload: Dict, status: int = 200):
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store, max-age=0")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_html(self, html_text: str, status: int = 200):
                body = html_text.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store, max-age=0")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_text(self, text: str, status: int = 200):
                body = text.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Cache-Control", "no-store, max-age=0")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):  # noqa: N802
                parsed = urlparse(self.path)
                route = parsed.path or "/"

                if route in ("/", "/kds", "/index.html"):
                    try:
                        with open(bridge.html_path, "r", encoding="utf-8") as f:
                            html = f.read()
                        self._send_html(html)
                    except FileNotFoundError:
                        self._send_text(f"KDS não encontrado em: {bridge.html_path}", status=500)
                    except Exception as e:
                        self._send_text(f"Falha ao carregar KDS: {e}", status=500)
                    return

                if route == "/kds/api/orders":
                    params = parse_qs(parsed.query or "", keep_blank_values=True)
                    try:
                        payload = bridge._get_orders_payload(params)
                        self._send_json(payload, status=200)
                    except Exception as e:
                        self._send_json({"error": f"Falha ao carregar pedidos: {e}"}, status=500)
                    return

                self._send_json({"error": "Rota não encontrada."}, status=404)

            def do_PATCH(self):  # noqa: N802
                parsed = urlparse(self.path)
                route = parsed.path or ""
                m = re.match(r"^/kds/api/orders/([^/]+)/status$", route)
                if not m:
                    self._send_json({"error": "Rota não encontrada."}, status=404)
                    return

                order_id = unquote(m.group(1))
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    data = json.loads(raw.decode("utf-8") or "{}")
                except Exception:
                    self._send_json({"error": "JSON inválido."}, status=400)
                    return

                status_value = str((data or {}).get("status") or "").strip().lower()
                if not status_value:
                    self._send_json({"error": "status é obrigatório."}, status=400)
                    return

                ok = bridge.api_client.update_order(order_id, {"status": status_value})
                if not ok:
                    self._send_json({"error": "Falha ao atualizar status do pedido."}, status=500)
                    return

                updated_order = None
                try:
                    orders = bridge.api_client.get_orders(use_cache=False) or []
                    updated_order = next((o for o in orders if str(o.get("id")) == str(order_id)), None)
                except Exception:
                    updated_order = None

                payload = {
                    "message": "Status atualizado com sucesso.",
                    "changed": True,
                    "order": bridge._serialize_order(updated_order) if updated_order else {"id": order_id, "status": status_value},
                }
                self._send_json(payload, status=200)

            def log_message(self, format, *args):  # noqa: A003
                # Silencia log padrão do BaseHTTPRequestHandler
                return

        return Handler

    def start(self, preferred_port: int = 8765) -> str:
        with self._lock:
            if self._server and self._thread and self._thread.is_alive() and self._port:
                return f"http://{self._host}:{self._port}"

            handler = self._build_handler()
            last_error = None
            for port in (preferred_port, 0):
                try:
                    server = ThreadingHTTPServer((self._host, int(port)), handler)
                    self._server = server
                    break
                except Exception as e:
                    last_error = e
                    self._server = None

            if not self._server:
                raise RuntimeError(f"Não foi possível iniciar servidor KDS local: {last_error}")

            self._port = int(self._server.server_address[1])
            self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._thread.start()
            return f"http://{self._host}:{self._port}"

class UIConfig:
    """Centralized configuration for UI colors and scaling."""
    COLORS = {
        "primary": "#1E3A8A", "secondary": "#3B82F6", "accent": "#F59E0B",
        "success": "#10B981", "warning": "#FBBF24", "danger": "#EF4444",
        "light": "#F9FAFB", "dark": "#111827", "text": "#1F2937",
        "text_light": "#FFFFFF", "card": "#FFFFFF"
    }

class WidgetFactory:
    def create_button(self, parent, text, command, bg, fg):
        return ctk.CTkButton(parent, text=text, command=command, fg_color=bg, text_color=fg)

class OrderDetailsDialog(ctk.CTkToplevel):
    """
    A redesigned dialog with a horizontal (side-by-side) layout.
    """
    def __init__(self, parent: 'OrdersManagementPanel', order: Dict):
        super().__init__(parent)
        self.parent = parent
        self.order = order
        self.ui_config = UIConfig()

        self.transient(parent)
        self.grab_set()

        # --- Configurações da Janela ---
        self.title(f"Detalhes do Pedido - {order.get('id', 'N/A')}")
        try:
            self.configure(fg_color=self.ui_config.COLORS["light"])
        except Exception:
            pass
        # Ajustamos o tamanho mínimo para um layout mais largo
        self.minsize(900, 550)

        # Centraliza a janela
        self.geometry(f"+{parent.winfo_rootx()+50}+{parent.winfo_rooty()+50}")

        self._configure_styles()
        self._setup_ui()
        self.wait_window(self)

    def _configure_styles(self):
        """Configures custom styles for ttk widgets."""
        style = ttk.Style(self)
        style.configure("Custom.Treeview",
            background="white", fieldbackground="white",
            foreground=self.ui_config.COLORS["dark"],
            font=("Segoe UI", 10), rowheight=25
        )
        style.map("Custom.Treeview", background=[('selected', self.ui_config.COLORS["secondary"])])
        style.configure("Custom.Treeview.Heading",
            font=("Segoe UI", 11, "bold"), background="#E5E7EB",
            foreground=self.ui_config.COLORS["dark"]
        )
        style.layout("Custom.Treeview", [('Custom.Treeview.treearea', {'sticky': 'nswe'})])

    def _setup_ui(self):
        # --- 1. CABEÇALHO (continua no topo) ---
        header_frame = ctk.CTkFrame(self, fg_color=self.ui_config.COLORS["primary"])
        header_frame.pack(fill="x", side="top")
        ctk.CTkLabel(
            header_frame, text="Detalhes do Pedido",
            font=("Segoe UI", 18, "bold"), text_color=self.ui_config.COLORS["text_light"]
        ).pack(pady=20)

        # --- 4. RODAPÉ COM BOTÕES (empacotado no fundo PRIMEIRO) ---
        # Empacotar o rodapé antes do conteúdo principal garante que ele fique fixo no fundo
        actions_frame = ctk.CTkFrame(self, fg_color=self.ui_config.COLORS["light"])
        actions_frame.pack(fill="x", side="bottom")
        # Botão para fechar
        ctk.CTkButton(actions_frame, text="Fechar", command=self.destroy,
            font=("Segoe UI", 10), fg_color="#6B7280", text_color="white",
            width=120, height=36
        ).pack(side="right", padx=(10, 25), pady=15)

        # Botões de status (com controle de visibilidade)
        self.status_buttons_frame = ctk.CTkFrame(actions_frame, fg_color=self.ui_config.COLORS["light"])
        self.status_buttons_frame.pack(side="left")

        # Mapeamento canônico de status (armazenamento <-> exibição)
        self.status_storage_to_display = {
            "pending": "Pendente",
            "accepted": "Aceito",
            "canceled": "Cancelado",
            "preparing": "Em Preparação",
            "out_for_delivery": "Saiu para Entrega",
            "completed": "Finalizado",
        }
        self.status_display_to_storage = {v: k for k, v in self.status_storage_to_display.items()}

        def make_btn(parent, text, storage_status, bg_color):
            return ctk.CTkButton(
                parent,
                text=text,
                command=lambda: self.change_status(storage_status),
                font=("Segoe UI", 10, "bold"),
                fg_color=bg_color,
                text_color="white",
                width=180,
                height=36
            )

        # Cria os botões e guarda referências para alternar visibilidade
        self.btn_accept = make_btn(self.status_buttons_frame, "Aceitar Pedido", "accepted", "#2563EB")
        self.btn_reject = make_btn(self.status_buttons_frame, "Recusar Pedido", "canceled", "#DC2626")
        self.btn_preparing = make_btn(self.status_buttons_frame, "Em Preparação", "preparing", "#F59E0B")
        self.btn_out_for_delivery = make_btn(self.status_buttons_frame, "Saiu para Entrega", "out_for_delivery", "#10B981")

        # Botão para finalizar
        self.finalize_button = ctk.CTkButton(actions_frame, text="Finalizar Pedido", command=self.finalize_order_action,
            font=("Segoe UI", 11, "bold"),
            fg_color=self.ui_config.COLORS["success"], text_color="white", width=180, height=36
        )
        self.finalize_button.pack(side="right")
        if self.order.get("status") == "completed":
            try:
                self.finalize_button.configure(state="disabled")
            except Exception:
                self.finalize_button.config(state="disabled")

        # Ajusta visibilidade dos botões conforme status atual
        self._update_buttons_visibility()

        # --- Frame principal para o conteúdo central (ocupará o espaço restante) ---
        content_wrapper = ctk.CTkFrame(self, fg_color=self.ui_config.COLORS["light"])
        content_wrapper.pack(fill="both", expand=True, padx=25, pady=(20, 0))

        # --- 2. COLUNA DA ESQUERDA (Informações do Cliente) ---
        info_panel = ctk.CTkFrame(content_wrapper, fg_color="white")
        # Empacotado à esquerda, preenchendo na vertical (Y)
        info_panel.pack(side="left", fill="y", padx=(0, 15))

        delivery_type = "Entrega" if self.order.get("deliveryType") == "delivery" else "Retirada"
        payment_method = {"cash": "Dinheiro", "card": "Cartão", "pix": "Pix"}.get(self.order.get("paymentMethod"), "N/A")

        self._create_info_row(info_panel, 0, "👤", "Cliente", self.order.get('customerName', 'N/A'))
        self._create_info_row(info_panel, 1, "🚚", "Tipo", delivery_type)
        self._create_info_row(info_panel, 2, "📍", "Endereço", self.order.get('address', 'N/A'))
        self._create_info_row(info_panel, 3, "💳", "Pagamento", payment_method)
        self._create_info_row(info_panel, 4, "💲", "Total", f"R$ {self.order.get('total', 0):.2f}", is_total=True)
        self._create_info_row(info_panel, 5, "📊", "Status", self.order.get('status', 'Pendente'))

        # --- 3. COLUNA DA DIREITA (Itens do Pedido com Rolagem) ---
        # Telefone do cliente (exibido nos detalhes)
        self._create_info_row(info_panel, 6, "📱", "Telefone", self.order.get('phone', '') or '')
        items_container = ctk.CTkFrame(content_wrapper, fg_color="white")
        # Empacotado à direita, preenchendo todo o espaço restante
        items_container.pack(side="right", fill="both", expand=True)

        ctk.CTkLabel(items_container, text="Itens do Pedido", font=("Segoe UI", 12, "bold"), text_color=self.ui_config.COLORS["dark"], anchor="w").pack(fill="x", padx=10, pady=(10, 5))

        items_tree = ttk.Treeview(items_container, style="Custom.Treeview", columns=("product", "quantity", "price", "subtotal"), show="headings")
        items_tree.heading("product", text="Produto")
        items_tree.heading("quantity", text="Qtd.")
        items_tree.heading("price", text="Preço Unit.")
        items_tree.heading("subtotal", text="Subtotal")
        items_tree.column("product", width=250, anchor="w")
        items_tree.column("quantity", width=60, anchor="center")
        items_tree.column("price", width=100, anchor="e")
        items_tree.column("subtotal", width=100, anchor="e")
        items_tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.populate_items_tree(items_tree) # O scroll é criado dinamicamente se necessário pelo `populate_items_tree`

    def change_status(self, new_status: str):
        try:
            order_id = self.order.get("id")
            if not order_id:
                messagebox.showerror("Erro", "ID do pedido não encontrado.")
                return
            # new_status aqui é canônico (armazenamento)
            if self.parent.update_order_status(order_id, new_status):
                # Mensagem amigável ao usuário
                display = self._storage_to_display(new_status)
                messagebox.showinfo("Sucesso", f"Status atualizado para: {display}")
                self.order["status"] = new_status
                # Atualiza a listagem de pedidos
                self.parent.load_orders()
                # Se recusado/cancelado, fecha o diálogo e sai
                if new_status == "canceled":
                    try:
                        self.destroy()
                    finally:
                        return
                # Caso contrário, reconfigura visibilidade dos botões
                self._update_buttons_visibility()
            else:
                messagebox.showerror("Erro", "Falha ao atualizar o status do pedido.")
        except Exception as e:
            logging.error(f"Erro ao alterar status do pedido: {e}")
            messagebox.showerror("Erro", f"Erro ao alterar status: {e}")

    def _storage_to_display(self, status_value: str) -> str:
        return self.status_storage_to_display.get(status_value, status_value)

    def _get_storage_status(self) -> str:
        status = self.order.get("status")
        # Se por algum motivo vier em PT-BR, converte
        if status in self.status_display_to_storage:
            return self.status_display_to_storage[status]
        return status

    def _update_buttons_visibility(self):
        # Limpa layout dos botões
        for btn in [self.btn_accept, self.btn_reject, self.btn_preparing, self.btn_out_for_delivery]:
            try:
                btn.pack_forget()
            except Exception:
                pass

        status = self._get_storage_status()
        # Mostrar apenas Aceitar/Recusar quando pendente
        if status in (None, "", "pending"):
            self.btn_accept.pack(side="left", padx=5)
            self.btn_reject.pack(side="left", padx=5)
            # Esconde botão de finalizar enquanto pendente
            self.finalize_button.pack_forget()
        else:
            # Após aceitar, exibe os demais botões (sem Recusar e sem Aceitar)
            if status in ("accepted", "preparing", "out_for_delivery"):
                self.btn_preparing.pack(side="left", padx=5)
                self.btn_out_for_delivery.pack(side="left", padx=5)
                # Mostra finalizar para estes estados
                try:
                    self.finalize_button.pack(side="right")
                except Exception:
                    pass
            # completed/canceled: desabilita finalizar
            if status in ("completed", "canceled"):
                try:
                    self.finalize_button.configure(state="disabled")
                except Exception:
                    try:
                        self.finalize_button.config(state="disabled", bg="#9CA3AF")
                    except Exception:
                        pass

    def _create_info_row(self, parent, row, icon, key, value, is_total=False):
        """Helper para criar as linhas de informação, com wraplength ajustado."""
        font_key = ("Segoe UI", 10)
        font_value = ("Segoe UI", 11, "bold") if is_total else ("Segoe UI", 10)
        # Ajuste: normaliza exibição do método de pagamento no modal
        try:
            if str(key).strip().lower() == "pagamento":
                value = payment_display_name(self.order.get("paymentMethod"))
        except Exception:
            pass

        ctk.CTkLabel(parent, text=icon, font=("Segoe UI", 12), text_color=self.ui_config.COLORS["dark"]).grid(row=row, column=0, sticky="w", padx=(15, 5), pady=8)
        ctk.CTkLabel(parent, text=key, font=font_key, text_color="#6B7280").grid(row=row, column=1, sticky="w")
        # wraplength ajustado para a coluna mais estreita
        ctk.CTkLabel(parent, text=value, font=font_value, text_color=self.ui_config.COLORS["dark"], wraplength=280, justify="left").grid(row=row, column=2, sticky="w", padx=10)

        parent.grid_columnconfigure(2, weight=1)

    def populate_items_tree(self, items_tree: ttk.Treeview):
        # Este método não precisa de barra de rolagem explícita aqui,
        # pois a Treeview do ttk já a inclui se o conteúdo exceder.
        # Para forçar, precisaríamos da estrutura com Canvas, mas vamos manter simples.
        items = self.order.get("items", [])
        if isinstance(items, str):
            try: items = json.loads(items)
            except json.JSONDecodeError: items = []
        if not isinstance(items, list): items = []
        for item in items:
            if isinstance(item, str):
                try: item = json.loads(item)
                except json.JSONDecodeError: continue
            if not isinstance(item, dict): continue
            name = item.get("name") or item.get("productName", "N/A")
            quantity = item.get("quantity") or item.get("qty", 0)
            price = item.get("price") or item.get("unitPrice", 0.0)
            subtotal = item.get("subtotal") or item.get("total", 0.0)
            items_tree.insert("", "end", values=(name, quantity, f"R$ {float(price):.2f}", f"R$ {float(subtotal):.2f}"))

    def finalize_order_action(self):
        success = self.parent.finalize_order(order_id_to_finalize=self.order["id"])
        if success:
            self.destroy()

class OrdersManagementPanel(ctk.CTkFrame):
    def __init__(self, parent, firestore, pdv_main, api):
        super().__init__(parent)
        self.firestore = firestore
        self.pdv_main = pdv_main
        self.api = api
        self._kds_bridge = _KDSLocalBridge(
            api_client=self.api,
            html_path=os.path.join(os.path.dirname(__file__), "kds.html"),
        )
        self._orders_loading = False
        self._order_rows_by_id: Dict[str, str] = {}
        self._orders_by_id: Dict[str, Dict] = {}
        self.scale_factor = 1.0
        self.ui_config = UIConfig

        # Configura pasta persistente para o WebView (WhatsApp Web)
        try:
            base_dir = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "PDV", "webview_data")
            wa_dir = os.path.join(base_dir, "whatsapp")
            try:
                os.makedirs(wa_dir, exist_ok=True)
            except Exception:
                wa_dir = os.path.join(os.path.expanduser("~"), ".pdv_webview", "whatsapp")
                os.makedirs(wa_dir, exist_ok=True)
            os.environ["WEBVIEW2_USER_DATA_FOLDER"] = wa_dir
        except Exception:
            # Se falhar, segue sem sessão persistente
            pass
        self.widget_factory = WidgetFactory()
        self.setup_ui()
        self.load_orders(force_refresh=True)
        self.schedule_orders_update()

    def scale(self, value: float) -> int:
        return int(value * self.scale_factor)

    # MODIFIED: A UI agora contém apenas o painel esquerdo com a lista de pedidos.
    def setup_ui(self):
        self.main_frame = ctk.CTkFrame(self, fg_color="white")
        self.main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # O frame da lista de pedidos agora ocupa todo o espaço.
        orders_list_frame = ctk.CTkFrame(self.main_frame, fg_color="white")
        orders_list_frame.pack(fill="both", expand=True)

        ctk.CTkLabel(orders_list_frame, text="Pedidos Online", font=("Arial", 16, "bold"), text_color="#111827").pack(pady=10)

        action_frame = ctk.CTkFrame(orders_list_frame, fg_color="white")
        action_frame.pack(fill="x", padx=10, pady=5)

        refresh_btn = ctk.CTkButton(
            action_frame,
            text="Atualizar Lista",
            command=lambda: self.load_orders(force_refresh=True),
        )
        refresh_btn.pack(side="left", padx=5)

        ctk.CTkButton(
            action_frame,
            text="Abrir KDS Web",
            command=self.open_kds_web
        ).pack(side="left", padx=5)

        ctk.CTkButton(action_frame, text="Conectar WhatsApp", command=self.open_whatsapp_webview).pack(side="left", padx=5)

        self.tree = ttk.Treeview(orders_list_frame, columns=("id", "customer", "phone", "total", "status", "delivery_type", "address", "payment_method"), show="headings")
        self.tree.heading("id", text="ID")
        self.tree.heading("customer", text="Cliente")
        self.tree.heading("phone", text="Telefone")
        self.tree.heading("total", text="Total")
        self.tree.heading("status", text="Status")
        self.tree.heading("delivery_type", text="Tipo de Pedido")
        self.tree.heading("address", text="Endereço")
        self.tree.heading("payment_method", text="Pagamento")
        self.tree.column("id", width=0, stretch=False)
        self.tree.column("customer", width=150)
        self.tree.column("phone", width=120, anchor="center")
        self.tree.column("total", width=100, anchor="center")
        self.tree.column("status", width=150, anchor="center")
        self.tree.column("delivery_type", width=100, anchor="center")
        self.tree.column("address", width=200)
        self.tree.column("payment_method", width=100, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)
        self.tree.bind("<Double-1>", self.on_double_click)

    def _status_display(self, status_value: str) -> str:
        mapping = {
            "pending": "Pendente",
            "accepted": "Aceito",
            "canceled": "Cancelado",
            "preparing": "Em Preparação",
            "out_for_delivery": "Saiu para Entrega",
            "completed": "Finalizado",
        }
        return mapping.get(status_value, status_value or "Pendente")

    def _fetch_orders(self, force_refresh: bool = False) -> List[Dict]:
        try:
            if force_refresh:
                return self.firestore.get_orders(use_cache=False) or []
            return self.firestore.get_orders() or []
        except TypeError:
            # Compatibilidade: algumas implementações não aceitam use_cache.
            return self.firestore.get_orders() or []
        except Exception:
            return []

    def _row_values(self, order: Dict) -> tuple:
        status_storage = order.get("status")
        delivery_type = "Entrega" if order.get("deliveryType") == "delivery" else "Retirada"
        address = order.get("address", "N/A")
        phone = (order.get("phone") or "").strip()
        return (
            order.get("id", ""),
            order.get("customerName", "N/A"),
            phone,
            f"R$ {order.get('total', 0):.2f}",
            self._status_display(status_storage),
            delivery_type,
            address,
            payment_display_name(order.get("paymentMethod")),
        )

    def _apply_orders_to_tree(self, orders: List[Dict]):
        valid_orders = [o for o in (orders or []) if o.get("id")]
        self._orders_by_id = {order["id"]: order for order in valid_orders}

        active_by_id = {
            order["id"]: order
            for order in valid_orders
            if order.get("status") not in ("completed", "canceled")
        }

        for order_id, tree_item_id in list(self._order_rows_by_id.items()):
            if order_id not in active_by_id:
                if self.tree.exists(tree_item_id):
                    self.tree.delete(tree_item_id)
                self._order_rows_by_id.pop(order_id, None)

        for order_id, order in active_by_id.items():
            values = self._row_values(order)
            tree_item_id = self._order_rows_by_id.get(order_id)
            if tree_item_id and self.tree.exists(tree_item_id):
                self.tree.item(tree_item_id, values=values)
            else:
                new_item_id = self.tree.insert("", "end", values=values)
                self._order_rows_by_id[order_id] = new_item_id

    def load_orders(self, force_refresh: bool = False):
        if self._orders_loading:
            return
        self._orders_loading = True

        def worker():
            orders = self._fetch_orders(force_refresh=force_refresh)

            def apply_result():
                self._orders_loading = False
                if not self.winfo_exists():
                    return
                self._apply_orders_to_tree(orders)

            self.after(0, apply_result)

        threading.Thread(target=worker, daemon=True).start()

    def schedule_orders_update(self):
        if not self.winfo_exists():
            return
        self.load_orders(force_refresh=False)
        self.after(5000, self.schedule_orders_update)

    def add_order(self, order):
        status_storage = order.get("status")
        if status_storage not in ("completed", "canceled"):
            delivery_type = "Entrega" if order.get("deliveryType") == "delivery" else "Retirada"
            payment_method = {"cash": "Dinheiro", "card": "Cartão", "pix": "Pix"}.get(order.get("paymentMethod"), "N/A")
            address = order.get("address", "N/A")
            phone = (order.get("phone") or "").strip()
            self.tree.insert("", "end", values=(
                order["id"], order.get("customerName", "N/A"), phone, f"R$ {order.get('total', 0):.2f}",
                self._status_display(status_storage), delivery_type, address, payment_display_name(order.get("paymentMethod"))
            ))

    def update_order(self, order):
        delivery_type = "Entrega" if order.get("deliveryType") == "delivery" else "Retirada"
        payment_method = {"cash": "Dinheiro", "card": "Cartão", "pix": "Pix"}.get(order.get("paymentMethod"), "N/A")
        address = order.get("address", "N/A")
        status_storage = order.get("status")
        for item in self.tree.get_children():
            if self.tree.item(item)["values"][0] == order["id"]:
                if status_storage in ("completed", "canceled"):
                    self.tree.delete(item)
                else:
                    phone = (order.get("phone") or "").strip()
                    self.tree.item(item, values=(
                        order["id"], order.get("customerName", "N/A"), phone, f"R$ {order.get('total', 0):.2f}",
                        self._status_display(status_storage), delivery_type, address, payment_display_name(order.get("paymentMethod"))
                    ))
                break

    def update_order_status(self, order_id: str, new_status: str) -> bool:
        """
        Atualiza o status do pedido via API (backend),
        e o backend envia a mensagem de WhatsApp conforme sua lógica.
        """
        try:
            success = self.api.update_order(order_id, {"status": new_status})
            if success:
                self.load_orders(force_refresh=True)
            return bool(success)
        except Exception as e:
            logging.error(f"Erro ao atualizar status do pedido {order_id} para '{new_status}': {e}")
            messagebox.showerror("Erro", f"Falha ao atualizar status: {e}")
            return False

    # MODIFIED: Em vez de preencher o painel direito, agora abre o diálogo modal.
    def on_double_click(self, event):
        selected_item = self.tree.selection()
        if not selected_item:
            return

        order_id = self.tree.item(selected_item[0])["values"][0]
        order = self._orders_by_id.get(order_id)

        if order:
            # OrderDetailsDialog já se comporta como modal (grab_set + wait_window interno),
            # então não precisamos chamar wait_window aqui.
            OrderDetailsDialog(self, order)

    def connect_whatsapp(self):
        """
        Lógica antiga removida: abre o WhatsApp Web via WebView.
        """
        try:
            return self.open_whatsapp_webview()
        except Exception as e:
            logging.error(f"Erro ao consultar QR do WhatsApp: {e}")
            messagebox.showerror("Erro", f"Falha ao consultar WhatsApp: {e}")
            return

    def open_kds_web(self):
        """
        Abre o KDS em localhost, servido pelo próprio app desktop.
        """
        try:
            try:
                preferred_port = int(str(os.environ.get("KDS_LOCAL_PORT", "8765") or "8765"))
            except Exception:
                preferred_port = 8765
            base_url = self._kds_bridge.start(preferred_port=preferred_port).rstrip("/")
            ts = int(datetime.now().timestamp())
            url = f"{base_url}/kds?mode=local&v={ts}"

            webbrowser.open_new_tab(url)
        except Exception as e:
            logging.error(f"Erro ao abrir KDS web: {e}")
            messagebox.showerror("Erro", f"Não foi possível abrir o KDS web: {e}")

    def open_whatsapp_webview(self):
        """
        Abre uma janela WebView com o WhatsApp Web para conectar o número.
        Tenta usar pywebview; se não disponível, abre no navegador padrão.
        """
        try:
            import webview  # type: ignore
            webview.create_window(
                "WhatsApp Web",
                "https://web.whatsapp.com/",
                width=1100,
                height=800,
                resizable=True,
            )
            webview.start()
        except ImportError:
            try:
                import sys, subprocess
                subprocess.check_call([sys.executable, "-m", "pip", "install", "pywebview"], shell=False)
                import webview  # type: ignore
                webview.create_window(
                    "WhatsApp Web",
                    "https://web.whatsapp.com/",
                    width=1100,
                    height=800,
                    resizable=True,
                )
                webview.start()
            except Exception as e:
                logging.error(f"Falha ao usar pywebview: {e}")
                try:
                    import webbrowser
                    webbrowser.open_new("https://web.whatsapp.com/")
                except Exception:
                    messagebox.showerror("Erro", "Não foi possível abrir o WhatsApp Web.")
        except Exception as e:
            logging.error(f"Erro ao abrir WebView do WhatsApp: {e}")
            try:
                import webbrowser
                webbrowser.open_new("https://web.whatsapp.com/")
            except Exception:
                messagebox.showerror("Erro", "Não foi possível abrir o WhatsApp Web.")

    def _open_qr_window(self, b64_png: str):
        """Deprecated: QR flow removido. Método mantido por compatibilidade."""
        return

    def finalize_order(self, order_id_to_finalize: Optional[str] = None) -> bool:
        """Finalize the selected order and save it as a sale using the new data structure."""
        order_id = order_id_to_finalize
        if not order_id:
            selected = self.tree.selection()
            if not selected:
                messagebox.showerror("Erro", "Selecione um pedido!")
                return False
            order_id = self.tree.item(selected[0])["values"][0]

        order = self._orders_by_id.get(order_id)
        if not order:
            orders = self._fetch_orders(force_refresh=True)
            order = next((o for o in orders if o.get("id") == order_id), None)

        if not order:
            messagebox.showerror("Erro", "Pedido não encontrado!")
            return False
        if order.get("status") == "completed":
            messagebox.showwarning("Aviso", "Este pedido já foi finalizado!")
            return False

        # Garante que os itens sejam uma lista antes de processar
        items = order.get("items", [])
        if isinstance(items, str):
            try: items = json.loads(items)
            except json.JSONDecodeError: items = []
        if not isinstance(items, list): items = []
        if not items:
            messagebox.showwarning("Aviso", "O pedido está vazio!")
            return False
        order["items"] = items # Garante que a versão desserializada seja usada

        # Mapeia o método de pagamento do pedido. Adicione outros métodos se necessário.
        payment_mapping = {"cash": "Dinheiro", "card": "Cartão", "pix": "Pix"}
        payment_method_key = order.get("paymentMethod")
        payment_method_name = payment_mapping.get(payment_method_key)
        # Resolve métodos adicionais (ex.: Mercado Pago PIX/CARD)
        payment_method_name = payment_display_name(order.get("paymentMethod"))
        if payment_method_name == "N/A":
            messagebox.showerror("Erro", f"Mtodo de pagamento '{payment_method_key}' no reconhecido.")
            return False

        if not payment_method_name:
            messagebox.showerror("Erro", f"Método de pagamento '{payment_method_key}' não reconhecido.")
            return False

        # Calcula totais
        total = sum(float(item.get("price", 0)) * int(item.get("quantity", 0)) for item in order["items"])
        subtotal = total # Assumindo que subtotal é igual ao total antes de descontos/acréscimos

        if not messagebox.askyesno(
            "Finalizar Venda", f"Confirmar venda?\nTotal: R$ {total:.2f}\nPagamento: {payment_method_name}", icon="question"
        ):
            return False

        try:
            self.show_processing("Processando venda...")

            # --- NOVA ESTRUTURA DE DADOS DA VENDA ---
            sale_data = {
                "customerId": order.get("customerId", ""),
                "customerName": order.get("customerName", "N/A"),
                "date": datetime.now().isoformat(),
                "discount": 0,
                "items": [
                    {
                        "id": item.get("productId", ""),
                        "name": item.get("name", "N/A"),
                        "price": float(item.get("price", 0)),
                        "productId": item.get("productId", ""),
                        "quantity": int(item.get("quantity", 0)),
                        "subtotal": float(item.get("subtotal", 0)),
                        "observation": "" # Adicionado campo 'observation'
                    } for item in order["items"]
                ],
                "paymentMethods": [{
                    "amount": float(total),
                    "method": payment_method_name
                }],
                "saleNumber": str(self.pdv_main.counter),
                "signatureUrl": "", # Adicionado campo 'signatureUrl'
                "subtotal": float(subtotal),
                "surcharge": 0,
                "total": float(total),
                "userId": self.pdv_main.user.get("userId", "unknown"),
                "vendor": self.pdv_main.vendor_var.get() if hasattr(self.pdv_main, "vendor_var") else "N/A",
                "vendorId": self.pdv_main.vendor_mapping.get(self.pdv_main.vendor_var.get(), "") if hasattr(self.pdv_main, "vendor_mapping") else "",
                "orderId": order.get("id", "")
            }
            logging.debug(f"Sale data prepared: {sale_data}")

            if not self.firestore.save_sale(sale_data):
                logging.error("Failed to save sale to Firestore")
                messagebox.showerror("Erro", "Falha ao salvar a venda!")
                self.hide_processing()
                return False

            if not self.firestore.update_order(order_id, {"status": "completed"}):
                logging.warning("Sale saved, but failed to update order status")
                messagebox.showwarning("Aviso", "Venda finalizada, mas falha ao atualizar o status do pedido!")
            else:
                logging.info(f"Order {order_id} marked as completed")

            self.pdv_main.counter += 1
            establishment_data = self.firestore.get_establishment_info() or {
                "tradeName": "Smart Point PDV", "cnpj": "00.000.000/0000-00",
                "address": "Rua Exemplo, 123, Cidade, Estado", "phone": "(11) 1234-5678"
            }
            # Adapte a impressão do recibo se a estrutura dos dados de pagamento mudou para ela também
            self.pdv_main.print_receipt(sale_data, establishment_data)
            self.load_orders()
            messagebox.showinfo("Sucesso", "Venda finalizada com sucesso!")
            return True

        except Exception as e:
            logging.error(f"Error finalizing sale: {str(e)}")
            messagebox.showerror("Erro", f"Falha ao finalizar a venda: {str(e)}")
            return False
        finally:
            self.hide_processing()
        return False


    def show_processing(self, message):
        pass

    def hide_processing(self):
        pass
