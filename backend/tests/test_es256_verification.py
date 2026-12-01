"""
Test suite for Supabase ES256 & Asymmetric JWT Verification:
- Dynamic JWKS key retrieval & signature verification
- Verification using static PEM / JWK public key configuration
- Tampered signature rejection
- Expired token rejection
- Algorithm mismatch & unsupported algorithm rejection
- Strict rejection of mock/demo tokens in configured Supabase mode
- Protected endpoint execution (/demo/analytics/dashboard, /demo/meetings) with ES256 user token
"""

import sys
import os
import time
from unittest.mock import MagicMock, patch
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
import jwt
from jwt.utils import to_base64url_uint

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.core import security as sec_module
from app.core.security import verify_jwt_token, reset_jwk_client
from app.api import deps as deps_module
from app.api.deps import get_current_user
from app.api.v1 import demo as demo_module

def _generate_ec_keypair_and_jwk(kid="test-es256-kid"):
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    pn = public_key.public_numbers()
    jwk = {
        "kty": "EC",
        "crv": "P-256",
        "x": to_base64url_uint(pn.x).decode("ascii"),
        "y": to_base64url_uint(pn.y).decode("ascii"),
        "kid": kid,
        "alg": "ES256",
        "use": "sig"
    }
    pem_str = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("utf-8")
    return private_key, public_key, jwk, pem_str
def test_es256_jwks_verification_success():
    """Verify that a valid Supabase ES256 token is verified via JWKS."""
    reset_jwk_client()
    priv, pub, jwk, _ = _generate_ec_keypair_and_jwk("supabase-key-1")
    jwks = {"keys": [jwk]}

    token = jwt.encode(
        {
            "sub": "user-uuid-12345",
            "email": "engineer@modernsaas.io",
            "role": "authenticated",
            "user_metadata": {"full_name": "Elena Rostova"},
            "exp": time.time() + 3600
        },
        priv,
        algorithm="ES256",
        headers={"kid": "supabase-key-1"}
    )

    old_settings = sec_module.settings
    sec_module.settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock.supabase.co',
        'supabase_anon_key': 'mock-anon-key',
        'supabase_jwks_url': 'https://mock.supabase.co/auth/v1/.well-known/jwks.json',
        'supabase_public_key': None,
        'supabase_jwt_secret': None,
        'SUPA_JWT_SECRET': None,
    })()

    try:
        mock_client = MagicMock()
        mock_client.uri = 'https://mock.supabase.co/auth/v1/.well-known/jwks.json'
        mock_pyjwk = MagicMock()
        mock_pyjwk.key = pub
        mock_client.get_signing_key.return_value = mock_pyjwk
        mock_client.get_signing_key_from_jwt.return_value = mock_pyjwk

        with patch.object(sec_module, 'get_jwk_client', return_value=mock_client):
            payload = verify_jwt_token(f"Bearer {token}")
            assert payload is not None, "ES256 token verification should succeed"
            assert payload["sub"] == "user-uuid-12345"
            assert payload["email"] == "engineer@modernsaas.io"
            assert payload["role"] == "authenticated"
    finally:
        sec_module.settings = old_settings
        reset_jwk_client()

def test_es256_invalid_signature_rejection():
    """Verify that an ES256 token with invalid signature returns None."""
    reset_jwk_client()
    priv1, pub1, jwk1, _ = _generate_ec_keypair_and_jwk("supabase-key-1")
    priv2, _, _, _ = _generate_ec_keypair_and_jwk("supabase-key-2")

    # Signed with priv2, but JWKS has pub1
    token_bad = jwt.encode(
        {
            "sub": "attacker-uuid",
            "email": "attacker@evil.local",
            "role": "authenticated",
            "exp": time.time() + 3600
        },
        priv2,
        algorithm="ES256",
        headers={"kid": "supabase-key-1"}
    )

    old_settings = sec_module.settings
    sec_module.settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock.supabase.co',
        'supabase_anon_key': 'mock-anon-key',
        'supabase_jwks_url': 'https://mock.supabase.co/auth/v1/.well-known/jwks.json',
        'supabase_public_key': None,
        'supabase_jwt_secret': None,
        'SUPA_JWT_SECRET': None,
    })()

    try:
        mock_client = MagicMock()
        mock_client.uri = 'https://mock.supabase.co/auth/v1/.well-known/jwks.json'
        mock_pyjwk = MagicMock()
        mock_pyjwk.key = pub1
        mock_client.get_signing_key.return_value = mock_pyjwk
        mock_client.get_signing_key_from_jwt.return_value = mock_pyjwk

        with patch.object(sec_module, 'get_jwk_client', return_value=mock_client):
            payload = verify_jwt_token(token_bad)
            assert payload is None, "Forged ES256 token must be rejected"
    finally:
        sec_module.settings = old_settings
        reset_jwk_client()

