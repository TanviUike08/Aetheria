from fastapi import APIRouter, Depends, Query, UploadFile, File, Form, HTTPException
from typing import Optional, List, Dict, Any
from app.api.deps import get_current_user, verify_workspace_access
from app.core import mock_engine
from app.schemas.common import ApiResponse
from app.schemas.task import TaskUpdate
from app.schemas.assistant import AssistantQueryRequest, AssistantQueryResponse, CitationItem

router = APIRouter(prefix="/demo", tags=["Demo Endpoints"])

@router.get("/workspaces", response_model=ApiResponse[List[Dict[str, Any]]])
def get_demo_workspaces(current_user: Dict[str, Any] = Depends(get_current_user)):
    return ApiResponse(
        success=True,
        message="Fetched demo workspaces",
        data=mock_engine.DEMO_WORKSPACES,
        demo_mode=True
    )

@router.get("/meetings", response_model=ApiResponse[List[Dict[str, Any]]])
def get_demo_meetings(
    workspace_id: str = Query("00000000-0000-0000-0000-000000000010"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    meetings = [m for m in mock_engine.DEMO_MEETINGS if m["workspace_id"] == workspace_id]
    return ApiResponse(
        success=True,
        message="Fetched demo meetings",
        data=meetings,
        demo_mode=True
    )

@router.get("/meetings/{meeting_id}", response_model=ApiResponse[Dict[str, Any]])
def get_demo_meeting_detail(
    meeting_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    meeting = next((m for m in mock_engine.DEMO_MEETINGS if m["id"] == meeting_id), mock_engine.DEMO_MEETINGS[0])
    transcripts = mock_engine.DEMO_TRANSCRIPTS.get(meeting_id, mock_engine.DEMO_TRANSCRIPTS["22222222-2222-2222-2222-222222222222"])
    summary = mock_engine.DEMO_SUMMARIES.get(meeting_id, mock_engine.DEMO_SUMMARIES["22222222-2222-2222-2222-222222222222"])
    decisions = [d for d in mock_engine.DEMO_DECISIONS if d["meeting_id"] == meeting_id]
    tasks = [t for t in mock_engine.DEMO_TASKS if t["meeting_id"] == meeting_id]

    detail = {
        **meeting,
        "transcript": transcripts,
        "summary": summary,
        "decisions": decisions,
        "tasks": tasks
    }
    return ApiResponse(
        success=True,
        message="Fetched demo meeting details",
        data=detail,
        demo_mode=True
    )

@router.post("/meetings/upload", response_model=ApiResponse[Dict[str, Any]])
async def upload_demo_meeting(
    title: str = Form(...),
    workspace_id: str = Form("00000000-0000-0000-0000-000000000010"),
    file: UploadFile = File(...)
):
    # Validate mime types
    allowed_types = [
        "audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/m4a", "audio/x-m4a", "audio/aac",
        "video/mp4", "video/webm", "video/quicktime"
    ]
    if file.content_type not in allowed_types and not any(file.filename.lower().endswith(ext) for ext in [".mp3", ".wav", ".m4a", ".mp4", ".webm", ".mov"]):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}. Please upload audio (MP3, WAV, M4A) or video (MP4, WebM, MOV)."
        )

    # Check size (max 250MB for demo)
    contents = await file.read()
    file_size = len(contents)
    if file_size > 250 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="File size exceeds maximum permitted limit (250MB)."
        )

    new_id = f"demo-meet-{len(mock_engine.DEMO_MEETINGS) + 1}"
    new_meeting = {
        "id": new_id,
        "workspace_id": workspace_id,
        "title": title,
        "description": f"Uploaded media file: {file.filename}",
        "meeting_date": "2026-11-14T18:00:00Z",
        "duration_seconds": 60,
        "media_storage_path": f"{workspace_id}/{new_id}/{file.filename}",
        "media_filename": file.filename,
        "media_file_size": file_size,
        "media_mime_type": file.content_type or "audio/mp3",
        "status": "processing",
        "created_by": mock_engine.DEMO_USER["id"]
    }
    mock_engine.DEMO_MEETINGS.insert(0, new_meeting)

    return ApiResponse(
        success=True,
        message="Recording uploaded and queued for transcription and analysis",
        data={
            "meeting": new_meeting,
            "job_id": f"job-{new_id}",
            "status": "processing"
        },
        demo_mode=True
    )

