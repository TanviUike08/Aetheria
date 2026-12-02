"""
Targeted Verification Suite for Phase 3C Step 2:
Citation Timestamp Deep-Linking Metadata & Backward Compatibility
"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.api.v1 import assistant as assistant_api
from app.config import settings
from app.schemas.assistant import (
    AssistantQueryRequest,
    AssistantConversationItem,
    CitationItem,
)


def test_citation_item_backward_compatibility_with_saved_history():
    """Previously saved assistant_conversations rows lacking segment_id/end_time deserialize cleanly."""
    legacy_row = {
        "id": "conv-legacy-1",
        "workspace_id": "ws-1",
        "user_id": "user-1",
        "meeting_id": None,
        "query": "What is the main purpose?",
        "response": "Onboarding overview.",
        "citations": [
            {
                "meeting_id": "meet-1",
                "meeting_title": "Kickoff",
                "meeting_date": "2026-11-30",
                "timestamp": 14.25,
                "quote": "We will focus on onboarding.",
                "speaker": "Speaker 1",
            }
        ],
        "created_at": "2026-11-30T10:00:00Z",
    }

    parsed = AssistantConversationItem(**legacy_row)
    assert len(parsed.citations) == 1
    assert parsed.citations[0].timestamp == 14.25
    assert parsed.citations[0].segment_id is None
    assert parsed.citations[0].end_time is None


def test_query_assistant_populates_optional_segment_metadata_and_sanitizes_timestamps(monkeypatch):
    """query_assistant includes chunk_id/end_time when available and clamps invalid start_time safely."""
    monkeypatch.setattr(assistant_api, "verify_workspace_membership", lambda **k: "ws-1")
    monkeypatch.setattr(type(settings), "is_gemini_configured", property(lambda self: False))
    monkeypatch.setattr(
        assistant_api.db_service,
        "save_assistant_conversation",
        lambda **kwargs: {"id": "conv-1", **kwargs},
    )
    monkeypatch.setattr(
        assistant_api.vector_store,
        "query_workspace",
        lambda **k: [
            {
                "chunk_id": "seg-uuid-101",
                "meeting_id": "meet-1",
                "meeting_title": "Architecture Sync",
                "meeting_date": "2026-12-01T10:00:00Z",
                "start_time": 42.5,
                "end_time": 49.0,
                "text": "Let us switch cache keys to UUID.",
                "speaker": "Speaker 1",
            },
            {
                "chunk_id": None,
                "meeting_id": "meet-1",
                "meeting_title": "Architecture Sync",
                "meeting_date": "2026-12-01T10:00:00Z",
                "start_time": -5,
                "end_time": None,
                "text": "Fallback segment with negative timestamp.",
                "speaker": "Speaker 2",
            },
        ],
    )

    resp = assistant_api.query_assistant(
        request=AssistantQueryRequest(workspace_id="ws-1", question="What was decided about cache keys?"),
        current_user={"id": "user-1", "email": "u1@example.com", "token": "Bearer test.jwt"},
    )

    assert resp.success is True
    assert len(resp.data.citations) == 2

    first = resp.data.citations[0]
    assert isinstance(first, CitationItem)
    assert first.segment_id == "seg-uuid-101"
    assert first.timestamp == 42.5
    assert first.end_time == 49.0

    second = resp.data.citations[1]
    assert second.segment_id is None
    assert second.timestamp == 0.0
    assert second.end_time is None
