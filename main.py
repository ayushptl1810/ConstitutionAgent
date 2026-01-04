from fastapi import FastAPI
from contextlib import asynccontextmanager
from qdrant_client.http.models import Distance, VectorParams
from services.qdrant import start_qdrant_docker, stop_qdrant_docker, get_qdrant_client
from utils.config import settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    start_qdrant_docker()
    
    # Initialize client to verify connection or setup collections
    client = get_qdrant_client()
    
    # Example: Create a collection if it doesn't exist
    collection_name = settings.QDRANT_COLLECTION_NAME
    try:
        collections = client.get_collections()
        if not any(c.name == collection_name for c in collections.collections):
            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=4, distance=Distance.DOT),
            )
            print(f"Created collection: {collection_name}")
    except Exception as e:
        print(f"Failed to initialize Qdrant collection: {e}")
            
    yield
    
    # Shutdown
    stop_qdrant_docker()
    print("FastAPI app shutting down.")

app = FastAPI(lifespan=lifespan)

@app.get("/")
async def root():
    return {"message": "FastAPI with Qdrant is running"}

@app.get("/health")
async def health_check():
    try:
        client = get_qdrant_client()
        info = client.get_collections()
        return {"status": "ok", "qdrant_collections": [c.name for c in info.collections]}
    except Exception as e:
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.APP_HOST, port=settings.APP_PORT)
