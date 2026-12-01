import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from unittest.mock import MagicMock
from fastapi import HTTPException
from app.api.v1 import auth
from app.config import settings

def set_supabase_configured(monkeypatch, is_configured: bool):
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: is_configured))

def test_demo_login_missing_configuration(monkeypatch):
    """
    Security Requirement 2: If demo credentials are not configured in environment,
    the endpoint must return 503 Service Unavailable without attempting authentication.
    """
    set_supabase_configured(monkeypatch, True)
    monkeypatch.setattr(type(settings), "demo_user_email", property(lambda self: ""))
    monkeypatch.setattr(type(settings), "demo_user_password", property(lambda self: ""))

    with pytest.raises(HTTPException) as exc_info:
        auth.demo_login()

    assert exc_info.value.status_code == 503
    assert "not configured in backend environment" in exc_info.value.detail.lower()

def test_demo_login_offline_fallback(monkeypatch):
    """
    When Supabase is not configured (offline development mode),
    the endpoint must return the local mock demo session.
    """
    set_supabase_configured(monkeypatch, False)

    res = auth.demo_login()
    assert res.success is True
    assert res.demo_mode is True
    assert res.data.access_token == "demo-token"
    assert res.data.user.email == "alex.chen@intelligentmeeting.local"

def test_demo_login_successful_existing_user(monkeypatch):
    """
    When live Supabase is configured and the demo user exists with matching credentials,
    returns an AuthResponse containing genuine Supabase access tokens.
    """
    set_supabase_configured(monkeypatch, True)
    monkeypatch.setattr(type(settings), "demo_user_email", property(lambda self: "alex.chen@intelligentmeeting.local"))
    monkeypatch.setattr(type(settings), "demo_user_password", property(lambda self: "DemoPassword123!"))

    # Mock anon client
    mock_session = MagicMock()
    mock_session.access_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.valid-demo-token"
    mock_session.refresh_token = "valid-refresh-token"

    mock_user = MagicMock()
    mock_user.id = "11111111-2222-3333-4444-555555555555"
    mock_user.email = "alex.chen@intelligentmeeting.local"
    mock_user.user_metadata = {"full_name": "Alex Chen"}

    mock_auth_res = MagicMock()
    mock_auth_res.session = mock_session
    mock_auth_res.user = mock_user

    mock_anon = MagicMock()
    mock_anon.auth.sign_in_with_password.return_value = mock_auth_res

    monkeypatch.setattr(auth, "get_supabase_anon_client", lambda: mock_anon)

    # Mock db_service
    mock_profile = {
        "id": "11111111-2222-3333-4444-555555555555",
        "email": "alex.chen@intelligentmeeting.local",
        "full_name": "Alex Chen",
        "avatar_url": None
    }
    mock_workspaces = [
        {"id": "ws-demo-1", "name": "Alex Chen's Team", "slug": "demo-team", "role": "owner"}
    ]

    monkeypatch.setattr(auth.db_service, "get_or_create_profile", lambda *a, **k: mock_profile)
    monkeypatch.setattr(auth.db_service, "get_user_workspaces", lambda *a, **k: mock_workspaces)

    res = auth.demo_login()
    assert res.success is True
    assert res.data.access_token == "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.valid-demo-token"
    assert res.data.refresh_token == "valid-refresh-token"
    assert res.data.user.email == "alex.chen@intelligentmeeting.local"
    assert len(res.data.workspaces) == 1
    assert res.data.workspaces[0]["name"] == "Alex Chen's Team"

