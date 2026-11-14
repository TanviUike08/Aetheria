from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID

class MeetingCreate(BaseModel):
    workspace_id: UUID
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    meeting_date: Optional[datetime] = None

class TranscriptSegmentResponse(BaseModel):
    id: str
    meeting_id: str
    segment_index: int
    speaker_label: str
    start_time: float
    end_time: float
    text: str
    confidence: float

class MeetingSummaryResponse(BaseModel):
    meeting_id: str
    executive_summary: str
    key_points: List[str]
    topics: List[Dict[str, Any]]
    keywords: List[str]
    model_version: str

class MeetingResponse(BaseModel):
    id: UUID
    workspace_id: UUID
    title: str
    description: Optional[str] = None
    meeting_date: datetime
    duration_seconds: int = 0
    media_storage_path: Optional[str] = None
    media_filename: Optional[str] = None
    media_file_size: Optional[int] = None
    media_mime_type: Optional[str] = None
    status: str
    created_by: UUID
    created_at: Optional[datetime] = None

class MeetingDetailResponse(MeetingResponse):
    transcript: List[TranscriptSegmentResponse] = []
    summary: Optional[MeetingSummaryResponse] = None
    decisions_count: int = 0
    tasks_count: int = 0
