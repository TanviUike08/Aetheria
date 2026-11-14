from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID

class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=255)

class MemberRoleUpdate(BaseModel):
    role: str = Field(..., pattern="^(admin|member|guest)$")

class MemberInviteRequest(BaseModel):
    user_id: str
    role: str = Field(default="member", pattern="^(admin|member|guest)$")

class WorkspaceMemberResponse(BaseModel):
    id: UUID
    user_id: UUID
    full_name: str
    email: str
    role: str
    joined_at: datetime

class WorkspaceResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    owner_id: UUID
    role: Optional[str] = "member"
    member_count: Optional[int] = 1
    created_at: Optional[datetime] = None
