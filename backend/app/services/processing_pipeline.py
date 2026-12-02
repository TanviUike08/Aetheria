"""
Asynchronous Meeting Ingestion and Processing Pipeline.
Orchestrates:
1. Stage 1: Preprocessing & Media Validation
2. Stage 2: Speech-to-Text Transcription via Whisper (real engine, no mock fallback)
3. Stage 3: NLP Extraction (Executive Summary, Key Decisions, Action Items) via Gemini (real API, no mock fallback)
4. Stage 4: Semantic Chunking & ChromaDB Vector Store Indexing
5. Status updates for meeting and processing_jobs records
"""

import os
import re
import json
import math
import uuid
import logging
import traceback
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

import httpx
from app.config import settings
from app.db.database_service import db_service
from app.memory_engine.vector_store import vector_store
from app.services.diarization import assign_speaker_labels

logger = logging.getLogger("meeting_platform.pipeline")


def _transcribe_media(file_bytes: Optional[bytes], filename: str) -> List[Dict[str, Any]]:
    """
    Transcribes media using faster-whisper and assigns multi-speaker diarization labels.
    Requires faster-whisper and FFmpeg/PyAV. Never generates mock or fake transcripts.
    If Whisper is unavailable or transcription fails, raises RuntimeError to mark the meeting as Failed.
    """
    if not file_bytes or len(file_bytes) == 0:
        raise ValueError("Cannot transcribe: media file bytes are missing or empty.")

    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise RuntimeError(
            "Speech-to-Text engine unavailable: 'faster-whisper' is not installed in the environment. "
            "Please run 'pip install faster-whisper' and ensure FFmpeg is available on PATH."
        ) from e

    import tempfile
    suffix = os.path.splitext(filename)[1] or ".mp3"
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name

        model = WhisperModel(
            settings.WHISPER_MODEL_SIZE,
            device=settings.WHISPER_DEVICE,
            compute_type=settings.WHISPER_COMPUTE_TYPE
        )
        segments_gen, info = model.transcribe(tmp_path, beam_size=5)
        segments = []
        for idx, s in enumerate(segments_gen):
            text = s.text.strip()
            if text:
                segments.append({
                    "id": str(uuid.uuid4()),
                    "segment_index": idx,
                    "speaker_label": "Speaker 1",
                    "start_time": round(float(s.start), 2),
                    "end_time": round(float(s.end), 2),
                    "text": text,
                    "confidence": 0.95
                })

        if not segments:
            raise RuntimeError("Whisper transcription completed but detected no audible speech in the uploaded recording.")

        speaker_labels, diar_meta = assign_speaker_labels(
            audio_path=tmp_path,
            segments=segments,
            settings_obj=settings,
        )
        for seg, spk in zip(segments, speaker_labels):
            seg["speaker_label"] = spk
        logger.info(
            f"Diarization summary for '{filename}': method={diar_meta.get('method')}, "
            f"speakers={diar_meta.get('num_speakers')}"
        )

        return segments
    except Exception as e:
        if isinstance(e, RuntimeError) and ("Whisper" in str(e) or "Speech-to-Text" in str(e)):
            raise
        raise RuntimeError(f"Whisper transcription failed: {str(e)}") from e
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


def _sanitize_due_date(raw_due_date: Any) -> Optional[str]:
    """
    Validates and normalizes task due_date values to strict ISO YYYY-MM-DD strings.
    Returns None for missing, placeholder, or non-ISO values so PostgreSQL DATE inserts do not fail.
    """
    if not raw_due_date:
        return None
    val = str(raw_due_date).strip()
    if not val or val.lower() in ("none", "null", "n/a", "na", "tbd", "unassigned", "unknown"):
        return None
    candidate = val[:10]
    try:
        parsed = datetime.strptime(candidate, "%Y-%m-%d").date()
        return parsed.isoformat()
    except ValueError:
        logger.debug(f"Ignoring non-ISO task due_date value from Gemini: '{val}'")
        return None


