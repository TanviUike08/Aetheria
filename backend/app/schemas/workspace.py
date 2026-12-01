from pydantic import BaseModel, Field, model_validator
from typing import Optional, List
from datetime import datetime
from uuid import UUID

class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=255)

class MemberRoleUpdate(BaseModel):
    role: str = Field(..., pattern="^(admin|member|guest)$")

class MemberInviteRequest(BaseModel):
    user_id: Optional[str] = None
    email: Optional[str] = None
    role: str = Field(default="member", pattern="^(admin|member|guest)$")

    @model_validator(mode="after")
    def validate_target_identifier(self):
        uid = (self.user_id or "").strip() or None
        em = (self.email or "").strip().lower() or None
        if not uid and not em:
            raise ValueError("Either user_id or email must be provided to invite a member.")
        if em and ("@" not in em or "." not in em.split("@")[-1]):
            raise ValueError("Please provide a valid email address.")
        self.user_id = uid
        self.email = em
        return self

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
