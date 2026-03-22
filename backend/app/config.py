import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+psycopg2://job_user:job_pass@localhost:5432/job_scraper_db"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Milvus Vector DB
    MILVUS_HOST: str = "localhost"
    MILVUS_PORT: int = 19530
    
    # Celery
    CELERY_BROKER: str = "redis://localhost:6379/0"
    CELERY_BACKEND: str = "redis://localhost:6379/1"
    
    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    CORS_ORIGINS: list = ["http://localhost:5173", "http://localhost:3000", "*"]
    
    # Job Scraping
    MAX_WORKERS: int = 3
    REQUEST_TIMEOUT: int = 30
    RETRY_ATTEMPTS: int = 3
    
    # SBERT Model
    EMBEDDING_MODEL: str = "all-mpnet-base-v2"
    EMBEDDING_DIMENSION: int = 768
    
    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # Optional partner / external connector credentials
    LINKEDIN_API_TOKEN: str | None = None
    INDEED_API_TOKEN: str | None = None
    GOOGLE_JOBS_API_KEY: str | None = None
    YC_CONNECTOR_ENABLED: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
