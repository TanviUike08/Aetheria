"""
Targeted Verification Suite for Priority 1 Fixes:
1. Signed Supabase Storage URLs in get_meeting_detail and GET /meetings/{id}/media (plus missing storage graceful handling)
2. AI Assistant google-genai SDK integration & real meeting title/date citation metadata
3. Task due_date sanitization and TaskUpdate validation with null due_date
"""

import sys
import os
from unittest.mock import MagicMock, patch, PropertyMock
import pytest
from fastapi import HTTPException

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.config import settings
from app.db.database_service import db_service
from app.api.v1 import meetings as meetings_api
from app.api.v1 import assistant as assistant_api
from app.schemas.assistant import AssistantQueryRequest
from app.schemas.task import TaskUpdate
from app.services.processing_pipeline import _sanitize_due_date, generate_gemini_content
from app.memory_engine.vector_store import VectorStoreManager


def _make_table_chain(data):
    chain = MagicMock()
    chain.select.return_value = chain
    chain.eq.return_value = chain
    chain.order.return_value = chain
    res = MagicMock()
    res.data = data
    chain.execute.return_value = res
    return chain


def test_get_meeting_detail_returns_signed_media_url(monkeypatch):
    """Verify get_meeting_detail generates a signed storage URL using user-scoped Supabase client."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)

    meeting_row = {
        "id": "meet-123",
        "workspace_id": "ws-123",
        "title": "Sprint Review",
        "media_storage_path": "ws-123/meet-123/audio.wav",
        "media_filename": "audio.wav",
        "media_mime_type": "audio/wav",
        "status": "completed",
    }

    mock_client = MagicMock()
    table_map = {
        "meetings": _make_table_chain([meeting_row]),
        "transcript_segments": _make_table_chain([]),
        "meeting_summaries": _make_table_chain([]),
        "decisions": _make_table_chain([]),
        "tasks": _make_table_chain([]),
        "processing_jobs": _make_table_chain([]),
    }
    mock_client.table.side_effect = lambda name: table_map[name]

    mock_bucket = MagicMock()
    mock_bucket.create_signed_url.return_value = {
        "signedURL": "https://example.supabase.co/storage/v1/object/sign/meeting-recordings/ws-123/meet-123/audio.wav?token=signed123"
    }
    mock_client.storage.from_.return_value = mock_bucket

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        detail = db_service.get_meeting_detail("meet-123", "user-1", jwt_token="Bearer real.jwt.tok")

    assert detail["media_url"].startswith("https://example.supabase.co/storage/v1/object/sign/")
    mock_client.storage.from_.assert_called_with(settings.SUPA_STORAGE_BUCKET or "meeting-recordings")
    mock_bucket.create_signed_url.assert_called_once_with("ws-123/meet-123/audio.wav", 3600)


def test_get_meeting_detail_handles_missing_storage_object_gracefully(monkeypatch):
    """Verify missing audio files in storage do not break get_meeting_detail."""
    monkeypatch.setattr(type(settings), "is_supabase_configured", property(lambda self: True))
    monkeypatch.setattr(db_service, "is_workspace_member", lambda *a, **k: True)

    meeting_row = {
        "id": "meet-missing-audio",
        "workspace_id": "ws-123",
        "title": "Audio Removed Meeting",
        "media_storage_path": "ws-123/meet-missing-audio/missing.wav",
        "status": "completed",
    }

    mock_client = MagicMock()
    table_map = {
        "meetings": _make_table_chain([meeting_row]),
        "transcript_segments": _make_table_chain([{"id": "seg-1", "text": "Hello team"}]),
        "meeting_summaries": _make_table_chain([]),
        "decisions": _make_table_chain([]),
        "tasks": _make_table_chain([]),
        "processing_jobs": _make_table_chain([]),
    }
    mock_client.table.side_effect = lambda name: table_map[name]

    mock_bucket = MagicMock()
    mock_bucket.create_signed_url.side_effect = RuntimeError("Object not found")
    mock_client.storage.from_.return_value = mock_bucket

    with patch("app.db.database_service.get_supabase_client", return_value=mock_client):
        detail = db_service.get_meeting_detail("meet-missing-audio", "user-1", jwt_token="Bearer real.jwt.tok")

    assert detail["media_url"] is None
    assert len(detail["transcript"]) == 1


def test_meeting_media_endpoint_authorization_and_response(monkeypatch):
    """Verify GET /meetings/{id}/media returns signed URL for authorized users and 403/404 otherwise."""
    monkeypatch.setattr(
        db_service,
        "get_meeting_media_url",
        lambda **kwargs: {
            "meeting_id": kwargs["meeting_id"],
            "media_url": "https://signed.example.com/audio.wav",
            "media_filename": "audio.wav",
            "media_mime_type": "audio/wav",
            "expires_in": kwargs["expires_in"],
        },
    )
    res = meetings_api.get_meeting_media_url(
        meeting_id="meet-1",
        expires_in=1800,
        current_user={"id": "user-1", "token": "Bearer real.jwt"},
    )
    assert res.success is True
    assert res.data["media_url"] == "https://signed.example.com/audio.wav"
    assert res.data["expires_in"] == 1800

    # 403 on unauthorized workspace
    def _deny(**kwargs):
        raise PermissionError("Access denied")

    monkeypatch.setattr(db_service, "get_meeting_media_url", _deny)
    with pytest.raises(HTTPException) as exc_403:
        meetings_api.get_meeting_media_url(
            meeting_id="meet-other",
            expires_in=3600,
            current_user={"id": "user-1", "token": "Bearer real.jwt"},
        )
    assert exc_403.value.status_code == 403

    # 404 on missing meeting
    def _not_found(**kwargs):
        raise KeyError("Meeting not found")

    monkeypatch.setattr(db_service, "get_meeting_media_url", _not_found)
    with pytest.raises(HTTPException) as exc_404:
        meetings_api.get_meeting_media_url(
            meeting_id="meet-404",
            expires_in=3600,
            current_user={"id": "user-1", "token": "Bearer real.jwt"},
        )
    assert exc_404.value.status_code == 404


def test_assistant_uses_genai_sdk_and_real_citation_metadata(monkeypatch):
    """
    Verify assistant.query_assistant:
    1. Uses google-genai SDK helper (generate_gemini_content)
    2. Enriches citations from DB meetings when chunks lack meeting_title/meeting_date
    """
    monkeypatch.setattr(assistant_api, "verify_workspace_membership", lambda **k: "ws-1")
    monkeypatch.setattr(type(settings), "is_gemini_configured", property(lambda self: True))

    # Simulate an older ChromaDB chunk missing meeting_title and meeting_date, plus a chunk with metadata
    monkeypatch.setattr(
        assistant_api.vector_store,
        "query_workspace",
        lambda **k: [
            {
                "chunk_id": "c1",
                "meeting_id": "m-old",
                "meeting_title": "",
                "meeting_date": "",
                "start_time": 12.5,
                "text": "We agreed to ship the release on Wednesday.",
                "speaker": "Speaker 1",
            },
            {
                "chunk_id": "c2",
                "meeting_id": "m-new",
                "meeting_title": "Architecture Sync",
                "meeting_date": "2026-12-01T10:00:00+00:00",
                "start_time": 30.0,
                "text": "PostgreSQL RLS protects tenant boundaries.",
                "speaker": "Speaker 2",
            },
        ],
    )
    monkeypatch.setattr(
        assistant_api.db_service,
        "get_meetings",
        lambda **k: [
            {"id": "m-old", "title": "Release Planning Call", "meeting_date": "2026-11-28T09:15:00Z"}
        ],
    )

    captured_prompts = []

    def _mock_generate(prompt, response_mime_type=None):
        captured_prompts.append(prompt)
        return "The team agreed to ship on Wednesday and rely on PostgreSQL RLS."

    monkeypatch.setattr(assistant_api, "generate_gemini_content", _mock_generate)

    res = assistant_api.query_assistant(
        AssistantQueryRequest(workspace_id="ws-1", question="When is the release?"),
        current_user={"id": "u-1", "token": "Bearer real.jwt"},
    )

    assert res.success is True
    assert res.data.has_evidence is True
    assert "PostgreSQL RLS" in res.data.answer
    assert len(res.data.citations) == 2
    assert res.data.citations[0].meeting_title == "Release Planning Call"
    assert res.data.citations[0].meeting_date == "2026-11-28"
    assert res.data.citations[1].meeting_title == "Architecture Sync"
    assert res.data.citations[1].meeting_date == "2026-12-01"
    assert len(captured_prompts) == 1
    assert "Release Planning Call" in captured_prompts[0]


def test_assistant_handles_gemini_failure_gracefully(monkeypatch):
    """Verify assistant degrades gracefully to evidence summary if Gemini SDK raises an error."""
    monkeypatch.setattr(assistant_api, "verify_workspace_membership", lambda **k: "ws-1")
    monkeypatch.setattr(type(settings), "is_gemini_configured", property(lambda self: True))
    monkeypatch.setattr(
        assistant_api.vector_store,
        "query_workspace",
        lambda **k: [
            {
                "chunk_id": "c1",
                "meeting_id": "m-1",
                "meeting_title": "Q4 Review",
                "meeting_date": "2026-12-01",
                "start_time": 5.0,
                "text": "Budget approved for cloud storage.",
                "speaker": "Speaker 1",
            }
        ],
    )
    monkeypatch.setattr(
        assistant_api,
        "generate_gemini_content",
        MagicMock(side_effect=RuntimeError("Gemini 503 UNAVAILABLE")),
    )

    res = assistant_api.query_assistant(
        AssistantQueryRequest(workspace_id="ws-1", question="Was budget approved?"),
        current_user={"id": "u-1", "token": "Bearer real.jwt"},
    )

    assert res.success is True
    assert res.data.has_evidence is True
    assert "Q4 Review" in res.data.answer
    assert "Budget approved for cloud storage." in res.data.answer


def test_vector_store_indexes_meeting_metadata():
    """Verify VectorStoreManager stores meeting_title and meeting_date in chunk metadata."""
    mgr = VectorStoreManager.__new__(VectorStoreManager)
    mgr.collection = MagicMock()

    ok = mgr.index_meeting_chunks(
        workspace_id="ws-99",
        meeting_id="meet-99",
        chunks=[
            {
                "id": "seg-1",
                "text": "Hello world",
                "start_time": 0.0,
                "end_time": 2.5,
                "speaker": "Alex",
                "meeting_title": "Design Sync",
                "meeting_date": "2026-12-01T12:00:00Z",
            }
        ],
    )

    assert ok is True
    mgr.collection.upsert.assert_called_once()
    kwargs = mgr.collection.upsert.call_args.kwargs
    assert kwargs["metadatas"][0]["meeting_title"] == "Design Sync"
    assert kwargs["metadatas"][0]["meeting_date"] == "2026-12-01T12:00:00Z"


def test_sanitize_due_date_and_task_update_schema():
    """Verify non-ISO/empty task due dates become None instead of fake dates or Postgres errors."""
    assert _sanitize_due_date("2026-12-15") == "2026-12-15"
    assert _sanitize_due_date("2026-12-15T10:00:00Z") == "2026-12-15"
    assert _sanitize_due_date(None) is None
    assert _sanitize_due_date("") is None
    assert _sanitize_due_date("TBD") is None
    assert _sanitize_due_date("Next Friday") is None
    assert _sanitize_due_date("null") is None

    # TaskUpdate schema must accept null due_date when user clears deadline during verification
    payload = TaskUpdate(title="Verify API", due_date=None, is_confirmed=True)
    assert payload.due_date is None
    assert payload.is_confirmed is True
