from elasticsearch import Elasticsearch
from typing import Generator, Dict, Any
from app.core.config import settings

class ElasticsearchRepository:
    def __init__(self):
        es_kwargs = {}
        if settings.es_user and settings.es_pass:
            es_kwargs['basic_auth'] = (settings.es_user, settings.es_pass)
        self.client = Elasticsearch([settings.es_host], **es_kwargs)
        self.index = settings.index_name
        self.scroll_size = settings.scroll_size
        self.timeout = f"{settings.request_timeout}m"

    def stream_all_documents(self, status_callback=None):
        resp = self.client.search(
            index=self.index,
            scroll=self.timeout,
            size=self.scroll_size,
            body={"query": {"match_all": {}}},
            request_timeout=settings.request_timeout
        )
        scroll_id = resp["_scroll_id"]
        total = resp["hits"]["total"]["value"]
        if status_callback:
            status_callback("running", total_docs=total)

        processed = 0
        while True:
            hits = resp["hits"]["hits"]
            if not hits:
                break
            for hit in hits:
                yield hit["_source"]
                processed += 1
                if status_callback and processed % 100 == 0:
                    status_callback("running", processed_docs=processed)
            resp = self.client.scroll(scroll_id=scroll_id, scroll=self.timeout, request_timeout=settings.request_timeout)
            scroll_id = resp["_scroll_id"]

        self.client.clear_scroll(scroll_id=scroll_id)
