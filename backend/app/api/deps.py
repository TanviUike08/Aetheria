import logging
from typing import Optional, Dict, Any, List, Union
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.security import verify_jwt_token
from app.db.database_service import db_service
from app.config import settings

logger = logging.getLogger("meeting_platform.deps")

# HTTPBearer security scheme enabling Swagger UI Authorize button and OpenAPI security scheme
security = HTTPBearer(auto_error=False)

def get_current_user(
    auth: Optional[Union[HTTPAuthorizationCredentials, str]] = Depends(security)
) -> Dict[str, Any]:
    """
    Extracts and validates user session from Bearer JWT token.
    Supports FastAPI HTTPBearer dependency injection as well as direct token strings in tests.
    Raises HTTP 401 Unauthorized if missing, invalid, or expired.
    Returns authenticated user context along with their raw Bearer token for user-scoped DB operations.
    """
    if not auth:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization Bearer header"
        )

    if isinstance(auth, HTTPAuthorizationCredentials):
        token_str = auth.credentials
        raw_bearer = f"Bearer {auth.credentials}"
    elif isinstance(auth, str):
        if auth.startswith("Bearer "):
            raw_bearer = auth
            token_str = auth.split(" ", 1)[1].strip()
        else:
            raw_bearer = f"Bearer {auth}"
            token_str = auth.strip()
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization Bearer header"
        )

    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization Bearer header"
        )

    payload = verify_jwt_token(raw_bearer)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or untrusted authentication token"
        )

    user_id = str(payload.get("sub") or payload.get("id") or "")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token: missing subject (user id)"
        )

    email = payload.get("email", "")
    full_name = payload.get("full_name") or payload.get("user_metadata", {}).get("full_name", email.split("@")[0] if email else "Team Member")

    # Ensure profile row exists in DB using user-scoped token
    profile = None
    try:
        profile = db_service.get_or_create_profile(user_id, email, full_name, jwt_token=raw_bearer)
    except Exception as e:
        logger.warning(f"Could not load or sync database profile for user {user_id}: {e}")
        profile = {
            "id": user_id,
            "email": email,
            "full_name": full_name,
            "avatar_url": f"https://api.dicebear.com/7.x/avataaars/svg?seed={full_name.replace(' ', '')}"
        }

    return {
        "id": user_id,
        "email": email,
        "full_name": profile.get("full_name", full_name),
        "avatar_url": profile.get("avatar_url"),
        "role": payload.get("role", "authenticated"),
        "token": raw_bearer
    }

def verify_workspace_membership(
    workspace_id: str,
    required_roles: Optional[List[str]] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> str:
    """
    Strict Tenant Isolation Guard:
    Verifies that the authenticated user is an authorized member of the requested workspace.
    Raises HTTP 403 Forbidden if unauthorized.
    """
    is_member = db_service.is_workspace_member(
        workspace_id=workspace_id,
        user_id=current_user["id"],
        required_roles=required_roles,
        jwt_token=current_user.get("token")
    )

    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: User {current_user['email']} is not authorized to access workspace {workspace_id}"
        )

    return workspace_id

# Backward compatibility alias
verify_workspace_access = verify_workspace_membership
