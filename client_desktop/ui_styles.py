import tkinter as tk
from tkinter import ttk

class ModernUI:
    """
    Classe com constantes e métodos para estilo visual moderno.
    """
    # Cores
    PRIMARY = "#4361ee"
    SECONDARY = "#3f37c9"
    ACCENT = "#4895ef"
    LIGHT_BG = "#f8f9fa"
    DARK_TEXT = "#212529"
    SUCCESS = "#2ec4b6"
    WARNING = "#ff9f1c"
    ERROR = "#e63946"
    GRAY = "#adb5bd"

    # Fontes
    FONT_MAIN = ("Segoe UI", 10)
    FONT_TITLE = ("Segoe UI", 16, "bold")
    FONT_SUBTITLE = ("Segoe UI", 14, "bold")
    FONT_BOLD = ("Segoe UI", 10, "bold")

    @staticmethod
    def set_theme(root):
        """Configura o tema personalizado para widgets ttk"""
        style = ttk.Style(root)
        style.theme_use('clam')

        style.configure('TButton', font=ModernUI.FONT_BOLD, background=ModernUI.PRIMARY, foreground="white", padding=8, borderwidth=0)
        style.map('TButton', background=[('active', ModernUI.SECONDARY), ('disabled', ModernUI.GRAY)])
        style.configure('TEntry', font=ModernUI.FONT_MAIN, padding=8, fieldbackground=ModernUI.LIGHT_BG)
        style.configure('Treeview', font=ModernUI.FONT_MAIN, background=ModernUI.LIGHT_BG, foreground=ModernUI.DARK_TEXT, rowheight=30)
        style.configure('Treeview.Heading', font=ModernUI.FONT_BOLD, background=ModernUI.PRIMARY, foreground="white")
        style.map('Treeview', background=[('selected', ModernUI.ACCENT)])
        style.configure('Card.TFrame', background='white')

    @staticmethod
    def create_rounded_button(parent, text, command, bg_color=PRIMARY, fg_color="white", width=None, height=None):
        """Cria um botão com aparência arredondada"""
        btn = tk.Button(parent, text=text, command=command, font=ModernUI.FONT_BOLD, bg=bg_color, fg=fg_color, activebackground=ModernUI.SECONDARY, activeforeground="white", relief=tk.FLAT, borderwidth=0, padx=15, pady=8)
        if width: btn.config(width=width)
        if height: btn.config(height=height)
        return btn