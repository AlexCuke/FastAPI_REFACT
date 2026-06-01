#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для развёртывания проекта FastAPI Integration Service.
Создает директорию fastapi_app со всеми необходимыми файлами.
"""

import os

PROJECT_DIR = "fastapi_app"

FILES = {
    "requirements.txt": """fastapi>=0.110.0
uvicorn[standard]>=0.29.0
asyncpg>=0.29.0
elasticsearch[async]>=8.11.0
httpx>=0.27.0
pydantic-settings>=2.2.0
pydantic>=2.6.0
jinja2>=3.1.0
""",

    "app/__init__.py": "",

    "app/config.py": """from pydantic_settings import BaseSettings, SettingsConfigDict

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

    # Имена в таблице sort_headers
    SORT_FILENAME_DB: str = "index.csv"
    SORT_INDEX_FILENAME_DB: str = "index_final"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
""",

    "app/models.py": """from pydantic import BaseModel, ConfigDict
from typing import Dict, Any, Optional

class ExecuteRequest(BaseModel):
    command_name: str
    tenant_id: str
    user_id: str
    override_payload: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)

class ExecuteResponse(BaseModel):
    status_code: int
    response: Any
    error: Optional[str] = None

class ExportRequest(BaseModel):
    export_index_final: bool = True

class TemplateBase(BaseModel):
    name: str
    method: str
    path: str
    payload: Dict[str, Any]

class TemplateResponse(TemplateBase):
    id: int
""",

    "app/db.py": """from typing import AsyncGenerator
import asyncpg
from app.config import settings

class DatabaseSessionManager:
    def __init__(self):
        self.pool: asyncpg.Pool | None = None

    async def connect(self):
        self.pool = await asyncpg.create_pool(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            database=settings.DB_NAME,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            min_size=5,
            max_size=20
        )

    async def disconnect(self):
        if self.pool:
            await self.pool.close()

db_manager = DatabaseSessionManager()

async def get_db() -> AsyncGenerator[asyncpg.Connection, None]:
    if not db_manager.pool:
        raise RuntimeError("Database pool is not initialized")
    async with db_manager.pool.acquire() as connection:
        yield connection
""",

    "app/default_templates.py": """# -*- coding: utf-8 -*-

