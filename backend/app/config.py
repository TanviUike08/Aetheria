import os
from typing import List, Optional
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
    SUPA_JWKS_URL: Optional[str] = Field(default=None, validation_alias="SUPA_JWKS_URL")
    SUPA_PUBLIC_KEY: Optional[str] = Field(default=None, validation_alias="SUPA_PUBLIC_KEY")

    # AI & Gemini API Settings
    # Supports modern Gemini models: gemini-3.8-flash, gemini-3.6-flash, gemini-3.5-flash
    GEMINI_API_KEY: str = Field(default="", validation_alias="GEMINI_API_KEY")
    GEMINI_MODEL: str = Field(default="gemini-3.8-flash", validation_alias="GEMINI_MODEL")

    # Speech-to-Text (Whisper) Settings
    WHISPER_MODEL_SIZE: str = "base.en"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"

    # Vector Database & Embeddings
    CHROMADB_PERSIST_DIR: str = "./data/chromadb"
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"

    # Speaker Diarization Settings
    ENABLE_SPEAKER_DIARIZATION: bool = True
    ENABLE_EXPERIMENTAL_ACOUSTIC_DIARIZATION: bool = False
    MAX_DIARIZATION_SPEAKERS: int = 8
    HUGGINGFACE_TOKEN: str = ""

    # Graceful Fallback Mode for Development
    ENABLE_DEMO_FALLBACK: bool = True

    # Designated Evaluation Demo Credentials (configured strictly via environment variables, no code defaults)
    DEMO_USER_EMAIL: Optional[str] = Field(default=None, validation_alias="DEMO_USER_EMAIL")
    DEMO_USER_PASSWORD: Optional[str] = Field(default=None, validation_alias="DEMO_USER_PASSWORD")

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
    def supabase_jwks_url(self) -> str:
        custom_jwks = (
            os.environ.get("SUPABASE_JWKS_URL")
            or os.environ.get("SUPA_JWKS_URL")
            or self.SUPA_JWKS_URL
        )
        if custom_jwks and custom_jwks.strip():
            return custom_jwks.strip()
        base_url = self.supabase_url.rstrip("/")
        return f"{base_url}/auth/v1/.well-known/jwks.json" if base_url else ""

    @property
    def supabase_public_key(self) -> Optional[str]:
        return (
            os.environ.get("SUPABASE_PUBLIC_KEY")
            or os.environ.get("SUPA_PUBLIC_KEY")
            or self.SUPA_PUBLIC_KEY
        )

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

    @property
    def demo_user_email(self) -> str:
        return (os.environ.get("DEMO_USER_EMAIL") or self.DEMO_USER_EMAIL or "").strip()

    @property
    def demo_user_password(self) -> str:
        return (os.environ.get("DEMO_USER_PASSWORD") or self.DEMO_USER_PASSWORD or "").strip()

    @property
    def is_demo_configured(self) -> bool:
        return bool(self.demo_user_email and self.demo_user_password)

settings = Settings()
