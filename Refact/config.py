# config.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# API
BASE_URL = "http://procedure-dev.m15.dzm"
REQUEST_TIMEOUT = 10

# Elasticsearch
ES_HOST = "http://elastic-dev.m15.dzm:80/"
INDEX_NAME = "default_procedure-patients-list"
SCROLL_SIZE = 1000
REQUEST_TIMEOUT_ES = 60
OUTPUT_JSONL = f"{INDEX_NAME}.jsonl"
OUTPUT_CSV = "output_PA.csv"

# PostgreSQL
DB_PARAMS = {
    'host': 'localhost',
    'port': 5432,
    'dbname': 'mydb',
    'user': 'postgres',
    'password': 'sa'
}

# Имена в таблице sort_headers
SORT_FILENAME_DB = "index.csv"
SORT_INDEX_FILENAME_DB = "index_final"