#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Прокат автомобилей — графическое приложение на Tkinter.

Файлы данных (cars.csv и orders.csv) создаются рядом со скриптом и
загружаются автоматически при запуске.

Допущения расчёта:
  * цена услуг «за сутки» умножается на число дней, «Доставка» — разовая;
  * скидка (5 % от 7 дней, 10 % от 14, 15 % от 30) считается от суммы
    «основная стоимость + услуги»;
  * штраф за просрочку = дни просрочки × 150 % суточной цены автомобиля
    и добавляется к итоговой сумме заказа.
"""

import csv
import os
import re
import shutil
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import messagebox, simpledialog, ttk

# --------------------------------------------------------------------------
# Константы
# --------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CARS_FILE = os.path.join(BASE_DIR, "cars.csv")
ORDERS_FILE = os.path.join(BASE_DIR, "orders.csv")

DATE_FMT = "%d.%m.%Y"
CLASSES = ["Эконом", "Комфорт", "Бизнес", "Внедорожник"]
TRANSMISSIONS = ["Автомат", "Механика"]

FREE, RENTED = "Свободен", "Арендован"
ACTIVE, DONE, CANCELLED = "Активен", "Завершён", "Отменён"

PENALTY_RATE = 1.5          # 150 % суточной стоимости за каждый день просрочки
MIN_AGE, MIN_EXPERIENCE = 21, 2

# (название, цена в ₸, True — за каждые сутки / False — разово)
SERVICES = [
    ("Детское кресло", 300, True),
    ("Навигатор", 500, True),
    ("Дополнительный водитель", 1000, True),
    ("Расширенная страховка", 2000, True),
    ("Доставка автомобиля по адресу", 5000, False),
]

CAR_FIELDS = ["brand", "model", "plate", "year", "color",
              "car_class", "transmission", "price", "status"]
ORDER_FIELDS = ["id", "client", "iin", "phone", "license", "age", "exp",
                "brand", "model", "plate", "car_class", "start", "end", "days",
                "price", "services", "base", "services_sum", "discount_pct",
                "discount_sum", "total", "status", "actual_return",
                "overdue_days", "penalty"]

DEFAULT_CARS = [
    ("Toyota", "Corolla", "101AAA01", 2020, "Серебристый", "Эконом", "Автомат", 17000),
    ("Toyota", "Camry", "202BBB01", 2021, "Белый", "Комфорт", "Автомат", 25000),
    ("Toyota", "Land Cruiser Prado", "303CCC01", 2022, "Чёрный", "Внедорожник", "Автомат", 45000),
    ("Hyundai", "Accent", "404DDD02", 2019, "Синий", "Эконом", "Механика", 14000),
    ("Hyundai", "Elantra", "505EEE02", 2022, "Серый", "Комфорт", "Автомат", 21000),
    ("Hyundai", "Tucson", "606FFF02", 2021, "Красный", "Внедорожник", "Автомат", 32000),
    ("Kia", "Rio", "707GGG01", 2020, "Белый", "Эконом", "Механика", 14500),
    ("Kia", "K5", "808HHH01", 2022, "Чёрный", "Комфорт", "Автомат", 24000),
    ("Kia", "Sportage", "909III02", 2021, "Зелёный", "Внедорожник", "Автомат", 30000),
    ("Skoda", "Octavia", "111JJJ01", 2020, "Серый", "Комфорт", "Механика", 19000),
    ("BMW", "5 Series", "222KKK01", 2021, "Чёрный", "Бизнес", "Автомат", 55000),
    ("Mercedes-Benz", "E-Class", "333LLL01", 2022, "Белый", "Бизнес", "Автомат", 62000),
    ("Lexus", "RX 350", "444MMM01", 2021, "Серебристый", "Бизнес", "Автомат", 58000),
]


# --------------------------------------------------------------------------
# Вспомогательные функции
# --------------------------------------------------------------------------
def parse_date(text):
    """Преобразует строку ДД.ММ.ГГГГ в date; при ошибке возвращает None."""
    try:
        return datetime.strptime(text.strip(), DATE_FMT).date()
    except (ValueError, AttributeError):
        return None


def fmt_date(d):
    return d.strftime(DATE_FMT)


def to_int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def money(value):
    return f"{to_int(value):,}".replace(",", " ") + " ₸"


def check_dates(start_text, end_text, check_past=True):
    """Возвращает (start, end, days, error). error == '' если всё верно."""
    try:
        start = datetime.strptime(start_text.strip(), DATE_FMT).date()
    except ValueError:
        return None, None, 0, "Дата начала: неверный формат (ДД.ММ.ГГГГ)."
    try:
        end = datetime.strptime(end_text.strip(), DATE_FMT).date()
    except ValueError:
        return start, None, 0, "Дата возврата: неверный формат (ДД.ММ.ГГГГ)."
    if check_past and start < date.today():
        return start, end, 0, "Дата начала не может быть в прошлом."
    if end <= start:
        return start, end, 0, "Дата возврата должна быть позже даты начала."
    return start, end, (end - start).days, ""


def discount_percent(days):
    if days >= 30:
        return 15
    if days >= 14:
        return 10
    if days >= 7:
        return 5
    return 0


def calc_cost(days, price, service_names):
    base = days * price
    services = sum(cost * (days if per_day else 1)
                   for name, cost, per_day in SERVICES if name in service_names)
    pct = discount_percent(days)
    discount = round((base + services) * pct / 100)
    return {"base": base, "services": services, "pct": pct,
            "discount": discount, "total": base + services - discount}


def read_csv(path, fields):
    """Читает CSV. Возвращает (строки, ошибка|None)."""
    if not os.path.exists(path):
        return [], None
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            header = reader.fieldnames or []
            if not {"plate"}.issubset(header) and not {"id"}.issubset(header):
                raise ValueError("неверный заголовок файла")
            rows = [{k: (r.get(k) or "") for k in fields} for r in reader]
        return rows, None
    except (OSError, csv.Error, UnicodeDecodeError, ValueError) as exc:
        return [], exc


def write_csv(path, fields, rows):
    """Безопасная запись: временный файл + резервная копия + замена."""
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")
    os.replace(tmp, path)


def make_tree(parent, columns, height=10):
    """Treeview с вертикальной и горизонтальной полосами прокрутки.
    columns: список (id, заголовок, ширина, выравнивание)."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns],
                        show="headings", selectmode="browse", height=height)
    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
    for cid, title, width, anchor in columns:
        tree.heading(cid, text=title)
        tree.column(cid, width=width, minwidth=50, anchor=anchor, stretch=False)
    tree.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    hsb.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return frame, tree


