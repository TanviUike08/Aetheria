"""
Targeted Verification Suite for Priority 2 Features:
1. Cross-Meeting Decision Tracking:
   - DecisionUpdate validation & PATCH /api/v1/decisions/{decision_id} (200/400/403/404)
   - _detect_cross_meeting_decision_links classifying confirmed/amended/superseded & skipping unrelated
   - db_service.save_meeting_links persistence & prior decision status updates
   - run_processing_pipeline linking stage integration
2. Complete Meeting Deletion:
   - Storage object deleted BEFORE meetings row (RLS ordering)
   - VectorStoreManager.delete_meeting_vectors scoped to workspace_id + meeting_id
   - Unrelated meetings untouched
   - Missing meeting returns HTTP 404 (not 500), unauthorized returns HTTP 403
"""

import json
import os
import sys
from unittest.mock import MagicMock, patch
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.config import settings
from app.db.database_service import db_service
from app.api.v1 import decisions as decisions_api
from app.api.v1 import meetings as meetings_api
from app.schemas.decision import DecisionUpdate
from app.services.processing_pipeline import (
    _detect_cross_meeting_decision_links,
    _normalize_relation_type,
    run_processing_pipeline,
)


def _make_chain(data=None):
    chain = MagicMock()
    chain.select.return_value = chain
    chain.eq.return_value = chain
    chain.neq.return_value = chain
    chain.order.return_value = chain
    chain.limit.return_value = chain
    chain.update.return_value = chain
    chain.insert.return_value = chain
    chain.delete.return_value = chain
    res = MagicMock()
    res.data = data if data is not None else []
    chain.execute.return_value = res
    return chain


# ---------------------------------------------------------------------------
# Feature 1: DecisionUpdate Schema & PATCH /api/v1/decisions/{decision_id}
# ---------------------------------------------------------------------------

def test_decision_update_schema_validation():
    """DecisionUpdate accepts valid statuses and rejects invalid status or short title."""
    valid = DecisionUpdate(
        title="Adopt PostgreSQL RLS",
        description="Enforce row-level policies across all tables",
        category="security",
        status="amended",
        is_confirmed=True,
    )
    assert valid.status == "amended"
    assert valid.is_confirmed is True

    with pytest.raises(ValidationError):
        DecisionUpdate(status="invalid_status")

    with pytest.raises(ValidationError):
        DecisionUpdate(title="A")


def test_patch_decision_endpoint_success(monkeypatch):
    """PATCH /decisions/{id} updates decision with user JWT and workspace authorization."""
    updated_row = {
        "id": "dec-1",
        "workspace_id": "ws-1",
        "meeting_id": "meet-1",
        "title": "Migrate Storage to Signed URLs",
        "description": "Use 1-hour signed storage URLs.",
        "category": "security",
        "status": "amended",
        "is_confirmed": True,
    }
    monkeypatch.setattr(db_service, "update_decision", lambda **kwargs: updated_row)

    resp = decisions_api.update_decision(
        decision_id="dec-1",
        req=DecisionUpdate(status="amended", is_confirmed=True),
        current_user={"id": "user-1", "token": "Bearer user.jwt.tok"},
    )
    assert resp.success is True
    assert resp.data["status"] == "amended"
    assert resp.data["is_confirmed"] is True


def test_patch_decision_endpoint_empty_payload_returns_400():
    """PATCH /decisions/{id} with empty body rejects cleanly with HTTP 400."""
    with pytest.raises(HTTPException) as exc:
        decisions_api.update_decision(
            decision_id="dec-1",
            req=DecisionUpdate(),
            current_user={"id": "user-1", "token": "Bearer user.jwt.tok"},
        )
    assert exc.value.status_code == 400


def test_patch_decision_endpoint_unauthorized_returns_403(monkeypatch):
    """PATCH /decisions/{id} raises HTTP 403 when user lacks workspace permission."""
    def raise_perm(**kwargs):
        raise PermissionError("Unauthorized access to decision")

    monkeypatch.setattr(db_service, "update_decision", raise_perm)

    with pytest.raises(HTTPException) as exc:
        decisions_api.update_decision(
            decision_id="dec-1",
            req=DecisionUpdate(is_confirmed=True),
            current_user={"id": "outsider", "token": "Bearer other.jwt"},
        )
    assert exc.value.status_code == 403


