"""
Comprehensive Unit & Integration Test Suite for Meeting Recording Upload,
Supabase Storage Bucket Operations, Processing Pipeline, and Tenant Isolation.
"""

import sys
import os
import uuid
import io
from fastapi import HTTPException, UploadFile, BackgroundTasks
from unittest.mock import MagicMock, patch, PropertyMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.api.v1.meetings import upload_meeting, router as meetings_router
from app.db.database_service import db_service
from app.services.processing_pipeline import run_processing_pipeline, _transcribe_media, _analyze_with_gemini
from app.db.supabase import get_supabase_client
from app.config import settings

USER1_ID = "11111111-0000-0000-0000-000000000001"
USER1_WS = "00000000-0000-0000-0000-000000000010"

USER2_ID = "22222222-0000-0000-0000-000000000002"
USER2_WS = "99999999-9999-9999-9999-999999999999"


def test_storage_client_authorization_header():
    """Verify that user-scoped Supabase client sets authorization header on storage client."""
    mock_token = "valid.user.bearer_jwt"
    with patch.object(type(settings), "is_supabase_configured", new_callable=PropertyMock, return_value=True):
        with patch("app.db.supabase.create_client") as mock_create_client:
            mock_client = MagicMock()
            mock_client.storage._headers = {}
            mock_create_client.return_value = mock_client

            client = get_supabase_client(jwt_token=mock_token)
            assert client is not None
            assert client.storage._headers.get("authorization") == f"Bearer {mock_token}"
    print("[PASS] 1. get_supabase_client correctly sets user Bearer JWT on storage client")


def test_meeting_upload_unauthorized_workspace_rejected():
    """Verify that a user cannot upload recordings to a workspace they are not a member of."""
    current_user = {
        "id": USER1_ID,
        "email": "user1@enterprise.local",
        "token": "token-user1"
    }
    dummy_file = UploadFile(
        filename="sprint_recording.mp3",
        file=io.BytesIO(b"fake audio bytes"),
        headers={"content-type": "audio/mpeg"}
    )
    bg_tasks = BackgroundTasks()

    # User 1 attempts to upload to User 2's isolated workspace
    try:
        upload_meeting(
            background_tasks=bg_tasks,
            title="Unauthorized Upload Attempt",
            workspace_id=USER2_WS,
            description="Testing cross-workspace protection",
            file=dummy_file,
            current_user=current_user
        )
        assert False, "Expected 403 Forbidden for cross-workspace upload"
    except HTTPException as exc:
        assert exc.status_code == 403
        assert "not authorized" in exc.detail or "Access denied" in exc.detail
    print("[PASS] 2. Meeting upload to unauthorized workspace rejected with 403 Forbidden")


def test_meeting_upload_invalid_file_extension_rejected():
    """Verify that non-media file uploads (e.g. .sh, .exe) are rejected with 400 Bad Request."""
    current_user = {
        "id": USER1_ID,
        "email": "user1@enterprise.local",
        "token": "token-user1"
    }
    dummy_file = UploadFile(
        filename="malicious_script.sh",
        file=io.BytesIO(b"#!/bin/bash\necho bad"),
        headers={"content-type": "application/x-sh"}
    )
    bg_tasks = BackgroundTasks()

    try:
        upload_meeting(
            background_tasks=bg_tasks,
            title="Malicious Script Test",
            workspace_id=USER1_WS,
            description="Testing file extension guard",
            file=dummy_file,
            current_user=current_user
        )
        assert False, "Expected 400 Bad Request for unsupported file extension"
    except HTTPException as exc:
        assert exc.status_code == 400
        assert "Unsupported file type" in exc.detail
    print("[PASS] 3. Meeting upload with invalid file extension rejected with 400 Bad Request")


