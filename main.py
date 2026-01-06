from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional
from contextlib import asynccontextmanager
from services.qdrant import start_qdrant_docker, stop_qdrant_docker, get_qdrant_client
from services.neo4j import start_neo4j_docker, stop_neo4j_docker
from utils.config import settings
from core.search import SearchService

# Global service instance
search_service = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure containers are running
    print("Starting Qdrant container...")
    start_qdrant_docker()
    print("Starting Neo4j container...")
    start_neo4j_docker()
    
    # Initialize Search Service (loads models)
    global search_service
    try:
        search_service = SearchService()
        print("Search Service initialized.")
    except Exception as e:
        print(f"Failed to initialize Search Service: {e}")
    
    yield
    
    # Shutdown: Stop containers
    print("Stopping Qdrant container...")
    stop_qdrant_docker()
    print("Stopping Neo4j container...")
    stop_neo4j_docker()

app = FastAPI(lifespan=lifespan)

class SearchRequest(BaseModel):
    query: str
    limit: int = 5
    filters: Optional[Dict[str, Any]] = None

@app.get("/")
def read_root():
    return {"message": "Constitution Agent API (Qdrant + Neo4j) is running"}

@app.get("/health")
def health_check():
    health_status = {"status": "healthy", "qdrant": "unknown", "neo4j": "unknown"}
    
    # Check Qdrant
    try:
        client = get_qdrant_client()
        collections = client.get_collections()
        health_status["qdrant"] = "connected"
    except Exception as e:
        health_status["qdrant"] = str(e)
        health_status["status"] = "unhealthy"

    # Check Neo4j is implicitly managed by docker service, but we could add a driver check here if needed
    
    return health_status

@app.post("/search")
def search_amendments(request: SearchRequest):
    if not search_service:
        raise HTTPException(status_code=503, detail="Search service not initialized")
    
    try:
        results = search_service.search(
            query=request.query,
            limit=request.limit,
            filters=request.filters
        )
        return {"results": results}
    except Exception as e:
        # Log error in production
        print(f"Search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
