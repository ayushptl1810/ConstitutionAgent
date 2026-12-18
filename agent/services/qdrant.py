import os
import subprocess
import time
from qdrant_client import QdrantClient
from utils.config import settings

def is_container_running(container_name: str) -> bool:
    """Check if a docker container is currently running."""
    try:
        result = subprocess.run(
            ["docker", "ps", "--filter", f"name={container_name}", "--format", "{{.Names}}"],
            capture_output=True,
            text=True,
            check=True
        )
        return container_name in result.stdout.strip()
    except subprocess.CalledProcessError:
        return False

def is_container_exists(container_name: str) -> bool:
    """Check if a docker container exists (even if stopped)."""
    try:
        result = subprocess.run(
            ["docker", "ps", "-a", "--filter", f"name={container_name}", "--format", "{{.Names}}"],
            capture_output=True,
            text=True,
            check=True
        )
        return container_name in result.stdout.strip()
    except subprocess.CalledProcessError:
        return False

def start_qdrant_docker():
    """Starts the Qdrant docker container as a subprocess."""
    if settings.QDRANT_ENDPOINT or settings.QDRANT_LOCAL_PATH:
        print("📍 Cloud/embedded Qdrant detected. Skipping local Docker lifecycle.")
        return

    container_name = settings.QDRANT_CONTAINER_NAME
    
    if is_container_running(container_name):
        print(f"Container '{container_name}' is already running.")
        return

    if is_container_exists(container_name):
        print(f"Container '{container_name}' exists but is stopped. Starting it...")
        subprocess.run(["docker", "start", container_name], check=True)
    else:
        # We go up two levels from services to repository root
        root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        storage_path = os.path.join(root_dir, "qdrant_storage")
        os.makedirs(storage_path, exist_ok=True)
        
        # Run new container
        # -d: Detached mode
        # -p: Map ports
        # -v: Mount local directory for persistence
        subprocess.run([
            "docker", "run", "-d",
            "--name", container_name,
            "-p", f"{settings.QDRANT_PORT}:{settings.QDRANT_PORT}",
            "-v", f"{storage_path}:/qdrant/storage",
            settings.QDRANT_DOCKER_IMAGE
        ], check=True)
    
    # Wait for Qdrant to be ready
    print("Waiting for Qdrant to accept connections...")
    client = get_qdrant_client()
    for _ in range(30):  # Wait up to 30 seconds
        try:
            client.get_collections()
            print("Qdrant is ready!")
            return
        except Exception:
            time.sleep(1)
    
    print("Warning: Qdrant might not be ready yet.")

def stop_qdrant_docker():
    """Stops the Qdrant docker container."""
    if settings.QDRANT_ENDPOINT or settings.QDRANT_LOCAL_PATH:
        return
    container_name = settings.QDRANT_CONTAINER_NAME
    try:
        subprocess.run(["docker", "stop", container_name], check=True)
        print("Qdrant container stopped.")
    except subprocess.CalledProcessError as e:
        print(f"Error stopping container: {e}")

_local_client: QdrantClient | None = None

def get_qdrant_client() -> QdrantClient:
    """Returns a Qdrant client instance."""
    global _local_client
    if not settings.QDRANT_ENDPOINT and settings.QDRANT_LOCAL_PATH:
        # Embedded mode locks the folder, so share one client per process.
        if _local_client is None:
            path = settings.QDRANT_LOCAL_PATH
            if not os.path.isabs(path):
                path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), path)
            _local_client = QdrantClient(path=path)
        return _local_client
    if settings.QDRANT_ENDPOINT:
        return QdrantClient(url=settings.QDRANT_ENDPOINT, api_key=settings.QDRANT_API_KEY)
    return QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
