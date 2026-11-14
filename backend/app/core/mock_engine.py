"""
Mock & Development Data Engine
Provides deterministic, high-fidelity data matching our exact database schema.
Used when external services (Supabase, Gemini API) are in local demo mode.
"""

from typing import List, Dict, Any
from datetime import datetime, timezone

DEMO_USER = {
    "id": "00000000-0000-0000-0000-000000000001",
    "email": "alex.chen@intelligentmeeting.local",
    "full_name": "Alex Chen",
    "avatar_url": "https://api.dicebear.com/7.x/avataaars/svg?seed=Alex",
    "role": "owner"
}

DEMO_WORKSPACES = [
    {
        "id": "00000000-0000-0000-0000-000000000010",
        "name": "Cloud Platform Squad",
        "slug": "cloud-platform-squad",
        "owner_id": DEMO_USER["id"],
        "role": "owner",
        "member_count": 5
    },
    {
        "id": "00000000-0000-0000-0000-000000000020",
        "name": "AI Research Lab",
        "slug": "ai-research-lab",
        "owner_id": DEMO_USER["id"],
        "role": "member",
        "member_count": 3
    }
]

DEMO_MEETINGS = [
    {
        "id": "11111111-1111-1111-1111-111111111111",
        "workspace_id": "00000000-0000-0000-0000-000000000010",
        "title": "Sprint 4: Architecture & Auth Strategy",
        "description": "Planning system architecture, authentication provider, and database schema.",
        "meeting_date": "2026-11-10T10:00:00Z",
        "duration_seconds": 1820,
        "media_storage_path": "00000000-0000-0000-0000-000000000010/11111111-1111-1111-1111-111111111111/recording.mp3",
        "media_filename": "architecture_sync.mp3",
        "media_file_size": 24159190,
        "media_mime_type": "audio/mp3",
        "status": "completed",
        "created_by": DEMO_USER["id"]
    },
    {
        "id": "22222222-2222-2222-2222-222222222222",
        "workspace_id": "00000000-0000-0000-0000-000000000010",
        "title": "Sprint 5: Meeting Memory Engine & Review",
        "description": "Progress check on login module, ChromaDB vector search, and decision traceability.",
        "meeting_date": "2026-11-14T14:30:00Z",
        "duration_seconds": 2140,
        "media_storage_path": "00000000-0000-0000-0000-000000000010/22222222-2222-2222-2222-222222222222/review.mp3",
        "media_filename": "sprint5_review.mp3",
        "media_file_size": 29841200,
        "media_mime_type": "audio/mp3",
        "status": "completed",
        "created_by": DEMO_USER["id"]
    }
]

DEMO_TRANSCRIPTS = {
    "22222222-2222-2222-2222-222222222222": [
        {
            "id": "seg-001",
            "meeting_id": "22222222-2222-2222-2222-222222222222",
            "segment_index": 1,
            "speaker_label": "Alex Chen",
            "start_time": 0.0,
            "end_time": 8.4,
            "text": "Welcome everyone to our Sprint 5 review. Today we need to check on the login module Rahul took last Monday, and then discuss ChromaDB.",
            "confidence": 0.98
        },
        {
            "id": "seg-002",
            "meeting_id": "22222222-2222-2222-2222-222222222222",
            "segment_index": 2,
            "speaker_label": "Rahul Sharma",
            "start_time": 9.0,
            "end_time": 18.5,
            "text": "Thanks Alex. On Monday we decided to use Ory Kratos, but after testing Supabase Auth, we amended that decision because Supabase provides out-of-the-box RLS.",
            "confidence": 0.97
        },
        {
            "id": "seg-003",
            "meeting_id": "22222222-2222-2222-2222-222222222222",
            "segment_index": 3,
            "speaker_label": "Elena Rostova",
            "start_time": 19.1,
            "end_time": 27.8,
            "text": "That makes sense. I can wire the frontend AuthContext to Supabase by tomorrow evening.",
            "confidence": 0.99
        },
        {
            "id": "seg-004",
            "meeting_id": "22222222-2222-2222-2222-222222222222",
            "segment_index": 4,
            "speaker_label": "Alex Chen",
            "start_time": 28.2,
            "end_time": 38.0,
            "text": "Great! So let's record that decision: Supabase Auth is confirmed. And Elena owns the frontend integration with a deadline of tomorrow.",
            "confidence": 0.96
        }
    ]
}