def test_meeting_upload_empty_file_rejected():
    """Verify that uploading an empty 0-byte file is rejected with 400 Bad Request."""
    current_user = {
        "id": USER1_ID,
        "email": "user1@enterprise.local",
        "token": "token-user1"
    }
    empty_file = UploadFile(
        filename="empty.mp3",
        file=io.BytesIO(b""),
        headers={"content-type": "audio/mpeg"}
    )
    bg_tasks = BackgroundTasks()

    try:
        upload_meeting(
            background_tasks=bg_tasks,
            title="Empty File Test",
            workspace_id=USER1_WS,
            description="Testing 0-byte guard",
            file=empty_file,
            current_user=current_user
        )
        assert False, "Expected 400 Bad Request for empty file"
    except HTTPException as exc:
        assert exc.status_code == 400
        assert "empty" in exc.detail.lower()
    print("[PASS] 4. Meeting upload with empty 0-byte file rejected with 400 Bad Request")


def test_meeting_upload_success_and_storage_pathing():
    """Verify successful upload, database record creation, and storage path format."""
    current_user = {
        "id": USER1_ID,
        "email": "user1@enterprise.local",
        "token": "token-user1"
    }
    audio_data = b"ID3v2_mock_audio_sample_bytes_12345"
    valid_file = UploadFile(
        filename="sprint_planning.mp3",
        file=io.BytesIO(audio_data),
        headers={"content-type": "audio/mpeg"}
    )
    bg_tasks = BackgroundTasks()

    res = upload_meeting(
        background_tasks=bg_tasks,
        title="Sprint 7 Planning & Architecture",
        workspace_id=USER1_WS,
        description="Core architecture planning notes",
        file=valid_file,
        current_user=current_user
    )

    assert res.success is True
    data = res.data
    assert "meeting" in data
    assert "job_id" in data
    assert data["status"] == "processing"

    meeting = data["meeting"]
    meeting_id = meeting["id"]
    expected_storage_path = f"{USER1_WS}/{meeting_id}/sprint_planning.mp3"

    assert meeting["workspace_id"] == USER1_WS
    assert meeting["media_storage_path"] == expected_storage_path
    assert meeting["media_filename"] == "sprint_planning.mp3"
    assert meeting["media_file_size"] == len(audio_data)
    assert meeting["media_mime_type"] == "audio/mpeg"

    # Verify storage file was saved in storage bucket store
    assert expected_storage_path in db_service.storage_files
    assert db_service.storage_files[expected_storage_path] == audio_data

    print(f"[PASS] 5. Meeting upload created meeting {meeting_id} with storage path {expected_storage_path}")
    return meeting_id


def test_whisper_unavailable_fails_meeting():
    """Verify that when faster-whisper is not installed or model fails, meeting is marked failed with clear error (zero mock fallback)."""
    meeting_id = str(uuid.uuid4())
    db_service.create_meeting_upload(
        meeting_id=meeting_id,
        workspace_id=USER1_WS,
        created_by=USER1_ID,
        title="Whisper Engine Availability Test",
        filename="test.mp3",
        file_size=1024,
        mime_type="audio/mpeg",
        storage_path=f"{USER1_WS}/{meeting_id}/test.mp3",
        file_bytes=b"dummy audio"
    )

    # When faster-whisper is not installed, pipeline must transition meeting and job to 'failed'
    result = run_processing_pipeline(
        meeting_id=meeting_id,
        workspace_id=USER1_WS,
        title="Whisper Engine Availability Test",
        filename="test.mp3",
        file_bytes=b"dummy audio"
    )

    assert result["status"] == "failed"
    assert "faster-whisper" in result["error"] or "Speech-to-Text" in result["error"] or "Whisper" in result["error"]
    assert db_service.meetings[meeting_id]["status"] == "failed"

    job = next(j for j in db_service.processing_jobs.values() if j.get("meeting_id") == meeting_id)
    assert job["current_stage"] == "failed"
    assert "faster-whisper" in job["status_message"] or "Whisper" in job["status_message"]

    print("[PASS] 6. Unavailable Whisper engine marks meeting status as Failed without mock fallback")


