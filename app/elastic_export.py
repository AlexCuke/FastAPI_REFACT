import csv
import json
import os
from elasticsearch import Elasticsearch
from config import settings
from db import get_column_order_from_db, load_csv_to_table, load_rows_to_table_directly, get_sort_headers_from_index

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

def run_export(export_index_final: bool = True):
    es = Elasticsearch([settings.ES_HOST], verify_certs=False)
    try:
        response = es.search(
            index=settings.INDEX_NAME,
            scroll=f"{settings.REQUEST_TIMEOUT_ES}m",
            size=settings.SCROLL_SIZE,
            query={"match_all": {}},
            request_timeout=settings.REQUEST_TIMEOUT_ES
        )
        scroll_id = response["_scroll_id"]
        total = response["hits"]["total"]["value"]
        print(f"Индекс {settings.INDEX_NAME}, документов: {total}")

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
                    jsonl_file.write(json.dumps(source, ensure_ascii=False) + "\n")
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
                print(f"Обработано {processed} / {total} документов, накоплено {len(rows)} строк")
                response = es.scroll(scroll_id=scroll_id, scroll=f"{settings.REQUEST_TIMEOUT_ES}m")
                scroll_id = response["_scroll_id"]
        es.clear_scroll(scroll_id=scroll_id)

        if not rows:
            print("Нет строк с procedureAssignment и careCase.")
            return

        col_order_pa = get_column_order_from_db('sort_headers', settings.SORT_FILENAME_DB)
        final_pa = write_csv_normal(settings.OUTPUT_CSV, rows, all_keys, col_order_pa)
        print(f"Создан {settings.OUTPUT_CSV}: {len(rows)} строк, {len(final_pa)} столбцов")
        load_csv_to_table(settings.OUTPUT_CSV, 'index')

        if export_index_final:
            col_order_index = get_column_order_from_db('sort_headers', settings.SORT_INDEX_FILENAME_DB)
            if col_order_index:
                load_rows_to_table_directly(rows, col_order_index, 'index_final')
                print(f"Загружено {len(rows)} строк в index_final")
            else:
                print("Нет порядка колонок для index_final")
    finally:
        es.close()

def export_to_keys():
    es = Elasticsearch([settings.ES_HOST], verify_certs=False)
    try:
        response = es.search(
            index=settings.INDEX_NAME,
            scroll=f"{settings.REQUEST_TIMEOUT_ES}m",
            size=settings.SCROLL_SIZE,
            query={"match_all": {}},
            request_timeout=settings.REQUEST_TIMEOUT_ES
        )
        scroll_id = response["_scroll_id"]
        total = response["hits"]["total"]["value"]
        print(f"Экспорт в keys: индекс {settings.INDEX_NAME}, документов: {total}")

        rows = []
        all_keys = set()
        processed = 0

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
            processed += len(hits)
            print(f"Обработано {processed} / {total} документов, накоплено {len(rows)} строк")
            response = es.scroll(scroll_id=scroll_id, scroll=f"{settings.REQUEST_TIMEOUT_ES}m")
            scroll_id = response["_scroll_id"]
        es.clear_scroll(scroll_id=scroll_id)

        if not rows:
            print("Нет строк для вставки в keys.")
            return

        column_order = get_sort_headers_from_index()
        if not column_order:
            print("Не удалось получить порядок колонок из sort_headers таблицы index. Прерывание.")
            return

        load_rows_to_table_directly(rows, column_order, 'keys')
        print(f"Данные успешно записаны в таблицу keys, {len(rows)} строк.")
    except Exception as e:
        print(f"Ошибка при экспорте в keys: {e}")
    finally:
        es.close()