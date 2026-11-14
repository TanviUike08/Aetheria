import logging
import jwt
from typing import Optional, Dict, Any
from app.config import settings

logger = logging.getLogger("meeting_platform.security")

# Known multi-user test sessions for automated workspace isolation testing in local mode
TEST_USERS = {
    "user-1-token": {
        "sub": "11111111-0000-0000-0000-000000000001",
        "email": "user1@enterprise.local",
        "full_name": "Dev User 1",
        "role": "authenticated",
        "workspace_id": "00000000-0000-0000-0000-000000000010"
    },
    "user-2-token": {
        "sub": "22222222-0000-0000-0000-000000000002",
        "email": "user2@external.local",
        "full_name": "Dev User 2",
        "role": "authenticated",
        "workspace_id": "99999999-9999-9999-9999-999999999999" # Isolated / separate workspace
    }
}

def verify_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decodes and verifies an authentication token with strict security guards:
    1. If Supabase is configured:
       - Strictly rejects all demo tokens and local mock tokens.
       - Validates real Supabase JWTs dynamically using the token's declared algorithm (HS256, RS256, ES256).
    2. If Supabase is NOT configured (local development / testing mode):
       - Resolves test tokens (user-1-token, user-2-token).
       - Resolves explicit demo session tokens (demo-token).
       - Resolves in-memory session tokens (auth-token-<uuid>).
    3. Returns None for any invalid, expired, or untrusted token (triggering HTTP 401 Unauthorized).
    """
    if not token:
        return None

    if token.startswith("Bearer "):
        token = token.split(" ", 1)[1].strip()

    # --------------------------------------------------------------------------
    # Production / Live Supabase Mode
    # --------------------------------------------------------------------------
    if settings.is_supabase_configured:
        # Strictly reject mock, demo, and test tokens in configured Supabase mode
        if (
            token in TEST_USERS or
            token.startswith("demo-token") or
            token == "demo" or
            token.startswith("auth-token-")
        ):
            logger.warning("Rejected mock/demo token while running in configured Supabase mode.")
            return None

        try:
            unverified_header = jwt.get_unverified_header(token)
            alg = unverified_header.get("alg", "HS256")
        except Exception:
            return None

        supported_algs = ["HS256", "RS256", "ES256"]
        if alg not in supported_algs:
            logger.warning(f"Unsupported JWT algorithm requested: {alg}")
            return None

        secret = settings.supabase_jwt_secret or settings.SUPA_JWT_SECRET
        try:
            payload = jwt.decode(
                token,
                secret,
                algorithms=[alg],
                options={"verify_aud": False}
            )
            return payload
        except Exception as e:
            logger.warning(f"Live Supabase JWT verification failed ({alg}): {e}")
            return None

    # --------------------------------------------------------------------------
    # Local Development & Offline Mock Mode (is_supabase_configured == False)
    # --------------------------------------------------------------------------
    # Check test users for multi-tenant isolation testing
    if token in TEST_USERS:
        return TEST_USERS[token]

    # Explicit demo session token
    if settings.ENABLE_DEMO_FALLBACK and (token.startswith("demo-token") or token == "demo"):
        return {
            "sub": "00000000-0000-0000-0000-000000000001",
            "email": "alex.chen@intelligentmeeting.local",
            "full_name": "Alex Chen",
            "role": "authenticated",
            "workspace_id": "00000000-0000-0000-0000-000000000010"
        }

    # In-memory session token generated during local signup/login/refresh
    if token.startswith("auth-token-"):
        from app.db.database_service import db_service
        uid = db_service.get_session_user_id(token) or token.replace("auth-token-", "")
        profile = db_service.profiles.get(uid)
        if profile:
            return {
                "sub": uid,
                "email": profile.get("email", ""),
                "full_name": profile.get("full_name", "Team Member"),
                "role": "authenticated"
            }

    # Attempt standard JWT decode as fallback in local mode
    try:
        secret = settings.supabase_jwt_secret or settings.SUPA_JWT_SECRET
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"verify_aud": False}
        )
        return payload
    except Exception:
        return None
