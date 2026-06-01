# FastAPI Elasticsearch Extractor

## Структура проекта
- `app/api/v1/endpoints.py` – эндпоинты API (префикс /api/v1)
- `app/core/config.py` – настройки проекта
- `app/repositories/elastic_repo.py` – работа с Elasticsearch (scroll)
- `app/services/extraction_service.py` – основная бизнес-логика
- `app/services/file_service.py` – запись CSV, загрузка порядка колонок
- `app/utils/flatten_utils.py` – flatten/explode исходных данных

## Установка и запуск
1. Создайте виртуальное окружение: `python -m venv venv`
2. Активируйте: `source venv/bin/activate` (Windows: `venv\Scripts\activate`)
3. Установите зависимости: `pip install -r requirements.txt`
4. Настройте переменные окружения в файле `.env` (см. `app/core/config.py`)
5. Поместите `sort.csv` и `sort_index.csv` в корень проекта (опционально)
6. Запустите сервер: `uvicorn app.main:app --reload`

## API Endpoints
- `POST /api/v1/extract` – запуск выгрузки, возвращает task_id
- `GET /api/v1/extract/{task_id}/status` – статус выполнения
- `GET /api/v1/extract/{task_id}/results` – скачать ZIP с результатами
- `DELETE /api/v1/extract/{task_id}` – удалить задачу

## Примечание
В production замените in-memory хранилище `tasks_store` на Redis или БД.
