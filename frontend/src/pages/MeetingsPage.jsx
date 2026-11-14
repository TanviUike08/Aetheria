import React, { useState } from 'react';
import {
  Video,
  Search,
  Calendar,
  Clock,
  ExternalLink,
  Plus,
  HardDrive,
  FileText
} from 'lucide-react';
import StatusBadge from '../components/common/StatusBadge';

export default function MeetingsPage({ meetings = [], onSelectMeeting, onNewMeeting }) {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  const filtered = meetings.filter((m) => {
    const matchesSearch =
      m.title.toLowerCase().includes(search.toLowerCase()) ||
      (m.description && m.description.toLowerCase().includes(search.toLowerCase()));
    const matchesStatus = statusFilter === 'all' || m.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* Header & New Meeting CTA */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            Meeting Intelligence Archives
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Browse, search, and inspect full meeting recordings, transcripts, and AI-extracted summaries.
          </p>
        </div>

        <button
          onClick={onNewMeeting}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-white text-xs font-semibold shadow-glow-sm hover:shadow-glow-md transition active:scale-95 shrink-0"
        >
          <Plus size={16} />
          <span>Upload Recording</span>
        </button>
      </div>

      {/* Filter Toolbar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl glass-panel">
        <div className="relative flex-1 max-w-md">
          <Search size={14} className="absolute left-3.5 top-3 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search meetings by title, keywords, or agenda..."
            className="w-full pl-9 pr-4 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
          />
        </div>

        <div className="flex items-center gap-2">
          {['all', 'completed', 'processing'].map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition ${
                statusFilter === st
                  ? 'bg-brand-violet/30 border border-brand-purple text-white font-bold'
                  : 'bg-navy-900 border border-navy-800 text-slate-400 hover:text-white'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {/* Meetings Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filtered.length === 0 ? (
          <div className="md:col-span-2 glass-panel rounded-2xl p-12 text-center text-xs text-slate-500">
            No meetings found matching your criteria.
          </div>
        ) : (
          filtered.map((meeting) => (
            <div
              key={meeting.id}
              onClick={() => onSelectMeeting && onSelectMeeting(meeting.id)}
              className="glass-panel glass-panel-hover rounded-2xl p-6 border border-navy-800 space-y-4 cursor-pointer group"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-navy-800 border border-brand-purple/20 group-hover:border-brand-purple flex items-center justify-center text-brand-glow transition shrink-0">
                    <Video size={20} />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-white group-hover:text-brand-glow transition line-clamp-1">
                      {meeting.title}
                    </h3>
                    <div className="flex items-center gap-3 text-[11px] text-slate-400 font-mono mt-0.5">
                      <span className="flex items-center gap-1">
                        <Calendar size={11} />
                        {new Date(meeting.meeting_date).toLocaleDateString()}
                      </span>
                      <span>•</span>
                      <span className="flex items-center gap-1">
                        <Clock size={11} />
                        {Math.floor(meeting.duration_seconds / 60)} mins
                      </span>
                    </div>
                  </div>
                </div>

                <StatusBadge status={meeting.status} />
              </div>

              <p className="text-xs text-slate-300 line-clamp-2 leading-relaxed">
                {meeting.description || 'No description provided.'}
              </p>

              <div className="flex items-center justify-between pt-3 border-t border-navy-800/80 text-xs">
                <span className="text-[11px] font-mono text-slate-500">
                  {meeting.media_filename || 'audio.mp3'}
                </span>
                <span className="text-brand-glow font-semibold flex items-center gap-1 text-[11px] group-hover:translate-x-1 transition-transform">
                  <span>Open Intelligence</span>
                  <ExternalLink size={13} />
                </span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
