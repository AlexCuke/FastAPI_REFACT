#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json, requests, psycopg2, sys
from datetime import datetime
from typing import Dict, Optional, Any, List, Tuple

BASE_URL = "http://procedure-dev.m15.dzm"
REQUEST_TIMEOUT = 10
DB_PARAMS = {'host': 'localhost', 'port': 5432, 'dbname': 'mydb', 'user': 'postgres', 'password': 'sa'}

def now_iso() -> str:
    return datetime.utcnow().isoformat(timespec='milliseconds') + 'Z'

def init_config_table():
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
        cur.execute("CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.commit()
        for key, val in default_config.items():
            if val == '@now_iso': continue
            cur.execute("INSERT INTO config (key, value) VALUES (%s, %s) ON CONFLICT (key) DO NOTHING", (key, str(val)))
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Ошибка init config: {e}", file=sys.stderr)

def load_config() -> Dict[str, str]:
    config = {}
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        cur.execute("SELECT key, value FROM config")
        for key, val in cur.fetchall(): config[key] = val
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Ошибка load config: {e}", file=sys.stderr)
    return config

def resolve_value(v: Any, config: Dict[str, str]) -> Any:
    if isinstance(v, str):
        if v.startswith('@config:'):
            key = v[8:]
            return config.get(key, f"<MISSING:{key}>")
        elif v == '@now_iso': return now_iso()
    elif isinstance(v, dict):
        return {k: resolve_value(val, config) for k, val in v.items()}
    elif isinstance(v, list):
        return [resolve_value(item, config) for item in v]
    return v

def substitute_markers(payload: Dict, config: Dict[str, str]) -> Dict:
    return resolve_value(payload, config)

# ========== ШАБЛОНЫ ЗАПРОСОВ (с нумерацией) ==========
REQUESTS: Dict[str, Tuple[str, str, Optional[Dict]]] = {
    # 1
    "Отменить отметку о процедуре (unmarkProcedureCancelling)": (
        "POST", "/api/v1/procedure/unmarkProcedureCancelling",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    # 2
    "Откатить завершённую процедуру (rollbackCompleteProcedure)": (
        "POST", "/api/v1/procedure/rollbackCompleteProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "updated": "@now_iso"}
    ),
    # 3
    "Откатить отмену процедуры (rollbackCancelProcedure)": (
        "POST", "/api/v1/procedure/rollbackCancelProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "updated": "@now_iso"}
    ),
    # 4
    "Запланировать процедуру (planProcedure)": (
        "POST", "/api/v1/procedure/planProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "planningDate": "@now_iso", "dayTimePeriod": "@config:dayTimePeriod",
         "procedureDressing": "@config:procedureDressing", "isDoctor": "@config:isDoctor", "room": "@config:room",
         "deviceId": "@config:deviceId", "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName",
         "doctorJob": "@config:doctorJob", "cito": "@config:cito", "updated": "@now_iso"}
    ),
    # 5
    "Отметить процедуру как отменяемую (markProcedureCancelling)": (
        "POST", "/api/v1/procedure/markProcedureCancelling",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "byExecutor": "@config:byExecutor"}
    ),
    # 6
    "Получить список процедур (getProcedures)": (
        "POST", "/api/v1/procedure/getProcedures",
        {"statuses": ["PLANNED", "IN_PROGRESS"], "careCaseId": ["@config:careCaseId"],
         "patientId": ["@config:patientId"], "ehrId": ["@config:ehrId"],
         "assignmentIds": ["@config:assignmentId"], "assignmentCompositionUids": ["@config:assignmentCompositionUid"],
         "assignmentStatuses": ["CREATED", "ASSIGNED"], "assignmentName": "@config:assignmentName",
         "dayTimePeriod": ["MORNING", "AFTERNOON"], "dateFrom": "@now_iso", "dateTo": "@now_iso",
         "sorting": {"field": "planningDate", "direction": "asc"}}
    ),
    # 7
    "Деактивировать процедуру (deactivateProcedure)": (
        "POST", "/api/v1/procedure/deactivateProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "updated": "@now_iso"}
    ),
    # 8
    "Завершить процедуру с протоколом (completeWithProtocolProcedure)": (
        "POST", "/api/v1/procedure/completeWithProtocolProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "resultCompositionUid": "@config:resultCompositionUid", "description": "@config:description",
         "procedureDressing": "@config:procedureDressing", "updated": "@now_iso"}
    ),
    # 9
    "Завершить процедуру (completeProcedure)": (
        "POST", "/api/v1/procedure/completeProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "resultCompositionUid": "@config:resultCompositionUid", "description": "@config:description",
         "procedureDressing": "@config:procedureDressing", "updated": "@now_iso"}
    ),
    # 10
    "Отменить процедуру (cancelProcedure)": (
        "POST", "/api/v1/procedure/cancelProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "byExecutor": "@config:byExecutor", "resultCompositionUid": "@config:resultCompositionUid",
         "updated": "@now_iso"}
    ),
    # 11
    "Активировать процедуру с протоколом (activateWithProtocolProcedure)": (
        "POST", "/api/v1/procedure/activateWithProtocolProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "updated": "@now_iso"}
    ),
    # 12
    "Активировать процедуру (activateProcedure)": (
        "POST", "/api/v1/procedure/activateProcedure",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "code": "@config:code",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob",
         "updated": "@now_iso"}
    ),
    # 13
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
    # 14
    "Снять отметку о завершении назначения (unmarkProcedureAssignmentAsFinishing)": (
        "POST", "/api/v1/assignment/unmarkProcedureAssignmentAsFinishing",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    # 15
    "Снять отметку об отмене назначения (unmarkAssignmentAsCancelling)": (
        "POST", "/api/v1/assignment/unmarkAssignmentAsCancelling",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "workplaceId": "@config:workplaceId",
         "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    # 16
    "Откатить завершение назначения (rollbackComplete)": (
        "POST", "/api/v1/assignment/rollbackComplete",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    # 17
    "Откатить отмену назначения (rollbackCancelProcedureAssignment)": (
        "POST", "/api/v1/assignment/rollbackCancelProcedureAssignment",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    # 18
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
    # 19
    "Планирование назначения (plan) с результатом": (
        "POST", "/api/v1/assignment/plan",
        {"resultCompositionUid": "@config:resultCompositionUid", "assignmentCompositionUid": "@config:assignmentCompositionUid",
         "updated": "@now_iso", "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName",
         "doctorJob": "@config:doctorJob"}
    ),
    # 20
    "Отметить назначение как редактируемое (markAssignmentAsEditing)": (
        "POST", "/api/v1/assignment/markAssignmentAsEditing",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    # 21
    "Отметить назначение как отменяемое (markAssignmentAsCancelling)": (
        "POST", "/api/v1/assignment/markAssignmentAsCancelling",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "byExecutor": "@config:byExecutor",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    # 22
    "Найти назначения (find)": (
        "POST", "/api/v1/assignment/find",
        {"careCaseId": "@config:careCaseId", "assignmentIds": ["@config:assignmentId"],
         "assignmentCompositionUids": ["@config:assignmentCompositionUid"], "doctorId": "doctor_001",
         "doctorName": "@config:doctorName", "assigneeId": "@config:assigneeId", "executorId": "@config:executorId",
         "assignmentName": "@config:assignmentName", "dateFrom": "@now_iso", "dateTo": "@now_iso",
         "sorting": {"field": "assignmentDate", "direction": "asc"}}
    ),
    # 23
    "Найти дубликаты назначений (findDuplicates)": (
        "POST", "/api/v1/assignment/findDuplicates",
        {"careCaseId": "@config:careCaseId", "assignmentCode": ["@config:assignmentCode", "ANOTHER_CODE"],
         "statuses": ["CREATED"], "period": 7}
    ),
    # 24
    "Найти назначения между датами (findBetween)": (
        "POST", "/api/v1/assignment/findBetween",
        {"patientId": "@config:patientId", "ehrId": "@config:ehrId", "workplaceId": "@config:workplaceId",
         "dateFrom": "@now_iso", "dateTo": "@now_iso"}
    ),
    # 25
    "Отметить назначение как выполненное (doneProcedureAssignment)": (
        "POST", "/api/v1/assignment/doneProcedureAssignment",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "byExecutor": "@config:byExecutor", "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName",
         "doctorJob": "@config:doctorJob"}
    ),
    # 26
    "Удалить назначение (delete)": (
        "POST", "/api/v1/assignment/delete",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    # 27
    "Деактивировать назначение (deactivateProcedureAssignment)": (
        "POST", "/api/v1/assignment/deactivateProcedureAssignment",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "updated": "@now_iso",
         "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    # 28
    "Завершить назначение процедуры (completeProcedureAssignment)": (
        "POST", "/api/v1/assignment/completeProcedureAssignment",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "resultCompositionUid": "@config:resultCompositionUid",
         "updated": "@now_iso", "completed": "@now_iso", "workplaceId": "@config:workplaceId",
         "doctorName": "@config:doctorName", "doctorJob": "@config:doctorJob"}
    ),
    # 29
    "Активировать назначение процедуры (activateProcedureAssignment)": (
        "POST", "/api/v1/assignment/activateProcedureAssignment",
        {"assignmentCompositionUid": "@config:assignmentCompositionUid", "resultCompositionUid": "@config:resultCompositionUid",
         "updated": "@now_iso", "workplaceId": "@config:workplaceId", "doctorName": "@config:doctorName",
         "doctorJob": "@config:doctorJob"}
    ),
    # 30
    "Найти назначение по CompositionUid (GET)": (
        "GET", "/api/v1/assignment/findByCompositionUid",
        {"compositionUid": "@config:assignmentCompositionUid"}
    ),
}

def get_requests_list() -> List[str]:
    return list(REQUESTS.keys())

def get_request_template(name: str) -> Tuple[str, str, Optional[Dict]]:
    return REQUESTS.get(name, (None, None, None))

def send_request(method: str, url: str, payload: Optional[Dict], tenant_id: str, user_id: str) -> Tuple[int, Any, str]:
    headers = {"Content-Type": "application/json", "X-Tenant-Id": tenant_id, "X-User-Id": user_id}
    try:
        if method.upper() == "GET":
            resp = requests.get(url, params=payload, headers=headers, timeout=REQUEST_TIMEOUT)
        else:
            resp = requests.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT)
        try:
            data = resp.json()
        except:
            data = resp.text
        return resp.status_code, data, None
    except Exception as e:
        return 0, None, str(e)

init_config_table()

# ========== НОВЫЕ ФУНКЦИИ ДЛЯ РАБОТЫ С ТАБЛИЦАМИ index И keys ==========

def get_sort_headers_from_index() -> List[str]:
    """
    Получает значение sort_headers из таблицы index.
    Поддерживает строку с разделителями-запятыми или JSON-массив.
    Возвращает список имён колонок.
    """
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        cur.execute("SELECT sort_headers FROM index LIMIT 1;")
        row = cur.fetchone()
        cur.close()
        conn.close()
        if not row or not row[0]:
            raise ValueError("Таблица index пуста или поле sort_headers не содержит значения.")
        raw = row[0].strip()
        # Пытаемся распарсить как JSON
        if raw.startswith('[') and raw.endswith(']'):
            import json
            columns = json.loads(raw)
        else:
            # Иначе разбиваем по запятым
            columns = [c.strip() for c in raw.split(',')]
        if not columns:
            raise ValueError("sort_headers не содержит допустимых имён колонок.")
        return columns
    except Exception as e:
        raise RuntimeError(f"Ошибка получения sort_headers из index: {e}")

def create_keys_table(column_names: List[str]) -> None:
    """Создаёт таблицу keys с заданными колонками (все TEXT). Если таблица существует, удаляет её."""
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        # Удаляем старую таблицу, если есть
        cur.execute("DROP TABLE IF EXISTS keys;")
        # Создаём новую с колонками
        columns_def = ", ".join([f'"{col}" TEXT' for col in column_names])
        create_sql = f"CREATE TABLE keys ({columns_def});"
        cur.execute(create_sql)
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        raise RuntimeError(f"Ошибка создания таблицы keys: {e}")

def copy_index_to_keys() -> int:
    """
    Копирует данные из таблицы index в таблицу keys.
    Использует колонки, определённые в sort_headers.
    Возвращает количество скопированных строк.
    """
    try:
        columns = get_sort_headers_from_index()
        create_keys_table(columns)

        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        # Формируем запрос INSERT ... SELECT ...
        # Выбираем только нужные колонки из index
        select_cols = ", ".join([f'"{col}"' for col in columns])
        insert_sql = f"INSERT INTO keys ({select_cols}) SELECT {select_cols} FROM index;"
        cur.execute(insert_sql)
        inserted = cur.rowcount
        conn.commit()
        cur.close()
        conn.close()
        return inserted
    except Exception as e:
        raise RuntimeError(f"Ошибка копирования index -> keys: {e}")