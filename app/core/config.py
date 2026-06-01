from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    es_host: str = "http://elastic-dev.m15.dzm:80/"
    es_user: Optional[str] = None
    es_pass: Optional[str] = None
    index_name: str = "default_procedure-patients-list"
    scroll_size: int = 1000
    request_timeout: int = 60
    sort_filename: str = "sort.csv"
    sort_index_filename: str = "sort_index.csv"

    class Config:
        env_file = ".env"

settings = Settings()
