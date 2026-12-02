from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import List, Dict, Any, Optional
from app.schemas.task import TaskCreate, TaskUpdate
from app.schemas.common import ApiResponse
from app.db.database_service import db_service
from app.api.deps import get_current_user, verify_workspace_membership

router = APIRouter(prefix="/tasks", tags=["Action Items & Task Kanban"])


@router.get("", response_model=ApiResponse[List[Dict[str, Any]]])
def list_tasks(
    workspace_id: str = Query(...),
    status: Optional[str] = None,
    meeting_id: Optional[str] = None,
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
            meeting_id=meeting_id,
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


@router.post("", response_model=ApiResponse[Dict[str, Any]], status_code=status.HTTP_201_CREATED)
def create_task(
    req: TaskCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Creates a manual action item associated with a meeting in an authorized workspace.
    """
    payload = req.model_dump()
    payload["meeting_id"] = str(req.meeting_id)
    if payload.get("due_date") is not None:
        payload["due_date"] = str(payload["due_date"])

    try:
        created = db_service.create_task(
            user_id=current_user["id"],
            task_data=payload,
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Task created successfully",
            data=created
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except KeyError as ke:
        raise HTTPException(status_code=404, detail=str(ke))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/{task_id}", response_model=ApiResponse[Dict[str, Any]])
def update_task(
    task_id: str,
    req: TaskUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Updates task status (Kanban move), task details, or human-verified commitments.
    """
    update_data = req.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No valid fields provided for update")

    if "due_date" in update_data and update_data["due_date"] is not None:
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
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{task_id}", response_model=ApiResponse[Dict[str, Any]])
def delete_task(
    task_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Deletes an action item if authorized (workspace owner/admin or meeting creator).
    """
    try:
        deleted = db_service.delete_task(
            task_id=task_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Task deleted successfully",
            data=deleted
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except KeyError:
        raise HTTPException(status_code=404, detail="Task not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