# --------------------------------------------------------------------------
# Приложение
# --------------------------------------------------------------------------
class RentalApp:
    def __init__(self, root):
        self.root = root
        root.title("Прокат автомобилей")
        root.geometry("1000x680")
        root.minsize(850, 600)
        try:
            ttk.Style().theme_use("clam")
        except tk.TclError:
            pass
        ttk.Style().configure("Treeview", rowheight=24)
        ttk.Style().configure("Big.TLabel", font=("TkDefaultFont", 11, "bold"))

        self.cars, self.orders = [], []
        self.plate_map = {}
        self.load_data()
        self.build_ui()
        self.refresh_catalog()
        self.refresh_orders()
        self.refresh_brand_lists()
        self.recalc()
        root.after(300, self.warn_overdue_on_start)

    # ------------------------------------------------------------ данные
    def load_data(self):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        cars, err = read_csv(CARS_FILE, CAR_FIELDS)
        if err:
            shutil.copy2(CARS_FILE, f"{CARS_FILE}.corrupt-{stamp}")
            messagebox.showerror(
                "Ошибка чтения",
                f"Не удалось прочитать cars.csv ({err}).\n"
                "Повреждённый файл сохранён копией, загружен стандартный каталог.")
        if not cars:
            cars = [dict(zip(CAR_FIELDS, (b, m, p, str(y), c, cl, tr, str(pr), FREE)))
                    for b, m, p, y, c, cl, tr, pr in DEFAULT_CARS]
            self.cars = cars
            self.save_cars()
        else:
            self.cars = cars

        orders, err = read_csv(ORDERS_FILE, ORDER_FIELDS)
        if err:
            shutil.copy2(ORDERS_FILE, f"{ORDERS_FILE}.corrupt-{stamp}")
            messagebox.showerror(
                "Ошибка чтения",
                f"Не удалось прочитать orders.csv ({err}).\n"
                "Повреждённый файл сохранён копией рядом с оригиналом.")
        self.orders = orders

    def save_cars(self):
        try:
            write_csv(CARS_FILE, CAR_FIELDS, self.cars)
            return True
        except OSError as exc:
            messagebox.showerror("Ошибка записи", f"Не удалось сохранить cars.csv:\n{exc}")
            return False

    def save_orders(self):
        try:
            write_csv(ORDERS_FILE, ORDER_FIELDS, self.orders)
            return True
        except OSError as exc:
            messagebox.showerror("Ошибка записи", f"Не удалось сохранить orders.csv:\n{exc}")
            return False

    def save_all(self):
        ok_cars = self.save_cars()
        ok_orders = self.save_orders()
        return ok_cars and ok_orders

    def find_car(self, plate):
        return next((c for c in self.cars if c["plate"] == plate), None)

    def next_order_id(self):
        return max((to_int(o["id"]) for o in self.orders), default=0) + 1

    # ---------------------------------------------------------- интерфейс
    def build_ui(self):
        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=6, pady=6)
        self.tab_new = ttk.Frame(self.nb, padding=6)
        self.tab_catalog = ttk.Frame(self.nb, padding=6)
        self.tab_orders = ttk.Frame(self.nb, padding=6)
        self.nb.add(self.tab_new, text="Новая аренда")
        self.nb.add(self.tab_catalog, text="Каталог автомобилей")
        self.nb.add(self.tab_orders, text="Заказы")
        self.build_new_tab()
        self.build_catalog_tab()
        self.build_orders_tab()

    # ----- вкладка «Новая аренда»
    def build_new_tab(self):
        t = self.tab_new
        t.columnconfigure(0, weight=1, uniform="c")
        t.columnconfigure(1, weight=1, uniform="c")

        # --- Клиент
        client = ttk.LabelFrame(t, text=" Клиент ", padding=8)
        client.grid(row=0, column=0, sticky="nsew", padx=(0, 4), pady=(0, 4))
        client.columnconfigure(1, weight=1)
        self.v_name, self.v_iin, self.v_phone = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.v_license, self.v_age, self.v_exp = tk.StringVar(), tk.StringVar(), tk.StringVar()
        rows = [("Ф. И. О.:", self.v_name), ("ИИН (12 цифр):", self.v_iin),
                ("Телефон:", self.v_phone), ("№ вод. удостоверения:", self.v_license),
                ("Возраст:", self.v_age), ("Водительский стаж (лет):", self.v_exp)]
        self.client_entries = []
        for i, (label, var) in enumerate(rows):
            ttk.Label(client, text=label).grid(row=i, column=0, sticky="w", pady=3)
            e = ttk.Entry(client, textvariable=var)
            e.grid(row=i, column=1, sticky="ew", padx=(8, 0), pady=3)
            self.client_entries.append(e)
        # ИИН — только цифры, не более 12
        vcmd = (self.root.register(lambda s: s == "" or (s.isascii() and s.isdigit() and len(s) <= 12)), "%P")
        self.client_entries[1].configure(validate="key", validatecommand=vcmd)

        # --- Срок аренды
        term = ttk.LabelFrame(t, text=" Срок аренды ", padding=8)
        term.grid(row=1, column=0, sticky="nsew", padx=(0, 4), pady=(0, 4))
        term.columnconfigure(1, weight=1)
        self.v_start = tk.StringVar(value=fmt_date(date.today()))
        self.v_end = tk.StringVar(value=fmt_date(date.today() + timedelta(days=1)))
        ttk.Label(term, text="Дата начала:").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(term, textvariable=self.v_start, width=14).grid(row=0, column=1, sticky="w", padx=8)
        ttk.Label(term, text="Дата возврата:").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Entry(term, textvariable=self.v_end, width=14).grid(row=1, column=1, sticky="w", padx=8)
        ttk.Label(term, text="формат ДД.ММ.ГГГГ", foreground="gray").grid(row=0, column=2, rowspan=2, padx=4)
        self.l_days = ttk.Label(term, text="Дней аренды: —", style="Big.TLabel")
        self.l_days.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.l_date_err = ttk.Label(term, text="", foreground="#c0392b")
        self.l_date_err.grid(row=3, column=0, columnspan=3, sticky="w")
        self.v_start.trace_add("write", self.recalc)
        self.v_end.trace_add("write", self.recalc)

        # --- Автомобиль
        car = ttk.LabelFrame(t, text=" Автомобиль ", padding=8)
        car.grid(row=0, column=1, sticky="nsew", padx=(4, 0), pady=(0, 4))
        car.columnconfigure(1, weight=1)
        self.v_brand, self.v_model = tk.StringVar(), tk.StringVar()
        self.v_class, self.v_trans = tk.StringVar(value="Любой"), tk.StringVar(value="Любая")
        self.v_plate = tk.StringVar()
        self.cb_brand = ttk.Combobox(car, textvariable=self.v_brand, state="readonly")
        self.cb_model = ttk.Combobox(car, textvariable=self.v_model, state="readonly")
        self.cb_class = ttk.Combobox(car, textvariable=self.v_class, state="readonly",
                                     values=["Любой"] + CLASSES)
        self.cb_trans = ttk.Combobox(car, textvariable=self.v_trans, state="readonly",
                                     values=["Любая"] + TRANSMISSIONS)
        self.cb_plate = ttk.Combobox(car, textvariable=self.v_plate, state="readonly")
        for i, (label, cb) in enumerate([("Марка:", self.cb_brand), ("Модель:", self.cb_model),
                                         ("Класс:", self.cb_class), ("Коробка передач:", self.cb_trans),
                                         ("Автомобиль (госномер):", self.cb_plate)]):
            ttk.Label(car, text=label).grid(row=i, column=0, sticky="w", pady=3)
            cb.grid(row=i, column=1, sticky="ew", padx=(8, 0), pady=3)
        self.cb_brand.bind("<<ComboboxSelected>>", self.on_brand_selected)
        self.cb_model.bind("<<ComboboxSelected>>", lambda e: self.refresh_plates())
        self.cb_class.bind("<<ComboboxSelected>>", lambda e: self.refresh_plates())
        self.cb_trans.bind("<<ComboboxSelected>>", lambda e: self.refresh_plates())
        self.cb_plate.bind("<<ComboboxSelected>>", lambda e: self.recalc())
        self.l_car_info = ttk.Label(car, text="Автомобиль не выбран", foreground="gray", wraplength=330)
        self.l_car_info.grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))

        # --- Дополнительные услуги
        svc = ttk.LabelFrame(t, text=" Дополнительные услуги ", padding=8)
        svc.grid(row=1, column=1, sticky="nsew", padx=(4, 0), pady=(0, 4))
        self.service_vars = {}
        for name, cost, per_day in SERVICES:
            var = tk.BooleanVar()
            self.service_vars[name] = var
            suffix = "в сутки" if per_day else "разово"
            ttk.Checkbutton(svc, text=f"{name} — {money(cost)} {suffix}",
                            variable=var, command=self.recalc).pack(anchor="w", pady=2)

        # --- Расчёт
        calc = ttk.LabelFrame(t, text=" Расчёт стоимости ", padding=8)
        calc.grid(row=2, column=0, columnspan=2, sticky="nsew")
        calc.columnconfigure(1, weight=1)
        calc.columnconfigure(3, weight=1)
        self.calc_labels = {}
        items = [("price", "Цена за сутки:"), ("services", "Дополнительные услуги:"),
                 ("base", "Основная стоимость:"), ("discount", "Скидка:")]
        for i, (key, label) in enumerate(items):
            ttk.Label(calc, text=label).grid(row=i % 2, column=(i // 2) * 2, sticky="w", padx=(0, 6), pady=2)
            lbl = ttk.Label(calc, text="—")
            lbl.grid(row=i % 2, column=(i // 2) * 2 + 1, sticky="w", pady=2)
            self.calc_labels[key] = lbl
        ttk.Label(calc, text="ИТОГО:", style="Big.TLabel").grid(row=0, column=4, sticky="e", padx=(20, 6))
        self.l_total = ttk.Label(calc, text="—", style="Big.TLabel", foreground="#1e8449")
        self.l_total.grid(row=0, column=5, sticky="w")
        btns = ttk.Frame(calc)
        btns.grid(row=1, column=4, columnspan=2, sticky="e", pady=(4, 0))
        ttk.Button(btns, text="Очистить форму", command=self.clear_form).pack(side="left", padx=4)
        ttk.Button(btns, text="Оформить аренду", command=self.create_order).pack(side="left", padx=4)

    # ----- вкладка «Каталог»
    def build_catalog_tab(self):
        cols = [("brand", "Марка", 120, "w"), ("model", "Модель", 150, "w"),
                ("plate", "Госномер", 100, "center"), ("year", "Год", 60, "center"),
                ("color", "Цвет", 110, "w"), ("car_class", "Класс", 110, "w"),
                ("transmission", "КПП", 90, "w"), ("price", "Цена за сутки", 110, "e"),
                ("status", "Статус", 100, "center")]
        top = ttk.Label(self.tab_catalog,
                        text="Двойной щелчок по свободному автомобилю — выбрать его для аренды.")
        top.pack(anchor="w", pady=(0, 4))
        frame, self.cat_tree = make_tree(self.tab_catalog, cols)
        frame.pack(fill="both", expand=True)
        self.cat_tree.tag_configure("free", foreground="#1e8449")
        self.cat_tree.tag_configure("rented", foreground="#7f8c8d")
        self.cat_tree.bind("<Double-1>", self.catalog_pick)
        ttk.Button(self.tab_catalog, text="Выбрать для аренды",
                   command=self.catalog_pick).pack(anchor="e", pady=(6, 0))

    # ----- вкладка «Заказы»
    def build_orders_tab(self):
        flt = ttk.LabelFrame(self.tab_orders, text=" Поиск и фильтры ", padding=6)
        flt.pack(fill="x", pady=(0, 6))
        self.v_search = tk.StringVar()
        self.v_f_brand, self.v_f_class = tk.StringVar(value="Все"), tk.StringVar(value="Все")
        self.v_f_status = tk.StringVar(value="Все")
        ttk.Label(flt, text="Ф. И. О. / госномер:").grid(row=0, column=0, sticky="w")
        ttk.Entry(flt, textvariable=self.v_search, width=22).grid(row=0, column=1, padx=(4, 10))
        ttk.Label(flt, text="Марка:").grid(row=0, column=2, sticky="w")
        self.cb_f_brand = ttk.Combobox(flt, textvariable=self.v_f_brand, state="readonly", width=13)
        self.cb_f_brand.grid(row=0, column=3, padx=(4, 10))
        ttk.Label(flt, text="Класс:").grid(row=0, column=4, sticky="w")
        ttk.Combobox(flt, textvariable=self.v_f_class, state="readonly", width=12,
                     values=["Все"] + CLASSES).grid(row=0, column=5, padx=(4, 10))
        ttk.Label(flt, text="Статус:").grid(row=0, column=6, sticky="w")
        ttk.Combobox(flt, textvariable=self.v_f_status, state="readonly", width=10,
                     values=["Все", ACTIVE, DONE, CANCELLED]).grid(row=0, column=7, padx=(4, 10))
        ttk.Button(flt, text="Показать все", command=self.reset_filters).grid(row=0, column=8)
        self.v_search.trace_add("write", lambda *_: self.refresh_orders())
        for var in (self.v_f_brand, self.v_f_class, self.v_f_status):
            var.trace_add("write", lambda *_: self.refresh_orders())

        cols = [("client", "Клиент", 180, "w"), ("car", "Автомобиль", 170, "w"),
                ("plate", "Госномер", 100, "center"), ("start", "Дата начала", 95, "center"),
                ("end", "Дата возврата", 105, "center"), ("days", "Дней", 55, "center"),
                ("total", "Сумма", 110, "e"), ("status", "Статус", 190, "w")]
        frame, self.ord_tree = make_tree(self.tab_orders, cols)
        frame.pack(fill="both", expand=True)
        self.ord_tree.tag_configure("overdue", foreground="#c0392b")
        self.ord_tree.tag_configure("done", foreground="#7f8c8d")
        self.ord_tree.bind("<Double-1>", lambda e: self.show_details())

        bar = ttk.Frame(self.tab_orders)
        bar.pack(fill="x", pady=(6, 0))
        self.l_orders_info = ttk.Label(bar, text="")
        self.l_orders_info.pack(side="left")
        for text, cmd in [("Удалить", self.delete_order), ("Отменить аренду", self.cancel_order),
                          ("Изменить", self.edit_order), ("Подробности", self.show_details),
                          ("Оформить возврат", self.return_car)]:
            ttk.Button(bar, text=text, command=cmd).pack(side="right", padx=3)

    # -------------------------------------------------- выбор автомобиля
    def refresh_brand_lists(self):
        brands = sorted({c["brand"] for c in self.cars})
        self.cb_brand["values"] = brands
        self.cb_f_brand["values"] = ["Все"] + brands
        self.refresh_models()
        self.refresh_plates()

    def refresh_models(self):
        brand = self.v_brand.get()
        models = sorted({c["model"] for c in self.cars if not brand or c["brand"] == brand})
        self.cb_model["values"] = models

    def on_brand_selected(self, _event=None):
        self.v_model.set("")
        self.refresh_models()
        self.refresh_plates()

    def matching_cars(self):
        brand, model = self.v_brand.get(), self.v_model.get()
        cls, trans = self.v_class.get(), self.v_trans.get()
        return [c for c in self.cars
                if (not brand or c["brand"] == brand)
                and (not model or c["model"] == model)
                and (cls in ("", "Любой") or c["car_class"] == cls)
                and (trans in ("", "Любая") or c["transmission"] == trans)]

    def plate_text(self, c):
        return f'{c["plate"]} · {c["brand"]} {c["model"]} · {c["color"]} · {c["status"]}'

    def refresh_plates(self):
        cars = self.matching_cars()
        self.plate_map = {self.plate_text(c): c for c in cars}
        self.cb_plate["values"] = list(self.plate_map)
        if self.v_plate.get() not in self.plate_map:
            self.v_plate.set("")
        self.recalc()

    def selected_car(self):
        return self.plate_map.get(self.v_plate.get())

    def select_car(self, car):
        """Заполняет форму выбранным автомобилем (из каталога)."""
        self.v_brand.set(car["brand"])
        self.refresh_models()
        self.v_model.set(car["model"])
        self.v_class.set(car["car_class"])
        self.v_trans.set(car["transmission"])
        self.refresh_plates()
        self.v_plate.set(self.plate_text(car))
        self.recalc()

    def catalog_pick(self, _event=None):
        sel = self.cat_tree.selection()
        if not sel:
            messagebox.showwarning("Каталог", "Выберите автомобиль в таблице.")
            return
        car = self.find_car(sel[0])
        if car["status"] != FREE:
            messagebox.showerror("Каталог", "Этот автомобиль уже арендован.")
            return
        self.select_car(car)
        self.nb.select(self.tab_new)

    # ------------------------------------------------------------ расчёт
    def chosen_services(self):
        return [n for n, v in self.service_vars.items() if v.get()]

    def recalc(self, *_):
        if not hasattr(self, "l_total"):
            return
        start, end, days, err = check_dates(self.v_start.get(), self.v_end.get())
        self.l_date_err.config(text=err)
        self.l_days.config(text=f"Дней аренды: {days}" if days else "Дней аренды: —")
        car = self.selected_car()
        if car:
            self.l_car_info.config(
                text=f'{car["brand"]} {car["model"]}, {car["year"]}, {car["color"]}; '
                     f'{car["car_class"]}, {car["transmission"]}; '
                     f'{money(car["price"])}/сутки; статус: {car["status"]}',
                foreground="#1e8449" if car["status"] == FREE else "#c0392b")
        else:
            self.l_car_info.config(text="Автомобиль не выбран", foreground="gray")
        price = to_int(car["price"]) if car else 0
        if car and days:
            r = calc_cost(days, price, self.chosen_services())
            self.calc_labels["price"].config(text=money(price))
            self.calc_labels["base"].config(text=f'{money(r["base"])} ({days} дн.)')
            self.calc_labels["services"].config(text=money(r["services"]))
            self.calc_labels["discount"].config(text=f'−{money(r["discount"])} ({r["pct"]} %)')
            self.l_total.config(text=money(r["total"]))
        else:
            for lbl in self.calc_labels.values():
                lbl.config(text="—")
            if car:
                self.calc_labels["price"].config(text=money(price))
            self.l_total.config(text="—")

    # ------------------------------------------------ оформление аренды
    def validate_form(self):
        errors = []
        name = self.v_name.get().strip()
        iin, phone = self.v_iin.get().strip(), self.v_phone.get().strip()
        lic = self.v_license.get().strip()
        if not name:
            errors.append("Введите Ф. И. О. клиента.")
        elif any(ch.isdigit() for ch in name):
            errors.append("Ф. И. О. не должно содержать цифр.")
        if not iin:
            errors.append("Введите ИИН.")
        elif not re.fullmatch(r"[0-9]{12}", iin):
            errors.append("ИИН должен содержать ровно 12 цифр.")
        if not phone:
            errors.append("Введите номер телефона.")
        elif not re.fullmatch(r"[+\d\s()\-]+", phone) or not 10 <= len(re.sub(r"\D", "", phone)) <= 15:
            errors.append("Номер телефона указан неверно (10–15 цифр).")
        if not lic:
            errors.append("Введите номер водительского удостоверения.")
        elif len(lic) < 5:
            errors.append("Номер водительского удостоверения слишком короткий.")

        age = exp = None
        try:
            age = int(self.v_age.get().strip())
        except ValueError:
            errors.append("Возраст должен быть целым числом." if self.v_age.get().strip()
                          else "Введите возраст клиента.")
        try:
            exp = int(self.v_exp.get().strip())
        except ValueError:
            errors.append("Водительский стаж должен быть целым числом." if self.v_exp.get().strip()
                          else "Введите водительский стаж.")
        if age is not None:
            if age < MIN_AGE:
                errors.append(f"Клиент должен быть не младше {MIN_AGE} лет.")
            elif age > 100:
                errors.append("Возраст указан неверно.")
        if exp is not None:
            if exp < MIN_EXPERIENCE:
                errors.append(f"Водительский стаж должен быть не менее {MIN_EXPERIENCE} лет.")
            elif age is not None and exp > age:
                errors.append("Стаж не может превышать возраст клиента.")

        car = self.selected_car()
        if not car:
            errors.append("Выберите автомобиль.")
        elif car["status"] != FREE:
            errors.append("Выбранный автомобиль уже арендован.")

        start, end, days, date_err = check_dates(self.v_start.get(), self.v_end.get())
        if date_err:
            errors.append(date_err)
        return errors, (name, iin, phone, lic, age, exp, car, start, end, days)

    def create_order(self):
        errors, data = self.validate_form()
        if errors:
            messagebox.showerror("Ошибка в данных", "\n".join(f"• {e}" for e in errors))
            return
        name, iin, phone, lic, age, exp, car, start, end, days = data
        price = to_int(car["price"])
        names = self.chosen_services()
        r = calc_cost(days, price, names)
        order = {
            "id": str(self.next_order_id()), "client": name, "iin": iin, "phone": phone,
            "license": lic, "age": str(age), "exp": str(exp), "brand": car["brand"],
            "model": car["model"], "plate": car["plate"], "car_class": car["car_class"],
            "start": fmt_date(start), "end": fmt_date(end), "days": str(days),
            "price": str(price), "services": "; ".join(names), "base": str(r["base"]),
            "services_sum": str(r["services"]), "discount_pct": str(r["pct"]),
            "discount_sum": str(r["discount"]), "total": str(r["total"]),
            "status": ACTIVE, "actual_return": "", "overdue_days": "0", "penalty": "0",
        }
        self.orders.append(order)
        car["status"] = RENTED
        self.save_all()
        self.refresh_catalog()
        self.refresh_orders()
        self.refresh_plates()
        messagebox.showinfo(
            "Аренда оформлена",
            f"Заказ № {order['id']} оформлен.\n{name}\n{car['brand']} {car['model']} ({car['plate']})\n"
            f"{order['start']} — {order['end']} ({days} дн.)\nИтого: {money(r['total'])}")
        self.clear_form()

    def clear_form(self):
        for var in (self.v_name, self.v_iin, self.v_phone, self.v_license, self.v_age, self.v_exp,
                    self.v_brand, self.v_model, self.v_plate):
            var.set("")
        self.v_class.set("Любой")
        self.v_trans.set("Любая")
        self.v_start.set(fmt_date(date.today()))
        self.v_end.set(fmt_date(date.today() + timedelta(days=1)))
        for var in self.service_vars.values():
            var.set(False)
        self.refresh_models()
        self.refresh_plates()

    # ------------------------------------------------------------ таблицы
    def refresh_catalog(self):
        self.cat_tree.delete(*self.cat_tree.get_children())
        for c in self.cars:
            self.cat_tree.insert("", "end", iid=c["plate"], tags=("free" if c["status"] == FREE else "rented",),
                                 values=(c["brand"], c["model"], c["plate"], c["year"], c["color"],
                                         c["car_class"], c["transmission"], money(c["price"]), c["status"]))

    def order_overdue_days(self, o):
        end = parse_date(o["end"])
        if o["status"] == ACTIVE and end and date.today() > end:
            return (date.today() - end).days
        return 0

    def refresh_orders(self):
        if not hasattr(self, "ord_tree"):
            return
        q = self.v_search.get().strip().lower()
        brand, cls, status = self.v_f_brand.get(), self.v_f_class.get(), self.v_f_status.get()
        self.ord_tree.delete(*self.ord_tree.get_children())
        shown = overdue_total = 0
        for o in self.orders:
            if q and q not in o["client"].lower() and q not in o["plate"].lower():
                continue
            if brand not in ("", "Все") and o["brand"] != brand:
                continue
            if cls not in ("", "Все") and o["car_class"] != cls:
                continue
            if status not in ("", "Все") and o["status"] != status:
                continue
            od = self.order_overdue_days(o)
            tags = ()
            text = o["status"]
            if od:
                tags, text = ("overdue",), f"{ACTIVE} · просрочка {od} дн."
                overdue_total += 1
            elif o["status"] != ACTIVE:
                tags = ("done",)
            total = to_int(o["total"]) + to_int(o["penalty"])
            self.ord_tree.insert("", "end", iid=o["id"], tags=tags,
                                 values=(o["client"], f'{o["brand"]} {o["model"]}', o["plate"],
                                         o["start"], o["end"], o["days"], money(total), text))
            shown += 1
        info = f"Записей: {shown} из {len(self.orders)}"
        if overdue_total:
            info += f"   ⚠ просроченных: {overdue_total}"
        self.l_orders_info.config(text=info)

    def reset_filters(self):
        self.v_search.set("")
        self.v_f_brand.set("Все")
        self.v_f_class.set("Все")
        self.v_f_status.set("Все")

    def selected_order(self):
        sel = self.ord_tree.selection()
        if not sel:
            messagebox.showwarning("Заказы", "Выберите заказ в таблице.")
            return None
        return next((o for o in self.orders if o["id"] == sel[0]), None)

    def warn_overdue_on_start(self):
        late = [(o, self.order_overdue_days(o)) for o in self.orders if self.order_overdue_days(o)]
        if late:
            lines = [f'• {o["client"]}, {o["plate"]} — просрочка {d} дн.' for o, d in late[:10]]
            messagebox.showwarning("Просрочка аренды",
                                   "Есть автомобили, не возвращённые в срок:\n" + "\n".join(lines))

    # ------------------------------------------------------------ возврат
    def return_car(self):
        o = self.selected_order()
        if not o:
            return
        if o["status"] == DONE:
            messagebox.showerror("Возврат", "Возврат по этому заказу уже оформлен.")
            return
        if o["status"] == CANCELLED:
            messagebox.showerror("Возврат", "Аренда отменена — возврат невозможен.")
            return
        text = simpledialog.askstring(
            "Возврат автомобиля", "Фактическая дата возврата (ДД.ММ.ГГГГ):",
            initialvalue=fmt_date(date.today()), parent=self.root)
        if text is None:
            return
        actual, start, end = parse_date(text), parse_date(o["start"]), parse_date(o["end"])
        if actual is None:
            messagebox.showerror("Возврат", "Неверный формат даты. Используйте ДД.ММ.ГГГГ.")
            return
        if actual < start:
            messagebox.showerror("Возврат", "Дата возврата не может быть раньше даты начала аренды.")
            return
        overdue = max(0, (actual - end).days)
        price = to_int(o["price"])
        penalty = round(overdue * price * PENALTY_RATE)
        o.update(status=DONE, actual_return=fmt_date(actual),
                 overdue_days=str(overdue), penalty=str(penalty))
        car = self.find_car(o["plate"])
        if car:
            car["status"] = FREE
        self.save_all()
        self.refresh_catalog()
        self.refresh_orders()
        self.refresh_plates()
        grand = to_int(o["total"]) + penalty
        if overdue:
            messagebox.showwarning(
                "Просрочка аренды",
                f"Автомобиль возвращён с просрочкой: {overdue} дн.\n"
                f"Штраф ({int(PENALTY_RATE * 100)} % суточной цены за день): {money(penalty)}\n"
                f"Итоговая сумма с учётом штрафа: {money(grand)}")
        else:
            messagebox.showinfo("Возврат оформлен", f"Заказ № {o['id']} завершён.\nСумма: {money(grand)}")

    # -------------------------------------------------- отмена / удаление
    def cancel_order(self):
        o = self.selected_order()
        if not o:
            return
        if o["status"] != ACTIVE:
            messagebox.showerror("Отмена аренды", "Отменить можно только активный заказ.")
            return
        if not messagebox.askyesno("Отмена аренды", f"Отменить аренду клиента «{o['client']}»?"):
            return
        o["status"] = CANCELLED
        car = self.find_car(o["plate"])
        if car:
            car["status"] = FREE
        self.save_all()
        self.refresh_catalog()
        self.refresh_orders()
        self.refresh_plates()

    def delete_order(self):
        o = self.selected_order()
        if not o:
            return
        if not messagebox.askyesno("Удаление", f"Удалить заказ № {o['id']} ({o['client']})?\n"
                                               "Действие нельзя отменить."):
            return
        if o["status"] == ACTIVE:
            car = self.find_car(o["plate"])
            if car:
                car["status"] = FREE
        self.orders.remove(o)
        self.save_all()
        self.refresh_catalog()
        self.refresh_orders()
        self.refresh_plates()

    # ------------------------------------------------------------ окна
    def show_details(self):
        o = self.selected_order()
        if not o:
            return
        win = tk.Toplevel(self.root)
        win.title(f"Заказ № {o['id']}")
        win.transient(self.root)
        win.resizable(False, False)
        frm = ttk.Frame(win, padding=12)
        frm.pack(fill="both", expand=True)
        od = self.order_overdue_days(o)
        rows = [
            ("Клиент", o["client"]), ("ИИН", o["iin"]), ("Телефон", o["phone"]),
            ("Вод. удостоверение", o["license"]),
            ("Возраст / стаж", f'{o["age"]} лет / {o["exp"]} лет'),
            ("Автомобиль", f'{o["brand"]} {o["model"]} ({o["car_class"]})'),
            ("Госномер", o["plate"]), ("Срок аренды", f'{o["start"]} — {o["end"]} ({o["days"]} дн.)'),
            ("Услуги", o["services"] or "нет"),
            ("Основная стоимость", money(o["base"])), ("Услуги, сумма", money(o["services_sum"])),
            ("Скидка", f'−{money(o["discount_sum"])} ({o["discount_pct"]} %)'),
            ("Итого за аренду", money(o["total"])),
            ("Статус", o["status"] + (f" · просрочка {od} дн." if od else "")),
        ]
        if o["status"] == DONE:
            rows += [("Фактический возврат", o["actual_return"]),
                     ("Дней просрочки", o["overdue_days"]),
                     ("Штраф", money(o["penalty"])),
                     ("Всего к оплате", money(to_int(o["total"]) + to_int(o["penalty"])))]
        for i, (k, v) in enumerate(rows):
            ttk.Label(frm, text=k + ":", foreground="gray").grid(row=i, column=0, sticky="nw", pady=2)
            ttk.Label(frm, text=v, wraplength=340, justify="left").grid(row=i, column=1, sticky="w", padx=(12, 0))
        if od:
            ttk.Label(frm, foreground="#c0392b",
                      text="⚠ Срок аренды истёк — автомобиль не возвращён.").grid(
                row=len(rows), column=0, columnspan=2, pady=(8, 0), sticky="w")
        ttk.Button(frm, text="Закрыть", command=win.destroy).grid(
            row=len(rows) + 1, column=0, columnspan=2, pady=(10, 0), sticky="e")

    def edit_order(self):
        o = self.selected_order()
        if not o:
            return
        if o["status"] != ACTIVE:
            messagebox.showerror("Изменение", "Изменять можно только активные заказы.")
            return
        win = tk.Toplevel(self.root)
        win.title(f"Изменение заказа № {o['id']}")
        win.transient(self.root)
        win.grab_set()
        win.resizable(False, False)
        frm = ttk.Frame(win, padding=12)
        frm.pack(fill="both", expand=True)
        v_name, v_phone = tk.StringVar(value=o["client"]), tk.StringVar(value=o["phone"])
        v_end = tk.StringVar(value=o["end"])
        ttk.Label(frm, text="Ф. И. О.:").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(frm, textvariable=v_name, width=32).grid(row=0, column=1, pady=3, padx=(8, 0))
        ttk.Label(frm, text="Телефон:").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Entry(frm, textvariable=v_phone, width=32).grid(row=1, column=1, pady=3, padx=(8, 0))
        ttk.Label(frm, text=f'Начало: {o["start"]}').grid(row=2, column=0, sticky="w", pady=3)
        ttk.Label(frm, text="Дата возврата:").grid(row=3, column=0, sticky="w", pady=3)
        ttk.Entry(frm, textvariable=v_end, width=14).grid(row=3, column=1, sticky="w", pady=3, padx=(8, 0))
        old = set(filter(None, o["services"].split("; ")))
        svc_vars = {}
        box = ttk.LabelFrame(frm, text=" Услуги ", padding=6)
        box.grid(row=4, column=0, columnspan=2, sticky="ew", pady=6)
        l_total = ttk.Label(frm, text="", style="Big.TLabel")
        l_total.grid(row=5, column=0, columnspan=2, sticky="w")

        def update_total(*_):
            _, _, days, err = check_dates(o["start"], v_end.get(), check_past=False)
            if err:
                l_total.config(text=err, foreground="#c0392b")
                return None
            names = [n for n, v in svc_vars.items() if v.get()]
            r = calc_cost(days, to_int(o["price"]), names)
            l_total.config(text=f"Итого: {money(r['total'])} ({days} дн., скидка {r['pct']} %)",
                           foreground="#1e8449")
            return days, names, r

        for name, cost, per_day in SERVICES:
            var = tk.BooleanVar(value=name in old)
            svc_vars[name] = var
            ttk.Checkbutton(box, text=f"{name} — {money(cost)} {'в сутки' if per_day else 'разово'}",
                            variable=var, command=update_total).pack(anchor="w")
        v_end.trace_add("write", update_total)
        update_total()

        def save():
            errors = []
            name, phone = v_name.get().strip(), v_phone.get().strip()
            if not name or any(ch.isdigit() for ch in name):
                errors.append("Укажите корректное Ф. И. О.")
            if not re.fullmatch(r"[+\d\s()\-]+", phone) or not 10 <= len(re.sub(r"\D", "", phone)) <= 15:
                errors.append("Номер телефона указан неверно (10–15 цифр).")
            res = update_total()
            if res is None:
                errors.append("Проверьте дату возврата.")
            if errors:
                messagebox.showerror("Ошибка в данных", "\n".join(f"• {e}" for e in errors), parent=win)
                return
            days, names, r = res
            o.update(client=name, phone=phone, end=v_end.get().strip(), days=str(days),
                     services="; ".join(names), base=str(r["base"]), services_sum=str(r["services"]),
                     discount_pct=str(r["pct"]), discount_sum=str(r["discount"]), total=str(r["total"]))
            self.save_orders()
            self.refresh_orders()
            win.destroy()

        row = ttk.Frame(frm)
        row.grid(row=6, column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(row, text="Отмена", command=win.destroy).pack(side="right", padx=4)
        ttk.Button(row, text="Сохранить", command=save).pack(side="right", padx=4)


def main():
    root = tk.Tk()
    RentalApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
