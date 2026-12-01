"""
Focused Unit & Integration Test Suite for OpenAPI Security Schemes and HTTPBearer Authentication.

Verifies:
1. OpenAPI specification contains HTTP Bearer security scheme in components.securitySchemes.
2. Swagger UI displays Authorize button capability with HTTPBearer definition (type: http, scheme: bearer).
3. Authenticated routes declare security requirement: [{'HTTPBearer': []}].
4. Unauthenticated public routes declare no security requirement.
5. get_current_user dependency handles HTTPAuthorizationCredentials and raw tokens properly.
6. get_current_user rejects missing, empty, or invalid tokens with HTTP 401 Unauthorized.
7. Strict tenant isolation and workspace membership checks remain intact.
"""

import sys
import os
from typing import Dict, Any
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.main import app
from app.api.deps import get_current_user, verify_workspace_membership, security
from app.db.database_service import db_service


def test_openapi_security_scheme_definition():
    """Verify OpenAPI components contain the HTTPBearer scheme."""
    schema = app.openapi()
    components = schema.get("components", {})
    security_schemes = components.get("securitySchemes", {})

    assert "HTTPBearer" in security_schemes, (
        f"Expected 'HTTPBearer' in securitySchemes, found: {list(security_schemes.keys())}"
    )

    bearer_def = security_schemes["HTTPBearer"]
    assert bearer_def.get("type") == "http", (
        f"Expected security scheme type 'http', got: {bearer_def.get('type')}"
    )
    assert bearer_def.get("scheme") == "bearer", (
        f"Expected security scheme 'bearer', got: {bearer_def.get('scheme')}"
    )
    print("[PASS] 1. OpenAPI components contain valid HTTPBearer security scheme (type=http, scheme=bearer)")


def test_openapi_authenticated_endpoints_have_security():
    """Verify that all core authenticated endpoints declare HTTPBearer security."""
    schema = app.openapi()
    paths = schema.get("paths", {})

    authenticated_checks = [
        ("/api/v1/auth/me", "get"),
        ("/api/v1/auth/logout", "post"),
        ("/api/v1/workspaces", "get"),
        ("/api/v1/workspaces", "post"),
        ("/api/v1/meetings", "get"),
        ("/api/v1/meetings", "post"),
        ("/api/v1/tasks", "get"),
        ("/api/v1/decisions", "get"),
        ("/api/v1/analytics/dashboard", "get"),
        ("/api/v1/assistant/query", "post"),
    ]

    for path, method in authenticated_checks:
        endpoint = paths.get(path, {}).get(method)
        assert endpoint is not None, f"Endpoint {method.upper()} {path} missing in OpenAPI schema"
        security_req = endpoint.get("security")
        assert security_req is not None, f"Endpoint {method.upper()} {path} has no security requirements"
        has_http_bearer = any("HTTPBearer" in req for req in security_req)
        assert has_http_bearer, (
            f"Endpoint {method.upper()} {path} missing HTTPBearer requirement: {security_req}"
        )

    print(f"[PASS] 2. Verified {len(authenticated_checks)} authenticated endpoints enforce HTTPBearer security")


def test_openapi_public_endpoints_have_no_security():
    """Verify that public/unauthenticated endpoints do not require HTTPBearer security."""
    schema = app.openapi()
    paths = schema.get("paths", {})

    public_checks = [
        ("/", "get"),
        ("/api/v1/health", "get"),
        ("/api/v1/auth/signup", "post"),
        ("/api/v1/auth/login", "post"),
        ("/api/v1/auth/refresh", "post"),
        ("/api/v1/auth/request-password-reset", "post"),
        ("/api/v1/auth/reset-password", "post"),
    ]

    for path, method in public_checks:
        endpoint = paths.get(path, {}).get(method)
        if endpoint is not None:
            security_req = endpoint.get("security")
            assert security_req is None, (
                f"Public endpoint {method.upper()} {path} unexpectedly has security: {security_req}"
            )

    print(f"[PASS] 3. Verified {len(public_checks)} public endpoints declare no security requirement")


