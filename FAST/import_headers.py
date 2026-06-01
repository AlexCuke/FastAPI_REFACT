import asyncio
import csv
import os
import asyncpg
from config import settings

FILE_MAPPING = {
    'sort.csv': 'index',
    'sort_index.csv': 'index_final',
    'keys.csv': 'keys'
}
TABLE_NAME = 'sort_headers'

async def load_headers_to_table():
    conn = await asyncpg.connect(**settings.DB_PARAMS)
    await conn.execute(f"CREATE TABLE IF NOT EXISTS {TABLE_NAME} (filename TEXT, header TEXT)")
    await conn.execute(f"DELETE FROM {TABLE_NAME}")
    inserted = 0
    for filepath, new_name in FILE_MAPPING.items():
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
                await conn.execute(f"INSERT INTO {TABLE_NAME} (filename, header) VALUES ($1, $2)", new_name, header)
                inserted += 1
    print(f"Загружено {inserted} заголовков в таблицу {TABLE_NAME}")
    rows = await conn.fetch(f"SELECT * FROM {TABLE_NAME} LIMIT 5")
    for row in rows:
        print(f"  {row['filename']} -> {row['header']}")
    await conn.close()

if __name__ == "__main__":
    asyncio.run(load_headers_to_table())