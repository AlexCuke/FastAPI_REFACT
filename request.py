#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import sys
import requests
import psycopg2
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
from datetime import datetime
from typing import Dict, Optional, Any
from threading import Thread

# ================== КОНФИГУРАЦИЯ ==================
BASE_URL = "http://procedure-dev.m15.dzm"
REQUEST_TIMEOUT = 10

DB_PARAMS = {
    'host': 'localhost',
    'port': 5432,
    'dbname': 'mydb',
    'user': 'postgres',
    'password': 'sa'
}
# =================================================

def now_iso() -> str:
    return datetime.utcnow().isoformat(timespec='milliseconds') + 'Z'

def init_config_table():
    """Создаёт таблицу config, если её нет, и заполняет значениями по умолчанию."""
    default_config = {
        'assignmentCompositionUid': '550e8400-e29b-41d4-a716-446655440000',
        'code': 'PROC_ROLLBACK_01',
        'workplaceId': 'workplace_40',
        'doctorName': 'Крылова Татьяна Сергеевна',
        'doctorJob': 'Радиолог',
        'resultCompositionUid': 'res_12345678-1234-1234-1234-123456789abc',
        'careCaseId': '3fa85f64-5717-4562-b3fc-2c963f66afa6',
        'patientId': 'patient_67890',
        'ehrId': 'ehr_12345',
        'assignmentId': '3fa85f64-5717-4562-b3fc-2c963f66afa6',
        'assignmentCode': 'ASSIGN_CODE_001',
        'assignmentName': 'МРТ головы',
        'assigneeId': '101',
        'assigneeName': 'Исполнитель Иванов',
        'cito': 'CITO',
        'effectArea': 'Голова',
        'room': 'Каб. МРТ-1',
        'deviceId': 'MRT_01',
        'scheduleCode': 'SCHED_001',
        'periodCode': 'MORNING',
        'procedureDressing': 'Нет',
        'isDoctor': 'True',
        'procedureCount': '1',
        'pmuNaz': 'PMU_001',
        'byExecutor': 'True',
        'description': 'Пациент стабилен',
        'dayTimePeriod': 'MORNING',
        'compositionUid': 'd0e1f2a3-4567-8901-2345-abcdef012345',
        'executorId': '202',
    }
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        conn.commit()
        for key, val in default_config.items():
            if val == '@now_iso':
                continue
            cur.execute(
                "INSERT INTO config (key, value) VALUES (%s, %s) ON CONFLICT (key) DO NOTHING",
                (key, str(val))
            )
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Ошибка инициализации таблицы config: {e}", file=sys.stderr)

def load_config() -> Dict[str, str]:
    """Загружает пары ключ-значение из таблицы config."""
    config = {}
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        cur.execute("SELECT key, value FROM config")
        for key, val in cur.fetchall():
            config[key] = val
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Ошибка загрузки конфигурации: {e}", file=sys.stderr)
    return config

def resolve_value(v: Any, config: Dict[str, str]) -> Any:
    """Замена @config:key и @now_iso в структуре."""
    if isinstance(v, str):
        if v.startswith('@config:'):
            key = v[8:]
            return config.get(key, f"<MISSING:{key}>")
        elif v == '@now_iso':
            return now_iso()
    elif isinstance(v, dict):
        return {k: resolve_value(val, config) for k, val in v.items()}
    elif isinstance(v, list):
        return [resolve_value(item, config) for item in v]
    return v

def build_payload(template: Optional[Dict], config: Dict[str, str]) -> Optional[Dict]:
    if template is None:
        return None
    return resolve_value(template, config)

