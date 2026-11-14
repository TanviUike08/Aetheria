import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    # App Settings
    APP_NAME: str = "Intelligent Meeting Memory & Analysis Platform"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8000
    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000"
    ]

    # Supabase Settings
    SUPA_PROJECT_URL: str = Field(default="https://placeholder-project.supabase.co", validation_alias="SUPA_PROJECT_URL")
    SUPA_ANON_KEY: str = Field(default="placeholder-anon-key", validation_alias="SUPA_ANON_KEY")
    SUPA_SERVICE_ROLE_KEY: str = Field(default="", validation_alias="SUPA_SERVICE_ROLE_KEY")
    SUPA_JWT_SECRET: str = Field(default="placeholder-jwt-secret-min-32-chars-long", validation_alias="SUPA_JWT_SECRET")
    SUPA_STORAGE_BUCKET: str = "meeting-recordings"

    # AI & Gemini API Settings
    # Supports any modern Gemini model: gemini-1.5-flash, gemini-1.5-pro, gemini-2.0-flash
    GEMINI_API_KEY: str = Field(default="", validation_alias="GEMINI_API_KEY")
    GEMINI_MODEL: str = Field(default="gemini-1.5-flash", validation_alias="GEMINI_MODEL")

    # Speech-to-Text (Whisper) Settings
    WHISPER_MODEL_SIZE: str = "base.en"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"

    # Vector Database & Embeddings
    CHROMADB_PERSIST_DIR: str = "./data/chromadb"
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"

    # Optional Speaker Diarization
    HUGGINGFACE_TOKEN: str = ""

    # Graceful Fallback Mode for Development
    ENABLE_DEMO_FALLBACK: bool = True

    model_config = SettingsConfigDict(
        env_file=(".env", ".env.example"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def supabase_url(self) -> str:
        return os.environ.get("SUPABASE_URL") or os.environ.get("SUPA_PROJECT_URL") or self.SUPA_PROJECT_URL or ""

    @property
    def supabase_anon_key(self) -> str:
        return os.environ.get("SUPABASE_ANON_KEY") or os.environ.get("SUPA_ANON_KEY") or self.SUPA_ANON_KEY or ""

    @property
    def supabase_service_role_key(self) -> str:
        return os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPA_SERVICE_ROLE_KEY") or self.SUPA_SERVICE_ROLE_KEY or ""

    @property
    def supabase_jwt_secret(self) -> str:
        return os.environ.get("SUPABASE_JWT_SECRET") or os.environ.get("SUPA_JWT_SECRET") or self.SUPA_JWT_SECRET or ""

    @property
    def is_supabase_configured(self) -> bool:
        url = self.supabase_url.strip().lower()
        key = self.supabase_anon_key.strip().lower()
        return bool(
            url
            and not url.startswith("https://placeholder")
            and "your-project-id" not in url
            and "example.com" not in url
            and key
            and not key.startswith("placeholder")
            and not key.startswith("your-")
        )

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY and len(self.GEMINI_API_KEY.strip()) > 10)

settings = Settings()
