import asyncio
from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from config import settings
import db
from api_client import get_requests_list, get_request_template, substitute_markers, send_request
from elastic_export import run_export, export_to_keys
from models import ExecuteRequest, ExecuteResponse, ExportRequest

app = FastAPI(title="API Integration Service")
templates = Jinja2Templates(directory="templates")

@app.on_event("startup")
async def startup():
    await asyncio.to_thread(db.init_config_table)

@app.get("/config")
async def get_config():
    config = await asyncio.to_thread(db.load_config)
    return config

@app.put("/config/{key}")
async def set_config(key: str, value: str):
    await asyncio.to_thread(db.update_config, key, value)
    return {"key": key, "value": value}

@app.get("/commands")
async def list_commands():
    return {"commands": get_requests_list()}

@app.get("/template/{command_name}")
async def get_template(command_name: str):
    method, path, template = get_request_template(command_name)
    if not method:
        raise HTTPException(status_code=404, detail="Command not found")
    return {"template": template}

@app.post("/resolve")
async def resolve_markers(payload: dict):
    config = await asyncio.to_thread(db.load_config)
    resolved = substitute_markers(payload, config)
    return {"resolved": resolved}

@app.post("/execute", response_model=ExecuteResponse)
async def execute_command(req: ExecuteRequest):
    method, path, template = get_request_template(req.command_name)
    if not method:
        raise HTTPException(status_code=404, detail="Command not found")
    payload = req.override_payload if req.override_payload is not None else template
    if payload is None:
        payload = {}
    config = await asyncio.to_thread(db.load_config)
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

@app.post("/export_to_keys")
async def export_to_keys_endpoint(background_tasks: BackgroundTasks):
    background_tasks.add_task(export_to_keys)
    return {"message": "Export to keys started in background"}

@app.post("/create_keys")
async def create_keys():
    try:
        count = await asyncio.to_thread(db.copy_index_to_keys)
        return {"message": f"Table 'keys' created and populated with {count} rows"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/", response_class=HTMLResponse)
async def web_interface(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})