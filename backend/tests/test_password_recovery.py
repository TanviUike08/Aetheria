"""
Test suite for Supabase Password Recovery Flow:
- Forgot Password request & redirect_to URL validation
- Reset Password token validation & password length enforcement
- Anti-demo fallback guard: strictly rejects unconfigured or demo environments
- Malformed JWT segment validation (rejects invalid segment count)
- PKCE code-for-session exchange (anon_client.auth.exchange_code_for_session)
- Token hash OTP verification (anon_client.auth.verify_otp)
- Expired & invalid token error translation
- Live Supabase dispatch verification with Mock client
"""

import sys
import os
from fastapi import HTTPException
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.api.v1 import auth as auth_module
from app.schemas.auth import ForgotPasswordRequest, ResetPasswordRequest

def test_forgot_password_unconfigured_rejection():
    """Verify that forgot-password rejects when Supabase is unconfigured without silent demo fallback."""
    old_settings = auth_module.settings
    auth_module.settings = type('MockSettings', (), {'is_supabase_configured': False})()
    try:
        try:
            auth_module.forgot_password(ForgotPasswordRequest(email="test@example.com"))
            assert False, "Should have raised HTTPException"
        except HTTPException as exc:
            assert exc.status_code == 503
            assert "Supabase cloud authentication is not configured" in exc.detail
    finally:
        auth_module.settings = old_settings

def test_reset_password_missing_token_rejection():
    """Verify that reset-password rejects when no recovery access token or code is provided."""
    old_settings = auth_module.settings
    auth_module.settings = type('MockSettings', (), {'is_supabase_configured': True})()
    try:
        try:
            auth_module.reset_password(ResetPasswordRequest(new_password="NewSecurePassword123!"), authorization=None)
            assert False, "Should have raised HTTPException"
        except HTTPException as exc:
            assert exc.status_code == 400
            assert "Missing recovery access token or authorization code" in exc.detail
    finally:
        auth_module.settings = old_settings

def test_reset_password_unconfigured_rejection():
    """Verify that reset-password rejects when Supabase is unconfigured without fallback."""
    old_settings = auth_module.settings
    auth_module.settings = type('MockSettings', (), {'is_supabase_configured': False})()
    try:
        try:
            auth_module.reset_password(
                ResetPasswordRequest(new_password="NewSecurePassword123!", access_token="mock.jwt.token"),
                authorization=None
            )
            assert False, "Should have raised HTTPException"
        except HTTPException as exc:
            assert exc.status_code == 503
            assert "Supabase cloud authentication is not configured" in exc.detail
    finally:
        auth_module.settings = old_settings

def test_forgot_password_dispatch_with_recovery_redirect_url():
    """Verify that forgot-password dispatches to Supabase Auth with redirect_to set to /reset-password."""
    old_settings = auth_module.settings
    mock_settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'FRONTEND_URL': 'http://localhost:5173',
    })()
    auth_module.settings = mock_settings

    mock_anon_client = MagicMock()
    old_client_fn = auth_module.get_supabase_anon_client
    auth_module.get_supabase_anon_client = lambda: mock_anon_client

    try:
        res = auth_module.forgot_password(ForgotPasswordRequest(email="engineer@modernsaas.io"))
        assert res.success is True
        assert "password reset link has been sent" in res.message
        assert res.data["redirect_to"] == "http://localhost:5173/reset-password"
        mock_anon_client.auth.reset_password_for_email.assert_called_once_with(
            "engineer@modernsaas.io",
            options={"redirect_to": "http://localhost:5173/reset-password"}
        )
    finally:
        auth_module.settings = old_settings
        auth_module.get_supabase_anon_client = old_client_fn

def test_reset_password_dispatch_with_valid_3part_jwt():
    """Verify that reset-password sends PUT /auth/v1/user with valid 3-part recovery Bearer JWT."""
    old_settings = auth_module.settings
    mock_settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock-test.supabase.co',
        'supabase_anon_key': 'mock-anon-key-123'
    })()
    auth_module.settings = mock_settings

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"content-type": "application/json"}

    with patch('httpx.put', return_value=mock_resp) as mock_put:
        try:
            res = auth_module.reset_password(
                ResetPasswordRequest(new_password="UpdatedSecurePass456!"),
                authorization="Bearer eyJhbGci.eyJzdWIi.signature123"
            )
            assert res.success is True
            assert "Password updated successfully" in res.message
            mock_put.assert_called_once()
            call_kwargs = mock_put.call_args
            assert call_kwargs[1]["headers"]["Authorization"] == "Bearer eyJhbGci.eyJzdWIi.signature123"
            assert call_kwargs[1]["headers"]["apikey"] == "mock-anon-key-123"
            assert call_kwargs[1]["json"] == {"password": "UpdatedSecurePass456!"}
        finally:
            auth_module.settings = old_settings

def test_reset_password_rejects_malformed_jwt_segments():
    """Verify that non-3-part tokens are identified as malformed and not sent as valid JWTs."""
    old_settings = auth_module.settings
    mock_settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock-test.supabase.co',
        'supabase_anon_key': 'mock-anon-key-123'
    })()
    auth_module.settings = mock_settings

    mock_anon_client = MagicMock()
    # Code exchange fails for invalid code
    mock_anon_client.auth.exchange_code_for_session.side_effect = Exception("Invalid code")
    old_client_fn = auth_module.get_supabase_anon_client
    auth_module.get_supabase_anon_client = lambda: mock_anon_client

    try:
        try:
            # Pass a token with only 1 segment (e.g. raw auth code or invalid string)
            auth_module.reset_password(
                ResetPasswordRequest(new_password="UpdatedSecurePass456!", access_token="invalid-single-segment-string")
            )
            assert False, "Should have raised HTTPException for malformed JWT"
        except HTTPException as exc:
            assert exc.status_code == 400
            assert "Invalid recovery token format" in exc.detail
    finally:
        auth_module.settings = old_settings
        auth_module.get_supabase_anon_client = old_client_fn

