from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class DecisionUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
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
