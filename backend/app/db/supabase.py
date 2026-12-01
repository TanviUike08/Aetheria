import logging
from typing import Optional
from supabase import create_client, Client
from app.config import settings

logger = logging.getLogger("meeting_platform.db")

_supabase_admin_client: Optional[Client] = None
_supabase_anon_client: Optional[Client] = None

def get_supabase_anon_client() -> Optional[Client]:
    """
    Returns a public anon-key Supabase client for unauthenticated operations
    such as user signup, password login, and token refresh.
    Never carries service-role permissions.
    """
    if not settings.is_supabase_configured:
        return None

    global _supabase_anon_client
    if _supabase_anon_client is not None:
        return _supabase_anon_client

    try:
        _supabase_anon_client = create_client(settings.supabase_url, settings.supabase_anon_key)
        logger.info("Initialized Supabase public anon client for auth operations.")
        return _supabase_anon_client
    except Exception as e:
        logger.error(f"Failed to initialize Supabase anon client: {e}")
        return None

def get_supabase_client(jwt_token: Optional[str] = None) -> Optional[Client]:
    """
    Returns a user-scoped Supabase client that strictly enforces Row Level Security (RLS).
    Requires a valid user Bearer JWT token to authenticate PostgREST requests as auth.uid().
    Under NO circumstances does this function return an admin or service-role client.
    """
    if not settings.is_supabase_configured:
        return None

    if not jwt_token or not jwt_token.strip():
        logger.warning("get_supabase_client called without a user jwt_token. User-scoped client cannot be initialized.")
        return None

    try:
        token = jwt_token.split(" ", 1)[1].strip() if jwt_token.startswith("Bearer ") else jwt_token.strip()
        user_client = create_client(settings.supabase_url, settings.supabase_anon_key)
        user_client.postgrest.auth(token)
        try:
            user_client.storage._headers["authorization"] = f"Bearer {token}"
        except Exception:
            pass
        return user_client
    except Exception as e:
        logger.error(f"Failed to initialize user-scoped Supabase client: {e}")
        return None

def get_supabase_admin_client() -> Client:
    """
    Returns an administrative service-role Supabase client.
    RESERVED EXCLUSIVELY for explicitly authorized backend background/system operations
    (e.g., asynchronous Whisper transcription jobs where no HTTP user session exists).
    Raises ValueError if SUPABASE_SERVICE_ROLE_KEY is missing or unconfigured.
    """
    if not settings.is_supabase_configured:
        raise ValueError("Supabase is not configured in the environment.")

    key = settings.supabase_service_role_key
    if not key or key.strip().lower().startswith("placeholder") or key.strip().lower().startswith("your-"):
        raise ValueError("SUPABASE_SERVICE_ROLE_KEY is required for background/system operations but is not configured.")

    global _supabase_admin_client
    if _supabase_admin_client is not None:
        return _supabase_admin_client

    try:
        _supabase_admin_client = create_client(settings.supabase_url, key)
        logger.info("Initialized authorized Supabase admin/service-role client for background operations.")
        return _supabase_admin_client
    except Exception as e:
        logger.error(f"Failed to initialize Supabase admin client: {e}")
        raise RuntimeError(f"Could not initialize Supabase admin client: {e}")
