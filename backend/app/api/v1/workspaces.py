from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Dict, Any
from app.schemas.workspace import WorkspaceCreate, WorkspaceResponse, MemberRoleUpdate, MemberInviteRequest
from app.schemas.common import ApiResponse
from app.db.database_service import db_service
from app.api.deps import get_current_user, verify_workspace_membership

router = APIRouter(prefix="/workspaces", tags=["Workspaces & Multi-Tenancy"])

@router.get("", response_model=ApiResponse[List[Dict[str, Any]]])
def list_workspaces(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Lists all workspaces where the authenticated user is an active member.
    Enforces user-scoped query execution.
    """
    workspaces = db_service.get_user_workspaces(
        user_id=current_user["id"],
        jwt_token=current_user.get("token")
    )
    return ApiResponse(
        success=True,
        message="Fetched workspaces",
        data=workspaces
    )

@router.post("", response_model=ApiResponse[Dict[str, Any]])
def create_workspace(
    req: WorkspaceCreate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Creates a new multi-tenant workspace and assigns the creator as owner.
    """
    try:
        ws = db_service.create_workspace(
            name=req.name,
            slug=req.slug,
            owner_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Workspace created successfully",
            data=ws
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{workspace_id}", response_model=ApiResponse[Dict[str, Any]])
def get_workspace_details(
    workspace_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retrieves workspace metadata if the user is authorized.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    workspaces = db_service.get_user_workspaces(
        user_id=current_user["id"],
        jwt_token=current_user.get("token")
    )
    target = next((w for w in workspaces if str(w["id"]) == str(workspace_id)), None)
    if not target:
        raise HTTPException(status_code=404, detail="Workspace not found")

    return ApiResponse(
        success=True,
        message="Fetched workspace details",
        data=target
    )

@router.get("/{workspace_id}/members", response_model=ApiResponse[List[Dict[str, Any]]])
def list_workspace_members(
    workspace_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Lists members of an authorized workspace using the user's JWT and Supabase RLS.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        members = db_service.get_workspace_members(
            workspace_id=workspace_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message=f"Fetched {len(members)} workspace members",
            data=members
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/{workspace_id}/members", response_model=ApiResponse[Dict[str, Any]])
def add_member(
    workspace_id: str,
    req: MemberInviteRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Adds/invites a registered member to a workspace by user_id or email using user-scoped JWT & RLS.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        new_member = db_service.add_workspace_member(
            workspace_id=workspace_id,
            new_user_id=req.user_id,
            role=req.role,
            inviter_user_id=current_user["id"],
            jwt_token=current_user.get("token"),
            email=req.email
        )
        return ApiResponse(
            success=True,
            message="Workspace member added successfully",
            data=new_member
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.patch("/{workspace_id}/members/{target_user_id}", response_model=ApiResponse[Dict[str, Any]])
def update_member_role(
    workspace_id: str,
    target_user_id: str,
    req: MemberRoleUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Updates a workspace member's role via the secure update_workspace_member_role RPC.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        updated = db_service.update_workspace_member_role(
            workspace_id=workspace_id,
            target_user_id=target_user_id,
            new_role=req.role,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Workspace member role updated successfully",
            data=updated
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{workspace_id}/members/{target_user_id}", response_model=ApiResponse[Dict[str, Any]])
def remove_member(
    workspace_id: str,
    target_user_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Removes a member from a workspace via the secure remove_workspace_member RPC.
    Supports owner/admin removal of members/guests, and self-removal (non-owner).
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        db_service.remove_workspace_member(
            workspace_id=workspace_id,
            target_user_id=target_user_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Workspace member removed successfully",
            data={"workspace_id": workspace_id, "user_id": target_user_id, "removed": True}
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