DEFAULT_TEMPLATES = [
    {
        "name": "Отменить отметку о процедуре (unmarkProcedureCancelling)",
        "method": "POST",
        "path": "/api/v1/procedure/unmarkProcedureCancelling",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Откатить завершённую процедуру (rollbackCompleteProcedure)",
        "method": "POST",
        "path": "/api/v1/procedure/rollbackCompleteProcedure",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "updated": "@now_iso"
        }
    },
    {
        "name": "Откатить отмену процедуры (rollbackCancelProcedure)",
        "method": "POST",
        "path": "/api/v1/procedure/rollbackCancelProcedure",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "updated": "@now_iso"
        }
    },
    {
        "name": "Запланировать процедуру (planProcedure)",
        "method": "POST",
        "path": "/api/v1/procedure/planProcedure",
        "payload": {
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
    },
    {
        "name": "Отметить процедуру как отменяемую (markProcedureCancelling)",
        "method": "POST",
        "path": "/api/v1/procedure/markProcedureCancelling",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "byExecutor": "@config:byExecutor"
        }
    },
    {
        "name": "Получить список процедур (getProcedures)",
        "method": "POST",
        "path": "/api/v1/procedure/getProcedures",
        "payload": {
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
    },
    {
        "name": "Деактивировать процедуру (deactivateProcedure)",
        "method": "POST",
        "path": "/api/v1/procedure/deactivateProcedure",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "updated": "@now_iso"
        }
    },
    {
        "name": "Завершить процедуру с протоколом (completeWithProtocolProcedure)",
        "method": "POST",
        "path": "/api/v1/procedure/completeWithProtocolProcedure",
        "payload": {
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
    },
    {
        "name": "Завершить процедуру (completeProcedure)",
        "method": "POST",
        "path": "/api/v1/procedure/completeProcedure",
        "payload": {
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
    },
    {
        "name": "Отменить процедуру (cancelProcedure)",
        "method": "POST",
        "path": "/api/v1/procedure/cancelProcedure",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "byExecutor": "@config:byExecutor",
            "resultCompositionUid": "@config:resultCompositionUid",
            "updated": "@now_iso"
        }
    },
    {
        "name": "Активировать процедуру с протоколом (activateWithProtocolProcedure)",
        "method": "POST",
        "path": "/api/v1/procedure/activateWithProtocolProcedure",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "updated": "@now_iso"
        }
    },
    {
        "name": "Активировать процедуру (activateProcedure)",
        "method": "POST",
        "path": "/api/v1/procedure/activateProcedure",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "code": "@config:code",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob",
            "updated": "@now_iso"
        }
    },
    {
        "name": "Создать назначение (assignment)",
        "method": "POST",
        "path": "/api/v1/assignment",
        "payload": {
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
            "schedule": [{
                "code": "@config:scheduleCode",
                "planningDate": "@now_iso",
                "periodCode": "@config:periodCode",
                "procedureDressing": "@config:procedureDressing",
                "isDoctor": "@config:isDoctor",
                "room": "@config:room",
                "deviceId": "@config:deviceId"
            }],
            "procedureCount": "@config:procedureCount",
            "pmuNaz": "@config:pmuNaz"
        }
    },
    {
        "name": "Снять отметку о завершении назначения (unmarkProcedureAssignmentAsFinishing)",
        "method": "POST",
        "path": "/api/v1/assignment/unmarkProcedureAssignmentAsFinishing",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Снять отметку об отмене назначения (unmarkAssignmentAsCancelling)",
        "method": "POST",
        "path": "/api/v1/assignment/unmarkAssignmentAsCancelling",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Откатить завершение назначения (rollbackComplete)",
        "method": "POST",
        "path": "/api/v1/assignment/rollbackComplete",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Откатить отмену назначения (rollbackCancelProcedureAssignment)",
        "method": "POST",
        "path": "/api/v1/assignment/rollbackCancelProcedureAssignment",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Запланировать назначение (plan) - полный",
        "method": "POST",
        "path": "/api/v1/assignment/plan",
        "payload": {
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
            "schedule": [{
                "code": "@config:scheduleCode",
                "planningDate": "@now_iso",
                "periodCode": "@config:periodCode",
                "procedureDressing": "@config:procedureDressing",
                "isDoctor": "@config:isDoctor",
                "room": "@config:room",
                "deviceId": "@config:deviceId"
            }],
            "procedureCount": "@config:procedureCount"
        }
    },
    {
        "name": "Планирование назначения (plan) с результатом",
        "method": "POST",
        "path": "/api/v1/assignment/plan",
        "payload": {
            "resultCompositionUid": "@config:resultCompositionUid",
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Отметить назначение как редактируемое (markAssignmentAsEditing)",
        "method": "POST",
        "path": "/api/v1/assignment/markAssignmentAsEditing",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Отметить назначение как отменяемое (markAssignmentAsCancelling)",
        "method": "POST",
        "path": "/api/v1/assignment/markAssignmentAsCancelling",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "byExecutor": "@config:byExecutor",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Найти назначения (find)",
        "method": "POST",
        "path": "/api/v1/assignment/find",
        "payload": {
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
    },
    {
        "name": "Найти дубликаты назначений (findDuplicates)",
        "method": "POST",
        "path": "/api/v1/assignment/findDuplicates",
        "payload": {
            "careCaseId": "@config:careCaseId",
            "assignmentCode": ["@config:assignmentCode", "ANOTHER_CODE"],
            "statuses": ["CREATED"],
            "period": 7
        }
    },
    {
        "name": "Найти назначения между датами (findBetween)",
        "method": "POST",
        "path": "/api/v1/assignment/findBetween",
        "payload": {
            "patientId": "@config:patientId",
            "ehrId": "@config:ehrId",
            "workplaceId": "@config:workplaceId",
            "dateFrom": "@now_iso",
            "dateTo": "@now_iso"
        }
    },
    {
        "name": "Отметить назначение как выполненное (doneProcedureAssignment)",
        "method": "POST",
        "path": "/api/v1/assignment/doneProcedureAssignment",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "byExecutor": "@config:byExecutor",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Удалить назначение (delete)",
        "method": "POST",
        "path": "/api/v1/assignment/delete",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Деактивировать назначение (deactivateProcedureAssignment)",
        "method": "POST",
        "path": "/api/v1/assignment/deactivateProcedureAssignment",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Завершить назначение процедуры (completeProcedureAssignment)",
        "method": "POST",
        "path": "/api/v1/assignment/completeProcedureAssignment",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "resultCompositionUid": "@config:resultCompositionUid",
            "updated": "@now_iso",
            "completed": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Активировать назначение процедуры (activateProcedureAssignment)",
        "method": "POST",
        "path": "/api/v1/assignment/activateProcedureAssignment",
        "payload": {
            "assignmentCompositionUid": "@config:assignmentCompositionUid",
            "resultCompositionUid": "@config:resultCompositionUid",
            "updated": "@now_iso",
            "workplaceId": "@config:workplaceId",
            "doctorName": "@config:doctorName",
            "doctorJob": "@config:doctorJob"
        }
    },
    {
        "name": "Найти назначение по CompositionUid (GET)",
        "method": "GET",
        "path": "/api/v1/assignment/findByCompositionUid",
        "payload": {
            "compositionUid": "@config:assignmentCompositionUid"
        }
    }
]
""",

    "app/db_ops.py": """import json
from typing import Dict, List, Optional, Any
import asyncpg

async def init_config_table(conn: asyncpg.Connection):
    await conn.execute(\"\"\"
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    \"\"\")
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

async def init_templates_table(conn: asyncpg.Connection):
    await conn.execute(\"\"\"
        CREATE TABLE IF NOT EXISTS request_templates (
            id SERIAL PRIMARY KEY,
            name TEXT UNIQUE NOT NULL,
            method TEXT NOT NULL,
            path TEXT NOT NULL,
            payload JSONB NOT NULL
        )
    \"\"\")
    count = await conn.fetchval("SELECT COUNT(*) FROM request_templates")
    if count == 0:
        from app.default_templates import DEFAULT_TEMPLATES
        for tmpl in DEFAULT_TEMPLATES:
            await conn.execute(
                "INSERT INTO request_templates (name, method, path, payload) VALUES ($1, $2, $3, $4)",
                tmpl['name'], tmpl['method'], tmpl['path'], json.dumps(tmpl['payload'])
            )

async def load_config(conn: asyncpg.Connection) -> Dict[str, str]:
    rows = await conn.fetch("SELECT key, value FROM config")
    return {row['key']: row['value'] for row in rows}

async def update_config_value(conn: asyncpg.Connection, key: str, value: str):
    await conn.execute(
        "INSERT INTO config (key, value) VALUES ($1, $2) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
        key, value
    )

async def get_sort_headers_from_index(conn: asyncpg.Connection) -> List[str]:
    row = await conn.fetchrow("SELECT sort_headers FROM index LIMIT 1")
    if not row or not row['sort_headers']:
        raise ValueError("Таблица index пуста или поле sort_headers не содержит значения.")
    raw = row['sort_headers'].strip()
    if raw.startswith('[') and raw.endswith(']'):
        return json.loads(raw)
    return [c.strip() for c in raw.split(',')]

async def copy_index_to_keys(conn: asyncpg.Connection) -> int:
    columns = await get_sort_headers_from_index(conn)
    await conn.execute("DROP TABLE IF EXISTS keys")
    columns_def = ", ".join([f'"{col}" TEXT' for col in columns])
    await conn.execute(f"CREATE TABLE keys ({columns_def})")
    select_cols = ", ".join([f'"{col}"' for col in columns])
    result = await conn.execute(f"INSERT INTO keys ({select_cols}) SELECT {select_cols} FROM index")
    return int(result.split()[-1]) if result else 0

async def get_column_order_from_db(conn: asyncpg.Connection, table_name: str, filename_value: str) -> Optional[List[str]]:
    rows = await conn.fetch(f"SELECT header FROM {table_name} WHERE filename = $1 ORDER BY header", filename_value)
    return [row['header'] for row in rows] if rows else None

async def load_csv_to_table_async(conn: asyncpg.Connection, csv_file: str, table_name: str):
    import csv, os
    if not os.path.exists(csv_file):
        raise FileNotFoundError(f"Файл {csv_file} не найден")
    with open(csv_file, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f, delimiter=';')
        try:
            header = next(reader)
        except StopIteration:
            return
        clean_header = [col.strip().strip('\\ufeff') for col in header]
        quoted_columns = [f'"{col}"' for col in clean_header]
    
    await conn.execute(f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join([f'{col} TEXT' for col in quoted_columns])})")
    
    records = []
    with open(csv_file, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f, delimiter=';')
        next(reader)
        for row in reader:
            records.append(tuple(row))
            
    if records:
        await conn.copy_records_to_table(table_name, records=records, columns=clean_header)

async def load_rows_to_table_directly_async(conn: asyncpg.Connection, rows: List[Dict], column_order: List[str], table_name: str):
    if not column_order or not rows:
        return
    quoted_columns = [f'"{col}"' for col in column_order]
    await conn.execute(f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join([f'{col} TEXT' for col in quoted_columns])})")
    
    records = []
    for row in rows:
        records.append(tuple(str(row.get(col, '')) for col in column_order))
    
    if records:
        await conn.copy_records_to_table(table_name, records=records, columns=column_order)

async def get_all_templates_db(conn: asyncpg.Connection) -> List[asyncpg.Record]:
    return await conn.fetch("SELECT id, name, method, path, payload FROM request_templates ORDER BY id")

async def get_template_by_name_db(conn: asyncpg.Connection, name: str) -> Optional[asyncpg.Record]:
    return await conn.fetchrow("SELECT id, name, method, path, payload FROM request_templates WHERE name = $1", name)
""",

    "app/api_client.py": """import httpx
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple
from app.config import settings

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace("+00:00", "Z")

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

def substitute_markers(payload: Dict[str, Any], config: Dict[str, str]) -> Dict[str, Any]:
    return resolve_value(payload, config)

async def send_request_async(
    method: str, 
    url: str, 
    payload: Optional[Dict[str, Any]], 
    tenant_id: str, 
    user_id: str
) -> Tuple[int, Any, Optional[str]]:
    headers = {
        "Content-Type": "application/json", 
        "X-Tenant-Id": tenant_id, 
        "X-User-Id": user_id
    }
    async with httpx.AsyncClient(timeout=settings.REQUEST_TIMEOUT) as client:
        try:
            if method.upper() == "GET":
                resp = await client.get(url, params=payload, headers=headers)
            else:
                resp = await client.post(url, json=payload, headers=headers)
            
            try:
                data = resp.json()
            except ValueError:
                data = resp.text
            return resp.status_code, data, None
        except Exception as e:
            return 0, None, str(e)
""",

    "app/elastic_export.py": """import json
import csv
from elasticsearch import AsyncElasticsearch
from app.config import settings
from app.db import db_manager
import app.db_ops as db_ops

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
        print(f"Elasticsearch index: {settings.INDEX_NAME}, Total documents: {total}")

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
                print(f"Processed: {processed}/{total} docs, Accumulating {len(rows)} rows.")
                response = await es.scroll(scroll_id=scroll_id, scroll=f"{settings.REQUEST_TIMEOUT_ES}m")
                scroll_id = response["_scroll_id"]
        await es.clear_scroll(scroll_id=scroll_id)

        if not rows:
            print("No matching records found to insert.")
            return

        async with db_manager.pool.acquire() as conn:
            col_order_pa = await db_ops.get_column_order_from_db(conn, 'sort_headers', settings.SORT_FILENAME_DB)
            final_pa = write_csv_normal(settings.OUTPUT_CSV, rows, all_keys, col_order_pa)
            print(f"Created {settings.OUTPUT_CSV}: {len(rows)} rows, {len(final_pa)} cols.")
            await db_ops.load_csv_to_table_async(conn, settings.OUTPUT_CSV, 'index')

            if export_index_final:
                col_order_index = await db_ops.get_column_order_from_db(conn, 'sort_headers', settings.SORT_INDEX_FILENAME_DB)
                if col_order_index:
                    await db_ops.load_rows_to_table_directly_async(conn, rows, col_order_index, 'index_final')
                    print(f"Direct loaded {len(rows)} rows into table 'index_final'")
                else:
                    print("Missing column sort headers mapping for 'index_final'")
    finally:
        await es.close()

async def export_to_keys_job():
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

        rows = []
        all_keys = set()

        while True:
            hits = response["hits"]["hits"]
            if not hits:
                break
            for hit in hits:
                source = hit["_source"]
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
            response = await es.scroll(scroll_id=scroll_id, scroll=f"{settings.REQUEST_TIMEOUT_ES}m")
            scroll_id = response["_scroll_id"]
        await es.clear_scroll(scroll_id=scroll_id)

        if not rows:
            print("No keys records extracted.")
            return

        async with db_manager.pool.acquire() as conn:
            column_order = await db_ops.get_sort_headers_from_index(conn)
            if not column_order:
                print("Aborting. Failed to retrieve sort order headers.")
                return
            await db_ops.load_rows_to_table_directly_async(conn, rows, column_order, 'keys')
            print(f"Successfully finalized keys export, populated {len(rows)} records.")
    except Exception as e:
        print(f"Failed keys export execution: {e}")
    finally:
        await es.close()
""",

    "app/routers/__init__.py": "",

    "app/routers/config.py": """from fastapi import APIRouter, Depends, HTTPException
import asyncpg
from app.db import get_db
import app.db_ops as db_ops

router = APIRouter(prefix="/config", tags=["Configuration"])

@router.get("")
async def get_config(conn: asyncpg.Connection = Depends(get_db)):
    return await db_ops.load_config(conn)

@router.put("/{key}")
async def set_config(key: str, value: str, conn: asyncpg.Connection = Depends(get_db)):
    await db_ops.update_config_value(conn, key, value)
    return {"key": key, "value": value}
""",

    "app/routers/commands.py": """from fastapi import APIRouter, Depends, HTTPException
import asyncpg
from typing import List, Dict, Any
from app.db import get_db
from app.models import ExecuteRequest, ExecuteResponse
from app.api_client import substitute_markers, send_request_async
from app.config import settings
import app.db_ops as db_ops

router = APIRouter(tags=["Integration Commands"])

@router.get("/commands", response_model=Dict[str, List[str]])
async def list_commands(conn: asyncpg.Connection = Depends(get_db)):
    records = await db_ops.get_all_templates_db(conn)
    return {"commands": [r['name'] for r in records]}

@router.get("/template/{command_name}")
async def get_template(command_name: str, conn: asyncpg.Connection = Depends(get_db)):
    record = await db_ops.get_template_by_name_db(conn, command_name)
    if not record:
        raise HTTPException(status_code=404, detail="Template not found")
    import json
    return {"template": json.loads(record['payload'])}

@router.post("/resolve")
async def resolve_markers(payload: dict, conn: asyncpg.Connection = Depends(get_db)):
    config = await db_ops.load_config(conn)
    resolved = substitute_markers(payload, config)
    return {"resolved": resolved}

@router.post("/execute", response_model=ExecuteResponse)
async def execute_command(req: ExecuteRequest, conn: asyncpg.Connection = Depends(get_db)):
    record = await db_ops.get_template_by_name_db(conn, req.command_name)
    if not record:
        raise HTTPException(status_code=404, detail="Command design schema templates not found")
    
    import json
    template_payload = json.loads(record['payload'])
    payload = req.override_payload if req.override_payload is not None else template_payload
    if payload is None:
        payload = {}

    config = await db_ops.load_config(conn)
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
        raise HTTPException(status_code=400, detail="Unresolved payload markers remain. Update settings config values.")

    url = settings.BASE_URL + record['path']
    status, data, err = await send_request_async(record['method'], url, resolved_payload, req.tenant_id, req.user_id)
    return ExecuteResponse(status_code=status, response=data, error=err)
""",

    "app/routers/export.py": """from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
import asyncpg
from app.db import get_db
from app.models import ExportRequest
from app.elastic_export import run_export, export_to_keys_job
import app.db_ops as db_ops

router = APIRouter(tags=["Elastic Export Processing"])

@router.post("/export")
async def export_elastic(background_tasks: BackgroundTasks, req: ExportRequest):
    background_tasks.add_task(run_export, export_index_final=req.export_index_final)
    return {"message": "Async migration batch runner task started successfully."}

@router.post("/export_to_keys")
async def export_to_keys_endpoint(background_tasks: BackgroundTasks):
    background_tasks.add_task(export_to_keys_job)
    return {"message": "Active synchronization workflow started successfully."}

@router.post("/create_keys")
async def create_keys(conn: asyncpg.Connection = Depends(get_db)):
    try:
        count = await db_ops.copy_index_to_keys(conn)
        return {"message": f"Table 'keys' generated, populated with {count} columns records."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
""",

    "main.py": """from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from contextlib import asynccontextmanager
from app.db import db_manager
import app.db_ops as db_ops
from app.routers import config, commands, export

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Старт приложения - инициализируем пулы соединений и таблицы
    await db_manager.connect()
    async with db_manager.pool.acquire() as conn:
        await db_ops.init_config_table(conn)
        await db_ops.init_templates_table(conn)
    yield
    # Завершение работы
    await db_manager.disconnect()

app = FastAPI(
    title="API Integration Service",
    description="Modernized High Performance Async Integration Microservice Engine",
    version="2.0.0",
    lifespan=lifespan
)

templates = Jinja2Templates(directory="templates")

# Регистрируем роуты
app.include_router(config.router)
app.include_router(commands.router)
app.include_router(export.router)

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def web_interface(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})
""",

    "templates/index.html": """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>API Integration Service Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-900 text-gray-100 font-sans min-h-screen">
    <div class="container mx-auto px-4 py-8">
        <header class="mb-12 border-b border-gray-700 pb-6 flex justify-between items-center">
            <div>
                <h1 class="text-4xl font-extrabold text-blue-500 tracking-tight">API Integration Service</h1>
                <p class="text-gray-400 mt-2">Manage dynamic configurations, execute commands, and run Elastic migrations.</p>
            </div>
            <a href="/docs" target="_blank" class="bg-blue-600 hover:bg-blue-700 text-white font-semibold py-2.5 px-6 rounded-lg shadow-lg transition duration-250">
                Swagger API Docs
            </a>
        </header>

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <!-- Left Side: Config Panel -->
            <div class="bg-gray-800 rounded-xl p-6 shadow-xl border border-gray-700 h-fit">
                <h2 class="text-2xl font-bold mb-4 text-blue-400 flex items-center gap-2">
                    Configuration Params
                </h2>
                <div id="config-container" class="space-y-4 max-h-[500px] overflow-y-auto pr-2">
                    <p class="text-gray-400">Loading configurations...</p>
                </div>
            </div>

            <!-- Middle Side: Integration Actions & Workflows -->
            <div class="lg:col-span-2 space-y-8">
                <!-- Executer Panel -->
                <div class="bg-gray-800 rounded-xl p-6 shadow-xl border border-gray-700">
                    <h2 class="text-2xl font-bold mb-4 text-blue-400">Execute Integration Actions</h2>
                    <div class="space-y-4">
                        <div>
                            <label class="block text-sm font-semibold mb-2 text-gray-300">Choose Integration Blueprint Target</label>
                            <select id="command-selector" class="w-full bg-gray-700 border border-gray-600 rounded-lg p-3 text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500">
                                <option value="">Select a command...</option>
                            </select>
                        </div>
                        
                        <div class="grid grid-cols-2 gap-4">
                            <div>
                                <label class="block text-sm font-semibold mb-2 text-gray-300">Tenant ID</label>
                                <input type="text" id="tenant-id" value="14932313369" class="w-full bg-gray-700 border border-gray-600 rounded-lg p-3 text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500">
                            </div>
                            <div>
                                <label class="block text-sm font-semibold mb-2 text-gray-300">User ID</label>
                                <input type="text" id="user-id" value="1" class="w-full bg-gray-700 border border-gray-600 rounded-lg p-3 text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500">
                            </div>
                        </div>

                        <div>
                            <label class="block text-sm font-semibold mb-2 text-gray-300">Payload Blueprint Override (Optional JSON)</label>
                            <textarea id="payload-override" placeholder="{}" class="w-full h-32 bg-gray-700 border border-gray-600 rounded-lg p-3 text-gray-100 font-mono text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"></textarea>
                        </div>

                        <button onclick="executeAction()" class="w-full bg-green-600 hover:bg-green-700 text-white font-bold py-3.5 px-6 rounded-lg shadow-lg transition duration-200">
                            Execute Workflow Endpoint
                        </button>
                    </div>
                </div>

                <!-- Migrations & Batch Tasks -->
                <div class="bg-gray-800 rounded-xl p-6 shadow-xl border border-gray-700">
                    <h2 class="text-2xl font-bold mb-4 text-blue-400">Asynchronous Batch & Migrations Actions</h2>
                    <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                        <button onclick="triggerElasticMigration()" class="bg-purple-600 hover:bg-purple-700 text-white font-semibold py-4 px-4 rounded-lg shadow transition duration-200">
                            Run Elastic Migration
                        </button>
                        <button onclick="triggerKeysSync()" class="bg-indigo-600 hover:bg-indigo-700 text-white font-semibold py-4 px-4 rounded-lg shadow transition duration-200">
                            Sync Target Keys
                        </button>
                        <button onclick="generateKeysSchema()" class="bg-cyan-600 hover:bg-cyan-700 text-white font-semibold py-4 px-4 rounded-lg shadow transition duration-200">
                            Generate Keys Schema
                        </button>
                    </div>
                </div>

                <!-- Executer Output Debug Terminal Console -->
                <div class="bg-gray-950 rounded-xl p-6 shadow-xl border border-gray-800 font-mono text-sm">
                    <h3 class="text-lg font-bold mb-3 text-emerald-400 flex justify-between items-center">
                        <span>Workflow Output Console</span>
                        <button onclick="clearConsole()" class="text-xs bg-gray-800 hover:bg-gray-700 px-2.5 py-1 text-gray-400 rounded">Clear</button>
                    </h3>
                    <pre id="console-output" class="text-emerald-500 max-h-[350px] overflow-y-auto whitespace-pre-wrap">System initialization verified. Ready for execution workflows...</pre>
                </div>
            </div>
        </div>
    </div>

    <script>
        const outputNode = document.getElementById('console-output');

        function appendToConsole(msg, isErr = false) {
            const span = document.createElement('span');
            span.style.color = isErr ? '#EF4444' : '#10B981';
            span.textContent = '\\n[' + new Date().toLocaleTimeString() + '] ' + msg;
            outputNode.appendChild(span);
            outputNode.scrollTop = outputNode.scrollHeight;
        }

        function clearConsole() {
            outputNode.innerHTML = 'Terminal logs cleared.';
        }

        // Fetch configs on page load
        async function fetchConfig() {
            try {
                const res = await fetch('/config');
                const data = await res.json();
                const container = document.getElementById('config-container');
                container.innerHTML = '';
                
                Object.entries(data).forEach(([k, v]) => {
                    const row = document.createElement('div');
                    row.className = 'flex flex-col gap-1 border-b border-gray-700 pb-2';
                    row.innerHTML = `
                        <span class="text-xs text-gray-400 font-mono">${k}</span>
                        <div class="flex gap-2">
                            <input type="text" value="${v}" id="cfg-${k}" class="bg-gray-700 text-xs px-2 py-1 rounded w-full border border-gray-600 focus:outline-none focus:ring-1 focus:ring-blue-500">
                            <button onclick="updateConfig('${k}')" class="text-xs bg-blue-600 hover:bg-blue-500 px-3 py-1 rounded">Save</button>
                        </div>
                    `;
                    container.appendChild(row);
                });
            } catch (err) {
                appendToConsole('Failed to load system configs: ' + err, true);
            }
        }

        async function updateConfig(key) {
            const inputVal = document.getElementById('cfg-' + key).value;
            try {
                const res = await fetch(`/config/\${key}?value=\${encodeURIComponent(inputVal)}`, { method: 'PUT' });
                if (res.ok) {
                    appendToConsole(`Configuration param updated successfully: \${key} -> \${inputVal}`);
                } else {
                    appendToConsole(`Failed to update param \${key}`, true);
                }
            } catch (err) {
                appendToConsole(`Error updating configuration item: \${err}`, true);
            }
        }

        // Fetch Integration Blueprint Names
        async function fetchActions() {
            try {
                const res = await fetch('/commands');
                const data = await res.json();
                const selector = document.getElementById('command-selector');
                data.commands.forEach(cmd => {
                    const opt = document.createElement('option');
                    opt.value = cmd;
                    opt.textContent = cmd;
                    selector.appendChild(opt);
                });
            } catch (err) {
                appendToConsole('Failed to load blueprint action catalogs: ' + err, true);
            }
        }

        // Action Execution
        async function executeAction() {
            const cmdName = document.getElementById('command-selector').value;
            const tenantId = document.getElementById('tenant-id').value;
            const userId = document.getElementById('user-id').value;
            const overrideVal = document.getElementById('payload-override').value;

            if (!cmdName) {
                appendToConsole('Execution aborted: Blueprint target action selection is required.', true);
                return;
            }

            let payloadObj = null;
            if (overrideVal.trim()) {
                try {
                    payloadObj = JSON.parse(overrideVal);
                } catch (err) {
                    appendToConsole('JSON Syntax Validation Error: Please check payload input configuration.', true);
                    return;
                }
            }

            try {
                appendToConsole(`Dispatching workflow execution pattern: "\${cmdName}"...`);
                const res = await fetch('/execute', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        command_name: cmdName,
                        tenant_id: tenantId,
                        user_id: userId,
                        override_payload: payloadObj
                    })
                });
                const responseData = await res.json();
                appendToConsole('Execution response output status: ' + JSON.stringify(responseData, null, 2));
            } catch (err) {
                appendToConsole('Runtime Integration Exception: ' + err, true);
            }
        }

        async function triggerElasticMigration() {
            try {
                const res = await fetch('/export', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ export_index_final: true })
                });
                const data = await res.json();
                appendToConsole('Pipeline Action Message: ' + data.message);
            } catch (err) {
                appendToConsole('Pipeline Action Exception: ' + err, true);
            }
        }

        async function triggerKeysSync() {
            try {
                const res = await fetch('/export_to_keys', { method: 'POST' });
                const data = await res.json();
                appendToConsole('Pipeline Action Message: ' + data.message);
            } catch (err) {
                appendToConsole('Pipeline Action Exception: ' + err, true);
            }
        }

        async function generateKeysSchema() {
            try {
                const res = await fetch('/create_keys', { method: 'POST' });
                const data = await res.json();
                appendToConsole('Pipeline Action Message: ' + data.message);
            } catch (err) {
                appendToConsole('Pipeline Action Exception: ' + err, true);
            }
        }

        // Init loads
        window.addEventListener('DOMContentLoaded', () => {
            fetchConfig();
            fetchActions();
        });
    </script>
