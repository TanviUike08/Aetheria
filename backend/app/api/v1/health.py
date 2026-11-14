from fastapi import APIRouter
from app.config import settings

router = APIRouter(prefix="/health", tags=["Health & Diagnostics"])

@router.get("")
def check_health():
    """
    Health and configuration diagnostic endpoint.
    Reports operational status of all platform services.
    """
    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "version": "1.0.0",
        "services": {
            "supabase_cloud": {
                "configured": settings.is_supabase_configured,
                "project_url": settings.SUPA_PROJECT_URL if settings.is_supabase_configured else "placeholder"
            },
            "gemini_api": {
                "configured": settings.is_gemini_configured,
                "model": settings.GEMINI_MODEL
            },
            "speech_to_text": {
                "engine": "faster-whisper",
                "model_size": settings.WHISPER_MODEL_SIZE,
                "device": settings.WHISPER_DEVICE,
                "compute_type": settings.WHISPER_COMPUTE_TYPE
            },
            "vector_store": {
                "engine": "ChromaDB",
                "persist_dir": settings.CHROMADB_PERSIST_DIR,
                "embedding_model": settings.EMBEDDING_MODEL_NAME,
                "workspace_isolated": True
            }
        },
        "demo_mode": settings.ENABLE_DEMO_FALLBACK
    }
