import tkinter as tk
from tkinter import ttk, simpledialog
import json

class CustomerSelectionDialog(simpledialog.Dialog):
    def __init__(self, parent, firestore):
        self.firestore = firestore
        self.filtered_customers = []
        super().__init__(parent)

    def body(self, master):
        self.title("Selecionar Cliente para Fiado")
        master.configure(bg="#f7f7f7")

        # Configurar estilos para widgets ttk
        style = ttk.Style()
        style.configure('Custom.TLabel', background='#f7f7f7', font=('Helvetica', 12))
        style.configure('Custom.TEntry', padding=5)
        style.configure('Custom.TButton', padding=5)
        style.configure('Custom.TCombobox', padding=5)

        # Usar ttk.Label ao invés de tk.Label para aplicar os estilos
        ttk.Label(master, text="Pesquisar Cliente:", style='Custom.TLabel').pack(pady=(10, 2), padx=10, anchor='w')
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(master, textvariable=self.search_var, style='Custom.TEntry', width=35)
        self.search_entry.pack(padx=10, pady=(0, 10))
        self.search_entry.bind('<KeyRelease>', self._on_search)

        ttk.Label(master, text="Selecione o cliente:", style='Custom.TLabel').pack(pady=(0, 5), padx=10, anchor='w')
        self.customer_var = tk.StringVar()
        self.customer_combobox = ttk.Combobox(master, textvariable=self.customer_var, state="readonly", style='Custom.TCombobox', width=35)
        self.customer_combobox.pack(padx=10, pady=(0, 10))

        # Carregar clientes do Firestore
        customers = self.firestore.get_customers()
        self.customer_mapping = {c['name']: c['id'] for c in customers}
        self.all_names = sorted(self.customer_mapping.keys())
        self._update_combobox(self.all_names)

        return self.search_entry

    def _update_combobox(self, name_list):
        self.filtered_customers = name_list
        self.customer_combobox['values'] = name_list
        if name_list:
            self.customer_combobox.current(0)
        else:
            self.customer_combobox.set('')

    def _on_search(self, event):
        query = self.search_var.get().lower()
        filtered = [name for name in self.all_names if query in name.lower()]
        self._update_combobox(filtered)

    def apply(self):
        name = self.customer_var.get()
        self.result = {
            "customer_name": name,
            "customer_id": self.customer_mapping.get(name, "")
        }