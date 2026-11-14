import uuid
import logging
from fastapi import APIRouter, HTTPException, status, Depends, Header
from typing import Dict, Any, Optional
from app.schemas.auth import (
    SignupRequest,
    LoginRequest,
    RefreshTokenRequest,
    AuthResponse,
    UserProfileResponse
)
from app.schemas.common import ApiResponse
from app.db.database_service import db_service
from app.db.supabase import get_supabase_anon_client, get_supabase_client
from app.api.deps import get_current_user
from app.config import settings

logger = logging.getLogger("meeting_platform.auth")

router = APIRouter(prefix="/auth", tags=["Authentication & User Profiles"])

@router.post("/signup", response_model=ApiResponse[AuthResponse])
def signup(req: SignupRequest):
    """
    Registers a new user, creates their profile, and establishes an initial workspace.
    Uses public anon Supabase client in cloud mode.
    Handles unconfirmed email scenarios safely without generating synthetic JWTs.
    """
    if settings.is_supabase_configured:
        anon_client = get_supabase_anon_client()
        if not anon_client:
            raise HTTPException(status_code=500, detail="Supabase authentication client is not available.")

        try:
            auth_res = anon_client.auth.sign_up({
                "email": req.email,
                "password": req.password,
                "options": {
                    "data": {"full_name": req.full_name}
                }
            })
        except Exception as e:
            logger.error(f"Live Supabase signup error: {e}")
            raise HTTPException(status_code=400, detail=f"Registration failed: {str(e)}")

        if not auth_res or not auth_res.user:
            raise HTTPException(status_code=400, detail="Registration failed: Authentication provider returned no user.")

        user_id = str(auth_res.user.id)
        session = auth_res.session

        # If email confirmation is required, GoTrue returns user without an active session
        if not session:
            return ApiResponse(
                success=True,
                message="Registration successful. Please verify your email before logging in.",
                data=AuthResponse(
                    access_token=None,
                    refresh_token=None,
                    user=UserProfileResponse(
                        id=user_id,
                        email=req.email,
                        full_name=req.full_name
                    ),
                    workspaces=[],
                    requires_email_confirmation=True
                )
            )

        session_token = session.access_token
        refresh_tok = session.refresh_token

        # User-scoped DB calls with RLS
        try:
            profile = db_service.get_or_create_profile(user_id, req.email, req.full_name, jwt_token=session_token)
            ws_slug = req.workspace_name.lower().replace(" ", "-") + f"-{str(uuid.uuid4())[:6]}"
            new_ws = db_service.create_workspace(req.workspace_name, ws_slug, user_id, jwt_token=session_token)
            workspaces = [new_ws]
        except Exception as e:
            logger.warning(f"Workspace creation post-signup failed (user profile may be created by trigger): {e}")
            profile = {"id": user_id, "email": req.email, "full_name": req.full_name, "avatar_url": None}
            workspaces = []

        return ApiResponse(
            success=True,
            message="User registration successful",
            data=AuthResponse(
                access_token=session_token,
                refresh_token=refresh_tok,
                user=UserProfileResponse(
                    id=profile["id"],
                    email=profile["email"],
                    full_name=profile["full_name"],
                    avatar_url=profile.get("avatar_url")
                ),
                workspaces=workspaces,
                requires_email_confirmation=False
            )
        )

    # --------------------------------------------------------------------------
    # Local Development & Offline Mock Mode
    # --------------------------------------------------------------------------
    user_id = str(uuid.uuid4())
    profile = db_service.get_or_create_profile(user_id, req.email, req.full_name)
    ws_slug = req.workspace_name.lower().replace(" ", "-") + f"-{str(uuid.uuid4())[:6]}"
    new_ws = db_service.create_workspace(req.workspace_name, ws_slug, user_id)
    token = f"auth-token-{user_id}"
    refresh_token = f"refresh-token-{user_id}"
    db_service.register_session(token, refresh_token, user_id)

    return ApiResponse(
        success=True,
        message="User registered successfully in local database",
        data=AuthResponse(
            access_token=token,
            refresh_token=refresh_token,
            user=UserProfileResponse(
                id=profile["id"],
                email=profile["email"],
                full_name=profile["full_name"],
                avatar_url=profile.get("avatar_url")
            ),
            workspaces=[new_ws],
            requires_email_confirmation=False
        ),
        demo_mode=True
    )

