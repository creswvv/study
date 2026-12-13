import csv
import os
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox


class TestingSystemApp:
    QUESTIONS_FILE = "questions.csv"
    RESULTS_FILE = "results.csv"

    DEFAULT_QUESTIONS = [
        {
            "discipline": "Проектирование и разработка ПО",
            "text": "Какая диаграмма UML описывает последовательность взаимодействия объектов во времени?",
            "opt1": "Диаграмма вариантов использования (Use Case)",
            "opt2": "Диаграмма последовательности (Sequence Diagram)",
            "opt3": "Диаграмма классов (Class Diagram)",
            "opt4": "Диаграмма развёртывания (Deployment Diagram)",
            "correct": 2,
            "points": 2,
        },
        {
            "discipline": "Проектирование и разработка ПО",
            "text": "Какой виджет в библиотеке Tkinter используется для табличного отображения данных?",
            "opt1": "Listbox",
            "opt2": "Radiobutton",
            "opt3": "Treeview",
            "opt4": "Scale",
            "correct": 3,
            "points": 2,
        },
        {
            "discipline": "Проектирование и разработка ПО",
            "text": "Какая конструкция в Python используется для перехвата и обработки исключений?",
            "opt1": "try / except",
            "opt2": "catch / finally",
            "opt3": "on_error / resume",
            "opt4": "check / raise_only",
            "correct": 1,
            "points": 1,
        },
        {
            "discipline": "Базы данных",
            "text": "Какой оператор SQL используется для выборки записей из таблицы?",
            "opt1": "INSERT",
            "opt2": "UPDATE",
            "opt3": "SELECT",
            "opt4": "DELETE",
            "correct": 3,
            "points": 1,
        },
        {
            "discipline": "Базы данных",
            "text": "Что обеспечивает первичный ключ (PRIMARY KEY) в реляционной таблице?",
            "opt1": "Автоматическое сжатие данных",
            "opt2": "Уникальную идентификацию каждой записи",
            "opt3": "Шифрование столбцов",
            "opt4": "Удаление дубликатов во всех других таблицах",
            "correct": 2,
            "points": 2,
        },
        {
            "discipline": "Основы права и государства",
            "text": "Какая форма правления закреплена в Конституции Республики Казахстан?",
            "opt1": "Абсолютная монархия",
            "opt2": "Парламентская республика",
            "opt3": "Президентская республика",
            "opt4": "Конституционная монархия",
            "correct": 3,
            "points": 2,
        },
    ]

    DEFAULT_TIME_SECONDS = 300  # 5 минут на тест

    def __init__(self, root: tk.Tk):
        self.root = root
        # Задание 1: Главное окно
        self.root.title("Система тестирования студентов")
        self.root.geometry("1180x740")
        self.root.minsize(900, 650)

        self.questions = []
        self.results = []

        # Состояние прохождения теста
        self.test_active = False
        self.active_questions = []
        self.current_q_idx = 0
        self.user_answers = {}      # {q_index: chosen_option_1_to_4}
        self.remaining_seconds = self.DEFAULT_TIME_SECONDS
        self.timer_job = None
        self.current_student = None

        self._setup_styles()
        self._build_ui()

        # Загрузка данных при запуске (Задание 18)
        self.load_data()
        self.refresh_discipline_combos()
        self.refresh_questions_table()
        self.refresh_results_table()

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
        # Верхняя панель авторизации и выбора роли (Задание 3)
        auth_bar = ttk.LabelFrame(self.root, text="Авторизация и режим работы", padding=(10, 6))
        auth_bar.pack(fill=tk.X, padx=10, pady=(8, 4))

        ttk.Label(auth_bar, text="Роль:").pack(side=tk.LEFT, padx=(0, 6))
        self.var_role = tk.StringVar(value="Студент")
        self.rb_student = ttk.Radiobutton(
            auth_bar, text="Студент", variable=self.var_role, value="Студент", command=self.apply_role_access
        )
        self.rb_teacher = ttk.Radiobutton(
            auth_bar, text="Преподаватель", variable=self.var_role, value="Преподаватель", command=self.apply_role_access
        )
        self.rb_student.pack(side=tk.LEFT, padx=(0, 8))
        self.rb_teacher.pack(side=tk.LEFT, padx=(0, 14))

        ttk.Label(auth_bar, text="Пароль преподавателя (для теста/проверки: admin):").pack(side=tk.LEFT, padx=(0, 4))
        self.var_teacher_pass = tk.StringVar()
        self.entry_teacher_pass = ttk.Entry(auth_bar, textvariable=self.var_teacher_pass, show="*", width=14)
        self.entry_teacher_pass.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_unlock_teacher = ttk.Button(auth_bar, text="Подтвердить роль", command=self.confirm_teacher_role)
        self.btn_unlock_teacher.pack(side=tk.LEFT)

        self.lbl_role_status = ttk.Label(
            auth_bar, text="Активный режим: Студент", font=("Segoe UI", 9, "bold"), foreground="#1d4ed8"
        )
        self.lbl_role_status.pack(side=tk.RIGHT)

        # Основные вкладки: Прохождение теста, Банк вопросов, Журнал результатов
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 10))

        self.tab_test = ttk.Frame(self.notebook, padding=8)
        self.tab_questions = ttk.Frame(self.notebook, padding=8)
        self.tab_results = ttk.Frame(self.notebook, padding=8)

        self.notebook.add(self.tab_test, text="📝 Тестирование")
        self.notebook.add(self.tab_questions, text="❓ Банк вопросов")
        self.notebook.add(self.tab_results, text="📊 Результаты")

        self._build_test_tab()
        self._build_questions_tab()
        self._build_results_tab()

    # =========================================================================
    # АВТОРИЗАЦИЯ И РАЗГРАНИЧЕНИЕ ДОСТУПА (Задание 3)
    # =========================================================================
    def confirm_teacher_role(self):
        if self.var_role.get() == "Преподаватель":
            if self.var_teacher_pass.get().strip() == "admin":
                self.teacher_authenticated = True
                self.lbl_role_status.config(text="Активный режим: Преподаватель (доступ открыт)", foreground="#15803d")
                self._set_question_editor_state(True)
                messagebox.showinfo("Доступ разрешён", "Вы вошли в режим преподавателя.")
            else:
                self.teacher_authenticated = False
                self._set_question_editor_state(False)
                messagebox.showerror("Ошибка доступа", "Неверный пароль преподавателя (подсказка: admin).")
        else:
            self.apply_role_access()

    def apply_role_access(self):
        role = self.var_role.get()
        if role == "Студент":
            self.teacher