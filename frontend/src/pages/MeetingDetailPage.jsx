import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Clock,
  Calendar,
  Sparkles,
  GitMerge,
  CheckCircle2,
  FileText,
  Quote,
  ShieldCheck,
  AlertCircle,
  ArrowLeft,
  AlertTriangle,
  Trash2,
  Edit3
} from 'lucide-react';
import AudioPlayer from '../components/audio/AudioPlayer';
import TranscriptViewer from '../components/transcript/TranscriptViewer';
import StatusBadge from '../components/common/StatusBadge';
import Modal from '../components/common/Modal';
import { meetingService } from '../services/meetingService';

export default function MeetingDetailPage({
  meetingId,
  tasks: workspaceTasks = [],
  onBack,
  onVerifyTask,
  onDeleteMeeting,
  onUpdateMeeting,
  onMeetingUpdated
}) {
  const params = useParams();
  const navigate = useNavigate();
  const effectiveMeetingId = meetingId || params?.id;

  const [meeting, setMeeting] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('summary'); // summary | transcript | decisions | tasks
  const [currentTime, setCurrentTime] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);
  const [editModalOpen, setEditModalOpen] = useState(false);
  const [editForm, setEditForm] = useState({ title: '', description: '' });
  const [savingEdit, setSavingEdit] = useState(false);
  const [editError, setEditError] = useState('');
  const audioPlayerRef = useRef(null);

  useEffect(() => {
    async function fetchDetail() {
      if (!effectiveMeetingId) {
        setError('No meeting ID specified.');
        setLoading(false);
        return;
      }
      try {
        setLoading(true);
        setError(null);
        const data = await meetingService.getMeetingDetail(effectiveMeetingId);
        if (!data) {
          throw new Error('Meeting intelligence not found.');
        }
        setMeeting(data);
      } catch (err) {
        console.error('Error fetching meeting detail:', err);
        setError(err?.response?.data?.detail || err.message || 'Failed to load meeting details.');
      } finally {
        setLoading(false);
      }
    }
    fetchDetail();
  }, [effectiveMeetingId]);

  // Poll every 3 seconds while meeting is uploaded or processing, clean up on unmount or finish
  const meetingStatus = meeting?.status;
  useEffect(() => {
    if (!effectiveMeetingId || !['uploaded', 'processing'].includes(meetingStatus)) {
      return undefined;
    }

    let cancelled = false;
    const intervalId = setInterval(async () => {
      try {
        const updated = await meetingService.getMeetingDetail(effectiveMeetingId);
        if (!cancelled && updated) {
          setMeeting(updated);
          if (['completed', 'failed'].includes(updated.status) && onMeetingUpdated) {
            onMeetingUpdated(updated);
          }
        }
      } catch (pollErr) {
        console.warn('Error polling meeting status:', pollErr);
      }
    }, 3000);

    return () => {
      cancelled = true;
      clearInterval(intervalId);
    };
  }, [effectiveMeetingId, meetingStatus, onMeetingUpdated]);

  const handleOpenEdit = () => {
    if (!meeting) return;
    setEditForm({
      title: meeting.title || '',
      description: meeting.description || '',
    });
    setEditError('');
    setEditModalOpen(true);
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    if (!meeting) return;
    const trimmedTitle = editForm.title.trim();
    if (trimmedTitle.length < 2) {
      setEditError('Meeting title must be at least 2 characters.');
      return;
    }

    setSavingEdit(true);
    setEditError('');
    try {
      const payload = {
        title: trimmedTitle,
        description: editForm.description.trim(),
      };
      const updated = onUpdateMeeting
        ? await onUpdateMeeting(meeting.id, payload)
        : await meetingService.updateMeeting(meeting.id, payload);
      setMeeting((prev) => (prev ? { ...prev, ...(updated || payload) } : prev));
      setEditModalOpen(false);
    } catch (err) {
      setEditError(err?.response?.data?.detail || err?.message || 'Failed to update meeting.');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleBack = () => {
    if (onBack) {
      onBack();
    } else {
      navigate('/meetings');
    }
  };

  const handleSeek = (timeInSeconds) => {
    const targetTime = Number(timeInSeconds) || 0;
    setCurrentTime(targetTime);
    if (audioPlayerRef.current && typeof audioPlayerRef.current.seekAndPlay === 'function') {
      audioPlayerRef.current.seekAndPlay(targetTime);
    } else {
      setIsPlaying(true);
    }
  };

  if (loading) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-3">
        <div className="w-8 h-8 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400 font-mono">Loading meeting intelligence & audio...</p>
      </div>
    );
  }

  if (error || !meeting) {
    return (
      <div className="space-y-6 animate-fadeIn">
        <button
          onClick={handleBack}
          className="flex items-center gap-1.5 text-xs font-semibold text-slate-400 hover:text-white transition px-3 py-1.5 rounded-lg bg-navy-900 border border-navy-800"
        >
          <ArrowLeft size={14} />
          <span>Back to Meetings</span>
        </button>

        <div className="glass-panel rounded-2xl p-8 border border-rose-500/30 text-center space-y-4">
          <div className="w-12 h-12 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-center text-rose-400 mx-auto">
            <AlertTriangle size={24} />
          </div>
          <div>
            <h3 className="text-base font-bold text-white">Meeting Not Found</h3>
            <p className="text-xs text-slate-400 mt-1 max-w-md mx-auto">
              {error || 'Unable to locate this meeting record in the current workspace.'}
            </p>
          </div>
          <button
            onClick={handleBack}
            className="px-4 py-2 rounded-xl bg-navy-900 border border-brand-purple/40 text-brand-glow hover:text-white text-xs font-semibold transition"
          >
            Return to Meeting List
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* Top Navigation & Breadcrumb */}
      <div className="flex items-center justify-between">
        <button
          onClick={handleBack}
          className="flex items-center gap-1.5 text-xs font-semibold text-slate-400 hover:text-white transition px-3 py-1.5 rounded-lg bg-navy-900 border border-navy-800"
        >
          <ArrowLeft size={14} />
          <span>Back to Meetings</span>
        </button>

        <div className="flex items-center gap-2">
          <StatusBadge status={meeting.status} />
          <span className="text-xs font-mono text-slate-500">ID: {meeting.id ? meeting.id.slice(0, 8) : '...'}</span>
          <button
            type="button"
            onClick={handleOpenEdit}
            className="ml-2 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-900 hover:bg-navy-800 border border-brand-purple/30 text-brand-glow hover:text-white text-xs font-semibold transition"
          >
            <Edit3 size={13} />
            <span>Edit</span>
          </button>
          <button
            type="button"
            onClick={() => {
              setDeleteError(null);
              setConfirmDeleteOpen(true);
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-500/10 hover:bg-red-500/20 border border-red-500/30 text-red-400 text-xs font-semibold transition"
          >
            <Trash2 size={13} />
            <span>Delete Meeting</span>
          </button>
        </div>
      </div>

      {['uploaded', 'processing'].includes(meeting.status) && (
        <div className="glass-panel rounded-xl p-4 border border-brand-purple/40 bg-navy-900/80 space-y-2.5">
          <div className="flex items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-2 text-brand-glow font-semibold">
              <Sparkles size={15} className="animate-spin shrink-0" />
              <span>
                {meeting.processing_job?.status_message ||
                  'Processing meeting recording (Whisper transcription & Gemini analysis)...'}
              </span>
            </div>
            <div className="flex items-center gap-2 font-mono text-slate-300 shrink-0">
              {meeting.processing_job?.current_stage && (
                <span className="px-2 py-0.5 rounded bg-brand-purple/20 text-brand-glow uppercase text-[10px]">
                  {meeting.processing_job.current_stage}
                </span>
              )}
              <span>{meeting.processing_job?.progress_percent ?? 10}%</span>
            </div>
          </div>
          <div className="h-2 w-full bg-navy-950 rounded-full overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-brand-violet to-brand-electric transition-all duration-300"
              style={{ width: `${Math.min(100, Math.max(5, Number(meeting.processing_job?.progress_percent ?? 10)))}%` }}
            />
          </div>
        </div>
      )}

      {meeting.status === 'failed' && (
        <div className="rounded-xl p-4 bg-rose-500/10 border border-rose-500/30 text-xs text-rose-200 space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-semibold text-rose-300">
              <AlertTriangle size={15} className="text-rose-400 shrink-0" />
              <span>
                {meeting.processing_job?.status_message || 'Meeting processing failed.'}
              </span>
            </div>
            {meeting.processing_job?.current_stage && (
              <span className="px-2 py-0.5 rounded bg-rose-500/20 text-rose-300 font-mono uppercase text-[10px]">
                Stage: {meeting.processing_job.current_stage}
              </span>
            )}
          </div>
          {meeting.processing_job?.error_details && (
            <pre className="p-2.5 rounded-lg bg-navy-950/90 border border-rose-500/20 text-[11px] font-mono text-rose-200/80 whitespace-pre-wrap break-words max-h-36 overflow-y-auto">
              {meeting.processing_job.error_details}
            </pre>
          )}
        </div>
      )}

      {deleteError && (
        <div className="flex items-center justify-between gap-3 p-3.5 rounded-xl bg-red-500/10 border border-red-500/30 text-red-300 text-xs">
          <div className="flex items-center gap-2">
            <AlertTriangle size={15} className="shrink-0 text-red-400" />
            <span>{deleteError}</span>
          </div>
          <button
            type="button"
            onClick={() => setDeleteError(null)}
            className="text-red-300/80 hover:text-white transition font-medium"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Meeting Header Hero */}
      <div className="glass-panel rounded-2xl p-6 lg:p-7 relative overflow-hidden border border-brand-purple/20">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-mono text-brand-glow mb-1.5">
              <Calendar size={13} />
              <span>{meeting.meeting_date ? new Date(meeting.meeting_date).toLocaleDateString(undefined, { dateStyle: 'full' }) : 'Recent'}</span>
              <span>•</span>
              <Clock size={13} />
              <span>{Math.floor((meeting.duration_seconds || 0) / 60)} minutes</span>
            </div>
            <h1 className="text-xl lg:text-2xl font-extrabold text-white tracking-tight">
              {meeting.title}
            </h1>
            <p className="text-xs text-slate-300 mt-1 max-w-3xl leading-relaxed">
              {meeting.description || 'No description provided.'}
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span className="px-3 py-1 rounded-full bg-navy-900 border border-brand-purple/20 text-xs font-mono text-slate-300">
              Media: {meeting.media_filename || 'audio recording'}
            </span>
          </div>
        </div>
      </div>

      {/* Persistent Synchronized Audio Player */}
      <AudioPlayer
        ref={audioPlayerRef}
        key={meeting.media_url || meeting.id}
        currentTime={currentTime}
        duration={meeting.duration_seconds || 60}
        onTimeUpdate={setCurrentTime}
        audioUrl={meeting.media_url}
        isPlaying={isPlaying}
        setIsPlaying={setIsPlaying}
      />

      {/* Detail Tabs */}
      <div className="flex items-center gap-2 border-b border-navy-800 pb-2 overflow-x-auto">
        {[
          { id: 'summary', label: 'Summary & Topics', icon: Sparkles },
          { id: 'transcript', label: 'Interactive Transcript', icon: FileText, count: meeting.transcript?.length },
          { id: 'decisions', label: 'Decisions', icon: GitMerge, count: meeting.decisions?.length },
          { id: 'tasks', label: 'Action Items', icon: CheckCircle2, count: meeting.tasks?.length },
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition-all duration-200 shrink-0 ${
                isActive
                  ? 'bg-brand-violet/20 border border-brand-purple/50 text-white shadow-glow-sm'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-navy-900 border border-transparent'
              }`}
            >
              <Icon size={15} className={isActive ? 'text-brand-glow' : 'text-slate-400'} />
              <span>{tab.label}</span>
              {tab.count !== undefined && (
                <span className="px-1.5 py-0.2 rounded-full text-[10px] font-mono bg-navy-800 text-slate-300">
                  {tab.count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Tab Panels */}
      {/* 1. Summary & Topics */}
      {activeTab === 'summary' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 glass-panel rounded-2xl p-6 space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Sparkles size={16} className="text-brand-glow" />
              <span>Executive Summary</span>
            </h3>
            <p className="text-xs text-slate-200 leading-relaxed">
              {meeting.summary?.executive_summary || 'No summary available for this meeting yet.'}
            </p>

            <div className="pt-3 border-t border-navy-800 space-y-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Key Takeaways
              </h4>
              {(meeting.summary?.key_points && meeting.summary.key_points.length > 0) ? (
                <ul className="space-y-1.5">
                  {meeting.summary.key_points.map((pt, idx) => (
                    <li key={idx} className="flex items-start gap-2 text-xs text-slate-300">
                      <span className="w-1.5 h-1.5 rounded-full bg-brand-glow shrink-0 mt-1.5" />
                      <span>{pt}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-500 italic">No key takeaways noted.</p>
              )}
            </div>
          </div>

          {/* Topics Breakdown */}
          <div className="glass-panel rounded-2xl p-6 space-y-3">
            <h3 className="text-sm font-bold text-white">Discussion Topics</h3>
            <div className="space-y-2.5">
              {(meeting.summary?.topics && meeting.summary.topics.length > 0) ? (
                meeting.summary.topics.map((t, idx) => (
                  <div
                    key={idx}
                    onClick={() => handleSeek(t.start_time || 0)}
                    className="p-3 rounded-xl bg-navy-900/60 border border-navy-800 hover:border-brand-purple/40 transition cursor-pointer group"
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-200 group-hover:text-brand-glow transition">
                        {t.topic}
                      </span>
                      <span className="text-[10px] font-mono text-slate-400">
                        {Math.floor((t.start_time || 0) / 60)}:{((t.start_time || 0) % 60).toString().padStart(2, '0')}s
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-400 mt-1 line-clamp-2">
                      {t.summary}
                    </p>
                  </div>
                ))
              ) : (
                <p className="text-xs text-slate-500 italic">No topic timestamps generated.</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* 2. Interactive Transcript */}
      {activeTab === 'transcript' && (
        <TranscriptViewer
          segments={meeting.transcript || []}
          currentTime={currentTime}
          onSeek={handleSeek}
        />
      )}

      {/* 3. Decisions */}
      {activeTab === 'decisions' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-white">
              Identified Decisions & Rationale
            </h3>
            <span className="text-xs text-slate-400 font-mono">
              All decisions require explicit transcript evidence
            </span>
          </div>

          {(!meeting.decisions || meeting.decisions.length === 0) ? (
            <div className="glass-panel rounded-xl p-8 text-center text-xs text-slate-400 border border-navy-800">
              No formal decisions were recorded in this meeting session.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {meeting.decisions.map((dec) => (
                <div
                  key={dec.id}
                  className="glass-panel rounded-xl p-5 border border-brand-purple/30 space-y-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="text-sm font-bold text-white leading-snug">
                      {dec.title}
                    </h4>
                    <StatusBadge status={dec.status} />
                  </div>

                  <p className="text-xs text-slate-300 leading-relaxed">
                    {dec.description}
                  </p>

                  {dec.quote_text && (
                    <div className="p-3 rounded-lg bg-navy-950/80 border-l-2 border-brand-glow text-xs italic font-mono text-slate-300 space-y-1">
                      <div className="flex items-center gap-1 text-[10px] text-brand-glow not-italic">
                        <Quote size={11} />
                        <span>Transcript Quote</span>
                        {dec.evidence_timestamp && (
                          <span>@ {Math.floor(dec.evidence_timestamp / 60)}:{(dec.evidence_timestamp % 60).toString().padStart(2, '0')}s</span>
                        )}
                      </div>
                      <p>"{dec.quote_text}"</p>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 4. Action Items */}
      {activeTab === 'tasks' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-white">
              Extracted Action Items
            </h3>
            <span className="text-xs text-slate-400 font-mono">
              Unverified items are marked for confirmation
            </span>
          </div>

          {(!meeting.tasks || meeting.tasks.length === 0) ? (
            <div className="glass-panel rounded-xl p-8 text-center text-xs text-slate-400 border border-navy-800">
              No action items were identified in this meeting recording.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {meeting.tasks.map((rawTask) => {
                const task = workspaceTasks.find((wt) => wt.id === rawTask.id) || rawTask;
                return (
                <div
                  key={task.id}
                  className="glass-panel rounded-xl p-5 border border-navy-800 hover:border-brand-purple/30 transition space-y-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="text-xs font-bold text-white leading-snug">
                      {task.title}
                    </h4>
                    <StatusBadge status={task.status} />
                  </div>

                  <p className="text-xs text-slate-300">
                    {task.description}
                  </p>

                  <div className="flex items-center justify-between text-xs text-slate-400 pt-2 border-t border-navy-800">
                    <span>Owner: <strong className="text-slate-200">{task.assigned_to_name || 'Unassigned'}</strong></span>
                    <span>Due: <strong className="text-slate-200">{task.due_date || 'No Date'}</strong></span>
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    {task.is_confirmed ? (
                      <span className="flex items-center gap-1 text-xs text-emerald-400 font-medium">
                        <ShieldCheck size={14} />
                        Verified Commitment
                      </span>
                    ) : (
                      <button
                        onClick={() => onVerifyTask && onVerifyTask(task)}
                        className="flex items-center gap-1 px-3 py-1 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-medium hover:bg-amber-500/20 transition"
                      >
                        <AlertCircle size={14} />
                        <span>Verify Commitment</span>
                      </button>
                    )}
                  </div>
                </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      <Modal
        isOpen={confirmDeleteOpen}
        onClose={() => !deleting && setConfirmDeleteOpen(false)}
        title="Delete Meeting Permanently"
        subtitle="This removes the meeting recording, transcript, AI summary, tasks, decisions, and vector memory."
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div className="p-3.5 rounded-xl bg-red-500/10 border border-red-500/20 text-xs text-red-200 leading-relaxed">
            Are you sure you want to delete <span className="font-semibold text-white">{meeting.title || 'this meeting'}</span>? This action cannot be undone.
          </div>

          {deleteError && (
            <div className="p-3 rounded-lg bg-red-500/15 border border-red-500/30 text-xs text-red-300">
              {deleteError}
            </div>
          )}

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              disabled={deleting}
              onClick={() => setConfirmDeleteOpen(false)}
              className="px-4 py-2 rounded-xl bg-navy-800 hover:bg-navy-700 text-slate-300 text-xs font-semibold transition disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={deleting}
              onClick={async () => {
                setDeleting(true);
                setDeleteError(null);
                try {
                  let result;
                  if (onDeleteMeeting) {
                    result = await onDeleteMeeting(meeting.id);
                  } else {
                    result = await meetingService.deleteMeeting(meeting.id);
                    if (
                      result?.complete_cleanup === false ||
                      (Array.isArray(result?.warnings) && result.warnings.length > 0)
                    ) {
                      setConfirmDeleteOpen(false);
                      setDeleteError(
                        `Deleted from database, but cleanup was incomplete: ${(result.warnings || []).join(' ')}`
                      );
                      return;
                    }
                  }
                  setConfirmDeleteOpen(false);
                  handleBack();
                } catch (err) {
                  setDeleteError(
                    err?.response?.data?.detail ||
                      err?.message ||
                      'Failed to delete meeting. Please try again.'
                  );
                } finally {
                  setDeleting(false);
                }
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-red-600 hover:bg-red-500 text-white text-xs font-semibold transition disabled:opacity-50"
            >
              <Trash2 size={14} />
              <span>{deleting ? 'Deleting...' : 'Delete Permanently'}</span>
            </button>
          </div>
        </div>
      </Modal>

      <Modal
        isOpen={editModalOpen}
        onClose={() => !savingEdit && setEditModalOpen(false)}
        title="Edit Meeting Details"
        subtitle="Update the meeting title or agenda description."
        maxWidth="max-w-lg"
      >
        <form onSubmit={handleSaveEdit} className="space-y-4">
          {editError && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center gap-2 text-xs text-rose-300">
              <AlertTriangle size={14} className="text-rose-400 shrink-0" />
              <span>{editError}</span>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">
              Meeting Title
            </label>
            <input
              type="text"
              required
              minLength={2}
              value={editForm.title}
              onChange={(e) => setEditForm({ ...editForm, title: e.target.value })}
              className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">
              Description / Agenda
            </label>
            <textarea
              rows={3}
              value={editForm.description}
              onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
              className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
            />
          </div>

          <div className="flex items-center justify-end gap-3 pt-2 border-t border-navy-800">
            <button
              type="button"
              disabled={savingEdit}
              onClick={() => setEditModalOpen(false)}
              className="px-4 py-2 rounded-xl bg-navy-800 hover:bg-navy-700 text-slate-300 text-xs font-semibold transition disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingEdit}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-white text-xs font-semibold transition disabled:opacity-50"
            >
              <Edit3 size={14} />
              <span>{savingEdit ? 'Saving...' : 'Save Changes'}</span>
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