</body>
</html>
""",

    "README.md": """# FastAPI Integration Service

Современный асинхронный интеграционный сервис, построенный на базе стандартов **FastAPI** и **Pydantic v2**.

## Установка и запуск

1. Установите зависимости:
   ```bash
   pip install -r requirements.txt

2.  Настройте подключение к БД. Вы можете определить переменные окружения в
    файле .env в корневой директории:

    DB_HOST=localhost
    DB_PORT=5432
    DB_NAME=mydb
    DB_USER=postgres
    DB_PASSWORD=sa
    ES_HOST=http://elastic-dev.m15.dzm:80/

3.  Запустите сервис через uvicorn:

    uvicorn main:app --reload

4.  Откройте в браузере:

      - Интерактивный UI-интерфейс: http://localhost:8000/
      - Интерактивная OpenAPI-документация (Swagger): http://localhost:8000/docs
        """ }

def create_structure():
    print("Создание файлов проекта...")
    
    # Создаем базовые директории
    os.makedirs(PROJECT_DIR, exist_ok=True)
    os.makedirs(os.path.join(PROJECT_DIR, "app"), exist_ok=True)
    os.makedirs(os.path.join(PROJECT_DIR, "app/routers"), exist_ok=True)
    os.makedirs(os.path.join(PROJECT_DIR, "templates"), exist_ok=True)

    for path, content in FILES.items():
        full_path = os.path.join(PROJECT_DIR, path)
        
        # На всякий случай проверяем и создаем родительские директории для вложенных файлов
        file_dir = os.path.dirname(full_path)
        if file_dir:
            os.makedirs(file_dir, exist_ok=True)
            
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  Создан файл: {full_path}")

    print("\nПроект успешно развернут. Перейдите в папку и запустите сервер:")
    print(f"  cd {PROJECT_DIR}")
    print("  pip install -r requirements.txt")
    print("  uvicorn main:app --reload")


if __name__ == "__main__":
    create_structure()




### Описание архитектуры и изменений:

'''
1. **`app/db.py`**: Управляет пулом `asyncpg.Pool` через современный менеджер контекста `lifespan` в `main.py` [1]. Функция-зависимость `get_db` внедряется во все роуты по стандарту FastAPI через `Depends` [1].
2. **`app/db_ops.py`**: Все методы работы с PostgreSQL полностью асинхронны. Процесс импорта CSV-файлов переписан на безопасный высокопроизводительный асинхронный метод `copy_records_to_table`, что предотвращает SQL-инъекции и зависание потоков.
3. **`app/api_client.py`**: Замена синхронного `requests` на неблокирующий асинхронный клиент `httpx.AsyncClient`.
4. **`app/elastic_export.py`**: Использование `AsyncElasticsearch` для неблокирующей прокрутки (scroll) и пакетного экспорта документов в PostgreSQL.
5. **Файлы в `app/routers/`**: Логика разделена по роутерам (`config.py`, `commands.py`, `export.py`). Каждый роутер использует инъекцию зависимостей, обеспечивая изоляцию логики и чистую Swagger UI спецификацию [1].
6. **`templates/index.html`**: Полноценный SPA-интерфейс на Tailwind CSS. Он запрашивает конфигурации, позволяет изменять их "на лету", выбирать из 30 доступных шаблонов команд, переопределять JSON-полезную нагрузку и отслеживать вывод в импровизированной интерактивной веб-консоли.
'''