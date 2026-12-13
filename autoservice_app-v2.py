import csv
import os
import re
import shutil
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
import unittest


DATA_DIR = "autoservice_data"
BACKUP_DIR = "autoservice_backups"

HEADERS = {
    "clients": ["client_id", "full_name", "phone", "email", "address", "note"],
    "cars": ["plate", "brand", "model", "year", "color", "vin", "mileage", "client_id"],
    "orders": [
        "order_no", "date", "client_id", "plate", "reason", "master",
        "deadline", "status", "discount_pct", "services_total",
        "parts_total", "grand_total", "status_history"
    ],
    "order_services": ["order_no", "service_name", "quantity", "price", "total"],
    "order_parts": ["order_no", "part_name", "sku", "quantity", "price", "total"],
}

CAR_BRANDS = [
    "Toyota", "Hyundai", "Kia", "Volkswagen", "Skoda", "Lada",
    "Renault", "Nissan", "BMW", "Mercedes-Benz", "Audi", "Ford",
    "Chevrolet", "Mitsubishi", "Mazda", "Lexus", "Geely", "Chery", "Haval", "Другая"
]

SERVICE_TYPES = [
    "Диагностика",
    "Замена масла",
    "Ремонт двигателя",
    "Ремонт подвески",
    "Ремонт тормозной системы",
    "Шиномонтаж",
    "Кузовные работы",
    "Электрические работы",
]

ORDER_STATUSES = [
    "Принят",
    "Диагностика",
    "Выполняется",
    "Ожидает запчасти",
    "Готов",
    "Выдан клиенту",
    "Отменён",
]

ACTIVE_STATUSES = {"Принят", "Диагностика", "Выполняется", "Ожидает запчасти", "Готов"}