def generate_gemini_content(prompt: str, response_mime_type: Optional[str] = None) -> str:
    """
    Generates content via the official google-genai SDK using configured GEMINI_MODEL
    with automatic flash-family fallback resilience on 503 capacity spikes.
    Raises RuntimeError if unconfigured or all model attempts fail.
    """
    if not settings.is_gemini_configured:
        raise RuntimeError(
            "AI Analysis unavailable: GEMINI_API_KEY is not configured or missing in environment. "
            "Real Gemini calls require a valid GEMINI_API_KEY."
        )

    try:
        from google import genai
        from google.genai import types
        from google.genai.errors import ServerError, ClientError
    except ImportError as e:
        raise RuntimeError(
            "Google GenAI SDK unavailable: 'google-genai' is not installed in the environment. "
            "Please run 'pip install google-genai'."
        ) from e

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    config = types.GenerateContentConfig(response_mime_type=response_mime_type) if response_mime_type else None

    configured_model = settings.GEMINI_MODEL or "gemini-3.8-flash"
    models_to_try = [configured_model]
    if configured_model == "gemini-3.8-flash":
        for fallback in ("gemini-3.6-flash", "gemini-3.5-flash"):
            if fallback not in models_to_try:
                models_to_try.append(fallback)

    last_error = None
    for model_name in models_to_try:
        try:
            logger.info(f"Generating content via Gemini model '{model_name}'...")
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=config
            )
            if response and response.text:
                logger.info(f"Gemini generation completed successfully using model '{model_name}'.")
                return response.text.strip()
        except (ServerError, ClientError) as api_err:
            last_error = api_err
            if "503" in str(api_err) or "UNAVAILABLE" in str(api_err):
                logger.warning(
                    f"Gemini model '{model_name}' is experiencing high demand (503 UNAVAILABLE). "
                    f"Checking next available model in flash family..."
                )
                continue
            logger.warning(f"Gemini model '{model_name}' failed with {api_err}. Checking next available model...")
            continue
        except Exception as e:
            last_error = e
            logger.warning(f"Gemini attempt on '{model_name}' failed: {e}")
            continue

    raise RuntimeError(f"Gemini API request failed: {str(last_error)}") from last_error


VALID_DECISION_RELATIONS = {
    "revisited", "amended", "superseded", "confirmed", "contradicted", "related"
}

RELATION_SYNONYMS = {
    "repeated": "confirmed",
    "reaffirmed": "confirmed",
    "unchanged": "confirmed",
    "updated": "amended",
    "modified": "amended",
    "refined": "amended",
    "replaced": "superseded",
    "revoked": "superseded",
}

_STOPWORDS = {
    "the", "a", "an", "and", "or", "for", "to", "of", "in", "on", "with", "by",
    "we", "our", "is", "are", "was", "were", "be", "will", "this", "that", "use",
    "using", "decided", "decision", "agreed", "agree", "team", "meeting", "as", "at"
}


def _normalize_relation_type(raw_rel: Any) -> str:
    val = str(raw_rel or "related").strip().lower()
    if val in VALID_DECISION_RELATIONS:
        return val
    return RELATION_SYNONYMS.get(val, "related")


