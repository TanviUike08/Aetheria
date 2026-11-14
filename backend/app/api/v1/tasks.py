from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import List, Dict, Any, Optional
from app.schemas.task import TaskUpdate, TaskResponse
from app.schemas.common import ApiResponse
from app.db.database_service import db_service
from app.api.deps import get_current_user, verify_workspace_membership

router = APIRouter(prefix="/tasks", tags=["Action Items & Task Kanban"])

@router.get("", response_model=ApiResponse[List[Dict[str, Any]]])
def list_tasks(
    workspace_id: str = Query(...),
    status: Optional[str] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Lists action items scoped to an authorized workspace.
    Enforces user-scoped PostgreSQL RLS evaluation.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        tasks = db_service.get_tasks(
            workspace_id=workspace_id,
            user_id=current_user["id"],
            status=status,
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message=f"Fetched {len(tasks)} tasks",
            data=tasks
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.patch("/{task_id}", response_model=ApiResponse[Dict[str, Any]])
def update_task(
    task_id: str,
    req: TaskUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Updates task status (Kanban move) or human-verified commitments.
    """
    update_data = req.model_dump(exclude_unset=True)
    if "due_date" in update_data and update_data["due_date"]:
        update_data["due_date"] = str(update_data["due_date"])

    try:
        updated = db_service.update_task(
            task_id=task_id,
            user_id=current_user["id"],
            update_fields=update_data,
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Task updated successfully",
            data=updated
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
