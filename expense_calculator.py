# -*- coding: utf-8 -*-
"""Калькулятор расходов — графическое приложение на Tkinter.

Возможности: добавление, изменение и удаление расходов, месячный бюджет и
остаток, поиск, фильтрация, сортировка, статистика по категориям и
сохранение данных в CSV-файл между запусками.

Запуск:  python expense_calculator.py
Данные хранятся в файле expenses.csv рядом со скриптом.
"""

import csv
import math
import os
import shutil
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

# ----------------------------------------------------------------- настройки
APP_TITLE = "Калькулятор расходов"
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "expenses.csv")
DATE_FORMAT = "%d.%m.%Y"
CURRENCY = "тг"            # подпись валюты, при желании замените
MAX_AMOUNT = 1_000_000_000_000
MAX_NAME_LEN = 100
MIN_YEAR = 2000
ALL = "Все"

CATEGORIES = [
    "Продукты", "Транспорт", "Коммунальные услуги", "Развлечения",
    "Образование", "Здоровье", "Одежда", "Другие расходы",
]
PAYMENTS = ["Наличные", "Банковская карта", "Перевод", "Электронный кошелёк"]
SORT_KEYS = ["Номер", "Название", "Сумма", "Дата", "Категория"]
SORT_DIRECTIONS = ["По возрастанию", "По убыванию"]
CSV_HEADER = ["name", "category", "amount", "date", "payment", "note"]


# ------------------------------------------------- проверка и разбор значений
def money(value):
    """1234.5 -> '1 234.50'"""
    return f"{value:,.2f}".replace(",", " ")


def parse_amount(text, field="Сумма"):
    """Преобразует текст в число. Бросает ValueError с понятным сообщением."""
    text = str(text).strip().replace(" ", "").replace(",", ".")
    if not text:
        raise ValueError(f"Поле «{field}» не заполнено.")
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"Поле «{field}» должно быть числом (например, 1250.50).")
    if not math.isfinite(value):
        raise ValueError(f"Поле «{field}» содержит недопустимое число.")
    return value


def parse_date(text, field="Дата"):
    """Разбирает дату в формате ДД.ММ.ГГГГ. Бросает ValueError."""
    text = str(text).strip()
    if not text:
        raise ValueError(f"Поле «{field}» не заполнено.")
    try:
        parsed = datetime.strptime(text, DATE_FORMAT)
    except ValueError:
        raise ValueError(
            f"Поле «{field}»: неверная дата «{text}».\n"
            "Используйте формат ДД.ММ.ГГГГ, например 15.03.2026."
        )
    if parsed.year < MIN_YEAR:
        raise ValueError(f"Поле «{field}»: год не может быть меньше {MIN_YEAR}.")
    return parsed


def parse_expense(name, amount, category, date, payment, note=""):
    """Проверяет все поля расхода и возвращает готовую запись (dict)."""
    required = [("Название", name), ("Сумма", amount), ("Категория", category),
                ("Дата", date), ("Способ оплаты", payment)]
    missing = [label for label, value in required if not str(value).strip()]
    if missing:
        raise ValueError("Заполните обязательные поля: " + ", ".join(missing) + ".")

    name = str(name).strip()
    if len(name) > MAX_NAME_LEN:
        raise ValueError(f"Название слишком длинное (максимум {MAX_NAME_LEN} символов).")

    value = parse_amount(amount)
    if value <= 0:
        raise ValueError("Сумма должна быть положительным числом (больше нуля).")
    if value > MAX_AMOUNT:
        raise ValueError("Слишком большая сумма.")
    value = round(value, 2)
    if value <= 0:
        raise ValueError("Сумма слишком мала: минимум 0.01.")

    category = str(category).strip()
    if category not in CATEGORIES:
        raise ValueError(f"Категория «{category}» отсутствует в списке.")
    payment = str(payment).strip()
    if payment not in PAYMENTS:
        raise ValueError(f"Способ оплаты «{payment}» отсутствует в списке.")

    return {
        "name": name,
        "category": category,
        "amount": value,
        "date": parse_date(date).strftime(DATE_FORMAT),
        "payment": payment,
        "note": str(note).strip(),
    }


def to_datetime(date_text):
    return datetime.strptime(date_text, DATE_FORMAT)


