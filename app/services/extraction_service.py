import json
from datetime import datetime
from pathlib import Path
from typing import Callable, Tuple, Set, List, Dict
from app.repositories.elastic_repo import ElasticsearchRepository
from app.services.file_service import FileService
from app.utils.flatten_utils import explode_row
from app.core.config import settings

class ExtractionService:
    def __init__(self, task_dir: Path, status_callback: Callable = None):
        self.task_dir = task_dir
        self.status_callback = status_callback
        self.repo = ElasticsearchRepository()
        self.file_service = FileService()

    def run(self) -> Tuple[Path, Path, int, int]:
        jsonl_path = self.task_dir / f"{settings.index_name}.jsonl"
        csv_path = self.task_dir / "output_PA.csv"

        rows: List[Dict] = []
        all_keys: Set[str] = set()

        for source in self.repo.stream_all_documents(self.status_callback):
            with open(jsonl_path, "a", encoding="utf-8") as jf:
                jf.write(json.dumps(source, ensure_ascii=False) + "\n")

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
                    if self.status_callback:
                        self.status_callback("running", csv_rows=len(rows))

        if not rows:
            raise RuntimeError("No rows with procedureAssignment and non-empty careCase found.")

        sort_path = Path(settings.sort_filename)
        col_order_pa = self.file_service.load_column_order(str(sort_path)) if sort_path.exists() else None
        self.file_service.write_csv_normal(str(csv_path), rows, all_keys, col_order_pa)

        sort_index_path = Path(settings.sort_index_filename)
        col_order_index = self.file_service.load_column_order(str(sort_index_path)) if sort_index_path.exists() else None
        if col_order_index:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            index_csv_name = f"index_{timestamp}.csv"
            index_csv_path = self.task_dir / index_csv_name
            self.file_service.write_csv_strict(str(index_csv_path), rows, col_order_index)

        return jsonl_path, csv_path, len(rows), len(all_keys)
