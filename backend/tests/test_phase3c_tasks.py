"""
Targeted Verification Suite for Phase 3C Step 3: Task Management CRUD & Security
- Schema validation (TaskCreate / TaskUpdate)
- POST /api/v1/tasks, GET /api/v1/tasks (with meeting_id + status), PATCH /api/v1/tasks/{id}, DELETE /api/v1/tasks/{id}
- Role authorization (owner/admin/member/guest + meeting creator delete rule)
- Explicit due_date=None clearing, empty PATCH 400 rejection, 404 empty PostgREST safety (no IndexError)
- Preservation of AI-extracted evidence metadata (quote_text, evidence_timestamp, evidence_segment_id, is_confirmed)
- Strict user JWT propagation (never service-role bypass) & OpenAPI contract check
"""

import os
import sys
import uuid
from datetime import date
from unittest.mock import MagicMock, patch
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.main import app
from app.config import settings
from app.db.database_service import DatabaseService
from app.api.v1 import tasks as tasks_api
from app.schemas.task import TaskCreate, TaskUpdate


def _make_chain(data=None):
    chain = MagicMock()
    chain.select.return_value = chain
    chain.eq.return_value = chain
    chain.insert.return_value = chain
    chain.update.return_value = chain
    chain.delete.return_value = chain
    res = MagicMock()
    res.data = data if data is not None else []
    chain.execute.return_value = res
    return chain


def _seed_local_db():
    db = DatabaseService()
    ws_id = "ws-task-test"
    owner_id = "user-owner"
    member_creator_id = "user-member-creator"
    other_member_id = "user-member-other"
    guest_id = "user-guest"
    outsider_id = "user-outsider"
    meeting_id = str(uuid.uuid4())

    db.workspaces[ws_id] = {
        "id": ws_id,
        "name": "Engineering Sync",
        "owner_id": owner_id,
    }
    db.workspace_members = [
        {"workspace_id": ws_id, "user_id": owner_id, "role": "owner"},
        {"workspace_id": ws_id, "user_id": member_creator_id, "role": "member"},
        {"workspace_id": ws_id, "user_id": other_member_id, "role": "member"},
        {"workspace_id": ws_id, "user_id": guest_id, "role": "guest"},
    ]
    db.meetings[meeting_id] = {
        "id": meeting_id,
        "workspace_id": ws_id,
        "title": "Q4 Architecture Review",
        "created_by": member_creator_id,
        "status": "completed",
    }
    ai_task_id = str(uuid.uuid4())
    db.tasks[ai_task_id] = {
        "id": ai_task_id,
        "meeting_id": meeting_id,
        "title": "Harden JWT verification middleware",
        "description": "Verify ES256 and HS256 handling",
        "assigned_to_name": "Alex",
        "assigned_to_user_id": None,
        "due_date": "2026-12-15",
        "priority": "high",
        "status": "pending",
        "is_confirmed": False,
        "evidence_segment_id": "seg-42",
        "evidence_timestamp": 124.5,
        "quote_text": "Alex will harden the JWT verification middleware by Friday.",
        "created_at": "2026-12-01T10:00:00+00:00",
        "updated_at": "2026-12-01T10:00:00+00:00",
    }
    return db, {
        "ws_id": ws_id,
        "owner_id": owner_id,
        "member_creator_id": member_creator_id,
        "other_member_id": other_member_id,
        "guest_id": guest_id,
        "outsider_id": outsider_id,
        "meeting_id": meeting_id,
        "ai_task_id": ai_task_id,
    }


# ---------------------------------------------------------------------------
# 1. Schema Validation Tests
# ---------------------------------------------------------------------------

def test_task_create_validation():
    mid = uuid.uuid4()
    valid = TaskCreate(
        meeting_id=mid,
        title="  Prepare release checklist  ",
        description="   ",
        assigned_to_name="  Priya  ",
        due_date=date(2026, 12, 20),
        priority="urgent",
        status="pending",
    )
    assert valid.title == "Prepare release checklist"
    assert valid.description is None
    assert valid.assigned_to_name == "Priya"
    assert valid.is_confirmed is True

    # Invalid title cases
    for bad_title in ["", "   ", "A", "X" * 256]:
        with pytest.raises(ValidationError):
            TaskCreate(meeting_id=mid, title=bad_title)

    # Invalid priority / status / meeting_id
    with pytest.raises(ValidationError):
        TaskCreate(meeting_id=mid, title="Valid Title", priority="critical")

    with pytest.raises(ValidationError):
        TaskCreate(meeting_id=mid, title="Valid Title", status="archived")

    with pytest.raises(ValidationError):
        TaskCreate(meeting_id="not-a-uuid", title="Valid Title")


