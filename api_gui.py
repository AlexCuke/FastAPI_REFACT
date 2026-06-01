#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import requests
from datetime import datetime
from typing import Dict, Optional, Any, List, Tuple
from config import BASE_URL, REQUEST_TIMEOUT
from db import load_config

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

# ========== ШАБЛОНЫ ЗАПРОСОВ (все 30, как в исходном api_backend.py) ==========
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

def get_requests_list() -> List[str]:
    return list(REQUESTS.keys())

def get_request_template(name: str) -> Tuple[str, str, Optional[Dict]]:
    return REQUESTS.get(name, (None, None, None))