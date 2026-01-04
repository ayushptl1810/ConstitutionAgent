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
    container_name = settings.QDRANT_CONTAINER_NAME
    print(f"Checking for Qdrant container '{container_name}'...")
    
    if is_container_running(container_name):
        print(f"Container '{container_name}' is already running.")
        return

    if is_container_exists(container_name):
        print(f"Container '{container_name}' exists but is stopped. Starting it...")
        subprocess.run(["docker", "start", container_name], check=True)
    else:
        print(f"Container '{container_name}' does not exist. Creating and starting...")
        # Create storage directory if it doesn't exist
        # We go up one level from services to root
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
    client = QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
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
    container_name = settings.QDRANT_CONTAINER_NAME
    print(f"Stopping Qdrant container '{container_name}'...")
    try:
        subprocess.run(["docker", "stop", container_name], check=True)
        print("Qdrant container stopped.")
    except subprocess.CalledProcessError as e:
        print(f"Error stopping container: {e}")

def get_qdrant_client() -> QdrantClient:
    """Returns a Qdrant client instance."""
    return QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