def test_http_bearer_dependency_resolution():
    """Verify get_current_user resolves credentials from HTTPAuthorizationCredentials object."""
    # Test valid demo/mock token via credentials object
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="user-1-token")
    user = get_current_user(creds)
    assert user["id"] == "11111111-0000-0000-0000-000000000001"
    assert user["email"] == "user1@enterprise.local"
    assert user["token"] == "Bearer user-1-token"
    print("[PASS] 4. get_current_user resolves HTTPAuthorizationCredentials object")


def test_http_bearer_string_compatibility():
    """Verify get_current_user maintains backward compatibility for string token inputs."""
    user = get_current_user("Bearer user-2-token")
    assert user["id"] == "22222222-0000-0000-0000-000000000002"
    assert user["email"] == "user2@external.local"
    assert user["token"] == "Bearer user-2-token"

    # Also test bare token without 'Bearer ' prefix
    user_bare = get_current_user("user-2-token")
    assert user_bare["id"] == "22222222-0000-0000-0000-000000000002"
    assert user_bare["token"] == "Bearer user-2-token"
    print("[PASS] 5. get_current_user maintains backward compatibility with token strings")


def test_http_bearer_missing_token_rejection():
    """Verify get_current_user raises 401 Unauthorized when credentials are missing or None."""
    try:
        get_current_user(None)
        assert False, "Should have raised HTTPException for missing credentials"
    except HTTPException as e:
        assert e.status_code == 401
        assert e.detail == "Missing Authorization Bearer header"

    try:
        get_current_user("")
        assert False, "Should have raised HTTPException for empty credentials"
    except HTTPException as e:
        assert e.status_code == 401
        assert e.detail == "Missing Authorization Bearer header"

    try:
        get_current_user("Bearer ")
        assert False, "Should have raised HTTPException for empty Bearer token"
    except HTTPException as e:
        assert e.status_code == 401
        assert e.detail == "Missing Authorization Bearer header"

    print("[PASS] 6. Missing and empty tokens correctly rejected with 401 Unauthorized")


def test_http_bearer_invalid_token_rejection():
    """Verify get_current_user raises 401 Unauthorized for invalid/untrusted tokens."""
    try:
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials="completely-invalid-jwt-token")
        get_current_user(creds)
        assert False, "Should have raised HTTPException for invalid token"
    except HTTPException as e:
        assert e.status_code == 401
        assert "Invalid, expired, or untrusted" in e.detail

    print("[PASS] 7. Invalid tokens correctly rejected with 401 Unauthorized")


def test_workspace_security_preservation():
    """Verify workspace membership guard works seamlessly with HTTPBearer user context."""
    user = get_current_user("Bearer user-1-token")
    user1_ws = "00000000-0000-0000-0000-000000000010"
    user2_ws = "99999999-9999-9999-9999-999999999999"

    # Authorized access succeeds
    ws = verify_workspace_membership(workspace_id=user1_ws, current_user=user)
    assert ws == user1_ws

    # Unauthorized access rejected with 403 Forbidden
    try:
        verify_workspace_membership(workspace_id=user2_ws, current_user=user)
        assert False, "Should have raised 403 Forbidden for unauthorized workspace access"
    except HTTPException as e:
        assert e.status_code == 403
        assert "Access denied" in e.detail

    print("[PASS] 8. Strict workspace isolation and membership enforcement preserved")


if __name__ == "__main__":
    print("\n=== RUNNING FOCUSED OPENAPI & HTTPBEARER AUTH TEST SUITE ===")
    test_openapi_security_scheme_definition()
    test_openapi_authenticated_endpoints_have_security()
    test_openapi_public_endpoints_have_no_security()
    test_http_bearer_dependency_resolution()
    test_http_bearer_string_compatibility()
    test_http_bearer_missing_token_rejection()
    test_http_bearer_invalid_token_rejection()
    test_workspace_security_preservation()
    print("=== ALL 8 FOCUSED OPENAPI AUTH TESTS PASSED SUCCESSFULLY! ===\n")
