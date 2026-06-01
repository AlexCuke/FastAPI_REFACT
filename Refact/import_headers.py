# import_headers.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import csv
import os
import psycopg2
from config import DB_PARAMS

FILE_MAPPING = {
    'sort.csv': 'index',
    'sort_index.csv': 'index_final',
    'keys.csv': 'keys'
}
TABLE_NAME = 'sort_headers'

def load_headers_to_table(mapping, table_name, db_params):
    conn = psycopg2.connect(**db_params)
    cur = conn.cursor()
    cur.execute(f"CREATE TABLE IF NOT EXISTS {table_name} (filename TEXT, header TEXT)")
    conn.commit()
    cur.execute(f"DELETE FROM {table_name}")
    conn.commit()
    inserted = 0
    for filepath, new_name in mapping.items():
        if not os.path.exists(filepath):
            print(f"Файл {filepath} не найден, пропускаем.")
            continue
        with open(filepath, 'r', encoding='utf-8-sig') as f:
            reader = csv.reader(f, delimiter=';')
            try:
                raw_headers = next(reader)
            except StopIteration:
                print(f"Файл {filepath} пуст, пропускаем.")
                continue
            clean_headers = []
            for col in raw_headers:
                col = col.strip().strip('\ufeff')
                if col:
                    clean_headers.append(col)
            for header in clean_headers:
                cur.execute(f"INSERT INTO {table_name} (filename, header) VALUES (%s, %s)", (new_name, header))
                inserted += 1
    conn.commit()
    print(f"Загружено {inserted} заголовков в таблицу {table_name}")
    cur.execute(f"SELECT * FROM {table_name} LIMIT 5")
    for row in cur.fetchall():
        print(f"  {row[0]} -> {row[1]}")
    cur.close()
    conn.close()

if __name__ == "__main__":
    load_headers_to_table(FILE_MAPPING, TABLE_NAME, DB_PARAMS)