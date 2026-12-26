import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import customtkinter as ctk
import requests
import json
import os
from dotenv import load_dotenv

load_dotenv()
from datetime import datetime, timezone
import platform
IS_WINDOWS = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
ESC_POS_MAX_WIDTH = int(os.environ.get("ESC_POS_WIDTH", "576"))
# Tamanho da logo no recibo (ESC/POS): por padrão 35% da largura
try:
    _escpos_logo_scale = float(os.environ.get("ESC_POS_LOGO_SCALE", "0.35"))
except Exception:
    _escpos_logo_scale = 0.35
_escpos_logo_scale = max(0.2, min(1.0, _escpos_logo_scale))
ESC_POS_LOGO_WIDTH = int(ESC_POS_MAX_WIDTH * _escpos_logo_scale)

# Tamanho da logo no Windows (GDI) em pixels
WIN_LOGO_MAX_WIDTH = int(os.environ.get("WIN_LOGO_WIDTH", "220"))
SIGNATURE_PRINT_WIDTH = max(180, min(ESC_POS_MAX_WIDTH, int(os.environ.get("SIGNATURE_PRINT_WIDTH", "360"))))
SIGNATURE_PRINT_HEIGHT = max(70, int(os.environ.get("SIGNATURE_PRINT_HEIGHT", "120")))
SIGNATURE_PRINT_MARGIN = max(4, int(os.environ.get("SIGNATURE_PRINT_MARGIN", "10")))

# Importa APIs de impressão do Windows somente no Windows
if IS_WINDOWS:
    import win32print  # type: ignore
    import win32ui     # type: ignore
    import win32api    # type: ignore
else:
    win32print = None
    win32ui = None
    win32api = None
import matplotlib.pyplot as plt
from PIL import Image, ImageTk, ImageDraw, ImageFont, ImageGrab
# ImageWin existe apenas no Windows
if IS_WINDOWS:
    from PIL import ImageWin  # type: ignore
else:
    ImageWin = None
import qrcode
import barcode
from barcode.writer import ImageWriter
import base64, io
import uuid
from pix_qrcode import PixQRCodeGenerator
from tables import TableManagementPanel
from api_client import ApiClient
from auth_utils import load_user_data, save_user_data, remove_user_data, FIREBASE_API_KEY
from orders import OrdersManagementPanel
from customer_management import CustomerManagementPanel, CustomerRegistrationDialog
from vendor_management import VendorRegistrationWindow, VendorManagementPanel
from supplier_management import SupplierManagementPanel
from products import ProductManagementPanel, ProductRegistrationWindow
from ReportsPanel import ReportsPanel
from sales_consultant import SalesConsultantPanel
from custom_messagebox import CustomMessageBox
from establishment_info import EstablishmentInfoPanel
from integrations import IntegrationsPanel, _get_user_doc, _from_firestore_value
from payment_methods import PaymentMethodsPanel
from categorys import CategoryManagementPanel
from collections_panel import CollectionManagementPanel
from fiado import DebtsDialog, FiadoManagementPanel
from modifiers import ModifierManagementPanel
from online_catalog import OnlineCatalogPanel
from help import HelpPanel
from cart import SelectSizeDialog, add_to_cart, update_cart_display
from stock_consultation import StockConsultationPanel
import threading
import time
from google.cloud import firestore
import webbrowser
import subprocess
import tempfile
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed


# --- Compatibilidade CustomTkinter / DPI (principalmente no Windows) ---
# 1) TK Toplevels ainda existem em alguns fluxos; queremos evitar que
#    o ScalingTracker do CustomTkinter tente fazer operações especiais
#    de DPI neles. Em vez de remendar Toplevel, desativamos o ajuste
#    automático de DPI do CustomTkinter e usamos apenas o scaling fixo
#    configurado abaixo.
try:
    from customtkinter.windows.widgets.scaling import scaling_tracker as _ctk_scaling_tracker

    def _disable_ctk_auto_scaling_on_windows():
        if IS_WINDOWS:
            try:
                _ctk_scaling_tracker.ScalingTracker.check_dpi_scaling = lambda self: None  # type: ignore[assignment]
            except Exception:
                pass
    _disable_ctk_auto_scaling_on_windows()
except Exception:
    # Se a estrutura interna mudar em versões futuras do CustomTkinter,
    # simplesmente ignoramos e seguimos com o comportamento padrão.
    pass