class AutoServiceCore:
    """Бизнес-логика и хранение данных автосервиса в отдельных CSV-файлах."""

    def __init__(self, data_dir=DATA_DIR, backup_dir=BACKUP_DIR):
        self.data_dir = data_dir
        self.backup_dir = backup_dir
        self.files = {k: os.path.join(self.data_dir, f"{k}.csv") for k in HEADERS}
        self.clients = {}  # client_id -> dict
        self.cars = {}     # plate -> dict
        self.orders = {}   # order_no -> dict
        self.order_services = []  # list of dicts
        self.order_parts = []     # list of dicts
        self.load_warnings = []

    def ensure_dirs(self):
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.backup_dir, exist_ok=True)

    # =========================================================================
    # ЗАГРУЗКА И СОХРАНЕНИЕ ДАННЫХ (Задания 43–46)
    # =========================================================================
    def load_all(self):
        self.ensure_dirs()
        self.load_warnings.clear()
        self.clients.clear()
        self.cars.clear()
        self.orders.clear()
        self.order_services.clear()
        self.order_parts.clear()

        # 1. Клиенты
        for idx, r in enumerate(self._read_csv("clients"), start=2):
            try:
                cid = r["client_id"].strip()
                if not cid or cid in self.clients:
                    raise ValueError("Пустой или дублирующийся ID клиента")
                self.clients[cid] = {
                    "client_id": cid,
                    "full_name": r["full_name"].strip(),
                    "phone": r["phone"].strip(),
                    "email": r["email"].strip(),
                    "address": r["address"].strip(),
                    "note": r["note"].strip(),
                }
            except Exception as e:
                self.load_warnings.append(f"clients.csv (строка {idx}): {e}")

        # 2. Автомобили
        for idx, r in enumerate(self._read_csv("cars"), start=2):
            try:
                plate = r["plate"].strip().upper()
                if not plate or plate in self.cars:
                    raise ValueError("Пустой или дублирующийся госномер")
                self.cars[plate] = {
                    "plate": plate,
                    "brand": r["brand"].strip(),
                    "model": r["model"].strip(),
                    "year": int(r["year"]),
                    "color": r["color"].strip(),
                    "vin": r["vin"].strip().upper(),
                    "mileage": int(float(r["mileage"])),
                    "client_id": r["client_id"].strip(),
                }
            except Exception as e:
                self.load_warnings.append(f"cars.csv (строка {idx}): {e}")

        # 3. Заказы
        for idx, r in enumerate(self._read_csv("orders"), start=2):
            try:
                ono = r["order_no"].strip()
                if not ono or ono in self.orders:
                    raise ValueError("Пустой или дублирующийся номер заказа")
                self.orders[ono] = {
                    "order_no": ono,
                    "date": r["date"].strip(),
                    "client_id": r["client_id"].strip(),
                    "plate": r["plate"].strip().upper(),
                    "reason": r["reason"].strip(),
                    "master": r["master"].strip(),
                    "deadline": r["deadline"].strip(),
                    "status": r["status"].strip(),
                    "discount_pct": float(r["discount_pct"]),
                    "services_total": float(r["services_total"]),
                    "parts_total": float(r["parts_total"]),
                    "grand_total": float(r["grand_total"]),
                    "status_history": r.get("status_history", "").strip(),
                }
            except Exception as e:
                self.load_warnings.append(f"orders.csv (строка {idx}): {e}")

        # 4. Услуги по заказам
        for idx, r in enumerate(self._read_csv("order_services"), start=2):
            try:
                self.order_services.append({
                    "order_no": r["order_no"].strip(),
                    "service_name": r["service_name"].strip(),
                    "quantity": float(r["quantity"]),
                    "price": float(r["price"]),
                    "total": float(r["total"]),
                })
            except Exception as e:
                self.load_warnings.append(f"order_services.csv (строка {idx}): {e}")

        # 5. Запчасти по заказам
        for idx, r in enumerate(self._read_csv("order_parts"), start=2):
            try:
                self.order_parts.append({
                    "order_no": r["order_no"].strip(),
                    "part_name": r["part_name"].strip(),
                    "sku": r["sku"].strip(),
                    "quantity": float(r["quantity"]),
                    "price": float(r["price"]),
                    "total": float(r["total"]),
                })
            except Exception as e:
                self.load_warnings.append(f"order_parts.csv (строка {idx}): {e}")

        self.save_all()

    def _read_csv(self, key):
        path = self.files[key]
        if not os.path.exists(path):
            self._write_csv(key, [])
            return []
        rows = []
        try:
            with open(path, "r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f, delimiter=";")
                if not reader.fieldnames or not set(HEADERS[key]).issubset(set(reader.fieldnames)):
                    self.load_warnings.append(
                        f"Файл {os.path.basename(path)} повреждён или имеет неверную структуру. Пересоздан."
                    )
                    self._write_csv(key, [])
                    return []
                for row in reader:
                    rows.append(row)
        except Exception as e:
            self.load_warnings.append(f"Ошибка чтения {os.path.basename(path)}: {e}")
        return rows

    def _write_csv(self, key, rows):
        self.ensure_dirs()
        path = self.files[key]
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=HEADERS[key], delimiter=";")
            writer.writeheader()
            for r in rows:
                writer.writerow({col: r.get(col, "") for col in HEADERS[key]})

    def save_all(self):
        self._write_csv("clients", list(self.clients.values()))
        self._write_csv("cars", list(self.cars.values()))
        self._write_csv("orders", list(self.orders.values()))
        self._write_csv("order_services", self.order_services)
        self._write_csv("order_parts", self.order_parts)

    def create_backup(self):
        self.save_all()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = os.path.join(self.backup_dir, f"backup_{stamp}")
        os.makedirs(target, exist_ok=True)
        for path in self.files.values():
            if os.path.exists(path):
                shutil.copy2(path, os.path.join(target, os.path.basename(path)))
        return target

    # =========================================================================
    # ГЕНЕРАЦИЯ НОМЕРОВ
    # =========================================================================
    def next_client_id(self):
        max_n = 0
        for cid in self.clients:
            if cid.startswith("CL-"):
                try:
                    max_n = max(max_n, int(cid.split("-")[1]))
                except ValueError:
                    pass
        return f"CL-{max_n + 1:04d}"

    def next_order_number(self):
        max_n = 0
        for ono in self.orders:
            if ono.startswith("ORD-"):
                try:
                    max_n = max(max_n, int(ono.split("-")[1]))
                except ValueError:
                    pass
        return f"ORD-{max_n + 1:04d}"

    # =========================================================================
    # ВАЛИДАЦИЯ И ОПЕРАЦИИ С КЛИЕНТАМИ (Задания 3, 4, 12, 14, 15)
    # =========================================================================
    @staticmethod
    def _validate_phone(phone):
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 10 or len(digits) > 15:
            raise ValueError("Некорректный номер телефона (укажите от 10 до 15 цифр).")
        return digits

    @staticmethod
    def _validate_email(email):
        email = email.strip()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            raise ValueError("Некорректный адрес электронной почты.")
        return email

    def add_client(self, client_id, full_name, phone, email, address="", note=""):
        cid = client_id.strip() or self.next_client_id()
        full_name = full_name.strip()
        phone = phone.strip()
        email = email.strip()
        address = address.strip()
        note = note.strip()

        if not full_name:
            raise ValueError("Укажите Ф.И.О. клиента.")
        if cid in self.clients:
            raise ValueError(f"Клиент с номером «{cid}» уже существует.")
        norm_phone = self._validate_phone(phone)
        email = self._validate_email(email)

        for existing in self.clients.values():
            if self._validate_phone(existing["phone"]) == norm_phone:
                raise ValueError(f"Клиент с телефоном «{phone}» уже зарегистрирован.")

        client = {
            "client_id": cid,
            "full_name": full_name,
            "phone": phone,
            "email": email,
            "address": address,
            "note": note,
        }
        self.clients[cid] = client
        self.save_all()
        return client

    def update_client(self, orig_cid, full_name, phone, email, address="", note=""):
        if orig_cid not in self.clients:
            raise ValueError("Клиент не найден.")
        full_name = full_name.strip()
        phone = phone.strip()
        email = email.strip()

        if not full_name:
            raise ValueError("Укажите Ф.И.О. клиента.")
        norm_phone = self._validate_phone(phone)
        email = self._validate_email(email)

        for cid, existing in self.clients.items():
            if cid != orig_cid and self._validate_phone(existing["phone"]) == norm_phone:
                raise ValueError(f"Телефон «{phone}» уже используется другим клиентом.")

        self.clients[orig_cid].update({
            "full_name": full_name,
            "phone": phone,
            "email": email,
            "address": address.strip(),
            "note": note.strip(),
        })
        self.save_all()

    def client_active_orders(self, cid):
        return [o for o in self.orders.values() if o["client_id"] == cid and o["status"] in ACTIVE_STATUSES]

    def delete_client(self, cid):
        if cid not in self.clients:
            raise ValueError("Клиент не найден.")
        active = self.client_active_orders(cid)
        if active:
            nums = ", ".join(o["order_no"] for o in active)
            raise ValueError(f"Невозможно удалить клиента: есть активные заказы ({nums}).")
        # Удаляем также привязанные автомобили клиента
        plates_to_del = [p for p, c in self.cars.items() if c["client_id"] == cid]
        for p in plates_to_del:
            del self.cars[p]
        del self.clients[cid]
        self.save_all()

    def client_cars_count(self, cid):
        return sum(1 for c in self.cars.values() if c["client_id"] == cid)

    # =========================================================================
    # ВАЛИДАЦИЯ И ОПЕРАЦИИ С АВТОМОБИЛЯМИ (Задания 5–7, 13, 14)
    # =========================================================================
    def _validate_car_fields(self, plate, brand, model, year_str, color, vin, mileage_str, client_id, orig_plate=None):
        plate = plate.strip().upper()
        brand = brand.strip()
        model = model.strip()
        color = color.strip()
        vin = vin.strip().upper()
        client_id = client_id.strip()

        if not all([plate, brand, model, color, vin, client_id]):
            raise ValueError("Заполните все обязательные поля автомобиля.")
        if brand not in CAR_BRANDS:
            raise ValueError("Выберите марку автомобиля из списка.")
        if client_id not in self.clients:
            raise ValueError("Выберите существующего владельца автомобиля.")
        if len(vin) < 11 or len(vin) > 17 or not re.match(r"^[A-HJ-NPR-Z0-9]+$", vin):
            raise ValueError("Некорректный VIN-код (11–17 латинских букв/цифр, без I, O, Q).")

        try:
            year = int(str(year_str).strip())
        except ValueError:
            raise ValueError("Год выпуска должен быть целым числом.")
        cur_year = datetime.now().year
        if year < 1950 or year > cur_year + 1:
            raise ValueError(f"Год выпуска должен быть в диапазоне 1950–{cur_year + 1}.")

        try:
            mileage = int(float(str(mileage_str).strip().replace(",", ".")))
        except ValueError:
            raise ValueError("Пробег должен быть числом.")
        if mileage < 0:
            raise ValueError("Пробег не может быть отрицательным.")

        if plate != orig_plate and plate in self.cars:
            raise ValueError(f"Автомобиль с госномером «{plate}» уже зарегистрирован.")
        for p, car in self.cars.items():
            if p != orig_plate and car["vin"] == vin:
                raise ValueError(f"Автомобиль с VIN-кодом «{vin}» уже зарегистрирован.")

        return {
            "plate": plate,
            "brand": brand,
            "model": model,
            "year": year,
            "color": color,
            "vin": vin,
            "mileage": mileage,
            "client_id": client_id,
        }

    def add_car(self, plate, brand, model, year_str, color, vin, mileage_str, client_id):
        car = self._validate_car_fields(plate, brand, model, year_str, color, vin, mileage_str, client_id)
        self.cars[car["plate"]] = car
        self.save_all()
        return car

    def update_car(self, orig_plate, plate, brand, model, year_str, color, vin, mileage_str, client_id):
        orig_plate = orig_plate.strip().upper()
        if orig_plate not in self.cars:
            raise ValueError("Автомобиль не найден.")
        car = self._validate_car_fields(plate, brand, model, year_str, color, vin, mileage_str, client_id, orig_plate=orig_plate)
        if car["plate"] != orig_plate:
            del self.cars[orig_plate]
        self.cars[car["plate"]] = car
        self.save_all()

    def delete_car(self, plate):
        plate = plate.strip().upper()
        if plate not in self.cars:
            raise ValueError("Автомобиль не найден.")
        active = [o for o in self.orders.values() if o["plate"] == plate and o["status"] in ACTIVE_STATUSES]
        if active:
            raise ValueError("Невозможно удалить автомобиль: по нему есть незавершённые заказы.")
        del self.cars[plate]
        self.save_all()

    # =========================================================================
    # ЗАКАЗЫ, УСЛУГИ, ЗАПЧАСТИ И СТАТУСЫ (Задания 16–35, 39–42)
    # =========================================================================
    @staticmethod
    def validate_date(date_str):
        s = date_str.strip()
        try:
            datetime.strptime(s, "%Y-%m-%d")
        except ValueError:
            raise ValueError("Дата должна быть в формате ГГГГ-ММ-ДД (например, 2026-12-13).")
        return s

    @staticmethod
    def parse_positive_float(val_str, name):
        s = str(val_str).strip().replace(",", ".")
        if not s:
            raise ValueError(f"Поле «{name}» не может быть пустым.")
        try:
            v = float(s)
        except ValueError:
            raise ValueError(f"Поле «{name}» должно быть числом.")
        if v <= 0:
            raise ValueError(f"Поле «{name}» должно быть больше нуля.")
        return round(v, 2)

    @staticmethod
    def validate_discount(disc_str):
        s = str(disc_str).strip().replace(",", ".")
        if s == "":
            return 0.0
        try:
            d = float(s)
        except ValueError:
            raise ValueError("Скидка должна быть числом от 0 до 100.")
        if d < 0 or d > 100:
            raise ValueError("Скидка должна находиться в диапазоне от 0 до 100%.")
        return round(d, 2)

    def calculate_order_totals(self, services, parts, discount_pct):
        srv_sum = round(sum(round(s["quantity"] * s["price"], 2) for s in services), 2)
        prt_sum = round(sum(round(p["quantity"] * p["price"], 2) for p in parts), 2)
        subtotal = srv_sum + prt_sum
        disc_amount = round(subtotal * (discount_pct / 100.0), 2)
        grand = round(max(0.0, subtotal - disc_amount), 2)
        return srv_sum, prt_sum, grand

    def create_order(self, order_no, date_str, client_id, plate, reason, master, deadline_str, status, services, parts, discount_str="0"):
        ono = order_no.strip() or self.next_order_number()
        if ono in self.orders:
            raise ValueError(f"Заказ с номером «{ono}» уже существует.")
        date_s = self.validate_date(date_str)
        deadline_s = self.validate_date(deadline_str)
        if deadline_s < date_s:
            raise ValueError("Срок выполнения не может быть раньше даты создания заказа.")

        client_id = client_id.strip()
        plate = plate.strip().upper()
        reason = reason.strip()
        master = master.strip()
        status = status.strip()

        if client_id not in self.clients:
            raise ValueError("Выберите клиента из базы.")
        if plate not in self.cars:
            raise ValueError("Выберите автомобиль.")
        if self.cars[plate]["client_id"] != client_id:
            raise ValueError("Выбранный автомобиль не принадлежит указанному клиенту.")
        if not reason:
            raise ValueError("Укажите причину обращения / неисправность.")
        if not master:
            raise ValueError("Укажите мастера-исполнителя.")
        if status not in ORDER_STATUSES:
            raise ValueError("Выберите корректный статус заказа.")
        if not services:
            raise ValueError("Добавьте хотя бы одну услугу в заказ.")

        disc_pct = self.validate_discount(discount_str)

        clean_services = []
        for s in services:
            q = self.parse_positive_float(s["quantity"], "Количество услуги")
            pr = self.parse_positive_float(s["price"], "Цена услуги")
            tot = round(q * pr, 2)
            clean_services.append({
                "order_no": ono,
                "service_name": s["service_name"].strip(),
                "quantity": q,
                "price": pr,
                "total": tot,
            })

        clean_parts = []
        for p in parts:
            pname = p["part_name"].strip()
            sku = p["sku"].strip()
            if not pname or not sku:
                raise ValueError("Укажите наименование и артикул для каждой запчасти.")
            q = self.parse_positive_float(p["quantity"], "Количество запчастей")
            pr = self.parse_positive_float(p["price"], "Цена запчасти")
            tot = round(q * pr, 2)
            clean_parts.append({
                "order_no": ono,
                "part_name": pname,
                "sku": sku,
                "quantity": q,
                "price": pr,
                "total": tot,
            })

        srv_sum, prt_sum, grand = self.calculate_order_totals(clean_services, clean_parts, disc_pct)
        now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        history = f"[{now_ts}] {status}"

        order = {
            "order_no": ono,
            "date": date_s,
            "client_id": client_id,
            "plate": plate,
            "reason": reason,
            "master": master,
            "deadline": deadline_s,
            "status": status,
            "discount_pct": disc_pct,
            "services_total": srv_sum,
            "parts_total": prt_sum,
            "grand_total": grand,
            "status_history": history,
        }
        self.orders[ono] = order
        self.order_services.extend(clean_services)
        self.order_parts.extend(clean_parts)
        self.save_all()
        return order

    def change_order_status(self, order_no, new_status):
        if order_no not in self.orders:
            raise ValueError("Заказ не найден.")
        order = self.orders[order_no]
        if order["status"] == "Выдан клиенту":
            raise ValueError("Запрещено изменять заказ со статусом «Выдан клиенту».")
        if new_status not in ORDER_STATUSES:
            raise ValueError("Недопустимый статус заказа.")
        if order["status"] == new_status:
            return
        now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        order["status"] = new_status
        prev = order.get("status_history", "")
        entry = f"[{now_ts}] {new_status}"
        order["status_history"] = f"{prev} | {entry}" if prev else entry
        self.save_all()

    def is_order_overdue(self, order, ref_date=None):
        if order["status"] in ("Готов", "Выдан клиенту", "Отменён"):
            return False
        today = ref_date or datetime.now().strftime("%Y-%m-%d")
        return order["deadline"] < today

    def get_overdue_orders(self, ref_date=None):
        return [o for o in self.orders.values() if self.is_order_overdue(o, ref_date=ref_date)]

    def get_order_details(self, order_no):
        order = self.orders[order_no]
        client = self.clients.get(order["client_id"], {"full_name": "Неизвестно", "phone": "-", "email": "-"})
        car = self.cars.get(order["plate"], {"brand": "-", "model": "-", "year": "-", "vin": "-"})
        srvs = [s for s in self.order_services if s["order_no"] == order_no]
        prts = [p for p in self.order_parts if p["order_no"] == order_no]
        return order, client, car, srvs, prts

    # =========================================================================
    # СТАТИСТИКА И ОТЧЁТ ПО МАСТЕРАМ (Задания 41–42)
    # =========================================================================
    def get_general_statistics(self):
        all_o = list(self.orders.values())
        total_cnt = len(all_o)
        active_cnt = sum(1 for o in all_o if o["status"] in ACTIVE_STATUSES)
        done_cnt = sum(1 for o in all_o if o["status"] == "Выдан клиенту")
        cancel_cnt = sum(1 for o in all_o if o["status"] == "Отменён")
        non_cancel = [o for o in all_o if o["status"] != "Отменён"]
        total_rev = round(sum(o["grand_total"] for o in non_cancel), 2)
        avg_rev = round(total_rev / len(non_cancel), 2) if non_cancel else 0.0
        return {
            "total": total_cnt,
            "active": active_cnt,
            "completed": done_cnt,
            "cancelled": cancel_cnt,
            "total_revenue": total_rev,
            "avg_check": avg_rev,
        }

    def get_masters_report(self):
        # master -> {count, revenue, durations_days}
        m_map = {}
        for o in self.orders.values():
            if o["status"] == "Отменён":
                continue
            m = o["master"]
            if m not in m_map:
                m_map[m] = {"count": 0, "revenue": 0.0, "days": []}
            m_map[m]["count"] += 1
            m_map[m]["revenue"] += o["grand_total"]
            try:
                d1 = datetime.strptime(o["date"], "%Y-%m-%d")
                d2 = datetime.strptime(o["deadline"], "%Y-%m-%d")
                m_map[m]["days"].append(max(1, (d2 - d1).days))
            except ValueError:
                pass

        report = []
        for m, info in sorted(m_map.items()):
            avg_days = round(sum(info["days"]) / len(info["days"]), 1) if info["days"] else 0.0
            report.append({
                "master": m,
                "orders_count": info["count"],
                "total_revenue": round(info["revenue"], 2),
                "avg_duration_days": avg_days,
            })
        return report


