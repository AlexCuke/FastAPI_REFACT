from pydantic import BaseModel
from typing import Dict, Optional, Any, List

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

# Новые модели для шаблонов
class TemplateBase(BaseModel):
    name: str
    method: str  # POST или GET
    path: str
    payload: Dict[str, Any]  # шаблон с маркерами

class TemplateCreate(TemplateBase):
    pass

class TemplateUpdate(BaseModel):
    method: Optional[str] = None
    path: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None

class TemplateResponse(TemplateBase):
    id: int