def show_trial_expired_overlay(root):
    try:
        win = ctk.CTkToplevel(root)
        win.title("Smart Point PDV")
        # mantém referência para evitar GC do Toplevel
        try:
            root._trial_overlay = win
        except Exception:
            pass
        # Centralizada e não redimensionável
        try:
            sw = win.winfo_screenwidth(); sh = win.winfo_screenheight()
            w, h = 680, 380
            x = max(0, (sw - w) // 2); y = max(0, (sh - h) // 2)
            win.geometry(f"{w}x{h}+{x}+{y}")
            win.resizable(False, False)
        except Exception:
            pass
        win.configure(fg_color="#0b1220")
        win.protocol("WM_DELETE_WINDOW", lambda: root.destroy())
        win.attributes('-topmost', True)
        try:
            win.grab_set()
        except Exception:
            pass

        container = tk.Frame(win, bg="#0b1220")
        container.pack(expand=True, fill="both", padx=16, pady=16)

        # Card visual
        card = tk.Frame(container, bg="#111827", bd=0, highlightthickness=0)
        card.pack(expand=True)

        tk.Frame(card, bg="#6366F1", height=6, bd=0, highlightthickness=0).pack(fill="x")
        content = tk.Frame(card, bg="#111827")
        content.pack(padx=24, pady=24)

        tk.Label(content, text="Teste grátis encerrado", fg="#FFFFFF", bg="#111827", font=("Arial", 20, "bold")).pack(pady=(4, 8))
        tk.Label(content,
                 text="O período gratuito de 7 dias terminou. Ative sua licença para continuar usando o PDV.",
                 fg="#cbd5e1", bg="#111827", font=("Arial", 12), wraplength=560, justify="center").pack(pady=(0, 12))

        # Contato clicável
        def _open_support():
            try:
                webbrowser.open("mailto:suporte@example.test")
            except Exception:
                pass
        contact = tk.Label(content, text="suporte@example.test", fg="#93c5fd", bg="#111827",
                           font=("Arial", 11, "underline"), cursor="hand2")
        contact.bind("<Button-1>", lambda e: _open_support())
        contact.pack(pady=(0, 12))

        actions = tk.Frame(content, bg="#111827")
        actions.pack(pady=(6, 0))

        def _open_plans():
            try:
                u = load_user_data() or {}
                id_token = u.get('idToken') or ''
                refresh_token = u.get('refreshToken') or ''
                base = os.environ.get('API_BASE_URL') or 'http://127.0.0.1:5000'
                base = base.rstrip('/')
                api = ApiClient(base_url=base, id_token=id_token, refresh_token=refresh_token)
                resp = api._request('POST', 'integrations/stripe/checkout', data={})
                if isinstance(resp, dict) and resp.get('url'):
                    webbrowser.open(resp['url'])
                else:
                    try:
                        messagebox.showerror('Erro', 'Não foi possível iniciar o checkout. Tente novamente.')
                    except Exception:
                        pass
            except Exception as e:
                try:
                    messagebox.showerror('Erro', f'Falha ao iniciar checkout: {e}')
                except Exception:
                    pass

        tk.Button(actions, text="Ativar Licença", font=("Arial", 11, "bold"),
                  bg="#22c55e", fg="#0b1220", activebackground="#16a34a", activeforeground="#0b1220",
                  relief="flat", padx=16, pady=6, cursor="hand2", command=_open_plans).pack(side="left", padx=8)
        tk.Button(actions, text="Fechar PDV", font=("Arial", 11, "bold"),
                  bg="#ef4444", fg="#ffffff", activebackground="#dc2626", activeforeground="#ffffff",
                  relief="flat", padx=16, pady=6, cursor="hand2", command=lambda: root.destroy()).pack(side="left", padx=8)

        # Botão para revalidar a licença sem reiniciar
        def _verify_activation():
            try:
                u = load_user_data() or {}
                id_token = u.get('idToken') or ''
                refresh_token = u.get('refreshToken') or ''
                base = os.environ.get('API_BASE_URL') or 'http://127.0.0.1:5000'
                base = base.rstrip('/')
                api = ApiClient(base_url=base, id_token=id_token, refresh_token=refresh_token)
                status = api.get_trial_status() or {}
                if bool(status.get('active', False)):
                    try:
                        win.grab_release()
                    except Exception:
                        pass
                    try:
                        win.destroy()
                    except Exception:
                        pass
                    try:
                        root.iconify()
                    except Exception:
                        pass
                    try:
                        main_window = ctk.CTkToplevel(root)
                        PDVMainWindow(main_window, u, root, api)
                    except Exception as e:
                        try:
                            messagebox.showerror('Erro', f'Falha ao abrir o PDV: {e}')
                        except Exception:
                            pass
                else:
                    try:
                        messagebox.showinfo('Verificar', 'Pagamento ainda não confirmado. Aguarde alguns segundos e tente novamente.')
                    except Exception:
                        pass
            except Exception as e:
                try:
                    messagebox.showerror('Erro', f'Não foi possível verificar: {e}')
                except Exception:
                    pass

        tk.Button(actions, text='Já ativei, verificar', font=("Arial", 11, "bold"),
                  bg="#f59e0b", fg="#0b1220", activebackground="#d97706", activeforeground="#0b1220",
                  relief="flat", padx=16, pady=6, cursor="hand2", command=_verify_activation).pack(side="left", padx=8)

        try:
            win.transient(root)
            win.lift()
            win.focus_force()
            try:
                win.deiconify()
                win.update_idletasks()
                win.update()
            except Exception:
                pass
        except Exception:
            pass
    except Exception:
        # Fallback simples
        try:
            messagebox.showwarning("Teste grátis", "Seu teste grátis acabou.")
        except Exception:
            pass

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")
# Escala padrão próxima ao Tkinter "puro"
try:
    ctk.set_widget_scaling(1.15)   # widgets ~15% maiores
    ctk.set_window_scaling(1.05)   # fontes ~5% maiores
except Exception:
    pass

# Configuração Firebase
FIREBASE_AUTH_DOMAIN = os.getenv("FIREBASE_AUTH_DOMAIN", "")
FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", "")

# --- Utilitários de impressão por SO ---
def _mac_get_default_printer():
    try:
        out = subprocess.run(["lpstat", "-d"], capture_output=True, text=True, check=False)
        if out.stdout:
            # ex: "system default destination: HP_DeskJet"
            parts = out.stdout.strip().split(":", 1)
            if len(parts) == 2:
                return parts[1].strip()
        # fallback env var
        envp = os.environ.get("PRINTER")
        if envp:
            return envp
        # fallback: primeira impressora disponível
        plist = _mac_list_printers()
        return plist[0] if plist else None
    except Exception:
        return os.environ.get("PRINTER")

def _mac_list_printers():
    try:
        out = subprocess.run(["lpstat", "-p"], capture_output=True, text=True, check=False)
        printers = []
        for line in (out.stdout or "").splitlines():
            # ex: "printer HP_DeskJet is idle.  enabled since Fri ..."
            tokens = line.strip().split()
            if len(tokens) >= 2 and tokens[0] == "printer":
                printers.append(tokens[1])
        return printers
    except Exception:
        return []

def _mac_lpr_print_file(path, printer=None):
    try:
        cmd = ["lpr", "-o", "raw"]
        if printer:
            cmd.extend(["-P", printer])
        cmd.append(path)
        subprocess.run(cmd, check=False)
        return True
    except Exception as e:
        print(f"Erro ao imprimir via lpr: {e}")
        return False

def _mac_find_font():
    # Tenta fontes monospace comuns no macOS
    candidates = [
        ("/System/Library/Fonts/Menlo.ttc", 0),
        ("/System/Library/Fonts/Monaco.ttf", None),
        ("/Library/Fonts/Courier New.ttf", None),
    ]
    for path, index in candidates:
        try:
            if os.path.exists(path):
                return ImageFont.truetype(path, 22, index=index) if index is not None else ImageFont.truetype(path, 22)
        except Exception:
            continue
    try:
        # Fallback genérico do PIL
        return ImageFont.load_default()
    except Exception:
        return None

def _render_text_to_image(text, width_px=576, padding=16, line_spacing=6):
    try:
        content = text if isinstance(text, str) else str(text)
        lines = content.split("\n")
        font = _mac_find_font()
        if font is None:
            font = ImageFont.load_default()
        # Estima altura total
        dummy_img = Image.new("L", (width_px, 10), 255)
        draw = ImageDraw.Draw(dummy_img)
        line_heights = []
        max_line_w = 0
        for ln in lines:
            w, h = draw.textbbox((0,0), ln, font=font)[2:]
            max_line_w = max(max_line_w, w)
            line_heights.append(h)
        total_h = sum(line_heights) + padding * 2 + line_spacing * max(0, len(lines)-1)
        img_w = max(width_px, max_line_w + padding * 2)

        img = Image.new("L", (img_w, total_h), 255)
        draw2 = ImageDraw.Draw(img)
        y = padding
        for i, ln in enumerate(lines):
            draw2.text((padding, y), ln, font=font, fill=0)
            y += line_heights[i] + line_spacing
        # Converte para RGB para melhor compatibilidade de filtro
        img_rgb = img.convert("RGB")
        tf = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp_path = tf.name
        tf.close()
        img_rgb.save(tmp_path, format="PNG")
        return tmp_path
    except Exception as e:
        print(f"Erro ao renderizar imagem do recibo: {e}")
        return None

def _escpos_init_bytes():
    # ESC @ (initialize)
    return b"\x1b@"

def _escpos_select_codepage_bytes():
    # ESC t n  -> 16 = CP1252 (com acentos comuns em PT-BR)
    return b"\x1bt\x10"

def _escpos_align(n: int = 0) -> bytes:
    # ESC a n  -> 0 left, 1 center, 2 right
    try:
        n = int(n)
    except Exception:
        n = 0
    if n not in (0, 1, 2):
        n = 0
    return b"\x1ba" + bytes([n])

def _escpos_cut_bytes(full=True):
    # Alimenta um pouco e corta: GS V m
    feed = b"\n\n\n"
    return feed + (b"\x1dV\x00" if full else b"\x1dV\x01")

def _escpos_text_bytes(text: str) -> bytes:
    # Garante quebras e codificação CP1252; ignora chars não suportados
    if not isinstance(text, str):
        text = str(text)
    # Normaliza quebras para \n
    data = text.replace("\r\n", "\n").replace("\r", "\n")
    try:
        encoded = data.encode("cp1252", errors="ignore")
    except Exception:
        encoded = data.encode("latin-1", errors="ignore")
    return encoded

def _escpos_image_bytes(pil_img, max_width=ESC_POS_MAX_WIDTH) -> bytes:
    try:
        # Remove transparência para fundo branco e prepara para 1-bit
        img = _flatten_transparency(pil_img)
        img = img.convert("L")
        # Redimensiona mantendo proporção
        if img.width > max_width:
            ratio = max_width / float(img.width)
            img = img.resize((max_width, int(img.height * ratio)), Image.Resampling.LANCZOS)
        # Binariza
        img = img.convert("1")
        w, h = img.size
        # Bytes por linha (múltiplos de 8 pixels)
        bytes_per_row = (w + 7) // 8
        # GS v 0 m xL xH yL yH data
        m = 0  # normal
        xL = bytes_per_row & 0xFF
        xH = (bytes_per_row >> 8) & 0xFF
        yL = h & 0xFF
        yH = (h >> 8) & 0xFF
        header = b"\x1dv0" + bytes([m, xL, xH, yL, yH])
        # Monta data row by row
        pixels = img.load()
        body = bytearray()
        for y in range(h):
            byte = 0
            bit_count = 0
            for x in range(w):
                # Em PIL 1-bit, pixel 0 é preto, 255 é branco
                pixel_on = 1 if pixels[x, y] == 0 else 0
                byte = (byte << 1) | pixel_on
                bit_count += 1
                if bit_count == 8:
                    body.append(byte)
                    byte = 0
                    bit_count = 0
            if bit_count != 0:
                # completa byte à esquerda
                byte = byte << (8 - bit_count)
                body.append(byte)
        return header + bytes(body)
    except Exception as e:
        print(f"Erro ao gerar ESC/POS de imagem: {e}")
        return b""

def _mac_print_escpos_bytes(data: bytes, printer=None) -> bool:
    try:
        # Tenta enviar por stdin para lpr com -o raw; fallback para arquivo
        cmd = ["lpr", "-o", "raw"]
        if printer:
            cmd.extend(["-P", printer])
        try:
            res = subprocess.run(cmd, input=data, check=False)
            if res.returncode == 0:
                return True
        except Exception:
            pass
        with tempfile.NamedTemporaryFile(delete=False) as tf:
            tf.write(data)
            tmp_path = tf.name
        ok = _mac_lpr_print_file(tmp_path, printer=printer)
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
        return ok
    except Exception as e:
        print(f"Erro ao enviar ESC/POS via lpr: {e}")
        return False

def _mac_print_text(text, printer=None):
    try:
        payload = _escpos_init_bytes() + _escpos_select_codepage_bytes() + _escpos_text_bytes(text) + _escpos_cut_bytes()
        return _mac_print_escpos_bytes(payload, printer=printer)
    except Exception as e:
        print(f"Erro ao imprimir texto no macOS (ESC/POS): {e}")
        return False

def _mac_print_image(image_path, printer=None):
    try:
        img = Image.open(image_path)
        esc = _escpos_init_bytes() + _escpos_select_codepage_bytes() + _escpos_image_bytes(img, max_width=ESC_POS_MAX_WIDTH) + _escpos_cut_bytes()
        return _mac_print_escpos_bytes(esc, printer=printer)
    except Exception as e:
        print(f"Erro ao imprimir imagem no macOS (ESC/POS): {e}")
        return False

def _load_image_from_url_or_path(ref: str):
    try:
        if not ref:
            return None
        if os.path.exists(ref):
            return Image.open(ref)
        if str(ref).lower().startswith("http"):
            resp = requests.get(ref, stream=True, timeout=10)
            resp.raise_for_status()
            from io import BytesIO
            return Image.open(BytesIO(resp.content))
    except Exception as e:
        print(f"Erro ao carregar imagem '{ref}': {e}")
    return None


def _flatten_transparency(img: Image.Image, bg=(255, 255, 255)) -> Image.Image:
    try:
        if img.mode in ("RGBA", "LA"):
            bg_img = Image.new("RGBA", img.size, bg + (255,))
            bg_img.paste(img, mask=img.split()[-1])
            return bg_img.convert("RGB")
        if img.mode == "P" and "transparency" in img.info:
            img = img.convert("RGBA")
            bg_img = Image.new("RGBA", img.size, bg + (255,))
            bg_img.paste(img, mask=img.split()[-1])
            return bg_img.convert("RGB")
        if img.mode != "RGB":
            return img.convert("RGB")
        return img
    except Exception:
        try:
            return img.convert("RGB")
        except Exception:
            return img


def _crop_signature_content(img: Image.Image, padding: int = 12, dark_threshold: int = 235) -> Image.Image:
    try:
        base = _flatten_transparency(img)
        gray = base.convert("L")
        width, height = gray.size
        pixels = gray.load()

        min_dark_per_row = max(3, width // 120)
        min_dark_per_col = max(3, height // 60)

        top = bottom = left = right = None

        for y in range(height):
            dark_count = 0
            for x in range(width):
                if pixels[x, y] < dark_threshold:
                    dark_count += 1
                    if dark_count >= min_dark_per_row:
                        top = y
                        break
            if top is not None:
                break

        for y in range(height - 1, -1, -1):
            dark_count = 0
            for x in range(width):
                if pixels[x, y] < dark_threshold:
                    dark_count += 1
                    if dark_count >= min_dark_per_row:
                        bottom = y
                        break
            if bottom is not None:
                break

        for x in range(width):
            dark_count = 0
            for y in range(height):
                if pixels[x, y] < dark_threshold:
                    dark_count += 1
                    if dark_count >= min_dark_per_col:
                        left = x
                        break
            if left is not None:
                break

        for x in range(width - 1, -1, -1):
            dark_count = 0
            for y in range(height):
                if pixels[x, y] < dark_threshold:
                    dark_count += 1
                    if dark_count >= min_dark_per_col:
                        right = x
                        break
            if right is not None:
                break

        if None in (top, bottom, left, right):
            return base

        crop_box = (
            max(0, left - padding),
            max(0, top - padding),
            min(width, right + padding + 1),
            min(height, bottom + padding + 1),
        )
        return base.crop(crop_box)
    except Exception:
        try:
            return _flatten_transparency(img)
        except Exception:
            return img


def _prepare_signature_for_print(
    img: Image.Image,
    target_width: int = SIGNATURE_PRINT_WIDTH,
    target_height: int = SIGNATURE_PRINT_HEIGHT,
    margin: int = SIGNATURE_PRINT_MARGIN,
) -> Image.Image:
    try:
        cropped = _crop_signature_content(img)
        box_w = max(1, target_width - (margin * 2))
        box_h = max(1, target_height - (margin * 2))

        if cropped.width <= 0 or cropped.height <= 0:
            return cropped

        scale = min(box_w / float(cropped.width), box_h / float(cropped.height))
        scale = max(scale, 0.01)

        new_w = max(1, int(round(cropped.width * scale)))
        new_h = max(1, int(round(cropped.height * scale)))
        resample = Image.Resampling.LANCZOS if scale <= 1 else Image.Resampling.BICUBIC
        resized = cropped.resize((new_w, new_h), resample)

        canvas = Image.new("RGB", (target_width, target_height), "white")
        offset_x = max(0, (target_width - new_w) // 2)
        offset_y = max(0, (target_height - new_h) // 2)
        canvas.paste(resized, (offset_x, offset_y))
        return canvas
    except Exception:
        try:
            return _crop_signature_content(img)
        except Exception:
            return img


def _escpos_build_receipt(text: str, signature_path: str | None = None, logo_ref: str | None = None) -> bytes:
    try:
        payload = bytearray()
        payload += _escpos_init_bytes()
        payload += _escpos_select_codepage_bytes()
        # Logo opcional no topo
        if logo_ref:
            try:
                logo_img = _load_image_from_url_or_path(logo_ref)
                if logo_img:
                    # Centraliza logo
                    payload += _escpos_align(1)
                    payload += _escpos_image_bytes(logo_img, max_width=ESC_POS_LOGO_WIDTH)
                    payload += _escpos_align(0)
                    payload += b"\n"
            except Exception as e:
                print(f"Aviso: não foi possível anexar logo: {e}")

        payload += _escpos_text_bytes(text)
        payload += b"\n\n"  # espaço entre texto e imagem
        if signature_path and os.path.exists(signature_path):
            try:
                img = _prepare_signature_for_print(Image.open(signature_path))
                # Texto acima da assinatura
                payload += _escpos_text_bytes("Assinatura do Cliente:\n")
                payload += _escpos_align(1)
                payload += _escpos_image_bytes(img, max_width=ESC_POS_MAX_WIDTH)
                payload += _escpos_align(0)
                payload += b"\n"
            except Exception as e:
                print(f"Aviso: não foi possível anexar imagem de assinatura: {e}")
        payload += _escpos_cut_bytes()
        return bytes(payload)
    except Exception as e:
        print(f"Erro ao montar ESC/POS do recibo: {e}")
        return b""


# --- Função de Impressão Direta ---
def imprimir_recibo(content, tipo="recibo"):
    try:
        if IS_WINDOWS and win32print and win32ui:
            # Obtém a impressora padrão
            printer_name = win32print.GetDefaultPrinter()
            hprinter = win32ui.CreateDC()
            hprinter.CreatePrinterDC(printer_name)
            hprinter.StartDoc("Impressão PDV")
            hprinter.StartPage()

            # Se for uma imagem
            if isinstance(content, str) and os.path.exists(content) and content.lower().endswith((".png", ".jpg", ".jpeg", ".bmp", ".gif")):
                bmp = Image.open(content)
                bmp = _flatten_transparency(bmp)
                dib = ImageWin.Dib(bmp)
                width, height = bmp.size
                x, y = 10, 10  # Posição inicial de impressão
                dib.draw(hprinter.GetHandleOutput(), (x, y, x + width, y + height))

            # Para recibos de venda (formato normal, não de etiqueta)
            elif tipo == "recibo":
                font = win32ui.CreateFont({"name": "Sans Serif", "height": 28, "weight": 800})
                hprinter.SelectObject(font)
                y = 50
                for linha in str(content).split('\n'):
                    hprinter.TextOut(20, y, linha)
                    y += 50

            # Para etiquetas de código de barras (formato menor)
            elif tipo == "etiqueta":
                font = win32ui.CreateFont({"name": "Arial", "height": 26, "weight": 1200})
                hprinter.SelectObject(font)
                hprinter.TextOut(10, 10, str(content))

            # Caso padrão para outros tipos de conteúdo
            else:
                font = win32ui.CreateFont({"name": "Arial", "height": 24, "weight": 700})
                hprinter.SelectObject(font)
                hprinter.TextOut(100, 100, str(content))

            hprinter.EndPage()
            hprinter.EndDoc()
            hprinter.DeleteDC()
            return True

        # macOS: imprime via CUPS (lpr)
        if IS_MAC:
            printer = _mac_get_default_printer()
            if isinstance(content, str) and os.path.exists(content) and content.lower().endswith((".png", ".jpg", ".jpeg", ".bmp", ".gif", ".pdf")):
                return _mac_print_image(content, printer=printer)
            else:
                # Trata como texto (recibo, etiqueta ou genérico)
                text = str(content)
                return _mac_print_text(text, printer=printer)

        # Outros SOs: tenta lpr genérico como fallback
        printer = os.environ.get("PRINTER")
        if isinstance(content, str) and os.path.exists(content):
            return _mac_lpr_print_file(content, printer=printer)
        return _mac_print_text(str(content), printer=printer)

    except Exception as e:
        print("Erro ao imprimir:", e)
        return False

# --- INÍCIO: CÓDIGO MODIFICADO - JANELA DE PAGAMENTO DIVIDIDO COM DESIGN APRIMORADO ---
class SplitPaymentDialog(simpledialog.Dialog):
    """
    Um modal de pagamento que permite múltiplos métodos de pagamento,
    com um atalho F10 "inteligente" para finalização.
    """
    def __init__(self, parent, total_amount, api_client, available_methods=None):
        self.total_amount = total_amount
        self.api_client = api_client
        self.paid_amount = 0.0
        self.payments = []
        try:
            self.available_methods = list(available_methods or ["DINHEIRO", "PIX", "DÉBITO", "CRÉDITO", "FIADO"])
        except Exception:
            self.available_methods = ["DINHEIRO", "PIX", "DÉBITO", "CRÉDITO", "FIADO"]

        # --- Paleta de Cores e Fontes baseada na imagem ---
        self.COLORS = {
            "bg": "#ffffff",
            "white": "#ffffff",
            "header_bg": "#0d3b66", # Azul escuro
            "header_fg": "#ffffff",
            "button_bg": "#1e619e", # Azul dos botões
            "button_fg": "#ffffff",
            "finalize_bg": "#f9842c", # Laranja
            "finalize_fg": "#ffffff",
            "cancel_fg": "#f9842c", # Laranja para texto
            "text_primary": "#000000",
            "border": "#cccccc"
        }
        self.FONTS = {
            "header": ("Arial", 14, "bold"),
            "total_label": ("Arial", 12),
            "total_value": ("Arial", 14, "bold"),
            "entry": ("Arial", 20),
            "button": ("Arial", 10, "bold"),
            "label": ("Arial", 10),
        }

        super().__init__(parent, "Pagamento")

    def body(self, master):
        self.resizable(False, False)
        try:
            master.configure(bg=self.COLORS["bg"])  # compat com tk
        except Exception:
            pass

        # --- Header ---
        header_frame = ctk.CTkFrame(master, fg_color=self.COLORS["header_bg"])
        header_frame.pack(fill="x")
        ctk.CTkLabel(header_frame, text="PAGAMENTO", text_color=self.COLORS["header_fg"], font=self.FONTS["header"]).pack(pady=10)

        # Container principal para o conteúdo
        content_frame = ctk.CTkFrame(master, fg_color=self.COLORS["bg"])
        content_frame.pack(fill="both", expand=True)

        # --- Seção de Totais ---
        totals_frame = ctk.CTkFrame(content_frame, fg_color=self.COLORS["bg"])
        totals_frame.pack(fill="x", pady=(5, 15))
        try:
            totals_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)
        except Exception:
            pass

        ctk.CTkLabel(totals_frame, text="TOTAL:", font=self.FONTS["total_label"]).grid(row=0, column=0, sticky="e")
        self.total_value_label = ctk.CTkLabel(totals_frame, text=self._format_currency(self.total_amount), font=self.FONTS["total_value"])
        self.total_value_label.grid(row=0, column=1, sticky="w")

        ctk.CTkLabel(totals_frame, text="RESTANTE:", font=self.FONTS["total_label"]).grid(row=0, column=2, sticky="e")
        self.remaining_value_label = ctk.CTkLabel(totals_frame, text=self._format_currency(self.total_amount), font=self.FONTS["total_value"], text_color="#c00")
        self.remaining_value_label.grid(row=0, column=3, sticky="w")

        # --- Campo de Valor ---
        self.amount_var = tk.StringVar(value=f"{self.total_amount:.2f}".replace('.', ','))
        self.amount_entry = ctk.CTkEntry(content_frame, font=self.FONTS["entry"], justify="center", textvariable=self.amount_var, height=36)
        self.amount_entry.pack(fill="x", pady=(0, 15))
        # Sanitiza entrada no keyrelease
        self.amount_entry.bind("<KeyRelease>", lambda e: self._sanitize_amount())

        # --- Botões de Pagamento ---
        ctk.CTkLabel(content_frame, text="Selecione um tipo de pagamento:", font=self.FONTS["label"]).pack(pady=(0, 10))

        buttons_frame = ctk.CTkFrame(content_frame, fg_color=self.COLORS["bg"])
        buttons_frame.pack(pady=5)
        # Ajusta as formas de pagamento com base nas configurações habilitadas
        try:
            payment_methods = list(self.available_methods)
        except Exception:
            payment_methods = ["DINHEIRO", "PIX", "DÉBITO", "CRÉDITO", "FIADO"]

        payment_methods = ["DINHEIRO", "PIX", "DÉBITO", "CRÉDITO", "FIADO"]
        self.payment_buttons = []

        for i, method in enumerate(self.available_methods if hasattr(self, 'available_methods') else payment_methods):
            row, col = divmod(i, 2)
            btn = ctk.CTkButton(buttons_frame, text=method, font=self.FONTS["button"],
                                fg_color=self.COLORS["button_bg"], text_color=self.COLORS["button_fg"],
                                width=160, height=36, command=lambda m=method: self._add_payment(m))
            btn.grid(row=row, column=col, padx=5, pady=5)
            self.payment_buttons.append(btn)

        # --- Observação da Venda ---
        ctk.CTkLabel(content_frame, text="Observação da venda:", font=self.FONTS["label"]).pack(pady=(15, 5), anchor="w")

        obs_frame = ctk.CTkFrame(content_frame, fg_color=self.COLORS["white"])
        obs_frame.pack(fill="x")
        self.observation_text = tk.Text(obs_frame, height=3, font=self.FONTS["label"], relief="flat", bd=0)
        self.observation_text.pack(fill="x", expand=True)

        return self.amount_entry # Foco inicial no campo de valor

    def buttonbox(self):
        # --- Botões de Ação (Cancelar/Finalizar) ---
        box = ctk.CTkFrame(self, fg_color=self.COLORS["bg"])

        cancel_button = ctk.CTkButton(box, text="CANCELAR", font=self.FONTS["button"],
                                      fg_color=self.COLORS["bg"], text_color=self.COLORS["cancel_fg"],
                                      hover_color="#e5e7eb", height=36, command=self.cancel)
        cancel_button.pack(side="left", padx=(0, 10))

        # Botão Finalizar com texto (F10)
        self.finalize_button = ctk.CTkButton(box, text="FINALIZAR (F10)", font=self.FONTS["button"],
                                             fg_color=self.COLORS["finalize_bg"], text_color=self.COLORS["finalize_fg"],
                                             width=140, height=36, state="disabled", command=self.ok)
        self.finalize_button.pack(side="right")

        box.pack(fill="x")

        # --- VINCULANDO OS ATALHOS ---
        self.bind("<F10>", self._handle_f10_press)
        self.bind("<Escape>", lambda event: self.cancel())

    def _handle_f10_press(self, event=None):
        """Só executa a finalização se o botão 'Finalizar' estiver ativo."""
        try:
            state = self.finalize_button.cget("state")
        except Exception:
            try:
                state = self.finalize_button['state']
            except Exception:
                state = None
        if str(state) == 'normal':
            self.ok()
        # Impede que o som de "erro" do sistema toque se o botão estiver desativado
        return "break"

    def _format_currency(self, value):
        """Formata um valor float para a moeda brasileira (R$ 1.234,56)."""
        return f"R${value:,.2f}".replace(",", "v").replace(".", ",").replace("v", ".")

    def _validate_input(self, value_if_allowed):
        """Permite apenas a entrada de números e uma única vírgula."""
        if not value_if_allowed:
            return True
        try:
            if value_if_allowed.count(',') > 1:
                return False
            float(value_if_allowed.replace(',', '.'))
            return True
        except ValueError:
            return False

    def _sanitize_amount(self):
        try:
            txt = (self.amount_var.get() or "").strip()
            # Mantém apenas dígitos e vírgula
            import re
            cleaned = re.sub(r"[^0-9,]", "", txt)
            # Limita a uma única vírgula
            if cleaned.count(',') > 1:
                first = cleaned.find(',')
                cleaned = cleaned[:first+1] + cleaned[first+1:].replace(',', '')
            if cleaned != txt:
                self.amount_var.set(cleaned)
        except Exception:
            pass

    def _get_mp_access_token(self):
        """Tenta obter o access_token do Mercado Pago do Firestore (campo users/<id>/mercado_pago)."""
        try:
            user_obj = load_user_data() or {}
            # Coleta possíveis IDs de documento em 'users'
            candidate_ids = []
            # 1) ownerId vindo do usuário (se existir)
            for k in ("ownerId", "owner_id", "owner"):
                if user_obj.get(k):
                    candidate_ids.append(user_obj.get(k))
            # 2) establishment.ownerId do backend
            try:
                if getattr(self, "api_client", None):
                    est = self.api_client.get_establishment_info() or {}
                    for k in ("ownerId", "owner_id", "owner"):
                        if est.get(k):
                            candidate_ids.append(est.get(k))
                            break
            except Exception:
                pass
            # 3) IDs do próprio usuário
            for k in ("userId", "localId"):
                if user_obj.get(k):
                    candidate_ids.append(user_obj.get(k))

            # Remove duplicados preservando ordem
            seen = set()
            candidate_ids = [x for x in candidate_ids if not (x in seen or seen.add(x))]

            # id_token preferencialmente do ApiClient (renovado)
            id_token = None
            try:
                if getattr(self, "api_client", None) and getattr(self.api_client, "id_token", None):
                    id_token = self.api_client.id_token
            except Exception:
                pass
            if not id_token:
                id_token = user_obj.get("idToken")
            if not id_token:
                return None

            # Tenta em cada doc id até encontrar o token
            for doc_id in candidate_ids:
                try:
                    if not doc_id:
                        continue
                    doc = _get_user_doc(doc_id, id_token)
                    fields = (doc or {}).get("fields", {})
                    if fields:
                        mp = _from_firestore_value(fields.get("mercado_pago"))
                        token = (mp or {}).get("access_token")
                        if token:
                            return token
                        # Caso o doc seja de funcionário, veja se há um ownerId no doc e tente ele também
                        owner_id = None
                        for k in ("ownerId", "owner_id", "owner"):
                            if k in fields:
                                owner_id = _from_firestore_value(fields.get(k))
                                break
                        if owner_id and owner_id not in seen:
                            candidate_ids.append(owner_id)
                            seen.add(owner_id)
                except Exception:
                    pass
            return None
        except Exception:
            return None

    def _show_pix_qrcode(self, valor):
        """Gera e exibe QR Code PIX usando dados do Firestore"""
        try:
            # Tenta PIX dinâmico via Mercado Pago primeiro
            try:
                use_mp = bool(getattr(self, 'mp_pix_enabled_cache', False))
                if not use_mp and self.api_client:
                    settings = self.api_client.get_payment_settings() or {}
                    use_mp = bool(settings.get('mp_pix_enabled', False))
                    try:
                        self.mp_pix_enabled_cache = use_mp
                    except Exception:
                        pass
                if use_mp and self.api_client:
                    resp = self.api_client.create_mp_pix_payment(float(valor), "PDV - Pagamento PIX", payer={})
                    if not resp:
                        print("[PIX MP] Backend retornou vazio/erro; tentando outros formatos e fallback direto.")
                    if isinstance(resp, dict) and resp.get('qr_code_base64'):
                        print("[PIX MP] Recebido qr_code_base64 do backend.")
                        image_data = base64.b64decode(resp['qr_code_base64'])
                        image = Image.open(io.BytesIO(image_data))
                        image = image.resize((200, 200))
                        self.pix_img = ImageTk.PhotoImage(image)
                        qr_window = ctk.CTkToplevel(self)
                        qr_window.title("Pagamento via PIX")
                        qr_window.configure(bg="white")
                        qr_window.resizable(False, False)
                        tk.Label(qr_window, text="Escaneie o QR Code com seu banco", font=("Arial", 12), bg="white").pack(pady=10)
                        tk.Label(qr_window, image=self.pix_img, bg="white").pack(pady=10)
                        status_var = tk.StringVar(value="Aguardando pagamento...")
                        tk.Label(qr_window, textvariable=status_var, font=("Arial", 11), bg="white").pack(pady=(0, 10))

                        mp_id = resp.get('id') or resp.get('payment_id')

                        def poll_status():
                            try:
                                if not mp_id:
                                    return
                                info = self.api_client._request("GET", f"integrations/mercado-pago/pix/{mp_id}")
                                if isinstance(info, dict):
                                    st = (info.get('status') or '').lower()
                                    if st == 'approved':
                                        status_var.set("Pagamento aprovado!")
                                        # dispara finalização automática do diálogo
                                        try:
                                            self.ok()
                                        except Exception:
                                            pass
                                        return
                                    elif st in ('rejected', 'cancelled', 'refunded', 'charged_back'):
                                        status_var.set(f"Pagamento {st}")
                                        return
                            except Exception:
                                pass
                            try:
                                qr_window.after(2000, poll_status)
                            except Exception:
                                pass

                        # inicia polling
                        try:
                            qr_window.after(2000, poll_status)
                        except Exception:
                            pass
                        return

                    # Outros formatos aceitos: qr_base64, data URL ou payload textual (qr_code)
                    if isinstance(resp, dict):
                        qr_b64 = None
                        try:
                            qr_b64 = resp.get('qr_base64') or resp.get('qr')
                            if isinstance(qr_b64, str) and qr_b64.startswith('data:image'):
                                qr_b64 = qr_b64.split(',', 1)[-1]
                        except Exception:
                            qr_b64 = None

                        img = None
                        if isinstance(qr_b64, str) and qr_b64:
                            print("[PIX MP] Recebido base64 via qr_base64/qr (data URL).")
                            try:
                                image_data = base64.b64decode(qr_b64)
                                img = Image.open(io.BytesIO(image_data))
                            except Exception:
                                img = None
                        elif isinstance(resp.get('qr_code'), str) and resp.get('qr_code'):
                            try:
                                print("[PIX MP] Recebido payload textual em resp['qr_code']; gerando imagem.")
                                qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M)
                                qr.add_data(resp['qr_code'])
                                qr.make(fit=True)
                                img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
                            except Exception:
                                img = None

                        if img is not None:
                            try:
                                img = img.resize((200, 200), Image.Resampling.LANCZOS)
                            except Exception:
                                img = img.resize((200, 200))
                            self.pix_img = ImageTk.PhotoImage(img)
                            qr_window = ctk.CTkToplevel(self)
                            qr_window.title("Pagamento via PIX")
                            qr_window.configure(bg="white")
                            qr_window.resizable(False, False)
                            tk.Label(qr_window, text="Escaneie o QR Code com seu banco", font=("Arial", 12), bg="white").pack(pady=10)
                            tk.Label(qr_window, image=self.pix_img, bg="white").pack(pady=10)
                            status_var = tk.StringVar(value="Aguardando pagamento...")
                            tk.Label(qr_window, textvariable=status_var, font=("Arial", 11), bg="white").pack(pady=(0, 10))

                            mp_id = resp.get('id') or resp.get('payment_id') or resp.get('preference_id') or resp.get('qr_id')

                            def poll_status():
                                try:
                                    if not mp_id:
                                        return
                                    info = self.api_client._request("GET", f"integrations/mercado-pago/pix/{mp_id}")
                                    if isinstance(info, dict):
                                        st = (info.get('status') or '').lower()
                                        if st == 'approved':
                                            status_var.set("Pagamento aprovado!")
                                            try:
                                                self.ok()
                                            except Exception:
                                                pass
                                            return
                                        elif st in ('rejected', 'cancelled', 'refunded', 'charged_back'):
                                            status_var.set(f"Pagamento {st}")
                                            return
                                except Exception:
                                    pass
                                try:
                                    qr_window.after(2000, poll_status)
                                except Exception:
                                    pass

                    # Fallback direto via Mercado Pago usando access_token salvo no Firestore
                    try:
                        print("[PIX MP] Tentando fallback direto na API do Mercado Pago usando token do Firestore...")
                        mp_token = self._get_mp_access_token()
                    except Exception:
                        mp_token = None
                    if mp_token:
                        print("[PIX MP] Token encontrado no Firestore. Criando pagamento PIX...")
                        try:
                            user_obj = load_user_data() or {}
                            payer = {}
                            try:
                                if user_obj.get("email"):
                                    payer["email"] = user_obj.get("email")
                            except Exception:
                                pass
                            if not payer:
                                payer = {"email": "pdv@example.test"}

                            headers = {
                                "Authorization": f"Bearer {mp_token}",
                                "Content-Type": "application/json",
                                "X-Idempotency-Key": str(uuid.uuid4()),
                            }
                            payload = {
                                "transaction_amount": float(valor),
                                "description": "PDV - Pagamento PIX",
                                "payment_method_id": "pix",
                                "payer": payer,
                            }
                            r = requests.post("https://api.mercadopago.com/v1/payments", headers=headers, data=json.dumps(payload), timeout=25)
                            if r.status_code in (200, 201):
                                data = r.json() or {}
                                tx = ((data.get('point_of_interaction') or {}).get('transaction_data') or {})
                                img = None
                                qr_b64 = tx.get('qr_code_base64')
                                if isinstance(qr_b64, str) and qr_b64:
                                    try:
                                        image_data = base64.b64decode(qr_b64)
                                        img = Image.open(io.BytesIO(image_data))
                                    except Exception:
                                        img = None
                                if img is None and isinstance(tx.get('qr_code'), str) and tx.get('qr_code'):
                                    try:
                                        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M)
                                        qr.add_data(tx['qr_code'])
                                        qr.make(fit=True)
                                        img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
                                    except Exception:
                                        img = None

                                if img is not None:
                                    try:
                                        img = img.resize((200, 200), Image.Resampling.LANCZOS)
                                    except Exception:
                                        img = img.resize((200, 200))
                                    self.pix_img = ImageTk.PhotoImage(img)
                                    qr_window = ctk.CTkToplevel(self)
                                    qr_window.title("Pagamento via PIX")
                                    qr_window.configure(bg="white")
                                    qr_window.resizable(False, False)
                                    tk.Label(qr_window, text="Escaneie o QR Code com seu banco", font=("Arial", 12), bg="white").pack(pady=10)
                                    tk.Label(qr_window, image=self.pix_img, bg="white").pack(pady=10)
                                    status_var = tk.StringVar(value="Aguardando pagamento...")
                                    tk.Label(qr_window, textvariable=status_var, font=("Arial", 11), bg="white").pack(pady=(0, 10))

                                    payment_id = data.get('id')
                                    print(f"[PIX MP] Pagamento criado com sucesso. ID: {payment_id}")

                                    def poll_status_direct():
                                        try:
                                            if not payment_id:
                                                return
                                            rr = requests.get(f"https://api.mercadopago.com/v1/payments/{payment_id}", headers=headers, timeout=15)
                                            if rr.status_code == 200:
                                                info = rr.json() or {}
                                                st = (info.get('status') or '').lower()
                                                if st == 'approved':
                                                    status_var.set("Pagamento aprovado!")
                                                    try:
                                                        self.ok()
                                                    except Exception:
                                                        pass
                                                    return
                                                elif st in ('rejected', 'cancelled', 'refunded', 'charged_back'):
                                                    status_var.set(f"Pagamento {st}")
                                                    return
                                        except Exception:
                                            pass
                                        try:
                                            qr_window.after(2000, poll_status_direct)
                                        except Exception:
                                            pass

                                    try:
                                        qr_window.after(2000, poll_status_direct)
                                    except Exception:
                                        pass
                                    return
                            else:
                                try:
                                    print(f"[PIX MP] Falha ao criar pagamento direto. Status: {r.status_code} Body: {r.text}")
                                except Exception:
                                    pass
                        except Exception:
                            pass
            except Exception:
                pass

            # Tenta PIX dinâmico via PagBank antes do fallback estático.
            try:
                if self.api_client:
                    pb_resp = self.api_client.create_pagbank_pix_payment(float(valor), "PDV - Pagamento PIX", payer={})
                    if isinstance(pb_resp, dict):
                        pb_qr_b64 = pb_resp.get('qr_code_base64')
                        pb_qr_text = pb_resp.get('qr_code')
                        pb_id = pb_resp.get('id') or pb_resp.get('charge_id') or pb_resp.get('order_id')
                        pb_img = None

                        if isinstance(pb_qr_b64, str) and pb_qr_b64:
                            try:
                                image_data = base64.b64decode(pb_qr_b64)
                                pb_img = Image.open(io.BytesIO(image_data))
                            except Exception:
                                pb_img = None

                        if pb_img is None and isinstance(pb_qr_text, str) and pb_qr_text.strip():
                            try:
                                qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M)
                                qr.add_data(pb_qr_text.strip())
                                qr.make(fit=True)
                                pb_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
                            except Exception:
                                pb_img = None

                        if pb_img is not None:
                            try:
                                pb_img = pb_img.resize((200, 200), Image.Resampling.LANCZOS)
                            except Exception:
                                pb_img = pb_img.resize((200, 200))

                            self.pix_img = ImageTk.PhotoImage(pb_img)
                            qr_window = ctk.CTkToplevel(self)
                            qr_window.title("Pagamento via PIX")
                            qr_window.configure(bg="white")
                            qr_window.resizable(False, False)
                            tk.Label(qr_window, text="Escaneie o QR Code com seu banco", font=("Arial", 12), bg="white").pack(pady=10)
                            tk.Label(qr_window, image=self.pix_img, bg="white").pack(pady=10)
                            status_var = tk.StringVar(value="Aguardando pagamento...")
                            tk.Label(qr_window, textvariable=status_var, font=("Arial", 11), bg="white").pack(pady=(0, 10))

                            def poll_pb_status():
                                try:
                                    if not pb_id:
                                        return
                                    info = self.api_client.get_pagbank_charge_status(str(pb_id))
                                    if isinstance(info, dict):
                                        st = str(info.get('status') or '').strip().lower()
                                        is_paid = bool(info.get('paid')) or st in ('paid', 'completed')

                                        if is_paid:
                                            status_var.set("Pagamento aprovado!")
                                            try:
                                                self.ok()
                                            except Exception:
                                                pass
                                            return

                                        if st in ('canceled', 'cancelled', 'declined', 'failed', 'expired', 'refunded'):
                                            status_var.set(f"Pagamento {st}")
                                            return
                                        if st:
                                            status_var.set(f"Aguardando pagamento... ({st.upper()})")
                                        else:
                                            status_var.set("Aguardando pagamento...")
                                except Exception:
                                    pass
                                try:
                                    qr_window.after(2000, poll_pb_status)
                                except Exception:
                                    pass

                            try:
                                qr_window.after(2000, poll_pb_status)
                            except Exception:
                                pass
                            return
            except Exception:
                pass
            # 🔹 Puxa dados do estabelecimento
            info = self.api_client.get_establishment_info() # MODIFICADO: Usa self.api_client

            chave_pix = info.get("pixKey", "email@pix.com")
            nome_pix = info.get("pixName", "Smart Point")
            cidade_pix = info.get("pixCity", "Sao Paulo")

            if not chave_pix:
                messagebox.showwarning("PIX não configurado",
                                    "⚠️ Nenhuma chave Pix cadastrada para este estabelecimento.\n"
                                    "Cadastre na aba de Informações do Estabelecimento.")
                return

            # 🔹 Gera QR Code
            generator = PixQRCodeGenerator()
            img_base64 = generator.generate_qr_code(
                pix_key=chave_pix,
                merchant_name=nome_pix,
                merchant_city=cidade_pix,
                amount=valor,
                txid="PDV123",
                return_base64=True
            )

            image_data = base64.b64decode(img_base64)
            image = Image.open(io.BytesIO(image_data))
            image = image.resize((200, 200))  # Ajuste de tamanho
            self.pix_img = ImageTk.PhotoImage(image)

            # 🔹 Janela do QR Code
            qr_window = ctk.CTkToplevel(self)
            qr_window.title("Pagamento via PIX")
            qr_window.configure(bg="white")
            qr_window.resizable(False, False)

            tk.Label(qr_window, text="Escaneie o QR Code com seu banco",
                    font=("Arial", 12), bg="white").pack(pady=10)
            tk.Label(qr_window, image=self.pix_img, bg="white").pack(pady=10)

        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao gerar QR Code Pix: {e}", parent=self)

    def _add_payment(self, method):
        """Adiciona um pagamento à lista e atualiza a interface."""
        try:
            value_str = self.amount_entry.get().replace(',', '.')
            amount = float(value_str)
        except (ValueError, TypeError):
            messagebox.showwarning("Valor Inválido", "Por favor, insira um valor numérico válido.", parent=self)
            return

        if amount <= 0:
            messagebox.showwarning("Valor Inválido", "O valor do pagamento deve ser maior que zero.", parent=self)
            return

        remaining = self.total_amount - self.paid_amount
        if amount > remaining + 0.001: # Tolerância para erros de ponto flutuante
             messagebox.showwarning("Valor Excedido", f"O valor informado ({self._format_currency(amount)}) é maior que o restante ({self._format_currency(remaining)}).", parent=self)
             return

        self.payments.append({"method": method, "amount": amount})
        self.paid_amount += amount

        if method == "PIX":
            self._show_pix_qrcode(amount)

        self._update_ui()

    def _update_ui(self):
        """Atualiza os labels, campos e botões com base no estado do pagamento."""
        remaining = self.total_amount - self.paid_amount
        # CTk widgets usam configure
        try:
            self.remaining_value_label.configure(text=self._format_currency(remaining))
        except Exception:
            self.remaining_value_label.config(text=self._format_currency(remaining))
        # Atualiza campo de valor
        try:
            self.amount_var.set("")
        except Exception:
            try:
                self.amount_entry.delete(0, tk.END)
            except Exception:
                pass

        if remaining > 0.001:
            try:
                self.amount_var.set(f"{remaining:.2f}".replace('.', ','))
            except Exception:
                try:
                    self.amount_entry.insert(0, f"{remaining:.2f}".replace('.', ','))
                except Exception:
                    pass
        else:
            try:
                self.remaining_value_label.configure(text_color="green")
            except Exception:
                try:
                    self.remaining_value_label.config(fg="green")
                except Exception:
                    pass
            try:
                self.finalize_button.configure(state="normal")
            except Exception:
                try:
                    self.finalize_button.config(state="normal")
                except Exception:
                    pass
            try:
                self.amount_entry.configure(state="disabled")
            except Exception:
                try:
                    self.amount_entry.config(state="disabled")
                except Exception:
                    pass
            for btn in self.payment_buttons:
                try:
                    btn.configure(state="disabled")
                except Exception:
                    try:
                        btn.config(state="disabled")
                    except Exception:
                        pass
            self.finalize_button.focus_set()

    def validate(self):
        """Garante que a venda não seja fechada sem pagamento completo."""
        remaining = self.total_amount - self.paid_amount
        if remaining > 0.001:
            messagebox.showerror("Pagamento Incompleto", "O valor total da venda ainda não foi pago.", parent=self)
            return 0 # Impede o fechamento da janela
        return 1 # Permite o fechamento

    def apply(self):
        """Prepara o dicionário de resultados para ser retornado."""
        self.result = {
            "payments": self.payments,
            "observation": self.observation_text.get("1.0", "end-1c").strip()
        }

# --- VERSÃO FINAL: SignatureDialog com cursor posicionado no Canvas ---
class SignatureDialog(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Assinatura Digital do Cliente")

        # Centraliza a janela sem mostrar no canto antes
        self.withdraw()
        window_width = 550
        window_height = 300
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        x_coordinate = int((screen_width / 2) - (window_width / 2))
        y_coordinate = int((screen_height / 2) - (window_height / 2))
        self.geometry(f"{window_width}x{window_height}+{x_coordinate}+{y_coordinate}")
        self.resizable(False, False)

        self.transient(parent)
        self.grab_set()
        self.deiconify()

        self.signature_path = None
        self.last_x, self.last_y = None, None
        # Armazena os traços desenhados diretamente do Canvas para salvar sem capturar tela
        self._strokes = []  # lista de tuplas (x0, y0, x1, y1)

        ctk.CTkLabel(self, text="Por favor, assine no espaço abaixo:", font=("Arial", 12)).pack(pady=5)

        self.canvas = tk.Canvas(self, bg="white", width=530, height=220, highlightthickness=1, highlightbackground="black")
        self.canvas.pack(pady=5, padx=5)
        self.canvas.bind("<B1-Motion>", self.draw)
        self.canvas.bind("<ButtonRelease-1>", self.reset_coords)
        self.canvas.bind("<Button-1>", self._on_press)

        button_frame = ctk.CTkFrame(self)
        button_frame.pack(pady=10)

        ctk.CTkButton(button_frame, text="Limpar", command=self.clear_canvas, height=30).pack(side="left", padx=10)
        ctk.CTkButton(button_frame, text="Pular Assinatura", command=self.cancel, height=30,
                       fg_color="#6c757d").pack(side="left", padx=10)
        ctk.CTkButton(button_frame, text="Salvar Assinatura", command=self.save_signature, height=30,
                       fg_color="#28a745").pack(side="left", padx=10)

        self.protocol("WM_DELETE_WINDOW", self.cancel)

        # --- MUDANÇA APLICADA AQUI ---
        # Agenda a função para mover o cursor após a janela ser criada.
        self.after(100, self._move_cursor_to_canvas)

    def _move_cursor_to_canvas(self):
        """
        Move o cursor do sistema para o centro do widget Canvas.
        Isso guia o usuário para a área correta de assinatura.
        """
        try:
            # Garante que as posições e dimensões dos widgets estão calculadas
            self.update_idletasks()

            # Posição do canto superior esquerdo da janela na tela
            window_x = self.winfo_rootx()
            window_y = self.winfo_rooty()

            # Posição do canto superior esquerdo do canvas RELATIVO à janela
            canvas_x = self.canvas.winfo_x()
            canvas_y = self.canvas.winfo_y()

            # Dimensões do canvas
            canvas_width = self.canvas.winfo_width()
            canvas_height = self.canvas.winfo_height()

            # Calcula a posição absoluta do centro do canvas na tela
            center_x = window_x + canvas_x + (canvas_width // 2)
            center_y = window_y + canvas_y + (canvas_height // 2)

            # Move o cursor do mouse para essa posição
            win32api.SetCursorPos((center_x, center_y))
        except Exception as e:
            print(f"Aviso: Não foi possível mover o cursor. {e}")

    def draw(self, event):
        if self.last_x and self.last_y:
            # Desenha visualmente no Canvas
            self.canvas.create_line(self.last_x, self.last_y, event.x, event.y, width=2.5, fill="black", capstyle=tk.ROUND, smooth=tk.TRUE)
            # Registra o segmento para salvar diretamente do Canvas
            try:
                self._strokes.append((self.last_x, self.last_y, event.x, event.y))
            except Exception:
                pass
        self.last_x = event.x
        self.last_y = event.y

    def reset_coords(self, event):
        self.last_x, self.last_y = None, None

    def clear_canvas(self):
        self.canvas.delete("all")
        try:
            self._strokes.clear()
        except Exception:
            self._strokes = []

    def _on_press(self, event):
        # Marca início de um novo traço
        self.last_x, self.last_y = event.x, event.y

    def save_signature(self):
        if not self.canvas.find_all():
            messagebox.showwarning("Aviso", "Nenhuma assinatura foi desenhada.", parent=self)
            return

        filepath = os.path.join(os.getcwd(), "customer_signature.png")

        try:
            # Renderiza os traços diretamente para uma imagem (sem capturar tela)
            cw = max(1, int(self.canvas.winfo_width()))
            ch = max(1, int(self.canvas.winfo_height()))
            img = Image.new("RGB", (cw, ch), "white")
            draw = ImageDraw.Draw(img)

            # Desenha todos os segmentos registrados
            width_px = 3  # aproximado da espessura 2.5 usada no Canvas
            for (x0, y0, x1, y1) in list(self._strokes):
                draw.line((x0, y0, x1, y1), fill="black", width=width_px, joint=None)

            img = _crop_signature_content(img)
            img.save(filepath, format="PNG")
            self.signature_path = filepath
            self.destroy()
        except Exception as e:
            messagebox.showerror("Erro ao salvar assinatura", f"Não foi possível salvar a assinatura: {e}", parent=self)
            self.signature_path = None
            self.destroy()

    def cancel(self):
        self.signature_path = None
        self.destroy()
# --- FIM: CLASSE SignatureDialog MODIFICADA ---

# --- Janela de Login ---
class FirebaseLoginPage:
    def __init__(self, root):
        self.root = root
        self.root.title("Smart Point PDV - Login")
        self.root.geometry("900x550")
        self.root.resizable(False, False)

        # ---------- Layout principal ----------
        self.main_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        self.main_frame.pack(fill="both", expand=True)

        # Lado esquerdo: Branding / Ilustração
        self.left_frame = ctk.CTkFrame(self.main_frame, fg_color="#2563eb", corner_radius=0, width=300)
        self.left_frame.pack(side="left", fill="y")

        ctk.CTkLabel(
            self.left_frame,
            text="Smart Point\nPDV",
            font=("Poppins", 32, "bold"),
            text_color="white",
            justify="center"
        ).place(relx=0.5, rely=0.35, anchor="center")

        ctk.CTkLabel(
            self.left_frame,
            text="Sistema de Gestão\nRápido, simples e seguro",
            font=("Poppins", 14),
            text_color="#e2e8f0",
            justify="center"
        ).place(relx=0.5, rely=0.55, anchor="center")

        # Lado direito: Formulário
        self.form_frame = ctk.CTkFrame(self.main_frame, fg_color="white", corner_radius=20)
        self.form_frame.pack(side="right", fill="both", expand=True, padx=40, pady=40)

        # ---------- Header ----------
        ctk.CTkLabel(
            self.form_frame,
            text="Bem-vindo de volta 👋",
            font=("Poppins", 26, "bold"),
            text_color="#1e293b"
        ).pack(anchor="w", pady=(15, 5), padx=20)

        ctk.CTkLabel(
            self.form_frame,
            text="Entre na sua conta para continuar",
            font=("Poppins", 13),
            text_color="#64748b"
        ).pack(anchor="w", padx=20)

        # ---------- Campos ----------
        self.email_entry = ctk.CTkEntry(
            self.form_frame,
            placeholder_text="Email",
            width=350,
            height=45,
            corner_radius=12
        )
        self.email_entry.pack(pady=(40, 15))

        self.password_entry = ctk.CTkEntry(
            self.form_frame,
            placeholder_text="Senha",
            show="•",
            width=350,
            height=45,
            corner_radius=12
        )
        self.password_entry.pack(pady=(0, 10))

        # Checkbox lembrar-me
        self.remember_var = ctk.BooleanVar()
        remember_check = ctk.CTkCheckBox(
            self.form_frame,
            text="Lembrar-me",
            variable=self.remember_var,
            font=("Poppins", 12)
        )
        remember_check.pack(anchor="w", padx=20, pady=(5, 15))

        # ---------- Botões ----------
        self.login_button = ctk.CTkButton(
            self.form_frame,
            text="Entrar",
            width=350,
            height=45,
            corner_radius=12,
            font=("Poppins", 14, "bold"),
            command=self.login_with_firebase
        )
        self.login_button.pack(pady=(10, 10))

        # Linha divisória estilizada
        ctk.CTkLabel(self.form_frame, text="────────────  ou  ────────────", text_color="#94a3b8").pack(pady=10)

        self.register_button = ctk.CTkButton(
            self.form_frame,
            text="Criar uma conta",
            width=350,
            height=45,
            corner_radius=12,
            fg_color="#f1f5f9",
            text_color="#1e293b",
            hover_color="#e2e8f0",
            font=("Poppins", 13, "bold"),
            command=self.register_with_firebase
        )
        self.register_button.pack(pady=(5, 15))

        # Esqueceu a senha
        forgot_btn = ctk.CTkButton(
            self.form_frame,
            text="Esqueceu sua senha?",
            fg_color="transparent",
            text_color="#2563eb",
            hover_color="white",
            font=("Poppins", 12, "bold"),
            command=self.reset_password
        )
        forgot_btn.pack()

    def login_with_firebase(self):
        email = self.email_entry.get()
        password = self.password_entry.get()
        if not email or not password:
            messagebox.showerror("Erro", "Por favor, preencha todos os campos!")
            return

        url_signin = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={FIREBASE_API_KEY}"
        payload_signin = {"email": email, "password": password, "returnSecureToken": True}

        try:
            # Passo 1: Autenticar o usuário (verificar se email/senha são válidos)
            response_signin = requests.post(url_signin, data=json.dumps(payload_signin))
            data_signin = response_signin.json()

            if response_signin.status_code != 200:
                error_message = data_signin.get("error", {}).get("message", "Erro desconhecido")
                if error_message == "EMAIL_NOT_FOUND" or error_message == "INVALID_PASSWORD":
                    messagebox.showerror("Erro", "Email ou senha incorretos!")
                elif error_message == "USER_DISABLED":
                    messagebox.showerror("Erro", "Esta conta foi desativada!")
                else:
                    messagebox.showerror("Erro", f"Falha no login: {error_message}")
                return

            # Se a autenticação foi bem-sucedida, pegamos os dados
            id_token = data_signin.get("idToken")
            user_id = data_signin.get("localId") # UID do usuário
            refresh_token = data_signin.get("refreshToken")

            # --- INÍCIO DA MUDANÇA: VERIFICAÇÃO DE ROLE ---
            # Passo 2: Verificar a "role" do usuário no Firestore antes de continuar
            url_firestore = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/users/{user_id}"
            headers = {"Authorization": f"Bearer {id_token}"}

            response_firestore = requests.get(url_firestore, headers=headers)
            if response_firestore.status_code != 200:
                # Isso pode acontecer se o documento do usuário não existir (ex: usuário antigo do PDV)
                messagebox.showerror("Erro de Permissão", "Não foi possível verificar as permissões deste usuário. Contate o administrador.")
                return

            data_firestore = response_firestore.json()
            user_role = data_firestore.get("fields", {}).get("role", {}).get("stringValue", "sem_role")

            # Passo 3: Decidir se permite o acesso
            if user_role == 'pdv':
                # SUCESSO! O usuário é do PDV, pode entrar.
                messagebox.showinfo("Sucesso", "Login realizado com sucesso!")
                user = {"idToken": id_token, "email": email, "userId": user_id, "refreshToken": refresh_token}

                # Salvar os dados se "Lembrar-me" estiver marcado
                if self.remember_var.get():
                    save_user_data(user)
                else:
                    remove_user_data() # Garante que não haja dados salvos se não for para lembrar

                self.open_main_window(user)
            else:
                # ERRO! O usuário é um cliente ou não tem role, não pode entrar.
                messagebox.showerror("Acesso Negado", "Este usuário não tem permissão para acessar o sistema PDV.")
            # --- FIM DA MUDANÇA ---

        except Exception as e:
            print(f"Erro ao fazer login: {e}")
            messagebox.showerror("Erro", "Falha na conexão. Verifique sua internet.")

    def register_with_firebase(self):
        email = self.email_entry.get()
        password = self.password_entry.get()
        if not email or not password:
            messagebox.showerror("Erro", "Por favor, preencha todos os campos!")
            return
        if len(password) < 6:
            messagebox.showerror("Erro", "A senha deve ter pelo menos 6 caracteres!")
            return

        # --- INÍCIO DA MUDANÇA 1: Solicitar o nome do usuário ---
        nome_usuario = simpledialog.askstring("Nome do Usuário", "Digite o nome completo do novo usuário do PDV:", parent=self.root)
        if not nome_usuario:
            messagebox.showwarning("Cancelado", "O registro foi cancelado pois o nome não foi informado.")
            return
        # --- FIM DA MUDANÇA 1 ---

        url_signup = f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={FIREBASE_API_KEY}"
        payload_signup = {"email": email, "password": password, "returnSecureToken": True}

        try:
            # Passo 1: Criar o usuário no Firebase Authentication
            response_signup = requests.post(url_signup, data=json.dumps(payload_signup))
            data_signup = response_signup.json()

            if response_signup.status_code != 200:
                error_message = data_signup.get("error", {}).get("message", "Erro desconhecido")
                # (O tratamento de erros existente permanece o mesmo)
                if error_message == "EMAIL_EXISTS":
                    messagebox.showerror("Erro", "Este email já está em uso!")
                else:
                    messagebox.showerror("Erro", f"Falha no registro: {error_message}")
                return

            # Se o Passo 1 foi bem-sucedido, pegamos os dados do novo usuário
            id_token = data_signup.get("idToken")
            user_id = data_signup.get("localId") # Este é o UID do usuário

            # --- INÍCIO DA MUDANÇA 2: Criar o documento no Firestore ---
            # Monta a URL para a API REST do Firestore
            url_firestore = f"https://firestore.googleapis.com/v1/projects/{FIREBASE_PROJECT_ID}/databases/(default)/documents/users/{user_id}"

            # O payload precisa estar no formato específico do Firestore REST API
            payload_firestore = {
                "fields": {
                    "name": {"stringValue": nome_usuario},
                    "email": {"stringValue": email},
                    "role": {"stringValue": "pdv"}, # Define a role como 'pdv'
                    "createdAt": {"timestampValue": datetime.utcnow().isoformat() + "Z"}
                }
            }

            # Adiciona o token de autenticação para ter permissão para escrever no Firestore
            headers = {"Authorization": f"Bearer {id_token}"}

            # Passo 2: Fazer a chamada para criar o documento
            response_firestore = requests.patch(url_firestore, headers=headers, data=json.dumps(payload_firestore))

            if response_firestore.status_code == 200:
                messagebox.showinfo("Sucesso", "Conta de usuário PDV criada e configurada com sucesso!")
                self.send_verification_email(id_token)
            else:
                # Se falhar, é importante informar o usuário.
                print(response_firestore.text)
                messagebox.showerror("Erro Crítico", "A conta foi criada no sistema de login, mas falhou ao configurar as permissões (role). Por favor, ajuste manualmente no banco de dados.")
            # --- FIM DA MUDANÇA 2 ---

        except Exception as e:
            print(f"Erro ao registrar: {e}")
            messagebox.showerror("Erro", "Falha na conexão. Verifique sua internet.")

    def reset_password(self):
        email = self.email_entry.get()
        if not email:
            messagebox.showerror("Erro", "Por favor, insira seu email para redefinir a senha!")
            return
        url = f"https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode?key={FIREBASE_API_KEY}"
        payload = {"requestType": "PASSWORD_RESET", "email": email}
        try:
            response = requests.post(url, data=json.dumps(payload))
            data = response.json()
            if response.status_code != 200:
                error_message = data.get("error", {}).get("message", "Erro desconhecido")
                if error_message == "EMAIL_NOT_FOUND":
                    messagebox.showerror("Erro", "Email não encontrado!")
                else:
                    messagebox.showerror("Erro", f"Falha ao enviar email: {error_message}")
                return
            messagebox.showinfo("Email Enviado", "Instruções para redefinir sua senha foram enviado para seu email.")
        except Exception as e:
            print(f"Erro ao enviar email de redefinição: {e}")
            messagebox.showerror("Erro", "Falha na conexão. Verifique sua internet.")

    def send_verification_email(self, id_token):
        url = f"https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode?key={FIREBASE_API_KEY}"
        payload = {"requestType": "VERIFY_EMAIL", "idToken": id_token}
        try:
            response = requests.post(url, data=json.dumps(payload))
            if response.status_code == 200:
                print("Email de verificação enviado com sucesso!")
            else:
                print("Falha ao enviar email de verificação")
        except Exception as e:
            print(f"Erro ao enviar email de verificação: {e}")

    def open_main_window(self, user):
        # Não esconda a root antes de decidir o que abrir
        # Cria o cliente de API com tokens do usuário
        api_client = ApiClient(
            base_url=os.getenv("API_BASE_URL", "http://127.0.0.1:5000"),
            id_token=user.get("idToken"),
            refresh_token=user.get("refreshToken")
        )
        # Inicializa trial do usuário (ignora falhas)
        try:
            api_client.init_trial()
        except Exception:
            pass
        # Checa status do trial; se expirado, mostra overlay; senão, abre o PDV
        try:
            status = api_client.get_trial_status() or {}
            if not bool(status.get('active', False)):
                try:
                    self.root.deiconify()
                except Exception:
                    pass
                try:
                    self.root.after(100, lambda: show_trial_expired_overlay(self.root))
                except Exception:
                    show_trial_expired_overlay(self.root)
                return
        except Exception:
            pass
        # Minimiza root para não distrair quando abrir o PDV principal
        try:
            self.root.iconify()
        except Exception:
            pass
        main_window = ctk.CTkToplevel(self.root)
        PDVMainWindow(main_window, user, self.root, api_client)

class LabelPrintingPanel(ctk.CTkFrame):
    # (O código da classe LabelPrintingPanel permanece o mesmo... omitido para economizar espaço)
    def __init__(self, parent, api_client: ApiClient):
        super().__init__(parent, fg_color="white")
        self.api_client = api_client
        self.products = self.api_client.get_products()
        self.barcode_filename = None  # Armazena o caminho do código de barras gerado

        ctk.CTkLabel(self, text="Geração de Código de Barras", font=("Arial", 16, "bold"),
                     text_color="#111827").pack(pady=10)

        # Seleção de produto
        ctk.CTkLabel(self, text="Selecione o Produto:", font=("Arial", 12),
                     text_color="#1e1e1e").pack(anchor="w")
        product_names = [prod["name"] for prod in self.products]
        self.product_var = tk.StringVar()
        self.product_combobox = ctk.CTkComboBox(self, variable=self.product_var,
                                                values=product_names, state="readonly",
                                                font=("Arial", 12))
        self.product_combobox.pack(fill="x", pady=5)

        # Botão para gerar código de barras
        self.generate_button = ctk.CTkButton(self, text="Gerar Código de Barras",
                                             font=("Arial", 12, "bold"),
                                             fg_color="#3a7bd5", text_color="white",
                                             command=self.generate_barcode)
        self.generate_button.pack(pady=10)

        # Botão para imprimir código de barras
        self.print_button = ctk.CTkButton(self, text="Imprimir Código de Barras",
                                          font=("Arial", 12, "bold"),
                                          fg_color="#28a745", text_color="white",
                                          command=self.print_barcode)
        self.print_button.pack(pady=10)

        # Label para exibir o código de barras gerado
        self.barcode_label = ctk.CTkLabel(self, text="")
        self.barcode_label.pack(pady=10)

    def generate_barcode(self):
        product_name = self.product_var.get()
        selected_product = None

        # Procura o produto selecionado na lista
        for prod in self.products:
            if prod["name"] == product_name:
                selected_product = prod
                break

        if not selected_product:
            messagebox.showerror("Erro", "Produto não selecionado ou inválido!")
            return

        ean_code = selected_product.get("ean", None)
        if not ean_code:
            messagebox.showerror("Erro", "Produto não possui código EAN!")
            return

        try:
            ean_code = str(ean_code).strip()

            if not ean_code.isdigit():
                messagebox.showerror("Erro", "O código EAN deve conter apenas números!")
                return

            ean_code = str(int(ean_code))

            Code128 = barcode.get_barcode_class('code128')
            barcode_obj = Code128(ean_code, writer=ImageWriter())

            filename = "barcode_temp"
            self.barcode_filename = barcode_obj.save(filename)

            # Abre a imagem gerada
            image = Image.open(self.barcode_filename)
            image = image.resize((400, 150), Image.LANCZOS)

            # Adiciona o nome do produto na imagem
            draw = ImageDraw.Draw(image)
            try:
                font = ImageFont.truetype("arial.ttf", 20)  # Fonte padrão do sistema
            except IOError:
                font = ImageFont.load_default()

            # Usa textbbox() em vez de textsize()
            text_bbox = draw.textbbox((0, 0), product_name, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]

            image_width, image_height = image.size
            text_x = (image_width - text_width) // 2
            text_y = image_height - text_height - 5  # Posiciona abaixo do código de barras

            draw.text((text_x, text_y), product_name, fill="black", font=font)

            # Salva a nova imagem com o nome do produto
            new_filename = "barcode_with_name.png"
            image.save(new_filename)
            self.barcode_filename = new_filename

            # Exibir no GUI
            self.barcode_img = ImageTk.PhotoImage(image)
            self.barcode_label.configure(image=self.barcode_img)

            messagebox.showinfo("Sucesso", f"Código de barras gerado para: {product_name} ({ean_code})")

        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao gerar código de barras: {str(e)}")

    def print_barcode(self):
        if not self.barcode_filename:
            messagebox.showerror("Erro", "Nenhum código de barras foi gerado ainda!")
            return

        imprimir_recibo(content=self.barcode_filename, tipo="etiqueta")

# --- Janela Principal do PDV com Sidebar ---
class PDVMainWindow:
    add_to_cart = add_to_cart
    update_cart_display = update_cart_display
    def __init__(self, root, user, login_window, api_client: ApiClient):
        self.root = root
        self.user = user
        self.login_window = login_window
        self.api_client = api_client
        self.counter = 1
        self.table_mapping = {}
        self.vendor_mapping = {}
        self.customer_mapping = {}
        self.cart = []
        self.current_discount = 0.0
        self.current_surcharge = 0.0

        self.all_products_cache = None
        self.mp_pix_enabled_cache = None
        self.enabled_payment_methods_cache = None
        self.all_customers_cache = None
        self.debounce_job = None
        self.debounce_customer_job = None
        self._product_cache_loading = False
        self._customer_cache_loading = False
        self._current_product_list_items = []
        self._current_customer_list_items = []
        self._last_product_query = None
        self._last_customer_query = None
        self.loaded_comanda_table_id = None
        self.loaded_pre_sale_id = None
        self.loaded_pre_sale_number = None
        self._tables_lookup_cache = []
        self._tables_lookup_cached_at = 0.0
        self._tables_lookup_last_forced_at = 0.0

        self.root.title("Smart Point PDV - Sistema de Vendas")
        self.root.geometry("1200x700")
        self.root.resizable(True, True)

        # --- MUDANÇA IMPORTANTE ---
        # 1. Primeiro, construímos TODA a interface gráfica (CustomTkinter com fallback)
        try:
            self.setup_ui_ctk()
        except Exception:
            self.setup_ui()
        self.root.rowconfigure(0, weight=1)
        self.root.columnconfigure(0, weight=0)
        self.root.columnconfigure(1, weight=1)
        try:
            self.setup_sidebar_ctk()
        except Exception:
            self.setup_sidebar()
        self.cart = []
        self.root.protocol("WM_DELETE_WINDOW", self.close_system)
        # Rebind EAN scanner to support comandas by barcode
        try:
            self.root.after(150, self.hook_comanda_scanner)
        except Exception:
            pass

        # Offline mode state and periodic sync
        self.offline_mode = False
        try:
            self._schedule_offline_sync()
        except Exception:
            pass

        # 2. Em seguida, iniciamos o carregamento dos dados de rede em segundo plano
        # para não travar a abertura da janela.
        self.firestore_listener_thread = None
        self.firestore_stop_event = threading.Event()

        # Criamos e iniciamos a thread que fará o trabalho pesado
        initial_load_thread = threading.Thread(target=self._load_initial_data_in_background, daemon=True)
        initial_load_thread.start()

    def _load_initial_data_in_background(self):
        print("Iniciando carregamento de dados em segundo plano...")
        results = {}
        calls = {
            "vendors": self.api_client.get_vendors,
            "establishment": self.api_client.get_establishment_info,
            "payment_settings": self.api_client.get_payment_settings,
            "products": self.api_client.get_products,
            "customers": self.api_client.get_customers,
        }

        with ThreadPoolExecutor(max_workers=5) as executor:
            future_map = {executor.submit(fn): name for name, fn in calls.items()}
            for future in as_completed(future_map):
                name = future_map[future]
                try:
                    results[name] = future.result()
                except Exception as exc:
                    print(f"Falha ao carregar '{name}' no bootstrap: {exc}")
                    results[name] = None

        vendors = results.get("vendors") or []
        establishment = results.get("establishment") or {}
        payment_settings = results.get("payment_settings") or {}
        products = results.get("products") or []
        customers = results.get("customers") or []

        if isinstance(products, list):
            try:
                products.sort(key=lambda p: p.get("name", "").lower())
            except Exception:
                pass
        if isinstance(customers, list):
            try:
                customers.sort(key=lambda c: c.get("name", "").lower())
            except Exception:
                pass

        def apply_prefetch():
            if not self._ui_alive():
                return

            if vendors:
                self.populate_vendor_list(vendors)

            enabled = bool(establishment.get("eventMode", False)) if establishment else False
            self.update_event_mode_badge(enabled)

            methods = payment_settings.get("methods") if isinstance(payment_settings, dict) else None
            if isinstance(methods, list) and methods:
                self.enabled_payment_methods_cache = methods
            if isinstance(payment_settings, dict):
                self.mp_pix_enabled_cache = bool(payment_settings.get("mp_pix_enabled", False))

            if self.all_products_cache is None and isinstance(products, list):
                self.all_products_cache = products

            if self.all_customers_cache is None and isinstance(customers, list):
                default_customer = {"id": None, "name": "Consumidor Padrão"}
                self.all_customers_cache = [default_customer] + customers

        self._safe_after(apply_prefetch)

        # Inicializa o listener em uma thread dedicada para não disputar com o bootstrap.
        threading.Thread(target=self.setup_firestore_listener, daemon=True).start()
        print("Carregamento de dados em segundo plano concluído.")

    def _ui_alive(self):
        try:
            return bool(self.root and self.root.winfo_exists())
        except Exception:
            return False

    def _safe_after(self, callback, *args):
        try:
            if self._ui_alive():
                if args:
                    self.root.after(0, lambda: callback(*args))
                else:
                    self.root.after(0, callback)
        except Exception:
            pass

    def _show_async_error(self, title: str, msg: str):
        def _show():
            if not self._ui_alive():
                return
            try:
                messagebox.showerror(title, msg)
            except Exception:
                pass
        self._safe_after(_show)

    def setup_firestore_listener(self):
        """
        Configura e inicia um listener em tempo real para a coleção 'orders'
        em uma thread separada para não bloquear a interface gráfica.
        """
        if self.firestore_listener_thread and self.firestore_listener_thread.is_alive():
            return
        if os.getenv("PDV_ENABLE_SNAPSHOTS") != "1":
            return
        try:
            self.db = firestore.Client(project=FIREBASE_PROJECT_ID)
            print("Conexão direta com o Firestore estabelecida com sucesso.")
        except Exception as e:
            self._show_async_error(
                "Erro de Conexão",
                f"Falha ao usar as credenciais locais para conectar ao Firestore.\n\nErro: {e}",
            )
            return

        # O restante da lógica do listener permanece exatamente o mesmo
        def on_snapshot(col_snapshot, changes, read_time):
            is_initial_load = all(c.type.name == 'ADDED' for c in changes)
            for change in changes:
                if change.type.name == 'ADDED':
                    order = change.document.to_dict()
                    if not is_initial_load and order.get('status') == 'Pendente':
                        self._safe_after(self.handle_new_order_notification)

        query = self.db.collection('orders') \
                    .where('ownerId', '==', self.user["userId"]) \
                    .where('createdAt', '>=', datetime.now(timezone.utc))

        def listener_worker():
            query_watch = query.on_snapshot(on_snapshot)
            self.firestore_stop_event.wait()
            query_watch.unsubscribe()
            print("Listener do Firestore foi encerrado.")

        self.firestore_listener_thread = threading.Thread(target=listener_worker, daemon=True)
        self.firestore_listener_thread.start()
        print("Listener de novos pedidos ativado em tempo real.")

    def handle_new_order_notification(self):
        """
        Esta função é chamada de forma segura na thread principal da UI
        para notificar o usuário e atualizar o painel de pedidos.
        """
        CustomMessageBox.show(self.root, "Novo Pedido", "Você recebeu um novo pedido do catálogo online!", type="info")

        # Se o painel de pedidos estiver visível, atualiza-o
        if hasattr(self, 'orders_panel') and self.orders_panel.winfo_exists():
            self.orders_panel.load_orders()


    def on_orders_snapshot(self, col_snapshot, changes, read_time):
        for change in changes:
            if change.type.name == 'ADDED':
                order = change.document.to_dict()
                order['id'] = change.document.id
                order.setdefault('customerName', 'N/A')
                order.setdefault('tableNumber', 'Nenhuma')
                order.setdefault('total', 0.0)
                order.setdefault('status', 'Pendente')
                order.setdefault('items', [])
                # Normalizar itens
                items = order['items']
                normalized_items = []
                for item in items:
                    normalized_item = {
                        'name': item.get('name') or item.get('productName', 'N/A'),
                        'quantity': item.get('quantity') or item.get('qty', 0),
                        'price': item.get('price') or item.get('unitPrice', 0.0),
                        'subtotal': item.get('subtotal') or item.get('total', 0.0)
                    }
                    normalized_items.append(normalized_item)
                order['items'] = normalized_items
                print(f"Novo pedido detectado: {order['id']}")
                if hasattr(self, 'orders_panel') and self.orders_panel.winfo_exists():
                    self.orders_panel.add_order(order)
                messagebox.showinfo("Novo Pedido", f"Novo pedido recebido: {order['id']} de {order.get('customerName', 'N/A')}")
            elif change.type.name == 'MODIFIED':
                order = change.document.to_dict()
                order['id'] = change.document.id
                order.setdefault('customerName', 'N/A')
                order.setdefault('tableNumber', 'Nenhuma')
                order.setdefault('total', 0.0)
                order.setdefault('status', 'Pendente')
                order.setdefault('items', [])
                items = order['items']
                normalized_items = []
                for item in items:
                    normalized_item = {
                        'name': item.get('name') or item.get('productName', 'N/A'),
                        'quantity': item.get('quantity') or item.get('qty', 0),
                        'price': item.get('price') or item.get('unitPrice', 0.0),
                        'subtotal': item.get('subtotal') or item.get('total', 0.0)
                    }
                    normalized_items.append(normalized_item)
                order['items'] = normalized_items
                if hasattr(self, 'orders_panel') and self.orders_panel.winfo_exists():
                    self.orders_panel.update_order(order)

    def setup_sidebar(self):
        # Cores e configurações
        SIDEBAR_BG = "#1e293b"  # Azul escuro para o fundo
        MENU_BG = "#334155"      # Cor dos botões do menu
        SUBMENU_BG = "#475569"   # Cor dos botões do submenu
        TEXT_COLOR = "#f8fafc"   # Texto branco com leve tom azulado
        HOVER_COLOR = "#4361ee"  # Cor de destaque ao passar o mouse
        ACTIVE_BG = "#4361ee"    # Cor do item ativo
        ICON_COLOR = "#94a3b8"   # Cor dos ícones

        # Fonte para os botões do menu
        MENU_FONT = ("Montserrat", 10)

        # Configuração básica da sidebar COM SCROLL
        self.sidebar_container = tk.Frame(self.root, bg=SIDEBAR_BG, width=240)
        self.sidebar_container.grid(row=0, column=0, sticky="nsew")
        self.sidebar_container.grid_propagate(False)
        self.sidebar_canvas = tk.Canvas(self.sidebar_container, bg=SIDEBAR_BG, highlightthickness=0, width=240)
        self.sidebar_vscroll = ttk.Scrollbar(self.sidebar_container, orient="vertical", command=self.sidebar_canvas.yview)
        self.sidebar_canvas.configure(yscrollcommand=self.sidebar_vscroll.set)
        self.sidebar_canvas.pack(side="left", fill="both", expand=True)
        self.sidebar_vscroll.pack(side="right", fill="y")
        # Frame real da sidebar dentro do canvas
        self.sidebar = tk.Frame(self.sidebar_canvas, bg=SIDEBAR_BG, width=240)
        self.sidebar_window = self.sidebar_canvas.create_window((0, 0), window=self.sidebar, anchor="nw")

        def _update_scrollregion(event=None):
            self.sidebar_canvas.configure(scrollregion=self.sidebar_canvas.bbox("all"))
            # Mantém a largura fixa
            self.sidebar_canvas.itemconfig(self.sidebar_window, width=240)
        self.sidebar.bind("<Configure>", _update_scrollregion)

        # Scroll da sidebar (tratamento multiplataforma e delta pequeno)
        def _on_mousewheel(event):
            try:
                # Evita rolagem quando o conteúdo visível não excede a altura do canvas
                bbox = self.sidebar_canvas.bbox("all")
                if bbox is None:
                    return "break"
                content_h = bbox[3] - bbox[1]
                visible_h = self.sidebar_canvas.winfo_height()
                if content_h <= visible_h:
                    return "break"

                system = platform.system()
                # Garante pelo menos 1 unidade por evento, mesmo com delta pequeno
                if system == "Darwin":  # macOS: sinal invertido
                    step = 1 if event.delta > 0 else (-1 if event.delta < 0 else 0)
                else:  # Windows e outros
                    step = -1 if event.delta > 0 else (1 if event.delta < 0 else 0)
                if step:
                    self.sidebar_canvas.yview_scroll(step, "units")
            except Exception:
                pass
            return "break"

        # Em Windows/macOS, os eventos vêm em <MouseWheel> e dependem do foco.
        # Ativa/desativa a captura quando o mouse entra/sai do canvas da sidebar.
        def _bind_wheel_to_sidebar(_=None):
            try:
                self.sidebar_canvas.bind_all("<MouseWheel>", _on_mousewheel)
            except Exception:
                pass

        def _unbind_wheel_from_sidebar(_=None):
            try:
                self.sidebar_canvas.unbind_all("<MouseWheel>")
            except Exception:
                pass

        self.sidebar_canvas.bind("<Enter>", _bind_wheel_to_sidebar)
        self.sidebar_canvas.bind("<Leave>", _unbind_wheel_from_sidebar)

        # Suporte a Linux (X11) - rolagem em <Button-4>/<Button-5>
        try:
            self.sidebar_canvas.bind("<Button-4>", lambda e: (self.sidebar_canvas.yview_scroll(-1, "units"), "break"))
            self.sidebar_canvas.bind("<Button-5>", lambda e: (self.sidebar_canvas.yview_scroll(1, "units"), "break"))
        except Exception:
            pass

        # Logotipo ou ícone com texto
        logo_frame = tk.Frame(self.sidebar, bg=SIDEBAR_BG, height=70)
        logo_frame.pack(fill="x", padx=0, pady=0)
        logo_frame.pack_propagate(False)

        # Container interno para alinhar ícone e texto horizontalmente
        logo_content = tk.Frame(logo_frame, bg=SIDEBAR_BG)
        logo_content.pack(pady=10, anchor="center")

        # Carregar e exibir o ícone (imagem)
        try:
            # Carregar a imagem do ícone com Pillow
            icon_image = Image.open("SmartPoint-Icon.png")  # Substitua por seu caminho/nome de arquivo (ex.: "icons/logo_icon.png")
            icon_image = icon_image.resize((50, 50), Image.Resampling.LANCZOS)  # Redimensionar para tamanho de ícone
            self.icon_photo = ImageTk.PhotoImage(icon_image)  # Converter para PhotoImage

            # Adicionar o ícone
            icon_label = tk.Label(
                logo_content,
                image=self.icon_photo,
                bg=SIDEBAR_BG
            )
            icon_label.pack(side="left", padx=(5, 10))  # Ícone à esquerda com espaçamento
        except Exception as e:
            print(f"Erro ao carregar o ícone: {e}")
            icon_label = tk.Label(
                logo_content,
                text="Ícone",
                bg=SIDEBAR_BG,
                fg=TEXT_COLOR,
                font=("Segoe UI", 10)
            )
            icon_label.pack(side="left", padx=(5, 10))

        # Adicionar o texto ao lado do ícone
        text_label = tk.Label(
            logo_content,
            text="Smart Point PDV",
            bg=SIDEBAR_BG,
            fg=TEXT_COLOR,
            font=("Montserrat", 16, "bold")
        )
        text_label.pack(side="left")  # Texto à direita do ícone

        # Função para criar botões do menu principal com ícones
        def create_menu_button(parent, text, icon, command=None, has_submenu=False):
            frame = tk.Frame(parent, bg=SIDEBAR_BG)
            frame.pack(fill="x", pady=2)

            # Container para o botão (para efeito de hover)
            btn_container = tk.Frame(frame, bg=SIDEBAR_BG)
            btn_container.pack(fill="x", padx=10)

            # Criar um frame para conter o ícone e o texto
            button_content = tk.Frame(btn_container, bg=SIDEBAR_BG)
            button_content.pack(fill="x")

            # Ícone em um label separado
            icon_label = tk.Label(button_content, text=icon, font=("Segoe UI Symbol", 12), bg=SIDEBAR_BG, fg=ICON_COLOR)
            icon_label.pack(side="left", padx=(10, 0))

            # Botão principal com texto (sem o ícone)
            btn = tk.Button(button_content,
                        text=text,
                        font=MENU_FONT,
                        fg=TEXT_COLOR,
                        bg=SIDEBAR_BG,
                        activebackground=HOVER_COLOR,
                        activeforeground="white",
                        bd=0,
                        relief="flat",
                        anchor="w",
                        padx=10,
                        pady=8,
                        width=18,  # Reduzido para acomodar o ícone à esquerda
                        command=command)
            btn.pack(side="left", fill="x", expand=True)

            # Indicador de submenu
            if has_submenu:
                arrow = tk.Label(button_content, text="▼", font=("Segoe UI Symbol", 8), bg=SIDEBAR_BG, fg=ICON_COLOR)
                arrow.pack(side="right", padx=(0, 10))

            # Efeitos de hover
            def on_enter(e):
                if btn['state'] != 'disabled':
                    btn['bg'] = HOVER_COLOR
                    icon_label['bg'] = HOVER_COLOR
                    button_content['bg'] = HOVER_COLOR
                    if has_submenu:
                        arrow['bg'] = HOVER_COLOR

            def on_leave(e):
                if btn['state'] != 'disabled':
                    btn['bg'] = SIDEBAR_BG
                    icon_label['bg'] = SIDEBAR_BG
                    button_content['bg'] = SIDEBAR_BG
                    if has_submenu:
                        arrow['bg'] = SIDEBAR_BG

            # Vincular eventos de hover a todos os componentes
            for widget in [btn, icon_label, button_content]:
                widget.bind("<Enter>", on_enter)
                widget.bind("<Leave>", on_leave)

            btn_container.bind("<Enter>", on_enter)
            btn_container.bind("<Leave>", on_leave)

            return btn

        # Função para criar botões de submenu
        def create_submenu_button(parent, text, command):
            btn = tk.Button(parent,
                        text="  " + text,  # Mantenha o espaço para alinhar com os botões do menu principal
                        font=MENU_FONT,
                        fg=TEXT_COLOR,
                        bg=SUBMENU_BG,
                        activebackground=HOVER_COLOR,
                        activeforeground="white",
                        bd=0,
                        relief="flat",
                        anchor="w",
                        padx=10,
                        pady=6,
                        width=22,
                        command=command)
            btn.pack(fill="x", padx=10, pady=1)

            # Efeitos de hover
            def on_enter(e):
                if btn['state'] != 'disabled':
                    btn['bg'] = HOVER_COLOR

            def on_leave(e):
                if btn['state'] != 'disabled':
                    btn['bg'] = SUBMENU_BG

            btn.bind("<Enter>", on_enter)
            btn.bind("<Leave>", on_leave)

            return btn

        # Criação dos menus com ícones e submenu

        # PDV
        btn_pdv = create_menu_button(self.sidebar, "PDV", "🛒", self.show_pdv)

        # Mesas
        btn_mesas = create_menu_button(self.sidebar, "Mesas", "🍽️", self.show_table_management)

        btn_pedidos = create_menu_button(self.sidebar, "Catálogo Online", "📱", self.show_online_catalog_page)

        # Pedidos Online
        btn_pedidos = create_menu_button(self.sidebar, "Pedidos Online", "📱", self.show_orders)

        # Cadastros
        btn_produtos = create_menu_button(self.sidebar, "Cadastros", "📋", self.toggle_produtos_submenu, True)

        # Submenu Cadastros
        self.produtos_submenu = tk.Frame(self.sidebar, bg=SUBMENU_BG)
        create_submenu_button(self.produtos_submenu, "Produtos", self.show_products)
        create_submenu_button(self.produtos_submenu, "Categorias", self.show_category_management)
        create_submenu_button(self.produtos_submenu, "Coleções", self.show_collection_management)
        create_submenu_button(self.produtos_submenu, "Modificadores", self.show_modifiers)
        create_submenu_button(self.produtos_submenu, "Vendedores", self.show_vendor_registration)
        create_submenu_button(self.produtos_submenu, "Fornecedores", self.show_supplier_management)
        create_submenu_button(self.produtos_submenu, "Clientes", self.show_customers)

        # Configurações
        btn_config = create_menu_button(self.sidebar, "Configurações", "⚙️", self.toggle_config_submenu, True)

        # Submenu Configurações
        self.config_submenu = tk.Frame(self.sidebar, bg=SUBMENU_BG)
        create_submenu_button(self.config_submenu, "Estabelecimento", self.show_establishment_info)
        create_submenu_button(self.config_submenu, "Etiquetas", self.show_labels_page)
        create_submenu_button(self.config_submenu, "Integrações", self.show_integrations)
        create_submenu_button(self.config_submenu, "Formas de Pagamento", self.show_payment_methods)
        create_submenu_button(self.config_submenu, "Ajuda", self.show_help_page)

        # Gestão Financeira
        btn_finance = create_menu_button(self.sidebar, "Gestão Financeira", "💰", self.toggle_finance_submenu, True)

        # Submenu Gestão Financeira
        self.finance_submenu = tk.Frame(self.sidebar, bg=SUBMENU_BG)
        create_submenu_button(self.finance_submenu, "Controle de Caixa", self.show_cash_control)
        create_submenu_button(self.finance_submenu, "Fiado", self.show_fiado)
        create_submenu_button(self.finance_submenu, "Relatórios", self.show_reports_page)

        # Consultas
        btn_consultas = create_menu_button(self.sidebar, "Consultas", "🔍", self.toggle_consultas_submenu, True)

        # Submenu Consultas
        self.consultas_submenu = tk.Frame(self.sidebar, bg=SUBMENU_BG)
        create_submenu_button(self.consultas_submenu, "Consultor de Vendas", self.show_sales_consultant_page)
        create_submenu_button(self.consultas_submenu, "Consulta de Estoque", self.show_stock_consultation_page)

        # Adicionar função de toggle para os submenus
        def update_toggle_functions():
            # Redefine as funções de toggle para incluir efeitos visuais
            def toggle_produtos_submenu():
                if self.produtos_submenu.winfo_ismapped():
                    self.produtos_submenu.pack_forget()
                else:
                    # Esconder outros submenus
                    self.config_submenu.pack_forget()
                    self.finance_submenu.pack_forget()
                    self.consultas_submenu.pack_forget()
                    # Mostrar este submenu
                    self.produtos_submenu.pack(fill="x", pady=2)

            def toggle_config_submenu():
                if self.config_submenu.winfo_ismapped():
                    self.config_submenu.pack_forget()
                else:
                    # Esconder outros submenus
                    self.produtos_submenu.pack_forget()
                    self.finance_submenu.pack_forget()
                    self.consultas_submenu.pack_forget()
                    # Mostrar este submenu
                    self.config_submenu.pack(fill="x", pady=2)

            def toggle_finance_submenu():
                if self.finance_submenu.winfo_ismapped():
                    self.finance_submenu.pack_forget()
                else:
                    # Esconder outros submenus
                    self.produtos_submenu.pack_forget()
                    self.config_submenu.pack_forget()
                    self.consultas_submenu.pack_forget()
                    # Mostrar este submenu
                    self.finance_submenu.pack(fill="x", pady=2)

            def toggle_consultas_submenu():
                if self.consultas_submenu.winfo_ismapped():
                    self.consultas_submenu.pack_forget()
                else:
                    # Esconder outros submenus
                    self.produtos_submenu.pack_forget()
                    self.config_submenu.pack_forget()
                    self.finance_submenu.pack_forget()
                    # Mostrar este submenu
                    self.consultas_submenu.pack(fill="x", pady=2)

            # Associa as novas funções aos botões
            self.toggle_produtos_submenu = toggle_produtos_submenu
            btn_produtos.config(command=toggle_produtos_submenu)

            self.toggle_config_submenu = toggle_config_submenu
            btn_config.config(command=toggle_config_submenu)

            self.toggle_finance_submenu = toggle_finance_submenu
            btn_finance.config(command=toggle_finance_submenu)

            self.toggle_consultas_submenu = toggle_consultas_submenu
            btn_consultas.config(command=toggle_consultas_submenu)

        # Atualizar as funções de toggle
        update_toggle_functions()

        # Adicionar separador na parte inferior
        bottom_separator = tk.Frame(self.sidebar, height=1, bg="#475569")
        bottom_separator.pack(fill="x", padx=15, pady=5, side="bottom")

        # Versão do sistema
        version_label = tk.Label(self.sidebar,
                            text="v1.0.3",
                            font=("Segoe UI", 8),
                            bg=SIDEBAR_BG,
                            fg="#94a3b8")
        version_label.pack(side="bottom", pady=10)

        # Badge de Modo Evento (visível quando habilitado nas configurações)
        self.event_mode_badge = tk.Label(self.sidebar, text="Modo Evento ATIVO",
                                         font=("Segoe UI", 9, "bold"),
                                         bg="#f59e0b", fg="#1f2937", padx=10, pady=6)
        self.event_mode_badge.pack_forget()

        # Badge de Modo Offline (quando sem conex3o)
        self.offline_badge = tk.Label(self.sidebar, text="Modo Offline",
                                      font=("Segoe UI", 9, "bold"),
                                      bg="#ef4444", fg="#FFFFFF", padx=10, pady=6)
        self.offline_badge.pack_forget()

    def setup_sidebar_ctk(self):
        # Sidebar usando CustomTkinter
        SIDEBAR_BG = "#1e293b"
        MENU_BG = "#334155"
        SUBMENU_BG = "#475569"
        TEXT_COLOR = "#f8fafc"
        HOVER_COLOR = "#4361ee"
        MENU_FONT = ("Montserrat", 10)

        self.sidebar = ctk.CTkScrollableFrame(self.root, width=240, corner_radius=0, fg_color=SIDEBAR_BG)
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        # Topo com logo + texto
        header = ctk.CTkFrame(self.sidebar, fg_color=SIDEBAR_BG)
        header.pack(fill="x", padx=0, pady=(6, 6))
        try:
            icon_image = Image.open("SmartPoint-Icon.png")
            icon_image = icon_image.resize((36, 36), Image.Resampling.LANCZOS)
            self._sidebar_icon = ImageTk.PhotoImage(icon_image)
            ctk.CTkLabel(header, image=self._sidebar_icon, text="", fg_color="transparent").pack(side="left", padx=(8, 8))
        except Exception:
            ctk.CTkLabel(header, text="🧾", text_color=TEXT_COLOR, fg_color="transparent").pack(side="left", padx=(8, 8))
        ctk.CTkLabel(header, text="Smart Point PDV", text_color=TEXT_COLOR, font=("Montserrat", 16, "bold"), fg_color="transparent").pack(side="left")

        def create_menu_button(parent, text, icon, command=None):
            btn = ctk.CTkButton(parent, text=f"{icon}  {text}", fg_color=MENU_BG, hover_color=HOVER_COLOR, text_color=TEXT_COLOR, corner_radius=6, font=MENU_FONT, command=command, height=34)
            btn.pack(fill="x", padx=8, pady=3)
            return btn

        def create_submenu_button(parent, text, command):
            btn = ctk.CTkButton(parent, text=f"  {text}", fg_color=SUBMENU_BG, hover_color=HOVER_COLOR, text_color=TEXT_COLOR, corner_radius=6, font=MENU_FONT, command=command, height=30)
            btn.pack(fill="x", padx=12, pady=2)
            return btn

        # Menus principais
        btn_pdv = create_menu_button(self.sidebar, "PDV", "🛒", self.show_pdv)
        btn_mesas = create_menu_button(self.sidebar, "Mesas", "🍽️", self.show_table_management)
        create_menu_button(self.sidebar, "Catálogo Online", "📱", self.show_online_catalog_page)
        btn_pedidos = create_menu_button(self.sidebar, "Pedidos Online", "📱", self.show_orders)

        # Cadastros + submenu
        btn_produtos = create_menu_button(self.sidebar, "Cadastros", "📋", None)
        self.produtos_submenu = ctk.CTkFrame(self.sidebar, fg_color=SUBMENU_BG)
        create_submenu_button(self.produtos_submenu, "Produtos", self.show_products)
        create_submenu_button(self.produtos_submenu, "Categorias", self.show_category_management)
        create_submenu_button(self.produtos_submenu, "Coleções", self.show_collection_management)
        create_submenu_button(self.produtos_submenu, "Modificadores", self.show_modifiers)
        create_submenu_button(self.produtos_submenu, "Vendedores", self.show_vendor_registration)
        create_submenu_button(self.produtos_submenu, "Fornecedores", self.show_supplier_management)
        create_submenu_button(self.produtos_submenu, "Clientes", self.show_customers)

        # Configurações + submenu
        btn_config = create_menu_button(self.sidebar, "Configurações", "⚙️", None)
        self.config_submenu = ctk.CTkFrame(self.sidebar, fg_color=SUBMENU_BG)
        create_submenu_button(self.config_submenu, "Estabelecimento", self.show_establishment_info)
        create_submenu_button(self.config_submenu, "Etiquetas", self.show_labels_page)
        create_submenu_button(self.config_submenu, "Integrações", self.show_integrations)
        create_submenu_button(self.config_submenu, "Formas de Pagamento", self.show_payment_methods)
        create_submenu_button(self.config_submenu, "Ajuda", self.show_help_page)

        # Financeiro + submenu
        btn_finance = create_menu_button(self.sidebar, "Gestão Financeira", "💰", None)
        self.finance_submenu = ctk.CTkFrame(self.sidebar, fg_color=SUBMENU_BG)
        create_submenu_button(self.finance_submenu, "Controle de Caixa", self.show_cash_control)
        create_submenu_button(self.finance_submenu, "Fiado", self.show_fiado)
        create_submenu_button(self.finance_submenu, "Relatórios", self.show_reports_page)

        # Consultas + submenu
        btn_consultas = create_menu_button(self.sidebar, "Consultas", "🔍", None)
        self.consultas_submenu = ctk.CTkFrame(self.sidebar, fg_color=SUBMENU_BG)
        create_submenu_button(self.consultas_submenu, "Consultor de Vendas", self.show_sales_consultant_page)
        create_submenu_button(self.consultas_submenu, "Consulta de Estoque", self.show_stock_consultation_page)

        # Toggle handlers
        def toggle_produtos_submenu():
            if self.produtos_submenu.winfo_ismapped():
                self.produtos_submenu.pack_forget()
            else:
                self.config_submenu.pack_forget(); self.finance_submenu.pack_forget(); self.consultas_submenu.pack_forget()
                self.produtos_submenu.pack(fill="x", padx=5, pady=2)
        def toggle_config_submenu():
            if self.config_submenu.winfo_ismapped():
                self.config_submenu.pack_forget()
            else:
                self.produtos_submenu.pack_forget(); self.finance_submenu.pack_forget(); self.consultas_submenu.pack_forget()
                self.config_submenu.pack(fill="x", padx=5, pady=2)
        def toggle_finance_submenu():
            if self.finance_submenu.winfo_ismapped():
                self.finance_submenu.pack_forget()
            else:
                self.produtos_submenu.pack_forget(); self.config_submenu.pack_forget(); self.consultas_submenu.pack_forget()
                self.finance_submenu.pack(fill="x", padx=5, pady=2)
        def toggle_consultas_submenu():
            if self.consultas_submenu.winfo_ismapped():
                self.consultas_submenu.pack_forget()
            else:
                self.produtos_submenu.pack_forget(); self.config_submenu.pack_forget(); self.finance_submenu.pack_forget()
                self.consultas_submenu.pack(fill="x", padx=5, pady=2)

        # Conecta botões principais aos toggles
        btn_produtos.configure(command=toggle_produtos_submenu)
        btn_config.configure(command=toggle_config_submenu)
        btn_finance.configure(command=toggle_finance_submenu)
        btn_consultas.configure(command=toggle_consultas_submenu)

        # Rodapé e badges
        ctk.CTkFrame(self.sidebar, height=1, fg_color="#475569").pack(fill="x", padx=10, pady=6)
        ctk.CTkLabel(self.sidebar, text="v1.0.3", text_color="#94a3b8", font=("Segoe UI", 10)).pack(pady=(0, 8))
        self.event_mode_badge = ctk.CTkLabel(self.sidebar, text="Modo Evento ATIVO", text_color="#1f2937", fg_color="#f59e0b", font=("Segoe UI", 11, "bold"), corner_radius=6, padx=10, pady=6)
        self.event_mode_badge.pack_forget()
        self.offline_badge = ctk.CTkLabel(self.sidebar, text="Modo Offline", text_color="#FFFFFF", fg_color="#ef4444", font=("Segoe UI", 11, "bold"), corner_radius=6, padx=10, pady=6)
        self.offline_badge.pack_forget()

    def update_event_mode_badge(self, enabled: bool):
        try:
            if enabled:
                self.event_mode_badge.pack(side="bottom", pady=(0, 6))
            else:
                self.event_mode_badge.pack_forget()
        except Exception:
            pass

    def update_offline_badge(self, enabled: bool):
        try:
            if enabled:
                self.offline_badge.pack(side="bottom", pady=(0, 6))
            else:
                self.offline_badge.pack_forget()
        except Exception:
            pass

    def show_online_catalog_page(self):
        """Limpa a área de conteúdo e exibe o painel de configurações do catálogo online."""
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        # Cria uma instância do novo painel e a exibe
        catalog_panel = OnlineCatalogPanel(self.content_frame, self.api_client)
        catalog_panel.pack(fill="both", expand=True)

    def show_help_page(self):
        """Abre a página de ajuda com instruções de uso do PDV."""
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        panel = HelpPanel(self.content_frame, pdv_main=self)
        panel.pack(fill="both", expand=True)

    def show_sales_consultant_page(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        sales_panel = SalesConsultantPanel(self.content_frame, self.api_client, pdv_main=self)
        sales_panel.pack(fill="both", expand=True)

    def show_labels_page(self):
        # Limpa o conteúdo atual
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        # Cria e exibe o painel de impressão de etiquetas
        labels_panel = LabelPrintingPanel(self.content_frame, self.api_client)
        labels_panel.pack(fill="both", expand=True)

    def show_customers(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        customer_panel = CustomerManagementPanel(self.content_frame, self.api_client)
        customer_panel.pack(fill="both", expand=True)

    def show_fiado(self):
            """
            Exibe o painel de gerenciamento de fiado/dívidas na área de conteúdo principal.
            """
            # Limpa o conteúdo atual
            for widget in self.content_frame.winfo_children():
                widget.destroy()

            # Cria e exibe o painel de fiado
            fiado_panel = FiadoManagementPanel(self.content_frame, self.api_client, pdv_main=self)
            fiado_panel.pack(fill="both", expand=True)

    def show_table_management(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        table_panel = TableManagementPanel(self.content_frame, self.api_client, self)
        table_panel.pack(fill="both", expand=True)

    def toggle_config_submenu(self):
        if self.config_submenu.winfo_ismapped():
            self.config_submenu.pack_forget()
        else:
            self.config_submenu.pack(fill="x", padx=5)

    def toggle_finance_submenu(self):
        if self.finance_submenu.winfo_ismapped():
            self.finance_submenu.pack_forget()
        else:
            self.finance_submenu.pack(fill="x", padx=5)

    def show_establishment_info(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        est_panel = EstablishmentInfoPanel(self.content_frame, self.api_client, pdv_main=self)
        est_panel.pack(fill="both", expand=True)

    def show_integrations(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        panel = IntegrationsPanel(self.content_frame, self.api_client, pdv_main=self)
        panel.pack(fill="both", expand=True)

    def show_payment_methods(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        panel = PaymentMethodsPanel(self.content_frame, self.api_client, pdv_main=self)
        panel.pack(fill="both", expand=True)

    def show_pdv(self):
        # Limpa o conteúdo atual
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        # Exibe o layout padrão do PDV (carrinho, pesquisa e resumo da venda)
        self.setup_default_content()
        # Atualiza as listas para garantir que novos dados apareçam
        self.refresh_customer_cache() # Refresh customer cache
        self.populate_vendor_list()

    def show_vendor_registration(self):
        # Limpa o conteúdo atual
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        # Cria e exibe o painel de gerenciamento de vendedores
        vendor_panel = VendorManagementPanel(self.content_frame, self.api_client)
        vendor_panel.pack(fill="both", expand=True)

    def show_supplier_management(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        panel = SupplierManagementPanel(self.content_frame, self.api_client)
        panel.pack(fill="both", expand=True)

    def toggle_produtos_submenu(self):
        if self.produtos_submenu.winfo_ismapped():
            self.produtos_submenu.pack_forget()
        else:
            self.produtos_submenu.pack_forget()
            self.produtos_submenu.pack(fill="x", padx=5, pady=2)

    def toggle_consultas_submenu(self):
        if self.consultas_submenu.winfo_ismapped():
            self.consultas_submenu.pack_forget()
        else:
            self.consultas_submenu.pack(fill="x", padx=5)

    def show_products(self):
        self.show_product_management()

    def show_product_management(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        self.product_management = ProductManagementPanel(
            self.content_frame,
            self.api_client,
            pdv_refresh_callback=self.refresh_product_cache
        )
        self.product_management.pack(fill="both", expand=True)

    def show_stock_consultation_page(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        stock_panel = StockConsultationPanel(self.content_frame, self.api_client)
        stock_panel.pack(fill="both", expand=True)

    def show_orders(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        self.orders_panel = OrdersManagementPanel(self.content_frame, self.api_client, self, api=api_client)
        self.orders_panel.pack(fill="both", expand=True)

    def show_cash_control(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        from cash_control import CashControlPanel
        cash_panel = CashControlPanel(self.content_frame, self.api_client, self)
        cash_panel.pack(fill="both", expand=True)

    def show_reports_page(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        reports_panel = ReportsPanel(self.content_frame, self.api_client)
        reports_panel.pack(fill="both", expand=True)

    def show_category_management(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        category_panel = CategoryManagementPanel(self.content_frame, self.api_client)
        category_panel.pack(fill="both", expand=True)

    def show_collection_management(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        collection_panel = CollectionManagementPanel(self.content_frame, self.api_client)
        collection_panel.pack(fill="both", expand=True)

    def show_modifiers(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        panel = ModifierManagementPanel(self.content_frame, self.api_client)
        panel.pack(fill="both", expand=True)

    def setup_ui(self):
        # Configuração de cores e estilos modernos
        self.COLORS = {
            "primary": "#2563EB",       # Azul moderno
            "primary_dark": "#1E40AF",  # Azul escuro para hover
            "bg_light": "#F9FAFB",      # Fundo claro
            "white": "#FFFFFF",         # Branco
            "text_dark": "#111827",     # Texto escuro
            "text_light": "#FFFFFF",    # Texto claro
            "accent": "#10B981",        # Verde para destaque
            "danger": "#EF4444",        # Vermelho para alertas
            "gray": "#6B7280",          # Cinza para elementos secundários
            "green": "#00FF00"          # Verde puro para botão de finalizar venda
        }

        # Estilo personalizado para botões e widgets
        self.style = ttk.Style()
        self.style.configure("Primary.TButton", background=self.COLORS["primary"], foreground=self.COLORS["text_dark"])
        self.style.configure("Danger.TButton", background=self.COLORS["danger"], foreground=self.COLORS["text_dark"])
        self.style.configure("Success.TButton", background=self.COLORS["green"], foreground=self.COLORS["text_dark"])

        # Container principal com visual moderno
        self.main_frame = tk.Frame(self.root, bg=self.COLORS["bg_light"])
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)

        # Barra superior
        self.top_frame = tk.Frame(self.main_frame, bg=self.COLORS["primary"], height=70)
        self.top_frame.pack(fill="x", pady=(0, 0))

        # Logo e título
        title_frame = tk.Frame(self.top_frame, bg=self.COLORS["primary"])
        title_frame.pack(side="left", padx=25, pady=15)

        try:
            self.logo_icon = Image.open("Icon.png")
            self.logo_icon = self.logo_icon.resize((50, 50), Image.Resampling.LANCZOS)
            self.logo_img = ImageTk.PhotoImage(self.logo_icon)
            tk.Label(title_frame, image=self.logo_img, bg=self.COLORS["primary"]).pack(side="left", padx=(0, 10))
        except Exception:
            pass

        tk.Label(title_frame, text="", font=("Montserrat", 18, "bold"),
                bg=self.COLORS["primary"], fg=self.COLORS["text_light"]).pack(side="left")
        tk.Label(title_frame, text="", font=("Montserrat", 18),
                bg=self.COLORS["primary"], fg=self.COLORS["text_light"]).pack(side="left", padx=(5, 0))

        # Adiciona seletores de cliente e vendedor
        self.setup_customer_selection()
        self.setup_vendor_selection()

        # Container de conteúdo
        self.content_container = tk.Frame(self.main_frame, bg=self.COLORS["bg_light"], padx=15, pady=15)
        self.content_container.pack(fill="both", expand=True)

        self.content_frame = tk.Frame(self.content_container, bg=self.COLORS["white"], bd=0)
        self.content_frame.pack(fill="both", expand=True, padx=2, pady=2)

        # Inicializa o conteúdo padrão
        self.setup_default_content()

    def setup_ui_ctk(self):
        # Configuração de cores (reutiliza self.COLORS se já existir)
        if not hasattr(self, 'COLORS'):
            self.COLORS = {
                "primary": "#2563EB",
                "primary_dark": "#1E40AF",
                "bg_light": "#F9FAFB",
                "white": "#FFFFFF",
                "text_dark": "#111827",
                "text_light": "#FFFFFF",
                "accent": "#10B981",
                "danger": "#EF4444",
                "gray": "#6B7280",
                "green": "#00FF00"
            }
        # Garante que ttk.Style exista para componentes ttk usados em CTk
        try:
            if not hasattr(self, 'style') or self.style is None:
                from tkinter import ttk as _ttk
                self.style = _ttk.Style()
        except Exception:
            pass

        # Container principal em CTk
        self.main_frame = ctk.CTkFrame(self.root, fg_color=self.COLORS["bg_light"])
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)

        # Barra superior em CTk
        self.top_frame = ctk.CTkFrame(self.main_frame, fg_color=self.COLORS["primary"], height=70, corner_radius=0)
        self.top_frame.pack(fill="x", pady=(0, 0))

        # Logo e título (CTkLabel)
        title_frame = ctk.CTkFrame(self.top_frame, fg_color=self.COLORS["primary"])
        title_frame.pack(side="left", padx=25, pady=15)
        try:
            self.logo_icon = Image.open("Icon.png")
            self.logo_icon = self.logo_icon.resize((50, 50), Image.Resampling.LANCZOS)
            self.logo_img = ImageTk.PhotoImage(self.logo_icon)
            ctk.CTkLabel(title_frame, image=self.logo_img, text="", fg_color="transparent").pack(side="left", padx=(0, 10))
        except Exception:
            pass
        ctk.CTkLabel(title_frame, text="", text_color=self.COLORS["text_light"], font=("Montserrat", 18, "bold"), fg_color="transparent").pack(side="left")
        ctk.CTkLabel(title_frame, text="", text_color=self.COLORS["text_light"], font=("Montserrat", 18), fg_color="transparent").pack(side="left", padx=(5, 0))

        # Seletores (reutiliza implementações atuais; widgets Tk funcionam dentro de CTkFrame)
        self.setup_customer_selection()
        self.setup_vendor_selection()

        # Container de conteúdo CTk
        self.content_container = ctk.CTkFrame(self.main_frame, fg_color=self.COLORS["bg_light"])
        self.content_container.pack(fill="both", expand=True)
        self.content_frame = ctk.CTkFrame(self.content_container, fg_color=self.COLORS["white"], corner_radius=8)
        self.content_frame.pack(fill="both", expand=True, padx=2, pady=2)

        # Conteúdo padrão (usa implementação atual baseada em Tk/ttk dentro do CTkFrame)
        self.setup_default_content()

    def setup_customer_selection(self):
        customer_frame = ctk.CTkFrame(self.top_frame, fg_color=self.COLORS["primary"])
        customer_frame.pack(side="right", padx=15)

        ctk.CTkLabel(
            customer_frame,
            text="Cliente:",
            font=("Montserrat", 14),
            text_color=self.COLORS["text_light"]
        ).pack(side="left")

        # Label para exibir o nome do cliente selecionado
        self.selected_customer_label = ctk.CTkLabel(
            customer_frame,
            text="Consumidor Padrão", # Default value
            font=("Montserrat", 13, "bold"),
            text_color=self.COLORS["text_light"]
        )
        self.selected_customer_label.pack(side="left", padx=5)

        # Botão para abrir o modal de seleção de cliente
        self.select_customer_btn = ctk.CTkButton(customer_frame, text="Alterar Cliente",
                                                 command=self.toggle_customer_search_panel,
                                                 fg_color=self.COLORS["primary"],
                                                 hover_color=self.COLORS["primary_dark"],
                                                 text_color=self.COLORS["text_light"], height=28)
        self.select_customer_btn.pack(side="left", padx=8)

        self.current_customer_id = None # Stores the ID of the currently selected customer
        self.current_customer_name = "Consumidor Padrão" # Stores the name of the currently selected customer

        # Initialize the floating customer search panel
        self.setup_floating_customer_search_panel()

    def setup_vendor_selection(self):
        vendor_frame = ctk.CTkFrame(self.top_frame, fg_color=self.COLORS["primary"])
        vendor_frame.pack(side="right", padx=15)

        ctk.CTkLabel(
            vendor_frame,
            text="Vendedor:",
            font=("Montserrat", 12),
            text_color=self.COLORS["text_light"]
        ).pack(side="left")

        self.vendor_var = tk.StringVar()
        self.vendor_option = ctk.CTkOptionMenu(vendor_frame, variable=self.vendor_var, values=[],
                                               fg_color=self.COLORS["white"],
                                               button_color=self.COLORS["primary"],
                                               button_hover_color=self.COLORS["primary_dark"],
                                               text_color=self.COLORS["text_dark"],
                                               width=220, height=36)
        self.vendor_option.pack(side="left", padx=10)

    def refresh_customer_cache(self, force=True):
        """Carrega a lista de clientes em segundo plano e atualiza o cache local."""
        if self._customer_cache_loading:
            return

        if not force and self.all_customers_cache is not None:
            self.search_customer_by_name()
            return

        def worker():
            error = None
            customers = []
            try:
                customers = self.api_client.get_customers() or []
                customers.sort(key=lambda c: c.get('name', '').lower())
            except Exception as exc:  # pragma: no cover - falha de rede
                error = exc

            def apply_result():
                self._customer_cache_loading = False
                default_customer = {"id": None, "name": "Consumidor Padrão"}
                if error is not None:
                    if self.all_customers_cache is None:
                        self.all_customers_cache = [default_customer]
                    try:
                        messagebox.showerror("Erro de Rede", f"Falha ao carregar lista de clientes: {error}")
                    except Exception:
                        pass
                    self._last_customer_query = None
                    self.search_customer_by_name()
                    return

                customer_list = customers if customers else []
                self.all_customers_cache = [default_customer] + customer_list
                self._last_customer_query = None
                self.search_customer_by_name()

            self.root.after(0, apply_result)

        self._customer_cache_loading = True
        threading.Thread(target=worker, daemon=True).start()

    def populate_vendor_list(self, vendors):
        """Preenche o combobox de vendedores com os dados fornecidos."""
        self.vendor_mapping = {}
        vendor_names = []
        if vendors:
            for vendor in vendors:
                vendor_names.append(vendor["name"])
                self.vendor_mapping[vendor["name"]] = vendor.get("id", "")
        try:
            # Se for CTkOptionMenu
            if hasattr(self, 'vendor_option') and self.vendor_option is not None:
                self.vendor_option.configure(values=vendor_names or [""])
                if vendor_names:
                    self.vendor_option.set(vendor_names[0])
                return
        except Exception:
            pass
        # Fallback para ttk.Combobox caso exista
        try:
            if hasattr(self, 'vendor_combobox') and self.vendor_combobox is not None:
                self.vendor_combobox["values"] = vendor_names
        except Exception:
            pass

    def setup_default_content(self):
        # Layout com CTk nos painéis/botões principais
        # Container esquerdo para pesquisa e carrinho
        self.left_frame = ctk.CTkFrame(self.content_frame, fg_color=self.COLORS["white"])
        self.left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))

        # Área de pesquisa moderna
        search_frame = ctk.CTkFrame(self.left_frame, fg_color=self.COLORS["white"])
        search_frame.pack(fill="x", pady=(0, 20))

        search_container = ctk.CTkFrame(search_frame, fg_color=self.COLORS["bg_light"])
        search_container.pack(fill="x", pady=(0, 5), ipady=6, ipadx=5)

        ctk.CTkLabel(
            search_container,
            text="Código EAN:",
            font=("Montserrat", 12),
            text_color=self.COLORS["text_dark"]
        ).pack(side="left", padx=(10, 0))

        # Entrada moderna com foco no EAN
        self.ean_entry = ctk.CTkEntry(search_container, font=("Montserrat", 12), width=280, height=40)
        self.ean_entry.pack(side="left", padx=10, fill="x", expand=True)
        # Aceita EAN de produto e também código de comanda
        self.ean_entry.bind("<Return>", lambda e: self.search_ean_or_comanda())
        self.ean_entry.focus_set()  # Foco automático

        # Botão de busca moderno
        search_btn = ctk.CTkButton(search_container, text="Buscar", command=self.search_product,
                                    fg_color=self.COLORS["primary"], hover_color=self.COLORS["primary_dark"],
                                    text_color=self.COLORS["text_light"], width=110, height=40)
        search_btn.pack(side="left", padx=6)

        # Botão de pesquisa por nome com ícone moderno
        try:
            self.search_icon = Image.open("assets/search.png")
            self.search_icon = self.search_icon.resize((20, 20), Image.Resampling.LANCZOS)
            self.search_img = ImageTk.PhotoImage(self.search_icon)
            self.search_by_name_btn = ctk.CTkButton(search_container, image=self.search_img, text="",
                                                    width=44, height=40, command=self.toggle_search_panel,
                                                    fg_color=self.COLORS["primary"], hover_color=self.COLORS["primary_dark"])
        except Exception:
            self.search_by_name_btn = ctk.CTkButton(search_container, text="🔍", width=44, height=40,
                                                    command=self.toggle_search_panel,
                                                    fg_color=self.COLORS["primary"], hover_color=self.COLORS["primary_dark"],
                                                    text_color=self.COLORS["text_light"])
        self.search_by_name_btn.pack(side="left", padx=5)

        # Atalho (mostrar visualmente)
        search_hint = ctk.CTkLabel(search_frame, text="F9 - Pesquisar por nome", font=("Montserrat", 9),
                                   text_color=self.COLORS["gray"])
        search_hint.pack(anchor="e")

        # Painel flutuante modernizado
        self.setup_floating_search_panel()

        # Área do carrinho moderna
        self.setup_modern_cart()

        # Lado direito: resumo moderno da venda
        self.setup_modern_summary()

        # Atalhos
        self.root.bind("<F10>", lambda event: self.finish_sale())
        self.root.bind("<F9>", lambda event: self.toggle_search_panel())
        self.root.bind("<F12>", lambda event: self.toggle_customer_search_panel())

    def setup_floating_search_panel(self):
        # Sombra desativada em todos os SOs
        self.shadow_frame = None

        # Painel com design moderno (CustomTkinter exige width/height no construtor)
        # Aumenta a altura para exibir mais resultados
        self.search_float_panel = ctk.CTkFrame(self.content_frame, fg_color=self.COLORS["white"], width=720, height=820)
        self.search_float_panel.place(relx=0.5, rely=0.5, anchor="center")
        self.search_float_panel.place_forget()

        # Cabeçalho do painel
        header_frame = ctk.CTkFrame(self.search_float_panel, fg_color=self.COLORS["primary"], height=40)
        header_frame.pack(fill="x")

        ctk.CTkLabel(header_frame, text="Pesquisar Produto", font=("Montserrat", 12, "bold"),
                     text_color=self.COLORS["text_dark"]).pack(side="left", padx=15, pady=8)

        # Botão de fechar moderno
        try:
            self.close_icon = Image.open("assets/close.png")
            self.close_icon = self.close_icon.resize((12, 12), Image.Resampling.LANCZOS)
            self.close_img = ImageTk.PhotoImage(self.close_icon)
            close_btn = ctk.CTkButton(header_frame, image=self.close_img, text="",
                                      fg_color=self.COLORS["primary"], hover_color=self.COLORS["primary_dark"],
                                      width=28, height=28, command=self.hide_search_panel)
        except Exception:
            close_btn = ctk.CTkButton(header_frame, text="✕",
                                      fg_color=self.COLORS["primary"], hover_color=self.COLORS["primary_dark"],
                                      text_color=self.COLORS["text_light"], width=28, height=28,
                                      command=self.hide_search_panel)
        close_btn.pack(side="right", padx=10)

        # Conteúdo do painel
        content_frame = ctk.CTkFrame(self.search_float_panel, fg_color=self.COLORS["white"])
        content_frame.pack(fill="both", expand=True)

        # Campo de busca com ícone
        search_box_frame = ctk.CTkFrame(content_frame, fg_color=self.COLORS["bg_light"])
        search_box_frame.pack(fill="x", pady=(0, 10), ipady=5)

        try:
            self.search_small_icon = Image.open("assets/search_small.png")
            self.search_small_icon = self.search_small_icon.resize((16, 16), Image.Resampling.LANCZOS)
            self.search_small_img = ImageTk.PhotoImage(self.search_small_icon)
            tk.Label(
                search_box_frame,
                image=self.search_small_img,
                bg=self.COLORS["bg_light"]
            ).pack(side="left", padx=(10, 5))
        except Exception:
            tk.Label(
                search_box_frame,
                text="🔍",
                bg=self.COLORS["bg_light"],
                fg=self.COLORS["text_dark"]
            ).pack(side="left", padx=(10, 5))

        self.name_search_var = tk.StringVar()
        # Aumenta fonte e altura do campo de busca para melhor leitura
        self.name_search_entry = ctk.CTkEntry(search_box_frame, textvariable=self.name_search_var, font=("Montserrat", 16), width=480, height=48)
        self.name_search_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.name_search_entry.bind("<Return>", lambda e: self.select_first_product())

        # Lista de produtos com estilo moderno
        list_frame = tk.Frame(content_frame, bg=self.COLORS["white"], bd=1, relief="solid")
        list_frame.pack(fill="both", expand=True)

        # Scrollbar personalizada
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side="right", fill="y")

        # Produtos maiores para facilitar leitura
        self.product_listbox = tk.Listbox(
            list_frame,
            font=("Montserrat", 18),
            bg=self.COLORS["white"],
            fg=self.COLORS["text_dark"],
            selectbackground=self.COLORS["primary"],
            selectforeground=self.COLORS["text_light"],
            activestyle="none",
            height=16
        )
        self.product_listbox.pack(side="left", fill="both", expand=True)
        self.product_listbox.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.product_listbox.yview)

        self.product_listbox.bind("<Double-1>", self.select_product_from_list)
        self.product_listbox.bind("<Return>", self.select_product_from_list)

        # Rodapé com dica de uso
        footer_frame = tk.Frame(content_frame, bg=self.COLORS["white"])
        footer_frame.pack(fill="x", pady=(10, 0))

        tk.Label(
            footer_frame,
            text="Dica: Pressione Enter para selecionar o primeiro item",
            font=("Montserrat", 9),
            fg=self.COLORS["text_dark"],
            bg=self.COLORS["white"]
        ).pack(side="left")

        select_btn = ttk.Button(
            footer_frame,
            text="Selecionar",
            command=self.select_product_from_list,
            style="Primary.TButton"
        )
        select_btn.pack(side="right")

        # --- OTIMIZAÇÃO: Alterar o trace para usar a função de debounce ---
        self.name_search_var.trace_add("write", self.on_search_key_press)


    def setup_modern_cart(self):
        # Título do carrinho com ícone
        cart_header = ctk.CTkFrame(self.left_frame, fg_color=self.COLORS["white"])
        cart_header.pack(fill="x", pady=(0, 10))

        try:
            self.cart_icon = Image.open("assets/cart.png")
            self.cart_icon = self.cart_icon.resize((20, 20), Image.Resampling.LANCZOS)
            self.cart_img = ImageTk.PhotoImage(self.cart_icon)
            ctk.CTkLabel(
                cart_header,
                image=self.cart_img,
                text="",
                fg_color="transparent"
            ).pack(side="left", padx=(0, 8))
        except Exception:
            pass

        ctk.CTkLabel(
            cart_header,
            text="Carrinho de Compras",
            font=("Montserrat", 14, "bold"),
            text_color=self.COLORS["text_dark"]
        ).pack(side="left")

        # Container do Treeview com borda
        tree_container = ctk.CTkFrame(self.left_frame, fg_color=self.COLORS["bg_light"])
        tree_container.pack(fill="both", expand=True)

        tree_frame = ctk.CTkFrame(tree_container, fg_color=self.COLORS["white"])
        tree_frame.pack(fill="both", expand=True, padx=1, pady=1)

        # Cabeçalho em CustomTkinter para o carrinho (substitui os headings do Treeview)
        header_bar = ctk.CTkFrame(tree_container, fg_color=self.COLORS["white"])
        header_bar.pack(fill="x", padx=1, pady=(0, 1), before=tree_frame)
        # Acompanhar alinhamento do Treeview: produto flexível, demais fixos
        try:
            header_bar.grid_columnconfigure(0, weight=1)
            header_bar.grid_columnconfigure(1, minsize=100)
            header_bar.grid_columnconfigure(2, minsize=60)
            header_bar.grid_columnconfigure(3, minsize=120)
        except Exception:
            pass
        header_font_size = 14 if IS_MAC else 12
        ctk.CTkLabel(header_bar, text="Produto", font=("Montserrat", header_font_size, "bold"),
                     text_color=self.COLORS["text_dark"], anchor="w").grid(row=0, column=0, sticky="w", padx=(6, 0))
        ctk.CTkLabel(header_bar, text="Preço Unit.", font=("Montserrat", header_font_size, "bold"),
                     text_color=self.COLORS["text_dark"], anchor="e").grid(row=0, column=1, sticky="e")
        ctk.CTkLabel(header_bar, text="Qtd", font=("Montserrat", header_font_size, "bold"),
                     text_color=self.COLORS["text_dark"], anchor="center").grid(row=0, column=2)
        ctk.CTkLabel(header_bar, text="Subtotal", font=("Montserrat", header_font_size, "bold"),
                     text_color=self.COLORS["text_dark"], anchor="e").grid(row=0, column=3, sticky="e")

        # Scrollbar personalizada
        self.tree_scroll = ttk.Scrollbar(tree_frame)
        self.tree_scroll.pack(side="right", fill="y")

        # Estilizar o Treeview (estilo próprio do carrinho) e ocultar headings nativos
        cart_rowheight = 44 if IS_MAC else 36
        cart_font_size = 14 if IS_MAC else 11
        self.style.configure(
            "Cart.Treeview",
            background=self.COLORS["white"],
            foreground=self.COLORS["text_dark"],
            rowheight=cart_rowheight,
            fieldbackground=self.COLORS["white"],
            font=("Montserrat", cart_font_size)
        )
        # Remove apenas os headings deste Treeview específico
        try:
            self.style.layout("Cart.Treeview.Heading", [])
        except Exception:
            pass

        # Configuração das colunas
        self.cart_tree = ttk.Treeview(
            tree_frame,
            columns=("id", "produto", "preco", "qtd", "subtotal"),
            show="headings",
            height=15,
            style="Cart.Treeview"
        )

        # Ajuste das colunas
        self.cart_tree.column("id", width=0, stretch=False)
        self.cart_tree.column("produto", width=(260 if IS_MAC else 220), anchor="w", stretch=True)
        self.cart_tree.column("preco", width=100, anchor="e", stretch=False)
        self.cart_tree.column("qtd", width=60, anchor="center", stretch=False)
        self.cart_tree.column("subtotal", width=120, anchor="e", stretch=False)

        # Cabeçalhos ocultos (mantidos por compatibilidade)
        self.cart_tree.heading("id", text="")
        self.cart_tree.heading("produto", text="")
        self.cart_tree.heading("preco", text="")
        self.cart_tree.heading("qtd", text="")
        self.cart_tree.heading("subtotal", text="")

        self.cart_tree.pack(side="left", fill="both", expand=True)
        self.tree_scroll.config(command=self.cart_tree.yview)
        self.cart_tree.config(yscrollcommand=self.tree_scroll.set)

        # Menu de contexto moderno
        self.tree_menu = tk.Menu(
            self.cart_tree,
            tearoff=0,
            bg=self.COLORS["white"],
            activebackground=self.COLORS["primary"],
            activeforeground=self.COLORS["text_light"],
            font=("Montserrat", 10)
        )
        self.tree_menu.add_command(label="Remover Item", command=self.remove_selected_item)
        self.tree_menu.add_command(label="Alterar Quantidade", command=self.change_quantity)
        self.tree_menu.add_separator()

        self.cart_tree.bind("<Button-3>", self.show_tree_menu)
        self.cart_tree.bind("<Double-1>", self.change_quantity)


    def setup_modern_summary(self):
        # Container do resumo com visual moderno e sombra
        self.right_frame = ctk.CTkFrame(self.content_frame, fg_color=self.COLORS["white"], width=320)
        # Aumenta o espaçamento: direita, superior e inferior para não ficar colado no canto
        self.right_frame.pack(side="right", fill="y", padx=(10, 16), pady=(16, 16))
        self.right_frame.pack_propagate(False)

        # Área de resumo com visual moderno
        summary_container = ctk.CTkFrame(self.right_frame, fg_color=self.COLORS["white"])
        summary_container.pack(fill="x", pady=(0, 15), ipady=15)

        # Título do resumo com ícone
        summary_title = ctk.CTkFrame(summary_container, fg_color=self.COLORS["white"])
        summary_title.pack(fill="x")

        try:
            self.receipt_icon = Image.open("assets/receipt.png")
            self.receipt_icon = self.receipt_icon.resize((20, 20), Image.Resampling.LANCZOS)
            self.receipt_img = ImageTk.PhotoImage(self.receipt_icon)
            ctk.CTkLabel(
                summary_title,
                image=self.receipt_img,
                text="",
                fg_color="transparent"
            ).pack(side="left", padx=(0, 8))
        except Exception:
            pass

        ctk.CTkLabel(
            summary_title,
            text="Resumo da Venda",
            font=("Montserrat", 14, "bold"),
            text_color=self.COLORS["text_dark"]
        ).pack(side="left")

        # Separador visual
        separator = ctk.CTkFrame(summary_container, height=1, fg_color=self.COLORS["bg_light"])
        separator.pack(fill="x", padx=15)

        # Conteúdo do resumo
        totals_frame = ctk.CTkFrame(summary_container, fg_color=self.COLORS["white"])
        totals_frame.pack(fill="x")

        # Contador de itens
        items_frame = ctk.CTkFrame(totals_frame, fg_color=self.COLORS["white"])
        items_frame.pack(fill="x", pady=5)

        ctk.CTkLabel(
            items_frame,
            text="Itens:",
            font=("Montserrat", 12),
            text_color=self.COLORS["text_dark"]
        ).pack(side="left")

        self.items_count_label = ctk.CTkLabel(
            items_frame,
            text="0",
            font=("Montserrat", 12, "bold"),
            text_color=self.COLORS["text_dark"]
        )
        self.items_count_label.pack(side="right")

        # Subtotal
        subtotal_frame = ctk.CTkFrame(totals_frame, fg_color=self.COLORS["white"])
        subtotal_frame.pack(fill="x", pady=5)

        ctk.CTkLabel(
            subtotal_frame,
            text="Subtotal:",
            font=("Montserrat", 12),
            text_color=self.COLORS["text_dark"]
        ).pack(side="left")

        self.subtotal_label = ctk.CTkLabel(
            subtotal_frame,
            text="R$ 0,00",
            font=("Montserrat", 12),
            text_color=self.COLORS["text_dark"]
        )
        self.subtotal_label.pack(side="right")

        # Desconto
        discount_frame = ctk.CTkFrame(totals_frame, fg_color=self.COLORS["white"])
        discount_frame.pack(fill="x", pady=5)

        ctk.CTkLabel(
            discount_frame,
            text="Desconto:",
            font=("Montserrat", 12),
            text_color=self.COLORS["text_dark"]
        ).pack(side="left")

        self.discount_label = ctk.CTkLabel(
            discount_frame,
            text="R$ 0,00",
            font=("Montserrat", 12, "bold"),
            text_color=self.COLORS["danger"]
        )
        self.discount_label.pack(side="right")

        # Acréscimo (NOVO)
        surcharge_frame = ctk.CTkFrame(totals_frame, fg_color=self.COLORS["white"])
        surcharge_frame.pack(fill="x", pady=5)

        ctk.CTkLabel(
            surcharge_frame,
            text="Acréscimo:",
            font=("Montserrat", 12),
            text_color=self.COLORS["text_dark"]
        ).pack(side="left")

        self.surcharge_label = ctk.CTkLabel(
            surcharge_frame,
            text="R$ 0,00",
            font=("Montserrat", 12, "bold"),
            text_color=self.COLORS["accent"]
        )
        self.surcharge_label.pack(side="right")

        # Separador visual
        separator2 = ctk.CTkFrame(totals_frame, height=1, fg_color=self.COLORS["bg_light"])
        separator2.pack(fill="x", pady=10)

        # Total em destaque
        total_frame = ctk.CTkFrame(totals_frame, fg_color=self.COLORS["white"])
        total_frame.pack(fill="x", pady=5)

        ctk.CTkLabel(
            total_frame,
            text="TOTAL:",
            font=("Montserrat", 16, "bold"),
            text_color=self.COLORS["text_dark"]
        ).pack(side="left")

        self.total_label = ctk.CTkLabel(
            total_frame,
            text="R$ 0,00",
            font=("Montserrat", 16, "bold"),
            text_color=self.COLORS["primary"]
        )
        self.total_label.pack(side="right")

        # Área de ações com botões modernos
        actions_container = ctk.CTkFrame(self.right_frame, fg_color=self.COLORS["white"])
        actions_container.pack(fill="x", pady=(0, 10))

        # Botões de ação (CTk)
        action_buttons = [
            {
                "text": "Adicionar Desconto",
                "icon": "minus.png",
                "command": self.apply_discount,
                "colors": {
                    "bg": self.COLORS["primary"], "fg": self.COLORS["text_light"],
                    "activebackground": self.COLORS["primary_dark"], "activeforeground": self.COLORS["text_light"]
                }
            },
            {
                "text": "Adicionar Acréscimo",
                "icon": "plus.png",
                "command": self.apply_surcharge,
                "colors": {
                    "bg": self.COLORS["primary"], "fg": self.COLORS["text_light"],
                    "activebackground": self.COLORS["primary_dark"], "activeforeground": self.COLORS["text_light"]
                }
            },
            {
                "text": "Salvar Pré-venda",
                "icon": "receipt.png",
                "command": self.save_pre_sale,
                "colors": {
                    "bg": self.COLORS["accent"], "fg": self.COLORS["text_light"],
                    "activebackground": "#0E9F6E", "activeforeground": self.COLORS["text_light"]
                }
            },
            {
                "text": "Carregar Pré-venda",
                "icon": "receipt.png",
                "command": self.load_pre_sale,
                "colors": {
                    "bg": self.COLORS["accent"], "fg": self.COLORS["text_light"],
                    "activebackground": "#0E9F6E", "activeforeground": self.COLORS["text_light"]
                }
            },
            {
                "text": "Limpar Carrinho",
                "icon": "trash.png",
                "command": self.clear_cart,
                "colors": {
                    "bg": self.COLORS["danger"], "fg": self.COLORS["text_light"],
                    "activebackground": "#D03434", "activeforeground": self.COLORS["text_light"]
                }
            }
        ]

        for btn_config in action_buttons:
            btn_frame = ctk.CTkFrame(actions_container, fg_color=self.COLORS["white"])
            btn_frame.pack(fill="x", pady=5)

            try:
                icon = Image.open(f"assets/{btn_config['icon']}")
                icon = icon.resize((16, 16), Image.Resampling.LANCZOS)
                icon_img = ImageTk.PhotoImage(icon)
                # Guarda referência para não ser coletado
                setattr(self, f"{btn_config['icon'].split('.')[0]}_img", icon_img)
                btn = ctk.CTkButton(
                    btn_frame,
                    text=btn_config["text"],
                    image=icon_img,
                    command=btn_config["command"],
                    fg_color=btn_config["colors"]["bg"],
                    hover_color=btn_config["colors"].get("activebackground", btn_config["colors"]["bg"]),
                    text_color=btn_config["colors"]["fg"],
                    height=36,
                    corner_radius=6,
                    font=("Montserrat", 10, "bold")
                )
            except Exception:
                btn = ctk.CTkButton(
                    btn_frame,
                    text=btn_config["text"],
                    command=btn_config["command"],
                    fg_color=btn_config["colors"]["bg"],
                    hover_color=btn_config["colors"].get("activebackground", btn_config["colors"]["bg"]),
                    text_color=btn_config["colors"]["fg"],
                    height=36,
                    corner_radius=6,
                    font=("Montserrat", 10, "bold")
                )

            btn.pack(fill="x", pady=2)

        # Botão finalizar venda com visual destacado
        finish_container = ctk.CTkFrame(self.right_frame, fg_color=self.COLORS["white"])
        finish_container.pack(fill="x")

        # --- MODIFICAÇÃO: Convertido para tk.Button ---
        finish_sale_btn = ctk.CTkButton(finish_container, text="FINALIZAR VENDA", command=self.finish_sale,
                                        font=("Montserrat", 12, "bold"), fg_color=self.COLORS["accent"],
                                        hover_color="#0E9A6C", text_color=self.COLORS["text_light"], height=40,
                                        corner_radius=8)
        finish_sale_btn.pack(fill="x", pady=6)

        # Atalho visual
        finish_hint = ctk.CTkLabel(
            self.right_frame,
            text="F10 - Finalizar Venda",
            font=("Montserrat", 9),
            text_color=self.COLORS["gray"]
        )
        finish_hint.pack(anchor="e")

    def apply_discount(self):
        """Abre uma janela para aplicar um desconto ao total da venda."""
        subtotal = sum(item["subtotal"] for item in self.cart)
        if subtotal <= 0:
            messagebox.showwarning("Aviso", "Não é possível aplicar desconto a um carrinho vazio.", parent=self.root)
            return

        discount = simpledialog.askfloat("Desconto", "Digite o valor do desconto (R$):",
                                         parent=self.root, minvalue=0.0, maxvalue=subtotal)
        if discount is not None:
            self.current_discount = discount
            self.current_surcharge = 0.0 # Zera o acréscimo se um desconto for aplicado
            self.update_total()

    def apply_surcharge(self):
        """Abre uma janela para aplicar um acréscimo ao total da venda."""
        subtotal = sum(item["subtotal"] for item in self.cart)
        if subtotal <= 0:
            messagebox.showwarning("Aviso", "Não é possível aplicar acréscimo a um carrinho vazio.", parent=self.root)
            return

        surcharge = simpledialog.askfloat("Acréscimo", "Digite o valor do acréscimo (R$):",
                                          parent=self.root, minvalue=0.0)
        if surcharge is not None:
            self.current_surcharge = surcharge
            self.current_discount = 0.0 # Zera o desconto se um acréscimo for aplicado
            self.update_total()

    def search_product(self):
        ean_code = self.ean_entry.get().strip()
        if not ean_code:
            CustomMessageBox.show(self.root, "Erro", "Por favor, digite um código EAN!", type="error")
            return
        try:
            product = self.api_client.get_product_by_ean(ean_code)
        except Exception:
            product = None
        if not product:
            # Fallback: tenta carregar itens de uma comanda com este código
            if self.load_comanda_items(ean_code):
                self.ean_entry.delete(0, tk.END)
                self.ean_entry.focus()
                return
            CustomMessageBox.show(self.root, "Erro", f"Produto com EAN {ean_code} não encontrado!", type="error")
            return
        self.add_to_cart(product)
        self.ean_entry.delete(0, tk.END)
        self.ean_entry.focus()

    def toggle_search_panel(self):
        if self.search_float_panel.winfo_ismapped():
            self.hide_search_panel()
        else:
            # Ajusta dinamicamente o tamanho do modal conforme o SO e o tamanho da janela
            try:
                self.root.update_idletasks()
                root_w = max(self.root.winfo_width(), 1)
                root_h = max(self.root.winfo_height(), 1)
            except Exception:
                root_w = 800
                root_h = 600

            # Define alvo base por SO (Windows menor para evitar exagero em DPI alto)
            if IS_WINDOWS:
                target_w = 560
                target_h = 460
                list_rows = 8
            else:
                target_w = 720
                target_h = 820
                list_rows = 20
            panel_w = min(target_w, int(root_w * 0.9))
            panel_h = min(target_h, int(root_h * 0.7))

            # Aplica dimensões no painel e na sombra
            try:
                self.search_float_panel.configure(width=panel_w, height=panel_h)
            except Exception:
                pass
            if self.shadow_frame is not None:
                try:
                    self.shadow_frame.place_configure(width=panel_w + 4, height=panel_h + 4)
                except Exception:
                    pass
            try:
                if hasattr(self, "product_listbox") and self.product_listbox.winfo_exists():
                    self.product_listbox.config(height=list_rows)
            except Exception:
                pass

            if hasattr(self, "product_listbox") and self.product_listbox.winfo_exists():
                self.product_listbox.delete(0, tk.END)
                self.product_listbox.insert(tk.END, "Carregando produtos...")
            self._current_product_list_items = None
            # Modo tempo real entre dispositivos: sempre força busca nova do backend.
            self.refresh_product_cache(force=True)

            # Centraliza sombra e painel
            if self.shadow_frame is not None:
                self.shadow_frame.place(relx=0.5, rely=0.5, anchor="center")
            self.search_float_panel.place(relx=0.5, rely=0.5, anchor="center")
            if self.shadow_frame is not None:
                self.shadow_frame.lift()
            self.search_float_panel.lift()
            self.name_search_entry.focus()

    def hook_comanda_scanner(self):
        try:
            if hasattr(self, 'ean_entry') and self.ean_entry:
                self.ean_entry.bind("<Return>", lambda e: self.search_ean_or_comanda())
        except Exception:
            pass

    def search_ean_or_comanda(self):
        code = self.ean_entry.get().strip()
        if not code:
            CustomMessageBox.show(self.root, "Erro", "Por favor, digite um codigo!", type="error")
            return
        try:
            product = self.api_client.get_product_by_ean(code)
        except Exception:
            product = None
        if product:
            self.add_to_cart(product)
            self.ean_entry.delete(0, tk.END)
            self.ean_entry.focus()
            return
        if self.load_comanda_items(code):
            self.ean_entry.delete(0, tk.END)
            self.ean_entry.focus()
            return
        CustomMessageBox.show(self.root, "Erro", f"Codigo nao encontrado: {code}", type="error")

    def _tables_lookup_ttl(self) -> float:
        try:
            return max(1.0, float(os.environ.get("PDV_TABLES_LOOKUP_TTL_SECONDS", "6.0")))
        except Exception:
            return 6.0

    def _tables_lookup_force_cooldown(self) -> float:
        try:
            return max(1.0, float(os.environ.get("PDV_TABLES_LOOKUP_FORCE_COOLDOWN_SECONDS", "4.0")))
        except Exception:
            return 4.0

    def _invalidate_tables_lookup_cache(self):
        self._tables_lookup_cache = []
        self._tables_lookup_cached_at = 0.0

    def _fetch_tables_for_lookup(self, force_refresh: bool = False):
        now = time.monotonic()
        if (
            not force_refresh
            and self._tables_lookup_cache
            and (now - self._tables_lookup_cached_at) < self._tables_lookup_ttl()
        ):
            return list(self._tables_lookup_cache)

        try:
            tables = self.api_client.get_tables() or []
            if isinstance(tables, list):
                self._tables_lookup_cache = list(tables)
                self._tables_lookup_cached_at = now
            else:
                tables = []
            if force_refresh:
                self._tables_lookup_last_forced_at = now
            return list(self._tables_lookup_cache)
        except Exception:
            return list(self._tables_lookup_cache)

    def _find_comanda_table(self, tables, code: str):
        if not code:
            return None
        code = str(code).strip()
        for table in tables or []:
            if str(table.get('comandaCode', '')).strip() == code:
                return table
        expected_name = f"Comanda {code}"
        return next((table for table in (tables or []) if table.get('name') == expected_name), None)

    def load_comanda_items(self, code: str) -> bool:
        normalized_code = str(code or "").strip()
        if not normalized_code:
            return False

        tables = self._fetch_tables_for_lookup(force_refresh=False)
        target = self._find_comanda_table(tables, normalized_code)

        if not target:
            now = time.monotonic()
            cache_age = now - self._tables_lookup_cached_at
            should_force_refresh = (
                (not tables or cache_age >= max(1.0, self._tables_lookup_ttl() / 2.0))
                and (now - self._tables_lookup_last_forced_at) >= self._tables_lookup_force_cooldown()
            )
            if should_force_refresh:
                tables = self._fetch_tables_for_lookup(force_refresh=True)
                target = self._find_comanda_table(tables, normalized_code)

        if not target:
            return False

        items = target.get('currentOrder') or []
        if not items:
            CustomMessageBox.show(self.root, "Comanda", "Esta comanda nao possui itens.", type="info")
            return True
        new_cart = []
        for it in items:
            pid = it.get('productId') or it.get('id') or it.get('id_in_order')
            name = it.get('name', 'Item')
            price = float(it.get('price', 0.0) or 0.0)
            qty = int(it.get('quantity', 1) or 1)
            item_id = it.get('id_in_order') or pid
            new_cart.append({'id': item_id, 'productId': it.get('productId', pid), 'name': name, 'price': price, 'quantity': qty, 'subtotal': price * qty})
        self.cart = new_cart
        self.loaded_comanda_table_id = target.get('id')
        self.update_cart_display()
        self.update_total()
        CustomMessageBox.show(self.root, "Comanda", f"Itens carregados: {target.get('name','')}.", type="info")
        return True

    def refresh_product_cache(self, force=True):
        """Busca os produtos da API em segundo plano e atualiza o cache local."""
        if self._product_cache_loading:
            return

        if not force and self.all_products_cache is not None:
            # Já temos dados recentes em cache
            self.search_product_by_name()
            return

        def worker():
            error = None
            products = []
            try:
                # use_cache=False garante que as alterações de outro dispositivo apareçam imediatamente.
                products = self.api_client.get_products(use_cache=False) or []
                products.sort(key=lambda p: p.get('name', '').lower())
            except Exception as exc:  # pragma: no cover - salvaguarda de rede
                error = exc

            def apply_result():
                self._product_cache_loading = False
                if error is not None:
                    # Mantém dados anteriores, mas informa o usuário apenas uma vez por ciclo
                    if self.all_products_cache is None:
                        self.all_products_cache = []
                    try:
                        messagebox.showerror("Erro de Rede", f"Falha ao conectar com o servidor: {error}")
                    except Exception:
                        pass
                    self._last_product_query = None
                    self.search_product_by_name()
                    return

                self.all_products_cache = products
                self._last_product_query = None
                self.search_product_by_name()

            self.root.after(0, apply_result)

        self._product_cache_loading = True
        threading.Thread(target=worker, daemon=True).start()

    def populate_product_listbox(self, products_to_display):
        if not hasattr(self, "product_listbox") or not self.product_listbox.winfo_exists():
            return

        items = []
        if products_to_display:
            for prod in products_to_display:
                name = prod.get('name')
                if not name:
                    # Ignora entradas inválidas sem nome para evitar KeyError
                    continue
                if prod.get('productType') == 'variable' or 'prices' in prod:
                    try:
                        min_price = min(prod.get('prices', {}).values())
                        display_text = f"{name} - a partir de R$ {min_price:.2f}"
                    except (ValueError, TypeError):
                        display_text = f"{name} - (Vários Preços)"
                else:
                    price = prod.get('price', 0.0)
                    display_text = f"{name} - R$ {price:.2f}"
                items.append(display_text)

        if items == self._current_product_list_items:
            return

        self._current_product_list_items = items
        self.product_listbox.delete(0, tk.END)
        if items:
            self.product_listbox.insert(tk.END, *items)

    def hide_search_panel(self):
        self.search_float_panel.place_forget()
        try:
            if self.shadow_frame is not None:
                self.shadow_frame.place_forget()
        except Exception:
            pass
        self.name_search_var.set("")
        self.product_listbox.delete(0, tk.END)
        self._current_product_list_items = []
        self._last_product_query = None
        # Redireciona o foco para evitar que <Return> dispare em widget oculto
        try:
            self.ean_entry.focus_set()
        except Exception:
            try:
                self.root.focus_set()
            except Exception:
                pass

    def on_search_key_press(self, *args):
        """Função intermediária que agenda a busca para evitar sobrecarga."""
        # Cancela a busca anterior se o usuário ainda estiver digitando
        if self.debounce_job:
            self.root.after_cancel(self.debounce_job)

        # Agenda a nova busca para ocorrer após 300ms
        self.debounce_job = self.root.after(100, self.search_product_by_name)

    def search_product_by_name(self):
        """Filtra a lista de produtos do cache local e atualiza a listbox."""
        if self.all_products_cache is None:
            return # Não faz nada se o cache não estiver carregado

        query = self.name_search_var.get().strip().lower()

        if query == self._last_product_query and not self._product_cache_loading:
            return
        self._last_product_query = query

        if not query:
            # Se a busca estiver vazia, mostra apenas produtos válidos (com nome)
            filtered_products = [p for p in self.all_products_cache if p.get("name")]
        else:
            # Filtra a lista local em vez de chamar a API, evitando KeyError
            filtered_products = [
                prod for prod in self.all_products_cache
                if query in str(prod.get("name", "")).lower()
            ]

        self.populate_product_listbox(filtered_products)


    def select_product_from_list(self, event=None):
        # Evita seleção quando o painel de busca não está visível
        if not self.search_float_panel.winfo_ismapped():
            return
        selected_index = self.product_listbox.curselection()
        if not selected_index:
            return

        # Como a lista agora é filtrada, precisamos buscar no cache original
        selected_product_display_text = self.product_listbox.get(selected_index[0])
        # --- CORREÇÃO: lidar com nomes contendo " - " ---
        # Usa rsplit para remover apenas o último separador " - " (antes do preço),
        # preservando eventuais " - " que façam parte do nome do produto.
        selected_product_name = selected_product_display_text.rsplit(" - ", 1)[0]

        selected_product = next((p for p in self.all_products_cache if p.get("name") == selected_product_name), None)

        if selected_product:
            self.add_to_cart(selected_product)
            self.hide_search_panel()

    def select_first_product(self):
        # Somente permite seleção rápida se o painel estiver visível
        if not self.search_float_panel.winfo_ismapped():
            return
        if self.product_listbox.size() > 0:
            # Seleciona o primeiro item visível na Listbox
            try:
                self.product_listbox.selection_clear(0, tk.END)
            except Exception:
                pass
            self.product_listbox.selection_set(0)
            self.product_listbox.activate(0)
            self.select_product_from_list() # Reutiliza a lógica de seleção

    def remove_selected_item(self):
        selected_item = self.cart_tree.selection()
        if not selected_item:
            return
        item_id = self.cart_tree.item(selected_item, "values")[0]
        self.cart = [item for item in self.cart if item["id"] != item_id]
        self.update_cart_display()
        self.update_total()

    def change_quantity(self):
        selected_item = self.cart_tree.selection()
        if not selected_item:
            return
        item_values = self.cart_tree.item(selected_item, "values")
        item_id = item_values[0]
        for item in self.cart:
            if item["id"] == item_id:
                new_qty = simpledialog.askinteger("Alterar Quantidade", "Nova quantidade:", minvalue=1, initialvalue=item["quantity"])
                if new_qty:
                    item["quantity"] = new_qty
                    item["subtotal"] = item["price"] * new_qty
                    self.update_cart_display()
                    self.update_total()
                break

    def show_tree_menu(self, event):
        iid = self.cart_tree.identify_row(event.y)
        if iid:
            self.cart_tree.selection_set(iid)
            self.tree_menu.post(event.x_root, event.y_root)

    def _as_float(self, value, default=0.0):
        try:
            if isinstance(value, str):
                value = value.replace(",", ".").strip()
            return float(value)
        except Exception:
            return float(default)

    def save_pre_sale(self):
        if not self.cart:
            CustomMessageBox.show(self.root, "Erro", "O carrinho está vazio!", type="error")
            return

        subtotal = sum(self._as_float(item.get("subtotal"), 0.0) for item in self.cart)
        total_final = subtotal - self.current_discount + self.current_surcharge

        customer_name = self.current_customer_name
        customer_id = self.current_customer_id
        vendor_name = self.vendor_var.get()
        vendor_id = self.vendor_mapping.get(vendor_name, "")

        pre_sale_data = {
            "date": datetime.now(timezone.utc).isoformat(),
            "subtotal": subtotal,
            "discount": self.current_discount,
            "surcharge": self.current_surcharge,
            "total": total_final,
            "userId": self.user["userId"],
            "items": self.cart,
            "vendor": vendor_name,
            "vendorId": vendor_id,
            "observation": "",
        }
        if customer_id:
            pre_sale_data["customerId"] = customer_id
            pre_sale_data["customerName"] = customer_name

        try:
            saved_pre_sale = self.api_client.save_pre_sale(pre_sale_data)
        except Exception as e:
            saved_pre_sale = {"error": str(e)}

        if not saved_pre_sale or saved_pre_sale.get("error"):
            err = (saved_pre_sale or {}).get("error") if isinstance(saved_pre_sale, dict) else "Falha desconhecida"
            messagebox.showerror("Erro", f"Não foi possível salvar a pré-venda.\n\n{err}")
            return

        pre_sale_number = saved_pre_sale.get("preSaleNumber", "N/A")
        self.clear_cart()
        self.set_default_customer()
        CustomMessageBox.show(
            self.root,
            "Pré-venda salva",
            f"Pré-venda {pre_sale_number} salva com sucesso.",
            type="success",
        )

    def _pick_pre_sale_dialog(self, pre_sales):
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Carregar Pré-venda")
        dialog.geometry("760x480")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        selected_holder = {"pre_sale": None}
        mapped_pre_sales = []

        container = ctk.CTkFrame(dialog, fg_color=self.COLORS["white"])
        container.pack(fill="both", expand=True, padx=12, pady=12)

        ctk.CTkLabel(
            container,
            text="Selecione uma pré-venda aberta",
            font=("Montserrat", 14, "bold"),
            text_color=self.COLORS["text_dark"],
        ).pack(anchor="w", pady=(4, 8))

        list_container = tk.Frame(container, bg=self.COLORS["white"])
        list_container.pack(fill="both", expand=True)

        scrollbar = tk.Scrollbar(list_container)
        scrollbar.pack(side="right", fill="y")

        listbox = tk.Listbox(
            list_container,
            yscrollcommand=scrollbar.set,
            font=("Consolas", 11),
            activestyle="none",
        )
        listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=listbox.yview)

        for pre_sale in pre_sales:
            number = str(pre_sale.get("preSaleNumber") or "PRE-SEM-NUMERO")
            customer = str(pre_sale.get("customerName") or "Consumidor Padrão")
            total = self._as_float(pre_sale.get("total"), 0.0)
            created_at = pre_sale.get("createdAt") or pre_sale.get("date")
            created_label = self._convert_to_local_time(created_at)
            row = f"{number:<24} | {customer:<26} | R$ {total:>8.2f} | {created_label}"
            listbox.insert(tk.END, row.replace(".", ","))
            mapped_pre_sales.append(pre_sale)

        if mapped_pre_sales:
            try:
                listbox.selection_set(0)
                listbox.activate(0)
            except Exception:
                pass

        buttons = ctk.CTkFrame(container, fg_color=self.COLORS["white"])
        buttons.pack(fill="x", pady=(10, 0))

        def cancel():
            try:
                dialog.destroy()
            except Exception:
                pass

        def confirm():
            selection = listbox.curselection()
            if not selection:
                return
            idx = int(selection[0])
            if 0 <= idx < len(mapped_pre_sales):
                selected_holder["pre_sale"] = mapped_pre_sales[idx]
            cancel()

        ctk.CTkButton(
            buttons,
            text="Cancelar",
            command=cancel,
            fg_color=self.COLORS["gray"],
            hover_color="#4B5563",
            text_color=self.COLORS["text_light"],
            width=120,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            buttons,
            text="Carregar",
            command=confirm,
            fg_color=self.COLORS["primary"],
            hover_color=self.COLORS["primary_dark"],
            text_color=self.COLORS["text_light"],
            width=120,
        ).pack(side="right")

        listbox.bind("<Double-Button-1>", lambda _e: confirm())
        listbox.bind("<Return>", lambda _e: confirm())
        dialog.bind("<Escape>", lambda _e: cancel())

        self.root.wait_window(dialog)
        return selected_holder["pre_sale"]

    def _apply_pre_sale_to_cart(self, pre_sale):
        items = pre_sale.get("items") or []
        if not isinstance(items, list) or not items:
            messagebox.showerror("Erro", "A pré-venda selecionada não possui itens válidos.")
            return

        normalized_items = []
        for idx, raw_item in enumerate(items, start=1):
            if not isinstance(raw_item, dict):
                continue

            item = dict(raw_item)
            item_id = str(item.get("id") or item.get("productId") or f"item_{idx}")
            quantity = self._as_float(item.get("quantity"), 1.0)
            price = self._as_float(item.get("price"), 0.0)

            if quantity <= 0:
                quantity = 1.0

            item["id"] = item_id
            item["quantity"] = int(quantity) if float(quantity).is_integer() else quantity
            item["price"] = price
            item["subtotal"] = self._as_float(item.get("subtotal"), price * quantity)
            normalized_items.append(item)

        if not normalized_items:
            messagebox.showerror("Erro", "Não foi possível carregar os itens da pré-venda.")
            return

        self.cart = normalized_items
        self.current_discount = self._as_float(pre_sale.get("discount"), 0.0)
        self.current_surcharge = self._as_float(pre_sale.get("surcharge"), 0.0)

        customer_id = pre_sale.get("customerId")
        customer_name = pre_sale.get("customerName") or "Consumidor Padrão"
        if customer_id:
            self.current_customer_id = customer_id
            self.current_customer_name = customer_name
        else:
            self.current_customer_name = customer_name
            cached_customer = next(
                (c for c in (self.all_customers_cache or []) if c.get("name") == customer_name),
                None,
            )
            self.current_customer_id = cached_customer.get("id") if cached_customer else None

        try:
            self.selected_customer_label.configure(text=self.current_customer_name)
        except Exception:
            self.selected_customer_label.config(text=self.current_customer_name)

        vendor_name = pre_sale.get("vendor")
        if vendor_name and vendor_name in self.vendor_mapping:
            try:
                self.vendor_var.set(vendor_name)
            except Exception:
                pass

        self.loaded_pre_sale_id = pre_sale.get("id")
        self.loaded_pre_sale_number = pre_sale.get("preSaleNumber")
        self.update_cart_display()
        self.update_total()

        number_label = self.loaded_pre_sale_number or "N/A"
        CustomMessageBox.show(
            self.root,
            "Pré-venda carregada",
            f"Pré-venda {number_label} carregada no carrinho.",
            type="success",
        )

    def load_pre_sale(self):
        if self.cart:
            keep_going = messagebox.askyesno(
                "Carregar Pré-venda",
                "O carrinho atual será substituído. Deseja continuar?",
            )
            if not keep_going:
                return

        try:
            pre_sales = self.api_client.get_pre_sales(status="open", use_cache=False) or []
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível buscar pré-vendas.\n\n{e}")
            return

        if not pre_sales:
            CustomMessageBox.show(self.root, "Pré-vendas", "Nenhuma pré-venda em aberto encontrada.", type="info")
            return

        selected_pre_sale = self._pick_pre_sale_dialog(pre_sales)
        if not selected_pre_sale:
            return

        self._apply_pre_sale_to_cart(selected_pre_sale)

    def finish_sale(self):
        if not self.cart:
            CustomMessageBox.show(self.root, "Erro", "O carrinho está vazio!", type="error")
            return
        # Detecta offline upfront e habilita modo offline (pula checagem de caixa)
        try:
            if self._is_offline():
                self._set_offline_mode(True)
                cash_ok = True
            else:
                cash_ok = True
                if hasattr(self.api_client, 'get_open_cash'):
                    cash_ok = bool(self.api_client.get_open_cash())
        except Exception:
            cash_ok = True
            try:
                self._set_offline_mode(True)
            except Exception:
                pass
        if not cash_ok:
            messagebox.showerror("Erro", "Nenhum caixa está aberto! Abra o caixa antes de finalizar vendas.")
            return

        try:
            establishment_data = self.api_client.get_establishment_info()
        except Exception:
            establishment_data = None
            try:
                self._set_offline_mode(True)
            except Exception:
                pass
        if not establishment_data:
            establishment_data = {}

        subtotal = sum(item["subtotal"] for item in self.cart)
        total_final = subtotal - self.current_discount + self.current_surcharge

        # Busca lista de formas de pagamento habilitadas
        try:
            enabled_methods = self.get_enabled_payment_methods()
        except Exception:
            enabled_methods = ["DINHEIRO", "PIX", "DÉBITO", "CRÉDITO", "FIADO"]
        dialog = SplitPaymentDialog(self.root, total_final, self.api_client, available_methods=enabled_methods)
        dialog_result = dialog.result

        if not dialog_result:
            return

        payment_methods = dialog_result['payments']
        observation = dialog_result['observation']

        customer_name = self.current_customer_name
        customer_id = self.current_customer_id
        vendor_name = self.vendor_var.get()
        vendor_id = self.vendor_mapping.get(vendor_name, "")

        is_fiado = any(p['method'] == 'FIADO' for p in payment_methods)

        signature_image_path = None
        signature_url = None
        if is_fiado:
            if not customer_id:
                messagebox.showerror("Erro de Fiado", "Para vendas em 'Fiado', selecione um cliente cadastrado (não 'Consumidor Padrão').")
                return

            signature_dialog = SignatureDialog(self.root)
            self.root.wait_window(signature_dialog)
            signature_image_path = signature_dialog.signature_path

            if signature_image_path:
                print("Assinatura capturada localmente. Enviando para o armazenamento na nuvem...")
                try:
                    upload_response = self.api_client.upload_image(
                        file_path=signature_image_path,
                        folder_name='signatures'
                    )

                    if upload_response and upload_response.get('secure_url'):
                        signature_url = upload_response.get('secure_url')
                        print(f"Sucesso! Assinatura salva em: {signature_url}")
                    else:
                        messagebox.showwarning("Falha no Upload", "A assinatura foi capturada, mas não foi possível salvá-la online.")
                except Exception as e:
                    messagebox.showerror("Erro de Upload", f"Ocorreu um erro ao enviar a assinatura: {e}")

        # Prepara o objeto sale_data localmente. Ele contém TUDO que precisamos para o recibo, exceto o saleNumber final.
        sale_data = {
            "date": datetime.now(timezone.utc).isoformat(),
            "subtotal": subtotal,
            "discount": self.current_discount,
            "surcharge": self.current_surcharge,
            "total": total_final,
            "userId": self.user["userId"],
            "paymentMethods": payment_methods,
            "items": self.cart,
            "vendor": vendor_name,
            "vendorId": vendor_id,
            "observation": observation,
            "signatureUrl": signature_url
        }
        if customer_id:
            sale_data["customerId"] = customer_id
            sale_data["customerName"] = customer_name
        if getattr(self, "loaded_pre_sale_id", None):
            sale_data["sourcePreSaleId"] = self.loaded_pre_sale_id
            if getattr(self, "loaded_pre_sale_number", None):
                sale_data["sourcePreSaleNumber"] = self.loaded_pre_sale_number

        # 1. Tenta salvar a VENDA e captura a resposta (suporte offline)
        try:
            if getattr(self, "loaded_pre_sale_id", None):
                saved_sale_response = self.api_client.convert_pre_sale_to_sale(self.loaded_pre_sale_id, sale_data)
            else:
                saved_sale_response = self.api_client.save_sale(sale_data)
        except Exception:
            saved_sale_response = None

        # 2. Se falhar:
        #   - erro de domínio online => mostra erro
        #   - erro de rede/offline => enfileira localmente
        response_error = (
            saved_sale_response.get("error")
            if isinstance(saved_sale_response, dict)
            else None
        )
        if not saved_sale_response or response_error:
            is_offline_now = True
            try:
                is_offline_now = self._is_offline()
            except Exception:
                pass

            if response_error and not is_offline_now:
                messagebox.showerror("Erro", response_error)
                return

            self._enqueue_offline_sale(sale_data, signature_image_path)
            self._show_sale_finished_dialog(sale_data, establishment_data, signature_path=signature_image_path)
            return

        # 3. Pega o saleNumber REAL que o servidor retornou.
        real_sale_number = saved_sale_response.get("saleNumber")

        # 4. Se for fiado, cria a DÍVIDA usando o número de venda CORRETO.
        if is_fiado:
            fiado_payment = next(p for p in payment_methods if p['method'] == 'FIADO')
            debt_data = {
                "saleId": real_sale_number,
                "customerId": customer_id,
                "customerName": customer_name,
                "total": fiado_payment['amount'],
                "userId": self.user["userId"],
                "date": sale_data.get("date") # Usando a data do objeto local
            }
            if not self.api_client.save_debt(debt_data):
                messagebox.showerror("Erro Crítico",
                                     "A VENDA FOI SALVA, mas falhou ao registrar a dívida. Verifique o extrato do cliente manualmente.")
                # Mesmo com erro na dívida, a venda ocorreu, então imprimimos o recibo e limpamos.
                # --- AJUSTE FINAL ---
                # Adiciona o saleNumber definitivo ao nosso objeto local antes de imprimir
                sale_data['saleNumber'] = real_sale_number
                self._show_sale_finished_dialog(sale_data, establishment_data, signature_path=signature_image_path)
                # Libera comanda (melhor esforço) mesmo em modo offline
                try:
                    if getattr(self, 'loaded_comanda_table_id', None):
                        try:
                            self.api_client.delete_table(self.loaded_comanda_table_id)
                        except Exception:
                            try:
                                self.api_client.update_table(self.loaded_comanda_table_id, {"status": "livre", "currentOrder": []})
                            except Exception:
                                pass
                finally:
                    self.loaded_comanda_table_id = None
                    self._invalidate_tables_lookup_cache()
                # self.clear_cart()
                # self.set_default_customer()
                return

        # 5. Se tudo deu certo, mostra a mensagem de sucesso e imprime.
        # CustomMessageBox.show(self.root, "Venda Finalizada", "Venda realizada com sucesso!", type="success")

        # --- AJUSTE FINAL APLICADO AQUI ---
        # Adicionamos o saleNumber definitivo da resposta do servidor ao nosso objeto 'sale_data' local
        sale_data['saleNumber'] = real_sale_number

        # Passamos o objeto 'sale_data' (que agora está 100% completo) para a impressão
        self._show_sale_finished_dialog(sale_data, establishment_data, signature_path=signature_image_path)

        # Libera comanda vinculada (se houver)
        try:
            if getattr(self, 'loaded_comanda_table_id', None):
                try:
                    self.api_client.delete_table(self.loaded_comanda_table_id)
                except Exception:
                    try:
                        self.api_client.update_table(self.loaded_comanda_table_id, {"status": "livre", "currentOrder": []})
                    except Exception:
                        pass
        finally:
            self.loaded_comanda_table_id = None
            self._invalidate_tables_lookup_cache()

        # self.clear_cart()
        # self.set_default_customer()

    def clear_cart(self):
        self.cart = []
        self.current_discount = 0.0
        self.current_surcharge = 0.0
        self.loaded_pre_sale_id = None
        self.loaded_pre_sale_number = None
        self.update_cart_display()
        self.update_total()

    def show_new_product(self):
        ProductRegistrationWindow(self.root, self.api_client, refresh_callback=self.load_products)

    def close_system(self):
        # Sinaliza para encerrar listeners/threads em background
        try:
            if hasattr(self, 'firestore_stop_event') and self.firestore_stop_event:
                self.firestore_stop_event.set()
        except Exception:
            pass

        # Sai do mainloop e destrói todas as janelas para não ficar em segundo plano
        try:
            if hasattr(self, 'login_window') and self.login_window:
                try:
                    self.login_window.quit()
                except Exception:
                    pass
        except Exception:
            pass

        try:
            self.root.destroy()
        except Exception:
            pass
        try:
            if hasattr(self, 'login_window') and self.login_window:
                self.login_window.destroy()
        except Exception:
            pass


    def update_total(self):
        subtotal = sum(item["subtotal"] for item in self.cart)
        items_count = sum(item["quantity"] for item in self.cart)

        total = subtotal - self.current_discount + self.current_surcharge

        # Usa configure para compatibilidade com CTk e Tk
        self.subtotal_label.configure(text=f"R$ {subtotal:.2f}".replace(".", ","))
        self.discount_label.configure(text=f"R$ {self.current_discount:.2f}".replace(".", ","))
        self.surcharge_label.configure(text=f"R$ {self.current_surcharge:.2f}".replace(".", ","))
        self.total_label.configure(text=f"R$ {total:.2f}".replace(".", ","))
        self.items_count_label.configure(text=str(items_count))

    def remove_selected_item(self):
        selected_item = self.cart_tree.selection()
        if not selected_item:
            return
        item_id = self.cart_tree.item(selected_item, "values")[0]
        self.cart = [item for item in self.cart if item["id"] != item_id]
        self.update_cart_display()
        self.update_total()

    def _convert_to_local_time(self, date_value):
        """
        Converte um valor de data (timestamp ou string) para uma string
        formatada no fuso horário local.
        """
        if date_value is None:
            return "Data não informada"

        dt_object = None
        # Se for um número (timestamp)
        if isinstance(date_value, (int, float)):
            dt_object = datetime.fromtimestamp(date_value, tz=timezone.utc)
        # Se for uma string
        elif isinstance(date_value, str):
            try:
                # Tenta interpretar o formato ISO 8601 (com 'Z' ou +00:00)
                if date_value.endswith('Z'):
                    date_value = date_value[:-1] + '+00:00'
                dt_object = datetime.fromisoformat(date_value)
            except ValueError:
                # Tenta interpretar o formato do erro anterior
                try:
                    dt_object = datetime.strptime(date_value, "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=timezone.utc)
                except ValueError:
                    print(f"Formato de data desconhecido: {date_value}")
                    return date_value # Retorna a string original se não conseguir converter

        if dt_object:
            # Converte para o fuso horário local do sistema
            local_dt = dt_object.astimezone(None)
            return local_dt.strftime("%d/%m/%Y %H:%M:%S")

        return "Data inválida"

    def print_receipt(self, sale_data, establishment_data, signature_path=None):
        # Configuração de layout
        LINE = "_" * 41
        WIDTH = 41

        def fmt_money(v):
            try:
                return f"{float(v):.2f}".replace('.', ',')
            except Exception:
                return "0,00"

        # Dados comuns
        trade = (establishment_data.get('tradeName') or '').strip() or 'Estabelecimento'
        cnpj = establishment_data.get('cnpj', '')
        addr = establishment_data.get('address', '')
        phone = establishment_data.get('phone', '')
        local_sale_time = self._convert_to_local_time(sale_data.get('date'))
        sale_number_to_print = sale_data.get('saleNumber', 'N/A')
        seller = sale_data.get('vendor', 'Não informado')
        customer = sale_data.get('customerName', 'Não informado')
        doc_id = sale_data.get('id') or sale_data.get('_id') or ''
        status = (sale_data.get('status') or '').upper()
        observation = (sale_data.get('observation') or '').strip()
        # Itens como lista de dicts
        items_list = sale_data.get("items", [])
        if isinstance(items_list, str):
            try:
                import json as _json
                items_list = _json.loads(items_list)
            except Exception:
                items_list = []

        event_mode = bool(establishment_data.get('eventMode'))

        pre_account = bool(sale_data.get('preAccount')) or str(sale_data.get('saleNumber','')).startswith('PRE-')

        receipt_lines = []
        receipt_lines.append("")

        if event_mode:
            # Layout de FICHA (modo evento) ou PRÉ-CONTA
            receipt_lines.append(("PRÉ-CONTA" if pre_account else "FICHA DE PEDIDO").center(WIDTH))
            receipt_lines.append(trade.center(WIDTH))
            receipt_lines.append(LINE)
            receipt_lines.append(f"Pedido Nº: {sale_number_to_print}")
            receipt_lines.append(f"Data: {local_sale_time}")
            if customer and customer != 'Consumidor Padrão':
                receipt_lines.append(f"Cliente: {customer}")
            if status == 'CANCELLED':
                receipt_lines.append("Status: CANCELADA")
            receipt_lines.append(LINE)
            receipt_lines.append("Itens:")
            total_qty = 0
            for item in items_list:
                name = str(item.get('name', ''))[:30]
                qty = item.get('quantity', 0)
                total_qty += float(qty) if isinstance(qty, (int, float)) else 0
                receipt_lines.append(f" - {int(qty) if isinstance(qty, (int,float)) else qty}x {name}")
            receipt_lines.append(LINE)
            if observation:
                receipt_lines.append("Obs:")
                # Quebra observação para largura do papel
                import textwrap as _tw
                for ln in _tw.wrap(observation, WIDTH):
                    receipt_lines.append(ln)
                receipt_lines.append(LINE)
            # Mostra apenas o total ao final (sem detalhes de pagamento)
            total_v = fmt_money(sale_data.get('total', 0.0))
            receipt_lines.append(f"TOTAL: R${total_v}")
            receipt_lines.append("")
            receipt_lines.append("Apresente esta ficha na retirada.")
            receipt_lines.append("")
        else:
            # Layout completo (comprovante) ou PRÉ-CONTA
            receipt_lines.append(("PRÉ-CONTA" if pre_account else "COMPROVANTE DE VENDA").center(WIDTH))
            receipt_lines.append(LINE)
            receipt_lines.append(trade.center(WIDTH))
            if cnpj:
                receipt_lines.append(f"CNPJ: {cnpj}")
            if addr:
                receipt_lines.append(f"Endereço: {addr}")
            if phone:
                receipt_lines.append(f"Telefone: {phone}")
            receipt_lines.append(LINE)
            receipt_lines.append(f"Venda Nº: {sale_number_to_print}")
            receipt_lines.append(f"Data: {local_sale_time}")
            receipt_lines.append(f"Cliente: {customer}")
            receipt_lines.append(f"Vendedor: {seller}")
            if doc_id:
                receipt_lines.append(f"Documento: {doc_id}")
            if status == 'CANCELLED':
                receipt_lines.append("Status: CANCELADA")
            receipt_lines.append(LINE)
            receipt_lines.append(" Nº  Descrição              Qtd   Unit     Subtotal")
            total_qty = 0
            for idx, item in enumerate(items_list, start=1):
                name = str(item.get('name', ''))[:22]
                qty = item.get('quantity', 0)
                unit = fmt_money(item.get('price', 0))
                st = fmt_money(item.get('subtotal', 0))
                total_qty += float(qty) if isinstance(qty, (int, float)) else 0
                receipt_lines.append(f"{idx:>2}. {name:<22} {qty:>3}  R${unit:>7}  R${st:>8}")
            item_count = len(items_list)
            receipt_lines.append(LINE)
            receipt_lines.append(f"Itens: {item_count}   Qtd total: {int(total_qty)}")
            subtotal_v = fmt_money(sale_data.get('subtotal', sale_data.get('total', 0)))
            discount_v = sale_data.get('discount', 0.0) or 0.0
            surcharge_v = sale_data.get('surcharge', 0.0) or 0.0
            total_v = fmt_money(sale_data.get('total', 0.0))
            receipt_lines.append(f"Subtotal: R${subtotal_v:>8}")
            if float(discount_v) > 0:
                receipt_lines.append(f"Desconto: -R${fmt_money(discount_v):>8}")
            if float(surcharge_v) > 0:
                receipt_lines.append(f"Acréscimo: +R${fmt_money(surcharge_v):>8}")
            receipt_lines.append(f"TOTAL:    R${total_v:>8}")
            receipt_lines.append(LINE)
            receipt_lines.append("Pagamentos:")
            total_pago = 0.0
            for payment in sale_data.get("paymentMethods", []) or []:
                amount = float(payment.get('amount', 0.0) or 0.0)
                total_pago += amount
                receipt_lines.append(f" - {payment.get('method',''):<18} R${fmt_money(amount):>8}")
            if total_pago > 0:
                receipt_lines.append(f"Total Pago: R${fmt_money(total_pago):>8}")
                troco = max(0.0, total_pago - float(sale_data.get('total', 0.0) or 0.0))
                if troco > 0:
                    receipt_lines.append(f"Troco:     R${fmt_money(troco):>8}")
            receipt_lines.append("")
            receipt_lines.append("Documento sem valor fiscal.")
            receipt_lines.append("Obrigado pela preferência!")
            receipt_lines.append("")

        # Lógica de impressão por SO
        if IS_WINDOWS and win32print and win32ui:
            try:
                printer_name = win32print.GetDefaultPrinter()
                hprinter = win32ui.CreateDC()
                hprinter.CreatePrinterDC(printer_name)
                hprinter.StartDoc("Recibo de Venda PDV")
                hprinter.StartPage()

                # Usa fonte monoespaçada para melhor alinhamento
                font = win32ui.CreateFont({ "name": "Consolas", "height": 28, "weight": 800 })
                hprinter.SelectObject(font)

                y = 0
                # Logo no topo (se existir)
                try:
                    logo_ref = establishment_data.get('logo') or ''
                    if logo_ref:
                        logo_img = _load_image_from_url_or_path(logo_ref)
                        if logo_img:
                            max_width = WIN_LOGO_MAX_WIDTH
                            if logo_img.width > max_width:
                                w_percent = (max_width / float(logo_img.size[0]))
                                h_size = int((float(logo_img.size[1]) * float(w_percent)))
                                logo_img = logo_img.resize((max_width, h_size), Image.Resampling.LANCZOS)
                            logo_img = _flatten_transparency(logo_img)
                            dib_logo = ImageWin.Dib(logo_img)
                            # Centraliza no espaço imprimível
                            try:
                                HORZRES = 8
                                printable_w = hprinter.GetDeviceCaps(HORZRES)
                            except Exception:
                                printable_w = max_width + 40
                            x0 = max(0, int((printable_w - logo_img.width) / 2))
                            dib_logo.draw(hprinter.GetHandleOutput(), (x0, y, x0 + logo_img.width, y + logo_img.height))
                            y += logo_img.height + 10
                except Exception as _e:
                    pass

                line_spacing = 45

                for linha in receipt_lines:
                    hprinter.TextOut(20, y, linha)
                    y += line_spacing

                # Imprime a assinatura se houver
                if signature_path and os.path.exists(signature_path):
                    y += line_spacing // 2
                    hprinter.TextOut(20, y, "_________________________________________")
                    y += line_spacing
                    hprinter.TextOut(20, y, "Assinatura do Cliente:")
                    y += line_spacing

                    bmp = _prepare_signature_for_print(Image.open(signature_path))
                    dib = ImageWin.Dib(bmp)
                    try:
                        HORZRES = 8
                        printable_w = hprinter.GetDeviceCaps(HORZRES)
                    except Exception:
                        printable_w = bmp.width + 40
                    x0 = max(20, int((printable_w - bmp.width) / 2))
                    dib.draw(hprinter.GetHandleOutput(), (x0, y, x0 + bmp.width, y + bmp.height))

                hprinter.EndPage()
                hprinter.EndDoc()
                hprinter.DeleteDC()
            except Exception as e:
                CustomMessageBox.show(self.root, "Erro de Impressão", f"Falha ao imprimir recibo: {e}", type="error")
            return

        if IS_MAC:
            # Imprime recibo e assinatura em UM ÚNICO job ESC/POS
            printer = _mac_get_default_printer()
            receipt_content = "\n".join(receipt_lines)
            payload = _escpos_build_receipt(
                receipt_content,
                signature_path=signature_path if signature_path and os.path.exists(signature_path) else None,
                logo_ref=(establishment_data.get('logo') or None)
            )
            if payload:
                ok = _mac_print_escpos_bytes(payload, printer=printer)
                if ok:
                    return
            CustomMessageBox.show(self.root, "Impressão", "Falha ao imprimir no macOS.", type="error")
            return

        # Outros SOs: tenta ESC/POS via lpr raw em um único job
        receipt_content = "\n".join(receipt_lines)
        payload = _escpos_build_receipt(
            receipt_content,
            signature_path=signature_path if signature_path and os.path.exists(signature_path) else None,
            logo_ref=(establishment_data.get('logo') or None)
        )
        if payload:
            ok = _mac_print_escpos_bytes(payload, printer=os.environ.get("PRINTER"))
            if ok:
                return
        CustomMessageBox.show(self.root, "Impressão", "Impressão não disponível neste SO.", type="info")

    def _show_sale_finished_dialog(self, sale_data, establishment_data, signature_path=None):
        """Exibe um modal de 'Venda Finalizada' com dois botões: OK (Enter) e Imprimir (F9)."""
        dlg = ctk.CTkToplevel(self.root)
        dlg.title("Venda Finalizada")
        dlg.configure(bg="#FFFFFF")
        # Apresenta centralizado sem 'pulo'
        dlg.withdraw()
        try:
            w, h = 420, 260
            rw, rh = max(1, self.root.winfo_width()), max(1, self.root.winfo_height())
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            x = int(rx + (rw - w) / 2)
            y = int(ry + (rh - h) / 2)
            dlg.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            dlg.geometry("420x200")
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        # Conteúdo estilizado
        content = tk.Frame(dlg, bg="#FFFFFF"); content.pack(fill="both", expand=True, padx=18, pady=(18, 8))
        icon_lbl = tk.Label(content, text="✔", font=("Montserrat", 28, "bold"), bg="#FFFFFF", fg="#10B981")
        icon_lbl.pack()
        tk.Label(content, text="Venda finalizada com sucesso!", font=("Montserrat", 14, "bold"), bg="#FFFFFF", fg="#111827").pack(pady=(6, 2))
        tk.Label(content, text="Deseja imprimir o recibo agora?", font=("Montserrat", 11), bg="#FFFFFF", fg="#4B5563", wraplength=360, justify="center").pack()

        # Botões centralizados
        btns = tk.Frame(dlg, bg="#FFFFFF"); btns.pack(pady=18)

        def finalize_and_close():
            try:
                dlg.destroy()
            except Exception:
                pass
            # Limpa carrinho e reseta cliente após ação do usuário
            self.clear_cart()
            self.set_default_customer()

        def do_print_and_close():
            # Imprime sem mostrar caixa de sucesso
            try:
                self.print_receipt(sale_data, establishment_data, signature_path=signature_path)
            except Exception:
                pass
            finalize_and_close()

        ok_btn = tk.Button(
            btns,
            text="OK (Enter)",
            width=16,
            command=finalize_and_close,
            bg="#10B981",
            fg="white",
            relief="flat",
            activebackground="#059669",
            padx=16,
            pady=8,
        )
        ok_btn.pack(side="left", padx=8)
        print_btn = tk.Button(
            btns,
            text="Imprimir (F9)",
            width=16,
            command=do_print_and_close,
            bg="#2563EB",
            fg="white",
            relief="flat",
            activebackground="#1E40AF",
            padx=16,
            pady=8,
        )
        print_btn.pack(side="left", padx=8)

        # Atalhos
        dlg.bind("<Return>", lambda e: (finalize_and_close() or "break"))
        dlg.bind("<F9>", lambda e: (do_print_and_close() or "break"))
        # Exibe
        dlg.deiconify()
        try:
            ok_btn.focus_set()
        except Exception:
            pass
        # Aguarda modal
        self.root.wait_window(dlg)

    # --- Offline: local queue and sync ---
    def _is_offline(self) -> bool:
        try:
            # Quick connectivity probe against API host
            base = getattr(self.api_client, 'base_url', '') or ''
            if not base:
                return False
            # Avoid long waits
            requests.head(base, timeout=3)
            return False
        except Exception:
            return True
    def _offline_queue_path(self):
        try:
            base_dir = os.path.dirname(os.path.abspath(__file__))
        except Exception:
            base_dir = os.getcwd()
        return os.path.join(base_dir, "offline_sales.json")

    def _load_offline_queue(self):
        try:
            path = self._offline_queue_path()
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f) or []
        except Exception:
            pass
        return []

    def _save_offline_queue(self, queue):
        try:
            path = self._offline_queue_path()
            with open(path, "w", encoding="utf-8") as f:
                json.dump(queue, f, ensure_ascii=False)
            return True
        except Exception:
            return False

    def _set_offline_mode(self, enabled: bool):
        try:
            self.offline_mode = bool(enabled)
        except Exception:
            self.offline_mode = enabled
        try:
            self.update_offline_badge(bool(enabled))
        except Exception:
            pass

    def _enqueue_offline_sale(self, sale_data, signature_image_path=None):
        entry = {
            "tempId": str(uuid.uuid4()),
            "sale_data": sale_data,
            "signature_image_path": signature_image_path,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        q = self._load_offline_queue()
        q.append(entry)
        self._save_offline_queue(q)
        self._set_offline_mode(True)
        return entry["tempId"]

    def _sync_offline_sales(self):
        """Try to sync locally stored sales. Removes the ones that succeed."""
        q = self._load_offline_queue()
        if not q:
            return True
        changed = False
        remaining = []
        for entry in q:
            sd = entry.get("sale_data") or {}
            sig_path = entry.get("signature_image_path")
            try:
                # Upload signature if available and no URL set
                if sig_path and os.path.exists(sig_path) and not sd.get("signatureUrl"):
                    try:
                        up = self.api_client.upload_image(file_path=sig_path, folder_name='signatures')
                        if up and up.get('secure_url'):
                            sd["signatureUrl"] = up['secure_url']
                    except Exception:
                        pass
                # Save sale
                if sd.get("sourcePreSaleId"):
                    resp = self.api_client.convert_pre_sale_to_sale(sd.get("sourcePreSaleId"), sd)
                else:
                    resp = self.api_client.save_sale(sd)
                if not resp or resp.get("error"):
                    remaining.append(entry)
                    continue
                real_sale_number = resp.get("saleNumber")
                # Register debt if FIADO
                try:
                    is_fiado = any(p.get('method') == 'FIADO' for p in sd.get('paymentMethods', []) or [])
                except Exception:
                    is_fiado = False
                if is_fiado and real_sale_number:
                    try:
                        fiado_payment = next(p for p in sd.get('paymentMethods', []) if p.get('method') == 'FIADO')
                        debt_data = {
                            "saleId": real_sale_number,
                            "customerId": sd.get("customerId"),
                            "customerName": sd.get("customerName"),
                            "total": fiado_payment.get('amount', 0.0),
                            "userId": sd.get("userId"),
                            "date": sd.get("date")
                        }
                        self.api_client.save_debt(debt_data)
                    except Exception:
                        pass
                changed = True
            except Exception:
                remaining.append(entry)
        if changed:
            self._save_offline_queue(remaining)
        if not remaining:
            self._set_offline_mode(False)
            return True
        return False

    def _schedule_offline_sync(self):
        try:
            self._sync_offline_sales()
        except Exception:
            pass
        try:
            self.root.after(30000, self._schedule_offline_sync)
        except Exception:
            pass

    # --- INÍCIO: NOVOS MÉTODOS PARA SELEÇÃO DE CLIENTE ---
    def setup_floating_customer_search_panel(self):
        # Sombra desativada em todos os SOs
        self.customer_shadow_frame = None

        # Painel com design moderno (CTk)
        panel_w = 720 if IS_MAC else 600
        panel_h = 680 if IS_MAC else 500
        self.customer_search_float_panel = ctk.CTkFrame(self.root, fg_color=self.COLORS["white"], width=panel_w, height=panel_h)
        self.customer_search_float_panel.place_forget()

        # Cabeçalho do painel
        header_frame = ctk.CTkFrame(self.customer_search_float_panel, fg_color=self.COLORS["primary"], height=40)
        header_frame.pack(fill="x")

        ctk.CTkLabel(header_frame, text="Pesquisar Cliente", font=("Montserrat", 12, "bold"),
                     text_color=self.COLORS["text_dark"]).pack(side="left", padx=15, pady=8)

        # Botão de fechar moderno
        try:
            self.close_icon_customer = Image.open("assets/close.png") # Reusing close icon
            self.close_icon_customer = self.close_icon_customer.resize((12, 12), Image.Resampling.LANCZOS)
            self.close_img_customer = ImageTk.PhotoImage(self.close_icon_customer)
            close_btn = ctk.CTkButton(header_frame, image=self.close_img_customer, text="",
                                      fg_color=self.COLORS["primary"], hover_color=self.COLORS["primary_dark"],
                                      width=28, height=28, command=self.hide_customer_search_panel)
        except Exception:
            close_btn = ctk.CTkButton(header_frame, text="✕",
                                      fg_color=self.COLORS["primary"], hover_color=self.COLORS["primary_dark"],
                                      text_color=self.COLORS["text_light"], width=28, height=28,
                                      command=self.hide_customer_search_panel)
        close_btn.pack(side="right", padx=10)

        # Conteúdo do painel
        content_frame = ctk.CTkFrame(self.customer_search_float_panel, fg_color=self.COLORS["white"])
        content_frame.pack(fill="both", expand=True)

        # Campo de busca com ícone
        search_box_frame = ctk.CTkFrame(content_frame, fg_color=self.COLORS["bg_light"])
        search_box_frame.pack(fill="x", pady=(0, 10), ipady=5)

        try:
            ctk.CTkLabel(search_box_frame, image=self.search_small_img, text="", fg_color="transparent").pack(side="left", padx=(10, 5))
        except Exception:
            ctk.CTkLabel(search_box_frame, text="🔍").pack(side="left", padx=(10, 5))

        self.customer_search_var = tk.StringVar()
        entry_font_size = 16 if IS_MAC else 13
        entry_width = 520 if IS_MAC else 440
        entry_height = 44 if IS_MAC else 38
        self.customer_search_entry = ctk.CTkEntry(search_box_frame, textvariable=self.customer_search_var,
                                                  font=("Montserrat", entry_font_size), width=entry_width, height=entry_height)
        self.customer_search_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.customer_search_entry.bind("<Return>", lambda e: self.select_first_customer())
        self.customer_search_var.trace_add("write", self.on_customer_search_key_press) # Debounce for customer search

        # Lista de clientes com estilo moderno
        list_frame = ctk.CTkFrame(content_frame, fg_color=self.COLORS["white"])
        list_frame.pack(fill="both", expand=True)

        # Scrollbar personalizada
        customer_scrollbar = ttk.Scrollbar(list_frame)
        customer_scrollbar.pack(side="right", fill="y")

        list_font_size = 18 if IS_MAC else 11
        list_rows = 14 if IS_MAC else 10
        self.customer_listbox = tk.Listbox(
            list_frame,
            font=("Montserrat", list_font_size),
            bg=self.COLORS["white"],
            fg=self.COLORS["text_dark"],
            selectbackground=self.COLORS["primary"],
            selectforeground=self.COLORS["text_light"],
            activestyle="none",
            height=list_rows
        )
        self.customer_listbox.pack(side="left", fill="both", expand=True)
        self.customer_listbox.config(yscrollcommand=customer_scrollbar.set)
        customer_scrollbar.config(command=self.customer_listbox.yview)

        self.customer_listbox.bind("<Double-1>", self.select_customer_from_list)
        self.customer_listbox.bind("<Return>", self.select_customer_from_list)

        # Rodapé com dica de uso
        footer_frame = ctk.CTkFrame(content_frame, fg_color=self.COLORS["white"])
        footer_frame.pack(fill="x", pady=(10, 0))

        ctk.CTkLabel(footer_frame, text="Dica: Pressione Enter para selecionar o primeiro item",
                     font=("Montserrat", 9), text_color=self.COLORS["text_dark"]).pack(side="left")

        select_btn = ctk.CTkButton(footer_frame, text="Selecionar", command=self.select_customer_from_list,
                                   fg_color=self.COLORS["primary"], hover_color=self.COLORS["primary_dark"],
                                   text_color=self.COLORS["text_light"], height=32)
        select_btn.pack(side="right")

    def toggle_customer_search_panel(self):
        if self.customer_search_float_panel.winfo_ismapped():
            self.hide_customer_search_panel()
        else:
            if self.all_customers_cache is None:
                if hasattr(self, "customer_listbox") and self.customer_listbox.winfo_exists():
                    self.customer_listbox.delete(0, tk.END)
                    self.customer_listbox.insert(tk.END, "Carregando clientes...")
                self._current_customer_list_items = None
                self.refresh_customer_cache(force=True)
            else:
                if not self._customer_cache_loading:
                    self.refresh_customer_cache(force=False)
                else:
                    self.populate_customer_listbox(self.all_customers_cache)

            # Center the panel relative to the root window (use requested size before map)
            self.customer_search_float_panel.update_idletasks()
            panel_w = max(self.customer_search_float_panel.winfo_reqwidth(), 1)
            panel_h = max(self.customer_search_float_panel.winfo_reqheight(), 1)
            root_w = max(self.root.winfo_width(), 1)
            root_h = max(self.root.winfo_height(), 1)
            x = int((root_w - panel_w) / 2)
            y = int((root_h - panel_h) / 2)
            # Shadow slightly offset (não exibe no Windows)
            if self.customer_shadow_frame is not None:
                self.customer_shadow_frame.place(x=x+4, y=y+4, width=panel_w+4, height=panel_h+4)
                self.customer_shadow_frame.lift()
            self.customer_search_float_panel.place(x=x, y=y)
            self.customer_search_float_panel.lift()
            self.customer_search_entry.focus()


    def hide_customer_search_panel(self):
        self.customer_search_float_panel.place_forget()
        try:
            if self.customer_shadow_frame is not None:
                self.customer_shadow_frame.place_forget()
        except Exception:
            pass
        self.customer_search_var.set("")
        self.customer_listbox.delete(0, tk.END)
        self._current_customer_list_items = []
        self._last_customer_query = None

    def on_customer_search_key_press(self, *args):
        """Função intermediária que agenda a busca de clientes para evitar sobrecarga."""
        if self.debounce_customer_job:
            self.root.after_cancel(self.debounce_customer_job)
        self.debounce_customer_job = self.root.after(100, self.search_customer_by_name)

    def search_customer_by_name(self):
        """Filtra a lista de clientes do cache local e atualiza a listbox."""
        if self.all_customers_cache is None:
            return

        query = self.customer_search_var.get().strip().lower()

        if query == self._last_customer_query and not self._customer_cache_loading:
            return
        self._last_customer_query = query

        if not query:
            filtered_customers = self.all_customers_cache
        else:
            # Filter based on name or other relevant fields
            filtered_customers = [
                customer for customer in self.all_customers_cache
                if customer["name"] != "Consumidor Padrão" and query in customer["name"].lower()
            ]
            # Always include "Consumidor Padrão" if no other results match or if it's the only option
            if not filtered_customers and "consumidor padrão".startswith(query):
                filtered_customers = [c for c in self.all_customers_cache if c["name"] == "Consumidor Padrão"]
            elif query not in "consumidor padrão" and "Consumidor Padrão" in [c["name"] for c in self.all_customers_cache] and "Consumidor Padrão" not in [c["name"] for c in filtered_customers]:
                filtered_customers.insert(0, next(c for c in self.all_customers_cache if c["name"] == "Consumidor Padrão"))


        self.populate_customer_listbox(filtered_customers)


    def populate_customer_listbox(self, customers_to_display):
        """Limpa e preenche a listbox de clientes com uma lista fornecida."""
        if not hasattr(self, "customer_listbox") or not self.customer_listbox.winfo_exists():
            return

        items = []
        if customers_to_display:
            items = [cust['name'] for cust in customers_to_display]

        if items == self._current_customer_list_items:
            return

        self._current_customer_list_items = items
        self.customer_listbox.delete(0, tk.END)
        if items:
            self.customer_listbox.insert(tk.END, *items)

    def select_customer_from_list(self, event=None):
        selected_index = self.customer_listbox.curselection()
        if not selected_index:
            return

        selected_customer_name = self.customer_listbox.get(selected_index[0])

        selected_customer = next((c for c in self.all_customers_cache if c["name"] == selected_customer_name), None)

        if selected_customer:
            self.current_customer_name = selected_customer["name"]
            self.current_customer_id = selected_customer["id"]
            try:
                self.selected_customer_label.configure(text=self.current_customer_name)
            except Exception:
                self.selected_customer_label.config(text=self.current_customer_name)
            self.hide_customer_search_panel()

    def select_first_customer(self):
        if self.customer_listbox.size() > 0:
            self.customer_listbox.selection_set(0)
            self.select_customer_from_list()

    def set_default_customer(self):
        """Sets the selected customer back to 'Consumidor Padrão'."""
        self.current_customer_name = "Consumidor Padrão"
        self.current_customer_id = None
        try:
            self.selected_customer_label.configure(text=self.current_customer_name)
        except Exception:
            self.selected_customer_label.config(text=self.current_customer_name)
    # --- FIM: NOVOS MÉTODOS PARA SELEÇÃO DE CLIENTE ---

    def get_enabled_payment_methods(self):
        """Retorna a lista de formas de pagamento habilitadas (com cache)."""
        try:
            if isinstance(self.enabled_payment_methods_cache, list) and self.enabled_payment_methods_cache:
                return self.enabled_payment_methods_cache
            if self.api_client:
                settings = self.api_client.get_payment_settings() or {}
                methods = settings.get('methods') or []
                try:
                    self.mp_pix_enabled_cache = bool(settings.get('mp_pix_enabled', False))
                except Exception:
                    pass
                if methods:
                    self.enabled_payment_methods_cache = methods
                    return methods
        except Exception:
            pass
        return ["DINHEIRO", "PIX", "DÉBITO", "CRÉDITO", "FIADO"]

# --- Início do Aplicativo ---
if __name__ == "__main__":
    if not FIREBASE_API_KEY or not FIREBASE_PROJECT_ID:
        raise SystemExit("Configure FIREBASE_API_KEY e FIREBASE_PROJECT_ID antes de iniciar.")
    root = ctk.CTk()
    user = load_user_data()
    if user:
        # Mantém a root visível para garantir que a app tenha owner
        api_client = ApiClient(
            base_url=os.getenv("API_BASE_URL", "http://127.0.0.1:5000"),
            id_token=user.get("idToken"),
            refresh_token=user.get("refreshToken")
        )
        # Inicializa trial do usuário, se necessário (não bloqueante em caso de falha)
        try:
            api_client.init_trial()
        except Exception:
            pass
        # Verifica status do trial e decide o que mostrar
        try:
            status = api_client.get_trial_status() or {}
            if not bool(status.get('active', False)):
                try:
                    root.deiconify()
                except Exception:
                    pass
                try:
                    root.after(100, lambda: show_trial_expired_overlay(root))
                except Exception:
                    show_trial_expired_overlay(root)
            else:
                main_window = ctk.CTkToplevel(root)
                # opcional: minimizar root para não distrair
                try:
                    root.iconify()
                except Exception:
                    pass
                PDVMainWindow(main_window, user, root, api_client)
        except Exception:
            # Em caso de erro na verificação, abre o PDV para não bloquear o usuário
            main_window = ctk.CTkToplevel(root)
            try:
                root.iconify()
            except Exception:
                pass
            PDVMainWindow(main_window, user, root, api_client)
    else:
        FirebaseLoginPage(root)
    root.mainloop()