# ------------------------------------------------------------- приложение
class ExpenseApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1020x720")
        self.root.minsize(900, 650)

        self.expenses = []          # список словарей-записей
        self.budget = 0.0           # 0 = бюджет не задан
        self.editing_index = None   # индекс редактируемой записи
        self.filters = self.default_filters()

        self.build_ui()
        self.load_data()
        self.var_budget.set(f"{self.budget:.2f}" if self.budget > 0 else "")
        self.refresh_all()

    # ------------------------------------------------------------ интерфейс
    @staticmethod
    def default_filters():
        return {"category": ALL, "payment": ALL, "date_from": None,
                "date_to": None, "amount_min": None, "amount_max": None}

    def build_ui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(2, weight=1)

        top = ttk.Frame(self.root, padding=(8, 8, 8, 0))
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=3)
        top.columnconfigure(1, weight=2)
        self.build_form(top)
        self.build_totals(top)

        self.build_search_panel()
        self.build_table()
        self.build_buttons()

    def build_form(self, parent):
        self.form_frame = ttk.LabelFrame(parent, text="Новый расход", padding=8)
        self.form_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        frame = self.form_frame
        frame.columnconfigure(1, weight=1)
        frame.columnconfigure(3, weight=1)

        self.var_name = tk.StringVar()
        self.var_amount = tk.StringVar()
        self.var_category = tk.StringVar()
        self.var_date = tk.StringVar(value=datetime.now().strftime(DATE_FORMAT))
        self.var_payment = tk.StringVar()
        self.var_note = tk.StringVar()

        def label(text, row, col):
            ttk.Label(frame, text=text).grid(row=row, column=col, sticky="w", padx=(0, 6), pady=4)

        label("Название *", 0, 0)
        ttk.Entry(frame, textvariable=self.var_name).grid(row=0, column=1, sticky="ew", padx=(0, 12))
        label("Сумма *", 0, 2)
        ttk.Entry(frame, textvariable=self.var_amount).grid(row=0, column=3, sticky="ew")

        label("Категория *", 1, 0)
        ttk.Combobox(frame, textvariable=self.var_category, values=CATEGORIES,
                     state="readonly").grid(row=1, column=1, sticky="ew", padx=(0, 12))
        label("Дата *", 1, 2)
        ttk.Entry(frame, textvariable=self.var_date).grid(row=1, column=3, sticky="ew")

        label("Способ оплаты *", 2, 0)
        ttk.Combobox(frame, textvariable=self.var_payment, values=PAYMENTS,
                     state="readonly").grid(row=2, column=1, sticky="ew", padx=(0, 12))
        label("Примечание", 2, 2)
        ttk.Entry(frame, textvariable=self.var_note).grid(row=2, column=3, sticky="ew")

        buttons = ttk.Frame(frame)
        buttons.grid(row=3, column=0, columnspan=4, sticky="w", pady=(8, 0))
        ttk.Button(buttons, text="Добавить расход", command=self.on_add).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Сохранить изменения", command=self.on_update).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Очистить форму", command=self.clear_form).pack(side="left")
        ttk.Label(frame, text="* — обязательные поля. Дата: ДД.ММ.ГГГГ",
                  foreground="gray").grid(row=4, column=0, columnspan=4, sticky="w", pady=(6, 0))

    def build_totals(self, parent):
        box = ttk.LabelFrame(parent, text="Итоги и бюджет", padding=8)
        box.grid(row=0, column=1, sticky="nsew")
        box.columnconfigure(1, weight=1)

        self.stat_vars = {key: tk.StringVar(value="—")
                          for key in ("count", "total", "avg", "max", "min", "shown")}
        rows = [("Записей:", "count"), ("Общая сумма:", "total"),
                ("Средняя сумма:", "avg"), ("Самый крупный:", "max"),
                ("Самый маленький:", "min"), ("Показано в таблице:", "shown")]
        for r, (text, key) in enumerate(rows):
            ttk.Label(box, text=text).grid(row=r, column=0, sticky="nw", pady=1)
            ttk.Label(box, textvariable=self.stat_vars[key], wraplength=230,
                      justify="left").grid(row=r, column=1, sticky="w", padx=(8, 0), pady=1)

        ttk.Label(box, text="Месячный бюджет:").grid(row=6, column=0, sticky="w", pady=(8, 1))
        budget_row = ttk.Frame(box)
        budget_row.grid(row=6, column=1, sticky="w", padx=(8, 0), pady=(8, 1))
        self.var_budget = tk.StringVar()
        ttk.Entry(budget_row, textvariable=self.var_budget, width=12).pack(side="left")
        ttk.Button(budget_row, text="Установить", command=self.on_set_budget).pack(side="left", padx=(6, 0))

        ttk.Label(box, text="Остаток:").grid(row=7, column=0, sticky="nw", pady=1)
        self.var_remain = tk.StringVar(value="—")
        self.remain_label = ttk.Label(box, textvariable=self.var_remain, wraplength=230,
                                      font=("TkDefaultFont", 10, "bold"))
        self.remain_label.grid(row=7, column=1, sticky="w", padx=(8, 0), pady=1)

    def build_search_panel(self):
        panel = ttk.LabelFrame(self.root, text="Поиск, фильтры и сортировка", padding=8)
        panel.grid(row=1, column=0, sticky="ew", padx=8, pady=8)

        # строка 1: поиск и сортировка
        row1 = ttk.Frame(panel)
        row1.pack(fill="x")
        ttk.Label(row1, text="Поиск по названию:").pack(side="left")
        self.var_search = tk.StringVar()
        self.var_search.trace_add("write", lambda *_: self.refresh_table())
        ttk.Entry(row1, textvariable=self.var_search, width=24).pack(side="left", padx=6)
        ttk.Button(row1, text="Сбросить поиск",
                   command=lambda: self.var_search.set("")).pack(side="left")

        self.var_sort_key = tk.StringVar(value=SORT_KEYS[0])
        self.var_sort_dir = tk.StringVar(value=SORT_DIRECTIONS[0])
        sort_dir = ttk.Combobox(row1, textvariable=self.var_sort_dir, values=SORT_DIRECTIONS,
                                state="readonly", width=16)
        sort_dir.pack(side="right")
        sort_key = ttk.Combobox(row1, textvariable=self.var_sort_key, values=SORT_KEYS,
                                state="readonly", width=12)
        sort_key.pack(side="right", padx=6)
        ttk.Label(row1, text="Сортировка:").pack(side="right")
        for combo in (sort_key, sort_dir):
            combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_table())

        # строка 2: категория, оплата, даты
        row2 = ttk.Frame(panel)
        row2.pack(fill="x", pady=(8, 0))
        self.var_f_category = tk.StringVar(value=ALL)
        self.var_f_payment = tk.StringVar(value=ALL)
        self.var_f_date_from = tk.StringVar()
        self.var_f_date_to = tk.StringVar()
        self.var_f_min = tk.StringVar()
        self.var_f_max = tk.StringVar()

        ttk.Label(row2, text="Категория:").pack(side="left")
        ttk.Combobox(row2, textvariable=self.var_f_category, values=[ALL] + CATEGORIES,
                     state="readonly", width=19).pack(side="left", padx=(4, 10))
        ttk.Label(row2, text="Оплата:").pack(side="left")
        ttk.Combobox(row2, textvariable=self.var_f_payment, values=[ALL] + PAYMENTS,
                     state="readonly", width=19).pack(side="left", padx=(4, 10))
        ttk.Label(row2, text="Дата с:").pack(side="left")
        ttk.Entry(row2, textvariable=self.var_f_date_from, width=11).pack(side="left", padx=(4, 6))
        ttk.Label(row2, text="по:").pack(side="left")
        ttk.Entry(row2, textvariable=self.var_f_date_to, width=11).pack(side="left", padx=4)

        # строка 3: суммы и кнопки
        row3 = ttk.Frame(panel)
        row3.pack(fill="x", pady=(8, 0))
        ttk.Label(row3, text="Сумма от:").pack(side="left")
        ttk.Entry(row3, textvariable=self.var_f_min, width=12).pack(side="left", padx=(4, 6))
        ttk.Label(row3, text="до:").pack(side="left")
        ttk.Entry(row3, textvariable=self.var_f_max, width=12).pack(side="left", padx=(4, 14))
        ttk.Button(row3, text="Применить фильтры", command=self.apply_filters).pack(side="left", padx=(0, 6))
        ttk.Button(row3, text="Показать все", command=self.show_all).pack(side="left")

    def build_table(self):
        frame = ttk.Frame(self.root)
        frame.grid(row=2, column=0, sticky="nsew", padx=8)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        columns = ("num", "name", "category", "amount", "date", "payment", "note")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        spec = [("num", "№", 50, "center", False), ("name", "Название", 180, "w", True),
                ("category", "Категория", 140, "w", False),
                ("amount", f"Сумма ({CURRENCY})", 110, "e", False),
                ("date", "Дата", 90, "center", False),
                ("payment", "Способ оплаты", 140, "w", False),
                ("note", "Примечание", 220, "w", True)]
        for col, title, width, anchor, stretch in spec:
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor=anchor, stretch=stretch, minwidth=40)

        ysb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        xsb = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="ew")

        self.tree.bind("<<TreeviewSelect>>", self.on_select)

    def build_buttons(self):
        bar = ttk.Frame(self.root, padding=8)
        bar.grid(row=3, column=0, sticky="ew")
        ttk.Button(bar, text="Удалить выбранный", command=self.on_delete).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Статистика по категориям",
                   command=self.show_category_stats).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Очистить все данные", command=self.on_clear_all).pack(side="right")

    # ----------------------------------------------------------------- форма
    def read_form(self):
        return parse_expense(self.var_name.get(), self.var_amount.get(),
                             self.var_category.get(), self.var_date.get(),
                             self.var_payment.get(), self.var_note.get())

    def clear_form(self):
        self.var_name.set("")
        self.var_amount.set("")
        self.var_category.set("")
        self.var_date.set(datetime.now().strftime(DATE_FORMAT))
        self.var_payment.set("")
        self.var_note.set("")
        self.editing_index = None
        self.form_frame.config(text="Новый расход")
        self.tree.selection_remove(self.tree.selection())

    def fill_form(self, index):
        e = self.expenses[index]
        self.var_name.set(e["name"])
        self.var_amount.set(f"{e['amount']:.2f}")
        self.var_category.set(e["category"])
        self.var_date.set(e["date"])
        self.var_payment.set(e["payment"])
        self.var_note.set(e["note"])
        self.editing_index = index
        self.form_frame.config(text=f"Редактирование расхода № {index + 1}")

    # -------------------------------------------------------------- действия
    def on_add(self):
        try:
            record = self.read_form()
        except ValueError as err:
            messagebox.showerror("Ошибка ввода", str(err))
            return
        self.expenses.append(record)
        self.save_data()
        self.clear_form()
        self.refresh_all(warn=True)

    def on_select(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            return
        index = int(selection[0])
        if 0 <= index < len(self.expenses):
            self.fill_form(index)

    def on_update(self):
        index = self.editing_index
        if index is None or not (0 <= index < len(self.expenses)):
            messagebox.showerror("Ошибка", "Сначала выберите расход в таблице, который нужно изменить.")
            return
        try:
            record = self.read_form()
        except ValueError as err:
            messagebox.showerror("Ошибка ввода", str(err))
            return
        self.expenses[index] = record
        self.save_data()
        self.clear_form()
        self.refresh_all(warn=True)

    def on_delete(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Удаление", "Выберите расход в таблице.")
            return
        index = int(selection[0])
        if not (0 <= index < len(self.expenses)):
            return
        e = self.expenses[index]
        if not messagebox.askyesno(
                "Подтверждение удаления",
                f"Удалить расход «{e['name']}» на сумму {money(e['amount'])} {CURRENCY}?"):
            return
        del self.expenses[index]
        self.save_data()
        self.clear_form()
        self.refresh_all()

    def on_clear_all(self):
        if not messagebox.askyesno(
                "Очистка данных",
                "Удалить ВСЕ расходы и сбросить бюджет?\nЭто действие нельзя отменить."):
            return
        self.expenses = []
        self.budget = 0.0
        self.var_budget.set("")
        self.save_data()
        self.clear_form()
        self.refresh_all()

    def on_set_budget(self):
        try:
            value = parse_amount(self.var_budget.get(), "Бюджет")
            if value <= 0:
                raise ValueError("Бюджет должен быть положительным числом.")
            if value > MAX_AMOUNT:
                raise ValueError("Слишком большой бюджет.")
        except ValueError as err:
            messagebox.showerror("Ошибка ввода", str(err))
            return
        self.budget = round(value, 2)
        self.var_budget.set(f"{self.budget:.2f}")
        self.save_data()
        self.update_totals(warn=True)

    # ------------------------------------------------- поиск / фильтры / сорт.
    def apply_filters(self):
        try:
            date_from = self.parse_optional_date(self.var_f_date_from.get(), "Дата с")
            date_to = self.parse_optional_date(self.var_f_date_to.get(), "Дата по")
            amount_min = self.parse_optional_amount(self.var_f_min.get(), "Сумма от")
            amount_max = self.parse_optional_amount(self.var_f_max.get(), "Сумма до")
            if date_from and date_to and date_from > date_to:
                raise ValueError("Начальная дата не может быть позже конечной.")
            if amount_min is not None and amount_max is not None and amount_min > amount_max:
                raise ValueError("Минимальная сумма не может быть больше максимальной.")
        except ValueError as err:
            messagebox.showerror("Ошибка фильтра", str(err))
            return
        self.filters = {
            "category": self.var_f_category.get() or ALL,
            "payment": self.var_f_payment.get() or ALL,
            "date_from": date_from, "date_to": date_to,
            "amount_min": amount_min, "amount_max": amount_max,
        }
        self.refresh_table()

    @staticmethod
    def parse_optional_date(text, field):
        return parse_date(text, field) if text.strip() else None

    @staticmethod
    def parse_optional_amount(text, field):
        if not text.strip():
            return None
        value = parse_amount(text, field)
        if value < 0:
            raise ValueError(f"Поле «{field}» не может быть отрицательным.")
        return value

    def show_all(self):
        """Сбрасывает поиск и все фильтры."""
        self.filters = self.default_filters()
        self.var_f_category.set(ALL)
        self.var_f_payment.set(ALL)
        for var in (self.var_f_date_from, self.var_f_date_to, self.var_f_min, self.var_f_max):
            var.set("")
        self.var_search.set("")      # само вызовет refresh_table
        self.refresh_table()

    def get_view(self):
        """Возвращает список (индекс, запись) с учётом поиска, фильтров и сортировки."""
        query = self.var_search.get().strip().lower()
        f = self.filters
        result = []
        for index, e in enumerate(self.expenses):
            if query and query not in e["name"].lower():
                continue
            if f["category"] != ALL and e["category"] != f["category"]:
                continue
            if f["payment"] != ALL and e["payment"] != f["payment"]:
                continue
            day = to_datetime(e["date"])
            if f["date_from"] and day < f["date_from"]:
                continue
            if f["date_to"] and day > f["date_to"]:
                continue
            if f["amount_min"] is not None and e["amount"] < f["amount_min"]:
                continue
            if f["amount_max"] is not None and e["amount"] > f["amount_max"]:
                continue
            result.append((index, e))

        key = self.var_sort_key.get()
        key_funcs = {
            "Номер": lambda item: item[0],
            "Название": lambda item: item[1]["name"].lower(),
            "Сумма": lambda item: item[1]["amount"],
            "Дата": lambda item: to_datetime(item[1]["date"]),
            "Категория": lambda item: item[1]["category"].lower(),
        }
        result.sort(key=key_funcs.get(key, key_funcs["Номер"]),
                    reverse=self.var_sort_dir.get() == "По убыванию")
        return result

    # ------------------------------------------------------------ обновление
    def refresh_all(self, warn=False):
        self.refresh_table()
        self.update_totals(warn)

    def refresh_table(self):
        self.tree.delete(*self.tree.get_children())
        view = self.get_view()
        for index, e in view:
            self.tree.insert("", "end", iid=str(index),
                             values=(index + 1, e["name"], e["category"], money(e["amount"]),
                                     e["date"], e["payment"], e["note"]))
        self.stat_vars["shown"].set(f"{len(view)} из {len(self.expenses)}")

    def update_totals(self, warn=False):
        count = len(self.expenses)
        total = round(sum(e["amount"] for e in self.expenses), 2)
        self.stat_vars["count"].set(str(count))
        self.stat_vars["total"].set(f"{money(total)} {CURRENCY}")
        if count:
            biggest = max(self.expenses, key=lambda e: e["amount"])
            smallest = min(self.expenses, key=lambda e: e["amount"])
            self.stat_vars["avg"].set(f"{money(total / count)} {CURRENCY}")
            self.stat_vars["max"].set(f"{money(biggest['amount'])} {CURRENCY} — {biggest['name']}")
            self.stat_vars["min"].set(f"{money(smallest['amount'])} {CURRENCY} — {smallest['name']}")
        else:
            for key in ("avg", "max", "min"):
                self.stat_vars[key].set("—")

        if self.budget > 0:
            remain = round(self.budget - total, 2)
            if remain < 0:
                self.var_remain.set(f"{money(remain)} {CURRENCY} (бюджет превышен!)")
                self.remain_label.configure(foreground="red")
                if warn:
                    messagebox.showwarning(
                        "Бюджет превышен",
                        f"Расходы ({money(total)} {CURRENCY}) превысили бюджет "
                        f"({money(self.budget)} {CURRENCY}) на {money(-remain)} {CURRENCY}.")
            else:
                self.var_remain.set(f"{money(remain)} {CURRENCY}")
                self.remain_label.configure(foreground="dark green")
        else:
            self.var_remain.set("бюджет не задан")
            self.remain_label.configure(foreground="gray")

    # ------------------------------------------------ статистика по категориям
    def show_category_stats(self):
        window = tk.Toplevel(self.root)
        window.title("Статистика по категориям")
        window.geometry("460x340")
        window.minsize(380, 280)
        window.transient(self.root)

        tree = ttk.Treeview(window, columns=("category", "sum", "percent"),
                            show="headings", height=10)
        tree.heading("category", text="Категория")
        tree.heading("sum", text=f"Сумма ({CURRENCY})")
        tree.heading("percent", text="Доля, %")
        tree.column("category", width=190, anchor="w")
        tree.column("sum", width=130, anchor="e")
        tree.column("percent", width=80, anchor="e")
        tree.pack(fill="both", expand=True, padx=8, pady=8)

        total = sum(e["amount"] for e in self.expenses)
        for category in CATEGORIES:
            part = sum(e["amount"] for e in self.expenses if e["category"] == category)
            percent = part / total * 100 if total else 0.0
            tree.insert("", "end", values=(category, money(part), f"{percent:.1f}"))
        tree.insert("", "end", values=("ИТОГО", money(total), "100.0" if total else "0.0"))

        ttk.Button(window, text="Закрыть", command=window.destroy).pack(pady=(0, 8))

    # ---------------------------------------------------------- работа с файлом
    def save_data(self):
        """Сохраняет бюджет и расходы в CSV. Возвращает True при успехе."""
        tmp_path = DATA_FILE + ".tmp"
        try:
            with open(tmp_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["budget", f"{self.budget:.2f}"])
                writer.writerow(CSV_HEADER)
                for e in self.expenses:
                    writer.writerow([e["name"], e["category"], f"{e['amount']:.2f}",
                                     e["date"], e["payment"], e["note"]])
            os.replace(tmp_path, DATA_FILE)
            return True
        except OSError as err:
            messagebox.showerror("Ошибка сохранения",
                                 f"Не удалось сохранить данные в файл:\n{DATA_FILE}\n\n{err}")
            return False

    def load_data(self):
        """Загружает данные при запуске; устойчива к отсутствию и порче файла."""
        self.expenses = []
        self.budget = 0.0
        if not os.path.exists(DATA_FILE):
            return  # первый запуск — файла ещё нет

        try:
            with open(DATA_FILE, newline="", encoding="utf-8-sig") as f:
                rows = list(csv.reader(f, delimiter=";"))
        except (OSError, UnicodeDecodeError, csv.Error) as err:
            self.backup_broken_file()
            messagebox.showerror(
                "Ошибка загрузки",
                f"Файл данных повреждён или недоступен:\n{err}\n\n"
                "Приложение запущено с пустыми данными. "
                "Копия старого файла сохранена с расширением .bak (если возможно).")
            return

        skipped = 0
        if rows and rows[0] and rows[0][0] == "budget":
            try:
                value = parse_amount(rows[0][1], "Бюджет")
                self.budget = round(value, 2) if 0 < value <= MAX_AMOUNT else 0.0
            except (IndexError, ValueError):
                skipped += 1
            rows = rows[1:]
        if rows and [c.strip() for c in rows[0]] == CSV_HEADER:
            rows = rows[1:]

        for row in rows:
            if not row:
                continue  # пустая строка
            try:
                if len(row) != len(CSV_HEADER):
                    raise ValueError("неверное число столбцов")
                name, category, amount, date, payment, note = row
                self.expenses.append(
                    parse_expense(name, amount, category, date, payment, note))
            except ValueError:
                skipped += 1

        if skipped:
            self.backup_broken_file()
            messagebox.showwarning(
                "Данные загружены частично",
                f"Пропущено повреждённых строк: {skipped}.\n"
                "Копия исходного файла сохранена с расширением .bak.")

    @staticmethod
    def backup_broken_file():
        try:
            shutil.copyfile(DATA_FILE, DATA_FILE + ".bak")
        except OSError:
            pass


def main():
    root = tk.Tk()
    ExpenseApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
