# db.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import csv
import io
import sys
import psycopg2
from typing import Dict, List, Optional, Any
from config import DB_PARAMS

# ---------- Работа с таблицей config (для API) ----------
def init_config_table():
    """Создаёт таблицу config и заполняет значениями по умолчанию."""
    default_config = {
        'assignmentCompositionUid': '550e8400-e29b-41d4-a716-446655440000',
        'code': 'PROC_ROLLBACK_01',
        'workplaceId': 'workplace_40',
        'doctorName': 'Крылова Татьяна Сергеевна',
        'doctorJob': 'Радиолог',
        'resultCompositionUid': 'res_12345678-1234-1234-1234-123456789abc',
        'careCaseId': '3fa85f64-5717-4562-b3fc-2c963f66afa6',
        'patientId': 'patient_67890',
        'ehrId': 'ehr_12345',
        'assignmentId': '3fa85f64-5717-4562-b3fc-2c963f66afa6',
        'assignmentCode': 'ASSIGN_CODE_001',
        'assignmentName': 'МРТ головы',
        'assigneeId': '101',
        'assigneeName': 'Исполнитель Иванов',
        'cito': 'CITO',
        'effectArea': 'Голова',
        'room': 'Каб. МРТ-1',
        'deviceId': 'MRT_01',
        'scheduleCode': 'SCHED_001',
        'periodCode': 'MORNING',
        'procedureDressing': 'Нет',
        'isDoctor': 'True',
        'procedureCount': '1',
        'pmuNaz': 'PMU_001',
        'byExecutor': 'True',
        'description': 'Пациент стабилен',
        'dayTimePeriod': 'MORNING',
        'compositionUid': 'd0e1f2a3-4567-8901-2345-abcdef012345',
        'executorId': '202',
    }
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.commit()
        for key, val in default_config.items():
            cur.execute(
                "INSERT INTO config (key, value) VALUES (%s, %s) ON CONFLICT (key) DO NOTHING",
                (key, str(val))
            )
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Ошибка init config: {e}", file=sys.stderr)

def load_config() -> Dict[str, str]:
    """Загружает всю таблицу config в словарь."""
    config = {}
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        cur.execute("SELECT key, value FROM config")
        for key, val in cur.fetchall():
            config[key] = val
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Ошибка load config: {e}", file=sys.stderr)
    return config

# ---------- Работа с таблицами index, keys, sort_headers ----------
def get_sort_headers_from_index() -> List[str]:
    """Получает sort_headers из таблицы index (первая строка)."""
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        cur.execute("SELECT sort_headers FROM index LIMIT 1;")
        row = cur.fetchone()
        cur.close()
        conn.close()
        if not row or not row[0]:
            raise ValueError("Таблица index пуста или поле sort_headers не содержит значения.")
        raw = row[0].strip()
        if raw.startswith('[') and raw.endswith(']'):
            columns = json.loads(raw)
        else:
            columns = [c.strip() for c in raw.split(',')]
        if not columns:
            raise ValueError("sort_headers не содержит допустимых имён колонок.")
        return columns
    except Exception as e:
        raise RuntimeError(f"Ошибка получения sort_headers из index: {e}")

def create_keys_table(column_names: List[str]) -> None:
    """Создаёт таблицу keys с заданными колонками (все TEXT)."""
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        cur.execute("DROP TABLE IF EXISTS keys;")
        columns_def = ", ".join([f'"{col}" TEXT' for col in column_names])
        cur.execute(f"CREATE TABLE keys ({columns_def});")
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        raise RuntimeError(f"Ошибка создания таблицы keys: {e}")

def copy_index_to_keys() -> int:
    """Копирует данные из index в keys, используя колонки из sort_headers."""
    try:
        columns = get_sort_headers_from_index()
        create_keys_table(columns)
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        select_cols = ", ".join([f'"{col}"' for col in columns])
        cur.execute(f"INSERT INTO keys ({select_cols}) SELECT {select_cols} FROM index;")
        inserted = cur.rowcount
        conn.commit()
        cur.close()
        conn.close()
        return inserted
    except Exception as e:
        raise RuntimeError(f"Ошибка копирования index -> keys: {e}")

def get_column_order_from_db(table_name: str, filename_value: str) -> Optional[List[str]]:
    """Возвращает список заголовков из sort_headers для заданного filename."""
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        query = f"SELECT header FROM {table_name} WHERE filename = %s ORDER BY header"
        cur.execute(query, (filename_value,))
        rows = cur.fetchall()
        cur.close()
        conn.close()
        if rows:
            order = [row[0] for row in rows]
            print(f"Загружен порядок колонок из {table_name} для {filename_value}: {len(order)} колонок")
            return order
        else:
            print(f"В таблице {table_name} нет записей для filename = {filename_value}.")
            return None
    except Exception as e:
        print(f"Ошибка при чтении порядка колонок из БД: {e}", file=sys.stderr)
        return None

def load_csv_to_table(csv_file: str, table_name: str):
    """Загружает данные из CSV-файла в таблицу PostgreSQL."""
    import os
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
        conn = psycopg2.connect(**DB_PARAMS)
        conn.autocommit = False
        cur = conn.cursor()
        create_query = f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join([f'{col} TEXT' for col in quoted_columns])})"
        cur.execute(create_query)
        conn.commit()
        data_buffer = io.StringIO()
        with open(csv_file, 'r', encoding='utf-8-sig') as f:
            next(f)  # skip header
            for line in f:
                data_buffer.write(line)
        data_buffer.seek(0)
        copy_sql = f"COPY {table_name} ({', '.join(quoted_columns)}) FROM STDIN WITH (FORMAT csv, DELIMITER ';', QUOTE '\"', HEADER false)"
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

def load_rows_to_table_directly(rows: List[Dict], column_order: List[str], table_name: str):
    """Загружает список словарей напрямую в таблицу (без промежуточного CSV)."""
    if not column_order:
        raise ValueError("column_order не может быть пустым")
    if not rows:
        print(f"Нет строк для загрузки в {table_name}.")
        return
    quoted_columns = [f'"{col}"' for col in column_order]
    conn = psycopg2.connect(**DB_PARAMS)
    conn.autocommit = False
    cur = conn.cursor()
    try:
        create_query = f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join([f'{col} TEXT' for col in quoted_columns])})"
        cur.execute(create_query)
        conn.commit()
        buffer = io.StringIO()
        for row in rows:
            values = [row.get(col, '') for col in column_order]
            line = ';'.join(f'"{str(v).replace(chr(34), chr(34)+chr(34))}"' for v in values)
            buffer.write(line + '\n')
        buffer.seek(0)
        copy_sql = f"COPY {table_name} ({', '.join(quoted_columns)}) FROM STDIN WITH (FORMAT csv, DELIMITER ';', QUOTE '\"', HEADER false)"
        cur.copy_expert(copy_sql, buffer)
        conn.commit()
        print(f"Успешно загружено {cur.rowcount} строк в таблицу {table_name} (прямая загрузка)")
    except Exception as e:
        print(f"Ошибка при прямой загрузке в {table_name}: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
    finally:
        cur.close()
        conn.close()