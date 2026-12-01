import os
import json
import logging
import jwt
from jwt import PyJWKClient, PyJWKSet, PyJWK
from jwt.exceptions import PyJWKClientError, InvalidTokenError, ExpiredSignatureError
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

_jwk_client: Optional[PyJWKClient] = None

def get_jwk_client() -> Optional[PyJWKClient]:
    """
    Returns a cached PyJWKClient configured with the Supabase project's JWKS endpoint.
    Automatically refreshes client if jwks_url changes.
    """
    global _jwk_client
    jwks_url = settings.supabase_jwks_url
    if not jwks_url:
        return None

    if _jwk_client is not None and getattr(_jwk_client, "uri", None) == jwks_url:
        return _jwk_client

    headers = {}
    if settings.supabase_anon_key:
        headers["apikey"] = settings.supabase_anon_key

    _jwk_client = PyJWKClient(
        jwks_url,
        cache_jwk_set=True,
        lifespan=300,
        headers=headers,
        timeout=10
    )
    return _jwk_client

def reset_jwk_client() -> None:
    """Resets the cached JWKS client (used in test suites or config changes)."""
    global _jwk_client
    _jwk_client = None

def verify_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decodes and verifies an authentication token with strict security guards:
    1. If Supabase is configured:
       - Strictly rejects all demo tokens and local mock tokens.
       - Validates real Supabase JWTs dynamically using the token's declared algorithm:
         * Symmetric (HS256): Uses the configured supabase_jwt_secret.
         * Asymmetric (ES256, RS256): Obtains and parses the public key via Supabase JWKS (or static public key).
         * Rejects any token with an unsupported or mismatched algorithm.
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
            kid = unverified_header.get("kid")
        except Exception as e:
            logger.warning(f"Failed to parse unverified JWT header: {e}")
            return None

        supported_algs = ["HS256", "RS256", "ES256"]
        if alg not in supported_algs:
            logger.warning(f"Unsupported JWT algorithm requested: {alg}")
            return None

        try:
            if alg == "HS256":
                secret = settings.supabase_jwt_secret or settings.SUPA_JWT_SECRET
                if not secret or secret.startswith("placeholder"):
                    logger.warning("HS256 token verification attempted but no valid Supabase JWT secret is configured.")
                    return None
                payload = jwt.decode(
                    token,
                    secret,
                    algorithms=["HS256"],
                    options={"verify_aud": False}
                )
                return payload

            elif alg in ("ES256", "RS256"):
                signing_key = None

                # 1. Check if a static public key or JWK/JWKS is explicitly configured
                static_key = settings.supabase_public_key
                if static_key and static_key.strip():
                    key_str = static_key.strip()
                    if key_str.startswith("-----BEGIN"):
                        signing_key = key_str
                    elif key_str.startswith("{"):
                        jwk_data = json.loads(key_str)
                        if "keys" in jwk_data:
                            jwk_set = PyJWKSet.from_dict(jwk_data)
                            if kid and kid in jwk_set:
                                signing_key = jwk_set[kid].key
                            elif len(jwk_set.keys) == 1:
                                signing_key = jwk_set.keys[0].key
                        else:
                            signing_key = PyJWK.from_dict(jwk_data).key

                # 2. Dynamic JWKS resolution via Supabase JWKS endpoint
                if not signing_key:
                    jwk_client = get_jwk_client()
                    if not jwk_client:
                        logger.warning("No JWKS client or URL configured for asymmetric Supabase JWT verification.")
                        return None

                    if kid:
                        key_obj = jwk_client.get_signing_key(kid)
                    else:
                        signing_keys = jwk_client.get_signing_keys()
                        if len(signing_keys) == 1:
                            key_obj = signing_keys[0]
                        else:
                            key_obj = jwk_client.get_signing_key_from_jwt(token)

                    signing_key = key_obj.key

                payload = jwt.decode(
                    token,
                    signing_key,
                    algorithms=[alg],
                    options={"verify_aud": False}
                )
                return payload

        except ExpiredSignatureError:
            logger.warning(f"Live Supabase JWT has expired ({alg})")
            return None
        except InvalidTokenError as ite:
            logger.warning(f"Live Supabase JWT signature or claims invalid ({alg}): {ite}")
            return None
        except PyJWKClientError as jwke:
            logger.warning(f"Supabase JWKS signing key lookup failed ({alg}): {jwke}")
            return None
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
        unverified_header = jwt.get_unverified_header(token)
        alg = unverified_header.get("alg", "HS256")
        if alg == "HS256":
            secret = settings.supabase_jwt_secret or settings.SUPA_JWT_SECRET
            payload = jwt.decode(
                token,
                secret,
                algorithms=["HS256"],
                options={"verify_aud": False}
            )
            return payload
        elif alg in ("ES256", "RS256"):
            static_key = settings.supabase_public_key
            if static_key and static_key.strip():
                key_str = static_key.strip()
                if key_str.startswith("-----BEGIN"):
                    key = key_str
                else:
                    jwk_data = json.loads(key_str)
                    key = PyJWK.from_dict(jwk_data).key if "keys" not in jwk_data else PyJWKSet.from_dict(jwk_data).keys[0].key
                return jwt.decode(token, key, algorithms=[alg], options={"verify_aud": False})
    except Exception:
        return None

    return None
