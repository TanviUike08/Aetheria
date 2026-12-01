import os
import uuid
from fastapi import APIRouter, Depends, Query, HTTPException, status, Form, File, UploadFile, BackgroundTasks
from typing import List, Dict, Any, Optional
from app.schemas.meeting import MeetingCreate, MeetingUpdate, MeetingResponse
from app.schemas.common import ApiResponse
from app.db.database_service import db_service
from app.api.deps import get_current_user, verify_workspace_membership
from app.memory_engine.vector_store import vector_store
from app.services.processing_pipeline import run_processing_pipeline

router = APIRouter(prefix="/meetings", tags=["Meeting Management & Records"])

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".mp4", ".webm", ".mov"}
ALLOWED_MIME_TYPES = {
    "audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/m4a", "audio/x-m4a", "audio/aac",
    "video/mp4", "video/webm", "video/quicktime", "application/octet-stream"
}

@router.get("", response_model=ApiResponse[List[Dict[str, Any]]])
def list_meetings(
    workspace_id: str = Query(...),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Lists meetings for a workspace. Strictly enforces tenant isolation and user-scoped RLS.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        meetings = db_service.get_meetings(
            workspace_id=workspace_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message=f"Fetched {len(meetings)} meetings for workspace",
            data=meetings
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("", response_model=ApiResponse[Dict[str, Any]])
def create_meeting(
    req: MeetingCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Creates a new meeting record within an authorized workspace using user-scoped credentials.
    """
    verify_workspace_membership(
        workspace_id=str(req.workspace_id),
        required_roles=["owner", "admin", "member"],
        current_user=current_user
    )
    try:
        new_meet = db_service.create_meeting(
            workspace_id=str(req.workspace_id),
            created_by=current_user["id"],
            title=req.title,
            description=req.description,
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Meeting record created successfully",
            data=new_meet
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/upload", response_model=ApiResponse[Dict[str, Any]])
def upload_meeting(
    background_tasks: BackgroundTasks,
    title: str = Form(...),
    workspace_id: str = Form(...),
    description: Optional[str] = Form(None),
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Authenticated meeting recording upload endpoint.
    1. Validates workspace membership with write permissions (owner, admin, member).
    2. Validates media file extension and MIME type.
    3. Validates file size (max 250MB).
    4. Creates meeting record in Supabase 'meetings' table (status: 'uploaded').
    5. Creates job record in Supabase 'processing_jobs' table (stage: 'queued').
    6. Uploads recording to Supabase Storage 'meeting-recordings' bucket at {workspace_id}/{meeting_id}/{filename}
       using the user's JWT-scoped client (satisfies storage RLS).
    7. Schedules asynchronous processing pipeline (Whisper STT + Gemini NLP analysis).
    """
    verify_workspace_membership(
        workspace_id=workspace_id,
        required_roles=["owner", "admin", "member"],
        current_user=current_user
    )

    filename = file.filename or "recording.mp3"
    ext = os.path.splitext(filename)[1].lower()
    content_type = file.content_type or "audio/mpeg"

    if ext not in ALLOWED_EXTENSIONS and content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Supported formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    try:
        file_bytes = file.file.read()
    except Exception:
        file_bytes = b""

    file_size = len(file_bytes)
    if file_size > 250 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="File size exceeds maximum permitted limit (250MB)."
        )
    if file_size == 0:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    meeting_id = str(uuid.uuid4())
    clean_filename = os.path.basename(filename).replace(" ", "_")
    storage_path = f"{workspace_id}/{meeting_id}/{clean_filename}"

    try:
        result = db_service.create_meeting_upload(
            meeting_id=meeting_id,
            workspace_id=workspace_id,
            created_by=current_user["id"],
            title=title,
            filename=clean_filename,
            file_size=file_size,
            mime_type=content_type,
            storage_path=storage_path,
            file_bytes=file_bytes,
            description=description,
            jwt_token=current_user.get("token")
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    # Queue or run processing pipeline
    background_tasks.add_task(
        run_processing_pipeline,
        meeting_id=meeting_id,
        workspace_id=workspace_id,
        title=title,
        filename=clean_filename,
        jwt_token=current_user.get("token"),
        file_bytes=file_bytes
    )

    return ApiResponse(
        success=True,
        message="Recording uploaded and queued for transcription and analysis",
        data={
            "meeting": result["meeting"],
            "job_id": result["job"]["id"],
            "status": "processing"
        }
    )

@router.get("/{meeting_id}", response_model=ApiResponse[Dict[str, Any]])
def get_meeting_detail(
    meeting_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retrieves full meeting intelligence (transcripts, summary, decisions, tasks).
    Guarantees that unauthorized users cannot inspect meeting content.
    """
    try:
        detail = db_service.get_meeting_detail(
            meeting_id=meeting_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Meeting details retrieved",
            data=detail
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except KeyError:
        raise HTTPException(status_code=404, detail="Meeting not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/{meeting_id}", response_model=ApiResponse[Dict[str, Any]])
def update_meeting(
    meeting_id: str,
    req: MeetingUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Updates a meeting's metadata (title, description, meeting_date).
    Enforces authenticated user JWT propagation and creator/workspace-admin RLS.
    """
    update_data = req.model_dump(exclude_unset=True)
    if "meeting_date" in update_data:
        if update_data["meeting_date"] is None:
            update_data.pop("meeting_date")
        else:
            update_data["meeting_date"] = update_data["meeting_date"].isoformat()
    if "title" in update_data and update_data["title"] is None:
        update_data.pop("title")

    if not update_data:
        raise HTTPException(status_code=400, detail="No meeting fields provided to update.")

    try:
        updated = db_service.update_meeting(
            meeting_id=meeting_id,
            user_id=current_user["id"],
            update_fields=update_data,
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Meeting updated successfully",
            data=updated
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except KeyError:
        raise HTTPException(status_code=404, detail="Meeting not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{meeting_id}/media", response_model=ApiResponse[Dict[str, Any]])
def get_meeting_media_url(
    meeting_id: str,
    expires_in: int = Query(3600, ge=60, le=86400),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Generates a short-lived signed Supabase Storage URL for audio/video playback.
    Enforces workspace membership and user-scoped storage RLS.
    """
    try:
        media = db_service.get_meeting_media_url(
            meeting_id=meeting_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token"),
            expires_in=expires_in
        )
        return ApiResponse(
            success=True,
            message="Meeting media URL retrieved" if media.get("media_url") else "Media recording unavailable",
            data=media
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except KeyError:
        raise HTTPException(status_code=404, detail="Meeting not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{meeting_id}", response_model=ApiResponse[Dict[str, Any]])
def delete_meeting(
    meeting_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Deletes meeting recording from Supabase Storage, cascades database child records,
    and purges vector embeddings from ChromaDB without affecting unrelated workspace data.
    Reports Storage and ChromaDB cleanup failures explicitly instead of silently reporting full success.
    Returns HTTP 404 if the meeting does not exist.
    """
    try:
        delete_res = db_service.delete_meeting(
            meeting_id=meeting_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        if not delete_res or (isinstance(delete_res, dict) and not delete_res.get("deleted")):
            raise HTTPException(status_code=404, detail="Meeting not found")

        if isinstance(delete_res, dict):
            ws_id = delete_res.get("workspace_id")
            storage_deleted = bool(delete_res.get("storage_deleted", True))
            storage_error = delete_res.get("storage_error")
        else:
            ws_id = None
            storage_deleted = True
            storage_error = None

        # Purge vector embeddings scoped strictly to workspace_id + meeting_id
        vectors_deleted = False
        vector_error = None
        if ws_id:
            try:
                vectors_deleted = bool(
                    vector_store.delete_meeting_vectors(workspace_id=ws_id, meeting_id=meeting_id)
                )
                if not vectors_deleted:
                    vector_error = "ChromaDB vector deletion failed."
            except Exception as vec_err:
                vectors_deleted = False
                vector_error = str(vec_err)
        else:
            vector_error = "Workspace ID unavailable for ChromaDB vector cleanup."

        warnings: List[str] = []
        if not storage_deleted:
            warnings.append(
                f"Supabase Storage recording cleanup failed: {storage_error or 'unknown storage error'}."
            )
        if not vectors_deleted:
            warnings.append(
                f"ChromaDB vector embedding cleanup failed: {vector_error or 'vector store deletion failed'}."
            )

        complete_cleanup = len(warnings) == 0
        status_label = "deleted" if complete_cleanup else "partial_cleanup"
        message = (
            "Meeting, recording, and vector embeddings deleted successfully"
            if complete_cleanup
            else f"Meeting deleted from database, but cleanup was incomplete: {' '.join(warnings)}"
        )

        return ApiResponse(
            success=True,
            message=message,
            data={
                "status": status_label,
                "complete_cleanup": complete_cleanup,
                "meeting_id": meeting_id,
                "workspace_id": ws_id,
                "storage_deleted": storage_deleted,
                "storage_error": storage_error,
                "vectors_deleted": vectors_deleted,
                "vector_error": vector_error,
                "warnings": warnings,
            }
        )
    except HTTPException:
        raise
    except KeyError:
        raise HTTPException(status_code=404, detail="Meeting not found")
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
