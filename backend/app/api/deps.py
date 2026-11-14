from typing import Optional, Dict, Any, List
from fastapi import Header, HTTPException, status, Depends
from app.core.security import verify_jwt_token
from app.db.database_service import db_service
from app.config import settings

def get_current_user(
    authorization: Optional[str] = Header(None)
) -> Dict[str, Any]:
    """
    Extracts and validates user session from Bearer JWT token.
    Raises HTTP 401 Unauthorized if missing or invalid.
    Returns authenticated user context along with their raw Bearer token for user-scoped DB operations.
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization Bearer header"
        )

    payload = verify_jwt_token(authorization)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or untrusted authentication token"
        )

    user_id = str(payload.get("sub") or payload.get("id"))
    email = payload.get("email", "")
    full_name = payload.get("full_name") or payload.get("user_metadata", {}).get("full_name", "Team Member")

    # Ensure profile row exists in DB using user-scoped token
    profile = db_service.get_or_create_profile(user_id, email, full_name, jwt_token=authorization)

    return {
        "id": user_id,
        "email": email,
        "full_name": profile.get("full_name", full_name),
        "avatar_url": profile.get("avatar_url"),
        "role": payload.get("role", "authenticated"),
        "token": authorization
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
