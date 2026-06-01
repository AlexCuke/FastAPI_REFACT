#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import csv
import sys
import os
from datetime import datetime
from elasticsearch import Elasticsearch
import psycopg2
import io

# ================== CONFIGURATION ==================
ES_HOST = "http://elastic-dev.m15.dzm:80/"
INDEX_NAME = "default_procedure-patients-list"
OUTPUT_JSONL = f"{INDEX_NAME}.jsonl"
OUTPUT_CSV = "output_PA.csv"
SCROLL_SIZE = 1000
REQUEST_TIMEOUT = 60

# Параметры PostgreSQL
DB_PARAMS = {
    'host': 'localhost',
    'port': 5432,
    'dbname': 'mydb',
    'user': 'postgres',
    'password': 'sa'
}

# Имена в колонке filename таблицы sort_headers
SORT_FILENAME_DB = "index.csv"        # для основного CSV
SORT_INDEX_FILENAME_DB = "index_final"  # для прямой загрузки в БД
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

def get_column_order_from_db(table_name, filename_value, db_params):
    """
    Возвращает список заголовков (header) из таблицы sort_headers
    для заданного filename.
    """
    try:
        conn = psycopg2.connect(**db_params)
        cur = conn.cursor()
        query = f"SELECT header FROM {table_name} WHERE filename = %s ORDER BY header"
        cur.execute(query, (filename_value,))
        rows = cur.fetchall()
        cur.close()
        conn.close()
        if rows:
            order = [row[0] for row in rows]
            print(f"Загружен порядок колонок из таблицы {table_name} для {filename_value}: {len(order)} колонок")
            return order
        else:
            print(f"В таблице {table_name} нет записей для filename = {filename_value}.")
            return None
    except Exception as e:
        print(f"Ошибка при чтении порядка колонок из БД: {e}", file=sys.stderr)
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

def load_csv_to_table(csv_file, table_name, conn_params):
    """Загружает данные из CSV в таблицу PostgreSQL."""
    if not os.path.exists(csv_file):
        print(f"Файл {csv_file} не найден, пропускаем загрузку в {table_name}.", file=sys.stderr)
        return

    with open(csv_file, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f, delimiter=';')
        try:
            header = next(reader)
        except StopIteration:
            print(f"Файл {csv_file} пуст, не загружаем.", file=sys.stderr)
            return
        clean_header = [col.strip().strip('\ufeff') for col in header]
        quoted_columns = [f'"{col}"' for col in clean_header]

    try:
        conn = psycopg2.connect(**conn_params)
        conn.autocommit = False
        cur = conn.cursor()

        create_query = f"""
        CREATE TABLE IF NOT EXISTS {table_name} (
            {', '.join([f'{col} TEXT' for col in quoted_columns])}
        )
        """
        cur.execute(create_query)
        conn.commit()

        data_buffer = io.StringIO()
        with open(csv_file, 'r', encoding='utf-8-sig') as f:
            next(f)
            for line in f:
                data_buffer.write(line)
        data_buffer.seek(0)

        copy_sql = f"""
        COPY {table_name} ({', '.join(quoted_columns)})
        FROM STDIN WITH (FORMAT csv, DELIMITER ';', QUOTE '"', HEADER false)
        """
        cur.copy_expert(copy_sql, data_buffer)
        conn.commit()
        print(f"Успешно загружено {cur.rowcount} строк в таблицу {table_name}")

    except Exception as e:
        print(f"Ошибка при загрузке {csv_file} в {table_name}: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

def load_rows_to_table_directly(rows, column_order, table_name, conn_params):
    """
    Загружает список словарей rows в таблицу table_name,
    используя строгий порядок колонок column_order.
    Промежуточный файл не создаётся.
    """
    if not column_order:
        raise ValueError("column_order не может быть пустым")
    if not rows:
        print(f"Нет строк для загрузки в {table_name}.")
        return

    quoted_columns = [f'"{col}"' for col in column_order]

    # Создаём таблицу, если её нет
    conn = psycopg2.connect(**conn_params)
    conn.autocommit = False
    cur = conn.cursor()
    try:
        create_query = f"""
        CREATE TABLE IF NOT EXISTS {table_name} (
            {', '.join([f'{col} TEXT' for col in quoted_columns])}
        )
        """
        cur.execute(create_query)
        conn.commit()

        # Формируем буфер в памяти для COPY
        buffer = io.StringIO()
        # Заголовок не пишем (HEADER false)
        for row in rows:
            # Берём значение для каждой колонки из column_order, если нет - пустая строка
            values = [row.get(col, '') for col in column_order]
            # Экранирование кавычек и запись в CSV формате
            line = ';'.join(f'"{str(v).replace(chr(34), chr(34)+chr(34))}"' for v in values)
            buffer.write(line + '\n')
        buffer.seek(0)

        copy_sql = f"""
        COPY {table_name} ({', '.join(quoted_columns)})
        FROM STDIN WITH (FORMAT csv, DELIMITER ';', QUOTE '"', HEADER false)
        """
        cur.copy_expert(copy_sql, buffer)
        conn.commit()
        print(f"Успешно загружено {cur.rowcount} строк в таблицу {table_name} (прямая загрузка, без промежуточного файла)")
    except Exception as e:
        print(f"Ошибка при прямой загрузке в {table_name}: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
    finally:
        cur.close()
        conn.close()

def main():
    es = Elasticsearch([ES_HOST], verify_certs=False, ssl_show_warn=False)

    try:
        response = es.search(
            index=INDEX_NAME,
            scroll=f"{REQUEST_TIMEOUT}m",
            size=SCROLL_SIZE,
            query={"match_all": {}},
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

    # 1. Формируем и загружаем output_PA.csv в таблицу index
    col_order_pa = get_column_order_from_db('sort_headers', SORT_FILENAME_DB, DB_PARAMS)
    final_pa = write_csv_normal(OUTPUT_CSV, rows, all_keys, col_order_pa)
    print(f"Создан {OUTPUT_CSV}: {len(rows)} строк, {len(final_pa)} столбцов")
    if col_order_pa:
        print(f"  Порядок из БД (filename = {SORT_FILENAME_DB}) + алфавитные дополнения")
    else:
        print(f"  Порядок алфавитный (нет данных в sort_headers для {SORT_FILENAME_DB})")

    # Загружаем output_PA.csv в таблицу index
    load_csv_to_table(OUTPUT_CSV, 'index', DB_PARAMS)

    # 2. Прямая загрузка в таблицу index_final (без создания CSV-файла)
    col_order_index = get_column_order_from_db('sort_headers', SORT_INDEX_FILENAME_DB, DB_PARAMS)
    if col_order_index:
        print(f"Выполняется прямая загрузка {len(rows)} строк в таблицу index_final (порядок из БД для {SORT_INDEX_FILENAME_DB})")
        load_rows_to_table_directly(rows, col_order_index, 'index_final', DB_PARAMS)
    else:
        print(f"В таблице sort_headers нет записей для filename = {SORT_INDEX_FILENAME_DB}. Таблица index_final не заполнена.")

if __name__ == "__main__":
    main()