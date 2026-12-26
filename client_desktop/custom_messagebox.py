import tkinter as tk
import customtkinter as ctk

# Nova paleta de cores para as caixas de diálogo
NEW_COLORS = {
    "primary": "#1D4ED8",      # Azul profundo para botões de info
    "success": "#22C55E",      # Verde vibrante para sucesso
    "danger": "#DC2626",       # Vermelho escuro para erros
    "white": "#FFFFFF",        # Branco para fundo
    "text_dark": "#1F2937",    # Texto escuro para legibilidade
    "bg_light": "#F3F4F6"       # Fundo claro para elementos secundários
}


def _prepare_modal(win, parent=None, width=None, height=None):
    parent = parent or getattr(win, "master", None)
    try:
        win.transient(parent)
    except Exception:
        pass
    try:
        win.grab_set()
    except Exception:
        pass
    try:
        win.lift()
        win.focus_force()
    except Exception:
        pass

    def _unset_topmost():
        try:
            win.attributes("-topmost", False)
        except Exception:
            pass

    try:
        win.attributes("-topmost", True)
        win.after(150, _unset_topmost)
    except Exception:
        pass

    try:
        win.update_idletasks()
        w = width or win.winfo_width() or win.winfo_reqwidth() or 1
        h = height or win.winfo_height() or win.winfo_reqheight() or 1
        if parent and parent.winfo_exists():
            parent.update_idletasks()
            px, py = parent.winfo_rootx(), parent.winfo_rooty()
            pw, ph = parent.winfo_width(), parent.winfo_height()
            x = max(px, px + (pw - w) // 2)
            y = max(py, py + (ph - h) // 2)
        else:
            sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
            x = max(0, (sw - w) // 2)
            y = max(0, (sh - h) // 2)
        win.geometry(f"{int(w)}x{int(h)}+{int(x)}+{int(y)}")
    except Exception:
        pass

class CustomMessageBox(ctk.CTkToplevel):
    def __init__(self, parent, title, message, type="info", button_text="OK"):
        super().__init__(parent)
        self.parent = parent
        self.title(title)

        # Usa a paleta de cores definida localmente
        self.COLORS = NEW_COLORS

        # Define a cor do botão com base no tipo de mensagem
        if type == "error":
            button_color = self.COLORS["danger"]
        elif type == "success":
            button_color = self.COLORS["success"]
        else:  # info ou default
            button_color = self.COLORS["primary"]

        # Configuração da janela
        self.configure(fg_color=self.COLORS["white"])
        self.geometry("400x200")
        self.resizable(False, False)
        _prepare_modal(self, parent, width=400, height=200)

        # Conteúdo da mensagem
        ctk.CTkLabel(self, text=title, font=("Montserrat", 14, "bold"),
                     text_color=self.COLORS["text_dark"]).pack(pady=(20, 5))
        tk.Label(self, text=message, font=("Montserrat", 12),
                 bg=self.COLORS["white"], fg=self.COLORS["text_dark"], wraplength=350).pack(pady=10)

        # --- MUDANÇAS APLICADAS AQUI ---

        # 1. Botão de confirmação agora é atribuído a uma variável
        ok_button = ctk.CTkButton(self, text=button_text, font=("Montserrat", 12, "bold"),
                                  fg_color=button_color, text_color=self.COLORS["white"],
                                  hover_color="#0f172a", command=self.destroy, width=120, height=36)
        ok_button.pack(pady=20)

        # 2. Adiciona o bind da tecla Enter e o foco no botão
        self.bind("<Return>", lambda event: self.destroy()) # <-- MUDANÇA 2
        ok_button.focus_set() # <-- MUDANÇA 3

        # --------------------------------

        # Centraliza a janela
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_y() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")

    @staticmethod
    def show(parent, title, message, type="info", button_text="OK"):
        dialog = CustomMessageBox(parent, title, message, type, button_text)
        parent.wait_window(dialog)
