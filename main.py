from fastapi import FastAPI
from contextlib import asynccontextmanager
from services.qdrant import start_qdrant_docker, stop_qdrant_docker, get_qdrant_client
from utils.config import settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure Qdrant container is running
    print("Starting Qdrant container...")
    start_qdrant_docker()
    yield
    # Shutdown: Stop Qdrant container
    print("Stopping Qdrant container...")
    stop_qdrant_docker()

app = FastAPI(lifespan=lifespan)

@app.get("/")
def read_root():
    return {"message": "Constitution Agent Qdrant Service"}

@app.get("/health")
def health_check():
    try:
        client = get_qdrant_client()
        collections = client.get_collections()
        return {"status": "healthy", "qdrant": "connected", "collections": [c.name for c in collections.collections]}
    except Exception as e:
        return {"status": "unhealthy", "qdrant": str(e)}
