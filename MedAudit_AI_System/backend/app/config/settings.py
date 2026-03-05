from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://mba_user:mba_pass@localhost:5432/medical_bill_analyzer"
    SQLITE_MEMORY_URL: str = "sqlite+aiosqlite:///./agent_memory.db"
    SECRET_KEY: str = "change-this-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    DEBUG: bool = False
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:5174", "http://localhost:3000"]
    UPLOAD_DIR: str = "uploads"
    XGBOOST_MODEL_PATH: str = "models/fraud_xgb.json"
    FAISS_INDEX_PATH: str = "data/policy_index.faiss"

    class Config:
        env_file = ".env"


settings = Settings()
