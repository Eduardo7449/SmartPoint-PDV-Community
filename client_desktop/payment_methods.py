import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk

STANDARD_PAYMENT_METHODS = [
    "DINHEIRO",
    "PIX",
    "DEBITO",
    "CREDITO",
    "FIADO",
]


class PaymentMethodsPanel(ctk.CTkFrame):
    def __init__(self, master, api_client=None, pdv_main=None):
        super().__init__(master, fg_color="#FFFFFF")
        self.api_client = api_client
        self.pdv_main = pdv_main
        self.vars = {m: tk.BooleanVar(value=True) for m in STANDARD_PAYMENT_METHODS}
        self.mp_pix_var = tk.BooleanVar(value=False)
        self._build_ui()
        self._load()

    def _build_ui(self):
        ctk.CTkLabel(
            self, text="Formas de Pagamento",
            font=("Montserrat", 16, "bold"), text_color="#111827"
        ).pack(anchor="w", padx=16, pady=(16, 8))
        ctk.CTkLabel(
            self, text="Escolha as formas disponíveis no PDV.",
            font=("Montserrat", 10), text_color="#374151"
        ).pack(anchor="w", padx=16)

        container = ctk.CTkFrame(self, fg_color="#FFFFFF")
        container.pack(fill="x", padx=16, pady=12)

        grid = ctk.CTkFrame(container, fg_color="#FFFFFF")
        grid.pack(anchor="w")

        for i, m in enumerate(STANDARD_PAYMENT_METHODS):
            cb = ctk.CTkCheckBox(grid, text=m, variable=self.vars[m])
            cb.grid(row=i // 2, column=i % 2, sticky="w", padx=8, pady=6)

        mp_box = ctk.CTkFrame(self, fg_color="#FFFFFF")
        mp_box.pack(fill="x", padx=16, pady=(0, 6))
        ctk.CTkCheckBox(mp_box, text="Ativar PIX Mercado Pago", variable=self.mp_pix_var).pack(anchor="w")

        actions = ctk.CTkFrame(self, fg_color="#FFFFFF")
        actions.pack(fill="x", padx=16, pady=(8, 16))
        ctk.CTkButton(actions, text="Salvar", command=self._save).pack(side="left")
        ctk.CTkButton(actions, text="Marcar Todos", command=self._check_all).pack(side="left", padx=(8, 0))
        ctk.CTkButton(actions, text="Desmarcar Todos", command=self._uncheck_all).pack(side="left", padx=(8, 0))
    def _check_all(self):
        for v in self.vars.values():
            v.set(True)

    def _uncheck_all(self):
        for v in self.vars.values():
            v.set(False)

    def _load(self):
        try:
            if not self.api_client:
                return
            settings = self.api_client.get_payment_settings() or {}
            methods = settings.get('methods') or []
            mp_pix_enabled = bool(settings.get('mp_pix_enabled', False))
            if methods:
                current = set(m.upper() for m in methods)
                for m in self.vars:
                    self.vars[m].set(m in current)
            self.mp_pix_var.set(mp_pix_enabled)
        except Exception:
            pass

    def _save(self):
        try:
            methods = [m for m, v in self.vars.items() if v.get()]
            mp_pix_enabled = bool(self.mp_pix_var.get())
            if not self.api_client:
                messagebox.showerror("Erro", "API indisponível")
                return
            ok = self.api_client.save_payment_settings(methods, mp_pix_enabled)
            if ok:
                messagebox.showinfo("Sucesso", "Formas de pagamento atualizadas!")
                if self.pdv_main is not None:
                    try:
                        self.pdv_main.enabled_payment_methods_cache = methods
                        self.pdv_main.mp_pix_enabled_cache = mp_pix_enabled
                    except Exception:
                        pass
            else:
                messagebox.showerror("Erro", "Falha ao salvar configurações.")
        except Exception as e:
            messagebox.showerror("Erro", f"Falha: {e}")