@router.get("/tasks", response_model=ApiResponse[List[Dict[str, Any]]])
def get_demo_tasks(
    status: Optional[str] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    tasks = mock_engine.DEMO_TASKS
    if status:
        tasks = [t for t in tasks if t["status"] == status]
    return ApiResponse(
        success=True,
        message="Fetched demo tasks",
        data=tasks,
        demo_mode=True
    )

@router.patch("/tasks/{task_id}", response_model=ApiResponse[Dict[str, Any]])
def update_demo_task(
    task_id: str,
    update: TaskUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    task = next((t for t in mock_engine.DEMO_TASKS if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if update.status is not None:
        task["status"] = update.status
    if update.title is not None:
        task["title"] = update.title
    if update.description is not None:
        task["description"] = update.description
    if update.assigned_to_name is not None:
        task["assigned_to_name"] = update.assigned_to_name
    if update.due_date is not None:
        task["due_date"] = str(update.due_date)
    if update.priority is not None:
        task["priority"] = update.priority
    if update.is_confirmed is not None:
        task["is_confirmed"] = update.is_confirmed

    return ApiResponse(
        success=True,
        message="Task updated successfully",
        data=task,
        demo_mode=True
    )

@router.get("/decisions/timeline", response_model=ApiResponse[Dict[str, Any]])
def get_demo_decision_timeline(
    workspace_id: str = Query("00000000-0000-0000-0000-000000000010"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    return ApiResponse(
        success=True,
        message="Fetched cross-meeting decision timeline",
        data={
            "decisions": mock_engine.DEMO_DECISIONS,
            "links": mock_engine.DEMO_MEETING_LINKS
        },
        demo_mode=True
    )

@router.post("/assistant/query", response_model=ApiResponse[AssistantQueryResponse])
def query_demo_assistant(
    request: AssistantQueryRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    q = request.question.lower()
    
    # Grounded intelligent responses with exact timestamp evidence
    if "auth" in q or "kratos" in q or "supabase" in q or "login" in q:
        citations = [
            CitationItem(
                meeting_id="22222222-2222-2222-2222-222222222222",
                meeting_title="Sprint 5: Meeting Memory Engine & Review",
                meeting_date="2026-11-14",
                timestamp=9.0,
                quote="On Monday we decided to use Ory Kratos, but after testing Supabase Auth, we amended that decision because Supabase provides out-of-the-box RLS.",
                speaker="Rahul Sharma"
            ),
            CitationItem(
                meeting_id="11111111-1111-1111-1111-111111111111",
                meeting_title="Sprint 4: Architecture & Auth Strategy",
                meeting_date="2026-11-10",
                timestamp=124.0,
                quote="Let's start by testing Ory Kratos for our identity management.",
                speaker="Alex Chen"
            )
        ]
        answer = "In Sprint 4 (Nov 10), the team initially decided to test self-hosted Ory Kratos. However, during Sprint 5 (Nov 14), Rahul Sharma reported that the decision was amended in favor of Supabase Auth due to native Row Level Security support. Elena Rostova was assigned to wire the frontend AuthContext by Nov 15."
        return ApiResponse(
            success=True,
            message="Grounded answer retrieved with citations",
            data=AssistantQueryResponse(question=request.question, answer=answer, citations=citations, has_evidence=True),
            demo_mode=True
        )

    if "task" in q or "pending" in q or "elena" in q or "rahul" in q:
        citations = [
            CitationItem(
                meeting_id="22222222-2222-2222-2222-222222222222",
                meeting_title="Sprint 5: Meeting Memory Engine & Review",
                meeting_date="2026-11-14",
                timestamp=19.1,
                quote="I can wire the frontend AuthContext to Supabase by tomorrow evening.",
                speaker="Elena Rostova"
            )
        ]
        answer = "Elena Rostova has a confirmed in-progress task to wire the frontend AuthContext to Supabase due tomorrow (Nov 15). Additionally, Rahul Sharma has a pending task to configure ChromaDB persistent workspace collection (due Nov 17), which currently requires team verification."
        return ApiResponse(
            success=True,
            message="Grounded answer retrieved with citations",
            data=AssistantQueryResponse(question=request.question, answer=answer, citations=citations, has_evidence=True),
            demo_mode=True
        )

    # General / Out of scope question
    return ApiResponse(
        success=True,
        message="Query processed",
        data=AssistantQueryResponse(
            question=request.question,
            answer="Based on the indexed transcripts in your workspace, no relevant discussions or decisions directly matching your query were found. Try asking about the authentication strategy, sprint decisions, or team action items.",
            citations=[],
            has_evidence=False
        ),
        demo_mode=True
    )

@router.get("/analytics/dashboard", response_model=ApiResponse[Dict[str, Any]])
def get_demo_analytics(
    workspace_id: str = Query("00000000-0000-0000-0000-000000000010"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    return ApiResponse(
        success=True,
        message="Fetched demo dashboard analytics",
        data=mock_engine.DEMO_ANALYTICS,
        demo_mode=True
    )
