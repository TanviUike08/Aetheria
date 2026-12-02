export function formatTime(seconds) {
  if (isNaN(seconds) || seconds < 0) return '00:00';
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

export function parseValidTimestamp(raw) {
  if (raw === null || raw === undefined || typeof raw === 'boolean') return null;
  if (typeof raw === 'string' && raw.trim() === '') return null;
  const num = Number(raw);
  if (!Number.isFinite(num) || num < 0) return null;
  return num;
}

export function formatCitationTimestamp(raw) {
  const valid = parseValidTimestamp(raw);
  if (valid === null) return '--:--';
  return formatTime(valid);
}

export function buildCitationMeetingUrl(meetingIdOrCitation, maybeCitation = null) {
  const citation =
    typeof meetingIdOrCitation === 'object' && meetingIdOrCitation !== null
      ? meetingIdOrCitation
      : maybeCitation;
  const rawMeetingId =
    typeof meetingIdOrCitation === 'string'
      ? meetingIdOrCitation
      : meetingIdOrCitation?.meeting_id;

  const cleanMeetingId = String(rawMeetingId || '').trim();
  if (!cleanMeetingId) return null;

  const params = new URLSearchParams({ tab: 'transcript' });
  const validTs = parseValidTimestamp(citation?.timestamp);
  if (validTs !== null) {
    params.set('t', String(Number(validTs.toFixed(2))));
  }
  if (citation?.segment_id) {
    params.set('seg', String(citation.segment_id));
  }
  return `/meetings/${encodeURIComponent(cleanMeetingId)}?${params.toString()}`;
}

export function findMatchingTranscriptSegment(
  segments = [],
  { segmentId = null, timestamp = null, quote = '' } = {}
) {
  if (!Array.isArray(segments) || segments.length === 0) return null;

  if (segmentId) {
    const byId = segments.find((seg) => seg?.id && String(seg.id) === String(segmentId));
    if (byId) return byId;
  }

  const validTs = parseValidTimestamp(timestamp);
  if (validTs !== null) {
    const inInterval = segments.find((seg) => {
      const start = Number(seg?.start_time);
      const end = Number(seg?.end_time);
      return Number.isFinite(start) && Number.isFinite(end) && validTs >= start - 0.25 && validTs <= end + 0.25;
    });
    if (inInterval) return inInterval;
  }

  const normalizedQuote = String(quote || '').trim().toLowerCase();
  if (normalizedQuote.length >= 4) {
    const byQuote = segments.find((seg) =>
      String(seg?.text || '').toLowerCase().includes(normalizedQuote)
    );
    if (byQuote) return byQuote;
  }

  if (validTs !== null) {
    let closestSeg = null;
    let minDistance = Infinity;
    for (const seg of segments) {
      const start = Number(seg?.start_time);
      const end = Number(seg?.end_time);
      if (!Number.isFinite(start)) continue;
      const effectiveEnd = Number.isFinite(end) ? Math.max(start, end) : start;
      const dist =
        validTs < start ? start - validTs : validTs > effectiveEnd ? validTs - effectiveEnd : 0;
      if (dist < minDistance) {
        minDistance = dist;
        closestSeg = seg;
      }
    }
    if (closestSeg && minDistance <= 3.0) {
      return closestSeg;
    }
  }

  return null;
}

export function describeMediaError(mediaError) {
  if (!mediaError) {
    return 'Audio file could not be loaded from storage.';
  }
  switch (mediaError.code) {
    case 1: // MEDIA_ERR_ABORTED
      return 'Audio loading was aborted before playback could start.';
    case 2: // MEDIA_ERR_NETWORK
      return 'Network error while streaming audio. Please refresh to renew the signed URL.';
    case 3: // MEDIA_ERR_DECODE
      return 'Audio decoding failed. The recording format may be corrupted or unsupported.';
    case 4: // MEDIA_ERR_SRC_NOT_SUPPORTED
      return 'Audio stream unavailable or format not supported by this browser.';
    default:
      return mediaError.message || 'Audio playback failed due to an unknown media error.';
  }
}

export function describePlayError(err) {
  if (!err) {
    return 'Unable to start audio playback.';
  }
  if (err.name === 'NotAllowedError') {
    return 'Browser blocked audio playback (autoplay policy). Click Play again or use the native audio controls below.';
  }
  if (err.name === 'AbortError') {
    return 'Audio playback was interrupted while buffering. Please click Play to try again.';
  }
  if (err.name === 'NotSupportedError') {
    return 'This audio format is not supported by your browser.';
  }
  return err.message || 'Unable to start audio playback.';
}

export function shouldRunSilentTimeline({ audioUrl, audioError }) {
  return !audioUrl && !audioError;
}
