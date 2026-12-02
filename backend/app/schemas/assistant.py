from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

class AssistantQueryRequest(BaseModel):
    workspace_id: str
    meeting_id: Optional[str] = None
    question: str = Field(..., min_length=2)

class CitationItem(BaseModel):
    meeting_id: str
    meeting_title: str
    meeting_date: str
    timestamp: float
    quote: str
    speaker: Optional[str] = "Speaker"
    segment_id: Optional[str] = None
    end_time: Optional[float] = None

class AssistantQueryResponse(BaseModel):
    question: str
    answer: str
    citations: List[CitationItem] = []
    has_evidence: bool = True
    persisted: bool = False
    conversation_id: Optional[str] = None


class AssistantConversationItem(BaseModel):
    id: str
    workspace_id: str
    user_id: str
    meeting_id: Optional[str] = None
    query: str
    response: str
    citations: List[CitationItem] = []
    created_at: Optional[str] = None
