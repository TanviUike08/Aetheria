import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Video,
  Search,
  Calendar,
  Clock,
  ExternalLink,
  Plus,
  Trash2,
  AlertTriangle,
  CheckCircle2
} from 'lucide-react';
import StatusBadge from '../components/common/StatusBadge';
import Modal from '../components/common/Modal';

export default function MeetingsPage({
  meetings = [],
  loading = false,
  onSelectMeeting,
  onNewMeeting,
  onDeleteMeeting
}) {
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [meetingToDelete, setMeetingToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [actionError, setActionError] = useState('');
  const [actionWarning, setActionWarning] = useState('');
  const [actionSuccess, setActionSuccess] = useState('');

  const filtered = meetings.filter((m) => {
    const matchesSearch =
      m.title.toLowerCase().includes(search.toLowerCase()) ||
      (m.description && m.description.toLowerCase().includes(search.toLowerCase()));
    const matchesStatus = statusFilter === 'all' || m.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  const handleSelect = (id) => {
    if (onSelectMeeting) {
      onSelectMeeting(id);
    } else {
      navigate(`/meetings/${id}`);
    }
  };

  const handleUpload = () => {
    if (onNewMeeting) {
      onNewMeeting();
    } else {
      navigate('/meetings/upload');
    }
  };

  const handleConfirmDelete = async () => {
    if (!meetingToDelete || !onDeleteMeeting) return;
    setDeleting(true);
    setActionError('');
    setActionWarning('');
    setActionSuccess('');
    try {
      const result = await onDeleteMeeting(meetingToDelete.id);
      const hasWarnings =
        result?.complete_cleanup === false ||
        (Array.isArray(result?.warnings) && result.warnings.length > 0);
      if (hasWarnings) {
        const detail =
          result?.warnings?.length > 0
            ? result.warnings.join(' ')
            : 'External Storage or ChromaDB vector cleanup reported incomplete status.';
        setActionWarning(
          `Deleted "${meetingToDelete.title}" from the database, but cleanup was incomplete: ${detail}`
        );
      } else {
        setActionSuccess(`Deleted "${meetingToDelete.title}", its audio recording, and vector memory.`);
        setTimeout(() => setActionSuccess(''), 5000);
      }
      setMeetingToDelete(null);
    } catch (err) {
      setActionError(err?.message || 'Failed to delete meeting.');
      setMeetingToDelete(null);
    } finally {
      setDeleting(false);
    }
  };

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
          onClick={handleUpload}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-white text-xs font-semibold shadow-glow-sm hover:shadow-glow-md transition active:scale-95 shrink-0"
        >
          <Plus size={16} />
          <span>Upload Recording</span>
        </button>
      </div>

      {/* Feedback Banners */}
      {actionError && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center gap-2 text-xs text-rose-300">
          <AlertTriangle size={15} className="text-rose-400 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {actionWarning && (
        <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-between gap-3 text-xs text-amber-200">
          <div className="flex items-center gap-2">
            <AlertTriangle size={15} className="text-amber-400 shrink-0" />
            <span>{actionWarning}</span>
          </div>
          <button
            type="button"
            onClick={() => setActionWarning('')}
            className="text-amber-200/80 hover:text-white transition font-medium shrink-0"
          >
            Dismiss
          </button>
        </div>
      )}

      {actionSuccess && (
        <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center gap-2 text-xs text-emerald-300">
          <CheckCircle2 size={16} className="text-emerald-400 shrink-0" />
          <span>{actionSuccess}</span>
        </div>
      )}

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
          {['all', 'completed', 'processing', 'failed'].map((st) => (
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
      {loading ? (
        <div className="h-64 flex flex-col items-center justify-center gap-3">
          <div className="w-8 h-8 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
          <p className="text-xs text-slate-400 font-mono">Retrieving meeting archives...</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filtered.length === 0 ? (
            <div className="md:col-span-2 glass-panel rounded-2xl p-12 text-center text-xs text-slate-400 border border-dashed border-navy-800 space-y-3">
              <Video className="w-10 h-10 text-slate-600 mx-auto" />
              <div>
                <p className="font-semibold text-slate-300">No meetings found</p>
                <p className="text-slate-500 mt-0.5">
                  {search ? 'Try adjusting your search keywords or filter.' : 'Upload an audio recording to populate your meeting repository.'}
                </p>
              </div>
              {!search && (
                <button
                  onClick={handleUpload}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-navy-900 border border-brand-purple/40 text-brand-glow text-xs font-semibold hover:text-white transition"
                >
                  <Plus size={14} />
                  <span>Upload Recording</span>
                </button>
              )}
            </div>
          ) : (
            filtered.map((meeting) => (
              <div
                key={meeting.id}
                onClick={() => handleSelect(meeting.id)}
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
                          {meeting.meeting_date ? new Date(meeting.meeting_date).toLocaleDateString() : 'Recent'}
                        </span>
                        <span>•</span>
                        <span className="flex items-center gap-1">
                          <Clock size={11} />
                          {Math.floor((meeting.duration_seconds || 0) / 60)} mins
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
                  <span className="text-[11px] font-mono text-slate-500 truncate max-w-[55%]">
                    {meeting.media_filename || 'audio recording'}
                  </span>

                  <div className="flex items-center gap-3">
                    {onDeleteMeeting && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setActionError('');
                          setMeetingToDelete(meeting);
                        }}
                        className="p-1.5 rounded-lg bg-navy-900 hover:bg-rose-500/15 border border-navy-800 hover:border-rose-500/40 text-slate-400 hover:text-rose-400 transition"
                        title="Delete meeting"
                        aria-label={`Delete ${meeting.title}`}
                      >
                        <Trash2 size={13} />
                      </button>
                    )}

                    <span className="text-brand-glow font-semibold flex items-center gap-1 text-[11px] group-hover:translate-x-1 transition-transform">
                      <span>Open Intelligence</span>
                      <ExternalLink size={13} />
                    </span>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Confirm Meeting Deletion Modal */}
      <Modal
        isOpen={Boolean(meetingToDelete)}
        onClose={() => !deleting && setMeetingToDelete(null)}
        title="Delete Meeting Recording"
        subtitle="This action cannot be undone."
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-200 leading-relaxed space-y-1.5">
            <p className="font-semibold text-rose-300">
              Permanently delete "{meetingToDelete?.title}"?
            </p>
            <p className="text-rose-200/80">
              This will delete the stored recording file, transcript segments, AI summary, decisions, action items, cross-meeting links, and ChromaDB search vectors for this meeting only.
            </p>
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              disabled={deleting}
              onClick={() => setMeetingToDelete(null)}
              className="px-4 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-xs font-semibold text-slate-300 transition"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={deleting}
              onClick={handleConfirmDelete}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-500 text-xs font-semibold text-white disabled:opacity-50 transition"
            >
              <Trash2 size={14} />
              <span>{deleting ? 'Deleting...' : 'Delete Permanently'}</span>
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
