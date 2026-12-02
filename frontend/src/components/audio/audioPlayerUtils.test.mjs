import test from 'node:test';
import assert from 'node:assert/strict';
import {
  formatTime,
  parseValidTimestamp,
  formatCitationTimestamp,
  buildCitationMeetingUrl,
  findMatchingTranscriptSegment,
  describeMediaError,
  describePlayError,
  shouldRunSilentTimeline
} from './audioPlayerUtils.js';

test('formatTime formats valid, zero, and invalid durations safely', () => {
  assert.equal(formatTime(0), '00:00');
  assert.equal(formatTime(5.12), '00:05');
  assert.equal(formatTime(125), '02:05');
  assert.equal(formatTime(-3), '00:00');
  assert.equal(formatTime(Number.NaN), '00:00');
});

test('describeMediaError maps HTML5 MediaError codes to clear messages', () => {
  assert.match(describeMediaError({ code: 1 }), /aborted/i);
  assert.match(describeMediaError({ code: 2 }), /network/i);
  assert.match(describeMediaError({ code: 3 }), /decoding failed/i);
  assert.match(describeMediaError({ code: 4 }), /not supported|unavailable/i);
  assert.match(describeMediaError(null), /could not be loaded/i);
});

test('describePlayError handles NotAllowedError, AbortError, NotSupportedError, and generic errors', () => {
  const notAllowed = Object.assign(new Error('play() failed'), { name: 'NotAllowedError' });
  assert.match(describePlayError(notAllowed), /blocked|autoplay/i);

  const aborted = Object.assign(new Error('aborted'), { name: 'AbortError' });
  assert.match(describePlayError(aborted), /interrupted|try again/i);

  const unsupported = Object.assign(new Error('unsupported'), { name: 'NotSupportedError' });
  assert.match(describePlayError(unsupported), /not supported/i);

  assert.equal(describePlayError(new Error('Custom error')), 'Custom error');
});

test('shouldRunSilentTimeline disables fake timer whenever audioUrl or audioError exists', () => {
  assert.equal(
    shouldRunSilentTimeline({ audioUrl: 'https://example.supabase.co/signed.wav', audioError: null }),
    false
  );
  assert.equal(
    shouldRunSilentTimeline({ audioUrl: 'https://example.supabase.co/signed.wav', audioError: 'Network error' }),
    false
  );
  assert.equal(
    shouldRunSilentTimeline({ audioUrl: null, audioError: 'Audio unavailable' }),
    false
  );
  assert.equal(
    shouldRunSilentTimeline({ audioUrl: null, audioError: null }),
    true
  );
});

test('parseValidTimestamp and formatCitationTimestamp sanitize valid and invalid timestamps', () => {
  assert.equal(parseValidTimestamp(0), 0);
  assert.equal(parseValidTimestamp('12.5'), 12.5);
  assert.equal(parseValidTimestamp(-1), null);
  assert.equal(parseValidTimestamp(''), null);
  assert.equal(parseValidTimestamp('not-a-number'), null);
  assert.equal(parseValidTimestamp(null), null);
  assert.equal(parseValidTimestamp(undefined), null);
  assert.equal(parseValidTimestamp(false), null);

  assert.equal(formatCitationTimestamp(75.8), '01:15');
  assert.equal(formatCitationTimestamp('bad'), '--:--');
  assert.equal(formatCitationTimestamp(null), '--:--');
});

test('buildCitationMeetingUrl generates deep-link URLs cleanly and guards missing IDs', () => {
  assert.equal(
    buildCitationMeetingUrl('meet-123', { timestamp: 42.5, segment_id: 'seg-9' }),
    '/meetings/meet-123?tab=transcript&t=42.5&seg=seg-9'
  );
  assert.equal(
    buildCitationMeetingUrl('meet-123', { timestamp: 'invalid' }),
    '/meetings/meet-123?tab=transcript'
  );
  assert.equal(buildCitationMeetingUrl('', { timestamp: 12 }), null);
  assert.equal(buildCitationMeetingUrl(null), null);
});

test('findMatchingTranscriptSegment resolves by segmentId, timestamp interval, quote fallback, and tolerance', () => {
  const segments = [
    { id: 'seg-1', start_time: 0, end_time: 5.5, text: 'Welcome everyone to the sprint planning meeting.' },
    { id: 'seg-2', start_time: 6.0, end_time: 12.0, text: 'We decided to enforce PostgreSQL RLS on all workspace tables.' },
    { id: 'seg-3', start_time: 15.0, end_time: 21.0, text: 'Action item: update deployment pipeline by Friday.' },
  ];

  assert.equal(
    findMatchingTranscriptSegment(segments, { segmentId: 'seg-2', timestamp: 0 })?.id,
    'seg-2'
  );
  assert.equal(
    findMatchingTranscriptSegment(segments, { timestamp: 8.4 })?.id,
    'seg-2'
  );
  assert.equal(
    findMatchingTranscriptSegment(segments, { timestamp: null, quote: 'PostgreSQL RLS' })?.id,
    'seg-2'
  );
  assert.equal(
    findMatchingTranscriptSegment(segments, { timestamp: 13.8 })?.id,
    'seg-3'
  );
  assert.equal(
    findMatchingTranscriptSegment(segments, { timestamp: 999, quote: '' }),
    null
  );
  assert.equal(findMatchingTranscriptSegment([], { timestamp: 5 }), null);
});
