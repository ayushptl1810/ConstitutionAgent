from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # App Settings
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    
    # Qdrant Settings
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_DOCKER_IMAGE: str = "qdrant/qdrant"
    QDRANT_CONTAINER_NAME: str = "fastapi_qdrant_instance"
    QDRANT_COLLECTION_NAME: str = "test_collection"

    # Gemini Settings (captured from .env)
    GEMINI_API_KEY: str | None = None
    GEMINI_API_MODEL: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
