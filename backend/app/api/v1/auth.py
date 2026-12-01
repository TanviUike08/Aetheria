import uuid
import logging
from fastapi import APIRouter, HTTPException, status, Depends, Header
from typing import Dict, Any, Optional
from app.schemas.auth import (
    SignupRequest,
    LoginRequest,
    RefreshTokenRequest,
    AuthResponse,
    UserProfileResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest
)
from app.schemas.common import ApiResponse
from app.db.database_service import db_service
from app.db.supabase import get_supabase_anon_client, get_supabase_client, get_supabase_admin_client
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
    Authenticates the designated evaluation demo user through Supabase Auth
    and returns a genuine Supabase access JWT session.
    Reads credentials strictly from backend environment variables.
    Preserves existing passwords and provisions only if the user does not exist.
    """
    if settings.is_supabase_configured:
        demo_email = settings.demo_user_email
        demo_password = settings.demo_user_password

        # Security Requirement 2: Read credentials only from environment variables
        if not demo_email or not demo_password:
            logger.error("Demo login failed: DEMO_USER_EMAIL or DEMO_USER_PASSWORD not configured in environment.")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Demo account authentication is not configured in backend environment."
            )

        anon_client = get_supabase_anon_client()
        if not anon_client:
            raise HTTPException(status_code=500, detail="Supabase authentication client is not available.")

        # 1. Attempt standard password authentication with public anon client
        auth_res = None
        try:
            auth_res = anon_client.auth.sign_in_with_password({
                "email": demo_email,
                "password": demo_password
            })
        except Exception as signin_err:
            logger.info(f"Initial demo sign-in for {demo_email} unsuccessful: {signin_err}")

        # 2. If authentication failed, check whether user needs initial provisioning
        if not auth_res or not auth_res.user or not auth_res.session:
            admin_client = None
            try:
                admin_client = get_supabase_admin_client()
            except Exception as e:
                logger.warning(f"Supabase admin client unavailable for demo provisioning check: {e}")

            if admin_client:
                # Check if the demo user already exists in Supabase Auth
                existing_user = None
                try:
                    users_list = admin_client.auth.admin.list_users()
                    users = getattr(users_list, "users", users_list) if users_list else []
                    existing_user = next((
                        u for u in users
                        if getattr(u, "email", None) == demo_email or
                        (isinstance(u, dict) and u.get("email") == demo_email)
                    ), None)
                except Exception as list_err:
                    logger.warning(f"Could not list users via admin API: {list_err}")

                # Security Requirement 3: Provision only when necessary; never reset or overwrite existing password
                if not existing_user:
                    try:
                        logger.info(f"Provisioning initial demo account in Supabase Auth for {demo_email}")
                        admin_client.auth.admin.create_user({
                            "email": demo_email,
                            "password": demo_password,
                            "email_confirm": True,
                            "user_metadata": {"full_name": "Alex Chen"}
                        })
                        # Authenticate newly provisioned user to obtain real session tokens
                        auth_res = anon_client.auth.sign_in_with_password({
                            "email": demo_email,
                            "password": demo_password
                        })
                    except Exception as prov_err:
                        logger.error(f"Failed to provision demo account in Supabase Auth: {prov_err}")
                        raise HTTPException(
                            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail="Failed to provision demo account in Supabase."
                        )
                else:
                    # Security Requirement 1: User exists but sign_in failed. Do NOT overwrite or reset password.
                    logger.warning(f"Demo user {demo_email} exists in Supabase Auth but credentials failed authentication.")
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Demo account credentials failed authentication. Password was not modified."
                    )
            else:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Demo authentication failed: invalid credentials or unconfirmed account."
                )

        if not auth_res or not auth_res.user or not auth_res.session:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Demo login failed: Unable to establish an active session."
            )

        user_id = str(auth_res.user.id)
        session = auth_res.session
        session_token = session.access_token
        refresh_tok = session.refresh_token

        # 3. Ensure user profile and workspace exist via user-scoped client
        full_name = "Alex Chen"
        if hasattr(auth_res.user, "user_metadata") and isinstance(auth_res.user.user_metadata, dict):
            full_name = auth_res.user.user_metadata.get("full_name") or full_name

        try:
            profile = db_service.get_or_create_profile(user_id, demo_email, full_name, jwt_token=session_token)
        except Exception as pe:
            logger.warning(f"Could not sync profile for demo user {user_id}: {pe}")
            profile = {"id": user_id, "email": demo_email, "full_name": full_name, "avatar_url": None}

        try:
            workspaces = db_service.get_user_workspaces(user_id, jwt_token=session_token)
            if not workspaces:
                ws_slug = f"demo-team-{str(uuid.uuid4())[:6]}"
                new_ws = db_service.create_workspace("Alex Chen's Team", ws_slug, user_id, jwt_token=session_token)
                workspaces = [new_ws]
        except Exception as we:
            logger.warning(f"Could not load or create workspace for demo user {user_id}: {we}")
            workspaces = []

        return ApiResponse(
            success=True,
            message="Demo session loaded successfully",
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
            ),
            demo_mode=True
        )

    # --------------------------------------------------------------------------
    # Local Development & Offline Mock Mode (is_supabase_configured == False)
    # --------------------------------------------------------------------------
    user_id = "00000000-0000-0000-0000-000000000001"
    profile = db_service.profiles.get(user_id, {
        "id": user_id,
        "email": "alex.chen@intelligentmeeting.local",
        "full_name": "Alex Chen",
        "avatar_url": None
    })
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

@router.post("/forgot-password", response_model=ApiResponse[Dict[str, str]])
def forgot_password(req: ForgotPasswordRequest):
    """
    Sends a password recovery email via Supabase Auth with redirect to /reset-password.
    Strictly enforces no demo fallback (Requirement 9).
    """
    if not settings.is_supabase_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password recovery is unavailable: Supabase cloud authentication is not configured in the environment."
        )

    anon_client = get_supabase_anon_client()
    if not anon_client:
        raise HTTPException(status_code=500, detail="Supabase authentication client is not available.")

    redirect_url = f"{settings.FRONTEND_URL}/reset-password"
    try:
        anon_client.auth.reset_password_for_email(req.email, options={"redirect_to": redirect_url})
    except Exception as e:
        logger.error(f"Supabase password reset request error for {req.email}: {e}")

    return ApiResponse(
        success=True,
        message="If an account with this email exists, a password reset link has been sent.",
        data={"email": req.email, "redirect_to": redirect_url}
    )

@router.post("/reset-password", response_model=ApiResponse[Dict[str, str]])
def reset_password(
    req: ResetPasswordRequest,
    authorization: Optional[str] = Header(None)
):
    """
    Updates user password securely via Supabase Auth.
    Supports:
    1. Direct recovery access JWT (from URL hash fragment #access_token=... or Authorization Bearer header).
    2. Authorization code exchange (from PKCE query parameter ?code=...).
    3. OTP / Token Hash verification (from query parameter ?token_hash=...).
    Strictly avoids treating authorization codes or refresh tokens as access JWTs.
    Strictly avoids demo authentication or in-memory fallback.
    """
    if not settings.is_supabase_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset is unavailable: Supabase cloud authentication is not configured in the environment."
        )

    jwt_token: Optional[str] = None

    # 1. Authorization Code Flow (PKCE / Query param: ?code=...)
    if req.code and req.code.strip():
        anon_client = get_supabase_anon_client()
        if not anon_client:
            raise HTTPException(status_code=500, detail="Supabase authentication client is not available.")
        try:
            auth_res = anon_client.auth.exchange_code_for_session({"auth_code": req.code.strip()})
            if not auth_res or not auth_res.session or not auth_res.session.access_token:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Failed to exchange authorization code: No active session returned."
                )
            jwt_token = auth_res.session.access_token
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(f"Failed to exchange recovery code for session: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid or expired authorization code: {str(e)}"
            )

    # 2. Token Hash Flow (OTP / Query param: ?token_hash=...)
    elif req.token_hash and req.token_hash.strip():
        anon_client = get_supabase_anon_client()
        if not anon_client:
            raise HTTPException(status_code=500, detail="Supabase authentication client is not available.")
        try:
            auth_res = anon_client.auth.verify_otp({"token_hash": req.token_hash.strip(), "type": "recovery"})
            if not auth_res or not auth_res.session or not auth_res.session.access_token:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Failed to verify recovery token: No active session returned."
                )
            jwt_token = auth_res.session.access_token
        except HTTPException:
            raise
        except Exception as e:
            logger.warning(f"Failed to verify recovery token hash: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid or expired recovery token: {str(e)}"
            )

    # 3. Direct Access Token / Authorization Bearer Header Flow
    else:
        raw_token = req.access_token
        if not raw_token and authorization:
            raw_token = authorization.split(" ", 1)[1].strip() if authorization.startswith("Bearer ") else authorization.strip()

        if not raw_token or not raw_token.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing recovery access token or authorization code. Please use the link sent to your email."
            )

        cleaned = raw_token.strip()
        segments = cleaned.split(".")

        # If token does not contain 3 dot-separated parts, it is NOT a valid JWT
        if len(segments) != 3:
            # Fallback: Check if client passed an authorization code as access_token
            anon_client = get_supabase_anon_client()
            if anon_client:
                try:
                    auth_res = anon_client.auth.exchange_code_for_session({"auth_code": cleaned})
                    if auth_res and auth_res.session and auth_res.session.access_token:
                        jwt_token = auth_res.session.access_token
                except Exception:
                    pass

            if not jwt_token:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid recovery token format: token is malformed (expected 3 JWT segments). If you received an authorization code, pass it as 'code'."
                )
        else:
            jwt_token = cleaned

    # Update user password using validated 3-segment recovery JWT via Supabase GoTrue Auth API
    try:
        import httpx
        resp = httpx.put(
            f"{settings.supabase_url}/auth/v1/user",
            headers={
                "apikey": settings.supabase_anon_key,
                "Authorization": f"Bearer {jwt_token}",
                "Content-Type": "application/json"
            },
            json={"password": req.new_password},
            timeout=10.0
        )
        if resp.status_code >= 400:
            err_data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
            err_msg = err_data.get("msg") or err_data.get("message") or err_data.get("error_description") or resp.text
            logger.error(f"Supabase password update failed ({resp.status_code}): {err_msg}")

            err_lower = str(err_msg).lower()
            if "expired" in err_lower or "otp_expired" in err_lower:
                user_detail = "Your password recovery link has expired. Please request a new link."
            elif "invalid jwt" in err_lower or "malformed" in err_lower:
                user_detail = "The password recovery token is invalid or malformed. Please request a new link."
            else:
                user_detail = f"Failed to update password: {err_msg}"

            raise HTTPException(status_code=resp.status_code, detail=user_detail)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error communicating with Supabase Auth: {e}")
        raise HTTPException(status_code=500, detail=f"Error resetting password: {str(e)}")

    return ApiResponse(
        success=True,
        message="Password updated successfully. Please sign in with your new password.",
        data={"status": "password_updated"}
    )
