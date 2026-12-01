import test from 'node:test';
import assert from 'node:assert/strict';
import {
  formatTime,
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
