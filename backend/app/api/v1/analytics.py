from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Dict, Any
from app.schemas.common import ApiResponse
from app.db.database_service import db_service
from app.api.deps import get_current_user, verify_workspace_membership

router = APIRouter(prefix="/analytics", tags=["Workspace Analytics & Metrics"])

@router.get("/dashboard", response_model=ApiResponse[Dict[str, Any]])
def get_workspace_analytics(
    workspace_id: str = Query(...),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Returns aggregated metrics and intelligence analytics for the authorized workspace.
    Enforces user-scoped PostgreSQL RLS evaluation.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        data = db_service.get_workspace_analytics(
            workspace_id=workspace_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Workspace analytics calculated successfully",
            data=data
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
