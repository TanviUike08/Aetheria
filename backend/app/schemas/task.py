from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import date, datetime
from uuid import UUID


def _validate_task_title(value: Optional[str], required: bool = False) -> Optional[str]:
    if value is None:
        if required:
            raise ValueError("Task title is required.")
        return None
    cleaned = value.strip()
    if len(cleaned) < 2:
        raise ValueError("Task title must be at least 2 characters.")
    if len(cleaned) > 255:
        raise ValueError("Task title must be at most 255 characters.")
    return cleaned


def _clean_optional_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class TaskCreate(BaseModel):
    meeting_id: UUID
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = Field(None, max_length=5000)
    assigned_to_name: Optional[str] = Field(None, max_length=255)
    due_date: Optional[date] = None
    priority: str = Field("medium", pattern="^(low|medium|high|urgent)$")
    status: str = Field("pending", pattern="^(pending|in_progress|completed|blocked|cancelled)$")
    is_confirmed: bool = True

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        return _validate_task_title(v, required=True)

    @field_validator("description", "assigned_to_name")
    @classmethod
    def normalize_optional_strings(cls, v: Optional[str]) -> Optional[str]:
        return _clean_optional_text(v)


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = Field(None, max_length=5000)
    assigned_to_name: Optional[str] = Field(None, max_length=255)
    due_date: Optional[date] = None
    priority: Optional[str] = Field(None, pattern="^(low|medium|high|urgent)$")
    status: Optional[str] = Field(None, pattern="^(pending|in_progress|completed|blocked|cancelled)$")
    is_confirmed: Optional[bool] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: Optional[str]) -> Optional[str]:
        return _validate_task_title(v, required=False)

    @field_validator("description", "assigned_to_name")
    @classmethod
    def normalize_optional_strings(cls, v: Optional[str]) -> Optional[str]:
        return _clean_optional_text(v)


class TaskResponse(BaseModel):
    id: str
    meeting_id: str
    meeting_title: Optional[str] = None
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
    updated_at: Optional[datetime] = None