class OrderDetailsWindow(tk.Toplevel):
    """Отдельное окно просмотра полной карточки заказа (Задания 34–35)."""

    def __init__(self, parent, core: AutoServiceCore, order_no: str):
        super().__init__(parent)
        order, client, car, srvs, prts = core.get_order_details(order_no)
        self.title(f"Карточка заказа {order_no}")
        self.geometry("780x640")
        self.minsize(700, 560)

        txt = tk.Text(self, font=("Consolas", 10), padx=14, pady=12, wrap=tk.WORD)
        txt.pack(fill=tk.BOTH, expand=True)

        lines = [
            f"ЗАКАЗ-НАРЯД № {order['order_no']} от {order['date']}",
            "=" * 74,
            f"Статус:        {order['status']}   |   Срок выполнения: {order['deadline']}",
            f"Мастер:        {order['master']}",
            "-" * 74,
            f"КЛИЕНТ:        {client['full_name']} (ID: {order['client_id']})",
            f"Контакты:      Тел.: {client['phone']} | Email: {client['email']}",
            f"АВТОМОБИЛЬ:    {car['brand']} {car['model']} ({car['year']} г.в.)",
            f"Госномер / VIN:{order['plate']} / {car['vin']}",
            f"ПРИЧИНА ОБР.:  {order['reason']}",
            "=" * 74,
            "ВЫПОЛНЯЕМЫЕ УСЛУГИ:",
        ]
        for idx, s in enumerate(srvs, 1):
            lines.append(f"  {idx}. {s['service_name']} — {s['quantity']} × {s['price']:.2f} ₽ = {s['total']:.2f} ₽")

        lines.append("-" * 74)
        lines.append("ИСПОЛЬЗУЕМЫЕ ЗАПЧАСТИ:")
        if not prts:
            lines.append("  Запчасти не добавлялись.")
        else:
            for idx, p in enumerate(prts, 1):
                lines.append(f"  {idx}. [{p['sku']}] {p['part_name']} — {p['quantity']} × {p['price']:.2f} ₽ = {p['total']:.2f} ₽")

        lines.extend([
            "=" * 74,
            f"Стоимость услуг:      {order['services_total']:,.2f} ₽",
            f"Стоимость запчастей:  {order['parts_total']:,.2f} ₽",
            f"Скидка:               {order['discount_pct']}%",
            f"ИТОГО К ОПЛАТЕ:       {order['grand_total']:,.2f} ₽",
            "=" * 74,
            "ИСТОРИЯ ИЗМЕНЕНИЯ СТАТУСОВ:",
        ])
        for step in order.get("status_history", "").split(" | "):
            if step.strip():
                lines.append(f"  • {step.strip()}")

        txt.insert("1.0", "\n".join(lines))
        txt.config(state="disabled")


