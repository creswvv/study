import json
import os
import re
import shutil
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk, messagebox, filedialog


class ParcelDeliverySystem:
    CATEGORIES = [
        "документы",
        "одежда",
        "техника",
        "продукты",
        "хрупкий груз",
        "другое",
    ]

    DELIVERY_METHODS = {
        "стандартная": {"coef": 1.0, "days": (5, 7)},
        "ускоренная": {"coef": 1.35, "days": (3, 4)},
        "курьерская": {"coef": 1.5, "days": (2, 3)},
        "экспресс-доставка": {"coef": 2.0, "days": (1, 2)},
    }

    PICKUP_METHODS = [
        "курьером",
        "в пункте выдачи",
        "почтовом отделении",
    ]

    STATUSES = [
        "зарегистрирована",
        "принята на складе",
        "отправлена",
        "в пути",
        "прибыла",
        "передана курьеру",
        "готова к выдаче",
        "доставлена",
        "возвращена",
        "отменена",
    ]

    LOCKED_FROM_EDIT_OR_DELETE = {"отправлена", "в пути", "прибыла", "передана курьеру", "готова к выдаче", "доставлена"}

    BASE_RATE_PER_KG = 800.0
    COURIER_SURCHARGE = 1200.0
    FRAGILE_SURCHARGE = 1500.0

    DATA_FILE = "parcels_data.json"
    BACKUP_DIR = "backups"

    def __init__(self, root: tk.Tk):
        self.root = root
        # Задания 1 и 2: Главное окно и название приложения
        self.root.title("Система доставки посылок")
        self.root.geometry("1280x780")
        self.root.minsize(1000, 700)

        self.parcels = []
        self.last_calc_result = None
        self.editing_track_number = None

        self._setup_styles()
        self._build_ui()

        # Задание 44: Загрузка сохранённых данных при запуске
        self.load_data()
        self.refresh_parcels_table()
        self.refresh_status_tab()
        self.refresh_reports_tab()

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
        # Верхняя панель быстрых действий с файлами и резервным копированием (Задания 43–45)
        top_bar = ttk.Frame(self.root, padding=(10, 6, 10, 2))
        top_bar.pack(fill=tk.X)
        ttk.Label(top_bar, text="Система доставки посылок", font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT)
        ttk.Button(top_bar, text="💾 Сохранить в JSON", command=lambda: self.save_data(notify=True)).pack(side=tk.RIGHT, padx=3)
        ttk.Button(top_bar, text="🛡️ Резервная копия", command=self.create_backup).pack(side=tk.RIGHT, padx=3)

        # Задание 3: Вкладки интерфейса
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        self.tab_register = ttk.Frame(self.notebook, padding=8)
        self.tab_list = ttk.Frame(self.notebook, padding=8)
        self.tab_status = ttk.Frame(self.notebook, padding=8)
        self.tab_tracking = ttk.Frame(self.notebook, padding=8)
        self.tab_reports = ttk.Frame(self.notebook, padding=8)

        self.notebook.add(self.tab_register, text="📦 Регистрация посылки")
        self.notebook.add(self.tab_list, text="📋 Список отправлений")
        self.notebook.add(self.tab_status, text="🔄 Изменение статуса")
        self.notebook.add(self.tab_tracking, text="🔍 Отслеживание")
        self.notebook.add(self.tab_reports, text="📊 Отчёты")

        self._build_register_tab()
        self._build_list_tab()
        self._build_status_tab()
        self._build_tracking_tab()
        self._build_reports_tab()

    # =========================================================================
    # ВКЛАДКА 1: РЕГИСТРАЦИЯ ПОСЫЛКИ (Задания 4–25)
    # =========================================================================
    def _build_register_tab(self):
        canvas = tk.Canvas(self.tab_register, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.tab_register, orient=tk.VERTICAL, command=canvas.yview)
        scroll_frame = ttk.Frame(canvas)

        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Строка 1: Отправитель и Получатель (Задания 4, 5, 6)
        contacts_row = ttk.Frame(scroll_frame)
        contacts_row.pack(fill=tk.X, pady=(0, 8))
        contacts_row.columnconfigure((0, 1), weight=1)

        sender_box = ttk.LabelFrame(contacts_row, text="Данные отправителя", padding=8)
        sender_box.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 6))

        receiver_box = ttk.LabelFrame(contacts_row, text="Данные получателя", padding=8)
        receiver_box.grid(row=0, column=1, sticky=tk.NSEW, padx=(6, 0))

        self.s_fio = tk.StringVar()
        self.s_phone = tk.StringVar()
        self.s_city = tk.StringVar()
        self.s_address = tk.StringVar()
        self.s_email = tk.StringVar()

        self.r_fio = tk.StringVar()
        self.r_phone = tk.StringVar()
        self.r_city = tk.StringVar()
        self.r_address = tk.StringVar()
        self.r_email = tk.StringVar()

        contact_fields = [
            ("Ф.И.О. *:", self.s_fio, self.r_fio),
            ("Телефон *:", self.s_phone, self.r_phone),
            ("Город *:", self.s_city, self.r_city),
            ("Адрес *:", self.s_address, self.r_address),
            ("Эл. почта *:", self.s_email, self.r_email),
        ]

        for idx, (lbl, s_var, r_var) in enumerate(contact_fields):
            ttk.Label(sender_box, text=lbl).grid(row=idx, column=0, sticky=tk.W, pady=3, padx=(0, 6))
            ttk.Entry(sender_box, textvariable=s_var, width=32).grid(row=idx, column=1, sticky=tk.EW, pady=3)
            sender_box.columnconfigure(1, weight=1)

            ttk.Label(receiver_box, text=lbl).grid(row=idx, column=0, sticky=tk.W, pady=3, padx=(0, 6))
            ttk.Entry(receiver_box, textvariable=r_var, width=32).grid(row=idx, column=1, sticky=tk.EW, pady=3)
            receiver_box.columnconfigure(1, weight=1)

        # Строка 2: Сведения о посылке и Условия доставки (Задания 9–13)
        parcel_row = ttk.Frame(scroll_frame)
        parcel_row.pack(fill=tk.X, pady=(0, 8))
        parcel_row.columnconfigure((0, 1), weight=1)

        parcel_box = ttk.LabelFrame(parcel_row, text="Сведения о посылке", padding=8)
        parcel_box.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 6))
        parcel_box.columnconfigure(1, weight=1)

        self.p_name = tk.StringVar()
        self.p_category = tk.StringVar(value=self.CATEGORIES[0])
        self.p_weight = tk.StringVar()
        self.p_length = tk.StringVar(value="20")
        self.p_width = tk.StringVar(value="15")
        self.p_height = tk.StringVar(value="10")
        self.p_declared = tk.StringVar(value="0")
        self.p_desc = tk.StringVar()

        p_rows = [
            ("Наименование *:", ttk.Entry(parcel_box, textvariable=self.p_name, width=28)),
            (
                "Категория *:",
                ttk.Combobox(parcel_box, textvariable=self.p_category, values=self.CATEGORIES, state="readonly", width=25),
            ),
            ("Вес (кг) *:", ttk.Entry(parcel_box, textvariable=self.p_weight, width=16)),
            ("Длина (см) *:", ttk.Entry(parcel_box, textvariable=self.p_length, width=16)),
            ("Ширина (см) *:", ttk.Entry(parcel_box, textvariable=self.p_width, width=16)),
            ("Высота (см) *:", ttk.Entry(parcel_box, textvariable=self.p_height, width=16)),
            ("Объявл. стоимость (₸):", ttk.Entry(parcel_box, textvariable=self.p_declared, width=16)),
            ("Описание содержимого:", ttk.Entry(parcel_box, textvariable=self.p_desc, width=28)),
        ]
        for idx, (lbl, widget) in enumerate(p_rows):
            ttk.Label(parcel_box, text=lbl).grid(row=idx, column=0, sticky=tk.W, pady=2, padx=(0, 6))
            widget.grid(row=idx, column=1, sticky=tk.W if idx in (2, 3, 4, 5, 6) else tk.EW, pady=2)

        # Правый блок: Способ доставки, получения и расчёт (Задания 12, 13, 15–21)
        delivery_box = ttk.LabelFrame(parcel_row, text="Доставка, получение и расчёт стоимости", padding=8)
        delivery_box.grid(row=0, column=1, sticky=tk.NSEW, padx=(6, 0))

        self.var_delivery_type = tk.StringVar(value="стандартная")
        self.var_pickup_type = tk.StringVar(value="курьером")

        sub_top = ttk.Frame(delivery_box)
        sub_top.pack(fill=tk.X)

        d_type_frame = ttk.LabelFrame(sub_top, text="Способ доставки", padding=6)
        d_type_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 4))
        for dtype in self.DELIVERY_METHODS:
            ttk.Radiobutton(
                d_type_frame,
                text=f"{dtype} (x{self.DELIVERY_METHODS[dtype]['coef']})",
                variable=self.var_delivery_type,
                value=dtype,
            ).pack(anchor=tk.W, pady=1)

        p_type_frame = ttk.LabelFrame(sub_top, text="Способ получения", padding=6)
        p_type_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 0))
        for ptype in self.PICKUP_METHODS:
            ttk.Radiobutton(
                p_type_frame,
                text=ptype,
                variable=self.var_pickup_type,
                value=ptype,
            ).pack(anchor=tk.W, pady=1)

        # Блок вывода расчёта (Задания 15–21)
        calc_info_frame = ttk.LabelFrame(delivery_box, text="Результат расчёта", padding=8)
        calc_info_frame.pack(fill=tk.BOTH, expand=True, pady=(8, 6))

        self.lbl_calc_details = ttk.Label(
            calc_info_frame,
            text=f"Базовый тариф: {self.BASE_RATE_PER_KG:.0f} ₸/кг | Курьер: +{self.COURIER_SURCHARGE:.0f} ₸ | Хрупкое: +{self.FRAGILE_SURCHARGE:.0f} ₸\n"
            "Нажмите «Рассчитать стоимость» для вычисления суммы и срока доставки.",
            justify=tk.LEFT,
            wraplength=420,
        )
        self.lbl_calc_details.pack(anchor=tk.W)

        self.lbl_calc_summary = ttk.Label(
            calc_info_frame,
            text="Стоимость: — | Срок доставки: —",
            font=("Segoe UI", 10, "bold"),
            foreground="#1d4ed8",
        )
        self.lbl_calc_summary.pack(anchor=tk.W, pady=(6, 0))

        # Кнопки расчёта, регистрации и сохранения изменений (Задания 20, 22, 35)
        action_bar = ttk.Frame(scroll_frame)
        action_bar.pack(fill=tk.X, pady=(4, 4))

        ttk.Button(action_bar, text="🧮 Рассчитать стоимость", command=self.calculate_delivery_cost).pack(side=tk.LEFT, padx=(0, 6), ipady=3)
        self.btn_register = ttk.Button(action_bar, text="✅ Зарегистрировать посылку", command=self.register_parcel)
        self.btn_register.pack(side=tk.LEFT, padx=(0, 6), ipady=3)
        self.btn_save_edit = ttk.Button(
            action_bar, text="💾 Сохранить изменения", command=self.save_edited_parcel, state=tk.DISABLED
        )
        self.btn_save_edit.pack(side=tk.LEFT, padx=(0, 6), ipady=3)
        ttk.Button(action_bar, text="🧹 Очистить форму", command=self.clear_registration_form).pack(side=tk.RIGHT, ipady=3)

    # =========================================================================
    # ВКЛАДКА 2: СПИСОК ОТПРАВЛЕНИЙ (Задания 23–25, 33–38)
    # =========================================================================
    def _build_list_tab(self):
        # Панель фильтрации и сортировки (Задания 33, 34)
        filter_bar = ttk.LabelFrame(self.tab_list, text="Фильтрация и сортировка", padding=8)
        filter_bar.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(filter_bar, text="Статус:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_list_status = tk.StringVar(value="Все")
        cb_st = ttk.Combobox(
            filter_bar, textvariable=self.var_list_status, values=["Все"] + self.STATUSES, state="readonly", width=18
        )
        cb_st.pack(side=tk.LEFT, padx=(0, 8))
        cb_st.bind("<<ComboboxSelected>>", lambda _: self.refresh_parcels_table())

        ttk.Label(filter_bar, text="Город назначения:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_list_city = tk.StringVar()
        self.var_list_city.trace_add("write", lambda *_: self.refresh_parcels_table())
        ttk.Entry(filter_bar, textvariable=self.var_list_city, width=16).pack(side=tk.LEFT, padx=(0, 8))

        ttk.Label(filter_bar, text="Способ доставки:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_list_dtype = tk.StringVar(value="Все")
        cb_dt = ttk.Combobox(
            filter_bar,
            textvariable=self.var_list_dtype,
            values=["Все"] + list(self.DELIVERY_METHODS.keys()),
            state="readonly",
            width=18,
        )
        cb_dt.pack(side=tk.LEFT, padx=(0, 8))
        cb_dt.bind("<<ComboboxSelected>>", lambda _: self.refresh_parcels_table())

        ttk.Label(filter_bar, text="Сортировка:").pack(side=tk.LEFT, padx=(0, 4))
        self.var_list_sort = tk.StringVar(value="Дата (сначала новые)")
        cb_sort = ttk.Combobox(
            filter_bar,
            textvariable=self.var_list_sort,
            values=[
                "Дата (сначала новые)",
                "Дата (сначала старые)",
                "Стоимость (по возрастанию)",
                "Стоимость (по убыванию)",
                "Вес (по возрастанию)",
                "Вес (по убыванию)",
            ],
            state="readonly",
            width=22,
        )
        cb_sort.pack(side=tk.LEFT, padx=(0, 6))
        cb_sort.bind("<<ComboboxSelected>>", lambda _: self.refresh_parcels_table())

        ttk.Button(filter_bar, text="Сбросить", command=self.reset_list_filters).pack(side=tk.RIGHT)

        # Таблица Treeview (Задания 23, 24)
        tree_wrap = ttk.Frame(self.tab_list)
        tree_wrap.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        cols = ("track", "sender", "receiver", "city", "weight", "delivery_type", "cost", "date", "status")
        self.tree_parcels = ttk.Treeview(tree_wrap, columns=cols, show="headings", selectmode="browse")

        headers = {
            "track": ("Трек-номер", 115),
            "sender": ("Отправитель", 160),
            "receiver": ("Получатель", 160),
            "city": ("Город назначения", 125),
            "weight": ("Вес (кг)", 75),
            "delivery_type": ("Способ доставки", 130),
            "cost": ("Стоимость (₸)", 100),
            "date": ("Дата регистрации", 135),
            "status": ("Статус", 135),
        }
        for col, (title, w) in headers.items():
            self.tree_parcels.heading(col, text=title)
            anchor = tk.E if col in ("weight", "cost") else tk.W
            self.tree_parcels.column(col, width=w, minwidth=65, anchor=anchor)

        self.tree_parcels.tag_configure("cancelled", foreground="#b91c1c", background="#fee2e2")
        self.tree_parcels.tag_configure("delivered", foreground="#15803d", background="#dcfce7")

        vsb = ttk.Scrollbar(tree_wrap, orient=tk.VERTICAL, command=self.tree_parcels.yview)
        hsb = ttk.Scrollbar(tree_wrap, orient=tk.HORIZONTAL, command=self.tree_parcels.xview)
        self.tree_parcels.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_parcels.grid(row=0, column=0, sticky=tk.NSEW)
        vsb.grid(row=0, column=1, sticky=tk.NS)
        hsb.grid(row=1, column=0, sticky=tk.EW)
        tree_wrap.rowconfigure(0, weight=1)
        tree_wrap.columnconfigure(0, weight=1)

        self.tree_parcels.bind("<Double-1>", lambda _: self.open_history_window_for_selected())

        # Панель действий над выбранным отправлением (Задания 29, 35–38)
        ops_bar = ttk.Frame(self.tab_list)
        ops_bar.pack(fill=tk.X)

        ttk.Button(ops_bar, text="📜 История статусов", command=self.open_history_window_for_selected).pack(side=tk.LEFT, padx=3)
        ttk.Button(ops_bar, text="✏️ Редактировать", command=self.load_selected_parcel_to_form).pack(side=tk.LEFT, padx=3)
        ttk.Button(ops_bar, text="🚫 Отменить отправление", command=self.cancel_parcel_with_reason).pack(side=tk.LEFT, padx=3)
        ttk.Button(ops_bar, text="🗑️ Удалить посылку", command=self.delete_selected_parcel).pack(side=tk.LEFT, padx=3)

    # =========================================================================
    # ВКЛАДКА 3: ИЗМЕНЕНИЕ СТАТУСА (Задания 26–29)
    # =========================================================================
    def _build_status_tab(self):
        top_box = ttk.LabelFrame(self.tab_status, text="Управление статусом отправления", padding=12)
        top_box.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(top_box, text="Выберите посылку:").grid(row=0, column=0, sticky=tk.W, pady=4, padx=(0, 8))
        self.var_status_parcel = tk.StringVar()
        self.cb_status_parcel = ttk.Combobox(top_box, textvariable=self.var_status_parcel, state="readonly", width=55)
        self.cb_status_parcel.grid(row=0, column=1, sticky=tk.W, pady=4)
        self.cb_status_parcel.bind("<<ComboboxSelected>>", self.on_status_parcel_selected)

        ttk.Label(top_box, text="Новый статус:").grid(row=1, column=0, sticky=tk.W, pady=4, padx=(0, 8))
        self.var_new_status = tk.StringVar(value=self.STATUSES[0])
        ttk.Combobox(top_box, textvariable=self.var_new_status, values=self.STATUSES, state="readonly", width=30).grid(
            row=1, column=1, sticky=tk.W, pady=4
        )

        ttk.Label(top_box, text="Комментарий / местоположение:").grid(row=2, column=0, sticky=tk.W, pady=4, padx=(0, 8))
        self.var_status_note = tk.StringVar()
        ttk.Entry(top_box, textvariable=self.var_status_note, width=55).grid(row=2, column=1, sticky=tk.W, pady=4)

        btn_frame = ttk.Frame(top_box)
        btn_frame.grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=(10, 0))
        ttk.Button(btn_frame, text="🔄 Обновить статус", command=self.apply_status_change).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(btn_frame, text="🪟 Открыть историю в ок