def test_patch_decision_endpoint_missing_returns_404(monkeypatch):
    """PATCH /decisions/{id} raises HTTP 404 when decision does not exist."""
    def raise_missing(**kwargs):
        raise KeyError("Decision not found")

    monkeypatch.setattr(db_service, "update_decision", raise_missing)

    with pytest.raises(HTTPException) as exc:
        decisions_api.update_decision(
            decision_id="dec-missing",
            req=DecisionUpdate(status="deprecated"),
            current_user={"id": "user-1", "token": "Bearer user.jwt.tok"},
        )
    assert exc.value.status_code == 404


def test_db_service_update_decision_enforces_workspace_membership(monkeypatch):
    """db_service.update_decision verifies workspace membership before updating Supabase."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: False)

    existing_chain = _make_chain([
        {"id": "dec-1", "meeting_id": "m-1", "meetings": {"workspace_id": "ws-secret", "title": "Secret Meeting", "meeting_date": "2026-11-20T10:00:00Z"}}
    ])
    mock_client = MagicMock()
    mock_client.table.return_value = existing_chain

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        with pytest.raises(PermissionError):
            db_service.update_decision(
                decision_id="dec-1",
                user_id="outsider",
                update_fields={"is_confirmed": True},
                jwt_token="Bearer outsider.jwt",
            )


# ---------------------------------------------------------------------------
# Feature 1: Cross-Meeting Decision Link Detection & Pipeline Integration
# ---------------------------------------------------------------------------

def test_normalize_relation_type_maps_synonyms():
    assert _normalize_relation_type("repeated") == "confirmed"
    assert _normalize_relation_type("updated") == "amended"
    assert _normalize_relation_type("replaced") == "superseded"
    assert _normalize_relation_type("amended") == "amended"
    assert _normalize_relation_type("unknown_value") == "related"


def test_detect_cross_meeting_links_with_gemini_mock(monkeypatch):
    """Detects repeated (confirmed), updated (amended), and superseded decisions + prior status changes."""
    monkeypatch.setattr(type(settings), "is_gemini_configured", property(lambda self: True))

    new_decisions = [
        {"id": "new-1", "title": "Continue Weekly Security Audits", "description": "Reaffirm weekly automated scans."},
        {"id": "new-2", "title": "Extend Cache TTL to 15 Minutes", "description": "Increase Redis TTL from 5m to 15m."},
        {"id": "new-3", "title": "Switch from RabbitMQ to Kafka", "description": "Replace RabbitMQ with Kafka event bus."},
        {"id": "new-4", "title": "Hire Technical Writer", "description": "Brand new hiring plan unrelated to prior items."},
    ]
    prior_decisions = [
        {"id": "old-1", "meeting_id": "meet-old-1", "title": "Run Weekly Security Audits", "description": "Weekly CI scans.", "status": "active"},
        {"id": "old-2", "meeting_id": "meet-old-1", "title": "Set Redis Cache TTL to 5 Minutes", "description": "5 minute TTL.", "status": "active"},
        {"id": "old-3", "meeting_id": "meet-old-2", "title": "Use RabbitMQ for Background Queue", "description": "RabbitMQ broker.", "status": "active"},
    ]

    gemini_payload = {
        "links": [
            {
                "source_decision_id": "new-1",
                "target_decision_id": "old-1",
                "relation_type": "repeated",
                "explanation": "Reaffirms weekly automated security scans.",
                "confidence": 0.92,
            },
            {
                "source_decision_id": "new-2",
                "target_decision_id": "old-2",
                "relation_type": "updated",
                "explanation": "Increases TTL from 5m to 15m.",
                "confidence": 0.89,
            },
            {
                "source_decision_id": "new-3",
                "target_decision_id": "old-3",
                "relation_type": "superseded",
                "explanation": "Replaces RabbitMQ with Kafka.",
                "confidence": 0.95,
            },
        ]
    }

    with patch("app.services.processing_pipeline.generate_gemini_content", return_value=json.dumps(gemini_payload)):
        links, status_updates = _detect_cross_meeting_decision_links(
            workspace_id="ws-1",
            meeting_id="meet-new",
            new_decisions=new_decisions,
            prior_decisions=prior_decisions,
        )

    assert len(links) == 3
    by_src = {l["source_decision_id"]: l for l in links}
    assert by_src["new-1"]["relation_type"] == "confirmed"
    assert by_src["new-2"]["relation_type"] == "amended"
    assert by_src["new-3"]["relation_type"] == "superseded"
    assert "new-4" not in by_src

    assert {"id": "old-2", "status": "amended"} in status_updates
    assert {"id": "old-3", "status": "deprecated"} in status_updates
    assert not any(u["id"] == "old-1" for u in status_updates)


def test_detect_cross_meeting_links_does_not_overwrite_revoked_or_deprecated(monkeypatch):
    """Prior decisions already marked revoked or deprecated must never have their status overwritten."""
    monkeypatch.setattr(type(settings), "is_gemini_configured", property(lambda self: True))

    new_decisions = [
        {"id": "new-a", "title": "Adjust Timeout Policy", "description": "Set timeout to 30s."},
        {"id": "new-b", "title": "Replace Legacy Token Flow", "description": "Use PKCE flow."},
        {"id": "new-c", "title": "Modify Active Policy", "description": "Refine active rate limits."},
    ]
    prior_decisions = [
        {"id": "old-revoked", "meeting_id": "m-old-1", "title": "Revoked Timeout Policy", "description": "Revoked.", "status": "revoked"},
        {"id": "old-deprecated", "meeting_id": "m-old-2", "title": "Old Token Flow", "description": "Deprecated.", "status": "deprecated"},
        {"id": "old-active", "meeting_id": "m-old-2", "title": "Active Rate Limits", "description": "Active.", "status": "active"},
    ]

    gemini_payload = {
        "links": [
            {
                "source_decision_id": "new-a",
                "target_decision_id": "old-revoked",
                "relation_type": "amended",
                "explanation": "Revisits timeout topic.",
                "confidence": 0.90,
            },
            {
                "source_decision_id": "new-b",
                "target_decision_id": "old-deprecated",
                "relation_type": "amended",
                "explanation": "Revisits token flow.",
                "confidence": 0.91,
            },
            {
                "source_decision_id": "new-c",
                "target_decision_id": "old-active",
                "relation_type": "amended",
                "explanation": "Refines active limits.",
                "confidence": 0.92,
            },
        ]
    }

    with patch("app.services.processing_pipeline.generate_gemini_content", return_value=json.dumps(gemini_payload)):
        links, status_updates = _detect_cross_meeting_decision_links(
            workspace_id="ws-1",
            meeting_id="meet-new",
            new_decisions=new_decisions,
            prior_decisions=prior_decisions,
        )

    assert len(links) == 3
    assert status_updates == [{"id": "old-active", "status": "amended"}]
    assert not any(u["id"] in ("old-revoked", "old-deprecated") for u in status_updates)


def test_save_meeting_links_persists_links_and_updates_prior_decisions(monkeypatch):
    """save_meeting_links inserts meeting_links rows and applies amended/deprecated updates on prior decisions."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))

    links_chain = _make_chain([])
    decisions_chain = _make_chain([])
    mock_client = MagicMock()
    mock_client.table.side_effect = lambda name: links_chain if name == "meeting_links" else decisions_chain

    links = [
        {
            "id": "lnk-1",
            "workspace_id": "ws-1",
            "source_meeting_id": "meet-2",
            "target_meeting_id": "meet-1",
            "source_decision_id": "dec-2",
            "target_decision_id": "dec-1",
            "relation_type": "superseded",
            "explanation": "Replaced legacy workflow",
            "confidence": 0.91,
        }
    ]
    status_updates = [{"id": "dec-1", "status": "deprecated"}]

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        saved = db_service.save_meeting_links(
            workspace_id="ws-1",
            links=links,
            decision_status_updates=status_updates,
            jwt_token="Bearer real.jwt",
        )

    assert saved is True
    links_chain.insert.assert_called_once_with(links)
    decisions_chain.update.assert_called_once()
    update_arg = decisions_chain.update.call_args[0][0]
    assert update_arg["status"] == "deprecated"
    assert "updated_at" in update_arg


