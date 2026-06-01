import uuid
import shutil
import zipfile
from pathlib import Path
from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from app.models import TaskStatus
from app.services.extraction_service import ExtractionService

router = APIRouter(prefix="/api/v1", tags=["extraction"])

TASK_BASE_DIR = Path("./extraction_tasks")
TASK_BASE_DIR.mkdir(exist_ok=True)

tasks_store = {}

def update_task_status(task_id: str, status: str, **kwargs):
    if task_id in tasks_store:
        tasks_store[task_id].update(status=status, **kwargs)

def background_extraction(task_id: str, task_dir: Path):
    try:
        service = ExtractionService(
            task_dir,
            status_callback=lambda s, **kw: update_task_status(task_id, s, **kw)
        )
        jsonl_path, csv_path, rows, cols = service.run()

        zip_path = task_dir / "results.zip"
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for f in task_dir.glob("*"):
                if f.name != "results.zip" and f.is_file():
                    zf.write(f, arcname=f.name)

        update_task_status(
            task_id,
            "completed",
            total_docs=tasks_store[task_id].get("total_docs", 0),
            processed_docs=tasks_store[task_id].get("processed_docs", 0),
            csv_rows=rows
        )
        tasks_store[task_id]["zip_path"] = zip_path
    except Exception as e:
        update_task_status(task_id, "failed", error=str(e))

@router.post("/extract", response_model=TaskStatus)
async def start_extraction(background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    task_dir = TASK_BASE_DIR / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    tasks_store[task_id] = TaskStatus(task_id=task_id, status="pending")
    background_tasks.add_task(background_extraction, task_id, task_dir)
    return tasks_store[task_id]

@router.get("/extract/{task_id}/status", response_model=TaskStatus)
async def get_status(task_id: str):
    if task_id not in tasks_store:
        raise HTTPException(status_code=404, detail="Task not found")
    return tasks_store[task_id]

@router.get("/extract/{task_id}/results")
async def download_results(task_id: str):
    if task_id not in tasks_store:
        raise HTTPException(status_code=404, detail="Task not found")
    task = tasks_store[task_id]
    if task.status != "completed":
        raise HTTPException(status_code=400, detail=f"Task not completed (status: {task.status})")
    zip_path = task.get("zip_path")
    if not zip_path or not zip_path.exists():
        raise HTTPException(status_code=500, detail="Result archive missing")
    return FileResponse(path=zip_path, filename=f"extraction_{task_id}.zip", media_type="application/zip")

@router.delete("/extract/{task_id}")
async def delete_task(task_id: str):
    if task_id not in tasks_store:
        raise HTTPException(status_code=404, detail="Task not found")
    task_dir = TASK_BASE_DIR / task_id
    if task_dir.exists():
        shutil.rmtree(task_dir)
    del tasks_store[task_id]
    return {"detail": "Task removed"}