def test_processing_pipeline_real_engine_execution():
    """Verify that run_processing_pipeline with real engine output format extracts intelligence and updates statuses to completed."""
    meeting_id = str(uuid.uuid4())
    # Create initial uploaded meeting
    upload_res = db_service.create_meeting_upload(
        meeting_id=meeting_id,
        workspace_id=USER1_WS,
        created_by=USER1_ID,
        title="Sprint 7 Architecture Review",
        filename="recording.mp3",
        file_size=1024,
        mime_type="audio/mpeg",
        storage_path=f"{USER1_WS}/{meeting_id}/recording.mp3",
        file_bytes=b"dummy bytes",
        description="Testing processing pipeline"
    )

    mock_segments = [
        {"id": str(uuid.uuid4()), "segment_index": 0, "speaker_label": "Speaker 1", "start_time": 0.0, "end_time": 10.0, "text": "Welcome to sprint architecture review.", "confidence": 0.95},
        {"id": str(uuid.uuid4()), "segment_index": 1, "speaker_label": "Speaker 2", "start_time": 10.0, "end_time": 25.0, "text": "We decided to enforce workspace-scoped storage pathing.", "confidence": 0.95},
        {"id": str(uuid.uuid4()), "segment_index": 2, "speaker_label": "Speaker 1", "start_time": 25.0, "end_time": 40.0, "text": "I will verify storage bucket RLS policies by Friday.", "confidence": 0.95}
    ]

    mock_gemini_analysis = {
        "executive_summary": "Architecture review for Sprint 7 focusing on storage policies and tenant isolation.",
        "key_points": [
            "Evaluated Supabase Storage bucket security policies",
            "Confirmed workspace scoping for meeting uploads"
        ],
        "topics": [{"topic": "Storage Security", "summary": "Tenant isolation verification"}],
        "keywords": ["Storage", "Security", "Architecture"],
        "decisions": [
            {
                "title": "Enforce workspace-scoped storage pathing",
                "description": "All uploads must reside in meeting-recordings/{workspace_id}/{meeting_id}/{filename}.",
                "category": "security",
                "quote_text": "We decided to enforce workspace-scoped storage pathing.",
                "timestamp": 10.0
            }
        ],
        "tasks": [
            {
                "title": "Verify storage bucket RLS policies",
                "description": "Ensure only authorized workspace members can write to meeting-recordings bucket.",
                "assigned_to_name": "Speaker 1",
                "due_date": "2026-11-20",
                "priority": "high",
                "quote_text": "I will verify storage bucket RLS policies by Friday.",
                "timestamp": 25.0
            }
        ]
    }

    # Execute pipeline with Whisper transcription and Gemini analysis
    with patch("app.services.processing_pipeline._transcribe_media", return_value=mock_segments):
        with patch("app.services.processing_pipeline._analyze_with_gemini", return_value=mock_gemini_analysis):
            result = run_processing_pipeline(
                meeting_id=meeting_id,
                workspace_id=USER1_WS,
                title="Sprint 7 Architecture Review",
                filename="recording.mp3",
                file_bytes=b"valid audio bytes"
            )

    assert result["status"] == "completed"
    assert result["segments_count"] == 3
    assert result["decisions_count"] == 1
    assert result["tasks_count"] == 1

    # Verify meeting status in DB
    meeting = db_service.meetings[meeting_id]
    assert meeting["status"] == "completed"
    assert meeting["duration_seconds"] > 0

    # Verify processing job stage in DB
    job = next(j for j in db_service.processing_jobs.values() if j.get("meeting_id") == meeting_id)
    assert job["current_stage"] == "completed"
    assert job["progress_percent"] == 100
    assert "successfully" in job["status_message"]

    # Verify detail retrieval includes processing_job for frontend polling
    detail = db_service.get_meeting_detail(meeting_id, USER1_ID)
    assert detail["status"] == "completed"
    assert "processing_job" in detail
    assert detail["processing_job"]["current_stage"] == "completed"
    assert len(detail["transcript"]) == 3
    assert detail["summary"] is not None
    assert "Architecture review for Sprint 7" in detail["summary"]["executive_summary"]
    assert len(detail["decisions"]) == 1
    assert detail["decisions"][0]["title"] == "Enforce workspace-scoped storage pathing"
    assert len(detail["tasks"]) == 1
    assert detail["tasks"][0]["title"] == "Verify storage bucket RLS policies"

    print(f"[PASS] 7. Pipeline execution with Whisper & Gemini completed: extracted {len(detail['decisions'])} decisions, {len(detail['tasks'])} tasks")


