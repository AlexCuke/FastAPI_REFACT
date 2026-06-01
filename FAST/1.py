#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для развёртывания проекта FastAPI Integration Service.
Запустите: python create_project.py
Будет создана папка fastapi_app со всеми необходимыми файлами.
"""

import os
import zipfile
import sys

PROJECT_DIR = "fastapi_app"

FILES = {
    "config.py": '''from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # API внешний
    BASE_URL: str = "http://procedure-dev.m15.dzm"
    REQUEST_TIMEOUT: int = 10

    # Elasticsearch
    ES_HOST: str = "http://elastic-dev.m15.dzm:80/"
    INDEX_NAME: str = "default_procedure-patients-list"
    SCROLL_SIZE: int = 1000
    REQUEST_TIMEOUT_ES: int = 60
    OUTPUT_JSONL: str = "export.jsonl"
    OUTPUT_CSV: str = "output_PA.csv"

    # PostgreSQL
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "mydb"
    DB_USER: str = "postgres"
    DB_PASSWORD: str = "sa"

    @property
    def DB_PARAMS(self):
        return {
            'host': self.DB_HOST,
            'port': self.DB_PORT,
            'dbname': self.DB_NAME,
            'user': self.DB_USER,
            'password': self.DB_PASSWORD,
        }

    # Имена в таблице sort_headers
    SORT_FILENAME_DB: str = "index.csv"
    SORT_INDEX_FILENAME_DB: str = "index_final"

    class Config:
        env_file = ".env"

settings = Settings()
''',

    "models.py": '''from pydantic import BaseModel
from typing import Dict, Optional, Any

class ExecuteRequest(BaseModel):
    command_name: str
    tenant_id: str
    user_id: str
    override_payload: Optional[Dict[str, Any]] = None

class ExecuteResponse(BaseModel):
    status_code: int
    response: Any
    error: Optional[str] = None

class ExportRequest(BaseModel):
    export_index_final: bool = True
''',

    "db.py": '''import asyncpg
import json
from typing import List, Dict, Optional
from config import settings

async def get_db_connection():
    return await asyncpg.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        database=settings.DB_NAME,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD
    )

async def init_config_table():
    conn = await get_db_connection()
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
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
    for key, val in default_config.items():
        await conn.execute(
            "INSERT INTO config (key, value) VALUES ($1, $2) ON CONFLICT (key) DO NOTHING",
            key, str(val)
        )
    await conn.close()

async def load_config() -> Dict[str, str]:
    conn = await get_db_connection()
    rows = await conn.fetch("SELECT key, value FROM config")
    await conn.close()
    return {row['key']: row['value'] for row in rows}

async def update_config(key: str, value: str):
    conn = await get_db_connection()
    await conn.execute(
        "INSERT INTO config (key, value) VALUES ($1, $2) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
        key, value
    )
    await conn.close()

async def get_sort_headers_from_index() -> List[str]:
    conn = await get_db_connection()
    row = await conn.fetchrow("SELECT sort_headers FROM index LIMIT 1")
    await conn.close()
    if not row or not row['sort_headers']:
        raise ValueError("Таблица index пуста или поле sort_headers не содержит значения.")
    raw = row['sort_headers'].strip()
    if raw.startswith('[') and raw.endswith(']'):
        return json.loads(raw)
    return [c.strip() for c in raw.split(',')]

async def copy_index_to_keys() -> int:
    columns = await get_sort_headers_from_index()
    conn = await get_db_connection()
    await conn.execute("DROP TABLE IF EXISTS keys")
    columns_def = ", ".join([f'"{col}" TEXT' for col in columns])
    await conn.execute(f"CREATE TABLE keys ({columns_def})")
    select_cols = ", ".join([f'"{col}"' for col in columns])
    result = await conn.execute(f"INSERT INTO keys ({select_cols}) SELECT {select_cols} FROM index")
    await conn.close()
    return int(result.split()[-1]) if result else 0

async def get_column_order_from_db(table_name: str, filename_value: str) -> Optional[List[str]]:
    conn = await get_db_connection()
    rows = await conn.fetch(f"SELECT header FROM {table_name} WHERE filename = $1 ORDER BY header", filename_value)
    await conn.close()
    return [row['header'] for row in rows] if rows else None

async def load_csv_to_table(csv_file: str, table_name: str):
    import csv, io
    if not os.path.exists(csv_file):
        print(f"Файл {csv_file} не найден")
        return
    with open(csv_file, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f, delimiter=';')
        try:
            header = next(reader)
        except StopIteration:
            return
        clean_header = [col.strip().strip('\\ufeff') for col in header]
        quoted_columns = [f'"{col}"' for col in clean_header]
    conn = await get_db_connection()
    await conn.execute(f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join([f'{col} TEXT' for col in quoted_columns])})")
    # Используем COPY через буфер
    data_buffer = io.StringIO()
    with open(csv_file, 'r', encoding='utf-8-sig') as f:
        next(f)
        for line in f:
            data_buffer.write(line)
    data_buffer.seek(0)
    await conn.copy_from(data_buffer, table_name, sep=';', columns=clean_header, quote='"')
    await conn.close()

async def load_rows_to_table_directly(rows: List[Dict], column_order: List[str], table_name: str):
    import io
    if not column_order or not rows:
        return
    conn = await get_db_connection()
    quoted_columns = [f'"{col}"' for col in column_order]
    await conn.execute(f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join([f'{col} TEXT' for col in quoted_columns])})")
    buffer = io.StringIO()
    for row in rows:
        values = [row.get(col, '') for col in column_order]
        line = ';'.join(f'"{str(v).replace(chr(34), chr(34)+chr(34))}"' for v in values)
        buffer.write(line + '\\n')
    buffer.seek(0)
    await conn.copy_from(buffer, table_name, sep=';', columns=column_order, quote='"')
    await conn.close()
''',

    "api_client.py": '''import requests
from datetime import datetime
from typing import Dict, Any, Optional, Tuple
from config import settings

def now_iso() -> str:
    return datetime.utcnow().isoformat(timespec='milliseconds') + 'Z'

def resolve_value(v: Any, config: Dict[str, str]) -> Any:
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

def substitute_markers(payload: Dict, config: Dict[str, str]) -> Dict:
    return resolve_value(payload, config)

def send_request(method: str, url: str, payload: Optional[Dict], tenant_id: str, user_id: str) -> Tuple[int, Any, str]:
    headers = {"Content-Type": "application/json", "X-Tenant-Id": tenant_id, "X-User-Id": user_id}
    try:
        if method.upper() == "GET":
            resp = requests.get(url, params=payload, headers=headers, timeout=settings.REQUEST_TIMEOUT)
        else:
            resp = requests.post(url, json=payload, headers=headers, timeout=settings.REQUEST_TIMEOUT)
        try:
            data = resp.json()
        except:
            data = resp.text
        return resp.status_code, data, None
    except Exception as e:
        return 0, None, str(e)

# ========== ШАБЛОНЫ ЗАПРОСОВ (30 штук) ==========
REQUESTS: Dict[str, Tuple[str, str, Optional[Dict]]] = {
    "Отменить отметку о процедуре (unmarkProcedureCancelling)": (
        "POST", "/api/v1/procedure/unmarkProcedureCancelling",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    "Откатить завершённую процедуру (rollbackCompleteProcedure)": (
        "POST", "/api/v1/procedure/rollbackCompleteProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "updated": "@now_iso"}
    ),
    "Откатить отмену процедуры (rollbackCancelProcedure)": (
        "POST", "/api/v1/procedure/rollbackCancelProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "updated": "@now_iso"}
    ),
    "Запланировать процедуру (planProcedure)": (
        "POST", "/api/v1/procedure/planProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "planningDate": "@now_iso", "dayTimePeriod": "@config:dayTimePeriod",
         "procedureDressing": "@config:procedureDressing", "isDoctor": "@config:isDoctor", "room": "@config:room",
         "deviceId": "@config:deviceId", "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName",
         "doctorJob": "@config:doctorJob", "cito": "@config:cito", "updated": "@now_iso"}
    ),
    "Отметить процедуру как отменяемую (markProcedureCancelling)": (
        "POST", "/api/v1/procedure/markProcedureCancelling",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "byExecutor": "@config:byExecutor"}
    ),
    "Получить список процедур (getProcedures)": (
        "POST", "/api/v1/procedure/getProcedures",
        {"statuses": ["PLANNED", "IN_PROGRESS"], "careCaseId": ["@config:careCaseId"],
         "patientId": ["@config:patientId"], "ehrId": ["@config:ehrId"],
         "assignmentIds": ["@config:assignmentId"], "assignmentCompositionUids": ["@config:assignmentCompositionUid"],
         "assignmentStatuses": ["CREATED", "ASSIGNED"], "assignmentName": "@config:assignmentName",
         "dayTimePeriod": ["MORNING", "AFTERNOON"], "dateFrom": "@now_iso", "dateTo": "@now_iso",
         "sorting": {"field": "planningDate", "direction": "asc"}}
    ),
    "Деактивировать процедуру (deactivateProcedure)": (
        "POST", "/api/v1/procedure/deactivateProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "updated": "@now_iso"}
    ),
    "Завершить процедуру с протоколом (completeWithProtocolProcedure)": (
        "POST", "/api/v1/procedure/completeWithProtocolProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "resultCompositionUid": "@config:resultCompositionUid", "description": "@config:description",
         "procedureDressing": "@config:procedureDressing", "updated": "@now_iso"}
    ),
    "Завершить процедуру (completeProcedure)": (
        "POST", "/api/v1/procedure/completeProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "resultCompositionUid": "@config:resultCompositionUid", "description": "@config:description",
         "procedureDressing": "@config:procedureDressing", "updated": "@now_iso"}
    ),
    "Отменить процедуру (cancelProcedure)": (
        "POST", "/api/v1/procedure/cancelProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "byExecutor": "@config:byExecutor", "resultCompositionUid": "@config:resultCompositionUid",
         "updated": "@now_iso"}
    ),
    "Активировать процедуру с протоколом (activateWithProtocolProcedure)": (
        "POST", "/api/v1/procedure/activateWithProtocolProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "updated": "@now_iso"}
    ),
    "Активировать процедуру (activateProcedure)": (
        "POST", "/api/v1/procedure/activateProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "updated": "@now_iso"}
    ),
    "Создать назначение (assignment)": (
        "POST", "/api/v1/assignment",
        {"ehrId": "@config:ehrId", "patientId": "@config:patientId", "careCaseId": "@config:careCaseId",
         "assignmentCompositionUid": "@config:assignmentCompositionUid", "assignmentCode": "@config:assignmentCode",
         "assignmentName": "@config:assignmentName", "workplaceId": "@config:workplaceId",
         "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob", "assigneeId": "@config:assigneeId",
         "assigneeName": "@config:assigneeName", "cito": "@config:cito", "assignmentDate": "@now_iso",
         "updated": "@now_iso", "created": "@now_iso", "effectArea": "@config:effectArea",
         "schedule": [{"code": "@config:scheduleCode", "planningDate": "@now_iso", "periodCode": "@config:periodCode",
                       "procedureDressing": "@config:procedureDressing", "isDoctor": "@config:isDoctor",
                       "room": "@config:room", "deviceId": "@config:deviceId"}],
         "procedureCount": "@config:procedureCount", "pmuNaz": "@config:pmuNaz"}
    ),
    "Снять отметку о завершении назначения (unmarkProcedureAssignmentAsFinishing)": (
        "POST", "/api/v1/assignment/unmarkProcedureAssignmentAsFinishing",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    "Снять отметку об отмене назначения (unmarkAssignmentAsCancelling)": (
        "POST", "/api/v1/assignment/unmarkAssignmentAsCancelling",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "workplaceId": "@config:workplaceId",
         "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    "Откатить завершение назначения (rollbackComplete)": (
        "POST", "/api/v1/assignment/rollbackComplete",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    "Откатить отмену назначения (rollbackCancelProcedureAssignment)": (
        "POST", "/api/v1/assignment/rollbackCancelProcedureAssignment",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    "Запланировать назначение (plan) - полный": (
        "POST", "/api/v1/assignment/plan",
        {"ehrId": "@config:ehrId", "patientId": "@config:patientId", "careCaseId": "@config:careCaseId",
         "assignmentCompositionUid": "@config:assignmentCompositionUid", "assignmentCode": "@config:assignmentCode",
         "assignmentName": "@config:assignmentName", "workplaceId": "@config:workplaceId",
         "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob", "assigneeId": "@config:assigneeId",
         "assigneeName": "@config:assigneeName", "cito": "@config:cito", "assignmentDate": "@now_iso",
         "updated": "@now_iso", "created": "@now_iso", "effectArea": "@config:effectArea",
         "schedule": [{"code": "@config:scheduleCode", "planningDate": "@now_iso", "periodCode": "@config:periodCode",
                       "procedureDressing": "@config:procedureDressing", "isDoctor": "@config:isDoctor",
                       "room": "@config:room", "deviceId": "@config:deviceId"}],
         "procedureCount": "@config:procedureCount"}
    ),
    "Планирование назначения (plan) с результатом": (
        "POST", "/api/v1/assignment/plan",
        {"resultCompositionUid": "@config:resultCompositionUid", "assignmentCompositionUid": "@config:assignmentCompositionUid",
         "updated": "@now_iso", "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName",
         "doctorJob": "@config:doctorJob"}
    ),
    "Отметить назначение как редактируемое (markAssignmentAsEditing)": (
        "POST", "/api/v1/assignment/markAssignmentAsEditing",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    "Отметить назначение как отменяемое (markAssignmentAsCancelling)": (
        "POST", "/api/v1/assignment/markAssignmentAsCancelling",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "byExecutor": "@config:byExecutor",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    "Найти назначения (find)": (
        "POST", "/api/v1/assignment/find",
        {"careCaseId": "@config:careCaseId", "assignmentIds": ["@config:assignmentId"],
         "assignmentCompositionUids": ["@config:assignmentCompositionUid"], "doctorId": "doctor_001",
         "doctorName": "@config:doctorName", "assigneeId": "@config:assigneeId", "executorId": "@config:executorId",
         "assignmentName": "@config:assignmentName", "dateFrom": "@now_iso", "dateTo": "@now_iso",
         "sorting": {"field": "assignmentDate", "direction": "asc"}}
    ),
    "Найти дубликаты назначений (findDuplicates)": (
        "POST", "/api/v1/assignment/findDuplicates",
        {"careCaseId": "@config:careCaseId", "assignmentCode": ["@config:assignmentCode", "ANOTHER_CODE"],
         "statuses": ["CREATED"], "period": 7}
    ),
    "Найти назначения между датами (findBetween)": (
        "POST", "/api/v1/assignment/findBetween",
        {"patientId": "@config:patientId", "ehrId": "@config:ehrId", "workplaceId": "@config:workplaceId",
         "dateFrom": "@now_iso", "dateTo": "@now_iso"}
    ),
    "Отметить назначение как выполненное (doneProcedureAssignment)": (
        "POST", "/api/v1/assignment/doneProcedureAssignment",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "byExecutor": "@config:byExecutor", "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName",
         "doctorJob": "@config:doctorJob"}
    ),
    "Удалить назначение (delete)": (
        "POST", "/api/v1/assignment/delete",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    "Деактивировать назначение (deactivateProcedureAssignment)": (
        "POST", "/api/v1/assignment/deactivateProcedureAssignment",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    "Завершить назначение процедуры (completeProcedureAssignment)": (
        "POST", "/api/v1/assignment/completeProcedureAssignment",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "resultCompositionUid": "@config:resultCompositionUid",
         "updated": "@now_iso", "completed": "@now_iso", "workplaceId": "@config:workplaceId",
         "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    "Активировать назначение процедуры (activateProcedureAssignment)": (
        "POST", "/api/v1/assignment/activateProcedureAssignment",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "resultCompositionUid": "@config:resultCompositionUid",
         "updated": "@now_iso", "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName",
         "doctorJob": "@config:doctorJob"}
    ),
    "Найти назначение по CompositionUid (GET)": (
        "GET", "/api/v1/assignment/findByCompositionUid",
        {"compositionUid": "@config:assignmentCompositionUid"}
    ),
}

def get_requests_list():
    return list(REQUESTS.keys())

def get_request_template(name: str):
    return REQUESTS.get(name, (None, None, None))
''',

    "elastic_export.py": '''import asyncio
import csv
import json
import os
from elasticsearch import AsyncElasticsearch
from config import settings
from db import get_column_order_from_db, load_csv_to_table, load_rows_to_table_directly

# === Трансформация данных ===
def flatten_dict(obj, parent_key='', sep='.'):
    items = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            if isinstance(v, dict):
                items.update(flatten_dict(v, new_key, sep=sep))
            elif isinstance(v, list):
                items[new_key] = json.dumps(v, ensure_ascii=False)
            else:
                items[new_key] = str(v) if v is not None else ''
    else:
        items[parent_key] = str(obj) if obj is not None else ''
    return items

def extract_base_parts(obj):
    base = {}
    if 'entityId' in obj:
        base['entityId'] = obj['entityId']
    data = obj.get('data')
    if not isinstance(data, dict):
        return base
    for section in ('patientMovement', 'hospitalCard', 'careCase'):
        if section in data and isinstance(data[section], dict):
            base.update(flatten_dict(data[section], section))
    pa = data.get('procedureAssignment')
    if isinstance(pa, dict):
        pa_without_elements = {k: v for k, v in pa.items() if k != 'elements'}
        base.update(flatten_dict(pa_without_elements, 'procedureAssignment'))
    return base

def explode_row(obj):
    base = extract_base_parts(obj)
    data = obj.get('data')
    if not isinstance(data, dict):
        return [base] if base else []
    pa = data.get('procedureAssignment')
    if not isinstance(pa, dict):
        return [base] if base else []
    elements = pa.get('elements')
    if not isinstance(elements, list) or len(elements) == 0:
        return [base] if base else []
    rows = []
    for elem in elements:
        if isinstance(elem, dict):
            elem_flat = flatten_dict(elem, 'procedureAssignment.elements')
        else:
            elem_flat = {'procedureAssignment.elements': str(elem) if elem is not None else ''}
        row = {**base, **elem_flat}
        rows.append(row)
    return rows

def write_csv_normal(filename, rows, all_keys, column_order):
    if column_order:
        final_fields = [col for col in column_order if col in all_keys]
        missing_fields = sorted(all_keys - set(final_fields))
        final_fields.extend(missing_fields)
    else:
        final_fields = sorted(all_keys)
    with open(filename, 'w', encoding='utf-8-sig', newline='') as outfile:
        writer = csv.DictWriter(
            outfile, fieldnames=final_fields, delimiter=';',
            restval='', extrasaction='ignore', quoting=csv.QUOTE_ALL
        )
        writer.writeheader()
        writer.writerows(rows)
    return final_fields

# === Основной экспорт ===
async def run_export(export_index_final: bool = True):
    es = AsyncElasticsearch([settings.ES_HOST], verify_certs=False)
    try:
        response = await es.search(
            index=settings.INDEX_NAME,
            scroll=f"{settings.REQUEST_TIMEOUT_ES}m",
            size=settings.SCROLL_SIZE,
            query={"match_all": {}},
            request_timeout=settings.REQUEST_TIMEOUT_ES
        )
        scroll_id = response["_scroll_id"]
        total = response["hits"]["total"]["value"]
        print(f"Индекс {settings.INDEX_NAME}, документов: {total}")

        rows = []
        all_keys = set()
        processed = 0

        with open(settings.OUTPUT_JSONL, "w", encoding="utf-8") as jsonl_file:
            while True:
                hits = response["hits"]["hits"]
                if not hits:
                    break
                for hit in hits:
                    source = hit["_source"]
                    jsonl_file.write(json.dumps(source, ensure_ascii=False) + "\\n")
                    if not isinstance(source, dict):
                        continue
                    data = source.get('data')
                    if not isinstance(data, dict) or 'procedureAssignment' not in data:
                        continue
                    exploded = explode_row(source)
                    for row in exploded:
                        if any(key.startswith('careCase.') for key in row.keys()):
                            rows.append(row)
                            all_keys.update(row.keys())
                processed += len(hits)
                print(f"Обработано {processed} / {total} документов, накоплено {len(rows)} строк")
                response = await es.scroll(scroll_id=scroll_id, scroll=f"{settings.REQUEST_TIMEOUT_ES}m")
                scroll_id = response["_scroll_id"]
        await es.clear_scroll(scroll_id=scroll_id)

        if not rows:
            print("Нет строк с procedureAssignment и careCase.")
            return

        # Загрузка в таблицу index через CSV
        col_order_pa = await get_column_order_from_db('sort_headers', settings.SORT_FILENAME_DB)
        final_pa = write_csv_normal(settings.OUTPUT_CSV, rows, all_keys, col_order_pa)
        print(f"Создан {settings.OUTPUT_CSV}: {len(rows)} строк, {len(final_pa)} столбцов")
        await load_csv_to_table(settings.OUTPUT_CSV, 'index')

        if export_index_final:
            col_order_index = await get_column_order_from_db('sort_headers', settings.SORT_INDEX_FILENAME_DB)
            if col_order_index:
                await load_rows_to_table_directly(rows, col_order_index, 'index_final')
                print(f"Загружено {len(rows)} строк в index_final")
            else:
                print("Нет порядка колонок для index_final")
    finally:
        await es.close()

if __name__ == "__main__":
    asyncio.run(run_export())
''',

    "import_headers.py": '''import asyncio
import csv
import os
import asyncpg
from config import settings

FILE_MAPPING = {
    'sort.csv': 'index',
    'sort_index.csv': 'index_final',
    'keys.csv': 'keys'
}
TABLE_NAME = 'sort_headers'

async def load_headers_to_table():
    conn = await asyncpg.connect(**settings.DB_PARAMS)
    await conn.execute(f"CREATE TABLE IF NOT EXISTS {TABLE_NAME} (filename TEXT, header TEXT)")
    await conn.execute(f"DELETE FROM {TABLE_NAME}")
    inserted = 0
    for filepath, new_name in FILE_MAPPING.items():
        if not os.path.exists(filepath):
            print(f"Файл {filepath} не найден, пропускаем.")
            continue
        with open(filepath, 'r', encoding='utf-8-sig') as f:
            reader = csv.reader(f, delimiter=';')
            try:
                raw_headers = next(reader)
            except StopIteration:
                print(f"Файл {filepath} пуст, пропускаем.")
                continue
            clean_headers = []
            for col in raw_headers:
                col = col.strip().strip('\\ufeff')
                if col:
                    clean_headers.append(col)
            for header in clean_headers:
                await conn.execute(f"INSERT INTO {TABLE_NAME} (filename, header) VALUES ($1, $2)", new_name, header)
                inserted += 1
    print(f"Загружено {inserted} заголовков в таблицу {TABLE_NAME}")
    rows = await conn.fetch(f"SELECT * FROM {TABLE_NAME} LIMIT 5")
    for row in rows:
        print(f"  {row['filename']} -> {row['header']}")
    await conn.close()

if __name__ == "__main__":
    asyncio.run(load_headers_to_table())
''',

    "main.py": '''from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse
from config import settings
from db import init_config_table, load_config, copy_index_to_keys, update_config
from api_client import get_requests_list, get_request_template, substitute_markers, send_request
from elastic_export import run_export
from models import ExecuteRequest, ExecuteResponse, ExportRequest

app = FastAPI(title="API Integration Service")

@app.on_event("startup")
async def startup():
    await init_config_table()

@app.get("/config")
async def get_config():
    return await load_config()

@app.put("/config/{key}")
async def set_config(key: str, value: str):
    await update_config(key, value)
    return {"key": key, "value": value}

@app.get("/commands")
async def list_commands():
    return {"commands": get_requests_list()}

@app.post("/execute", response_model=ExecuteResponse)
async def execute_command(req: ExecuteRequest):
    method, path, template = get_request_template(req.command_name)
    if not method:
        raise HTTPException(status_code=404, detail="Command not found")
    payload = req.override_payload if req.override_payload is not None else template
    if payload is None:
        payload = {}
    config = await load_config()
    resolved_payload = substitute_markers(payload, config)

    def has_markers(obj):
        if isinstance(obj, str) and (obj.startswith('@config:') or obj == '@now_iso'):
            return True
        if isinstance(obj, dict):
            return any(has_markers(v) for v in obj.values())
        if isinstance(obj, list):
            return any(has_markers(i) for i in obj)
        return False

    if has_markers(resolved_payload):
        raise HTTPException(status_code=400, detail="Unresolved markers remain, please update config")

    url = settings.BASE_URL + path
    status, data, err = send_request(method, url, resolved_payload, req.tenant_id, req.user_id)
    return ExecuteResponse(status_code=status, response=data, error=err)

@app.post("/export")
async def export_elastic(background_tasks: BackgroundTasks, req: ExportRequest):
    background_tasks.add_task(run_export, export_index_final=req.export_index_final)
    return {"message": "Export started in background"}

@app.post("/create_keys")
async def create_keys():
    try:
        count = await copy_index_to_keys()
        return {"message": f"Table 'keys' created and populated with {count} rows"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/", response_class=HTMLResponse)
async def index():
    return """
    <html>
        <head><title>API Integration Service</title></head>
        <body>
            <h1>API Integration Service</h1>
            <p><a href="/docs">OpenAPI documentation</a></p>
            <p>Endpoints:</p>
            <ul>
                <li>GET /config - view configuration</li>
                <li>PUT /config/{key} - update config</li>
                <li>GET /commands - list available commands</li>
                <li>POST /execute - execute a command</li>
                <li>POST /export - start Elasticsearch export</li>
                <li>POST /create_keys - create keys table from index</li>
            </ul>
        </body>
    </html>
    """
''',

    "requirements.txt": '''fastapi==0.104.1
uvicorn[standard]==0.24.0
asyncpg==0.29.0
elasticsearch==8.11.0
requests==2.31.0
pydantic-settings==2.1.0
''',

    "README.md": '''# FastAPI Integration Service

## Установка и запуск

1. Установите зависимости:

2. Убедитесь, что PostgreSQL запущен и параметры подключения в `config.py` верны.

3. Запустите сервер:

4. Откройте в браузере http://localhost:8000/docs для интерактивной документации.

## Основные эндпоинты

- `GET /config` – получить все настройки
- `PUT /config/{key}` – обновить настройку
- `GET /commands` – список доступных команд (шаблонов запросов)
- `POST /execute` – выполнить команду
- `POST /export` – запустить экспорт из Elasticsearch в БД
- `POST /create_keys` – создать таблицу `keys` из `index`

## Пример вызова команды

```bash
curl -X POST "http://localhost:8000/execute" \\
-H "Content-Type: application/json" \\
-d '{
 "command_name": "Отменить отметку о процедуре (unmarkProcedureCancelling)",
 "tenant_id": "14932313369",
 "user_id": "1"
}'