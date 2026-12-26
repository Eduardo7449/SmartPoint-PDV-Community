import os
import json
import requests
from tkinter import messagebox

# Caminho consistente para armazenar user_data.json no mesmo diretório deste módulo
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_USER_DATA_PATH = os.path.join(_BASE_DIR, "user_data.json")

FIREBASE_API_KEY = os.getenv("FIREBASE_API_KEY", "")

# --- Funções de gerenciamento de sessão do usuário ---

def load_user_data():
    """Carrega os dados do usuário do arquivo JSON (caminho estável)."""
    try:
        if os.path.exists(_USER_DATA_PATH):
            with open(_USER_DATA_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        print(f"Erro ao carregar dados do usuário: {e}")
    return None

def _private_file(path, flags):
    return os.open(path, flags, 0o600)


def save_user_data(user):
    """Salva os dados do usuário em um arquivo JSON (caminho estável)."""
    try:
        with open(_USER_DATA_PATH, "w", encoding="utf-8", opener=_private_file) as f:
            json.dump(user, f, ensure_ascii=False)
    except Exception as e:
        print(f"Erro ao salvar dados do usuário: {e}")

def remove_user_data():
    """Remove o arquivo de dados do usuário (logout)."""
    try:
        if os.path.exists(_USER_DATA_PATH):
            os.remove(_USER_DATA_PATH)
    except Exception as e:
        print(f"Erro ao remover dados do usuário: {e}")
