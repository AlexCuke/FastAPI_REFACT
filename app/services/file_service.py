import csv
import os
from typing import List, Dict, Set, Optional

class FileService:
    @staticmethod
    def load_column_order(sort_filepath: str) -> Optional[List[str]]:
        if not os.path.exists(sort_filepath):
            return None
        with open(sort_filepath, 'r', encoding='utf-8-sig') as f:
            reader = csv.reader(f, delimiter=';')
            header = next(reader, None)
            if not header:
                return None
            return [col.strip().strip('\ufeff') for col in header if col.strip()]

    @staticmethod
    def write_csv_normal(filename: str, rows: List[Dict], all_keys: Set[str], column_order: Optional[List[str]]):
        if column_order:
            final_fields = [col for col in column_order if col in all_keys]
            missing = sorted(all_keys - set(final_fields))
            final_fields.extend(missing)
        else:
            final_fields = sorted(all_keys)
        with open(filename, 'w', encoding='utf-8-sig', newline='') as out:
            writer = csv.DictWriter(out, fieldnames=final_fields, delimiter=';',
                                    restval='', extrasaction='ignore', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            writer.writerows(rows)
        return final_fields

    @staticmethod
    def write_csv_strict(filename: str, rows: List[Dict], column_order: List[str]):
        with open(filename, 'w', encoding='utf-8-sig', newline='') as out:
            writer = csv.DictWriter(out, fieldnames=column_order, delimiter=';',
                                    restval='', extrasaction='ignore', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for row in rows:
                filtered = {k: row.get(k, '') for k in column_order}
                writer.writerow(filtered)
        return column_order