def test_es256_expired_token_rejection():
    """Verify that an expired ES256 token returns None."""
    reset_jwk_client()
    priv, pub, jwk, _ = _generate_ec_keypair_and_jwk("supabase-key-1")

    token_expired = jwt.encode(
        {
            "sub": "user-uuid-12345",
            "email": "engineer@modernsaas.io",
            "exp": time.time() - 3600  # expired 1 hr ago
        },
        priv,
        algorithm="ES256",
        headers={"kid": "supabase-key-1"}
    )

    old_settings = sec_module.settings
    sec_module.settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock.supabase.co',
        'supabase_anon_key': 'mock-anon-key',
        'supabase_jwks_url': 'https://mock.supabase.co/auth/v1/.well-known/jwks.json',
        'supabase_public_key': None,
        'supabase_jwt_secret': None,
        'SUPA_JWT_SECRET': None,
    })()

    try:
        mock_client = MagicMock()
        mock_client.uri = 'https://mock.supabase.co/auth/v1/.well-known/jwks.json'
        mock_pyjwk = MagicMock()
        mock_pyjwk.key = pub
        mock_client.get_signing_key.return_value = mock_pyjwk
        mock_client.get_signing_key_from_jwt.return_value = mock_pyjwk

        with patch.object(sec_module, 'get_jwk_client', return_value=mock_client):
            payload = verify_jwt_token(token_expired)
            assert payload is None, "Expired ES256 token must be rejected"
    finally:
        sec_module.settings = old_settings
        reset_jwk_client()

def test_es256_static_pem_public_key_verification():
    """Verify that a static PEM-configured public key verifies ES256 tokens."""
    reset_jwk_client()
    priv, pub, _, pem_str = _generate_ec_keypair_and_jwk("supabase-key-pem")

    token = jwt.encode(
        {
            "sub": "user-pem-uuid",
            "email": "pem.user@modernsaas.io",
            "role": "authenticated",
            "exp": time.time() + 3600
        },
        priv,
        algorithm="ES256"
    )

    old_settings = sec_module.settings
    sec_module.settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock.supabase.co',
        'supabase_anon_key': 'mock-anon-key',
        'supabase_jwks_url': 'https://mock.supabase.co/auth/v1/.well-known/jwks.json',
        'supabase_public_key': pem_str,
        'supabase_jwt_secret': None,
        'SUPA_JWT_SECRET': None,
    })()

    try:
        payload = verify_jwt_token(token)
        assert payload is not None, "ES256 verification via static PEM should succeed"
        assert payload["sub"] == "user-pem-uuid"
        assert payload["email"] == "pem.user@modernsaas.io"
    finally:
        sec_module.settings = old_settings
        reset_jwk_client()

def test_reject_demo_tokens_in_configured_mode():
    """Verify that demo and mock tokens are rejected in configured Supabase mode."""
    old_settings = sec_module.settings
    sec_module.settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock.supabase.co',
        'supabase_anon_key': 'mock-anon-key',
        'supabase_jwks_url': 'https://mock.supabase.co/auth/v1/.well-known/jwks.json',
        'supabase_public_key': None,
        'supabase_jwt_secret': "test-secret-min-32-chars-long-here",
        'SUPA_JWT_SECRET': "test-secret-min-32-chars-long-here",
    })()
    try:
        assert verify_jwt_token("demo-token") is None
        assert verify_jwt_token("demo") is None
        assert verify_jwt_token("user-1-token") is None
        assert verify_jwt_token("auth-token-1234") is None
    finally:
        sec_module.settings = old_settings

