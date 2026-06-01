# api_client.py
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

# ---------- Шаблоны запросов (пронумерованы) ----------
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
    # ... (остальные 28 шаблонов перенести без изменений из исходного api_backend.py)
    # Для краткости здесь приведены только два примера. В реальном коде копируем все 30 шаблонов.
}

def get_requests_list() -> List[str]:
    return list(REQUESTS.keys())

def get_request_template(name: str) -> Tuple[str, str, Optional[Dict]]:
    return REQUESTS.get(name, (None, None, None))