"""
Targeted Verification Suite for Phase 3B Features:
1. Workspace Management & RLS Preservation:
   - MemberInviteRequest validation (user_id or email)
   - GET /workspaces/{id}/members with user JWT and co-member isolation
   - Email-based invite via user JWT (no service-role bypass) & RLS restriction feedback
   - Role update & removal RPC error mapping (403/400)
2. AI Assistant History Persistence & User/Workspace Isolation:
   - POST /assistant/query saves turn to assistant_conversations via user JWT
   - GET /assistant/history isolated strictly by (workspace_id, user_id)
   - DELETE /assistant/history clears only caller's workspace turns
"""

import os
import sys
from unittest.mock import MagicMock, patch
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.config import settings
from app.db.database_service import db_service
from app.api.v1 import workspaces as workspaces_api
from app.api.v1 import assistant as assistant_api
from app.schemas.workspace import MemberInviteRequest, WorkspaceCreate, MemberRoleUpdate
from app.schemas.assistant import AssistantQueryRequest


def _make_chain(data=None):
    chain = MagicMock()
    chain.select.return_value = chain
    chain.eq.return_value = chain
    chain.ilike.return_value = chain
    chain.in_.return_value = chain
    chain.order.return_value = chain
    chain.limit.return_value = chain
    chain.insert.return_value = chain
    chain.delete.return_value = chain
    res = MagicMock()
    res.data = data if data is not None else []
    chain.execute.return_value = res
    return chain


# ---------------------------------------------------------------------------
# Feature 1: Workspace Members & Email Invite (User JWT + RLS Only)
# ---------------------------------------------------------------------------

def test_member_invite_request_validation():
    by_email = MemberInviteRequest(email="  Alice@Example.com ", role="member")
    assert by_email.email == "alice@example.com"
    assert by_email.user_id is None

    by_id = MemberInviteRequest(user_id="11111111-0000-0000-0000-000000000001", role="guest")
    assert by_id.user_id == "11111111-0000-0000-0000-000000000001"

    with pytest.raises(ValidationError):
        MemberInviteRequest(role="member")

    with pytest.raises(ValidationError):
        MemberInviteRequest(email="not-an-email", role="member")


def test_list_workspace_members_uses_user_jwt(monkeypatch):
    """GET /workspaces/{id}/members fetches co-members strictly via caller JWT."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)

    members_chain = _make_chain([
        {
            "id": "mem-1",
            "workspace_id": "ws-1",
            "user_id": "user-1",
            "role": "owner",
            "joined_at": "2026-12-01T10:00:00Z",
            "profiles": {
                "id": "user-1",
                "email": "owner@example.com",
                "full_name": "Alex Chen",
                "avatar_url": "",
            },
        }
    ])
    mock_client = MagicMock()
    mock_client.table.return_value = members_chain

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client) as mock_get_client:
        resp = workspaces_api.list_workspace_members(
            workspace_id="ws-1",
            current_user={"id": "user-1", "token": "Bearer user.jwt.tok", "workspaces": [{"id": "ws-1", "role": "owner"}]},
        )

    assert resp.success is True
    assert len(resp.data) == 1
    assert resp.data[0]["email"] == "owner@example.com"
    assert resp.data[0]["role"] == "owner"
    mock_get_client.assert_called_with("Bearer user.jwt.tok")


def test_list_workspace_members_blocks_non_member():
    """Non-members cannot read member emails of another workspace."""
    with pytest.raises(HTTPException) as exc:
        workspaces_api.list_workspace_members(
            workspace_id="ws-secret",
            current_user={"id": "outsider", "email": "outsider@example.com", "token": "Bearer outsider.jwt", "workspaces": []},
        )
    assert exc.value.status_code == 403


def test_invite_member_by_email_uses_user_jwt_without_admin_bypass(monkeypatch):
    """Email invite looks up visible co-member profile via caller JWT and executes add_workspace_member RPC."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)

    profiles_chain = _make_chain([{"id": "user-target", "email": "teammate@example.com"}])
    mock_client = MagicMock()
    mock_client.table.return_value = profiles_chain
    rpc_chain = MagicMock()
    rpc_res = MagicMock()
    rpc_res.data = {"id": "mem-2", "workspace_id": "ws-1", "user_id": "user-target", "role": "member"}
    rpc_chain.execute.return_value = rpc_res
    mock_client.rpc.return_value = rpc_chain

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        result = db_service.add_workspace_member(
            workspace_id="ws-1",
            role="member",
            inviter_user_id="user-owner",
            jwt_token="Bearer owner.jwt",
            email="teammate@example.com",
        )

    assert result["user_id"] == "user-target"
    mock_client.rpc.assert_called_once_with(
        "add_workspace_member",
        {"p_workspace_id": "ws-1", "p_user_id": "user-target", "p_role": "member"},
    )