@router.post("/login", response_model=ApiResponse[AuthResponse])
def login(req: LoginRequest):
    """
    Authenticates user and returns session credentials with workspace memberships.
    In cloud mode, strictly uses public anon client and raises HTTP 401 on bad credentials.
    Zero silent fallback to demo user.
    """
    if settings.is_supabase_configured:
        anon_client = get_supabase_anon_client()
        if not anon_client:
            raise HTTPException(status_code=500, detail="Supabase authentication client is not available.")

        try:
            auth_res = anon_client.auth.sign_in_with_password({
                "email": req.email,
                "password": req.password
            })
        except Exception as e:
            logger.warning(f"Supabase login rejection for {req.email}: {e}")
            raise HTTPException(status_code=401, detail="Authentication failed: Invalid credentials or unconfirmed email.")

        if not auth_res or not auth_res.user or not auth_res.session:
            raise HTTPException(status_code=401, detail="Authentication failed: No active session returned by provider.")

        user_id = str(auth_res.user.id)
        token = auth_res.session.access_token
        refresh_tok = auth_res.session.refresh_token

        profile = db_service.get_or_create_profile(
            user_id,
            req.email,
            auth_res.user.user_metadata.get("full_name", req.email.split("@")[0]),
            jwt_token=token
        )
        workspaces = db_service.get_user_workspaces(user_id, jwt_token=token)

        return ApiResponse(
            success=True,
            message="Login successful",
            data=AuthResponse(
                access_token=token,
                refresh_token=refresh_tok,
                user=UserProfileResponse(
                    id=profile["id"],
                    email=profile["email"],
                    full_name=profile["full_name"],
                    avatar_url=profile.get("avatar_url")
                ),
                workspaces=workspaces,
                requires_email_confirmation=False
            )
        )

    # --------------------------------------------------------------------------
    # Local Development & Offline Mock Mode
    # --------------------------------------------------------------------------
    existing_user = next((p for p in db_service.profiles.values() if p.get("email") == req.email), None)
    if not existing_user:
        raise HTTPException(status_code=401, detail="Authentication failed: Invalid email or password.")

    user_id = existing_user["id"]
    profile = existing_user

    if user_id == "11111111-0000-0000-0000-000000000001":
        token = "user-1-token"
        refresh_token = "refresh-token-user-1"
    elif user_id == "22222222-0000-0000-0000-000000000002":
        token = "user-2-token"
        refresh_token = "refresh-token-user-2"
    else:
        token = f"auth-token-{user_id}"
        refresh_token = f"refresh-token-{user_id}"

    db_service.register_session(token, refresh_token, user_id)
    workspaces = db_service.get_user_workspaces(user_id)

    return ApiResponse(
        success=True,
        message="Login successful",
        data=AuthResponse(
            access_token=token,
            refresh_token=refresh_token,
            user=UserProfileResponse(
                id=profile["id"],
                email=profile["email"],
                full_name=profile["full_name"],
                avatar_url=profile.get("avatar_url")
            ),
            workspaces=workspaces,
            requires_email_confirmation=False
        ),
        demo_mode=True
    )

