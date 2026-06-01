#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import psycopg2
import sys
import os
from datetime import datetime

# ================== КОНФИГУРАЦИЯ (скопирована из !NEW_v2.py) ==================
DB_PARAMS = {
    'host': 'localhost',
    'port': 5432,
    'dbname': 'mydb',
    'user': 'postgres',
    'password': 'sa'
}
TABLE_NAME = 'index_final'
OUTPUT_HTML = 'table_report.html'
# =============================================================================

def generate_html_table(rows, columns):
    """
    Генерирует HTML-код с таблицей, используя Bootstrap 5 и DataTables.
    :param rows: список кортежей с данными
    :param columns: список названий колонок
    :return: строка HTML
    """
    # Экранирование спецсимволов для HTML
    def escape_html(text):
        if text is None:
            return ''
        text = str(text)
        return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')

    # Построение строк таблицы
    tbody_rows = []
    for row in rows:
        tbody_rows.append('<tr>' + ''.join(f'<td>{escape_html(cell)}</td>' for cell in row) + '</tr>')

    # Заголовки таблицы
    thead = '<thead><tr>' + ''.join(f'<th>{escape_html(col)}</th>' for col in columns) + '</tr></thead>'

    # Полный HTML
    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=yes">
    <title>Отчёт: {TABLE_NAME}</title>
    <!-- Bootstrap 5 CSS -->
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0-alpha1/dist/css/bootstrap.min.css" rel="stylesheet">
    <!-- DataTables CSS -->
    <link rel="stylesheet" href="https://cdn.datatables.net/1.13.4/css/dataTables.bootstrap5.min.css">
    <style>
        body {{
            background-color: #f8f9fc;
            padding: 20px;
        }}
        .card {{
            border-radius: 0.75rem;
            box-shadow: 0 0.5rem 1rem rgba(0,0,0,0.05);
        }}
        .card-header {{
            background-color: #0d6efd;
            color: white;
            font-weight: 500;
            border-radius: 0.75rem 0.75rem 0 0 !important;
        }}
        .table-responsive {{
            overflow-x: auto;
        }}
        .dataTables_wrapper .dataTables_length, 
        .dataTables_wrapper .dataTables_filter {{
            margin-bottom: 1rem;
        }}
        th {{
            background-color: #e9ecef;
            white-space: nowrap;
        }}
        td {{
            white-space: nowrap;
            max-width: 300px;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        footer {{
            text-align: center;
            margin-top: 2rem;
            color: #6c757d;
            font-size: 0.85rem;
        }}
    </style>
</head>
<body>
<div class="container-fluid">
    <div class="card">
        <div class="card-header">
            <h3 class="mb-0">📋 Таблица: {TABLE_NAME}</h3>
            <small>Сформировано: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}</small>
        </div>
        <div class="card-body">
            <div class="table-responsive">
                <table id="dataTable" class="table table-striped table-bordered table-hover" style="width:100%">
                    {thead}
                    <tbody>
                        {''.join(tbody_rows)}
                    </tbody>
                </table>
            </div>
        </div>
    </div>
    <footer>
        PostgreSQL • Таблица «{TABLE_NAME}» • Всего записей: {len(rows)}
    </footer>
</div>

<!-- jQuery -->
<script src="https://code.jquery.com/jquery-3.6.0.min.js"></script>
<!-- Bootstrap 5 JS -->
<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0-alpha1/dist/js/bootstrap.bundle.min.js"></script>
<!-- DataTables JS -->
<script src="https://cdn.datatables.net/1.13.4/js/jquery.dataTables.min.js"></script>
<script src="https://cdn.datatables.net/1.13.4/js/dataTables.bootstrap5.min.js"></script>
<script>
    $(document).ready(function() {{
        $('#dataTable').DataTable({{
            "pageLength": 25,
            "lengthMenu": [[10, 25, 50, 100, -1], [10, 25, 50, 100, "Все"]],
            "language": {{
                "url": "//cdn.datatables.net/plug-ins/1.13.4/i18n/ru.json"
            }},
            "scrollX": true,
            "autoWidth": false,
            "order": []
        }});
    }});
</script>
</body>
</html>"""
    return html

def main():
    # Проверка наличия модуля psycopg2
    try:
        import psycopg2
    except ImportError:
        print("Ошибка: модуль 'psycopg2' не установлен. Выполните: pip install psycopg2-binary", file=sys.stderr)
        sys.exit(1)

    conn = None
    cur = None
    try:
        # Подключение к БД
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()

        # Проверяем существование таблицы
        cur.execute(f"""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = '{TABLE_NAME}'
            );
        """)
        table_exists = cur.fetchone()[0]
        if not table_exists:
            print(f"Таблица '{TABLE_NAME}' не существует в базе данных.", file=sys.stderr)
            sys.exit(1)

        # Получаем все данные
        cur.execute(f"SELECT * FROM {TABLE_NAME}")
        rows = cur.fetchall()
        if not rows:
            print(f"Таблица '{TABLE_NAME}' пуста. Нечего отображать.", file=sys.stderr)
            sys.exit(0)

        # Получаем имена колонок
        col_names = [desc[0] for desc in cur.description]

        print(f"Найдено {len(rows)} записей, {len(col_names)} колонок.")

        # Генерируем HTML
        html_content = generate_html_table(rows, col_names)

        # Записываем в файл
        with open(OUTPUT_HTML, 'w', encoding='utf-8') as f:
            f.write(html_content)

        print(f"✅ HTML-отчёт успешно создан: {os.path.abspath(OUTPUT_HTML)}")
        print(f"Откройте файл в браузере для просмотра.")

    except psycopg2.Error as e:
        print(f"Ошибка PostgreSQL: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Непредвиденная ошибка: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

if __name__ == "__main__":
    main()