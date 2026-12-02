"""
Verification Suite for Multi-Speaker Diarization & Discussion Topic Timestamps:
1. Offline acoustic clustering separates 1, 2, 3, and 4 speakers accurately and labels chronologically.
2. Optional Pyannote tier aligns diarization turns chronologically when configured.
3. Failures / disabled diarization fall back transparently to uniform 'Speaker 1' (never idx % 2).
4. Pipeline preserves >2 speaker labels across transcript_segments, Gemini prompt, ChromaDB, and detail API.
5. Discussion topic timestamps parse, normalize, and ground against transcript segments cleanly.
"""

import os
import sys
import types
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.config import settings
from app.db.database_service import DatabaseService
from app.services import diarization
from app.services import processing_pipeline as pipeline


def _synth_voice(duration_sec: float, f0: float, formants: tuple[float, float, float], sr: int = 16000, seed: int = 0) -> np.ndarray:
    """Generates a deterministic voiced speech-like waveform with fundamental F0 and vocal-tract formants."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(duration_sec * sr), dtype=np.float64) / sr
    # Slight pitch drift simulating natural intonation
    f0_inst = f0 * (1.0 + 0.03 * np.sin(2.0 * np.pi * 1.3 * t))
    phase = 2.0 * np.pi * np.cumsum(f0_inst) / sr

    # Harmonic buzz reshaped by three vocal-tract resonance bands
    sig = np.zeros_like(t)
    for harmonic in range(1, 16):
        freq = harmonic * f0
        if freq >= sr * 0.45:
            break
        amp = 0.15 / harmonic
        for fc, bw, gain in zip(formants, (90.0, 140.0, 220.0), (1.0, 0.7, 0.45)):
            amp += gain * np.exp(-0.5 * ((freq - fc) / bw) ** 2)
        sig += amp * np.sin(harmonic * phase + rng.uniform(0, 0.2))

    # Syllabic amplitude envelope
    env = 0.65 + 0.35 * np.sin(2.0 * np.pi * 3.2 * t + seed)
    sig = sig * env + 0.005 * rng.normal(size=len(t))
    peak = np.max(np.abs(sig)) or 1.0
    return (0.7 * sig / peak).astype(np.float32)


def _build_multi_speaker_audio(speaker_profiles, sequence, seg_dur: float = 2.2, sr: int = 16000):
    chunks = []
    segments = []
    cursor = 0.0
    for idx, spk_idx in enumerate(sequence):
        f0, formants = speaker_profiles[spk_idx]
        wav = _synth_voice(seg_dur, f0=f0, formants=formants, sr=sr, seed=idx + 1)
        chunks.append(wav)
        segments.append({
            "id": str(uuid.uuid4()),
            "segment_index": idx,
            "start_time": round(cursor, 2),
            "end_time": round(cursor + seg_dur, 2),
            "text": f"Segment {idx} spoken turn.",
        })
        cursor += seg_dur
    return np.concatenate(chunks), sr, segments


PROFILES = [
    (110.0, (480.0, 1320.0, 2450.0)),   # Speaker profile A (deep male-like)
    (225.0, (740.0, 2050.0, 3150.0)),   # Speaker profile B (female-like)
    (155.0, (360.0, 1780.0, 2850.0)),   # Speaker profile C (mid tenor/bright)
    (270.0, (900.0, 2350.0, 3550.0)),   # Speaker profile D (high voice / distinct formants)
]


# ---------------------------------------------------------------------------
# 1. Multi-Speaker Acoustic Diarization Tests (1, 2, 3, and 4 Speakers)
# ---------------------------------------------------------------------------

def test_diarization_single_speaker_stays_speaker_1():
    samples, sr, segments = _build_multi_speaker_audio(PROFILES, [0, 0, 0, 0, 0, 0])
    labels, meta = diarization.diarize_segments_acoustic(samples, sr, segments, max_speakers=8)
    assert meta["num_speakers"] == 1
    assert set(labels) == {"Speaker 1"}


def test_diarization_two_speakers_not_parity_alternating():
    # Non-alternating speaker order [0, 0, 1, 0, 1, 1] would fail idx % 2 completely
    sequence = [0, 0, 1, 0, 1, 1]
    samples, sr, segments = _build_multi_speaker_audio(PROFILES, sequence)
    labels, meta = diarization.diarize_segments_acoustic(samples, sr, segments, max_speakers=8)
    assert meta["num_speakers"] == 2
    assert labels == ["Speaker 1", "Speaker 1", "Speaker 2", "Speaker 1", "Speaker 2", "Speaker 2"]


def test_diarization_three_speakers_chronological():
    sequence = [0, 1, 2, 0, 2, 1, 2]
    samples, sr, segments = _build_multi_speaker_audio(PROFILES, sequence)
    labels, meta = diarization.diarize_segments_acoustic(samples, sr, segments, max_speakers=8)
    assert meta["num_speakers"] == 3
    assert labels == [
        "Speaker 1",
        "Speaker 2",
        "Speaker 3",
        "Speaker 1",
        "Speaker 3",
        "Speaker 2",
        "Speaker 3",
    ]


def test_diarization_four_speakers_ami_style():
    sequence = [0, 1, 2, 3, 1, 0, 3, 2, 3]
    samples, sr, segments = _build_multi_speaker_audio(PROFILES, sequence)
    labels, meta = diarization.diarize_segments_acoustic(samples, sr, segments, max_speakers=8)
    assert meta["num_speakers"] == 4
    assert labels == [
        "Speaker 1",
        "Speaker 2",
        "Speaker 3",
        "Speaker 4",
        "Speaker 2",
        "Speaker 1",
        "Speaker 4",
        "Speaker 3",
        "Speaker 4",
    ]


# ---------------------------------------------------------------------------
# 2. Pyannote Tier & Failure Fallback Tests
# ---------------------------------------------------------------------------

def test_optional_pyannote_diarization_aligns_chronologically():
    class FakeTurn:
        def __init__(self, start, end):
            self.start = start
            self.end = end

    class FakeAnnotation:
        def itertracks(self, yield_label=True):
            return [
                (FakeTurn(0.0, 5.0), None, "SPEAKER_02"),
                (FakeTurn(5.0, 10.0), None, "SPEAKER_00"),
                (FakeTurn(10.0, 15.0), None, "SPEAKER_03"),
                (FakeTurn(15.0, 20.0), None, "SPEAKER_02"),
            ]

    fake_pipeline_cls = MagicMock()
    fake_pipeline_cls.from_pretrained.return_value = MagicMock(return_value=FakeAnnotation())
    fake_pyannote = types.ModuleType("pyannote")
    fake_pyannote_audio = types.ModuleType("pyannote.audio")
    fake_pyannote_audio.Pipeline = fake_pipeline_cls

    segments = [
        {"start_time": 0.2, "end_time": 4.8, "text": "Opening"},
        {"start_time": 5.1, "end_time": 9.8, "text": "Second person"},
        {"start_time": 10.2, "end_time": 14.7, "text": "Third person"},
        {"start_time": 15.2, "end_time": 19.5, "text": "First person again"},
    ]

    cfg = SimpleNamespace(
        ENABLE_SPEAKER_DIARIZATION=True,
        MAX_DIARIZATION_SPEAKERS=6,
        HUGGINGFACE_TOKEN="hf_test_token",
    )

    with patch.dict(sys.modules, {"pyannote": fake_pyannote, "pyannote.audio": fake_pyannote_audio}):
        labels, meta = diarization.assign_speaker_labels("dummy.wav", segments, settings_obj=cfg)

    assert meta["method"] == "pyannote"
    assert meta["num_speakers"] == 3
    assert labels == ["Speaker 1", "Speaker 2", "Speaker 3", "Speaker 1"]


def test_default_config_uses_neutral_speaker_1_fallback_without_acoustic_clustering():
    assert settings.ENABLE_EXPERIMENTAL_ACOUSTIC_DIARIZATION is False
    samples, sr, segments = _build_multi_speaker_audio(PROFILES, [0, 1, 2, 3])
    with patch("app.services.diarization.decode_audio_mono_16k") as decode_mock:
        labels, meta = diarization.assign_speaker_labels("meeting.mp3", segments, settings_obj=settings)

    decode_mock.assert_not_called()
    assert meta["method"] == "fallback"
    assert meta["num_speakers"] == 1
    assert labels == ["Speaker 1", "Speaker 1", "Speaker 1", "Speaker 1"]


def test_diarization_fallback_never_fabricates_alternating_speakers():
    segments = [
        {"start_time": 0.0, "end_time": 3.0, "text": "First"},
        {"start_time": 3.0, "end_time": 6.0, "text": "Second"},
        {"start_time": 6.0, "end_time": 9.0, "text": "Third"},
    ]
    cfg = SimpleNamespace(
        ENABLE_SPEAKER_DIARIZATION=True,
        ENABLE_EXPERIMENTAL_ACOUSTIC_DIARIZATION=True,
        MAX_DIARIZATION_SPEAKERS=8,
        HUGGINGFACE_TOKEN="",
    )
    with patch("app.services.diarization.decode_audio_mono_16k", side_effect=RuntimeError("codec error")):
        labels, meta = diarization.assign_speaker_labels("broken.mp3", segments, settings_obj=cfg)

    assert meta["method"] == "fallback"
    assert "limitation" in meta
    assert labels == ["Speaker 1", "Speaker 1", "Speaker 1"]


# ---------------------------------------------------------------------------
# 3. Topic Timestamps Parsing, Grounding & Pipeline Propagation Tests
# ---------------------------------------------------------------------------

def test_parse_timestamp_seconds_handles_formats_and_invalid():
    assert pipeline._parse_timestamp_seconds(45.2) == 45.2
    assert pipeline._parse_timestamp_seconds("124.5s") == 124.5
    assert pipeline._parse_timestamp_seconds("02:04") == 124.0
    assert pipeline._parse_timestamp_seconds("01:02:04") == 3724.0
    assert pipeline._parse_timestamp_seconds(None) is None
    assert pipeline._parse_timestamp_seconds(-5) is None
    assert pipeline._parse_timestamp_seconds("invalid") is None
    assert pipeline._parse_timestamp_seconds(True) is None


def test_normalize_topics_grounds_missing_and_placeholder_timestamps():
    segments = [
        {"start_time": 0.0, "end_time": 25.0, "text": "Welcome to sprint planning and roadmap alignment."},
        {"start_time": 125.5, "end_time": 190.0, "text": "Let us evaluate Redis caching latency and memory limits."},
        {"start_time": 340.0, "end_time": 420.0, "text": "Finally let us review database backup retention policy."},
    ]

    raw_topics = [
        {"topic": "Roadmap Alignment", "start_time": 0.0, "summary": "Sprint planning overview"},
        {"topic": "Redis Caching Latency", "summary": "Discussed cache memory limits"},
        {"topic": "Database Backup Policy", "start_time": 0.0, "summary": "Retention schedule"},
        {"topic": "Completely Unmentioned Topic", "summary": "Quantum propulsion"},
    ]

    normalized = pipeline._normalize_topics_with_timestamps(raw_topics, segments)
    assert normalized[0]["start_time"] == 0.0
    assert normalized[1]["start_time"] == 125.5
    assert normalized[2]["start_time"] == 340.0
    assert normalized[3]["start_time"] is None


def test_pipeline_preserves_multi_speaker_labels_and_topic_timestamps():
    db = DatabaseService()
    ws_id = "00000000-0000-0000-0000-000000000010"
    user_id = "00000000-0000-0000-0000-000000000001"
    meeting_id = str(uuid.uuid4())

    db.create_meeting_upload(
        meeting_id=meeting_id,
        workspace_id=ws_id,
        created_by=user_id,
        title="AMI Product Design Session",
        filename="ami_sample.mp3",
        file_size=4096,
        mime_type="audio/mpeg",
        storage_path=f"{ws_id}/{meeting_id}/ami_sample.mp3",
        file_bytes=b"dummy",
    )

    samples, sr, base_segments = _build_multi_speaker_audio(PROFILES, [0, 1, 2, 3, 2, 1, 0, 3])
    base_segments[0]["text"] = "As project manager let us review industrial design."
    base_segments[1]["text"] = "As user interface designer we need simple buttons."
    base_segments[2]["text"] = "Marketing expects curved ergonomic casing."
    base_segments[3]["text"] = "Power budget should target rechargeable batteries."
    base_segments[4]["text"] = "Packaging should match the ergonomic shell."
    base_segments[5]["text"] = "Button layout fits inside the slim bezel."
    base_segments[6]["text"] = "Let us lock the sprint milestone date."
    base_segments[7]["text"] = "Hardware confirmed the lithium cell specification."

    whisper_segments = [
        SimpleNamespace(start=s["start_time"], end=s["end_time"], text=s["text"])
        for s in base_segments
    ]
    fake_model = MagicMock()
    fake_model.transcribe.return_value = (whisper_segments, SimpleNamespace(language="en"))
    fake_fw_module = types.ModuleType("faster_whisper")
    fake_fw_module.WhisperModel = MagicMock(return_value=fake_model)

    captured_prompts = []

    def fake_gemini(prompt_text, title):
        captured_prompts.append(prompt_text)
        return {
            "executive_summary": "Four-person design review.",
            "key_points": ["Ergonomic UI and power budget aligned."],
            "topics": [
                {"topic": "Industrial Design", "start_time": 0.0, "end_time": 2.2, "summary": "Initial scope"},
                {"topic": "Ergonomic Casing", "summary": "Marketing feedback on casing"},
                {"topic": "Rechargeable Batteries", "start_time": "0:06", "summary": "Battery budget"},
            ],
            "keywords": ["Design", "UI", "Battery"],
            "decisions": [],
            "tasks": [],
        }

    indexed_chunks = []

    with patch.object(pipeline, "db_service", db), patch.object(
        settings, "ENABLE_EXPERIMENTAL_ACOUSTIC_DIARIZATION", True
    ), patch.dict(
        sys.modules, {"faster_whisper": fake_fw_module}
    ), patch(
        "app.services.diarization.decode_audio_mono_16k", return_value=(samples, sr)
    ), patch.object(
        pipeline, "_analyze_with_gemini", side_effect=fake_gemini
    ), patch.object(
        pipeline.vector_store,
        "index_meeting_chunks",
        side_effect=lambda workspace_id, meeting_id, chunks: indexed_chunks.extend(chunks) or len(chunks),
    ):
        res = pipeline.run_processing_pipeline(
            meeting_id=meeting_id,
            workspace_id=ws_id,
            title="AMI Product Design Session",
            filename="ami_sample.mp3",
            file_bytes=b"fake audio bytes",
        )

    assert res["status"] == "completed"
    detail = db.get_meeting_detail(meeting_id, user_id)

    speakers = [seg["speaker_label"] for seg in detail["transcript"]]
    expected = ["Speaker 1", "Speaker 2", "Speaker 3", "Speaker 4", "Speaker 3", "Speaker 2", "Speaker 1", "Speaker 4"]
    assert speakers == expected
    assert "[Speaker 3 - " in captured_prompts[0]
    assert "[Speaker 4 - " in captured_prompts[0]
    assert [c["speaker"] for c in indexed_chunks] == expected

    topics = detail["summary"]["topics"]
    assert topics[0]["start_time"] == 0.0
    assert topics[1]["start_time"] == base_segments[2]["start_time"]
    assert topics[2]["start_time"] == 6.0