DEMO_SUMMARIES = {
    "22222222-2222-2222-2222-222222222222": {
        "meeting_id": "22222222-2222-2222-2222-222222222222",
        "executive_summary": "The team reviewed Sprint 5 progress, officially amended the prior decision regarding authentication by adopting Supabase Auth with Row Level Security, and assigned frontend integration to Elena.",
        "key_points": [
            "Amended previous Monday's decision from Ory Kratos to Supabase Auth.",
            "Confirmed Supabase RLS satisfies all multi-tenancy requirements.",
            "Elena assigned frontend AuthContext wiring due tomorrow evening."
        ],
        "topics": [
            {"topic": "Authentication Architecture", "start_time": 0.0, "end_time": 18.5, "summary": "Revisited authentication provider selection."},
            {"topic": "Frontend Integration", "start_time": 19.1, "end_time": 38.0, "summary": "Assigned Supabase client integration to Elena."}
        ],
        "keywords": ["Supabase Auth", "Row Level Security", "Sprint 5", "Frontend AuthContext"],
        "model_version": "gemini-1.5-flash"
    }
}

DEMO_DECISIONS = [
    {
        "id": "dec-101",
        "meeting_id": "11111111-1111-1111-1111-111111111111",
        "title": "Use Ory Kratos for Auth (Historical)",
        "description": "Initial decision made on Monday to evaluate self-hosted Ory Kratos.",
        "category": "Architecture",
        "evidence_timestamp": 124.0,
        "quote_text": "Let's start by testing Ory Kratos for our identity management.",
        "status": "amended",
        "is_confirmed": True
    },
    {
        "id": "dec-102",
        "meeting_id": "22222222-2222-2222-2222-222222222222",
        "title": "Adopt Supabase Auth & Row Level Security",
        "description": "Supabase Auth was adopted to simplify token handling and native RLS multi-tenancy.",
        "category": "Architecture",
        "evidence_segment_id": "seg-002",
        "evidence_timestamp": 9.0,
        "quote_text": "We decided to use Ory Kratos, but after testing Supabase Auth, we amended that decision because Supabase provides out-of-the-box RLS.",
        "status": "active",
        "is_confirmed": True
    }
]

DEMO_TASKS = [
    {
        "id": "task-201",
        "meeting_id": "22222222-2222-2222-2222-222222222222",
        "title": "Wire frontend AuthContext to Supabase",
        "description": "Connect React AuthContext to Supabase JS client and session listeners.",
        "assigned_to_name": "Elena Rostova",
        "due_date": "2026-11-15",
        "priority": "high",
        "status": "in_progress",
        "is_confirmed": True,
        "evidence_segment_id": "seg-003",
        "evidence_timestamp": 19.1,
        "quote_text": "I can wire the frontend AuthContext to Supabase by tomorrow evening."
    },
    {
        "id": "task-202",
        "meeting_id": "22222222-2222-2222-2222-222222222222",
        "title": "Configure ChromaDB persistent workspace collection",
        "description": "Set up ChromaDB client with workspace metadata filtering.",
        "assigned_to_name": "Rahul Sharma",
        "due_date": "2026-11-17",
        "priority": "medium",
        "status": "pending",
        "is_confirmed": False, # Needs human verification
        "evidence_segment_id": "seg-001",
        "evidence_timestamp": 5.0,
        "quote_text": "Rahul will take a look at ChromaDB vector isolation."
    }
]

DEMO_MEETING_LINKS = [
    {
        "id": "link-301",
        "workspace_id": "00000000-0000-0000-0000-000000000010",
        "source_meeting_id": "22222222-2222-2222-2222-222222222222",
        "target_meeting_id": "11111111-1111-1111-1111-111111111111",
        "source_decision_id": "dec-102",
        "target_decision_id": "dec-101",
        "relation_type": "amended",
        "explanation": "Decision dec-101 (Ory Kratos) was replaced by dec-102 (Supabase Auth) due to built-in Row Level Security support.",
        "confidence": 0.98
    }
]

DEMO_ANALYTICS = {
    "total_meetings": 2,
    "total_hours": 1.1,
    "total_tasks": 2,
    "tasks_by_status": {
        "pending": 1,
        "in_progress": 1,
        "completed": 0,
        "blocked": 0,
        "cancelled": 0
    },
    "decisions_tracked": 2,
    "links_discovered": 1,
    "meeting_durations": [
        {"title": "Sprint 4 Sync", "date": "10 Nov", "duration_minutes": 30.3},
        {"title": "Sprint 5 Review", "date": "14 Nov", "duration_minutes": 35.6}
    ],
    "top_topics": [
        {"topic": "Authentication", "count": 2},
        {"topic": "Vector Store & RAG", "count": 2},
        {"topic": "Frontend UI", "count": 1}
    ]
}
