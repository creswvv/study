import csv
import os
import re
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog


class FoodOrderApp:
    CATEGORIES = [
        "Горячие блюда",
        "Салаты",
        "Супы",
        "Напитки",
        "Десерты",
    ]

    ADDONS = {
        "Дополнительный сыр": 450,
        "Соус": 250,
        "Овощи": 350,
        "Мясо": 850,
        "Хлеб": 150,
    }

    PORTION_SIZES = {
        "Стандартная (x1.0)": 1.0,
        "Большая (+30%)": 1.3,
    }

    DELIVERY_METHODS = [
        "Доставка курьером",
        "Самовывоз",
        "Заказ в заведении",
    ]

    PAYMENT_METHODS = [
        "Наличные",
        "Банковская карта",
        "Перевод",
        "Оплата при получении",
    ]

    ORDER_STATUSES = [
        "Новый",
        "Готовится",
        "Готов",
        "Передан курьеру",
        "Доставлен",
        "Отменён",
    ]

    DELIVERY_FEE = 1000
    MENU_FILE = "menu.csv"
    ORDERS_FILE = "orders.csv"

    DEFAULT_MENU = [
        {"name": "Бешбармак классический", "category": "Горячие блюда", "price": 4200, "prep_time": 35, "available": True, "has_size": True},
        {"name": "Плов праздничный с говядиной", "category": "Горячие блюда", "price": 3200, "prep_time": 25, "available": True, "has_size": True},
        {"name": "Стейк из куриного филе на гриле", "category": "Горячие блюда", "price": 3400, "prep_time": 25, "available": True, "has_size": True},
        {"name": "Паста Карбонара", "category": "Горячие блюда", "price": 2900, "prep_time": 20, "available": True, "has_size": False},
        {"name": "Манты с рубленным мясом (5 шт.)", "category": "Горячие блюда", "price": 2700, "prep_time": 30, "available": False, "has_size": False},
        {"name": "Салат Цезарь с курицей", "category": "Салаты", "price": 2400, "prep_time": 15, "available": True, "has_size": True},
        {"name": "Греческий салат с брынзой", "category": "Салаты", "price": 2100, "prep_time": 10, "available": True, "has_size": False},
        {"name": "Тёплый салат с говядиной", "category": "Салаты", "price": 2800, "prep_time": 18, "available": True, "has_size": False},
        {"name": "Борщ украинский со сметаной", "category": "Супы", "price": 1900, "prep_time": 15, "available": True, "has_size": True},
        {"name": "Солянка сборная мясная", "category": "Супы", "price": 2300, "prep_time": 15, "available": True, "has_size": True},
        {"name": "Крем-суп грибной с гренками", "category": "Супы", "price": 2000, "prep_time": 15, "available": True, "has_size": False},
        {"name": "Лагман гуйру", "category": "Супы", "price": 2600, "prep_time": 25, "available": False, "has_size": True},
        {"name": "Лимонад домашний Ягодный (0.5 л)", "category": "Напитки", "price": 1100, "prep_time": 5, "available": True, "has_size": False},
        {"name": "Морс клюквенный (0.5 л)", "category": "Напитки", "price": 950, "prep_time": 5, "available": True, "has_size": False},
        {"name": "Капучино", "category": "Напитки", "price": 1200, "prep_time": 7, "available": True, "has_size": True},
        {"name": "Чизкейк Нью-Йорк", "category": "Десерты", "price": 1850, "prep_time": 5, "available": True, "has_size": False},
        {"name": "Медовик домашний", "category": "Десерты", "price": 1650, "prep_time": 5, "available": True, "has_size": False},
        {"name": "Тирамису классический", "category": "Десерты", "price": 2100, "prep_time": 5, "available": True, "has_size": False},
    ]

    def __init__(self, root: tk.Tk):
        self.root = root
        # Задание 1: Главное окно
        self.root.title("Система заказа еды")
        self.root.geometry("1340x800")
        self.root.minsize(1020, 680)

        self.menu_items = []
        self.cart = []      # список позиций корзины
        self.orders = []    # список оформленных заказов

        self._setup_styles()
        self._build_ui()

        # Задание 19: Загрузка данных из CSV при запуске
        self.load_data()
        self.refresh_menu_table()
        self.refresh_cart_table()
        self.refresh_orders_table()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _setup_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=25, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        style.configure("TLabelframe.Label", font=("Segoe UI", 9, "bold"))

    def _build_ui(self):
        # Верхняя панель вкладок: 1) Оформление заказа (Меню + Корзина + Клиент), 2) Журнал заказов
        self.main_notebook = ttk.Notebook(self.root)
        self.main_notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        tab_main = ttk.Frame(self.main_notebook, padding=4)
        self.main_notebook.add(tab_main, text="🍽️ Меню, корзина и оформление заказа")

        tab_orders = ttk.Frame(self.main_notebook, padding=6)
        self.main_notebook.add(tab_orders, text="📋 Оформленные заказы")

        # Делим главную вкладку на 3 вертикальные области (Задание 1)
        paned = ttk.PanedWindow(tab_main, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        # =====================================================================
        # БЛОК 1 (СЛЕВА): МЕНЮ И ПАРАМЕТРЫ БЛЮДА (Задания 3, 4, 5, 6, 7)
        # =====================================================================
        menu_col = ttk.LabelFrame(paned, text="1. Меню ресторана и выбор блюда", padding=8)
        paned.add(menu_col, weight=3)

        # Поиск и фильтрация (Задание 5)
        filter_box = ttk.Frame(menu_col)
        filter_box.pack(fill=tk.X, pady=(0, 6))

        row_f1 = ttk.Frame(filter_box)
        row_f1.pack(fill=tk.X, pady=2)
        ttk.Label(row_f1, text="Поиск:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_search = tk.StringVar()
        self.var_search.trace_add("write", lambda *_: self.refresh_menu_table())
        ttk.Entry(row_f1, textvariable=self.var_search, width=22).pack(side=tk.LEFT, padx=(0, 8))

        ttk.Label(row_f1, text="Категория:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_filter_cat = tk.StringVar(value="Все категории")
        cb_cat = ttk.Combobox(
            row_f1,
            textvariable=self.var_filter_cat,
            values=["Все категории"] + self.CATEGORIES,
            state="readonly",
            width=16,
        )
        cb_cat.pack(side=tk.LEFT)
        cb_cat.bind("<<ComboboxSelected>>", lambda _: self.refresh_menu_table())

        row_f2 = ttk.Frame(filter_box)
        row_f2.pack(fill=tk.X, pady=(4, 2))
        ttk.Label(row_f2, text="Цена до (₸):").pack(side=tk.LEFT, padx=(0, 4))
        self.var_max_price = tk.StringVar()
        self.var_max_price.trace_add("write", lambda *_: self.refresh_menu_table())
        ttk.Entry(row_f2, textvariable=self.var_max_price, width=10).pack(side=tk.LEFT, padx=(0, 8))

        self.var_only_avail = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            row_f2,
            text="Только в наличии",
            variable=self.var_only_avail,
            command=self.refresh_menu_table,
        ).pack(side=tk.LEFT, padx=(0, 6))

        ttk.Button(row_f2, text="Показать всё", command=self.reset_menu_filters).pack(side=tk.RIGHT)

        # Таблица меню Treeview (Задание 4)
        menu_tree_frame = ttk.Frame(menu_col)
        menu_tree_frame.pack(fill=tk.BOTH, expand=True, pady=(2, 6))

        cols_menu = ("name", "category", "price", "prep_time", "available")
        self.tree_menu = ttk.Treeview(menu_tree_frame, columns=cols_menu, show="headings", selectmode="browse", height=11)

        menu_headers