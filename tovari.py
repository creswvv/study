import csv
import os
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog


class InventoryApp:
    CATEGORIES = [
        "Продукты",
        "Бытовая техника",
        "Канцелярские товары",
        "Одежда",
        "Строительные материалы",
        "Другие товары",
    ]
    UNITS = ["шт.", "кг", "г", "л", "мл", "м", "упак.", "компл."]

    PRODUCTS_FILE = "products.csv"
    OPERATIONS_FILE = "operations.csv"

    def __init__(self, root: tk.Tk):
        self.root = root
        # Задание 1: Главное окно
        self.root.title("Система учёта товаров")
        self.root.geometry("1220x740")
        self.root.minsize(950, 650)

        # Внутренние структуры данных
        # products: список словарей
        self.products = []
        # operations: список словарей журнала
        self.operations = []

        self._setup_styles()
        self._build_ui()

        # Задание 18: Загрузка данных при запуске
        self.load_data()
        self.refresh_product_table()
        self.refresh_journal_table()

        # Сохранение при закрытии окна
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _setup_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=26, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        style.configure("TLabelframe.Label", font=("Segoe UI", 9, "bold"))

    def _build_ui(self):
        # Верхняя панель инструментов (Приход, Расход, Закупка, Отчёт, Сохранение)
        toolbar = ttk.Frame(self.root, padding=(10, 8, 10, 4))
        toolbar.pack(fill=tk.X)

        ttk.Button(toolbar, text="📥 Приход товара", command=self.open_income_dialog).pack(side=tk.LEFT, padx=3)
        ttk.Button(toolbar, text="📤 Расход товара", command=self.open_expense_dialog).pack(side=tk.LEFT, padx=3)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Button(toolbar, text="🛒 Список для закупки", command=self.show_purchase_list).pack(side=tk.LEFT, padx=3)
        ttk.Button(toolbar, text="📄 Сформировать отчёт", command=self.generate_report_window).pack(side=tk.LEFT, padx=3)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Button(toolbar, text="💾 Сохранить сейчас", command=lambda: self.save_data(notify=True)).pack(side=tk.LEFT, padx=3)

        # Основной контейнер (разделение на левую форму и правую рабочую зону)
        main_pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        # ================= ЛЕВЫЙ БЛОК: ФОРМА ТОВАРА (Задания 2, 3, 4, 8, 9, 12) =================
        form_frame = ttk.LabelFrame(main_pane, text="Карточка товара", padding=10)
        main_pane.add(form_frame, weight=1)

        self.var_sku = tk.StringVar()
        self.var_name = tk.StringVar()
        self.var_category = tk.StringVar(value=self.CATEGORIES[0])
        self.var_manufacturer = tk.StringVar()
        self.var_price = tk.StringVar()
        self.var_qty = tk.StringVar()
        self.var_unit = tk.StringVar(value=self.UNITS[0])
        self.var_min_qty = tk.StringVar(value="5")
        self.var_date = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))

        fields = [
            ("Артикул *:", self.var_sku, "entry"),
            ("Название *:", self.var_name, "entry"),
            ("Категория *:", self.var_category, "category"),
            ("Производитель *:", self.var_manufacturer, "entry"),
            ("Цена (руб.) *:", self.var_price, "entry"),
            ("Количество *:", self.var_qty, "entry"),
            ("Ед. измерения *:", self.var_unit, "unit"),
            ("Мин. остаток *:", self.var_min_qty, "entry"),
            ("Дата (ГГГГ-ММ-ДД) *:", self.var_date, "entry"),
        ]

        for row_idx, (label_text, var, widget_type) in enumerate(fields):
            ttk.Label(form_frame, text=label_text).grid(row=row_idx, column=0, sticky=tk.W, pady=4, padx=(0, 6))
            if widget_type == "entry":
                entry = ttk.Entry(form_frame, textvariable=var, width=25)
                entry.grid(row=row_idx, column=1, sticky=tk.EW, pady=4)
                if label_text.startswith("Артикул"):
                    self.entry_sku = entry
            elif widget_type == "category":
                cb = ttk.Combobox(
                    form_frame,
                    textvariable=var,
                    values=self.CATEGORIES,
                    state="readonly",
                    width=23,
                )
                cb.grid(row=row_idx, column=1, sticky=tk.EW, pady=4)
            elif widget_type == "unit":
                cb = ttk.Combobox(
                    form_frame,
                    textvariable=var,
                    values=self.UNITS,
                    state="readonly",
                    width=23,
                )
                cb.grid(row=row_idx, column=1, sticky=tk.EW, pady=4)

        form_frame.columnconfigure(1, weight=1)

        # Кнопки управления товаром
        btn_grid = ttk.Frame(form_frame)
        btn_grid.grid(row=len(fields), column=0, columnspan=2, pady=(12, 4), sticky=tk.EW)
        btn_grid.columnconfigure((0, 1), weight=1)

        ttk.Button(btn_grid, text="➕ Добавить товар", command=self.add_product).grid(
            row=0, column=0, sticky=tk.EW, padx=2, pady=2
        )
        ttk.Button(btn_grid, text="✏️ Изменить товар", command=self.update_product).grid(
            row=0, column=1, sticky=tk.EW, padx=2, pady=2
        )
        ttk.Button(btn_grid, text="🗑️ Удалить товар", command=self.delete_product).grid(
            row=1, column=0, sticky=tk.EW, padx=2, pady=2
        )
        ttk.Button(btn_grid, text="🧹 Очистить форму", command=self.clear_form).grid(
            row=1, column=1, sticky=tk.EW, padx=2, pady=2
        )
        ttk.Button(btn_grid, text="🔍 Подробности о товаре", command=self.show_product_details).grid(
            row=2, column=0, columnspan=2, sticky=tk.EW, padx=2, pady=(6, 2)
        )

        # Подсказка по цветовой индикации
        legend_frame = ttk.LabelFrame(form_frame, text="Обозначения", padding=8)
        legend_frame.grid(row=len(fields) + 1, column=0, columnspan=2, sticky=tk.EW, pady=(12, 0))
        lbl_low = tk.Label(
            legend_frame,
            text="■ Остаток ниже или равен минимальному",
            fg="#b91c1c",
            bg="#fee2e2",
            anchor="w",
            padx=6,
            pady=3,
        )
        lbl_low.pack(fill=tk.X)

        # ================= ПРАВЫЙ БЛОК: ПОИСК, ФИЛЬТРЫ, ТАБЛИЦЫ (Задания 6, 7, 13, 14, 15) =================
        right_frame = ttk.Frame(main_pane)
        main_pane.add(right_frame, weight=3)

        # Блок поиска и фильтрации (Задания 13 и 14)
        search_frame = ttk.LabelFrame(right_frame, text="Поиск, фильтрация и сортировка", padding=8)
        search_frame.pack(fill=tk.X, pady=(0, 6))

        # Строка 1: Поиск
        row1 = ttk.Frame(search_frame)
        row1.pack(fill=tk.X, pady=2)

        ttk.Label(row1, text="Поиск:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_search = tk.StringVar()
        self.var_search.trace_add("write", lambda *_: self.refresh_product_table())
        ttk.Entry(row1, textvariable=self.var_search, width=28).pack(side=tk.LEFT, padx=(0, 8))

        ttk.Label(row1, text="Поле:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_search_by = tk.StringVar(value="Все поля")
        cb_search_by = ttk.Combobox(
            row1,
            textvariable=self.var_search_by,
            values=["Все поля", "Артикул", "Название", "Производитель"],
            state="readonly",
            width=15,
        )
        cb_search_by.pack(side=tk.LEFT, padx=(0, 8))
        cb_search_by.bind("<<ComboboxSelected>>", lambda _: self.refresh_product_table())

        ttk.Button(row1, text="Найти", command=self.refresh_product_table).pack(side=tk.LEFT, padx=2)
        ttk.Button(row1, text="Показать все товары", command=self.reset_filters).pack(side=tk.RIGHT, padx=2)

        # Строка 2: Фильтры и сортировка
        row2 = ttk.Frame(search_frame)
        row2.pack(fill=tk.X, pady=(6, 2))

        ttk.Label(row2, text="Категория:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_filter_cat = tk.StringVar(value="Все категории")
        cb_f_cat = ttk.Combobox(
            row2,
            textvariable=self.var_filter_cat,
            values=["Все категории"] + self.CATEGORIES,
            state="readonly",
            width=20,
        )
        cb_f_cat.pack(side=tk.LEFT, padx=(0, 8))
        cb_f_cat.bind("<<ComboboxSelected>>", lambda _: self.refresh_product_table())

        ttk.Label(row2, text="Наличие:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_filter_stock = tk.StringVar(value="Все")
        cb_f_stock = ttk.Combobox(
            row2,
            textvariable=self.var_filter_stock,
            values=["Все", "В наличии (> 0)", "Ниже минимума", "Отсутствуют (0)"],
            state="readonly",
            width=17,
        )
        cb_f_stock.pack(side=tk.LEFT, padx=(0, 8))
        cb_f_stock.bind("<<ComboboxSelected>>", lambda _: self.refresh_product_table())

        ttk.Label(row2, text="Сортировка:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_sort = tk.StringVar(value="Без сортировки")
        cb_sort = ttk.Combobox(
            row2,
            textvariable=self.var_sort,
            values=[
                "Без сортировки",
                "Название (А → Я)",
                "Название (Я → А)",
                "Цена (по возрастанию)",
                "Цена (по убыванию)",
                "Количество (по возрастанию)",
                "Количество (по убыванию)",
            ],
            state="readonly",
            width=23,
        )
        cb_sort.pack(side=tk.LEFT)
        cb_sort.bind("<<ComboboxSelected>>", lambda _: self.refresh_product_table())

        # Вкладки: 1) Каталог товаров, 2) Журнал операций (Задание 15)
        notebook = ttk.Notebook(right_frame)
        notebook.pack(fill=tk.BOTH, expand=True)

        # --- Вкладка 1: Таблица товаров (Задание 6) ---
        tab_products = ttk.Frame(notebook, padding=4)
        notebook.add(tab_products, text="📦 Каталог товаров")

        cols_products = ("sku", "name", "category", "manufacturer", "price", "qty", "total")
        self.tree_products = ttk.Treeview(tab_products, columns=cols_products, show="headings", selectmode="browse")

        headers_products = {
            "sku": ("Артикул", 95),
            "name": ("Название", 180),
            "category": ("Категория", 145),
            "manufacturer": ("Производитель", 130),
            "price": ("Цена", 95),
            "qty": ("Количество", 95),
            "total": ("Стоимость", 115),
        }
        for col, (title, width) in headers_products.items():
            self.tree_products.heading(col, text=title)
            anchor = tk.E if col in ("price", "qty", "total") else tk.W
            self.tree_products.column(col, width=width, minwidth=70, anchor=anchor)

        # Тег для выделения товаров ниже минимума красным (Задание 12)
        self.tree_products.tag_configure("low_stock", background="#fee2e2", foreground="#991b1b")

        vsb_prod = ttk.Scrollbar(tab_products, orient=tk.VERTICAL, command=self.tree_products.yview)
        hsb_prod = ttk.Scrollbar(tab_products, orient=tk.HORIZONTAL, command=self.tree_products.xview)
        self.tree_products.configure(yscrollcommand=vsb_prod.set, xscrollcommand=hsb_prod.set)

        self.tree_products.grid(row=0, column=0, sticky=tk.NSEW)
        vsb_prod.grid(row=0, column=1, sticky=tk.NS)
        hsb_prod.grid(row=1, column=0, sticky=tk.EW)
        tab_products.rowconfigure(0, weight=1)
        tab_products.columnconfigure(0, weight=1)

        # При выборе строки переносить данные в форму (Задание 8)
        self.tree_products.bind("<<TreeviewSelect>>", self.on_product_select)
        self.tree_products.bind("<Double-1>", lambda _: self.show_product_details())

        # --- Вкладка 2: Журнал операций (Задание 15) ---
        tab_journal = ttk.Frame(notebook, padding=4)
        notebook.add(tab_journal, text="📋 Журнал операций")

        cols_journal = ("date", "sku", "name", "operation", "qty", "balance")
        self.tree_journal = ttk.Treeview(tab_journal, columns=cols_journal, show="headings", selectmode="browse")

        headers_journal = {
            "date": ("Дата и время", 135),
            "sku": ("Артикул", 95),
            "name": ("Название", 190),
            "operation": ("Операция", 140),
            "qty": ("Количество", 95),
            "balance": ("Остаток", 95),
        }
        for col, (title, width) in headers_journal.items():
            self.tree_journal.heading(col, text=title)
            anchor = tk.E if col in ("qty", "balance") else tk.W
            self.tree_journal.column(col, width=width, minwidth=70, anchor=anchor)

        vsb_jour = ttk.Scrollbar(tab_journal, orient=tk.VERTICAL, command=self.tree_journal.yview)
        hsb_jour = ttk.Scrollbar(tab_journal, orient=tk.HORIZONTAL, command=self.tree_journal.xview)
        self.tree_journal.configure(yscrollcommand=vsb_jour.set, xscrollcommand=hsb_jour.set)

        self.tree_journal.grid(row=0, column=0, sticky=tk.NSEW)
        vsb_jour.grid(row=0, column=1, sticky=tk.NS)
        hsb_jour.grid(row=1, column=0, sticky=tk.EW)
        tab_journal.rowconfigure(0, weight=1)
        tab_journal.columnconfigure(0, weight=1)

        # ================= НИЖНЯЯ ПАНЕЛЬ ИТОГОВ (Задание 7) =================
        summary_frame = ttk.LabelFrame(self.root, text="Сводные показатели склада", padding=(10, 6))
        summary_frame.pack(fill=tk.X, padx=10, pady=(0, 8))

        self.lbl_total_items = ttk.Label(summary_frame, text="Наименований: 0", font=("Segoe UI", 10, "bold"))
        self.lbl_total_items.pack(side=tk.LEFT, padx=(0, 25))

        self.lbl_total_units = ttk.Label(summary_frame, text="Общее количество единиц: 0", font=("Segoe UI", 10, "bold"))
        self.lbl_total_units.pack(side=tk.LEFT, padx=(0, 25))

        self.lbl_total_cost = ttk.Label(summary_frame, text="Общая стоимость: 0.00 руб.", font=("Segoe UI", 10, "bold"))
        self.lbl_total_cost.pack(side=tk.LEFT, padx=(0, 25))

        self.lbl_low_count = ttk.Label(summary_frame, text="", font=("Segoe UI", 9, "bold"), foreground="#b91c1c")
        self.lbl_low_count.pack(side=tk.RIGHT)

    # =========================================================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ И ВАЛИДАЦИЯ (Задание 5)
    # =========================================================================
    def find_product_by_sku(self, sku: str):
        for prod in self.products:
            if prod["sku"].lower() == sku.strip().lower():
                return prod
        return None

    def validate_form(self, is_edit: bool = False, original_sku: str = ""):
        sku = self.var_sku.get().strip()
        name = self.var_name.get().strip()
        category = self.var_category.get().strip()
        manufacturer = self.var_manufacturer.get().strip()
        price_str = self.var_price.get().strip().replace(",", ".")
        qty_str = self.var_qty.get().strip().replace(",", ".")
        unit = self.var_unit.get().strip()
        min_qty_str = self.var_min_qty.get().strip().replace(",", ".")
        date_str = self.var_date.get().strip()

        if not sku:
            messagebox.showerror("Ошибка проверки", "Поле «Артикул» обязательно для заполнения.")
            return None
        if not name:
            messagebox.showerror("Ошибка проверки", "Поле «Название» обязательно для заполнения.")
            return None
        if category not in self.CATEGORIES:
            messagebox.showerror("Ошибка проверки", "Выберите корректную категорию из списка.")
            return None
        if not manufacturer:
            messagebox.showerror("Ошибка проверки", "Поле «Производитель» обязательно для заполнения.")
            return None
        if not unit:
            messagebox.showerror("Ошибка проверки", "Необходимо выбрать единицу измерения.")
            return None

        # Проверка уникальности артикула
        existing = self.find_product_by_sku(sku)
        if existing is not None:
            if not is_edit or sku.lower() != original_sku.lower():
                messagebox.showerror("Ошибка проверки", f"Товар с артикулом «{sku}» уже существует в базе.")
                return None

        # Проверка цены
        try:
            price = float(price_str)
            if price <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка проверки", "Цена должна быть положительным числом.")
            return None

        # Проверка количества
        try:
            qty = float(qty_str)
            if qty <= 0:
                raise ValueError
            if qty.is_integer():
                qty = int(qty)
        except ValueError:
            messagebox.showerror("Ошибка проверки", "Количество должно быть положительным числом.")
            return None

        # Проверка минимального остатка
        try:
            min_qty = float(min_qty_str)
            if min_qty < 0:
                raise ValueError
            if min_qty.is_integer():
                min_qty = int(min_qty)
        except ValueError:
            messagebox.showerror("Ошибка проверки", "Минимальный остаток должен быть неотрицательным числом.")
            return None

        # Проверка формата даты
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Ошибка проверки", "Дата должна иметь формат ГГГГ-ММ-ДД (например, 2026-12-13).")
            return None

        return {
            "sku": sku,
            "name": name,
            "category": category,
            "manufacturer": manufacturer,
            "price": round(price, 2),
            "qty": qty,
            "unit": unit,
            "min_qty": min_qty,
            "date": date_str,
        }

    def log_operation(self, sku: str, name: str, operation: str, qty, balance):
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.operations.insert(
            0,
            {
                "date": now_str,
                "sku": sku,
                "name": name,
                "operation": operation,
                "qty": qty,
                "balance": balance,
            },
        )
        self.refresh_journal_table()

    def clear_form(self):
        self.var_sku.set("")
        self.var_name.set("")
        self.var_category.set(self.CATEGORIES[0])
        self.var_manufacturer.set("")
        self.var_price.set("")
        self.var_qty.set("")
        self.var_unit.set(self.UNITS[0])
        self.var_min_qty.set("5")
        self.var_date.set(datetime.now().strftime("%Y-%m-%d"))
        for item in self.tree_products.selection():
            self.tree_products.selection_remove(item)

    # =========================================================================
    # CRUD ОПЕРАЦИИ С ТОВАРАМИ (Задания 4, 8, 9, 12)
    # =========================================================================
    def add_product(self):
        data = self.validate_form(is_edit=False)
        if not data:
            return

        self.products.append(data)
        self.log_operation(data["sku"], data["name"], "Добавление", data["qty"], data["qty"])
        self.refresh_product_table()
        self.save_data()

        total_pos = data["price"] * data["qty"]
        messagebox.showinfo(
            "Товар добавлен",
            f"Товар «{data['name']}» успешно добавлен.\nОбщая стоимость позиции: {total_pos:.2f} руб.",
        )

        # Предупреждение о низком остатке (Задание 12)
        if data["qty"] <= data["min_qty"]:
            messagebox.showwarning(
                "Низкий остаток",
                f"Внимание! Остаток товара «{data['name']}» ({data['qty']} {data['unit']}) "
                f"не превышает минимальный порог ({data['min_qty']} {data['unit']}).",
            )

        self.clear_form()

    def on_product_select(self, _event=None):
        selected = self.tree_products.selection()
        if not selected:
            return
        sku = selected[0]
        prod = self.find_product_by_sku(sku)
        if not prod:
            return

        self.var_sku.set(prod["sku"])
        self.var_name.set(prod["name"])
        self.var_category.set(prod["category"])
        self.var_manufacturer.set(prod["manufacturer"])
        self.var_price.set(str(prod["price"]))
        self.var_qty.set(str(prod["qty"]))
        self.var_unit.set(prod["unit"])
        self.var_min_qty.set(str(prod["min_qty"]))
        self.var_date.set(prod["date"])

    def update_product(self):
        selected = self.tree_products.selection()
        if not selected:
            messagebox.showwarning("Выбор товара", "Выберите товар в таблице для редактирования.")
            return

        original_sku = selected[0]
        prod = self.find_product_by_sku(original_sku)
        if not prod:
            return

        data = self.validate_form(is_edit=True, original_sku=original_sku)
        if not data:
            return

        # Задание 8: сохраняем артикул исходным, обновляем разрешённые поля
        data["sku"] = prod["sku"]
        old_qty = prod["qty"]
        prod.update(data)

        diff = prod["qty"] - old_qty
        diff_str = f"{diff:+g}" if diff != 0 else "0"
        self.log_operation(prod["sku"], prod["name"], "Изменение", diff_str, prod["qty"])

        self.refresh_product_table()
        self.save_data()
        messagebox.showinfo("Успех", f"Данные товара «{prod['name']}» обновлены.")

        if prod["qty"] <= prod["min_qty"]:
            messagebox.showwarning(
                "Низкий остаток",
                f"Остаток товара «{prod['name']}» ({prod['qty']} {prod['unit']}) ниже или равен минимальному ({prod['min_qty']}).",
            )

    def delete_product(self):
        selected = self.tree_products.selection()
        if not selected:
            messagebox.showwarning("Выбор товара", "Выберите товар в таблице для удаления.")
            return

        sku = selected[0]
        prod = self.find_product_by_sku(sku)
        if not prod:
            return

        confirm = messagebox.askyesno(
            "Подтверждение удаления",
            f"Вы действительно хотите удалить товар «{prod['name']}» (арт. {prod['sku']})?",
        )
        if not confirm:
            return

        self.products = [p for p in self.products if p["sku"] != sku]
        self.log_operation(prod["sku"], prod["name"], "Удаление", prod["qty"], 0)
        self.refresh_product_table()
        self.save_data()
        self.clear_form()

    # =========================================================================
    # ПРИХОД И РАСХОД ТОВАРА (Задания 10, 11)
    # =========================================================================
    def open_income_dialog(self):
        self._open_stock_movement_dialog(mode="income")

    def open_expense_dialog(self):
        self._open_stock_movement_dialog(mode="expense")

    def _open_stock_movement_dialog(self, mode: str):
        if not self.products:
            messagebox.showwarning("Нет товаров", "Сначала добавьте хотя бы один товар в каталог.")
            return

        is_income = mode == "income"
        title = "Приход товара на склад" if is_income else "Расход / списание товара"

        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry("420x230")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        frame = ttk.Frame(win, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)

        items_list = [f"{p['sku']} — {p['name']} (ост: {p['qty']} {p['unit']})" for p in self.products]

        # Предвыбор выделенного в таблице товара
        default_idx = 0
        selected = self.tree_products.selection()
        if selected:
            for idx, p in enumerate(self.products):
                if p["sku"] == selected[0]:
                    default_idx = idx
                    break

        var_item = tk.StringVar(value=items_list[default_idx])
        var_move_qty = tk.StringVar()

        ttk.Label(frame, text="Выберите товар:").pack(anchor=tk.W, pady=(0, 4))
        cb = ttk.Combobox(frame, textvariable=var_item, values=items_list, state="readonly", width=52)
        cb.pack(fill=tk.X, pady=(0, 12))

        ttk.Label(frame, text="Количество:").pack(anchor=tk.W, pady=(0, 4))
        entry_qty = ttk.Entry(frame, textvariable=var_move_qty)
        entry_qty.pack(fill=tk.X, pady=(0, 16))
        entry_qty.focus_set()

        def submit():
            idx = cb.current()
            if idx < 0:
                return
            prod = self.products[idx]
            raw = var_move_qty.get().strip().replace(",", ".")
            try:
                amount = float(raw)
                if amount <= 0:
                    raise ValueError
                if amount.is_integer():
                    amount = int(amount)
            except ValueError:
                messagebox.showerror("Ошибка", "Введите положительное число.", parent=win)
                return

            if is_income:
                prod["qty"] += amount
                if isinstance(prod["qty"], float) and prod["qty"].is_integer():
                    prod["qty"] = int(prod["qty"])
                self.log_operation(prod["sku"], prod["name"], "Приход", f"+{amount}", prod["qty"])
                msg = f"Оформлен приход: +{amount} {prod['unit']}.\nТекущий остаток: {prod['qty']} {prod['unit']}."
            else:
                if amount > prod["qty"]:
                    messagebox.showerror(
                        "Недостаточно товара",
                        f"Невозможно списать {amount} {prod['unit']}.\nДоступный остаток: {prod['qty']} {prod['unit']}.",
                        parent=win,
                    )
                    return
                prod["qty"] -= amount
                if isinstance(prod["qty"], float) and prod["qty"].is_integer():
                    prod["qty"] = int(prod["qty"])
                self.log_operation(prod["sku"], prod["name"], "Расход", f"-{amount}", prod["qty"])
                msg = f"Оформлен расход: -{amount} {prod['unit']}.\nТекущий остаток: {prod['qty']} {prod['unit']}."

            self.refresh_product_table()
            self.save_data()
            win.destroy()
            messagebox.showinfo("Операция выполнена", msg)

            if not is_income and prod["qty"] <= prod["min_qty"]:
                messagebox.showwarning(
                    "Контроль минимального остатка",
                    f"Внимание! Товар «{prod['name']}» достиг критического остатка: "
                    f"{prod['qty']} {prod['unit']} (минимум: {prod['min_qty']} {prod['unit']}).",
                )

        btn_row = ttk.Frame(frame)
        btn_row.pack(fill=tk.X)
        ttk.Button(btn_row, text="Подтвердить", command=submit).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_row, text="Отмена", command=win.destroy).pack(side=tk.RIGHT)

    # =========================================================================
    # ТАБЛИЦЫ, ПОИСК, ФИЛЬТРАЦИЯ, СОРТИРОВКА, ИТОГИ (Задания 6, 7, 13, 14, 15)
    # =========================================================================
    def reset_filters(self):
        self.var_search.set("")
        self.var_search_by.set("Все поля")
        self.var_filter_cat.set("Все категории")
        self.var_filter_stock.set("Все")
        self.var_sort.set("Без сортировки")
        self.refresh_product_table()

    def refresh_product_table(self):
        query = self.var_search.get().strip().lower()
        search_by = self.var_search_by.get()
        cat_filter = self.var_filter_cat.get()
        stock_filter = self.var_filter_stock.get()
        sort_mode = self.var_sort.get()

        filtered = []
        for p in self.products:
            # Фильтр по категории
            if cat_filter != "Все категории" and p["category"] != cat_filter:
                continue

            # Фильтр по наличию
            if stock_filter == "В наличии (> 0)" and p["qty"] <= 0:
                continue
            elif stock_filter == "Ниже минимума" and p["qty"] > p["min_qty"]:
                continue
            elif stock_filter == "Отсутствуют (0)" and p["qty"] != 0:
                continue

            # Поиск
            if query:
                if search_by == "Артикул" and query not in p["sku"].lower():
                    continue
                elif search_by == "Название" and query not in p["name"].lower():
                    continue
                elif search_by == "Производитель" and query not in p["manufacturer"].lower():
                    continue
                elif search_by == "Все поля":
                    haystack = f"{p['sku']} {p['name']} {p['manufacturer']}".lower()
                    if query not in haystack:
                        continue

            filtered.append(p)

        # Сортировка
        if sort_mode == "Название (А → Я)":
            filtered.sort(key=lambda x: x["name"].lower())
        elif sort_mode == "Название (Я → А)":
            filtered.sort(key=lambda x: x["name"].lower(), reverse=True)
        elif sort_mode == "Цена (по возрастанию)":
            filtered.sort(key=lambda x: x["price"])
        elif sort_mode == "Цена (по убыванию)":
            filtered.sort(key=lambda x: x["price"], reverse=True)
        elif sort_mode == "Количество (по возрастанию)":
            filtered.sort(key=lambda x: x["qty"])
        elif sort_mode == "Количество (по убыванию)":
            filtered.sort(key=lambda x: x["qty"], reverse=True)

        # Очистка и заполнение Treeview
        for row in self.tree_products.get_children():
            self.tree_products.delete(row)

        for p in filtered:
            pos_cost = p["price"] * p["qty"]
            tags = ("low_stock",) if p["qty"] <= p["min_qty"] else ()
            self.tree_products.insert(
                "",
                tk.END,
                iid=p["sku"],
                values=(
                    p["sku"],
                    p["name"],
                    p["category"],
                    p["manufacturer"],
                    f"{p['price']:.2f}",
                    f"{p['qty']} {p['unit']}",
                    f"{pos_cost:.2f}",
                ),
                tags=tags,
            )

        self.update_totals()

    def update_totals(self):
        total_items = len(self.products)
        total_units = sum(p["qty"] for p in self.products)
        total_cost = sum(p["price"] * p["qty"] for p in self.products)
        low_stock_count = sum(1 for p in self.products if p["qty"] <= p["min_qty"])

        if isinstance(total_units, float) and total_units.is_integer():
            total_units = int(total_units)

        self.lbl_total_items.config(text=f"Наименований: {total_items}")
        self.lbl_total_units.config(text=f"Общее количество единиц: {total_units}")
        self.lbl_total_cost.config(text=f"Общая стоимость: {total_cost:,.2f} руб.".replace(",", " "))

        if low_stock_count > 0:
            self.lbl_low_count.config(text=f"⚠️ Товаров ниже минимума: {low_stock_count}")
        else:
            self.lbl_low_count.config(text="✅ Все запасы в норме", foreground="#15803d")

    def refresh_journal_table(self):
        for row in self.tree_journal.get_children():
            self.tree_journal.delete(row)
        for op in self.operations:
            self.tree_journal.insert(
                "",
                tk.END,
                values=(op["date"], op["sku"], op["name"], op["operation"], op["qty"], op["balance"]),
            )

    # =========================================================================
    # ПРОСМОТР ПОДРОБНОСТЕЙ, СПИСОК ЗАКУПКИ И ОТЧЁТ (Задания 12, 16, 17)
    # =========================================================================
    def show_product_details(self):
        selected = self.tree_products.selection()
        if not selected:
            messagebox.showwarning("Выбор товара", "Выберите товар в таблице для просмотра подробностей.")
            return

        prod = self.find_product_by_sku(selected[0])
        if not prod:
            return

        win = tk.Toplevel(self.root)
        win.title(f"Подробности: {prod['name']} ({prod['sku']})")
        win.geometry("620x460")
        win.transient(self.root)

        info_frame = ttk.LabelFrame(win, text="Полные сведения о товаре", padding=12)
        info_frame.pack(fill=tk.X, padx=10, pady=8)

        pos_cost = prod["price"] * prod["qty"]
        status = "НИЗКИЙ ОСТАТОК (требуется закупка)" if prod["qty"] <= prod["min_qty"] else "В норме"

        details = [
            ("Артикул:", prod["sku"]),
            ("Название:", prod["name"]),
            ("Категория:", prod["category"]),
            ("Производитель:", prod["manufacturer"]),
            ("Цена за единицу:", f"{prod['price']:.2f} руб."),
            ("Текущий остаток:", f"{prod['qty']} {prod['unit']}"),
            ("Минимальный запас:", f"{prod['min_qty']} {prod['unit']}"),
            ("Общая стоимость позиции:", f"{pos_cost:.2f} руб."),
            ("Дата поступления:", prod["date"]),
            ("Статус запаса:", status),
        ]

        for idx, (k, v) in enumerate(details):
            ttk.Label(info_frame, text=k, font=("Segoe UI", 9, "bold")).grid(row=idx, column=0, sticky=tk.W, pady=2, padx=(0, 12))
            fg = "#b91c1c" if (k == "Статус запаса:" and prod["qty"] <= prod["min_qty"]) else "#111827"
            tk.Label(info_frame, text=v, fg=fg, font=("Segoe UI", 9)).grid(row=idx, column=1, sticky=tk.W, pady=2)

        # Последние операции по данному товару
        ops_frame = ttk.LabelFrame(win, text="Последние операции по товару", padding=8)
        ops_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        cols = ("date", "operation", "qty", "balance")
        tree = ttk.Treeview(ops_frame, columns=cols, show="headings", height=6)
        tree.heading("date", text="Дата и время")
        tree.heading("operation", text="Операция")
        tree.heading("qty", text="Количество")
        tree.heading("balance", text="Остаток")

        tree.column("date", width=150)
        tree.column("operation", width=140)
        tree.column("qty", width=100, anchor=tk.E)
        tree.column("balance", width=100, anchor=tk.E)

        prod_ops = [op for op in self.operations if op["sku"] == prod["sku"]][:15]
        for op in prod_ops:
            tree.insert("", tk.END, values=(op["date"], op["operation"], op["qty"], op["balance"]))

        tree.pack(fill=tk.BOTH, expand=True)

    def show_purchase_list(self):
        low_items = [p for p in self.products if p["qty"] <= p["min_qty"]]

        win = tk.Toplevel(self.root)
        win.title("Список товаров для закупки")
        win.