#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import csv
import sys
import os
from datetime import datetime
from elasticsearch import Elasticsearch

# ================== CONFIGURATION ==================
ES_HOST = "http://elastic-dev.m15.dzm:80/"
INDEX_NAME = "default_procedure-patients-list"
OUTPUT_JSONL = f"{INDEX_NAME}.jsonl"
OUTPUT_CSV = "output_PA.csv"
SORT_FILENAME = "sort.csv"
SORT_INDEX_FILENAME = "sort_index.csv"
SCROLL_SIZE = 1000
REQUEST_TIMEOUT = 60

# Если нужны логин/пароль:
# ES_USER = "логин"
# ES_PASS = "пароль"
# ===================================================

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

def load_column_order(sort_filepath):
    """Возвращает список колонок из sort.csv (с удалением BOM)."""
    if not os.path.exists(sort_filepath):
        print(f"Предупреждение: {sort_filepath} не найден.", file=sys.stderr)
        return None

    try:
        with open(sort_filepath, 'r', encoding='utf-8-sig') as f:
            reader = csv.reader(f, delimiter=';')
            header = next(reader, None)
            if not header:
                print(f"Предупреждение: {sort_filepath} пуст.", file=sys.stderr)
                return None
            # Очистка от пробелов и возможного оставшегося BOM
            order = [col.strip().strip('\ufeff') for col in header if col.strip()]
            if not order:
                return None
            return order
    except Exception as e:
        print(f"Предупреждение: не удалось прочитать {sort_filepath}: {e}.", file=sys.stderr)
        return None

def write_csv_normal(filename, rows, all_keys, column_order):
    """
    Запись CSV с добавлением отсутствующих колонок в алфавитном порядке.
    Если column_order = None, все колонки в алфавитном порядке.
    """
    if column_order:
        final_fields = [col for col in column_order if col in all_keys]
        missing_fields = sorted(all_keys - set(final_fields))
        final_fields.extend(missing_fields)
    else:
        final_fields = sorted(all_keys)

    with open(filename, 'w', encoding='utf-8-sig', newline='') as outfile:
        writer = csv.DictWriter(
            outfile,
            fieldnames=final_fields,
            delimiter=';',
            restval='',
            extrasaction='ignore',
            quoting=csv.QUOTE_ALL
        )
        writer.writeheader()
        writer.writerows(rows)
    return final_fields

def write_csv_strict(filename, rows, column_order):
    """
    Запись CSV строго по column_order.
    Колонки, отсутствующие в данных, заполняются пустотой.
    Лишние колонки из данных игнорируются.
    """
    if not column_order:
        raise ValueError("Для strict CSV необходимо указать column_order")

    with open(filename, 'w', encoding='utf-8-sig', newline='') as outfile:
        writer = csv.DictWriter(
            outfile,
            fieldnames=column_order,
            delimiter=';',
            restval='',
            extrasaction='ignore',
            quoting=csv.QUOTE_ALL
        )
        writer.writeheader()
        for row in rows:
            filtered_row = {k: row.get(k, '') for k in column_order}
            writer.writerow(filtered_row)
    return column_order

def main():
    es_kwargs = {}
    # if ES_USER and ES_PASS:
    #     es_kwargs['basic_auth'] = (ES_USER, ES_PASS)

    es = Elasticsearch([ES_HOST], **es_kwargs)

    try:
        response = es.search(
            index=INDEX_NAME,
            scroll=f"{REQUEST_TIMEOUT}m",
            size=SCROLL_SIZE,
            body={"query": {"match_all": {}}},
            request_timeout=REQUEST_TIMEOUT
        )

        scroll_id = response["_scroll_id"]
        total = response["hits"]["total"]["value"]
        print(f"Индекс {INDEX_NAME}, документов: {total}")

        rows = []
        all_keys = set()
        processed = 0

        with open(OUTPUT_JSONL, "w", encoding="utf-8") as jsonl_file:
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
                print(f"Обработано {processed} / {total} документов, накоплено {len(rows)} строк CSV")

                response = es.scroll(scroll_id=scroll_id, scroll=f"{REQUEST_TIMEOUT}m", request_timeout=REQUEST_TIMEOUT)
                scroll_id = response["_scroll_id"]

        es.clear_scroll(scroll_id=scroll_id)
        print(f"JSONL дамп сохранён: {OUTPUT_JSONL}")

    except Exception as e:
        print(f"Ошибка при работе с Elasticsearch: {e}", file=sys.stderr)
        sys.exit(1)

    if not rows:
        print("Нет строк с procedureAssignment и непустым careCase.", file=sys.stderr)
        sys.exit(0)

    # 1. Основной CSV (output_PA.csv) с sort.csv + остальные в алфавитном порядке
    col_order_pa = load_column_order(SORT_FILENAME)
    final_pa = write_csv_normal(OUTPUT_CSV, rows, all_keys, col_order_pa)
    print(f"Создан {OUTPUT_CSV}: {len(rows)} строк, {len(final_pa)} столбцов")
    if col_order_pa:
        print(f"  Порядок из {SORT_FILENAME} + алфавитные дополнения")
    else:
        print(f"  Порядок алфавитный (файл {SORT_FILENAME} не использован)")

    # 2. Дополнительный CSV index_<время>.csv строго по sort_index.csv
    col_order_index = load_column_order(SORT_INDEX_FILENAME)
    if col_order_index:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        index_csv_name = f"index_{timestamp}.csv"
        final_index = write_csv_strict(index_csv_name, rows, col_order_index)
        print(f"Создан {index_csv_name}: {len(rows)} строк, {len(final_index)} столбцов (строго по {SORT_INDEX_FILENAME})")
        # Проверка: первый столбец теперь должен совпадать
        if final_index:
            print(f"  Первый столбец: {final_index[0]}")
    else:
        print(f"Файл {SORT_INDEX_FILENAME} не задан или не прочитан. Второй CSV не создан.")

if __name__ == "__main__":
    main()