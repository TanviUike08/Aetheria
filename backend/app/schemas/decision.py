from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class DecisionUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    category: Optional[str] = Field(None, min_length=2, max_length=100)
    status: Optional[str] = Field(None, pattern="^(active|amended|revoked|deprecated)$")
    is_confirmed: Optional[bool] = None


class DecisionResponse(BaseModel):
    id: str
    meeting_id: str
    title: str
    description: str
    category: str = "general"
    evidence_segment_id: Optional[str] = None
    evidence_timestamp: Optional[float] = None
    quote_text: Optional[str] = None
    status: str = "active"
    is_confirmed: bool = False
    created_at: Optional[datetime] = None


class MeetingLinkResponse(BaseModel):
    id: str
    workspace_id: str
    source_meeting_id: str
    target_meeting_id: str
    source_decision_id: Optional[str] = None
    target_decision_id: Optional[str] = None
    relation_type: str
    explanation: str
    confidence: float
    created_at: Optional[datetime] = None