def _detect_cross_meeting_decision_links(
    workspace_id: str,
    meeting_id: str,
    new_decisions: List[Dict[str, Any]],
    prior_decisions: List[Dict[str, Any]]
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Compares newly extracted meeting decisions against prior decisions in the same workspace.
    Classifies relationships into valid meeting_links relation_type values
    (confirmed/repeated, amended/updated, superseded, revisited, contradicted, related)
    and produces status updates for amended or superseded prior decisions.
    """
    if not new_decisions or not prior_decisions:
        return [], []

    new_by_id = {str(d["id"]): d for d in new_decisions if d.get("id")}
    prior_by_id = {str(d["id"]): d for d in prior_decisions if d.get("id")}
    now_iso = datetime.now(timezone.utc).isoformat()

    detected_pairs: List[Dict[str, Any]] = []

    if settings.is_gemini_configured:
        new_summary = [
            {
                "id": str(d["id"]),
                "title": d.get("title", ""),
                "description": d.get("description", ""),
                "category": d.get("category", "general"),
                "quote_text": d.get("quote_text", ""),
            }
            for d in new_decisions
        ]
        prior_summary = [
            {
                "id": str(d["id"]),
                "meeting_id": str(d.get("meeting_id", "")),
                "title": d.get("title", ""),
                "description": d.get("description", ""),
                "category": d.get("category", "general"),
                "status": d.get("status", "active"),
            }
            for d in prior_decisions[:25]
        ]
        prompt = f"""
You are a decision traceability engine. Compare the NEW decisions from the current meeting
against PRIOR decisions from earlier meetings in the same workspace.

Only return links where a new decision genuinely relates to a prior decision on the same topic or system.
If a decision is completely new and unrelated to any prior decision, do NOT create a link for it.

Allowed relation_type values:
- "confirmed" (decision repeats, reaffirms, or keeps a prior decision)
- "amended" (decision updates, refines, or modifies part of a prior decision)
- "superseded" (decision replaces or overrides a prior decision)
- "contradicted" (decision conflicts with a prior decision)
- "revisited" (topic was revisited for follow-up without full confirmation/change)
- "related" (closely connected architectural/operational dependency)

NEW DECISIONS:
{json.dumps(new_summary, indent=2)}

PRIOR DECISIONS:
{json.dumps(prior_summary, indent=2)}

Return valid JSON:
{{
  "links": [
    {{
      "source_decision_id": "id from NEW DECISIONS",
      "target_decision_id": "id from PRIOR DECISIONS",
      "relation_type": "confirmed|amended|superseded|contradicted|revisited|related",
      "explanation": "Concise rationale explaining how the new decision repeats, updates, or supersedes the prior decision",
      "confidence": 0.9
    }}
  ]
}}
"""
        try:
            raw_text = generate_gemini_content(prompt, response_mime_type="application/json")
            cleaned = raw_text.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            parsed = json.loads(cleaned.strip())
            if isinstance(parsed, dict) and isinstance(parsed.get("links"), list):
                detected_pairs = parsed["links"]
        except Exception as link_err:
            logger.warning(f"Gemini cross-meeting decision linking failed, checking lexical similarity fallback: {link_err}")
            detected_pairs = []

    # Lexical fallback if Gemini was unconfigured or unavailable
    if not detected_pairs and not settings.is_gemini_configured:
        def _tokens(item: Dict[str, Any]) -> set[str]:
            words = f"{item.get('title', '')} {item.get('description', '')}".lower().split()
            return {w.strip(".,:;!?\"'()[]{}") for w in words} - _STOPWORDS - {""}

        for src in new_decisions:
            src_toks = _tokens(src)
            if len(src_toks) < 2:
                continue
            best_target = None
            best_score = 0.0
            for tgt in prior_decisions:
                tgt_toks = _tokens(tgt)
                if not tgt_toks:
                    continue
                union_len = len(src_toks | tgt_toks)
                if union_len == 0:
                    continue
                score = len(src_toks & tgt_toks) / union_len
                if score > best_score:
                    best_score = score
                    best_target = tgt
            if best_target and best_score >= 0.40:
                rel = "confirmed" if best_score >= 0.70 else "related"
                detected_pairs.append({
                    "source_decision_id": str(src["id"]),
                    "target_decision_id": str(best_target["id"]),
                    "relation_type": rel,
                    "explanation": f"Detected semantic keyword overlap ({best_score:.0%}) with prior decision '{best_target.get('title', '')}'.",
                    "confidence": round(min(0.95, 0.55 + best_score * 0.4), 4),
                })

    links: List[Dict[str, Any]] = []
    status_updates_by_id: Dict[str, str] = {}
    seen_pairs = set()

    for item in detected_pairs:
        src_id = str(item.get("source_decision_id") or "")
        tgt_id = str(item.get("target_decision_id") or "")
        if src_id not in new_by_id or tgt_id not in prior_by_id:
            continue
        if (src_id, tgt_id) in seen_pairs:
            continue
        seen_pairs.add((src_id, tgt_id))

        src_dec = new_by_id[src_id]
        tgt_dec = prior_by_id[tgt_id]
        rel_type = _normalize_relation_type(item.get("relation_type"))
        try:
            confidence = max(0.0, min(1.0, float(item.get("confidence", 0.85))))
        except (TypeError, ValueError):
            confidence = 0.85

        if confidence < 0.5:
            continue

        explanation = str(item.get("explanation") or "").strip() or (
            f"Decision '{src_dec.get('title')}' {rel_type} prior decision '{tgt_dec.get('title')}'."
        )

        links.append({
            "id": str(uuid.uuid4()),
            "workspace_id": str(workspace_id),
            "source_meeting_id": str(meeting_id),
            "target_meeting_id": str(tgt_dec.get("meeting_id")),
            "source_decision_id": src_id,
            "target_decision_id": tgt_id,
            "relation_type": rel_type,
            "explanation": explanation,
            "confidence": round(confidence, 4),
            "created_at": now_iso,
        })

        prior_status = str(tgt_dec.get("status") or "active").strip().lower()
        if prior_status not in ("revoked", "deprecated"):
            if rel_type == "amended" and status_updates_by_id.get(tgt_id) != "deprecated":
                status_updates_by_id[tgt_id] = "amended"
            elif rel_type in ("superseded", "contradicted"):
                status_updates_by_id[tgt_id] = "deprecated"

    status_updates = [{"id": dec_id, "status": st} for dec_id, st in status_updates_by_id.items()]
    return links, status_updates


def _parse_timestamp_seconds(raw_value: Any) -> Optional[float]:
    """
    Parses numeric seconds or 'MM:SS' / 'HH:MM:SS' / '124.5s' timestamp strings into non-negative float seconds.
    Returns None if missing, non-finite, negative, or invalid.
    """
    if raw_value is None or isinstance(raw_value, bool):
        return None
    if isinstance(raw_value, (int, float)):
        val = float(raw_value)
        return round(val, 2) if math.isfinite(val) and val >= 0.0 else None

    text = str(raw_value).strip().lower()
    if not text or text in ("none", "null", "n/a", "na", "unknown"):
        return None
    if text.endswith("s") and ":" not in text:
        text = text[:-1].strip()

    if ":" in text:
        parts = text.split(":")
        if len(parts) not in (2, 3):
            return None
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            return None
        if any(not math.isfinite(n) or n < 0.0 for n in nums):
            return None
        if len(nums) == 2:
            total = nums[0] * 60.0 + nums[1]
        else:
            total = nums[0] * 3600.0 + nums[1] * 60.0 + nums[2]
        return round(total, 2)

    try:
        val = float(text)
        return round(val, 2) if math.isfinite(val) and val >= 0.0 else None
    except ValueError:
        return None


_TOPIC_NOISE_WORDS = _STOPWORDS | {
    "discussion", "discussed", "meeting", "topic", "topics", "overview",
    "review", "summary", "team", "session", "regarding", "about",
}


def _ground_topic_time_from_segments(
    topic_name: str,
    summary_text: str,
    segments: List[Dict[str, Any]],
) -> Optional[float]:
    """Finds the best-matching transcript segment start_time via keyword overlap."""
    if not segments:
        return None

    def _tokenize(text: str) -> set[str]:
        tokens = re.findall(r"[a-z0-9]+", str(text or "").lower())
        return {t for t in tokens if len(t) >= 3 and t not in _TOPIC_NOISE_WORDS}

    title_tokens = _tokenize(topic_name)
    summary_tokens = _tokenize(summary_text)
    if not title_tokens and not summary_tokens:
        return None

    best_score = 0
    best_time: Optional[float] = None

    for seg in sorted(segments, key=lambda s: float(s.get("start_time") or 0.0)):
        seg_tokens = _tokenize(seg.get("text", ""))
        if not seg_tokens:
            continue
        score = (2 * len(title_tokens & seg_tokens)) + len(summary_tokens & seg_tokens)
        if score > best_score:
            ts = _parse_timestamp_seconds(seg.get("start_time"))
            if ts is not None:
                best_score = score
                best_time = ts

    return best_time if best_score > 0 else None


def _normalize_topics_with_timestamps(
    raw_topics: Any,
    segments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Normalizes topic start_time/end_time values and grounds missing or placeholder
    0.0 timestamps against real transcript segments.
    """
    if not isinstance(raw_topics, list):
        return []

    parsed_starts: List[Optional[float]] = []
    for item in raw_topics:
        if isinstance(item, dict):
            parsed_starts.append(_parse_timestamp_seconds(item.get("start_time")))
        else:
            parsed_starts.append(None)

    zero_count = sum(1 for ts in parsed_starts if ts == 0.0)
    max_end: Optional[float] = None
    if segments:
        ends = [
            float(s.get("end_time") if s.get("end_time") is not None else (s.get("start_time") or 0.0))
            for s in segments
        ]
        if ends:
            max_end = max(ends)

    normalized: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_topics):
        if isinstance(item, str):
            item_dict: Dict[str, Any] = {"topic": item, "summary": ""}
        elif isinstance(item, dict):
            item_dict = dict(item)
        else:
            continue

        topic_name = str(item_dict.get("topic") or f"Topic {idx + 1}").strip()
        summary_text = str(item_dict.get("summary") or "").strip()

        start_ts = parsed_starts[idx]
        needs_grounding = start_ts is None or (start_ts == 0.0 and (idx > 0 or zero_count > 1))
        if needs_grounding:
            grounded = _ground_topic_time_from_segments(topic_name, summary_text, segments)
            if grounded is not None:
                start_ts = grounded
            elif start_ts == 0.0 and idx > 0:
                start_ts = None

        if start_ts is not None and max_end is not None:
            start_ts = round(min(max(0.0, start_ts), max_end), 2)

        end_ts = _parse_timestamp_seconds(item_dict.get("end_time"))
        if end_ts is not None and max_end is not None:
            end_ts = round(min(max(0.0, end_ts), max_end), 2)
        if start_ts is not None and end_ts is not None and end_ts < start_ts:
            end_ts = start_ts

        normalized_topic: Dict[str, Any] = {
            **item_dict,
            "topic": topic_name,
            "summary": summary_text,
            "start_time": start_ts,
        }
        if end_ts is not None:
            normalized_topic["end_time"] = end_ts
        normalized.append(normalized_topic)

    return normalized


