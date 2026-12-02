"""
Speaker Diarization Service for Aetheria.

Provides real multi-speaker identification across 1..N speakers:
1. Primary tier: Optional pyannote.audio neural diarization when both
   `pyannote.audio` and `HUGGINGFACE_TOKEN` are configured.
2. Offline tier: Acoustic speaker-embedding clustering using already-installed
   PyAV (`av`), NumPy, SciPy (DCT MFCCs + pitch/spectral features), and
   scikit-learn (`AgglomerativeClustering` + silhouette speaker-count estimation).
3. Transparent fallback: Logs the exact limitation and assigns a uniform
   "Speaker 1" label (never alternating idx % 2 or fabricating identities).
"""

import logging
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.fft import dct
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import silhouette_score

from app.config import settings

logger = logging.getLogger("meeting_platform.diarization")

TARGET_SAMPLE_RATE = 16000
MIN_SEGMENT_DURATION_SEC = 0.25
ANCHOR_MIN_DURATION_SEC = 0.70
SINGLE_SPEAKER_P90_COSINE_THRESHOLD = 0.14
MIN_CENTROID_COSINE_DISTANCE = 0.12
MIN_SILHOUETTE_SCORE = 0.22


@lru_cache(maxsize=8)
def _mel_filterbank(
    sample_rate: int = TARGET_SAMPLE_RATE,
    n_fft: int = 512,
    n_mels: int = 40,
    fmin: float = 80.0,
    fmax: float = 7600.0,
) -> np.ndarray:
    """Builds a triangular Mel filterbank matrix of shape (n_mels, n_fft // 2 + 1)."""
    def hz_to_mel(hz: np.ndarray) -> np.ndarray:
        return 2595.0 * np.log10(1.0 + hz / 700.0)

    def mel_to_hz(mel: np.ndarray) -> np.ndarray:
        return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)

    mel_points = np.linspace(hz_to_mel(np.array([fmin]))[0], hz_to_mel(np.array([fmax]))[0], n_mels + 2)
    hz_points = mel_to_hz(mel_points)
    bins = np.floor((n_fft + 1) * hz_points / sample_rate).astype(int)

    n_freqs = n_fft // 2 + 1
    fbank = np.zeros((n_mels, n_freqs), dtype=np.float64)
    for m in range(1, n_mels + 1):
        left, center, right = bins[m - 1], bins[m], bins[m + 1]
        if center > left:
            for k in range(max(0, left), min(n_freqs, center)):
                fbank[m - 1, k] = (k - left) / float(center - left)
        if right > center:
            for k in range(max(0, center), min(n_freqs, right)):
                fbank[m - 1, k] = (right - k) / float(right - center)
    return fbank


def decode_audio_mono_16k(audio_path: str) -> Tuple[np.ndarray, int]:
    """Decodes an audio/video file to 16 kHz mono float32 samples via PyAV."""
    import av

    resampler = av.AudioResampler(format="flt", layout="mono", rate=TARGET_SAMPLE_RATE)
    chunks: List[np.ndarray] = []

    with av.open(audio_path) as container:
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            raise RuntimeError("No audio stream found in media file.")
        stream = audio_streams[0]
        for frame in container.decode(stream):
            resampled_frames = resampler.resample(frame)
            if not isinstance(resampled_frames, list):
                resampled_frames = [resampled_frames]
            for rf in resampled_frames:
                if rf is None:
                    continue
                arr = rf.to_ndarray()
                chunks.append(arr.reshape(-1).astype(np.float32, copy=False))
        for rf in resampler.resample(None):
            if rf is None:
                continue
            arr = rf.to_ndarray()
            chunks.append(arr.reshape(-1).astype(np.float32, copy=False))

    if not chunks:
        raise RuntimeError("Decoded audio contains zero samples.")

    samples = np.concatenate(chunks)
    if samples.size == 0:
        raise RuntimeError("Decoded audio contains zero samples.")

    peak = float(np.max(np.abs(samples)))
    if peak > 1.0:
        samples = samples / peak
    return samples, TARGET_SAMPLE_RATE