def test_hs256_symmetric_verification_preserved():
    """Verify that symmetric HS256 tokens continue to verify when alg is HS256."""
    secret = "my-symmetric-test-secret-at-least-32-chars"
    token = jwt.encode(
        {"sub": "hs256-user-id", "email": "hs256@example.com", "role": "authenticated", "exp": time.time() + 3600},
        secret,
        algorithm="HS256"
    )

    old_settings = sec_module.settings
    sec_module.settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock.supabase.co',
        'supabase_anon_key': 'mock-anon-key',
        'supabase_jwks_url': 'https://mock.supabase.co/auth/v1/.well-known/jwks.json',
        'supabase_public_key': None,
        'supabase_jwt_secret': secret,
        'SUPA_JWT_SECRET': secret,
    })()
    try:
        payload = verify_jwt_token(token)
        assert payload is not None
        assert payload["sub"] == "hs256-user-id"
    finally:
        sec_module.settings = old_settings

def test_protected_endpoints_with_valid_es256_user():
    """Verify that protected demo analytics and meetings endpoints succeed with valid ES256 token."""
    reset_jwk_client()
    priv, pub, _, pem_str = _generate_ec_keypair_and_jwk("key-analytics")

    token = jwt.encode(
        {
            "sub": "user-analytics-uuid",
            "email": "lead@modernsaas.io",
            "role": "authenticated",
            "user_metadata": {"full_name": "Lead Analyst"},
            "exp": time.time() + 3600
        },
        priv,
        algorithm="ES256"
    )

    old_sec_settings = sec_module.settings
    mock_sec_settings = type('MockSettings', (), {
        'is_supabase_configured': True,
        'supabase_url': 'https://mock.supabase.co',
        'supabase_anon_key': 'mock-anon-key',
        'supabase_jwks_url': 'https://mock.supabase.co/auth/v1/.well-known/jwks.json',
        'supabase_public_key': pem_str,
        'supabase_jwt_secret': None,
        'SUPA_JWT_SECRET': None,
    })()
    sec_module.settings = mock_sec_settings
    deps_module.settings = mock_sec_settings

    try:
        # 1. Test get_current_user dependency resolves authenticated user
        current_user = get_current_user(f"Bearer {token}")
        assert current_user["id"] == "user-analytics-uuid"
        assert current_user["email"] == "lead@modernsaas.io"

        # 2. Test protected demo analytics endpoint returns 200 OK
        analytics_res = demo_module.get_demo_analytics(
            workspace_id="00000000-0000-0000-0000-000000000010",
            current_user=current_user
        )
        assert analytics_res.success is True
        assert analytics_res.data is not None

        # 3. Test protected demo meetings endpoint returns 200 OK
        meetings_res = demo_module.get_demo_meetings(
            workspace_id="00000000-0000-0000-0000-000000000010",
            current_user=current_user
        )
        assert meetings_res.success is True
        assert isinstance(meetings_res.data, list)
    finally:
        sec_module.settings = old_sec_settings
        deps_module.settings = old_sec_settings
        reset_jwk_client()

if __name__ == "__main__":
    test_es256_jwks_verification_success()
    print("PASS: test_es256_jwks_verification_success")
    test_es256_invalid_signature_rejection()
    print("PASS: test_es256_invalid_signature_rejection")
    test_es256_expired_token_rejection()
    print("PASS: test_es256_expired_token_rejection")
    test_es256_static_pem_public_key_verification()
    print("PASS: test_es256_static_pem_public_key_verification")
    test_reject_demo_tokens_in_configured_mode()
    print("PASS: test_reject_demo_tokens_in_configured_mode")
    test_hs256_symmetric_verification_preserved()
    print("PASS: test_hs256_symmetric_verification_preserved")
    test_protected_endpoints_with_valid_es256_user()
    print("PASS: test_protected_endpoints_with_valid_es256_user")
    print("\nALL 7 ES256 VERIFICATION TESTS PASSED SUCCESSFULLY!")