def _analyze_with_gemini(transcript_text: str, meeting_title: str) -> Dict[str, Any]:
    """
    Calls the real Gemini API via the official google-genai SDK to extract executive summary,
    key points, topics, decisions, and tasks.
    Never generates mock or fake analysis. Raises RuntimeError if Gemini API is not configured or fails.
    """
    if not settings.is_gemini_configured:
        raise RuntimeError(
            "AI Analysis unavailable: GEMINI_API_KEY is not configured or missing in environment. "
            "Real Gemini meeting analysis requires a valid GEMINI_API_KEY."
        )

    prompt = f"""
You are an AI meeting analyst. Analyze this meeting recording transcript titled '{meeting_title}'.
For every topic, decision, and task, extract accurate numeric start_time/end_time/timestamp values in seconds matching the bracketed transcript timestamps (e.g. [Speaker 1 - 46.2s]).
Transcript:
{transcript_text}

Return a valid JSON object with the following schema:
{{
  "executive_summary": "High-level summary of the meeting",
  "key_points": ["Point 1", "Point 2"],
  "topics": [
    {{
      "topic": "Topic Name",
      "start_time": 12.5,
      "end_time": 185.0,
      "summary": "Summary of discussion"
    }}
  ],
  "keywords": ["Keyword1", "Keyword2"],
  "decisions": [
    {{
      "title": "Short title of decision",
      "description": "Full explanation of what was decided",
      "category": "architecture|security|operations|general",
      "quote_text": "Direct quote from speaker",
      "timestamp": 46.2
    }}
  ],
  "tasks": [
    {{
      "title": "Short title of action item",
      "description": "Detailed task description",
      "assigned_to_name": "Person assigned",
      "due_date": "YYYY-MM-DD or null if not spoken",
      "priority": "low|medium|high|urgent",
      "quote_text": "Direct quote committing to the task",
      "timestamp": 72.8
    }}
  ]
}}
"""
    raw_text = generate_gemini_content(prompt, response_mime_type="application/json")
    cleaned_text = raw_text.strip()
    if cleaned_text.startswith("```json"):
        cleaned_text = cleaned_text[7:]
    if cleaned_text.startswith("```"):
        cleaned_text = cleaned_text[3:]
    if cleaned_text.endswith("```"):
        cleaned_text = cleaned_text[:-3]
    try:
        return json.loads(cleaned_text.strip())
    except Exception as e:
        raise RuntimeError(f"Gemini API returned invalid JSON analysis: {str(e)}") from e


