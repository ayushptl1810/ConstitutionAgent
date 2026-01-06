import os
import subprocess
import time
from neo4j import GraphDatabase, Driver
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

def start_neo4j_docker():
    """Starts the Neo4j docker container as a subprocess."""
    container_name = settings.NEO4J_CONTAINER_NAME
    print(f"Checking for Neo4j container '{container_name}'...")
    
    if is_container_running(container_name):
        print(f"Container '{container_name}' is already running.")
        return

    if is_container_exists(container_name):
        print(f"Container '{container_name}' exists but is stopped. Starting it...")
        subprocess.run(["docker", "start", container_name], check=True)
    else:
        print(f"Container '{container_name}' does not exist. Creating and starting...")
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        storage_path = os.path.join(root_dir, "neo4j_data")
        os.makedirs(storage_path, exist_ok=True)
        
        # Run new container
        subprocess.run([
            "docker", "run", "-d",
            "--name", container_name,
            "-p", f"{settings.NEO4J_HTTP_PORT}:7474",
            "-p", f"{settings.NEO4J_BOLT_PORT}:7687",
            "-v", f"{storage_path}:/data",
            "-e", f"NEO4J_AUTH={settings.NEO4J_USER}/{settings.NEO4J_PASSWORD}",
            settings.NEO4J_DOCKER_IMAGE
        ], check=True)
    
    # Wait for Neo4j to be ready
    print("Waiting for Neo4j to accept connections (this can take 15-30s)...")
    uri = f"bolt://{settings.NEO4J_HOST}:{settings.NEO4J_BOLT_PORT}"
    auth = (settings.NEO4J_USER, settings.NEO4J_PASSWORD)
    
    for i in range(45):  # Wait up to 45 seconds
        try:
            with GraphDatabase.driver(uri, auth=auth) as driver:
                driver.verify_connectivity()
                print("Neo4j is ready!")
                return
        except Exception:
            time.sleep(1)
            if i % 5 == 0:
                print("Waiting for Neo4j...")
    
    print("Warning: Neo4j might not be ready yet.")

def stop_neo4j_docker():
    """Stops the Neo4j docker container."""
    container_name = settings.NEO4J_CONTAINER_NAME
    print(f"Stopping Neo4j container '{container_name}'...")
    try:
        subprocess.run(["docker", "stop", container_name], check=True)
        print("Neo4j container stopped.")
    except subprocess.CalledProcessError as e:
        print(f"Error stopping container: {e}")

def get_neo4j_driver() -> Driver:
    """Returns a Neo4j driver instance."""
    uri = f"bolt://{settings.NEO4J_HOST}:{settings.NEO4J_BOLT_PORT}"
    auth = (settings.NEO4J_USER, settings.NEO4J_PASSWORD)
    return GraphDatabase.driver(uri, auth=auth)
