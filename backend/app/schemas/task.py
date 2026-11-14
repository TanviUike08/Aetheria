from pydantic import BaseModel, Field
from typing import Optional
from datetime import date, datetime
from uuid import UUID

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    assigned_to_name: Optional[str] = None
    due_date: Optional[date] = None
    priority: Optional[str] = Field(None, pattern="^(low|medium|high|urgent)$")
    status: Optional[str] = Field(None, pattern="^(pending|in_progress|completed|blocked|cancelled)$")
    is_confirmed: Optional[bool] = None

class TaskResponse(BaseModel):
    id: str
    meeting_id: str
    title: str
    description: Optional[str] = None
    assigned_to_name: Optional[str] = None
    assigned_to_user_id: Optional[UUID] = None
    due_date: Optional[date] = None
    priority: str = "medium"
    status: str = "pending"
    is_confirmed: bool = False
    evidence_segment_id: Optional[str] = None
    evidence_timestamp: Optional[float] = None
    quote_text: Optional[str] = None
    created_at: Optional[datetime] = None