def test_invite_member_by_hidden_email_respects_rls(monkeypatch):
    """When RLS hides cross-tenant profile and no email RPC is present, fail cleanly with ValueError (400)."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)

    mock_client = MagicMock()
    mock_client.table.return_value = _make_chain([])
    mock_client.rpc.side_effect = RuntimeError("PGRST202: Could not find the function add_workspace_member_by_email")

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        with pytest.raises(ValueError) as exc:
            db_service.add_workspace_member(
                workspace_id="ws-1",
                role="member",
                inviter_user_id="user-owner",
                jwt_token="Bearer owner.jwt",
                email="stranger@external.com",
            )
    assert "RLS" in str(exc.value)


def test_create_workspace_and_role_error_mapping(monkeypatch):
    """Create workspace returns 400 on duplicate slug and member RPC access denial maps to 403."""
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)
    monkeypatch.setattr(
        db_service,
        "create_workspace",
        lambda **kwargs: (_ for _ in ()).throw(ValueError("duplicate key value violates unique constraint slug")),
    )
    with pytest.raises(HTTPException) as exc_400:
        workspaces_api.create_workspace(
            req=WorkspaceCreate(name="Team", slug="team"),
            current_user={"id": "user-1", "email": "user1@example.com", "token": "Bearer user.jwt"},
        )
    assert exc_400.value.status_code == 400

    monkeypatch.setattr(
        db_service,
        "update_workspace_member_role",
        lambda **kwargs: (_ for _ in ()).throw(PermissionError("Access denied: owner cannot be demoted")),
    )
    with pytest.raises(HTTPException) as exc_403:
        workspaces_api.update_member_role(
            workspace_id="ws-1",
            target_user_id="user-owner",
            req=MemberRoleUpdate(role="member"),
            current_user={"id": "user-admin", "email": "admin@example.com", "token": "Bearer admin.jwt", "workspaces": [{"id": "ws-1", "role": "admin"}]},
        )
    assert exc_403.value.status_code == 403


# ---------------------------------------------------------------------------
# Feature 2: AI Assistant Conversation Persistence & User/Workspace Isolation
# ---------------------------------------------------------------------------

def test_assistant_query_persists_conversation_with_user_jwt(monkeypatch):
    """POST /assistant/query saves query, answer, and citations strictly under caller user_id & workspace_id."""
    monkeypatch.setattr(type(settings), "is_gemini_configured", property(lambda self: False))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)
    saved_calls = []

    def fake_save(**kwargs):
        saved_calls.append(kwargs)
        return {"id": "conv-123", **kwargs}

    monkeypatch.setattr(db_service, "save_assistant_conversation", fake_save)

    with patch(
        "app.api.v1.assistant.vector_store.query_workspace",
        return_value=[
            {
                "meeting_id": "meet-1",
                "meeting_title": "Security Review",
                "meeting_date": "2026-12-01",
                "start_time": 12.0,
                "text": "We enforce RLS on all tables.",
                "speaker": "Speaker 1",
            }
        ],
    ):
        resp = assistant_api.query_assistant(
            request=AssistantQueryRequest(workspace_id="ws-1", question="What was decided on RLS?"),
            current_user={"id": "user-1", "token": "Bearer user1.jwt", "workspaces": [{"id": "ws-1", "role": "member"}]},
        )

    assert resp.success is True
    assert resp.data.persisted is True
    assert resp.data.conversation_id == "conv-123"
    assert len(saved_calls) == 1
    assert saved_calls[0]["workspace_id"] == "ws-1"
    assert saved_calls[0]["user_id"] == "user-1"
    assert saved_calls[0]["jwt_token"] == "Bearer user1.jwt"
    assert len(saved_calls[0]["citations"]) == 1


def test_assistant_history_isolated_by_user_and_workspace(monkeypatch):
    """Assistant history get & clear affect only the authenticated user's conversations in target workspace."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: False))
    db_service.assistant_conversations = []

    ws_id = "00000000-0000-0000-0000-000000000010"
    owner_uid = "00000000-0000-0000-0000-000000000001"  # Alex Chen (member/owner of ws 0010)
    other_uid = "11111111-0000-0000-0000-000000000001"  # Dev User 1 (also member of ws 0010)
    other_ws = "00000000-0000-0000-0000-000000000020"   # Second workspace of Alex Chen

    db_service.save_assistant_conversation(ws_id, owner_uid, "Q1 owner", "A1 owner", [])
    db_service.save_assistant_conversation(ws_id, other_uid, "Q2 other user", "A2 other", [])
    db_service.save_assistant_conversation(other_ws, owner_uid, "Q3 other ws", "A3 ws2", [])

    # Fetch history via API for owner in ws_id -> sees ONLY Q1
    hist_resp = assistant_api.get_assistant_history(
        workspace_id=ws_id,
        limit=50,
        current_user={"id": owner_uid, "email": "owner@example.com", "token": "Bearer owner.jwt", "workspaces": [{"id": ws_id, "role": "owner"}]},
    )
    assert hist_resp.success is True
    assert len(hist_resp.data) == 1
    first_item = hist_resp.data[0]
    first_query = first_item["query"] if isinstance(first_item, dict) else first_item.query
    assert first_query == "Q1 owner"

    # Clear history via API for owner in ws_id -> deletes ONLY Q1, leaves other user & other workspace intact
    clear_resp = assistant_api.clear_assistant_history(
        workspace_id=ws_id,
        current_user={"id": owner_uid, "email": "owner@example.com", "token": "Bearer owner.jwt", "workspaces": [{"id": ws_id, "role": "owner"}]},
    )
    assert clear_resp.success is True
    assert clear_resp.data["cleared_count"] == 1
    assert len(db_service.get_assistant_history(ws_id, owner_uid)) == 0
    assert len(db_service.get_assistant_history(ws_id, other_uid)) == 1
    assert len(db_service.get_assistant_history(other_ws, owner_uid)) == 1


