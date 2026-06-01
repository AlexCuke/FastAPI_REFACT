from pydantic import BaseModel
from typing import Literal

class TaskStatus(BaseModel):
    task_id: str
    status: Literal["pending", "running", "completed", "failed"]
    total_docs: int = 0
    processed_docs: int = 0
    csv_rows: int = 0
    error: str | None = None