def test_processing_pipeline_executes_linking_stage(monkeypatch):
    """run_processing_pipeline compares extracted decisions with prior workspace decisions and saves links."""
    stages_seen = []
    monkeypatch.setattr(db_service, "update_processing_job", lambda *a, **k: stages_seen.append(k.get("stage")))
    monkeypatch.setattr(db_service, "update_meeting_status", lambda *a, **k: None)
    monkeypatch.setattr(db_service, "save_meeting_intelligence", lambda *a, **k: True)
    monkeypatch.setattr(
        db_service,
        "get_workspace_decisions_for_linking",
        lambda *a, **k: [
            {"id": "old-dec-1", "meeting_id": "meet-0", "title": "Use RabbitMQ Queue", "description": "Use RabbitMQ", "category": "architecture", "status": "active"}
        ],
    )
    saved_links_calls = []
    monkeypatch.setattr(
        db_service,
        "save_meeting_links",
        lambda workspace_id, links, decision_status_updates=None, jwt_token=None: saved_links_calls.append((links, decision_status_updates)) or True,
    )

    with patch(
        "app.services.processing_pipeline._transcribe_media",
        return_value=[{"id": "seg-1", "speaker_label": "Speaker 1", "start_time": 0.0, "end_time": 5.0, "text": "Switch to Kafka"}],
    ), patch(
        "app.services.processing_pipeline._analyze_with_gemini",
        return_value={
            "executive_summary": "Event bus migration",
            "key_points": ["Move to Kafka"],
            "topics": [],
            "keywords": ["kafka"],
            "decisions": [{"title": "Use Kafka Event Bus", "description": "Replace RabbitMQ", "category": "architecture"}],
            "tasks": [],
        },
    ), patch(
        "app.services.processing_pipeline._detect_cross_meeting_decision_links",
        return_value=(
            [
                {
                    "id": "lnk-100",
                    "workspace_id": "ws-1",
                    "source_meeting_id": "meet-1",
                    "target_meeting_id": "meet-0",
                    "source_decision_id": "new-dec-1",
                    "target_decision_id": "old-dec-1",
                    "relation_type": "superseded",
                    "explanation": "Kafka supersedes RabbitMQ",
                    "confidence": 0.93,
                }
            ],
            [{"id": "old-dec-1", "status": "deprecated"}],
        ),
    ), patch("app.services.processing_pipeline.vector_store.index_meeting_chunks"):
        result = run_processing_pipeline(
            meeting_id="meet-1",
            workspace_id="ws-1",
            title="Architecture Sync",
            filename="sample.wav",
            jwt_token="Bearer real.jwt",
            file_bytes=b"fake-wav-bytes",
        )

    assert result["status"] == "completed"
    assert result["links_count"] == 1
    assert "linking" in stages_seen
    assert len(saved_links_calls) == 1
    assert saved_links_calls[0][1] == [{"id": "old-dec-1", "status": "deprecated"}]