def test_demo_login_provisions_new_user_when_not_found(monkeypatch):
    """
    Security Requirement 3: If user does not exist in Supabase Auth,
    the admin API provisions the account securely and signs in.
    """
    set_supabase_configured(monkeypatch, True)
    monkeypatch.setattr(type(settings), "demo_user_email", property(lambda self: "alex.chen@intelligentmeeting.local"))
    monkeypatch.setattr(type(settings), "demo_user_password", property(lambda self: "DemoPassword123!"))

    mock_session = MagicMock()
    mock_session.access_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.newly-created-jwt"
    mock_session.refresh_token = "new-refresh-token"

    mock_user = MagicMock()
    mock_user.id = "99999999-8888-7777-6666-555555555555"
    mock_user.email = "alex.chen@intelligentmeeting.local"
    mock_user.user_metadata = {"full_name": "Alex Chen"}

    mock_auth_res = MagicMock()
    mock_auth_res.session = mock_session
    mock_auth_res.user = mock_user

    # First sign_in fails (user does not exist yet)
    # Second sign_in succeeds (after admin.create_user)
    mock_anon = MagicMock()
    mock_anon.auth.sign_in_with_password.side_effect = [
        Exception("Invalid login credentials"),
        mock_auth_res
    ]

    mock_admin = MagicMock()
    mock_admin.auth.admin.list_users.return_value = []
    mock_admin.auth.admin.create_user.return_value = MagicMock()

    monkeypatch.setattr(auth, "get_supabase_anon_client", lambda: mock_anon)
    monkeypatch.setattr(auth, "get_supabase_admin_client", lambda: mock_admin)

    mock_profile = {
        "id": "99999999-8888-7777-6666-555555555555",
        "email": "alex.chen@intelligentmeeting.local",
        "full_name": "Alex Chen",
        "avatar_url": None
    }
    mock_workspaces = [
        {"id": "ws-demo-2", "name": "Alex Chen's Team", "slug": "demo-team-2", "role": "owner"}
    ]

    monkeypatch.setattr(auth.db_service, "get_or_create_profile", lambda *a, **k: mock_profile)
    monkeypatch.setattr(auth.db_service, "get_user_workspaces", lambda *a, **k: mock_workspaces)

    res = auth.demo_login()

    # Verify admin.create_user was called once
    mock_admin.auth.admin.create_user.assert_called_once()
    create_args = mock_admin.auth.admin.create_user.call_args[0][0]
    assert create_args["email"] == "alex.chen@intelligentmeeting.local"
    assert create_args["email_confirm"] is True

    assert res.success is True
    assert res.data.access_token == "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.newly-created-jwt"

def test_demo_login_does_not_overwrite_existing_user_password(monkeypatch):
    """
    Security Requirement 1: If demo user exists in Supabase Auth but credentials fail,
    do NOT automatically reset or overwrite their password.
    Must raise HTTP 401 Unauthorized.
    """
    set_supabase_configured(monkeypatch, True)
    monkeypatch.setattr(type(settings), "demo_user_email", property(lambda self: "alex.chen@intelligentmeeting.local"))
    monkeypatch.setattr(type(settings), "demo_user_password", property(lambda self: "WrongPassword!"))

    mock_anon = MagicMock()
    mock_anon.auth.sign_in_with_password.side_effect = Exception("Invalid login credentials")

    # Mock admin listing showing that user already exists
    existing_user_obj = MagicMock()
    existing_user_obj.email = "alex.chen@intelligentmeeting.local"
    existing_user_obj.id = "user-already-exists-id"

    mock_admin = MagicMock()
    mock_admin.auth.admin.list_users.return_value = [existing_user_obj]

    monkeypatch.setattr(auth, "get_supabase_anon_client", lambda: mock_anon)
    monkeypatch.setattr(auth, "get_supabase_admin_client", lambda: mock_admin)

    with pytest.raises(HTTPException) as exc_info:
        auth.demo_login()

    assert exc_info.value.status_code == 401
    assert "Password was not modified" in exc_info.value.detail

    # Crucial assertion: admin.update_user_by_id must NEVER be called
    mock_admin.auth.admin.update_user_by_id.assert_not_called()
    mock_admin.auth.admin.create_user.assert_not_called()

def test_demo_login_provisioning_failure_handled(monkeypatch):
    """
    Security Requirement 8: If provisioning fails via admin client,
    endpoint must raise HTTP 500 without leaking credentials.
    """
    set_supabase_configured(monkeypatch, True)
    monkeypatch.setattr(type(settings), "demo_user_email", property(lambda self: "alex.chen@intelligentmeeting.local"))
    monkeypatch.setattr(type(settings), "demo_user_password", property(lambda self: "DemoPassword123!"))

    mock_anon = MagicMock()
    mock_anon.auth.sign_in_with_password.side_effect = Exception("User not found")

    mock_admin = MagicMock()
    mock_admin.auth.admin.list_users.return_value = []
    # create_user raises error
    mock_admin.auth.admin.create_user.side_effect = RuntimeError("Supabase Auth API timeout")

    monkeypatch.setattr(auth, "get_supabase_anon_client", lambda: mock_anon)
    monkeypatch.setattr(auth, "get_supabase_admin_client", lambda: mock_admin)

    with pytest.raises(HTTPException) as exc_info:
        auth.demo_login()

    assert exc_info.value.status_code == 500
    assert "Failed to provision demo account" in exc_info.value.detail
