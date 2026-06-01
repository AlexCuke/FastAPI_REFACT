from fastapi import FastAPI
from app.api.v1.endpoints import router as v1_router

app = FastAPI(title="Elasticsearch Extraction Service", version="1.0.0")

app.include_router(v1_router)

@app.get("/")
async def root():
    return {"message": "Elasticsearch Extraction Service is running", "version": "v1"}