# ---------------------------------------------------------------------------
# Feature 2: Complete Meeting Deletion (Storage -> DB -> Vector Cleanup & 404)
# ---------------------------------------------------------------------------

def test_db_delete_meeting_removes_storage_before_db_row(monkeypatch):
    """Storage object MUST be deleted before public.meetings row so Storage DELETE RLS still passes."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)

    call_order = []

    select_chain = _make_chain([
        {"id": "meet-1", "workspace_id": "ws-1", "created_by": "user-1", "media_storage_path": "ws-1/meet-1/rec.wav"}
    ])
    delete_chain = MagicMock()
    delete_chain.delete.return_value = delete_chain
    delete_chain.eq.return_value = delete_chain

    def execute_delete():
        call_order.append("db_delete_meeting")
        r = MagicMock()
        r.data = [{"id": "meet-1"}]
        return r

    delete_chain.execute.side_effect = execute_delete

    def table_side_effect(name):
        assert name == "meetings"
        # First call selects meeting metadata, second call deletes the row
        if "select_done" not in call_order:
            call_order.append("select_done")
            return select_chain
        return delete_chain

    mock_bucket = MagicMock()

    def remove_storage(paths):
        call_order.append(("storage_remove", paths))
        return []

    mock_bucket.remove.side_effect = remove_storage

    mock_client = MagicMock()
    mock_client.table.side_effect = table_side_effect
    mock_client.storage.from_.return_value = mock_bucket

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        result = db_service.delete_meeting("meet-1", "user-1", jwt_token="Bearer real.jwt")

    assert result["deleted"] is True
    assert result["workspace_id"] == "ws-1"
    assert result["storage_deleted"] is True
    assert result["storage_error"] is None
    assert call_order == [
        "select_done",
        ("storage_remove", ["ws-1/meet-1/rec.wav"]),
        "db_delete_meeting",
    ]


def test_db_delete_meeting_detects_storage_failure(monkeypatch):
    """Storage deletion error is captured and reported rather than silently treated as clean."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)

    select_chain = _make_chain([
        {"id": "meet-1", "workspace_id": "ws-1", "created_by": "user-1", "media_storage_path": "ws-1/meet-1/rec.wav"}
    ])
    delete_chain = _make_chain([{"id": "meet-1"}])
    table_calls = {"n": 0}

    def table_side_effect(name):
        table_calls["n"] += 1
        return select_chain if table_calls["n"] == 1 else delete_chain

    mock_bucket = MagicMock()
    mock_bucket.remove.side_effect = RuntimeError("Storage policy denied delete")

    mock_client = MagicMock()
    mock_client.table.side_effect = table_side_effect
    mock_client.storage.from_.return_value = mock_bucket

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        result = db_service.delete_meeting("meet-1", "user-1", jwt_token="Bearer real.jwt")

    assert result["deleted"] is True
    assert result["storage_deleted"] is False
    assert "Storage policy denied delete" in result["storage_error"]