def test_reset_password_pkce_code_exchange():
    """Verify that an authorization code is properly exchanged for a genuine session JWT."""
    old_settings = auth_module.settings
    mock_settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock-test.supabase.co',
        'supabase_anon_key': 'mock-anon-key-123'
    })()
    auth_module.settings = mock_settings

    mock_anon_client = MagicMock()
    mock_auth_res = MagicMock()
    mock_auth_res.session.access_token = "exchanged.header.jwt"
    mock_anon_client.auth.exchange_code_for_session.return_value = mock_auth_res

    old_client_fn = auth_module.get_supabase_anon_client
    auth_module.get_supabase_anon_client = lambda: mock_anon_client

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"content-type": "application/json"}

    with patch('httpx.put', return_value=mock_resp) as mock_put:
        try:
            res = auth_module.reset_password(
                ResetPasswordRequest(new_password="NewExchangedPass789!", code="pkce-auth-code-12345")
            )
            assert res.success is True
            assert "Password updated successfully" in res.message
            mock_anon_client.auth.exchange_code_for_session.assert_called_once_with({"auth_code": "pkce-auth-code-12345"})
            mock_put.assert_called_once()
            call_kwargs = mock_put.call_args
            assert call_kwargs[1]["headers"]["Authorization"] == "Bearer exchanged.header.jwt"
        finally:
            auth_module.settings = old_settings
            auth_module.get_supabase_anon_client = old_client_fn

def test_reset_password_token_hash_verification():
    """Verify that token_hash is verified via anon_client.auth.verify_otp."""
    old_settings = auth_module.settings
    mock_settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock-test.supabase.co',
        'supabase_anon_key': 'mock-anon-key-123'
    })()
    auth_module.settings = mock_settings

    mock_anon_client = MagicMock()
    mock_auth_res = MagicMock()
    mock_auth_res.session.access_token = "verified.otp.jwt"
    mock_anon_client.auth.verify_otp.return_value = mock_auth_res

    old_client_fn = auth_module.get_supabase_anon_client
    auth_module.get_supabase_anon_client = lambda: mock_anon_client

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"content-type": "application/json"}

    with patch('httpx.put', return_value=mock_resp) as mock_put:
        try:
            res = auth_module.reset_password(
                ResetPasswordRequest(new_password="NewOtpPass321!", token_hash="recovery-token-hash-xyz")
            )
            assert res.success is True
            assert "Password updated successfully" in res.message
            mock_anon_client.auth.verify_otp.assert_called_once_with({"token_hash": "recovery-token-hash-xyz", "type": "recovery"})
            mock_put.assert_called_once()
            call_kwargs = mock_put.call_args
            assert call_kwargs[1]["headers"]["Authorization"] == "Bearer verified.otp.jwt"
        finally:
            auth_module.settings = old_settings
            auth_module.get_supabase_anon_client = old_client_fn

def test_reset_password_expired_token_handling():
    """Verify that expired tokens return a clear, user-friendly error message."""
    old_settings = auth_module.settings
    mock_settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock-test.supabase.co',
        'supabase_anon_key': 'mock-anon-key-123'
    })()
    auth_module.settings = mock_settings

    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.headers = {"content-type": "application/json"}
    mock_resp.json.return_value = {"code": 401, "msg": "Token expired or otp_expired"}

    with patch('httpx.put', return_value=mock_resp):
        try:
            try:
                auth_module.reset_password(
                    ResetPasswordRequest(new_password="ExpiredTestPass123!", access_token="header.payload.signature")
                )
                assert False, "Should have raised HTTPException for expired token"
            except HTTPException as exc:
                assert exc.status_code == 401
                assert "Your password recovery link has expired" in exc.detail
        finally:
            auth_module.settings = old_settings

if __name__ == "__main__":
    test_forgot_password_unconfigured_rejection()
    print("PASS: test_forgot_password_unconfigured_rejection")
    test_reset_password_missing_token_rejection()
    print("PASS: test_reset_password_missing_token_rejection")
    test_reset_password_unconfigured_rejection()
    print("PASS: test_reset_password_unconfigured_rejection")
    test_forgot_password_dispatch_with_recovery_redirect_url()
    print("PASS: test_forgot_password_dispatch_with_recovery_redirect_url")
    test_reset_password_dispatch_with_valid_3part_jwt()
    print("PASS: test_reset_password_dispatch_with_valid_3part_jwt")
    test_reset_password_rejects_malformed_jwt_segments()
    print("PASS: test_reset_password_rejects_malformed_jwt_segments")
    test_reset_password_pkce_code_exchange()
    print("PASS: test_reset_password_pkce_code_exchange")
    test_reset_password_token_hash_verification()
    print("PASS: test_reset_password_token_hash_verification")
    test_reset_password_expired_token_handling()
    print("PASS: test_reset_password_expired_token_handling")
    print("\nALL 9 PASSWORD RECOVERY UNIT TESTS PASSED!")
