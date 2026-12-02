import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate, useSearchParams, useLocation } from 'react-router-dom';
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
  Edit3,
  Plus,
  X
} from 'lucide-react';
import AudioPlayer from '../components/audio/AudioPlayer';
import { parseValidTimestamp, formatCitationTimestamp } from '../components/audio/audioPlayerUtils';
import TranscriptViewer from '../components/transcript/TranscriptViewer';
import StatusBadge from '../components/common/StatusBadge';
import Modal from '../components/common/Modal';
import TaskFormModal from '../components/tasks/TaskFormModal';
import { meetingService } from '../services/meetingService';
import { taskService } from '../services/taskService';

export default function MeetingDetailPage({
  meetingId,
  tasks: workspaceTasks = [],
  onBack,
  onVerifyTask,
  onCreateTask,
  onUpdateTask,
  onDeleteTask,
  onDeleteMeeting,
  onUpdateMeeting,
  onMeetingUpdated
}) {
  const params = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const location = useLocation();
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
  const [taskModalState, setTaskModalState] = useState({ open: false, mode: 'create', task: null });
  const [confirmDeleteTask, setConfirmDeleteTask] = useState(null);
  const [deletingTask, setDeletingTask] = useState(false);
  const [deleteTaskError, setDeleteTaskError] = useState('');
  const [taskFeedback, setTaskFeedback] = useState(null);
  const [citedContext, setCitedContext] = useState({
    segmentId: null,
    timestamp: null,
    quote: '',
    key: '',
  });
  const [deepLinkNotice, setDeepLinkNotice] = useState('');
  const audioPlayerRef = useRef(null);
  const lastDeepLinkRef = useRef('');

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

  // Deep-link synchronization from citation URL query params (?tab=transcript&t=...&seg=...)
  const requestedTab = searchParams.get('tab');
  const rawTimestampParam = searchParams.get('t');
  const requestedSegmentId = searchParams.get('seg') || location.state?.segmentId || null;
  const requestedQuote = location.state?.quote || '';
  const deepLinkTriggeredAt = location.state?.deepLinkAt || '';

  useEffect(() => {
    if (!meeting || !effectiveMeetingId || String(meeting.id) !== String(effectiveMeetingId)) {
      return;
    }

    const hasDeepLink =
      Boolean(requestedTab) ||
      rawTimestampParam !== null ||
      Boolean(requestedSegmentId) ||
      Boolean(requestedQuote);

    if (!hasDeepLink) {
      return;
    }

    const token = `${meeting.id}|${requestedTab || ''}|${rawTimestampParam ?? ''}|${requestedSegmentId || ''}|${requestedQuote}|${deepLinkTriggeredAt}`;
    if (lastDeepLinkRef.current === token) {
      return;
    }
    lastDeepLinkRef.current = token;

    const validTabs = ['summary', 'transcript', 'decisions', 'tasks'];
    setActiveTab(validTabs.includes(requestedTab) ? requestedTab : 'transcript');

    const parsedTs = parseValidTimestamp(rawTimestampParam);
    if (rawTimestampParam !== null && parsedTs === null) {
      setIsPlaying(false);
      setCurrentTime(0);
      setDeepLinkNotice('Invalid citation timestamp provided; showing transcript from the start.');
      setCitedContext({
        segmentId: requestedSegmentId,
        timestamp: null,
        quote: requestedQuote,
        key: token,
      });
      return;
    }

    const knownDur = Number(meeting.duration_seconds);
    const targetTs =
      parsedTs !== null
        ? Number.isFinite(knownDur) && knownDur > 0
          ? Math.min(knownDur, parsedTs)
          : parsedTs
        : null;

    setIsPlaying(false); // Never auto-play audio on deep-link arrival
    if (targetTs !== null) {
      setCurrentTime(targetTs);
      if (audioPlayerRef.current && typeof audioPlayerRef.current.seekTo === 'function') {
        audioPlayerRef.current.seekTo(targetTs);
      }
    }

    const hasTranscript = Array.isArray(meeting.transcript) && meeting.transcript.length > 0;
    if (!meeting.media_url && !hasTranscript) {
      setDeepLinkNotice(
        'Opened cited meeting, but audio recording and transcript segments are not available yet.'
      );
    } else if (!meeting.media_url && targetTs !== null) {
      setDeepLinkNotice(
        `Positioned timeline at ${formatCitationTimestamp(targetTs)} (no audio recording attached).`
      );
    } else if (!hasTranscript) {
      setDeepLinkNotice(
        'Positioned audio at cited timestamp; transcript segments are unavailable for highlighting.'
      );
    } else {
      setDeepLinkNotice('');
    }

    setCitedContext({
      segmentId: requestedSegmentId,
      timestamp: targetTs,
      quote: requestedQuote,
      key: token,
    });
  }, [
    meeting,
    effectiveMeetingId,
    requestedTab,
    rawTimestampParam,
    requestedSegmentId,
    requestedQuote,
    deepLinkTriggeredAt,
  ]);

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

  const handleTaskFormSubmit = async (payload) => {
    if (!meeting) return;
    if (taskModalState.mode === 'edit' && taskModalState.task) {
      const targetId = taskModalState.task.id;
      const updated = onUpdateTask
        ? await onUpdateTask(targetId, payload)
        : await taskService.updateTask(targetId, payload);
      const merged = { ...taskModalState.task, ...(updated || payload) };
      setMeeting((prev) =>
        prev
          ? {
              ...prev,
              tasks: (prev.tasks || []).map((t) => (t.id === targetId ? merged : t)),
            }
          : prev
      );
      setTaskFeedback({ type: 'success', message: 'Action item updated.' });
    } else {
      const createPayload = { ...payload, meeting_id: meeting.id };
      const created = onCreateTask
        ? await onCreateTask(createPayload)
        : await taskService.createTask(createPayload);
      if (created) {
        setMeeting((prev) =>
          prev
            ? {
                ...prev,
                tasks: [created, ...(prev.tasks || []).filter((t) => t.id !== created.id)],
              }
            : prev
        );
      }
      setTaskFeedback({ type: 'success', message: 'Action item added to this meeting.' });
    }
  };

  const handleDeleteTaskConfirm = async () => {
    if (!confirmDeleteTask) return;
    setDeletingTask(true);
    setDeleteTaskError('');
    try {
      if (onDeleteTask) {
        await onDeleteTask(confirmDeleteTask.id);
      } else {
        await taskService.deleteTask(confirmDeleteTask.id);
      }
      setMeeting((prev) =>
        prev
          ? {
              ...prev,
              tasks: (prev.tasks || []).filter((t) => t.id !== confirmDeleteTask.id),
            }
          : prev
      );
      setTaskFeedback({
        type: 'success',
        message: `Deleted "${confirmDeleteTask.title}".`,
      });
      setConfirmDeleteTask(null);
    } catch (err) {
      setDeleteTaskError(err?.response?.data?.detail || err?.message || 'Failed to delete action item.');
    } finally {
      setDeletingTask(false);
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

      {deepLinkNotice && (
        <div className="flex items-center justify-between gap-3 p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs">
          <div className="flex items-center gap-2">
            <AlertCircle size={15} className="shrink-0 text-amber-400" />
            <span>{deepLinkNotice}</span>
          </div>
          <button
            type="button"
            onClick={() => setDeepLinkNotice('')}
            className="text-amber-200/80 hover:text-white transition font-medium"
          >
            Dismiss
          </button>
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
                meeting.summary.topics.map((t, idx) => {
                  const topicLabel = typeof t === 'string' ? t : (t?.topic || `Topic ${idx + 1}`);
                  const topicSummary = typeof t === 'string' ? '' : (t?.summary || '');
                  const topicStart = typeof t === 'object' && t !== null ? parseValidTimestamp(t.start_time) : null;
                  const hasValidTimestamp = topicStart !== null;
                  return (
                    <div
                      key={idx}
                      onClick={() => {
                        if (hasValidTimestamp) handleSeek(topicStart);
                      }}
                      className={`p-3 rounded-xl bg-navy-900/60 border border-navy-800 transition group ${
                        hasValidTimestamp
                          ? 'hover:border-brand-purple/40 cursor-pointer'
                          : 'cursor-default'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span
                          className={`font-semibold text-slate-200 transition ${
                            hasValidTimestamp ? 'group-hover:text-brand-glow' : ''
                          }`}
                        >
                          {topicLabel}
                        </span>
                        <span
                          className="text-[10px] font-mono text-slate-400 shrink-0"
                          title={hasValidTimestamp ? 'Jump to topic timestamp' : 'Timestamp unavailable'}
                        >
                          {hasValidTimestamp ? formatCitationTimestamp(topicStart) : '—'}
                        </span>
                      </div>
                      {topicSummary && (
                        <p className="text-[11px] text-slate-400 mt-1 line-clamp-2">
                          {topicSummary}
                        </p>
                      )}
                    </div>
                  );
                })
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
          citedSegmentId={citedContext.segmentId}
          citedTimestamp={citedContext.timestamp}
          citedQuote={citedContext.quote}
          deepLinkKey={citedContext.key}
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
      {activeTab === 'tasks' && (() => {
        const wsTaskMap = new Map(
          workspaceTasks
            .filter((wt) => String(wt.meeting_id) === String(meeting.id))
            .map((wt) => [String(wt.id), wt])
        );
        const mergedTasks = (meeting.tasks || []).map(
          (rawTask) => wsTaskMap.get(String(rawTask.id)) || rawTask
        );
        const seenIds = new Set(mergedTasks.map((t) => String(t.id)));
        workspaceTasks.forEach((wt) => {
          if (String(wt.meeting_id) === String(meeting.id) && !seenIds.has(String(wt.id))) {
            mergedTasks.unshift(wt);
          }
        });

        return (
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-white">
                Extracted &amp; Manual Action Items ({mergedTasks.length})
              </h3>
              <span className="text-xs text-slate-400 font-mono">
                Unverified items are marked for confirmation
              </span>
            </div>

            <button
              type="button"
              onClick={() =>
                setTaskModalState({ open: true, mode: 'create', task: null })
              }
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-brand-purple hover:bg-brand-violet text-xs font-semibold text-white shadow-glow-sm transition self-start sm:self-auto"
            >
              <Plus size={14} />
              <span>Add Action Item</span>
            </button>
          </div>

          {taskFeedback && (
            <div
              className={`p-3 rounded-xl border flex items-center justify-between gap-2 text-xs ${
                taskFeedback.type === 'error'
                  ? 'bg-rose-500/10 border-rose-500/30 text-rose-200'
                  : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
              }`}
            >
              <span>{taskFeedback.message}</span>
              <button
                type="button"
                onClick={() => setTaskFeedback(null)}
                className="p-1 rounded hover:bg-white/10"
                aria-label="Dismiss notification"
              >
                <X size={13} />
              </button>
            </div>
          )}

          {mergedTasks.length === 0 ? (
            <div className="glass-panel rounded-xl p-8 text-center text-xs text-slate-400 border border-navy-800 space-y-3">
              <p>No action items found for this meeting yet.</p>
              <button
                type="button"
                onClick={() =>
                  setTaskModalState({ open: true, mode: 'create', task: null })
                }
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-900 border border-brand-purple/40 text-brand-glow hover:text-white transition"
              >
                <Plus size={13} />
                <span>Create First Action Item</span>
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {mergedTasks.map((task) => (
                <div
                  key={task.id}
                  className="glass-panel rounded-xl p-5 border border-navy-800 hover:border-brand-purple/30 transition space-y-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="space-y-1">
                      <span className="inline-block text-[10px] uppercase font-mono font-bold px-2 py-0.5 rounded bg-navy-900 text-brand-glow border border-brand-purple/30">
                        {task.priority || 'medium'}
                      </span>
                      <h4 className="text-xs font-bold text-white leading-snug">
                        {task.title}
                      </h4>
                    </div>
                    <StatusBadge status={task.status} />
                  </div>

                  {task.description && (
                    <p className="text-xs text-slate-300">
                      {task.description}
                    </p>
                  )}

                  {task.quote_text && (
                    <div className="p-2 rounded bg-navy-950 border-l-2 border-brand-purple text-[11px] text-slate-400 italic font-mono line-clamp-2">
                      &ldquo;{task.quote_text}&rdquo;
                    </div>
                  )}

                  <div className="flex items-center justify-between text-xs text-slate-400 pt-2 border-t border-navy-800">
                    <span>Owner: <strong className="text-slate-200">{task.assigned_to_name || 'Unassigned'}</strong></span>
                    <span>Due: <strong className="text-slate-200">{task.due_date || 'No Date'}</strong></span>
                  </div>

                  <div className="flex items-center justify-between gap-2 pt-1">
                    {task.is_confirmed ? (
                      <span className="flex items-center gap-1 text-xs text-emerald-400 font-medium">
                        <ShieldCheck size={14} />
                        Verified Commitment
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => onVerifyTask && onVerifyTask(task)}
                        className="flex items-center gap-1 px-3 py-1 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-medium hover:bg-amber-500/20 transition"
                      >
                        <AlertCircle size={14} />
                        <span>Verify Commitment</span>
                      </button>
                    )}

                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          setTaskModalState({ open: true, mode: 'edit', task })
                        }
                        title="Edit action item"
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy-900 hover:bg-navy-800 border border-navy-700 text-slate-300 hover:text-white text-xs transition"
                      >
                        <Edit3 size={12} />
                        <span>Edit</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setDeleteTaskError('');
                          setConfirmDeleteTask(task);
                        }}
                        title="Delete action item"
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-300 text-xs transition"
                      >
                        <Trash2 size={12} />
                        <span>Delete</span>
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
        );
      })()}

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

      <TaskFormModal
        isOpen={taskModalState.open}
        onClose={() =>
          setTaskModalState({ open: false, mode: 'create', task: null })
        }
        mode={taskModalState.mode}
        initialTask={taskModalState.task}
        meetings={[meeting]}
        fixedMeetingId={meeting.id}
        onSubmit={handleTaskFormSubmit}
      />

      <Modal
        isOpen={Boolean(confirmDeleteTask)}
        onClose={() => !deletingTask && setConfirmDeleteTask(null)}
        title="Delete Action Item"
        subtitle="Remove this commitment permanently from the meeting and workspace tracker."
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-xs text-rose-200 leading-relaxed">
            Are you sure you want to delete{' '}
            <span className="font-semibold text-white">
              {confirmDeleteTask?.title || 'this action item'}
            </span>
            ? This action cannot be undone.
          </div>

          {deleteTaskError && (
            <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-xs text-rose-300">
              {deleteTaskError}
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-2 border-t border-navy-800">
            <button
              type="button"
              onClick={() => setConfirmDeleteTask(null)}
              disabled={deletingTask}
              className="px-4 py-2 rounded-lg bg-navy-850 hover:bg-navy-800 text-xs text-slate-300 transition disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleDeleteTaskConfirm}
              disabled={deletingTask}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-500 text-xs font-semibold text-white transition disabled:opacity-50"
            >
              <Trash2 size={13} />
              <span>{deletingTask ? 'Deleting...' : 'Delete Action Item'}</span>
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