def test_delete_meeting_endpoint_purges_vectors_without_get_meeting_detail(monkeypatch):
    """DELETE /meetings/{id} skips get_meeting_detail(), deletes DB+Storage+ChromaDB, and reports clean status."""
    def forbid_get_detail(**kwargs):
        raise AssertionError("get_meeting_detail() must not be called before deletion")

    monkeypatch.setattr(db_service, "get_meeting_detail", forbid_get_detail)

    deleted_ids = []
    monkeypatch.setattr(
        db_service,
        "delete_meeting",
        lambda meeting_id, user_id, jwt_token=None: deleted_ids.append(meeting_id) or {
            "deleted": True,
            "meeting_id": meeting_id,
            "workspace_id": "ws-1",
            "storage_deleted": True,
            "storage_error": None,
        },
    )

    with patch("app.api.v1.meetings.vector_store.delete_meeting_vectors", return_value=True) as mock_vec_del:
        resp = meetings_api.delete_meeting(
            meeting_id="meet-target",
            current_user={"id": "user-1", "token": "Bearer real.jwt"},
        )

    assert resp.success is True
    assert resp.data["status"] == "deleted"
    assert resp.data["complete_cleanup"] is True
    assert resp.data["storage_deleted"] is True
    assert resp.data["vectors_deleted"] is True
    assert resp.data["warnings"] == []
    assert deleted_ids == ["meet-target"]
    mock_vec_del.assert_called_once_with(workspace_id="ws-1", meeting_id="meet-target")


def test_delete_meeting_endpoint_reports_partial_storage_and_vector_failures(monkeypatch):
    """DELETE /meetings/{id} explicitly reports Storage and ChromaDB failures instead of silent success."""
    monkeypatch.setattr(
        db_service,
        "delete_meeting",
        lambda meeting_id, user_id, jwt_token=None: {
            "deleted": True,
            "meeting_id": meeting_id,
            "workspace_id": "ws-1",
            "storage_deleted": False,
            "storage_error": "Bucket delete 403",
        },
    )

    with patch("app.api.v1.meetings.vector_store.delete_meeting_vectors", return_value=False):
        resp = meetings_api.delete_meeting(
            meeting_id="meet-partial",
            current_user={"id": "user-1", "token": "Bearer real.jwt"},
        )

    assert resp.success is True
    assert resp.data["status"] == "partial_cleanup"
    assert resp.data["complete_cleanup"] is False
    assert resp.data["storage_deleted"] is False
    assert resp.data["vectors_deleted"] is False
    assert len(resp.data["warnings"]) == 2
    assert "Bucket delete 403" in resp.message
    assert "ChromaDB" in resp.message


def test_delete_meeting_missing_returns_404_not_500(monkeypatch):
    """Deleting a non-existent meeting returns HTTP 404 (not HTTP 500)."""
    monkeypatch.setattr(
        db_service,
        "delete_meeting",
        lambda **kwargs: {"deleted": False, "meeting_id": kwargs.get("meeting_id")},
    )

    with pytest.raises(HTTPException) as exc:
        meetings_api.delete_meeting(
            meeting_id="meet-does-not-exist",
            current_user={"id": "user-1", "token": "Bearer real.jwt"},
        )
    assert exc.value.status_code == 404


def test_delete_meeting_unauthorized_returns_403(monkeypatch):
    """Deleting a meeting without admin/creator rights raises HTTP 403 directly inside delete_meeting()."""
    def raise_perm(**kwargs):
        raise PermissionError("Access denied: Only the meeting creator or workspace admins can delete this meeting.")

    monkeypatch.setattr(db_service, "delete_meeting", raise_perm)

    with pytest.raises(HTTPException) as exc:
        meetings_api.delete_meeting(
            meeting_id="meet-other-ws",
            current_user={"id": "outsider", "token": "Bearer outsider.jwt"},
        )
    assert exc.value.status_code == 403
