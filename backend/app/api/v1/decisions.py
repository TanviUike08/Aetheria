from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Dict, Any, List
from app.schemas.common import ApiResponse
from app.db.database_service import db_service
from app.api.deps import get_current_user, verify_workspace_membership

router = APIRouter(prefix="/decisions", tags=["Decisions & Traceability Timeline"])

@router.get("", response_model=ApiResponse[List[Dict[str, Any]]])
def list_decisions(
    workspace_id: str = Query(...),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Lists decisions made within an authorized workspace.
    Enforces user-scoped PostgreSQL RLS evaluation.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        data = db_service.get_decision_timeline(
            workspace_id=workspace_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Decisions fetched",
            data=data.get("decisions", [])
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/timeline", response_model=ApiResponse[Dict[str, Any]])
def get_decision_timeline(
    workspace_id: str = Query(...),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retrieves cross-meeting decision links and historical evolution.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        timeline = db_service.get_decision_timeline(
            workspace_id=workspace_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Cross-meeting decision timeline retrieved",
            data=timeline
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
