import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Dict, Any, List
from app.schemas.common import ApiResponse
from app.schemas.assistant import (
    AssistantQueryRequest,
    AssistantQueryResponse,
    AssistantConversationItem,
    CitationItem,
)
from app.db.database_service import db_service
from app.api.deps import get_current_user, verify_workspace_membership
from app.memory_engine.vector_store import vector_store
from app.services.processing_pipeline import generate_gemini_content
from app.config import settings

logger = logging.getLogger("meeting_platform.assistant")

router = APIRouter(prefix="/assistant", tags=["Intelligent Assistant & RAG Q&A"])


@router.post("/query", response_model=ApiResponse[AssistantQueryResponse])
def query_assistant(
    request: AssistantQueryRequest,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    RAG-powered Assistant query with workspace tenant isolation.
    Searches ChromaDB vector store and synthesizes grounded answers with real meeting citations.
    """
    verify_workspace_membership(workspace_id=request.workspace_id, current_user=current_user)

    # 1. Semantic retrieval with mandatory workspace scoping
    retrieved = vector_store.query_workspace(
        workspace_id=request.workspace_id,
        query_text=request.question,
        top_k=4,
        meeting_id=request.meeting_id
    )

    # Enrich missing meeting metadata (title/date) from real workspace meeting records
    needs_lookup = any(
        not r.get("meeting_title") or not r.get("meeting_date")
        for r in retrieved
        if r.get("meeting_id")
    )
    meetings_by_id: Dict[str, Dict[str, Any]] = {}
    if needs_lookup:
        try:
            workspace_meetings = db_service.get_meetings(
                workspace_id=request.workspace_id,
                user_id=current_user["id"],
                jwt_token=current_user.get("token")
            )
            meetings_by_id = {str(m["id"]): m for m in (workspace_meetings or []) if m.get("id")}
        except Exception as lookup_err:
            logger.warning(f"Could not look up meeting metadata for assistant citations: {lookup_err}")

    citations: List[CitationItem] = []
    for r in retrieved:
        m_id = str(r.get("meeting_id", ""))
        meeting_meta = meetings_by_id.get(m_id, {})
        meeting_title = (
            r.get("meeting_title")
            or meeting_meta.get("title")
            or "Meeting Recording"
        )
        raw_date = r.get("meeting_date") or meeting_meta.get("meeting_date") or ""
        meeting_date = str(raw_date)[:10] if raw_date else ""

        raw_chunk_id = r.get("chunk_id")
        raw_end_time = r.get("end_time")
        try:
            start_ts = max(0.0, float(r.get("start_time", 0.0) or 0.0))
        except (TypeError, ValueError):
            start_ts = 0.0
        try:
            end_ts = max(0.0, float(raw_end_time)) if raw_end_time is not None else None
        except (TypeError, ValueError):
            end_ts = None

        citations.append(
            CitationItem(
                meeting_id=m_id,
                meeting_title=meeting_title,
                meeting_date=meeting_date,
                timestamp=start_ts,
                quote=r.get("text", ""),
                speaker=r.get("speaker", "Speaker"),
                segment_id=str(raw_chunk_id) if raw_chunk_id else None,
                end_time=end_ts
            )
        )

    # 2. Synthesize answer via official google-genai SDK if configured
    answer = None
    has_evidence = False
    response_message = "Query processed successfully"

    if settings.is_gemini_configured and retrieved:
        context_blocks = "\n".join(
            [f"[{c.meeting_title} | {c.speaker} at {c.timestamp:.1f}s]: {c.quote}" for c in citations]
        )
        prompt = f"""
You are Aetheria, an intelligent meeting assistant.
Answer the user's question using ONLY the provided meeting context.
Cite speaker names and timestamps accurately when relevant.
If the context does not contain enough information, state that clearly.

Context:
{context_blocks}

Question: {request.question}
"""
        try:
            synthesized = generate_gemini_content(prompt)
            if synthesized:
                answer = synthesized
                has_evidence = True
                response_message = "Grounded answer synthesized with citations"
        except Exception as gemini_err:
            logger.warning(f"Gemini assistant synthesis failed, using evidence summary fallback: {gemini_err}")

    # Evidence-grounded fallback if Gemini is unconfigured or temporarily unavailable
    if not answer:
        if citations:
            evidence_summary = " ".join([f"[{c.meeting_title}] {c.quote}" for c in citations[:2]])
            answer = f"Based on the retrieved meeting transcript excerpts in your workspace: {evidence_summary}"
            has_evidence = True
        else:
            answer = "Based on the indexed transcripts in your workspace, no relevant discussions or decisions directly matching your query were found."
            has_evidence = False

    # 3. Persist conversation turn strictly isolated to (workspace_id, user_id) under user JWT
    persisted = False
    conversation_id = None
    try:
        saved_turn = db_service.save_assistant_conversation(
            workspace_id=request.workspace_id,
            user_id=current_user["id"],
            query=request.question,
            response=answer,
            citations=[c.model_dump() for c in citations],
            meeting_id=request.meeting_id,
            jwt_token=current_user.get("token"),
        )
        persisted = True
        conversation_id = str(saved_turn.get("id")) if saved_turn and saved_turn.get("id") else None
    except Exception as persist_err:
        logger.warning(f"Non-fatal assistant history persistence error: {persist_err}")

    return ApiResponse(
        success=True,
        message=response_message,
        data=AssistantQueryResponse(
            question=request.question,
            answer=answer,
            citations=citations,
            has_evidence=has_evidence,
            persisted=persisted,
            conversation_id=conversation_id,
        )
    )


@router.get("/history", response_model=ApiResponse[List[AssistantConversationItem]])
def get_assistant_history(
    workspace_id: str = Query(...),
    limit: int = Query(50, ge=1, le=200),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retrieves persisted AI Assistant conversation turns for the authenticated user within an authorized workspace.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        history = db_service.get_assistant_history(
            workspace_id=workspace_id,
            user_id=current_user["id"],
            limit=limit,
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message=f"Fetched {len(history)} assistant conversation turns",
            data=history
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/history", response_model=ApiResponse[Dict[str, Any]])
def clear_assistant_history(
    workspace_id: str = Query(...),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Clears persisted AI Assistant conversation history belonging strictly to the authenticated user in this workspace.
    """
    verify_workspace_membership(workspace_id=workspace_id, current_user=current_user)
    try:
        cleared_count = db_service.clear_assistant_history(
            workspace_id=workspace_id,
            user_id=current_user["id"],
            jwt_token=current_user.get("token")
        )
        return ApiResponse(
            success=True,
            message="Assistant conversation history cleared",
            data={
                "cleared": True,
                "workspace_id": workspace_id,
                "cleared_count": cleared_count,
            }
        )
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
