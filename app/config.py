from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Внешний API
    BASE_URL: str = "http://procedure-dev.m15.dzm"
    REQUEST_TIMEOUT: int = 10

    # Elasticsearch
    ES_HOST: str = "http://elastic-dev.m15.dzm:80/"
    INDEX_NAME: str = "default_procedure-patients-list"
    SCROLL_SIZE: int = 1000
    REQUEST_TIMEOUT_ES: int = 60
    OUTPUT_JSONL: str = "export.jsonl"
    OUTPUT_CSV: str = "output_PA.csv"

    # PostgreSQL
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "mydb"
    DB_USER: str = "postgres"
    DB_PASSWORD: str = "sa"

    @property
    def DB_PARAMS(self):
        return {
            'host': self.DB_HOST,
            'port': self.DB_PORT,
            'dbname': self.DB_NAME,
            'user': self.DB_USER,
            'password': self.DB_PASSWORD,
        }

    # Имена в таблице sort_headers
    SORT_FILENAME_DB: str = "index.csv"
    SORT_INDEX_FILENAME_DB: str = "index_final"

    class Config:
        env_file = ".env"

settings = Settings()