class AutoServiceApp(tk.Tk):
    """Главное графическое окно системы управления автосервисом."""

    def __init__(self, core: AutoServiceCore = None):
        super().__init__()
        self.core = core or AutoServiceCore()
        self.core.load_all()

        self.title("Автосервис — Система управления заказами и клиентской базой")
        self.geometry("1260x780")
        self.minsize(1050, 720)

        self.selected_client_id = None
        self.selected_car_plate = None
        self.draft_services = []
        self.draft_parts = []

        self._setup_styles()
        self._build_header()
        self._build_notebook()
        self.refresh_all_views()

        if self.core.load_warnings:
            messagebox.showwarning(
                "Предупреждения при загрузке",
                "Обнаружены ошибки при чтении файлов:\n\n" + "\n".join(self.core.load_warnings[:10]),
            )
        self._check_overdue_alert(initial=True)

    def _setup_styles(self):
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=25, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        style.configure("Alert.TLabel", foreground="#B00020", font=("Segoe UI", 9, "bold"))

    def _build_header(self):
        top = ttk.Frame(self, padding=(10, 6))
        top.pack(fill=tk.X)

        ttk.Label(top, text="СИСТЕМА УПРАВЛЕНИЯ АВТОСЕРВИСОМ", font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT)

        ttk.Button(top, text="Резервная копия", command=self.make_backup).pack(side=tk.RIGHT, padx=4)
        ttk.Button(top, text="Сохранить данные", command=self.manual_save).pack(side=tk.RIGHT, padx=4)

        self.lbl_overdue_banner = ttk.Label(top, text="", style="Alert.TLabel")
        self.lbl_overdue_banner.pack(side=tk.RIGHT, padx=16)

    def _build_notebook(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        self.tab_clients = ttk.Frame(self.nb)
        self.tab_cars = ttk.Frame(self.nb)
        self.tab_new_order = ttk.Frame(self.nb)
        self.tab_orders = ttk.Frame(self.nb)
        self.tab_search = ttk.Frame(self.nb)
        self.tab_stats = ttk.Frame(self.nb)

        self.nb.add(self.tab_clients, text="1. Клиенты")
        self.nb.add(self.tab_cars, text="2. Автомобили")
        self.nb.add(self.tab_new_order, text="3. Оформление заказа")
        self.nb.add(self.tab_orders, text="4. Список заказов")
        self.nb.add(self.tab_search, text="5. Поиск и фильтрация")
        self.nb.add(self.tab_stats, text="6. Статистика и отчёты")

        self._init_tab_clients()
        self._init_tab_cars()
        self._init_tab_new_order()
        self._init_tab_orders()
        self._init_tab_search()
        self._init_tab_stats()

    # =========================================================================
    # ВКЛАДКА 1: КЛИЕНТЫ (Задания 3, 4, 8, 9, 11, 12, 14, 15)
    # =========================================================================
    def _init_tab_clients(self):
        form = ttk.LabelFrame(self.tab_clients, text="Карточка клиента", padding=10)
        form.pack(fill=tk.X, padx=8, pady=6)

        self.var_cl_id = tk.StringVar(value=self.core.next_client_id())
        self.var_cl_name = tk.StringVar()
        self.var_cl_phone = tk.StringVar()
        self.var_cl_email = tk.StringVar()
        self.var_cl_addr = tk.StringVar()
        self.var_cl_note = tk.StringVar()

        ttk.Label(form, text="Номер клиента:").grid(row=0, column=0, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_cl_id, width=14).grid(row=0, column=1, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Ф.И.О.*:").grid(row=0, column=2, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_cl_name, width=30).grid(row=0, column=3, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Телефон*:").grid(row=0, column=4, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_cl_phone, width=18).grid(row=0, column=5, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Email*:").grid(row=0, column=6, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_cl_email, width=24).grid(row=0, column=7, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Адрес:").grid(row=1, column=0, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_cl_addr, width=42).grid(row=1, column=1, columnspan=3, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Примечание:").grid(row=1, column=4, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_cl_note, width=44).grid(row=1, column=5, columnspan=3, sticky=tk.W, padx=4, pady=3)

        btns = ttk.Frame(form)
        btns.grid(row=2, column=0, columnspan=8, sticky=tk.W, pady=(8, 2))
        ttk.Button(btns, text="Создать клиента", command=self.on_add_client).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Сохранить изменения", command=self.on_update_client).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Удалить клиента", command=self.on_delete_client).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Очистить форму", command=self.clear_client_form).pack(side=tk.LEFT, padx=4)

        tbl_frame = ttk.Frame(self.tab_clients)
        tbl_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        cols = ("client_id", "full_name", "phone", "email", "cars_count", "address", "note")
        self.tree_clients = ttk.Treeview(tbl_frame, columns=cols, show="headings")
        headings = {
            "client_id": "Номер",
            "full_name": "Ф.И.О.",
            "phone": "Телефон",
            "email": "Электронная почта",
            "cars_count": "Кол-во авто",
            "address": "Адрес",
            "note": "Примечание",
        }
        widths = {
            "client_id": 95, "full_name": 230, "phone": 140,
            "email": 190, "cars_count": 95, "address": 210, "note": 210
        }
        for c in cols:
            self.tree_clients.heading(c, text=headings[c])
            self.tree_clients.column(c, width=widths[c], anchor=tk.CENTER if c == "cars_count" else tk.W)

        vsb = ttk.Scrollbar(tbl_frame, orient=tk.VERTICAL, command=self.tree_clients.yview)
        hsb = ttk.Scrollbar(tbl_frame, orient=tk.HORIZONTAL, command=self.tree_clients.xview)
        self.tree_clients.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_clients.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_frame.rowconfigure(0, weight=1)
        tbl_frame.columnconfigure(0, weight=1)

        self.tree_clients.bind("<<TreeviewSelect>>", self.on_select_client)

    def clear_client_form(self):
        self.selected_client_id = None
        self.var_cl_id.set(self.core.next_client_id())
        self.var_cl_name.set("")
        self.var_cl_phone.set("")
        self.var_cl_email.set("")
        self.var_cl_addr.set("")
        self.var_cl_note.set("")

    def on_select_client(self, _event=None):
        sel = self.tree_clients.selection()
        if not sel:
            return
        cid = str(self.tree_clients.item(sel[0], "values")[0])
        cl = self.core.clients.get(cid)
        if not cl:
            return
        self.selected_client_id = cid
        self.var_cl_id.set(cl["client_id"])
        self.var_cl_name.set(cl["full_name"])
        self.var_cl_phone.set(cl["phone"])
        self.var_cl_email.set(cl["email"])
        self.var_cl_addr.set(cl["address"])
        self.var_cl_note.set(cl["note"])

    def on_add_client(self):
        try:
            self.core.add_client(
                client_id=self.var_cl_id.get(),
                full_name=self.var_cl_name.get(),
                phone=self.var_cl_phone.get(),
                email=self.var_cl_email.get(),
                address=self.var_cl_addr.get(),
                note=self.var_cl_note.get(),
            )
            self.clear_client_form()
            self.refresh_all_views()
            messagebox.showinfo("Успех", "Клиент успешно зарегистрирован.")
        except Exception as e:
            messagebox.showerror("Ошибка регистрации клиента", str(e))

    def on_update_client(self):
        if not self.selected_client_id:
            messagebox.showwarning("Внимание", "Выберите клиента в таблице для редактирования.")
            return
        try:
            self.core.update_client(
                orig_cid=self.selected_client_id,
                full_name=self.var_cl_name.get(),
                phone=self.var_cl_phone.get(),
                email=self.var_cl_email.get(),
                address=self.var_cl_addr.get(),
                note=self.var_cl_note.get(),
            )
            self.clear_client_form()
            self.refresh_all_views()
            messagebox.showinfo("Успех", "Данные клиента обновлены.")
        except Exception as e:
            messagebox.showerror("Ошибка редактирования", str(e))

    def on_delete_client(self):
        sel = self.tree_clients.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите клиента в таблице для удаления.")
            return
        cid = str(self.tree_clients.item(sel[0], "values")[0])
        cl = self.core.clients.get(cid)
        if not cl:
            return
        if self.core.client_active_orders(cid):
            messagebox.showerror("Запрет удаления", "Нельзя удалить клиента, у которого есть активные заказы.")
            return
        if not messagebox.askyesno("Подтверждение удаления", f"Удалить клиента «{cl['full_name']}» ({cid})?"):
            return
        try:
            self.core.delete_client(cid)
            self.clear_client_form()
            self.refresh_all_views()
            messagebox.showinfo("Удалено", "Клиент удалён из базы.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    # =========================================================================
    # ВКЛАДКА 2: АВТОМОБИЛИ (Задания 5–8, 10, 11, 13, 14)
    # =========================================================================
    def _init_tab_cars(self):
        form = ttk.LabelFrame(self.tab_cars, text="Карточка автомобиля", padding=10)
        form.pack(fill=tk.X, padx=8, pady=6)

        self.var_car_plate = tk.StringVar()
        self.var_car_brand = tk.StringVar(value=CAR_BRANDS[0])
        self.var_car_model = tk.StringVar()
        self.var_car_year = tk.StringVar(value=str(datetime.now().year))
        self.var_car_color = tk.StringVar()
        self.var_car_vin = tk.StringVar()
        self.var_car_mileage = tk.StringVar(value="0")
        self.var_car_owner = tk.StringVar()

        ttk.Label(form, text="Госномер*:").grid(row=0, column=0, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_car_plate, width=15).grid(row=0, column=1, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Марка*:").grid(row=0, column=2, sticky=tk.W, padx=4, pady=3)
        ttk.Combobox(form, textvariable=self.var_car_brand, values=CAR_BRANDS, state="readonly", width=16).grid(row=0, column=3, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Модель*:").grid(row=0, column=4, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_car_model, width=18).grid(row=0, column=5, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Год выпуска*:").grid(row=0, column=6, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_car_year, width=10).grid(row=0, column=7, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Цвет*:").grid(row=1, column=0, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_car_color, width=15).grid(row=1, column=1, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="VIN-код*:").grid(row=1, column=2, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_car_vin, width=22).grid(row=1, column=3, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Пробег, км*:").grid(row=1, column=4, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(form, textvariable=self.var_car_mileage, width=14).grid(row=1, column=5, sticky=tk.W, padx=4, pady=3)

        ttk.Label(form, text="Владелец*:").grid(row=1, column=6, sticky=tk.W, padx=4, pady=3)
        self.cb_car_owner = ttk.Combobox(form, textvariable=self.var_car_owner, state="readonly", width=28)
        self.cb_car_owner.grid(row=1, column=7, sticky=tk.W, padx=4, pady=3)

        btns = ttk.Frame(form)
        btns.grid(row=2, column=0, columnspan=8, sticky=tk.W, pady=(8, 2))
        ttk.Button(btns, text="Добавить автомобиль", command=self.on_add_car).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Сохранить изменения", command=self.on_update_car).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Удалить автомобиль", command=self.on_delete_car).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="Очистить форму", command=self.clear_car_form).pack(side=tk.LEFT, padx=4)

        tbl_frame = ttk.Frame(self.tab_cars)
        tbl_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        cols = ("plate", "brand", "model", "year", "mileage", "owner", "color", "vin")
        self.tree_cars = ttk.Treeview(tbl_frame, columns=cols, show="headings")
        headings = {
            "plate": "Госномер",
            "brand": "Марка",
            "model": "Модель",
            "year": "Год",
            "mileage": "Пробег, км",
            "owner": "Владелец",
            "color": "Цвет",
            "vin": "VIN-код",
        }
        widths = {
            "plate": 115, "brand": 125, "model": 140, "year": 75,
            "mileage": 105, "owner": 240, "color": 110, "vin": 175
        }
        for c in cols:
            self.tree_cars.heading(c, text=headings[c])
            self.tree_cars.column(c, width=widths[c], anchor=tk.E if c in ("year", "mileage") else tk.W)

        vsb = ttk.Scrollbar(tbl_frame, orient=tk.VERTICAL, command=self.tree_cars.yview)
        hsb = ttk.Scrollbar(tbl_frame, orient=tk.HORIZONTAL, command=self.tree_cars.xview)
        self.tree_cars.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_cars.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_frame.rowconfigure(0, weight=1)
        tbl_frame.columnconfigure(0, weight=1)

        self.tree_cars.bind("<<TreeviewSelect>>", self.on_select_car)

    def clear_car_form(self):
        self.selected_car_plate = None
        self.var_car_plate.set("")
        self.var_car_brand.set(CAR_BRANDS[0])
        self.var_car_model.set("")
        self.var_car_year.set(str(datetime.now().year))
        self.var_car_color.set("")
        self.var_car_vin.set("")
        self.var_car_mileage.set("0")
        self.var_car_owner.set("")

    def on_select_car(self, _event=None):
        sel = self.tree_cars.selection()
        if not sel:
            return
        plate = str(self.tree_cars.item(sel[0], "values")[0])
        car = self.core.cars.get(plate)
        if not car:
            return
        self.selected_car_plate = plate
        self.var_car_plate.set(car["plate"])
        self.var_car_brand.set(car["brand"])
        self.var_car_model.set(car["model"])
        self.var_car_year.set(str(car["year"]))
        self.var_car_color.set(car["color"])
        self.var_car_vin.set(car["vin"])
        self.var_car_mileage.set(str(car["mileage"]))
        cl = self.core.clients.get(car["client_id"])
        if cl:
            self.var_car_owner.set(f"{cl['client_id']} | {cl['full_name']}")

    def on_add_car(self):
        cid = self._extract_id(self.var_car_owner.get())
        try:
            self.core.add_car(
                plate=self.var_car_plate.get(),
                brand=self.var_car_brand.get(),
                model=self.var_car_model.get(),
                year_str=self.var_car_year.get(),
                color=self.var_car_color.get(),
                vin=self.var_car_vin.get(),
                mileage_str=self.var_car_mileage.get(),
                client_id=cid,
            )
            self.clear_car_form()
            self.refresh_all_views()
            messagebox.showinfo("Успех", "Автомобиль добавлен в каталог.")
        except Exception as e:
            messagebox.showerror("Ошибка добавления автомобиля", str(e))

    def on_update_car(self):
        if not self.selected_car_plate:
            messagebox.showwarning("Внимание", "Выберите автомобиль в таблице.")
            return
        cid = self._extract_id(self.var_car_owner.get())
        try:
            self.core.update_car(
                orig_plate=self.selected_car_plate,
                plate=self.var_car_plate.get(),
                brand=self.var_car_brand.get(),
                model=self.var_car_model.get(),
                year_str=self.var_car_year.get(),
                color=self.var_car_color.get(),
                vin=self.var_car_vin.get(),
                mileage_str=self.var_car_mileage.get(),
                client_id=cid,
            )
            self.clear_car_form()
            self.refresh_all_views()
            messagebox.showinfo("Успех", "Данные автомобиля обновлены.")
        except Exception as e:
            messagebox.showerror("Ошибка редактирования", str(e))

    def on_delete_car(self):
        sel = self.tree_cars.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите автомобиль для удаления.")
            return
        plate = str(self.tree_cars.item(sel[0], "values")[0])
        if not messagebox.askyesno("Подтверждение", f"Удалить автомобиль {plate}?"):
            return
        try:
            self.core.delete_car(plate)
            self.clear_car_form()
            self.refresh_all_views()
            messagebox.showinfo("Удалено", "Автомобиль удалён.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    # =========================================================================
    # ВКЛАДКА 3: ОФОРМЛЕНИЕ ЗАКАЗА (Задания 16–28)
    # =========================================================================
    def _init_tab_new_order(self):
        top = ttk.LabelFrame(self.tab_new_order, text="Реквизиты заказа на ремонт", padding=8)
        top.pack(fill=tk.X, padx=8, pady=5)

        self.var_ord_no = tk.StringVar(value=self.core.next_order_number())
        self.var_ord_date = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.var_ord_client = tk.StringVar()
        self.var_ord_car = tk.StringVar()
        self.var_ord_reason = tk.StringVar()
        self.var_ord_master = tk.StringVar()
        self.var_ord_deadline = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.var_ord_status = tk.StringVar(value=ORDER_STATUSES[0])
        self.var_ord_discount = tk.StringVar(value="0")

        ttk.Label(top, text="Номер заказа:").grid(row=0, column=0, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(top, textvariable=self.var_ord_no, width=13, state="readonly").grid(row=0, column=1, sticky=tk.W, padx=4, pady=3)

        ttk.Label(top, text="Дата приёма:").grid(row=0, column=2, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(top, textvariable=self.var_ord_date, width=13).grid(row=0, column=3, sticky=tk.W, padx=4, pady=3)

        ttk.Label(top, text="Клиент*:").grid(row=0, column=4, sticky=tk.W, padx=4, pady=3)
        self.cb_ord_client = ttk.Combobox(top, textvariable=self.var_ord_client, state="readonly", width=28)
        self.cb_ord_client.grid(row=0, column=5, sticky=tk.W, padx=4, pady=3)
        self.cb_ord_client.bind("<<ComboboxSelected>>", self._on_order_client_selected)

        ttk.Label(top, text="Автомобиль*:").grid(row=0, column=6, sticky=tk.W, padx=4, pady=3)
        self.cb_ord_car = ttk.Combobox(top, textvariable=self.var_ord_car, state="readonly", width=24)
        self.cb_ord_car.grid(row=0, column=7, sticky=tk.W, padx=4, pady=3)

        ttk.Label(top, text="Причина обращения*:").grid(row=1, column=0, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(top, textvariable=self.var_ord_reason, width=36).grid(row=1, column=1, columnspan=3, sticky=tk.W, padx=4, pady=3)

        ttk.Label(top, text="Мастер*:").grid(row=1, column=4, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(top, textvariable=self.var_ord_master, width=22).grid(row=1, column=5, sticky=tk.W, padx=4, pady=3)

        ttk.Label(top, text="Срок (ГГГГ-ММ-ДД):").grid(row=1, column=6, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(top, textvariable=self.var_ord_deadline, width=13).grid(row=1, column=7, sticky=tk.W, padx=4, pady=3)

        ttk.Label(top, text="Начальный статус:").grid(row=2, column=0, sticky=tk.W, padx=4, pady=3)
        ttk.Combobox(top, textvariable=self.var_ord_status, values=ORDER_STATUSES, state="readonly", width=18).grid(row=2, column=1, columnspan=2, sticky=tk.W, padx=4, pady=3)

        # Средняя часть: две колонки (Услуги и Запчасти)
        mid = ttk.Frame(self.tab_new_order)
        mid.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
        mid.columnconfigure(0, weight=1)
        mid.columnconfigure(1, weight=1)
        mid.rowconfigure(0, weight=1)

        # Левая панель: Услуги
        srv_box = ttk.LabelFrame(mid, text="Работы и услуги", padding=6)
        srv_box.grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        s_add = ttk.Frame(srv_box)
        s_add.pack(fill=tk.X, pady=3)
        self.var_srv_name = tk.StringVar(value=SERVICE_TYPES[0])
        self.var_srv_qty = tk.StringVar(value="1")
        self.var_srv_price = tk.StringVar(value="1500")

        ttk.Combobox(s_add, textvariable=self.var_srv_name, values=SERVICE_TYPES, state="readonly", width=23).pack(side=tk.LEFT, padx=2)
        ttk.Label(s_add, text="Кол-во:").pack(side=tk.LEFT, padx=2)
        ttk.Entry(s_add, textvariable=self.var_srv_qty, width=6).pack(side=tk.LEFT, padx=2)
        ttk.Label(s_add, text="Цена:").pack(side=tk.LEFT, padx=2)
        ttk.Entry(s_add, textvariable=self.var_srv_price, width=9).pack(side=tk.LEFT, padx=2)
        ttk.Button(s_add, text="+ Добавить", command=self.on_add_draft_service).pack(side=tk.LEFT, padx=3)
        ttk.Button(s_add, text="Удалить", command=self.on_del_draft_service).pack(side=tk.LEFT, padx=2)

        self.tree_draft_srv = ttk.Treeview(srv_box, columns=("service", "qty", "price", "total"), show="headings", height=7)
        for c, h, w in [("service", "Услуга", 220), ("qty", "Кол-во", 70), ("price", "Цена, ₽", 90), ("total", "Стоимость, ₽", 105)]:
            self.tree_draft_srv.heading(c, text=h)
            self.tree_draft_srv.column(c, width=w, anchor=tk.E if c != "service" else tk.W)
        self.tree_draft_srv.pack(fill=tk.BOTH, expand=True, pady=3)

        # Правая панель: Запчасти
        prt_box = ttk.LabelFrame(mid, text="Запчасти и расходники", padding=6)
        prt_box.grid(row=0, column=1, sticky="nsew", padx=(4, 0))

        p_add = ttk.Frame(prt_box)
        p_add.pack(fill=tk.X, pady=3)
        self.var_prt_name = tk.StringVar()
        self.var_prt_sku = tk.StringVar()
        self.var_prt_qty = tk.StringVar(value="1")
        self.var_prt_price = tk.StringVar()

        ttk.Label(p_add, text="Название:").pack(side=tk.LEFT, padx=2)
        ttk.Entry(p_add, textvariable=self.var_prt_name, width=16).pack(side=tk.LEFT, padx=2)
        ttk.Label(p_add, text="Артикул:").pack(side=tk.LEFT, padx=2)
        ttk.Entry(p_add, textvariable=self.var_prt_sku, width=10).pack(side=tk.LEFT, padx=2)
        ttk.Label(p_add, text="Кол-во:").pack(side=tk.LEFT, padx=2)
        ttk.Entry(p_add, textvariable=self.var_prt_qty, width=5).pack(side=tk.LEFT, padx=2)
        ttk.Label(p_add, text="Цена:").pack(side=tk.LEFT, padx=2)
        ttk.Entry(p_add, textvariable=self.var_prt_price, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(p_add, text="+ Добавить", command=self.on_add_draft_part).pack(side=tk.LEFT, padx=3)
        ttk.Button(p_add, text="Удалить", command=self.on_del_draft_part).pack(side=tk.LEFT, padx=2)

        self.tree_draft_prt = ttk.Treeview(prt_box, columns=("name", "sku", "qty", "price", "total"), show="headings", height=7)
        for c, h, w in [("name", "Название", 160), ("sku", "Артикул", 90), ("qty", "Кол-во", 65), ("price", "Цена, ₽", 85), ("total", "Итого, ₽", 95)]:
            self.tree_draft_prt.heading(c, text=h)
            self.tree_draft_prt.column(c, width=w, anchor=tk.E if c in ("qty", "price", "total") else tk.W)
        self.tree_draft_prt.pack(fill=tk.BOTH, expand=True, pady=3)

        # Нижняя панель расчёта и оформления
        bot = ttk.LabelFrame(self.tab_new_order, text="Расчёт стоимости заказа", padding=8)
        bot.pack(fill=tk.X, padx=8, pady=5)

        ttk.Label(bot, text="Скидка (%):").pack(side=tk.LEFT, padx=4)
        ent_disc = ttk.Entry(bot, textvariable=self.var_ord_discount, width=8)
        ent_disc.pack(side=tk.LEFT, padx=4)
        ent_disc.bind("<KeyRelease>", lambda _e: self._recalc_draft_totals())

        self.lbl_ord_totals = ttk.Label(
            bot,
            text="Услуги: 0.00 ₽  |  Запчасти: 0.00 ₽  |  ИТОГО К ОПЛАТЕ: 0.00 ₽",
            font=("Segoe UI", 10, "bold"),
        )
        self.lbl_ord_totals.pack(side=tk.LEFT, padx=20)

        ttk.Button(bot, text="Оформить заказ", command=self.on_submit_order).pack(side=tk.RIGHT, padx=6)
        ttk.Button(bot, text="Очистить форму заказа", command=self.clear_order_form).pack(side=tk.RIGHT, padx=6)

    def _on_order_client_selected(self, _event=None):
        cid = self._extract_id(self.var_ord_client.get())
        client_cars = [
            f"{c['plate']} | {c['brand']} {c['model']}"
            for c in self.core.cars.values()
            if c["client_id"] == cid
        ]
        self.cb_ord_car["values"] = client_cars
        self.var_ord_car.set(client_cars[0] if client_cars else "")

    def on_add_draft_service(self):
        try:
            sname = self.var_srv_name.get().strip()
            if not sname:
                raise ValueError("Выберите услугу.")
            qty = self.core.parse_positive_float(self.var_srv_qty.get(), "Количество услуги")
            price = self.core.parse_positive_float(self.var_srv_price.get(), "Цена услуги")
            total = round(qty * price, 2)
            self.draft_services.append({"service_name": sname, "quantity": qty, "price": price, "total": total})
            self._refresh_draft_tables()
        except Exception as e:
            messagebox.showerror("Ошибка добавления услуги", str(e))

    def on_del_draft_service(self):
        sel = self.tree_draft_srv.selection()
        if not sel:
            return
        idx = self.tree_draft_srv.index(sel[0])
        self.draft_services.pop(idx)
        self._refresh_draft_tables()

    def on_add_draft_part(self):
        try:
            pname = self.var_prt_name.get().strip()
            sku = self.var_prt_sku.get().strip()
            if not pname or not sku:
                raise ValueError("Заполните наименование и артикул запчасти.")
            qty = self.core.parse_positive_float(self.var_prt_qty.get(), "Количество запчастей")
            price = self.core.parse_positive_float(self.var_prt_price.get(), "Цена запчасти")
            total = round(qty * price, 2)
            self.draft_parts.append({"part_name": pname, "sku": sku, "quantity": qty, "price": price, "total": total})
            self.var_prt_name.set("")
            self.var_prt_sku.set("")
            self.var_prt_qty.set("1")
            self.var_prt_price.set("")
            self._refresh_draft_tables()
        except Exception as e:
            messagebox.showerror("Ошибка добавления запчасти", str(e))

    def on_del_draft_part(self):
        sel = self.tree_draft_prt.selection()
        if not sel:
            return
        idx = self.tree_draft_prt.index(sel[0])
        self.draft_parts.pop(idx)
        self._refresh_draft_tables()

    def _refresh_draft_tables(self):
        for i in self.tree_draft_srv.get_children():
            self.tree_draft_srv.delete(i)
        for s in self.draft_services:
            self.tree_draft_srv.insert("", tk.END, values=(s["service_name"], s["quantity"], f"{s['price']:.2f}", f"{s['total']:.2f}"))

        for i in self.tree_draft_prt.get_children():
            self.tree_draft_prt.delete(i)
        for p in self.draft_parts:
            self.tree_draft_prt.insert("", tk.END, values=(p["part_name"], p["sku"], p["quantity"], f"{p['price']:.2f}", f"{p['total']:.2f}"))

        self._recalc_draft_totals()

    def _recalc_draft_totals(self):
        try:
            disc = self.core.validate_discount(self.var_ord_discount.get())
        except ValueError:
            disc = 0.0
        srv_s, prt_s, grand = self.core.calculate_order_totals(self.draft_services, self.draft_parts, disc)
        self.lbl_ord_totals.config(
            text=f"Услуги: {srv_s:,.2f} ₽  |  Запчасти: {prt_s:,.2f} ₽  |  Скидка: {disc}%  |  ИТОГО К ОПЛАТЕ: {grand:,.2f} ₽"
        )

    def clear_order_form(self):
        self.var_ord_no.set(self.core.next_order_number())
        self.var_ord_date.set(datetime.now().strftime("%Y-%m-%d"))
        self.var_ord_client.set("")
        self.var_ord_car.set("")
        self.var_ord_reason.set("")
        self.var_ord_master.set("")
        self.var_ord_deadline.set(datetime.now().strftime("%Y-%m-%d"))
        self.var_ord_status.set(ORDER_STATUSES[0])
        self.var_ord_discount.set("0")
        self.draft_services.clear()
        self.draft_parts.clear()
        self._refresh_draft_tables()

    def on_submit_order(self):
        cid = self._extract_id(self.var_ord_client.get())
        plate = self._extract_id(self.var_ord_car.get())
        try:
            order = self.core.create_order(
                order_no=self.var_ord_no.get(),
                date_str=self.var_ord_date.get(),
                client_id=cid,
                plate=plate,
                reason=self.var_ord_reason.get(),
                master=self.var_ord_master.get(),
                deadline_str=self.var_ord_deadline.get(),
                status=self.var_ord_status.get(),
                services=self.draft_services,
                parts=self.draft_parts,
                discount_str=self.var_ord_discount.get(),
            )
            self.clear_order_form()
            self.refresh_all_views()
            self._check_overdue_alert()
            messagebox.showinfo("Заказ оформлен", f"Заказ {order['order_no']} успешно создан на сумму {order['grand_total']:,.2f} ₽.")
        except Exception as e:
            messagebox.showerror("Ошибка оформления заказа", str(e))

    # =========================================================================
    # ВКЛАДКА 4: СПИСОК ЗАКАЗОВ И УПРАВЛЕНИЕ СТАТУСАМИ (Задания 29–35, 39–40)
    # =========================================================================
    def _init_tab_orders(self):
        ctrl = ttk.LabelFrame(self.tab_orders, text="Управление выбранным заказом", padding=8)
        ctrl.pack(fill=tk.X, padx=8, pady=6)

        self.var_new_status = tk.StringVar(value=ORDER_STATUSES[1])
        ttk.Label(ctrl, text="Новый статус:").pack(side=tk.LEFT, padx=4)
        ttk.Combobox(ctrl, textvariable=self.var_new_status, values=ORDER_STATUSES, state="readonly", width=20).pack(side=tk.LEFT, padx=4)
        ttk.Button(ctrl, text="Изменить статус", command=self.on_change_order_status).pack(side=tk.LEFT, padx=6)
        ttk.Button(ctrl, text="Просмотреть карточку заказа (Toplevel)", command=self.on_open_order_details).pack(side=tk.LEFT, padx=12)

        tbl_frame = ttk.Frame(self.tab_orders)
        tbl_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        cols = ("order_no", "date", "client", "car", "master", "total", "deadline", "status")
        self.tree_orders = ttk.Treeview(tbl_frame, columns=cols, show="headings")
        headings = {
            "order_no": "Номер",
            "date": "Дата",
            "client": "Клиент",
            "car": "Автомобиль",
            "master": "Мастер",
            "total": "Стоимость, ₽",
            "deadline": "Срок",
            "status": "Статус",
        }
        widths = {
            "order_no": 95, "date": 95, "client": 210, "car": 200,
            "master": 155, "total": 115, "deadline": 95, "status": 150
        }
        for c in cols:
            self.tree_orders.heading(c, text=headings[c])
            self.tree_orders.column(c, width=widths[c], anchor=tk.E if c == "total" else tk.W)

        self.tree_orders.tag_configure("overdue", background="#FFCDD2", foreground="#8B0000")
        self.tree_orders.tag_configure("done", background="#E8F5E9")

        vsb = ttk.Scrollbar(tbl_frame, orient=tk.VERTICAL, command=self.tree_orders.yview)
        hsb = ttk.Scrollbar(tbl_frame, orient=tk.HORIZONTAL, command=self.tree_orders.xview)
        self.tree_orders.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_orders.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_frame.rowconfigure(0, weight=1)
        tbl_frame.columnconfigure(0, weight=1)

        self.tree_orders.bind("<Double-1>", lambda _e: self.on_open_order_details())

    def on_change_order_status(self):
        sel = self.tree_orders.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите заказ в таблице.")
            return
        ono = str(self.tree_orders.item(sel[0], "values")[0])
        try:
            self.core.change_order_status(ono, self.var_new_status.get())
            self.refresh_all_views()
            self._check_overdue_alert()
            messagebox.showinfo("Статус обновлён", f"Статус заказа {ono} изменён на «{self.var_new_status.get()}».")
        except Exception as e:
            messagebox.showerror("Ошибка изменения статуса", str(e))

    def on_open_order_details(self):
        sel = self.tree_orders.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите заказ для просмотра.")
            return
        ono = str(self.tree_orders.item(sel[0], "values")[0])
        if ono in self.core.orders:
            OrderDetailsWindow(self, self.core, ono)

    # =========================================================================
    # ВКЛАДКА 5: ПОИСК, ФИЛЬТРАЦИЯ И СОРТИРОВКА (Задания 36–38)
    # =========================================================================
    def _init_tab_search(self):
        panel = ttk.LabelFrame(self.tab_search, text="Поиск, фильтрация и сортировка заказов", padding=10)
        panel.pack(fill=tk.X, padx=8, pady=6)

        self.var_sq = tk.StringVar()
        self.var_sf_status = tk.StringVar(value="Все")
        self.var_sf_master = tk.StringVar(value="Все")
        self.var_sf_brand = tk.StringVar(value="Все")
        self.var_sf_dfrom = tk.StringVar()
        self.var_sf_dto = tk.StringVar()
        self.var_sf_cmin = tk.StringVar()
        self.var_sf_cmax = tk.StringVar()
        self.var_sf_sort = tk.StringVar(value="По номеру (убыв.)")

        ttk.Label(panel, text="Поиск (заказ / клиент / телефон / госномер / VIN):").grid(row=0, column=0, columnspan=2, sticky=tk.W, padx=4, pady=3)
        ent_sq = ttk.Entry(panel, textvariable=self.var_sq, width=36)
        ent_sq.grid(row=0, column=2, columnspan=2, sticky=tk.W, padx=4, pady=3)
        ent_sq.bind("<KeyRelease>", lambda _e: self.apply_order_filters())

        ttk.Label(panel, text="Сортировка:").grid(row=0, column=4, sticky=tk.W, padx=4, pady=3)
        cb_sort = ttk.Combobox(
            panel,
            textvariable=self.var_sf_sort,
            values=[
                "По номеру (убыв.)",
                "По номеру (возр.)",
                "По дате (убыв.)",
                "По дате (возр.)",
                "По сроку (возр.)",
                "По стоимости (убыв.)",
                "По стоимости (возр.)",
                "По статусу",
            ],
            state="readonly",
            width=22,
        )
        cb_sort.grid(row=0, column=5, sticky=tk.W, padx=4, pady=3)
        cb_sort.bind("<<ComboboxSelected>>", lambda _e: self.apply_order_filters())

        ttk.Button(panel, text="Сбросить фильтры", command=self.reset_order_filters).grid(row=0, column=6, padx=8, pady=3)

        # Строка 2
        ttk.Label(panel, text="Статус:").grid(row=1, column=0, sticky=tk.W, padx=4, pady=3)
        self.cb_sf_status = ttk.Combobox(panel, textvariable=self.var_sf_status, values=["Все"] + ORDER_STATUSES, state="readonly", width=18)
        self.cb_sf_status.grid(row=1, column=1, sticky=tk.W, padx=4, pady=3)

        ttk.Label(panel, text="Мастер:").grid(row=1, column=2, sticky=tk.W, padx=4, pady=3)
        self.cb_sf_master = ttk.Combobox(panel, textvariable=self.var_sf_master, state="readonly", width=18)
        self.cb_sf_master.grid(row=1, column=3, sticky=tk.W, padx=4, pady=3)

        ttk.Label(panel, text="Марка авто:").grid(row=1, column=4, sticky=tk.W, padx=4, pady=3)
        self.cb_sf_brand = ttk.Combobox(panel, textvariable=self.var_sf_brand, values=["Все"] + CAR_BRANDS, state="readonly", width=16)
        self.cb_sf_brand.grid(row=1, column=5, sticky=tk.W, padx=4, pady=3)

        # Строка 3: даты и стоимость
        ttk.Label(panel, text="Дата с:").grid(row=2, column=0, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(panel, textvariable=self.var_sf_dfrom, width=12).grid(row=2, column=1, sticky=tk.W, padx=4, pady=3)

        ttk.Label(panel, text="Дата по:").grid(row=2, column=2, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(panel, textvariable=self.var_sf_dto, width=12).grid(row=2, column=3, sticky=tk.W, padx=4, pady=3)

        ttk.Label(panel, text="Сумма от / до:").grid(row=2, column=4, sticky=tk.W, padx=4, pady=3)
        sum_fr = ttk.Frame(panel)
        sum_fr.grid(row=2, column=5, sticky=tk.W, padx=4, pady=3)
        ttk.Entry(sum_fr, textvariable=self.var_sf_cmin, width=9).pack(side=tk.LEFT, padx=2)
        ttk.Entry(sum_fr, textvariable=self.var_sf_cmax, width=9).pack(side=tk.LEFT, padx=2)

        ttk.Button(panel, text="Найти / Фильтровать", command=self.apply_order_filters).grid(row=2, column=6, padx=8, pady=3)

        for cb in (self.cb_sf_status, self.cb_sf_master, self.cb_sf_brand):
            cb.bind("<<ComboboxSelected>>", lambda _e: self.apply_order_filters())

        # Таблица результатов
        tbl_frame = ttk.Frame(self.tab_search)
        tbl_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        cols = ("order_no", "date", "client", "phone", "car", "vin", "master", "total", "deadline", "status")
        self.tree_search = ttk.Treeview(tbl_frame, columns=cols, show="headings")
        headings = {
            "order_no": "Номер",
            "date": "Дата",
            "client": "Клиент",
            "phone": "Телефон",
            "car": "Автомобиль",
            "vin": "VIN-код",
            "master": "Мастер",
            "total": "Стоимость, ₽",
            "deadline": "Срок",
            "status": "Статус",
        }
        widths = {
            "order_no": 85, "date": 85, "client": 175, "phone": 115,
            "car": 175, "vin": 145, "master": 135, "total": 100, "deadline": 85, "status": 130
        }
        for c in cols:
            self.tree_search.heading(c, text=headings[c])
            self.tree_search.column(c, width=widths[c], anchor=tk.E if c == "total" else tk.W)

        self.tree_search.tag_configure("overdue", background="#FFCDD2", foreground="#8B0000")

        vsb = ttk.Scrollbar(tbl_frame, orient=tk.VERTICAL, command=self.tree_search.yview)
        hsb = ttk.Scrollbar(tbl_frame, orient=tk.HORIZONTAL, command=self.tree_search.xview)
        self.tree_search.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree_search.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_frame.rowconfigure(0, weight=1)
        tbl_frame.columnconfigure(0, weight=1)

    def reset_order_filters(self):
        self.var_sq.set("")
        self.var_sf_status.set("Все")
        self.var_sf_master.set("Все")
        self.var_sf_brand.set("Все")
        self.var_sf_dfrom.set("")
        self.var_sf_dto.set("")
        self.var_sf_cmin.set("")
        self.var_sf_cmax.set("")
        self.var_sf_sort.set("По номеру (убыв.)")
        self.apply_order_filters()

    def apply_order_filters(self):
        q = self.var_sq.get().strip().lower()
        st = self.var_sf_status.get()
        mst = self.var_sf_master.get()
        brd = self.var_sf_brand.get()
        dfrom = self.var_sf_dfrom.get().strip()
        dto = self.var_sf_dto.get().strip()
        cmin_s = self.var_sf_cmin.get().strip().replace(",", ".")
        cmax_s = self.var_sf_cmax.get().strip().replace(",", ".")
        sort_by = self.var_sf_sort.get()

        try:
            cmin = float(cmin_s) if cmin_s else None
            cmax = float(cmax_s) if cmax_s else None
        except ValueError:
            messagebox.showerror("Ошибка фильтра", "Границы стоимости должны быть числами.")
            return

        res = []
        for o in self.core.orders.values():
            cl = self.core.clients.get(o["client_id"], {"full_name": "", "phone": ""})
            car = self.core.cars.get(o["plate"], {"brand": "", "model": "", "vin": ""})
            if q:
                hay = f"{o['order_no']} {cl['full_name']} {cl['phone']} {o['plate']} {car['vin']}".lower()
                if q not in hay:
                    continue
            if st != "Все" and o["status"] != st:
                continue
            if mst != "Все" and o["master"] != mst:
                continue
            if brd != "Все" and car["brand"] != brd:
                continue
            if dfrom and o["date"] < dfrom:
                continue
            if dto and o["date"] > dto:
                continue
            if cmin is not None and o["grand_total"] < cmin:
                continue
            if cmax is not None and o["grand_total"] > cmax:
                continue
            res.append((o, cl, car))

        if sort_by == "По номеру (убыв.)":
            res.sort(key=lambda x: x[0]["order_no"], reverse=True)
        elif sort_by == "По номеру (возр.)":
            res.sort(key=lambda x: x[0]["order_no"])
        elif sort_by == "По дате (убыв.)":
            res.sort(key=lambda x: x[0]["date"], reverse=True)
        elif sort_by == "По дате (возр.)":
            res.sort(key=lambda x: x[0]["date"])
        elif sort_by == "По сроку (возр.)":
            res.sort(key=lambda x: x[0]["deadline"])
        elif sort_by == "По стоимости (убыв.)":
            res.sort(key=lambda x: x[0]["grand_total"], reverse=True)
        elif sort_by == "По стоимости (возр.)":
            res.sort(key=lambda x: x[0]["grand_total"])
        elif sort_by == "По статусу":
            res.sort(key=lambda x: x[0]["status"])

        for r_id in self.tree_search.get_children():
            self.tree_search.delete(r_id)
        for o, cl, car in res:
            tags = ("overdue",) if self.core.is_order_overdue(o) else ()
            self.tree_search.insert("", tk.END, values=(
                o["order_no"], o["date"], cl["full_name"], cl["phone"],
                f"{o['plate']} ({car['brand']} {car['model']})", car["vin"],
                o["master"], f"{o['grand_total']:,.2f}", o["deadline"], o["status"]
            ), tags=tags)

    # =========================================================================
    # ВКЛАДКА 6: СТАТИСТИКА И ОТЧЁТ ПО МАСТЕРАМ (Задания 41–42)
    # =========================================================================
    def _init_tab_stats(self):
        box = ttk.LabelFrame(self.tab_stats, text="Общие показатели автосервиса", padding=12)
        box.pack(fill=tk.X, padx=8, pady=8)

        self.lbl_st_all = ttk.Label(box, text="Всего заказов: 0", font=("Segoe UI", 10, "bold"))
        self.lbl_st_act = ttk.Label(box, text="Активные: 0", font=("Segoe UI", 10, "bold"))
        self.lbl_st_done = ttk.Label(box, text="Завершённые (выданы): 0", font=("Segoe UI", 10, "bold"))
        self.lbl_st_canc = ttk.Label(box, text="Отменённые: 0", font=("Segoe UI", 10, "bold"))
        self.lbl_st_rev = ttk.Label(box, text="Общая выручка: 0.00 ₽", font=("Segoe UI", 10, "bold"))
        self.lbl_st_avg = ttk.Label(box, text="Средний чек: 0.00 ₽", font=("Segoe UI", 10, "bold"))

        for lbl in (self.lbl_st_all, self.lbl_st_act, self.lbl_st_done, self.lbl_st_canc, self.lbl_st_rev, self.lbl_st_avg):
            lbl.pack(side=tk.LEFT, padx=14)

        rep_box = ttk.LabelFrame(self.tab_stats, text="Отчёт по эффективности мастеров", padding=8)
        rep_box.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

        cols = ("master", "orders_count", "total_revenue", "avg_duration_days")
        self.tree_masters = ttk.Treeview(rep_box, columns=cols, show="headings")
        self.tree_masters.heading("master", text="Мастер-исполнитель")
        self.tree_masters.heading("orders_count", text="Количество заказов")
        self.tree_masters.heading("total_revenue", text="Общая стоимость работ, ₽")
        self.tree_masters.heading("avg_duration_days", text="Средняя длительность ремонта, дн.")
        self.tree_masters.column("master", width=260)
        self.tree_masters.column("orders_count", width=180, anchor=tk.E)
        self.tree_masters.column("total_revenue", width=220, anchor=tk.E)
        self.tree_masters.column("avg_duration_days", width=240, anchor=tk.E)
        self.tree_masters.pack(fill=tk.BOTH, expand=True)

    # =========================================================================
    # ОБНОВЛЕНИЕ ВСЕХ ПРЕДСТАВЛЕНИЙ
    # =========================================================================
    @staticmethod
    def _extract_id(combo_str):
        if not combo_str or " | " not in combo_str:
            return ""
        return combo_str.split(" | ", 1)[0].strip()

    def refresh_all_views(self):
        # 1. Клиенты
        for r_id in self.tree_clients.get_children():
            self.tree_clients.delete(r_id)
        for cl in self.core.clients.values():
            cnt = self.core.client_cars_count(cl["client_id"])
            self.tree_clients.insert("", tk.END, values=(
                cl["client_id"], cl["full_name"], cl["phone"], cl["email"], cnt, cl["address"], cl["note"]
            ))

        client_choices = [f"{c['client_id']} | {c['full_name']}" for c in self.core.clients.values()]
        self.cb_car_owner["values"] = client_choices
        self.cb_ord_client["values"] = client_choices

        # 2. Автомобили
        for r_id in self.tree_cars.get_children():
            self.tree_cars.delete(r_id)
        for car in self.core.cars.values():
            cl = self.core.clients.get(car["client_id"], {"full_name": "—"})
            self.tree_cars.insert("", tk.END, values=(
                car["plate"], car["brand"], car["model"], car["year"],
                car["mileage"], f"{car['client_id']} ({cl['full_name']})", car["color"], car["vin"]
            ))

        # 3. Заказы
        for r_id in self.tree_orders.get_children():
            self.tree_orders.delete(r_id)
        for o in self.core.orders.values():
            cl = self.core.clients.get(o["client_id"], {"full_name": "—"})
            car = self.core.cars.get(o["plate"], {"brand": "", "model": ""})
            tags = ()
            if self.core.is_order_overdue(o):
                tags = ("overdue",)
            elif o["status"] == "Выдан клиенту":
                tags = ("done",)
            self.tree_orders.insert("", tk.END, values=(
                o["order_no"], o["date"], cl["full_name"],
                f"{o['plate']} ({car['brand']} {car['model']})",
                o["master"], f"{o['grand_total']:,.2f}", o["deadline"], o["status"]
            ), tags=tags)

        # 4. Фильтры и поиск
        masters = sorted({o["master"] for o in self.core.orders.values()})
        self.cb_sf_master["values"] = ["Все"] + masters
        self.apply_order_filters()

        # 5. Статистика и отчёт мастеров
        st = self.core.get_general_statistics()
        self.lbl_st_all.config(text=f"Всего заказов: {st['total']}")
        self.lbl_st_act.config(text=f"Активные: {st['active']}")
        self.lbl_st_done.config(text=f"Завершённые: {st['completed']}")
        self.lbl_st_canc.config(text=f"Отменённые: {st['cancelled']}")
        self.lbl_st_rev.config(text=f"Общая стоимость: {st['total_revenue']:,.2f} ₽")
        self.lbl_st_avg.config(text=f"Средняя стоимость: {st['avg_check']:,.2f} ₽")

        for r_id in self.tree_masters.get_children():
            self.tree_masters.delete(r_id)
        for m in self.core.get_masters_report():
            self.tree_masters.insert("", tk.END, values=(
                m["master"], m["orders_count"], f"{m['total_revenue']:,.2f}", m["avg_duration_days"]
            ))

    def _check_overdue_alert(self, initial=False):
        overdue = self.core.get_overdue_orders()
        if overdue:
            self.lbl_overdue_banner.config(text=f"ВНИМАНИЕ: просрочено заказов — {len(overdue)}!")
            if not initial:
                nums = ", ".join(o["order_no"] for o in overdue[:5])
                messagebox.showwarning(
                    "Нарушение сроков ремонта",
                    f"Обнаружены просроченные заказы ({len(overdue)}): {nums}.\nОни выделены красным цветом в списке.",
                )
        else:
            self.lbl_overdue_banner.config(text="")

    def manual_save(self):
        try:
            self.core.save_all()
            messagebox.showinfo("Сохранение", f"Данные сохранены в каталог «{self.core.data_dir}».")
        except Exception as e:
            messagebox.showerror("Ошибка сохранения", str(e))

    def make_backup(self):
        try:
            path = self.core.create_backup()
            messagebox.showinfo("Резервная копия", f"Резервная копия создана:\n{path}")
        except Exception as e:
            messagebox.showerror("Ошибка резервирования", str(e))


# =============================================================================
# МОДУЛЬНЫЕ ТЕСТЫ (Задание 47)
# =============================================================================
class TestAutoServiceSystem(unittest.TestCase):
    def setUp(self):
        self.test_dir = "_test_as_data"
        self.test_bak = "_test_as_bak"
        for d in (self.test_dir, self.test_bak):
            if os.path.exists(d):
                shutil.rmtree(d)
        self.core = AutoServiceCore(data_dir=self.test_dir, backup_dir=self.test_bak)
        self.core.load_all()

    def tearDown(self):
        for d in (self.test_dir, self.test_bak):
            if os.path.exists(d):
                shutil.rmtree(d)

    def test_client_and_car_validation(self):
        with self.assertRaises(ValueError):
            self.core.add_client("CL-0001", "", "+77001112233", "a@b.ru")
        with self.assertRaises(ValueError):
            self.core.add_client("CL-0001", "Иванов И.И.", "123", "bad-email")

        self.core.add_client("CL-0001", "Иванов Иван Иванович", "+7 701 555 44 33", "ivanov@mail.ru")
        with self.assertRaises(ValueError):
            self.core.add_client("CL-0001", "Дубль ID", "+7 701 999 88 77", "other@mail.ru")

        with self.assertRaises(ValueError):
            self.core.add_car("123ABC01", "Toyota", "Camry", "1800", "Белый", "JTNB11HK303012345", "50000", "CL-0001")

        self.core.add_car("123ABC01", "Toyota", "Camry", "2020", "Белый", "JTNB11HK303012345", "50000", "CL-0001")
        with self.assertRaises(ValueError):
            self.core.add_car("999XYZ01", "Toyota", "Corolla", "2021", "Чёрный", "JTNB11HK303012345", "10000", "CL-0001")

    def test_orders_discount_and_completed_lock(self):
        self.core.add_client("CL-0001", "Петров П.П.", "+7 702 111 22 33", "petrov@mail.ru")
        self.core.add_car("777AAA01", "Hyundai", "Tucson", "2022", "Серый", "KMHJ3813DNU123456", "32000", "CL-0001")

        # Заказ без услуг запрещён
        with self.assertRaises(ValueError):
            self.core.create_order("ORD-0001", "2026-12-10", "CL-0001", "777AAA01", "Стук", "Сидоров", "2026-12-12", "Принят", [], [])

        # Неверная скидка запрещена
        with self.assertRaises(ValueError):
            self.core.create_order(
                "ORD-0001", "2026-12-10", "CL-0001", "777AAA01", "ТО", "Сидоров", "2026-12-12", "Принят",
                [{"service_name": "Замена масла", "quantity": 1, "price": 5000}], [], discount_str="120"
            )

        order = self.core.create_order(
            "ORD-0001", "2026-12-10", "CL-0001", "777AAA01", "ТО", "Сидоров", "2026-12-12", "Принят",
            [{"service_name": "Замена масла", "quantity": 1, "price": 5000}],
            [{"part_name": "Фильтр масляный", "sku": "FIL-01", "quantity": 1, "price": 3000}],
            discount_str="10",
        )
        self.assertEqual(order["grand_total"], 7200.0)

        # Запрет удаления клиента с активным заказом
        with self.assertRaises(ValueError):
            self.core.delete_client("CL-0001")

        # Завершение и блокировка дальнейшего изменения статуса
        self.core.change_order_status("ORD-0001", "Выдан клиенту")
        with self.assertRaises(ValueError):
            self.core.change_order_status("ORD-0001", "Диагностика")


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        sys.argv.remove("--test")
        unittest.main()
    else:
        app = AutoServiceApp()
        app.mainloop()
