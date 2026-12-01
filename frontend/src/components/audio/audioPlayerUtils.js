export function formatTime(seconds) {
  if (isNaN(seconds) || seconds < 0) return '00:00';
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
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
