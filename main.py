from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional
from contextlib import asynccontextmanager
from services.qdrant import start_qdrant_docker, stop_qdrant_docker, get_qdrant_client
from services.neo4j import start_neo4j_docker, stop_neo4j_docker
from utils.config import settings
# Import the LangGraph app
from core.graph_workflow import app as graph_app

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure containers are running
    print("Starting Qdrant container...")
    start_qdrant_docker()
    print("Starting Neo4j container...")
    start_neo4j_docker()
    
    # Pre-loading models happens inside the services instantiated in graph_workflow
    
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
    return {"message": "Constitution Agent API (LangGraph Edition) is running"}

@app.get("/health")
def health_check():
    health_status = {"status": "healthy", "qdrant": "unknown", "neo4j": "unknown"}
    try:
        client = get_qdrant_client()
        collections = client.get_collections()
        health_status["qdrant"] = "connected"
    except Exception as e:
        health_status["qdrant"] = str(e)
        health_status["status"] = "unhealthy"
    return health_status

@app.post("/search")
async def search_amendments(request: SearchRequest):
    try:
        # Invoke LangGraph
        initial_state = {"query": request.query, "retry_count": 0}
        result = await graph_app.ainvoke(initial_state)
        
        # Format output from final state
        return {
            "query": result["query"],
            "answer": result["draft_answer"].get("answer"),
            "constitutional_status": result["draft_answer"].get("constitutional_status"),
            "confidence": result["critique"].get("final_confidence"),
            "sources": result["draft_answer"].get("sources"),
            "quality_grade": result["critique"].get("quality_grade"),
            "execution_trace": result["trace"]
        }
    except Exception as e:
        print(f"Graph execution error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
