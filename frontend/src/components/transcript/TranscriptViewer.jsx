import React, { useState, useEffect, useMemo, useRef } from 'react';
import { Search, PlayCircle, Clock, Sparkles } from 'lucide-react';
import { findMatchingTranscriptSegment } from '../audio/audioPlayerUtils';

function formatTimestamp(seconds) {
  const num = Number(seconds);
  if (!Number.isFinite(num) || num < 0) return '00:00';
  const mins = Math.floor(num / 60);
  const secs = Math.floor(num % 60);
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

export default function TranscriptViewer({
  segments = [],
  currentTime = 0,
  onSeek,
  citedSegmentId = null,
  citedTimestamp = null,
  citedQuote = '',
  deepLinkKey = ''
}) {
  const [searchQuery, setSearchQuery] = useState('');
  const segmentRefs = useRef({});
  const lastScrolledKeyRef = useRef('');

  const matchedCitedSegment = useMemo(() => {
    if (citedSegmentId === null && citedTimestamp === null && !citedQuote) {
      return null;
    }
    return findMatchingTranscriptSegment(segments, {
      segmentId: citedSegmentId,
      timestamp: citedTimestamp,
      quote: citedQuote,
    });
  }, [segments, citedSegmentId, citedTimestamp, citedQuote]);

  const citedKey = matchedCitedSegment
    ? String(matchedCitedSegment.id ?? matchedCitedSegment.segment_index ?? '')
    : null;

  useEffect(() => {
    if (!citedKey) return;
    const scrollToken = `${deepLinkKey}|${citedKey}`;
    if (lastScrolledKeyRef.current === scrollToken) return;
    const targetEl = segmentRefs.current[citedKey];
    if (targetEl && typeof targetEl.scrollIntoView === 'function') {
      lastScrolledKeyRef.current = scrollToken;
      targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [citedKey, deepLinkKey]);

  const filteredSegments = segments.filter((seg) =>
    String(seg.text || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
    String(seg.speaker_label || '').toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="glass-panel rounded-2xl p-5 border border-brand-purple/20 space-y-4">
      {/* Header & Filter */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-navy-800">
        <div>
          <h3 className="text-sm font-bold text-white tracking-wide">
            Interactive Meeting Transcript
          </h3>
          <p className="text-xs text-slate-400">
            Click any sentence to jump audio to that exact moment
          </p>
        </div>

        <div className="relative w-full sm:w-64">
          <Search size={14} className="absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search words or speakers..."
            className="w-full pl-9 pr-3 py-1.5 rounded-lg bg-navy-900 border border-navy-850 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-brand-purple/50"
          />
        </div>
      </div>

      {/* Segments Stream */}
      <div className="space-y-3 max-h-[500px] overflow-y-auto pr-1">
        {filteredSegments.length === 0 ? (
          <div className="py-12 text-center text-xs text-slate-500">
            {segments.length === 0
              ? 'No transcript segments are available for this meeting yet.'
              : 'No transcript segments match your search query.'}
          </div>
        ) : (
          filteredSegments.map((seg, idx) => {
            const segKey = String(seg.id ?? seg.segment_index ?? idx);
            const isActive = currentTime >= seg.start_time && currentTime <= seg.end_time;
            const isCited = Boolean(citedKey && segKey === citedKey);
            return (
              <div
                key={segKey}
                ref={(el) => {
                  if (el) {
                    segmentRefs.current[segKey] = el;
                  } else {
                    delete segmentRefs.current[segKey];
                  }
                }}
                onClick={() => onSeek && onSeek(seg.start_time)}
                className={`p-3.5 rounded-xl transition-all duration-200 cursor-pointer group flex items-start gap-3.5 border ${
                  isCited
                    ? 'bg-brand-violet/15 border-brand-glow shadow-glow-sm ring-1 ring-brand-purple/40'
                    : isActive
                      ? 'bg-navy-850 border-brand-glow shadow-glow-sm'
                      : 'bg-navy-900/60 border-navy-850 hover:bg-navy-850 hover:border-brand-purple/40'
                }`}
              >
                {/* Speaker Avatar / Initials */}
                <div className="w-8 h-8 rounded-full bg-navy-800 border border-brand-purple/30 flex items-center justify-center text-xs font-bold text-brand-glow shrink-0 mt-0.5">
                  {String(seg.speaker_label || 'S').split(' ').map((n) => n[0]).join('').slice(0, 2)}
                </div>

                {/* Content */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="text-xs font-semibold text-slate-200 truncate">
                        {seg.speaker_label || 'Speaker'}
                      </span>
                      {isCited && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-brand-purple/25 border border-brand-glow/40 text-[10px] font-mono text-brand-glow shrink-0">
                          <Sparkles size={10} />
                          <span>Cited Moment</span>
                        </span>
                      )}
                    </div>
                    <span className="inline-flex items-center gap-1 text-[11px] font-mono text-slate-400 group-hover:text-brand-glow transition shrink-0">
                      <Clock size={11} />
                      <span>{formatTimestamp(seg.start_time)} - {formatTimestamp(seg.end_time)}</span>
                      <PlayCircle size={13} className="ml-0.5 opacity-0 group-hover:opacity-100 transition" />
                    </span>
                  </div>

                  <p className={`text-xs leading-relaxed ${isActive || isCited ? 'text-white font-medium' : 'text-slate-300'}`}>
                    {seg.text}
                  </p>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