def test_assistant_history_rejects_unauthorized_workspace():
    with pytest.raises(HTTPException) as exc:
        assistant_api.get_assistant_history(
            workspace_id="ws-unauthorized",
            limit=50,
            current_user={"id": "user-1", "email": "user1@example.com", "token": "Bearer user.jwt", "workspaces": []},
        )
    assert exc.value.status_code == 403


def test_assistant_history_http_roundtrip_after_refresh(monkeypatch):
    """Route registration (no 404) + POST /query -> refresh GET /history -> DELETE /history roundtrip."""
    from app.main import app

    schema = app.openapi()
    paths = schema.get("paths", {})
    assert "/api/v1/assistant/history" in paths
    assert "get" in paths["/api/v1/assistant/history"]
    assert "delete" in paths["/api/v1/assistant/history"]

    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: False))
    monkeypatch.setattr(type(settings), "is_gemini_configured", property(lambda self: False))
    db_service.assistant_conversations = []

    ws_id = "00000000-0000-0000-0000-000000000010"
    user_id = "00000000-0000-0000-0000-000000000001"
    current_user = {
        "id": user_id,
        "email": "alex.chen@intelligentmeeting.local",
        "token": "Bearer test.jwt",
        "workspaces": [{"id": ws_id, "role": "owner"}],
    }

    with patch(
        "app.api.v1.assistant.vector_store.query_workspace",
        return_value=[
            {
                "meeting_id": "meet-1",
                "meeting_title": "Project Kickoff",
                "meeting_date": "2026-12-01",
                "start_time": 4.0,
                "text": "The main purpose of this meeting is onboarding review.",
                "speaker": "Speaker 1",
            }
        ],
    ):
        post_res = assistant_api.query_assistant(
            request=AssistantQueryRequest(
                workspace_id=ws_id,
                question="What is the main purpose of my uploaded meeting?",
            ),
            current_user=current_user,
        )
    assert post_res.success is True
    assert post_res.data.persisted is True

    # Simulate browser refresh fetching history
    get_res = assistant_api.get_assistant_history(
        workspace_id=ws_id,
        limit=50,
        current_user=current_user,
    )
    assert get_res.success is True
    assert len(get_res.data) == 1
    assert get_res.data[0]["query"] == "What is the main purpose of my uploaded meeting?"
    assert len(get_res.data[0]["citations"]) == 1

    # Clear history
    del_res = assistant_api.clear_assistant_history(
        workspace_id=ws_id,
        current_user=current_user,
    )
    assert del_res.success is True
    assert del_res.data["cleared_count"] == 1


def test_assistant_history_returns_latest_turns_and_normalizes_null_citations(monkeypatch):
    """Supabase history queries newest `limit` rows in chronological order and handles null citations."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)

    # Mock Supabase returning newest-first (desc=True) with a null citations row
    hist_chain = _make_chain([
        {
            "id": "conv-3",
            "workspace_id": "ws-1",
            "user_id": "user-1",
            "meeting_id": None,
            "query": "Newest Q",
            "response": "Newest A",
            "citations": None,
            "created_at": "2026-12-01T12:03:00Z",
        },
        {
            "id": "conv-2",
            "workspace_id": "ws-1",
            "user_id": "user-1",
            "meeting_id": None,
            "query": "Earlier Q",
            "response": "Earlier A",
            "citations": [],
            "created_at": "2026-12-01T12:02:00Z",
        },
    ])
    mock_client = MagicMock()
    mock_client.table.return_value = hist_chain

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        rows = db_service.get_assistant_history("ws-1", "user-1", limit=2, jwt_token="Bearer real.jwt")

    hist_chain.order.assert_called_once_with("created_at", desc=True)
    assert [r["id"] for r in rows] == ["conv-2", "conv-3"]
    assert rows[1]["citations"] == []