def test_task_update_validation():
    upd = TaskUpdate(title="  Updated Task  ", status="cancelled", due_date=None)
    dumped = upd.model_dump(exclude_unset=True)
    assert dumped["title"] == "Updated Task"
    assert dumped["status"] == "cancelled"
    assert "due_date" in dumped and dumped["due_date"] is None

    with pytest.raises(ValidationError):
        TaskUpdate(title="   ")

    with pytest.raises(ValidationError):
        TaskUpdate(status="unknown")


# ---------------------------------------------------------------------------
# 2. OpenAPI Contract Check
# ---------------------------------------------------------------------------

def test_openapi_registers_task_crud_routes():
    schema = app.openapi()
    paths = schema.get("paths", {})
    assert "/api/v1/tasks" in paths
    assert "get" in paths["/api/v1/tasks"]
    assert "post" in paths["/api/v1/tasks"]

    assert "/api/v1/tasks/{task_id}" in paths
    assert "patch" in paths["/api/v1/tasks/{task_id}"]
    assert "delete" in paths["/api/v1/tasks/{task_id}"]


# ---------------------------------------------------------------------------
# 3. API Endpoint & Local Fallback CRUD / Role Tests
# ---------------------------------------------------------------------------

def test_task_crud_lifecycle_and_filters():
    db, ctx = _seed_local_db()
    member_user = {"id": ctx["other_member_id"], "token": "jwt-member"}

    with patch.object(tasks_api, "db_service", db), patch(
        "app.api.deps.db_service", db
    ):
        # Create task
        req = TaskCreate(
            meeting_id=ctx["meeting_id"],
            title="Publish customer migration FAQ",
            description="Include API changelog",
            assigned_to_name="Morgan",
            due_date=date(2026, 12, 22),
            priority="high",
            status="in_progress",
            is_confirmed=True,
        )
        created_resp = tasks_api.create_task(req=req, current_user=member_user)
        assert created_resp.success is True
        created = created_resp.data
        assert created["title"] == "Publish customer migration FAQ"
        assert created["meeting_title"] == "Q4 Architecture Review"
        assert created["due_date"] == "2026-12-22"
        assert created["updated_at"] is not None

        # List with meeting_id & status filters
        listed = tasks_api.list_tasks(
            workspace_id=ctx["ws_id"],
            status="in_progress",
            meeting_id=ctx["meeting_id"],
            current_user=member_user,
        )
        assert len(listed.data) == 1
        assert listed.data[0]["id"] == created["id"]

        # Update task: explicit due_date=None clears due date & status -> cancelled
        patch_req = TaskUpdate(due_date=None, status="cancelled")
        updated_resp = tasks_api.update_task(
            task_id=created["id"],
            req=patch_req,
            current_user=member_user,
        )
        assert updated_resp.data["due_date"] is None
        assert updated_resp.data["status"] == "cancelled"

        # Empty PATCH body rejected with 400
        with pytest.raises(HTTPException) as exc_info:
            tasks_api.update_task(
                task_id=created["id"],
                req=TaskUpdate(),
                current_user=member_user,
            )
        assert exc_info.value.status_code == 400

        # Non-creator member cannot delete
        with pytest.raises(HTTPException) as exc_del_forbidden:
            tasks_api.delete_task(task_id=created["id"], current_user=member_user)
        assert exc_del_forbidden.value.status_code == 403

        # Meeting creator CAN delete
        creator_user = {"id": ctx["member_creator_id"], "token": "jwt-creator"}
        del_resp = tasks_api.delete_task(task_id=created["id"], current_user=creator_user)
        assert del_resp.success is True
        assert del_resp.data["deleted"] is True

        # Deleting again yields 404
        with pytest.raises(HTTPException) as exc_not_found:
            tasks_api.delete_task(task_id=created["id"], current_user=creator_user)
        assert exc_not_found.value.status_code == 404