def test_gemini_unconfigured_fails_meeting():
    """Verify that if GEMINI_API_KEY is not configured or Gemini fails, meeting is marked failed with error (zero mock analysis)."""
    meeting_id = str(uuid.uuid4())
    db_service.create_meeting_upload(
        meeting_id=meeting_id,
        workspace_id=USER1_WS,
        created_by=USER1_ID,
        title="Gemini Error Handling Test",
        filename="test.mp3",
        file_size=512,
        mime_type="audio/mpeg",
        storage_path=f"{USER1_WS}/{meeting_id}/test.mp3",
        file_bytes=b"audio bytes"
    )

    mock_segments = [
        {"id": str(uuid.uuid4()), "segment_index": 0, "speaker_label": "Speaker 1", "start_time": 0.0, "end_time": 10.0, "text": "Discussion text.", "confidence": 0.95}
    ]

    with patch("app.services.processing_pipeline._transcribe_media", return_value=mock_segments):
        with patch.object(type(settings), "is_gemini_configured", new_callable=PropertyMock, return_value=False):
            result = run_processing_pipeline(
                meeting_id=meeting_id,
                workspace_id=USER1_WS,
                title="Gemini Error Handling Test",
                filename="test.mp3",
                file_bytes=b"audio bytes"
            )

    assert result["status"] == "failed"
    assert "GEMINI_API_KEY" in result["error"]
    assert db_service.meetings[meeting_id]["status"] == "failed"

    job = next(j for j in db_service.processing_jobs.values() if j.get("meeting_id") == meeting_id)
    assert job["current_stage"] == "failed"
    assert "GEMINI_API_KEY" in job["status_message"]

    print("[PASS] 8. Unconfigured or failing Gemini analysis marks meeting as Failed without mock fallback")


def test_workspace_analytics_metrics():
    """Verify that workspace analytics calculates real totals and enforces workspace isolation."""
    analytics = db_service.get_workspace_analytics(
        workspace_id=USER1_WS,
        user_id=USER1_ID
    )

    assert analytics["total_meetings"] >= 1
    assert analytics["total_hours"] >= 0.0
    assert analytics["total_tasks"] >= 1
    assert "tasks_by_status" in analytics
    assert "decisions_tracked" in analytics

    # Unauthorized cross-workspace access check
    try:
        db_service.get_workspace_analytics(
            workspace_id=USER2_WS,
            user_id=USER1_ID
        )
        assert False, "Expected PermissionError for cross-workspace analytics"
    except PermissionError:
        pass

    print("[PASS] 9. Workspace analytics calculated accurately with strict isolation")


if __name__ == "__main__":
    print("=== RUNNING MEETING UPLOAD & PIPELINE TEST SUITE ===")
    test_storage_client_authorization_header()
    test_meeting_upload_unauthorized_workspace_rejected()
    test_meeting_upload_invalid_file_extension_rejected()
    test_meeting_upload_empty_file_rejected()
    test_meeting_upload_success_and_storage_pathing()
    test_whisper_unavailable_fails_meeting()
    test_processing_pipeline_real_engine_execution()
    test_gemini_unconfigured_fails_meeting()
    test_workspace_analytics_metrics()
    print("=== ALL 9 MEETING UPLOAD & PIPELINE TESTS PASSED ===")