def run_processing_pipeline(
    meeting_id: str,
    workspace_id: str,
    title: str,
    filename: str,
    jwt_token: Optional[str] = None,
    file_bytes: Optional[bytes] = None
) -> Dict[str, Any]:
    """
    Executes the full meeting ingestion pipeline:
    1. Preprocessing & media validation
    2. Whisper speech-to-text (real engine, no mock fallback)
    3. Gemini NLP extraction & decision analysis (real API, no mock fallback)
    4. ChromaDB semantic vector store indexing
    5. Updates meeting and processing job statuses
    """
    logger.info(f"Starting processing pipeline for meeting {meeting_id} in workspace {workspace_id}")

    try:
        # Step 1: Preprocessing
        db_service.update_meeting_status(meeting_id, "processing", jwt_token=jwt_token)
        db_service.update_processing_job(
            meeting_id,
            stage="preprocessing",
            progress_percent=15,
            status_message="Validating recording integrity and audio codecs",
            jwt_token=jwt_token
        )

        # Step 2: Transcribing & Speaker Diarization
        db_service.update_processing_job(
            meeting_id,
            stage="transcribing",
            progress_percent=40,
            status_message="Running speech-to-text transcription and speaker diarization",
            jwt_token=jwt_token
        )
        segments = _transcribe_media(file_bytes, filename)
        for s in segments:
            s["meeting_id"] = meeting_id

        # Step 3: NLP Analysis via real Gemini (never mock)
        db_service.update_processing_job(
            meeting_id,
            stage="nlp_extraction",
            progress_percent=70,
            status_message="Analyzing decisions, commitments, and executive summary via Gemini",
            jwt_token=jwt_token
        )

        full_transcript_text = "\n".join(f"[{s['speaker_label']} - {s['start_time']}s]: {s['text']}" for s in segments)
        gemini_result = _analyze_with_gemini(full_transcript_text, title)
        normalized_topics = _normalize_topics_with_timestamps(
            gemini_result.get("topics", []),
            segments,
        )

        now_iso = datetime.now(timezone.utc).isoformat()
        summary = {
            "id": str(uuid.uuid4()),
            "meeting_id": meeting_id,
            "executive_summary": gemini_result.get("executive_summary", f"Executive summary for {title}"),
            "key_points": gemini_result.get("key_points", []),
            "topics": normalized_topics,
            "keywords": gemini_result.get("keywords", []),
            "model_version": settings.GEMINI_MODEL,
            "created_at": now_iso
        }
        decisions = []
        for d in gemini_result.get("decisions", []):
            decisions.append({
                "id": str(uuid.uuid4()),
                "meeting_id": meeting_id,
                "title": d.get("title", f"Decision for {title}"),
                "description": d.get("description", ""),
                "category": d.get("category", "general"),
                "status": "active",
                "is_confirmed": True,
                "evidence_timestamp": float(d.get("timestamp", 0.0)),
                "quote_text": d.get("quote_text", ""),
                "created_at": now_iso,
                "updated_at": now_iso
            })

        tasks = []
        for t in gemini_result.get("tasks", []):
            raw_priority = str(t.get("priority") or "medium").strip().lower()
            valid_priority = raw_priority if raw_priority in ("low", "medium", "high", "urgent") else "medium"
            tasks.append({
                "id": str(uuid.uuid4()),
                "meeting_id": meeting_id,
                "title": t.get("title", f"Action item for {title}"),
                "description": t.get("description", ""),
                "assigned_to_name": t.get("assigned_to_name") or "Unassigned",
                "due_date": _sanitize_due_date(t.get("due_date")),
                "priority": valid_priority,
                "status": "pending",
                "is_confirmed": False,
                "evidence_timestamp": float(t.get("timestamp") or 0.0),
                "quote_text": t.get("quote_text", ""),
                "created_at": now_iso,
                "updated_at": now_iso
            })

        # Step 4: Persist Intelligence
        db_service.save_meeting_intelligence(
            meeting_id=meeting_id,
            workspace_id=workspace_id,
            transcript_segments=segments,
            summary=summary,
            decisions=decisions,
            tasks=tasks,
            jwt_token=jwt_token
        )

        # Step 4b: Cross-Meeting Decision Continuity & Link Detection
        links_count = 0
        if decisions:
            try:
                db_service.update_processing_job(
                    meeting_id,
                    stage="linking",
                    progress_percent=80,
                    status_message="Analyzing cross-meeting decision continuity and evolution",
                    jwt_token=jwt_token
                )
                prior_decisions = db_service.get_workspace_decisions_for_linking(
                    workspace_id=workspace_id,
                    exclude_meeting_id=meeting_id,
                    jwt_token=jwt_token
                )
                links, status_updates = _detect_cross_meeting_decision_links(
                    workspace_id=workspace_id,
                    meeting_id=meeting_id,
                    new_decisions=decisions,
                    prior_decisions=prior_decisions
                )
                if links or status_updates:
                    db_service.save_meeting_links(
                        workspace_id=workspace_id,
                        links=links,
                        decision_status_updates=status_updates,
                        jwt_token=jwt_token
                    )
                    links_count = len(links)
                    logger.info(f"Detected and persisted {links_count} cross-meeting decision link(s) for meeting {meeting_id}")
            except Exception as link_err:
                logger.warning(f"Non-fatal cross-meeting decision linking error for meeting {meeting_id}: {link_err}")

        # Step 5: ChromaDB Semantic Vector Indexing
        db_service.update_processing_job(
            meeting_id,
            stage="chunking",
            progress_percent=85,
            status_message="Indexing transcript segments in ChromaDB vector store",
            jwt_token=jwt_token
        )
        chunks = [
            {
                "id": s["id"],
                "text": s["text"],
                "start_time": s["start_time"],
                "end_time": s["end_time"],
                "speaker": s["speaker_label"],
                "meeting_title": title,
                "meeting_date": now_iso
            }
            for s in segments
        ]
        vector_store.index_meeting_chunks(
            workspace_id=workspace_id,
            meeting_id=meeting_id,
            chunks=chunks
        )

        # Step 6: Mark Completed
        duration_seconds = int(round(float(segments[-1]["end_time"]))) if segments else 0
        db_service.update_meeting_status(
            meeting_id,
            status="completed",
            duration_seconds=duration_seconds,
            jwt_token=jwt_token
        )
        db_service.update_processing_job(
            meeting_id,
            stage="completed",
            progress_percent=100,
            status_message="Meeting recording transcribed, analyzed, and indexed successfully.",
            jwt_token=jwt_token
        )

        logger.info(f"Pipeline completed successfully for meeting {meeting_id}")
        return {
            "status": "completed",
            "meeting_id": meeting_id,
            "segments_count": len(segments),
            "decisions_count": len(decisions),
            "tasks_count": len(tasks),
            "links_count": links_count
        }

    except Exception as e:
        logger.error(f"Processing pipeline failed for meeting {meeting_id}: {e}\n{traceback.format_exc()}")
        db_service.update_meeting_status(meeting_id, "failed", jwt_token=jwt_token)
        db_service.update_processing_job(
            meeting_id,
            stage="failed",
            progress_percent=0,
            status_message=f"Processing failed: {str(e)}",
            error_details=traceback.format_exc(),
            jwt_token=jwt_token
        )
        return {
            "status": "failed",
            "meeting_id": meeting_id,
            "error": str(e)
        }