@router.post("/refresh", response_model=ApiResponse[AuthResponse])
def refresh_session(req: RefreshTokenRequest):
    """
    Refreshes an expired session using a refresh token with strict token rotation.
    """
    # Demo tokens are never eligible for session refresh
    if req.refresh_token in ("demo-token", "demo"):
        raise HTTPException(status_code=400, detail="Demo session tokens cannot be refreshed.")

    if settings.is_supabase_configured:
        anon_client = get_supabase_anon_client()
        if not anon_client:
            raise HTTPException(status_code=500, detail="Supabase authentication client is not available.")

        try:
            auth_res = anon_client.auth.refresh_session(req.refresh_token)
        except Exception as e:
            logger.warning(f"Supabase refresh token rejected: {e}")
            raise HTTPException(status_code=401, detail=f"Invalid or expired refresh token: {str(e)}")

        if not auth_res or not auth_res.user or not auth_res.session:
            raise HTTPException(status_code=401, detail="Refresh failed: No active session returned.")

        user_id = str(auth_res.user.id)
        token = auth_res.session.access_token
        refresh_tok = auth_res.session.refresh_token

        profile = db_service.get_or_create_profile(
            user_id,
            auth_res.user.email,
            auth_res.user.user_metadata.get("full_name", auth_res.user.email.split("@")[0]),
            jwt_token=token
        )
        workspaces = db_service.get_user_workspaces(user_id, jwt_token=token)

        return ApiResponse(
            success=True,
            message="Session refreshed successfully",
            data=AuthResponse(
                access_token=token,
                refresh_token=refresh_tok,
                user=UserProfileResponse(
                    id=profile["id"],
                    email=profile["email"],
                    full_name=profile["full_name"],
                    avatar_url=profile.get("avatar_url")
                ),
                workspaces=workspaces,
                requires_email_confirmation=False
            )
        )

    # --------------------------------------------------------------------------
    # Local In-Memory Token Refresh & Rotation
    # --------------------------------------------------------------------------
    rotated = db_service.rotate_refresh_token(req.refresh_token)
    if rotated:
        user_id, new_access, new_refresh = rotated
        profile = db_service.profiles.get(user_id)
        if profile:
            workspaces = db_service.get_user_workspaces(user_id)
            return ApiResponse(
                success=True,
                message="Session refreshed successfully",
                data=AuthResponse(
                    access_token=new_access,
                    refresh_token=new_refresh,
                    user=UserProfileResponse(
                        id=profile["id"],
                        email=profile["email"],
                        full_name=profile["full_name"],
                        avatar_url=profile.get("avatar_url")
                    ),
                    workspaces=workspaces,
                    requires_email_confirmation=False
                ),
                demo_mode=True
            )

    raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

@router.post("/demo-login", response_model=ApiResponse[AuthResponse])
def demo_login():
    """
    Explicit demo login for evaluation. Only available when cloud Supabase is not configured.
    """
    if settings.is_supabase_configured:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo login is disabled when connected to live Supabase cloud database."
        )

    user_id = "00000000-0000-0000-0000-000000000001"
    profile = db_service.profiles[user_id]
    workspaces = db_service.get_user_workspaces(user_id)

    return ApiResponse(
        success=True,
        message="Demo session loaded successfully",
        data=AuthResponse(
            access_token="demo-token",
            refresh_token=None,
            user=UserProfileResponse(
                id=profile["id"],
                email=profile["email"],
                full_name=profile["full_name"],
                avatar_url=profile.get("avatar_url")
            ),
            workspaces=workspaces,
            requires_email_confirmation=False
        ),
        demo_mode=True
    )

@router.post("/logout", response_model=ApiResponse[Dict[str, str]])
def logout(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Terminates active session and invalidates tokens.
    """
    token = current_user.get("token")
    if settings.is_supabase_configured and token:
        user_client = get_supabase_client(token)
        if user_client:
            try:
                user_client.auth.sign_out()
            except Exception as e:
                logger.warning(f"Supabase user sign_out error: {e}")
    else:
        if token:
            db_service.revoke_session(token)

    return ApiResponse(
        success=True,
        message="Session logged out successfully",
        data={"status": "logged_out"}
    )

@router.get("/me", response_model=ApiResponse[Dict[str, Any]])
def get_current_user_profile(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Retrieves currently authenticated user and active workspaces using user-scoped token.
    """
    workspaces = db_service.get_user_workspaces(current_user["id"], jwt_token=current_user.get("token"))
    return ApiResponse(
        success=True,
        message="Fetched current profile",
        data={
            "user": current_user,
            "workspaces": workspaces
        }
    )