# ================== ШАБЛОНЫ ЗАПРОСОВ (ПОЛНЫЙ СПИСОК) ==================
REQUESTS: Dict[str, tuple] = {
    # ---------- PROCEDURE ----------
    "Отменить отметку о процедуре (unmarkProcedureCancelling)": (
        "POST", "/api/v1/procedure/unmarkProcedureCancelling",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Откатить завершённую процедуру (rollbackCompleteProcedure)": (
        "POST", "/api/v1/procedure/rollbackCompleteProcedure",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "updated": "@now_iso"
        }
    ),
    "Откатить отмену процедуры (rollbackCancelProcedure)": (
        "POST", "/api/v1/procedure/rollbackCancelProcedure",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "updated": "@now_iso"
        }
    ),
    "Запланировать процедуру (planProcedure)": (
        "POST", "/api/v1/procedure/planProcedure",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "planningDate": "@now_iso",
            "dayTimePeriod": "@config:dayTimePeriod",
            "procedureDressing": "@config:procedureDressing",
            "isDoctor": "@config:isDoctor",
            "room": "@config:room",
            "deviceId": "@config:deviceId",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "cito": "@config:cito",
            "updated": "@now_iso"
        }
    ),
    "Отметить процедуру как отменяемую (markProcedureCancelling)": (
        "POST", "/api/v1/procedure/markProcedureCancelling",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "byExecutor": "@config:byExecutor"
        }
    ),
    "Получить список процедур (getProcedures)": (
        "POST", "/api/v1/procedure/getProcedures",
        {
            "statuses": ["PLANNED", "IN_PROGRESS"],
            "careCaseId": ["@config:careCaseId"],
            "patientId": ["@config:patientId"],
            "ehrId": ["@config:ehrId"],
            "assignmentIds": ["@config:assignmentId"],
            "assignmentCompositionUids": ["@config:assignmentCompositionUid"],
            "assignmentStatuses": ["CREATED", "ASSIGNED"],
            "assignmentName": "@config:assignmentName",
            "dayTimePeriod": ["MORNING", "AFTERNOON"],
            "dateFrom": "@now_iso",
            "dateTo": "@now_iso",
            "sorting": {"field": "planningDate", "direction": "asc"}
        }
    ),
    "Деактивировать процедуру (deactivateProcedure)": (
        "POST", "/api/v1/procedure/deactivateProcedure",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "updated": "@now_iso"
        }
    ),
    "Завершить процедуру с протоколом (completeWithProtocolProcedure)": (
        "POST", "/api/v1/procedure/completeWithProtocolProcedure",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "resultCompositionUid": "@config:resultCompositionUid",
            "description": "@config:description",
            "procedureDressing": "@config:procedureDressing",
            "updated": "@now_iso"
        }
    ),
    "Завершить процедуру (completeProcedure)": (
        "POST", "/api/v1/procedure/completeProcedure",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "resultCompositionUid": "@config:resultCompositionUid",
            "description": "@config:description",
            "procedureDressing": "@config:procedureDressing",
            "updated": "@now_iso"
        }
    ),
    "Отменить процедуру (cancelProcedure)": (
        "POST", "/api/v1/procedure/cancelProcedure",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "byExecutor": "@config:byExecutor",
            "resultCompositionUid": "@config:resultCompositionUid",
            "updated": "@now_iso"
        }
    ),
    "Активировать процедуру с протоколом (activateWithProtocolProcedure)": (
        "POST", "/api/v1/procedure/activateWithProtocolProcedure",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "updated": "@now_iso"
        }
    ),
    "Активировать процедуру (activateProcedure)": (
        "POST", "/api/v1/procedure/activateProcedure",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "updated": "@now_iso"
        }
    ),
    # ---------- ASSIGNMENT ----------
    "Создать назначение (assignment)": (
        "POST", "/api/v1/assignment",
        {
            "ehrId": "@config:ehrId",
            "patientId": "@config:patientId",
            "careCaseId": "@config:careCaseId",
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "assignmentCode": "@config:assignmentCode",
            "assignmentName": "@config:assignmentName",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "assigneeId": "@config:assigneeId",
            "assigneeName": "@config:assigneeName",
            "cito": "@config:cito",
            "assignmentDate": "@now_iso",
            "updated": "@now_iso",
            "created": "@now_iso",
            "effectArea": "@config:effectArea",
            "schedule": [
                {
                    "code": "@config:scheduleCode",
                    "planningDate": "@now_iso",
                    "periodCode": "@config:periodCode",
                    "procedureDressing": "@config:procedureDressing",
                    "isDoctor": "@config:isDoctor",
                    "room": "@config:room",
                    "deviceId": "@config:deviceId"
                }
            ],
            "procedureCount": "@config:procedureCount",
            "pmuNaz": "@config:pmuNaz"
        }
    ),
    "Снять отметку о завершении назначения (unmarkProcedureAssignmentAsFinishing)": (
        "POST", "/api/v1/assignment/unmarkProcedureAssignmentAsFinishing",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Снять отметку об отмене назначения (unmarkAssignmentAsCancelling)": (
        "POST", "/api/v1/assignment/unmarkAssignmentAsCancelling",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Откатить завершение назначения (rollbackComplete)": (
        "POST", "/api/v1/assignment/rollbackComplete",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Откатить отмену назначения (rollbackCancelProcedureAssignment)": (
        "POST", "/api/v1/assignment/rollbackCancelProcedureAssignment",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Запланировать назначение (plan) - полный": (
        "POST", "/api/v1/assignment/plan",
        {
            "ehrId": "@config:ehrId",
            "patientId": "@config:patientId",
            "careCaseId": "@config:careCaseId",
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "assignmentCode": "@config:assignmentCode",
            "assignmentName": "@config:assignmentName",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "assigneeId": "@config:assigneeId",
            "assigneeName": "@config:assigneeName",
            "cito": "@config:cito",
            "assignmentDate": "@now_iso",
            "updated": "@now_iso",
            "created": "@now_iso",
            "effectArea": "@config:effectArea",
            "schedule": [
                {
                    "code": "@config:scheduleCode",
                    "planningDate": "@now_iso",
                    "periodCode": "@config:periodCode",
                    "procedureDressing": "@config:procedureDressing",
                    "isDoctor": "@config:isDoctor",
                    "room": "@config:room",
                    "deviceId": "@config:deviceId"
                }
            ],
            "procedureCount": "@config:procedureCount"
        }
    ),
    "Планирование назначения (plan) с результатом": (
        "POST", "/api/v1/assignment/plan",
        {
            "resultCompositionUid": "@config:resultCompositionUid",
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Отметить назначение как редактируемое (markAssignmentAsEditing)": (
        "POST", "/api/v1/assignment/markAssignmentAsEditing",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Отметить назначение как отменяемое (markAssignmentAsCancelling)": (
        "POST", "/api/v1/assignment/markAssignmentAsCancelling",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "byExecutor": "@config:byExecutor",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Найти назначения (find)": (
        "POST", "/api/v1/assignment/find",
        {
            "careCaseId": "@config:careCaseId",
            "assignmentIds": ["@config:assignmentId"],
            "assignmentCompositionUids": ["@config:assignmentCompositionUid"],
            "doctorId": "doctor_001",
            "doctorName": "@config:doctorName",
            "assigneeId": "@config:assigneeId",
            "executorId": "@config:executorId",
            "assignmentName": "@config:assignmentName",
            "dateFrom": "@now_iso",
            "dateTo": "@now_iso",
            "sorting": {"field": "assignmentDate", "direction": "asc"}
        }
    ),
    "Найти дубликаты назначений (findDuplicates)": (
        "POST", "/api/v1/assignment/findDuplicates",
        {
            "careCaseId": "@config:careCaseId",
            "assignmentCode": ["@config:assignmentCode", "ANOTHER_CODE"],
            "statuses": ["CREATED"],
            "period": 7
        }
    ),
    "Найти назначения между датами (findBetween)": (
        "POST", "/api/v1/assignment/findBetween",
        {
            "patientId": "@config:patientId",
            "ehrId": "@config:ehrId",
            "workplaceId": "@config:workplaceId",
            "dateFrom": "@now_iso",
            "dateTo": "@now_iso"
        }
    ),
    "Отметить назначение как выполненное (doneProcedureAssignment)": (
        "POST", "/api/v1/assignment/doneProcedureAssignment",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "byExecutor": "@config:byExecutor",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Удалить назначение (delete)": (
        "POST", "/api/v1/assignment/delete",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Деактивировать назначение (deactivateProcedureAssignment)": (
        "POST", "/api/v1/assignment/deactivateProcedureAssignment",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Завершить назначение процедуры (completeProcedureAssignment)": (
        "POST", "/api/v1/assignment/completeProcedureAssignment",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "resultCompositionUid": "@config:resultCompositionUid",
            "updated": "@now_iso",
            "completed": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Активировать назначение процедуры (activateProcedureAssignment)": (
        "POST", "/api/v1/assignment/activateProcedureAssignment",
        {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "resultCompositionUid": "@config:resultCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    ),
    "Найти назначение по CompositionUid (GET)": (
        "GET", "/api/v1/assignment/findByCompositionUid",
        {"compositionUid": "@config:assignmentCompositionUid"}
    ),
}

# Инициализация БД и загрузка конфигурации
init_config_table()
CONFIG = load_config()

class RequestApp:
    def __init__(self, root):
        self.root = root
        self.root.title("API Client для процедур и назначений")
        self.root.geometry("1200x700")
        self.config = CONFIG.copy()

        # Основной фрейм
        main_frame = ttk.Frame(root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Левая панель: список запросов
        left_frame = ttk.LabelFrame(main_frame, text="Команды")
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=5, pady=5)

        self.listbox = tk.Listbox(left_frame, width=40, height=30)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.config(yscrollcommand=scrollbar.set)

        for name in REQUESTS.keys():
            self.listbox.insert(tk.END, name)
        self.listbox.bind('<<ListboxSelect>>', self.on_select)

        # Правая панель: детали запроса
        right_frame = ttk.LabelFrame(main_frame, text="Запрос и ответ")
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Метод и URL
        top_frame = ttk.Frame(right_frame)
        top_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Label(top_frame, text="Метод:").grid(row=0, column=0, sticky=tk.W)
        self.method_var = tk.StringVar()
        self.method_entry = ttk.Entry(top_frame, textvariable=self.method_var, width=10, state='readonly')
        self.method_entry.grid(row=0, column=1, padx=5)
        ttk.Label(top_frame, text="URL:").grid(row=0, column=2, sticky=tk.W, padx=(10,0))
        self.url_var = tk.StringVar()
        self.url_entry = ttk.Entry(top_frame, textvariable=self.url_var, width=60)
        self.url_entry.grid(row=0, column=3, padx=5)

        # Область редактирования payload
        ttk.Label(right_frame, text="Payload (JSON):").pack(anchor=tk.W, padx=5, pady=(10,0))
        self.payload_text = scrolledtext.ScrolledText(right_frame, height=15, font=("Courier", 10))
        self.payload_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Кнопки управления
        btn_frame = ttk.Frame(right_frame)
        btn_frame.pack(fill=tk.X, padx=5, pady=5)
        self.send_btn = ttk.Button(btn_frame, text="Отправить", command=self.send_request)
        self.send_btn.pack(side=tk.LEFT, padx=5)
        self.reset_btn = ttk.Button(btn_frame, text="Сбросить к шаблону", command=self.reset_payload)
        self.reset_btn.pack(side=tk.LEFT, padx=5)
        self.reload_config_btn = ttk.Button(btn_frame, text="Загрузить из БД", command=self.reload_config)
        self.reload_config_btn.pack(side=tk.LEFT, padx=5)

        # Область ответа
        ttk.Label(right_frame, text="Ответ:").pack(anchor=tk.W, padx=5, pady=(10,0))
        self.response_text = scrolledtext.ScrolledText(right_frame, height=12, font=("Courier", 10))
        self.response_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.current_template = None
        self.current_method = None
        self.current_path = None

    def on_select(self, event):
        selection = self.listbox.curselection()
        if not selection:
            return
        name = self.listbox.get(selection[0])
        method, path, template = REQUESTS[name]
        self.current_method = method
        self.current_path = path
        self.current_template = template
        self.method_var.set(method)
        self.url_entry.delete(0, tk.END)
        self.url_entry.insert(0, BASE_URL + path)
        self.reset_payload()

    def reset_payload(self):
        """Показывает исходный шаблон (с маркерами) в текстовом поле."""
        if self.current_template is None:
            return
        try:
            pretty = json.dumps(self.current_template, indent=2, ensure_ascii=False)
            self.payload_text.delete(1.0, tk.END)
            self.payload_text.insert(1.0, pretty)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось отобразить шаблон: {e}")

    def reload_config(self):
        """Перезагружает config из БД и заменяет маркеры в текущем JSON."""
        try:
            new_config = load_config()
            self.config.update(new_config)
            current_text = self.payload_text.get(1.0, tk.END).strip()
            if not current_text:
                return
            payload = json.loads(current_text)
            resolved = resolve_value(payload, self.config)
            pretty = json.dumps(resolved, indent=2, ensure_ascii=False)
            self.payload_text.delete(1.0, tk.END)
            self.payload_text.insert(1.0, pretty)
            self.response_text.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] Конфигурация обновлена из БД.\n")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось обновить из БД: {e}")

    def send_request(self):
        """Отправляет запрос, используя текущий JSON как payload (параметры для GET)."""
        if self.current_method is None:
            messagebox.showwarning("Предупреждение", "Выберите команду из списка.")
            return

        try:
            payload_str = self.payload_text.get(1.0, tk.END).strip()
            payload = json.loads(payload_str) if payload_str else None
        except json.JSONDecodeError as e:
            messagebox.showerror("Ошибка JSON", f"Некорректный JSON:\n{e}")
            return

        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("Ошибка", "URL не указан")
            return

        def _send():
            self.send_btn.config(state=tk.DISABLED)
            self.response_text.insert(tk.END, f"\n--- Запрос {datetime.now().strftime('%H:%M:%S')} ---\n")
            self.response_text.insert(tk.END, f"{self.current_method} {url}\n")
            if payload:
                self.response_text.insert(tk.END, f"Payload: {json.dumps(payload, indent=2, ensure_ascii=False)}\n")
            try:
                headers = {"Content-Type": "application/json"}
                if self.current_method.upper() == "GET":
                    resp = requests.get(url, params=payload, timeout=REQUEST_TIMEOUT)
                else:
                    resp = requests.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT)
                self.response_text.insert(tk.END, f"Статус: {resp.status_code}\n")
                if resp.text:
                    try:
                        pretty_resp = json.dumps(resp.json(), indent=2, ensure_ascii=False)
                        self.response_text.insert(tk.END, f"Ответ:\n{pretty_resp}\n")
                    except:
                        self.response_text.insert(tk.END, f"Ответ (не JSON):\n{resp.text[:1000]}\n")
            except Exception as e:
                self.response_text.insert(tk.END, f"Ошибка: {e}\n")
            finally:
                self.send_btn.config(state=tk.NORMAL)
                self.response_text.see(tk.END)

        Thread(target=_send).start()

def main():
    root = tk.Tk()
    app = RequestApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()