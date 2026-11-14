from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import List, Dict, Any, Optional
from app.schemas.meeting import MeetingCreate, MeetingResponse
from app.schemas.common import ApiResponse
from app.db.database_service import db_service
from app.api.deps import get_current_user, verify_workspace_membership
from app.memory_engine.vector_store import vector_store

router = APIRouter(prefix="/meetings", tags=["Meeting Management & Records"])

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

@router.delete("/{meeting_id}", response_model=ApiResponse[Dict[str, str]])
def delete_meeting(
    meeting_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Deletes meeting, child records, and purges vectors from ChromaDB.
    """
    try:
        detail = db_service.get_meeting_detail(
            meeting_id=meeting_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        ws_id = detail["workspace_id"]

        success = db_service.delete_meeting(
            meeting_id=meeting_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        if not success:
            raise HTTPException(status_code=404, detail="Meeting not found")

        # Purge vector embeddings
        vector_store.delete_meeting_vectors(workspace_id=ws_id, meeting_id=meeting_id)

        return ApiResponse(
            success=True,
            message="Meeting and vector embeddings deleted successfully",
            data={"status": "deleted"}
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