def test_task_preserves_ai_evidence_and_enforces_guest_and_owner_rules():
    db, ctx = _seed_local_db()
    guest_user = {"id": ctx["guest_id"], "token": "jwt-guest"}
    owner_user = {"id": ctx["owner_id"], "token": "jwt-owner"}

    with patch.object(tasks_api, "db_service", db), patch(
        "app.api.deps.db_service", db
    ):
        # Guest cannot create or update
        with pytest.raises(HTTPException) as exc_create:
            tasks_api.create_task(
                req=TaskCreate(meeting_id=ctx["meeting_id"], title="Guest attempt"),
                current_user=guest_user,
            )
        assert exc_create.value.status_code == 403

        with pytest.raises(HTTPException) as exc_patch:
            tasks_api.update_task(
                task_id=ctx["ai_task_id"],
                req=TaskUpdate(status="completed"),
                current_user=guest_user,
            )
        assert exc_patch.value.status_code == 403

        # Missing meeting -> 404
        with pytest.raises(HTTPException) as exc_missing_meeting:
            tasks_api.create_task(
                req=TaskCreate(meeting_id=uuid.uuid4(), title="Orphan task"),
                current_user=owner_user,
            )
        assert exc_missing_meeting.value.status_code == 404

        # Owner updates AI-extracted task -> AI evidence preserved intact
        patched = tasks_api.update_task(
            task_id=ctx["ai_task_id"],
            req=TaskUpdate(title="Harden JWT verification middleware v2", status="in_progress"),
            current_user=owner_user,
        ).data
        assert patched["title"] == "Harden JWT verification middleware v2"
        assert patched["quote_text"] == "Alex will harden the JWT verification middleware by Friday."
        assert patched["evidence_timestamp"] == 124.5
        assert patched["evidence_segment_id"] == "seg-42"
        assert patched["is_confirmed"] is False

        # Owner (non-creator of meeting) CAN delete
        deleted = tasks_api.delete_task(task_id=ctx["ai_task_id"], current_user=owner_user)
        assert deleted.data["deleted"] is True


# ---------------------------------------------------------------------------
# 4. Supabase User-JWT Propagation & Empty PostgREST Safety
# ---------------------------------------------------------------------------

def test_supabase_task_crud_uses_user_jwt_and_handles_empty_results():
    db = DatabaseService()
    user_jwt = "user-jwt-token-phase3c"
    ws_id = "ws-supa"
    meeting_id = str(uuid.uuid4())
    task_id = "task-supa-1"

    meeting_chain = _make_chain([{"id": meeting_id, "workspace_id": ws_id, "title": "Board Sync"}])
    member_chain = _make_chain([{"role": "owner"}])
    empty_update_chain = _make_chain([])  # Simulate PostgREST returning empty data

    mock_client = MagicMock()

    def table_router(name):
        if name == "meetings":
            return meeting_chain
        if name == "workspace_members":
            return member_chain
        if name == "tasks":
            return empty_update_chain
        return _make_chain([])

    mock_client.table.side_effect = table_router

    # First query tasks row with meeting join succeeds, second update returns empty -> should raise KeyError (404), NOT IndexError
    select_task_chain = _make_chain(
        [{"id": task_id, "meeting_id": meeting_id, "meetings": {"workspace_id": ws_id, "title": "Board Sync"}}]
    )
    tasks_calls = {"count": 0}

    def table_router_for_update(name):
        if name == "tasks":
            tasks_calls["count"] += 1
            return select_task_chain if tasks_calls["count"] == 1 else empty_update_chain
        return table_router(name)

    mock_client.table.side_effect = table_router_for_update

    with patch.object(settings, "SUPA_PROJECT_URL", "https://example.supabase.co"), patch.object(
        settings, "SUPA_ANON_KEY", "anon-key"
    ), patch("app.db.database_service.get_supabase_client", return_value=mock_client) as get_client_mock:
        assert settings.is_supabase_configured is True

        # 1. update_task returning empty data raises KeyError (404), NOT IndexError
        with pytest.raises(KeyError):
            db.update_task(
                task_id=task_id,
                user_id="owner-1",
                update_fields={"title": "Updated"},
                jwt_token=user_jwt,
            )

        # 2. create_task succeeds via user JWT and flattens meeting_title
        insert_task_chain = _make_chain([
            {
                "id": "task-supa-new",
                "meeting_id": meeting_id,
                "title": "New Supabase Task",
                "priority": "high",
                "status": "pending",
                "is_confirmed": True,
            }
        ])
        mock_client.table.side_effect = lambda name: (
            insert_task_chain if name == "tasks" else table_router(name)
        )
        created = db.create_task(
            user_id="owner-1",
            task_data={"meeting_id": meeting_id, "title": "New Supabase Task"},
            jwt_token=user_jwt,
        )
        assert created["id"] == "task-supa-new"
        assert created["meeting_title"] == "Board Sync"

        # 3. delete_task returning empty delete result raises KeyError
        select_del_chain = _make_chain([
            {
                "id": task_id,
                "meeting_id": meeting_id,
                "meetings": {"id": meeting_id, "workspace_id": ws_id, "created_by": "other-user"},
            }
        ])
        empty_del_chain = _make_chain([])
        del_calls = {"count": 0}

        def table_router_for_delete(name):
            if name == "tasks":
                del_calls["count"] += 1
                return select_del_chain if del_calls["count"] == 1 else empty_del_chain
            return table_router(name)

        mock_client.table.side_effect = table_router_for_delete
        with pytest.raises(KeyError):
            db.delete_task(task_id=task_id, user_id="owner-1", jwt_token=user_jwt)

        assert len(get_client_mock.call_args_list) > 0
        assert all(call.args == (user_jwt,) for call in get_client_mock.call_args_list)
