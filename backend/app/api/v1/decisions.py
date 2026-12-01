from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Dict, Any, List
from app.schemas.common import ApiResponse
from app.schemas.decision import DecisionUpdate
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


@router.patch("/{decision_id}", response_model=ApiResponse[Dict[str, Any]])
def update_decision(
    decision_id: str,
    req: DecisionUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Updates a tracked decision's title, description, category, status, or human verification state.
    Enforces authenticated user JWT propagation and workspace-scoped RLS.
    """
    update_data = req.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No decision fields provided to update.")

    try:
        updated = db_service.update_decision(
            decision_id=decision_id,
            user_id=current_user["id"],
            update_fields=update_data,
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Decision updated successfully",
            data=updated
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except KeyError:
        raise HTTPException(status_code=404, detail="Decision not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))