def _estimate_pitch_hz(frame: np.ndarray, sample_rate: int = TARGET_SAMPLE_RATE) -> float:
    """Estimates fundamental frequency (F0) via normalized autocorrelation in [75, 350] Hz."""
    min_lag = max(1, int(sample_rate / 350.0))
    max_lag = min(len(frame) - 1, int(sample_rate / 75.0))
    if max_lag <= min_lag:
        return 0.0

    centered = frame - np.mean(frame)
    energy = float(np.dot(centered, centered))
    if energy <= 1e-9:
        return 0.0

    corr = np.correlate(centered, centered, mode="full")[len(centered) - 1:]
    window_corr = corr[min_lag:max_lag + 1] / energy
    best_offset = int(np.argmax(window_corr))
    if window_corr[best_offset] < 0.30:
        return 0.0
    lag = min_lag + best_offset
    return float(sample_rate / lag)


def extract_segment_embedding(samples: np.ndarray, sample_rate: int = TARGET_SAMPLE_RATE) -> Optional[np.ndarray]:
    """
    Extracts an L2-normalized speaker descriptor combining spectral/MFCC vocal-tract
    shape and pitch/spectral centroid cues over active speech frames.
    """
    if samples is None or len(samples) < int(MIN_SEGMENT_DURATION_SEC * sample_rate):
        return None

    sig = samples.astype(np.float64, copy=False)
    sig = np.append(sig[0], sig[1:] - 0.97 * sig[:-1])

    frame_len = 400
    hop = 160
    if len(sig) < frame_len:
        return None

    n_frames = 1 + (len(sig) - frame_len) // hop
    idx = np.arange(frame_len)[None, :] + np.arange(n_frames)[:, None] * hop
    frames = sig[idx]

    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    rms_thresh = max(1e-4, 0.18 * float(np.max(rms)))
    active_mask = rms >= rms_thresh
    if int(np.sum(active_mask)) < 4:
        active_mask = rms >= max(1e-5, 0.05 * float(np.max(rms)))
    active_frames = frames[active_mask]
    if len(active_frames) < 4:
        return None

    window = np.hanning(frame_len)[None, :]
    windowed = active_frames * window
    n_fft = 512
    spec = np.fft.rfft(windowed, n=n_fft, axis=1)
    power = (np.abs(spec) ** 2) / n_fft

    fbank = _mel_filterbank(sample_rate=sample_rate, n_fft=n_fft, n_mels=40)
    mel_energy = np.maximum(power @ fbank.T, 1e-10)
    log_mel = np.log(mel_energy)
    mfccs = dct(log_mel, type=2, axis=1, norm="ortho")[:, 1:21]

    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)
    power_sum = np.sum(power, axis=1) + 1e-10
    centroid_hz = (power @ freqs) / power_sum
    log_centroid = np.log(np.maximum(centroid_hz, 50.0))

    low_band = np.log(np.mean(power[:, (freqs >= 80) & (freqs < 400)], axis=1) + 1e-10)
    mid_band = np.log(np.mean(power[:, (freqs >= 400) & (freqs < 2000)], axis=1) + 1e-10)
    high_band = np.log(np.mean(power[:, (freqs >= 2000) & (freqs < 7600)], axis=1) + 1e-10)
    band_rel_1 = mid_band - low_band
    band_rel_2 = high_band - mid_band

    step = max(1, len(active_frames) // 25)
    pitches = [_estimate_pitch_hz(f, sample_rate) for f in active_frames[::step]]
    voiced_pitches = [p for p in pitches if p > 0.0]
    pitch_feat = np.log(float(np.median(voiced_pitches))) * 2.5 if voiced_pitches else float(np.mean(log_centroid))

    # Mean-normalized MFCC shape + spectral balance + scaled pitch proxy
    mfcc_mean = np.mean(mfccs, axis=0)
    mfcc_std = np.std(mfccs, axis=0)
    vec = np.concatenate([
        mfcc_mean,
        0.35 * mfcc_std,
        np.array([
            float(np.mean(log_centroid)) * 2.0,
            pitch_feat,
            float(np.mean(band_rel_1)) * 1.5,
            float(np.mean(band_rel_2)) * 1.5,
        ], dtype=np.float64),
    ])

    norm = float(np.linalg.norm(vec))
    if not np.isfinite(norm) or norm <= 1e-9:
        return None
    return vec / norm


def _relabel_chronologically(raw_labels: List[int]) -> List[str]:
    """Maps arbitrary cluster IDs to Speaker 1, Speaker 2, ... in order of first appearance."""
    mapping: Dict[int, str] = {}
    output: List[str] = []
    for cid in raw_labels:
        if cid not in mapping:
            mapping[cid] = f"Speaker {len(mapping) + 1}"
        output.append(mapping[cid])
    return output


def _cosine_distance_matrix(embeddings: np.ndarray) -> np.ndarray:
    sim = np.clip(embeddings @ embeddings.T, -1.0, 1.0)
    return np.maximum(0.0, 1.0 - sim)


def diarize_segments_acoustic(
    samples: np.ndarray,
    sample_rate: int,
    segments: List[Dict[str, Any]],
    max_speakers: int = 8,
) -> Tuple[List[str], Dict[str, Any]]:
    """
    Clusters speech segments by acoustic speaker voice similarity using cosine
    agglomerative clustering with automatic speaker-count estimation (1..max_speakers).
    """
    if not segments:
        return [], {"method": "acoustic_clustering", "num_speakers": 0}

    n_seg = len(segments)
    n_samples = len(samples)
    embeddings: List[Optional[np.ndarray]] = []
    durations: List[float] = []

    for seg in segments:
        start_s = max(0.0, float(seg.get("start_time") or 0.0))
        end_s = max(start_s, float(seg.get("end_time") or start_s))
        durations.append(end_s - start_s)
        i0 = min(n_samples, max(0, int(round(start_s * sample_rate))))
        i1 = min(n_samples, max(i0, int(round(end_s * sample_rate))))
        embeddings.append(extract_segment_embedding(samples[i0:i1], sample_rate=sample_rate))

    anchor_indices = [
        i for i, emb in enumerate(embeddings)
        if emb is not None and durations[i] >= ANCHOR_MIN_DURATION_SEC
    ]
    valid_indices = [i for i, emb in enumerate(embeddings) if emb is not None]
    if len(anchor_indices) < 2:
        anchor_indices = valid_indices

    if len(anchor_indices) < 2:
        return ["Speaker 1"] * n_seg, {
            "method": "acoustic_clustering",
            "num_speakers": 1,
            "limitation": "Insufficient speech segments for multi-speaker separation; assigned Speaker 1.",
        }

    anchor_mat = np.vstack([embeddings[i] for i in anchor_indices])
    dist_mat = _cosine_distance_matrix(anchor_mat)
    tri_idx = np.triu_indices(len(anchor_indices), k=1)
    p90_dist = float(np.percentile(dist_mat[tri_idx], 90)) if len(tri_idx[0]) > 0 else 0.0

    # Homogeneous single-speaker guard: do not force-split uniform acoustics into 2 speakers
    if p90_dist < SINGLE_SPEAKER_P90_COSINE_THRESHOLD:
        return ["Speaker 1"] * n_seg, {
            "method": "acoustic_clustering",
            "num_speakers": 1,
        }

    if len(anchor_indices) == 2:
        best_k = 2
        best_score = 1.0
        best_labels = np.array([0, 1], dtype=int)
    else:
        max_k = min(max(2, int(max_speakers)), len(anchor_indices) - 1)
        best_k = 1
        best_score = -1.0
        best_labels = None

        for k in range(2, max_k + 1):
            try:
                clusterer = AgglomerativeClustering(
                    n_clusters=k,
                    metric="cosine",
                    linkage="average",
                )
                labels = clusterer.fit_predict(anchor_mat)
                if len(set(labels)) < 2:
                    continue

                # Compute cluster centroids to ensure clusters remain meaningfully separated
                centroids = []
                for cid in sorted(set(labels)):
                    c = np.mean(anchor_mat[labels == cid], axis=0)
                    c_norm = float(np.linalg.norm(c))
                    if c_norm > 0:
                        centroids.append(c / c_norm)
                if len(centroids) < 2:
                    continue
                centroid_mat = np.vstack(centroids)
                c_dist = _cosine_distance_matrix(centroid_mat)
                c_tri = c_dist[np.triu_indices(len(centroids), k=1)]
                min_centroid_dist = float(np.min(c_tri)) if len(c_tri) > 0 else 0.0
                if min_centroid_dist < MIN_CENTROID_COSINE_DISTANCE:
                    continue

                score = float(silhouette_score(anchor_mat, labels, metric="cosine"))
                if score >= MIN_SILHOUETTE_SCORE and score > best_score:
                    best_score = score
                    best_k = k
                    best_labels = labels
            except Exception as clust_err:
                logger.debug(f"Clustering evaluation for k={k} skipped: {clust_err}")
                continue

    if best_labels is None or best_k == 1:
        return ["Speaker 1"] * n_seg, {
            "method": "acoustic_clustering",
            "num_speakers": 1,
        }

    # Build L2-normalized centroids and assign all segments (including short/non-anchor ones)
    centroids_by_id: Dict[int, np.ndarray] = {}
    for cid in sorted(set(best_labels)):
        c = np.mean(anchor_mat[best_labels == cid], axis=0)
        c_norm = float(np.linalg.norm(c))
        if c_norm > 0:
            centroids_by_id[int(cid)] = c / c_norm

    anchor_lookup = {idx: int(lbl) for idx, lbl in zip(anchor_indices, best_labels)}
    raw_assigned: List[int] = []
    last_cid = int(best_labels[0])

    for i in range(n_seg):
        if i in anchor_lookup:
            cid = anchor_lookup[i]
        elif embeddings[i] is not None and centroids_by_id:
            emb = embeddings[i]
            cid = max(centroids_by_id.keys(), key=lambda c: float(np.dot(emb, centroids_by_id[c])))
        else:
            cid = last_cid
        last_cid = cid
        raw_assigned.append(cid)

    speaker_labels = _relabel_chronologically(raw_assigned)
    detected_count = len(set(speaker_labels))
    return speaker_labels, {
        "method": "acoustic_clustering",
        "num_speakers": detected_count,
        "silhouette_score": round(best_score, 4),
    }


def _diarize_with_pyannote(
    audio_path: str,
    segments: List[Dict[str, Any]],
    hf_token: str,
    max_speakers: int = 8,
) -> Tuple[List[str], Dict[str, Any]]:
    """Runs pyannote.audio neural speaker diarization and aligns turns to Whisper segments."""
    from pyannote.audio import Pipeline

    try:
        pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", token=hf_token)
    except TypeError:
        pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", use_auth_token=hf_token)

    diarization = pipeline(audio_path, min_speakers=1, max_speakers=max(1, int(max_speakers)))
    turns: List[Tuple[float, float, str]] = []
    for turn, _, speaker in diarization.itertracks(yield_label=True):
        turns.append((float(turn.start), float(turn.end), str(speaker)))

    if not turns:
        raise RuntimeError("Pyannote diarization returned zero speaker turns.")

    speaker_id_to_int: Dict[str, int] = {}
    raw_assigned: List[int] = []
    for seg in segments:
        s0 = float(seg.get("start_time") or 0.0)
        s1 = max(s0, float(seg.get("end_time") or s0))
        overlap_by_speaker: Dict[str, float] = {}
        for t0, t1, spk in turns:
            ov = min(s1, t1) - max(s0, t0)
            if ov > 0:
                overlap_by_speaker[spk] = overlap_by_speaker.get(spk, 0.0) + ov

        if overlap_by_speaker:
            chosen = max(overlap_by_speaker.items(), key=lambda item: item[1])[0]
        else:
            mid = 0.5 * (s0 + s1)
            chosen = min(turns, key=lambda t: min(abs(mid - t[0]), abs(mid - t[1])))[2]

        if chosen not in speaker_id_to_int:
            speaker_id_to_int[chosen] = len(speaker_id_to_int)
        raw_assigned.append(speaker_id_to_int[chosen])

    labels = _relabel_chronologically(raw_assigned)
    return labels, {
        "method": "pyannote",
        "num_speakers": len(set(labels)),
    }


def assign_speaker_labels(
    audio_path: Optional[str],
    segments: List[Dict[str, Any]],
    settings_obj: Any = settings,
) -> Tuple[List[str], Dict[str, Any]]:
    """
    Assigns chronological speaker labels ('Speaker 1', 'Speaker 2', ...) to
    transcript segments. Never uses modulo-2 parity alternation.
    """
    if not segments:
        return [], {"method": "none", "num_speakers": 0}

    enabled = bool(getattr(settings_obj, "ENABLE_SPEAKER_DIARIZATION", True))
    experimental_acoustic = bool(getattr(settings_obj, "ENABLE_EXPERIMENTAL_ACOUSTIC_DIARIZATION", False))
    max_speakers = int(getattr(settings_obj, "MAX_DIARIZATION_SPEAKERS", 8) or 8)
    hf_token = str(getattr(settings_obj, "HUGGINGFACE_TOKEN", "") or "").strip()

    if not enabled:
        msg = "Speaker diarization disabled via ENABLE_SPEAKER_DIARIZATION=False; assigned neutral Speaker 1."
        logger.info(msg)
        return ["Speaker 1"] * len(segments), {
            "method": "disabled",
            "num_speakers": 1,
            "limitation": msg,
        }

    # Tier 1: Optional Pyannote neural diarization when token and library are both present
    if hf_token and audio_path:
        try:
            labels, meta = _diarize_with_pyannote(
                audio_path=audio_path,
                segments=segments,
                hf_token=hf_token,
                max_speakers=max_speakers,
            )
            logger.info(
                f"Pyannote speaker diarization detected {meta['num_speakers']} speaker(s) across {len(segments)} segment(s)."
            )
            return labels, meta
        except ImportError:
            logger.warning(
                "HUGGINGFACE_TOKEN is configured, but 'pyannote.audio' is not installed; reliable neural diarization unavailable."
            )
        except Exception as py_err:
            logger.warning(
                f"Pyannote diarization failed ({py_err}); reliable neural diarization unavailable."
            )

    if not experimental_acoustic:
        msg = (
            "Reliable neural speaker diarization unavailable (pyannote.audio/HUGGINGFACE_TOKEN not active) "
            "and experimental acoustic clustering is disabled by default; using neutral Speaker 1 fallback."
        )
        logger.info(msg)
        return ["Speaker 1"] * len(segments), {
            "method": "fallback",
            "num_speakers": 1,
            "limitation": msg,
        }

    if not audio_path:
        msg = "Audio file path unavailable for diarization; assigned neutral Speaker 1."
        logger.warning(msg)
        return ["Speaker 1"] * len(segments), {
            "method": "fallback",
            "num_speakers": 1,
            "limitation": msg,
        }

    # Tier 2 (Opt-in experimental): Offline acoustic clustering using PyAV + SciPy + scikit-learn
    try:
        samples, sr = decode_audio_mono_16k(audio_path)
        labels, meta = diarize_segments_acoustic(
            samples=samples,
            sample_rate=sr,
            segments=segments,
            max_speakers=max_speakers,
        )
        logger.info(
            f"Acoustic speaker clustering identified {meta['num_speakers']} speaker(s) across {len(segments)} segment(s)."
        )
        return labels, meta
    except Exception as ac_err:
        msg = f"Speaker diarization unavailable for this recording ({ac_err}); assigned neutral Speaker 1."
        logger.warning(msg)
        return ["Speaker 1"] * len(segments), {
            "method": "fallback",
            "num_speakers": 1,
            "limitation": msg,
        }
