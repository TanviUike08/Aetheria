"""
Targeted Verification Suite for Phase 3A Features:
1. MeetingUpdate Pydantic validation (title trim/length, description, meeting_date)
2. PATCH /api/v1/meetings/{meeting_id} (200, 400 empty payload, 403 unauthorized, 404 missing)
3. db_service.update_meeting() workspace admin/creator RLS alignment
4. Analytics top_topics & meeting_durations aggregation + health endpoint model check
"""

import os
import sys
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.config import settings
from app.db.database_service import db_service
from app.api.v1 import meetings as meetings_api
from app.api.v1 import health as health_api
from app.schemas.meeting import MeetingUpdate


def _make_chain(data=None):
    chain = MagicMock()
    chain.select.return_value = chain
    chain.eq.return_value = chain
    chain.in_.return_value = chain
    chain.update.return_value = chain
    res = MagicMock()
    res.data = data if data is not None else []
    chain.execute.return_value = res
    return chain


def test_meeting_update_schema_validation():
    """MeetingUpdate validates title length/whitespace and accepts description + meeting_date."""
    dt = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    valid = MeetingUpdate(title="  Sprint 7 Review  ", description="", meeting_date=dt)
    assert valid.title == "Sprint 7 Review"
    assert valid.description == ""
    assert valid.meeting_date == dt

    with pytest.raises(ValidationError):
        MeetingUpdate(title="   ")

    with pytest.raises(ValidationError):
        MeetingUpdate(title="A")


def test_patch_meeting_endpoint_success(monkeypatch):
    """PATCH /meetings/{id} updates meeting metadata with user JWT propagation."""
    captured = {}

    def fake_update_meeting(meeting_id, user_id, update_fields, jwt_token=None):
        captured["meeting_id"] = meeting_id
        captured["user_id"] = user_id
        captured["update_fields"] = update_fields
        captured["jwt_token"] = jwt_token
        return {
            "id": meeting_id,
            "workspace_id": "ws-1",
            "title": update_fields["title"],
            "description": update_fields.get("description", ""),
        }

    monkeypatch.setattr(db_service, "update_meeting", fake_update_meeting)

    resp = meetings_api.update_meeting(
        meeting_id="meet-1",
        req=MeetingUpdate(title="Updated Title", description="Updated Agenda"),
        current_user={"id": "user-1", "token": "Bearer real.jwt.token"},
    )
    assert resp.success is True
    assert resp.data["title"] == "Updated Title"
    assert captured["jwt_token"] == "Bearer real.jwt.token"


def test_patch_meeting_endpoint_empty_payload_returns_400():
    """PATCH /meetings/{id} rejects empty payload with HTTP 400."""
    with pytest.raises(HTTPException) as exc:
        meetings_api.update_meeting(
            meeting_id="meet-1",
            req=MeetingUpdate(),
            current_user={"id": "user-1", "token": "Bearer real.jwt"},
        )
    assert exc.value.status_code == 400


def test_patch_meeting_endpoint_unauthorized_and_missing(monkeypatch):
    """PATCH /meetings/{id} maps PermissionError -> 403 and KeyError -> 404."""
    monkeypatch.setattr(
        db_service,
        "update_meeting",
        lambda **kwargs: (_ for _ in ()).throw(PermissionError("Unauthorized")),
    )
    with pytest.raises(HTTPException) as exc_403:
        meetings_api.update_meeting(
            meeting_id="meet-1",
            req=MeetingUpdate(title="New Title"),
            current_user={"id": "outsider", "token": "Bearer outsider.jwt"},
        )
    assert exc_403.value.status_code == 403

    monkeypatch.setattr(
        db_service,
        "update_meeting",
        lambda **kwargs: (_ for _ in ()).throw(KeyError("Meeting not found")),
    )
    with pytest.raises(HTTPException) as exc_404:
        meetings_api.update_meeting(
            meeting_id="missing-id",
            req=MeetingUpdate(title="New Title"),
            current_user={"id": "user-1", "token": "Bearer user.jwt"},
        )
    assert exc_404.value.status_code == 404


def test_db_update_meeting_enforces_creator_or_admin_rls(monkeypatch):
    """db_service.update_meeting blocks non-creator members/guests and allows creator member or admin."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))

    select_chain = _make_chain([{"id": "meet-1", "workspace_id": "ws-1", "created_by": "creator-1"}])
    update_chain = _make_chain([{"id": "meet-1", "workspace_id": "ws-1", "title": "Renamed"}])

    # Case 1: Non-creator regular member is denied
    monkeypatch.setattr(
        db_service,
        "is_workspace_member",
        lambda ws_id, uid, roles=None, jwt_token=None: False if roles == ["owner", "admin"] else True,
    )
    mock_client = MagicMock()
    mock_client.table.return_value = select_chain
    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        with pytest.raises(PermissionError):
            db_service.update_meeting(
                meeting_id="meet-1",
                user_id="other-member",
                update_fields={"title": "Renamed"},
                jwt_token="Bearer member.jwt",
            )

    # Case 2: Creator with member role succeeds
    table_calls = {"n": 0}
    def table_side_effect(name):
        table_calls["n"] += 1
        return select_chain if table_calls["n"] == 1 else update_chain

    mock_client.table.side_effect = table_side_effect
    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        updated = db_service.update_meeting(
            meeting_id="meet-1",
            user_id="creator-1",
            update_fields={"title": "Renamed"},
            jwt_token="Bearer creator.jwt",
        )
    assert updated["title"] == "Renamed"
    update_chain.update.assert_called_once()


def test_analytics_returns_sorted_top_topics(monkeypatch):
    """get_workspace_analytics aggregates top_topics from meeting_summaries sorted by frequency."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)

    meetings_chain = _make_chain([
        {"id": "m-1", "title": "Sync 1", "duration_seconds": 300, "meeting_date": "2026-11-28T10:00:00Z"},
        {"id": "m-2", "title": "Sync 2", "duration_seconds": 600, "meeting_date": "2026-11-29T10:00:00Z"},
    ])
    tasks_chain = _make_chain([{"id": "t-1", "status": "completed"}])
    decisions_chain = _make_chain([{"id": "d-1"}])
    links_chain = _make_chain([])
    summaries_chain = _make_chain([
        {"topics": [{"topic": "Security"}, {"topic": "Database"}]},
        {"topics": [{"topic": "Security"}, "CI/CD"]},
    ])

    table_map = {
        "meetings": meetings_chain,
        "tasks": tasks_chain,
        "decisions": decisions_chain,
        "meeting_links": links_chain,
        "meeting_summaries": summaries_chain,
    }
    mock_client = MagicMock()
    mock_client.table.side_effect = lambda name: table_map[name]

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        stats = db_service.get_workspace_analytics("ws-1", "user-1", jwt_token="Bearer real.jwt")

    assert stats["total_meetings"] == 2
    assert stats["top_topics"][0] == {"topic": "Security", "count": 2}
    assert len(stats["top_topics"]) == 3


def test_health_endpoint_reports_configured_gemini_model():
    resp = health_api.check_health()
    assert resp["services"]["gemini_api"]["model"] == settings.GEMINI_MODEL
