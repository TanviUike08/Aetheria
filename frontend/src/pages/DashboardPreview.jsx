import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Video,
  Clock,
  GitMerge,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  Sparkles,
  Calendar,
  ExternalLink,
  ShieldCheck,
  Plus,
  Layers,
  Inbox
} from 'lucide-react';
import MetricCard from '../components/common/MetricCard';
import StatusBadge from '../components/common/StatusBadge';

export default function DashboardPreview({
  meetings = [],
  tasks = [],
  decisions = [],
  links = [],
  analytics = null,
  loading = false,
  error = null,
  onSelectMeeting,
  onVerifyTask,
  onNewMeeting,
}) {
  const navigate = useNavigate();

  // Dynamic Metrics Calculation
  const totalMeetings = analytics?.total_meetings ?? meetings.length;
  const totalHours = analytics?.total_hours != null
    ? `${analytics.total_hours} hrs`
    : `${(meetings.reduce((sum, m) => sum + (m.duration_seconds || 0), 0) / 3600).toFixed(1)} hrs`;

  const trackedDecisions = analytics?.decisions_tracked ?? decisions.length;
  const totalTasks = analytics?.total_tasks ?? tasks.length;

  const completedMeetingsCount = meetings.filter((m) => m.status === 'completed').length;
  const processingMeetingsCount = meetings.filter((m) => m.status === 'processing').length;

  const activeDecisionsCount = decisions.filter((d) => d.status === 'active' || !d.status).length;
  const amendedDecisionsCount = decisions.filter((d) => d.status === 'amended').length;

  const inProgressTasksCount = tasks.filter((t) => t.status === 'in_progress').length;
  const unconfirmedTasksCount = tasks.filter((t) => !t.is_confirmed).length;

  const totalStorageBytes = meetings.reduce(
    (acc, m) => acc + Number(m.media_file_size || 0),
    0
  );
  const storageMB = (totalStorageBytes / (1024 * 1024)).toFixed(1);

  const handleMeetingClick = (id) => {
    if (onSelectMeeting) {
      onSelectMeeting(id);
    } else {
      navigate(`/meetings/${id}`);
    }
  };

  const handleUploadClick = () => {
    if (onNewMeeting) {
      onNewMeeting();
    } else {
      navigate('/meetings/upload');
    }
  };

  const handleDecisionsClick = () => {
    navigate('/decisions');
  };

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Welcome Banner */}
      <div className="relative rounded-2xl glass-panel p-6 lg:p-8 overflow-hidden">
        <div className="absolute top-0 right-0 w-96 h-96 bg-brand-violet/10 rounded-full blur-3xl pointer-events-none" />
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-purple/15 border border-brand-purple/30 text-xs text-brand-glow font-medium mb-3">
              <Sparkles size={14} />
              <span>Intelligent Meeting Memory & Traceability Engine</span>
            </div>
            <h1 className="text-2xl lg:text-3xl font-extrabold text-white tracking-tight">
              Cloud Meeting Intelligence
            </h1>
            <p className="mt-2 text-sm text-slate-300 max-w-2xl leading-relaxed">
              Transforming unstructured meeting recordings into searchable transcripts, grounded decisions, and trackable action items connected across project timelines.
            </p>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <div className="px-4 py-3 rounded-xl bg-navy-900/90 border border-brand-purple/20 text-center">
              <div className="text-xs text-slate-400">Workspace Storage</div>
              <div className="text-sm font-bold text-slate-100 font-mono mt-0.5">
                {storageMB} MB / 1 GB
              </div>
            </div>
            <div className="px-4 py-3 rounded-xl bg-navy-900/90 border border-brand-purple/20 text-center">
              <div className="text-xs text-slate-400">Isolation Mode</div>
              <div className="text-sm font-bold text-emerald-400 font-mono mt-0.5">Active RLS</div>
            </div>
          </div>
        </div>
      </div>

      {/* KPI Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Meetings"
          value={totalMeetings}
          subtitle={
            processingMeetingsCount > 0
              ? `${completedMeetingsCount} completed, ${processingMeetingsCount} processing`
              : `${completedMeetingsCount} indexed in ChromaDB`
          }
          icon={Video}
          trend={totalMeetings > 0 ? `${totalMeetings} sessions` : undefined}
        />
        <MetricCard
          title="Recorded Audio"
          value={totalHours}
          subtitle="Transcribed via Faster-Whisper"
          icon={Clock}
        />
        <MetricCard
          title="Tracked Decisions"
          value={trackedDecisions}
          subtitle={`${activeDecisionsCount} Active${amendedDecisionsCount > 0 ? `, ${amendedDecisionsCount} Amended` : ''}`}
          icon={GitMerge}
        />
        <MetricCard
          title="Action Items"
          value={totalTasks}
          subtitle={`${inProgressTasksCount} In Progress, ${unconfirmedTasksCount} Unconfirmed`}
          icon={CheckCircle2}
        />
      </div>

      {/* Novel Feature Showcase Banner */}
      <div className="rounded-xl p-5 border border-brand-purple/40 bg-gradient-to-r from-navy-900 via-navy-850 to-navy-900 shadow-glow-sm relative overflow-hidden">
        <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-brand-violet/20 border border-brand-purple/40 flex items-center justify-center text-brand-glow shrink-0">
              <GitMerge size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold text-white">
                  {links && links.length > 0
                    ? 'Cross-Meeting Decision Evolution Detected'
                    : 'Decision Traceability & Continuity Engine Active'}
                </span>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-brand-purple/20 text-brand-glow font-mono font-semibold">
                  {links && links.length > 0 ? 'Semantic Linkage' : 'Continuous RAG'}
                </span>
              </div>
              <p className="text-xs text-slate-300 mt-0.5">
                {links && links.length > 0
                  ? (links[0].explanation || links[0].context || 'Maintains verified links between decisions across sprint reviews and architecture discussions.')
                  : 'Maintains verified links between decisions across sprint reviews and architecture discussions. Upload recordings to trace how decisions evolve.'}
              </p>
            </div>
          </div>

          <button
            onClick={handleDecisionsClick}
            className="flex items-center gap-1.5 text-xs font-semibold text-brand-glow hover:text-white transition px-3 py-1.5 rounded-lg bg-navy-800 border border-brand-purple/30 hover:border-brand-purple shrink-0"
          >
            <span>Inspect Traceability Graph</span>
            <ArrowRight size={14} />
          </button>
        </div>
      </div>

      {/* Main Grid: Recent Meetings & Action Items */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Recent Meetings (2 Cols) */}
        <div className="lg:col-span-2 glass-panel rounded-xl p-6">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-base font-bold text-white">Processed Meetings</h2>
              <p className="text-xs text-slate-400">Timestamped audio sessions & transcript archives</p>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono text-slate-400">
                {meetings.length} Meetings Total
              </span>
              <button
                onClick={handleUploadClick}
                className="text-xs font-semibold text-brand-glow hover:text-white flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy-800 border border-brand-purple/30 hover:border-brand-purple transition"
              >
                <Plus size={13} />
                <span>Upload</span>
              </button>
            </div>
          </div>

          {loading ? (
            <div className="h-48 flex items-center justify-center">
              <div className="w-6 h-6 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
            </div>
          ) : meetings.length === 0 ? (
            <div className="rounded-xl border border-dashed border-navy-800 p-8 text-center space-y-3">
              <div className="w-12 h-12 rounded-xl bg-navy-900 border border-navy-800 flex items-center justify-center text-slate-500 mx-auto">
                <Video size={24} />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-200">No Meetings Recorded Yet</h3>
                <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto">
                  Upload your first audio or video recording to trigger Whisper speech transcription and Gemini NLP analysis.
                </p>
              </div>
              <button
                onClick={handleUploadClick}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-gradient-to-r from-brand-violet to-brand-electric text-white text-xs font-semibold shadow-glow-sm hover:shadow-glow-md transition"
              >
                <Plus size={14} />
                <span>Upload First Recording</span>
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              {meetings.slice(0, 5).map((meeting) => (
                <div
                  key={meeting.id}
                  onClick={() => handleMeetingClick(meeting.id)}
                  className="p-4 rounded-xl bg-navy-900/60 border border-navy-800 hover:border-brand-purple/50 transition-all duration-200 flex flex-col sm:flex-row sm:items-center justify-between gap-4 group cursor-pointer"
                >
                  <div className="flex items-start gap-3">
                    <div className="w-9 h-9 rounded-lg bg-navy-800 border border-navy-700 group-hover:border-brand-purple/50 flex items-center justify-center text-brand-glow shrink-0 transition">
                      <Video size={18} />
                    </div>
                    <div>
                      <h3 className="text-sm font-semibold text-slate-100 group-hover:text-brand-glow transition">
                        {meeting.title}
                      </h3>
                      <p className="text-xs text-slate-400 line-clamp-1 mt-0.5">
                        {meeting.description || 'No description provided.'}
                      </p>
                      <div className="flex items-center gap-3 text-[11px] text-slate-500 mt-2 font-mono">
                        <span className="flex items-center gap-1">
                          <Calendar size={12} />
                          {meeting.meeting_date ? new Date(meeting.meeting_date).toLocaleDateString() : 'Recent'}
                        </span>
                        <span>•</span>
                        <span className="flex items-center gap-1">
                          <Clock size={12} />
                          {Math.floor((meeting.duration_seconds || 0) / 60)} mins
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-3 self-end sm:self-center shrink-0">
                    <StatusBadge status={meeting.status} />
                    <button className="p-2 rounded-lg bg-navy-800 hover:bg-brand-violet text-slate-400 hover:text-white transition">
                      <ExternalLink size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right Column: Action Items & Verification (1 Col) */}
        <div className="glass-panel rounded-xl p-6">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-base font-bold text-white">Action Items</h2>
              <p className="text-xs text-slate-400">Grounded tasks with transcript evidence</p>
            </div>
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-brand-purple/20 text-brand-glow">
              {tasks.length} Tasks
            </span>
          </div>

          {loading ? (
            <div className="h-48 flex items-center justify-center">
              <div className="w-6 h-6 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
            </div>
          ) : tasks.length === 0 ? (
            <div className="rounded-xl border border-dashed border-navy-800 p-8 text-center space-y-2">
              <Inbox className="w-8 h-8 text-slate-600 mx-auto" />
              <p className="text-xs text-slate-400">
                No action items extracted yet. Tasks are automatically detected from meeting conversations.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {tasks.slice(0, 5).map((task) => (
                <div
                  key={task.id}
                  className="p-3.5 rounded-xl bg-navy-900/60 border border-navy-800 space-y-2.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="text-xs font-semibold text-slate-200 leading-snug">
                      {task.title}
                    </h4>
                    <StatusBadge status={task.status} />
                  </div>

                  <p className="text-[11px] text-slate-400 line-clamp-2">
                    {task.description}
                  </p>

                  {/* Evidence Quote Box */}
                  {task.quote_text && (
                    <div className="p-2 rounded bg-navy-950 border-l-2 border-brand-purple text-[10px] text-slate-300 italic font-mono">
                      "{task.quote_text}"
                    </div>
                  )}

                  <div className="flex items-center justify-between pt-1 border-t border-navy-800/80 text-[11px]">
                    <span className="text-slate-400">
                      Assignee: <span className="text-slate-200 font-medium">{task.assigned_to_name || 'Unassigned'}</span>
                    </span>
                    {task.is_confirmed ? (
                      <span className="flex items-center gap-1 text-[10px] text-emerald-400 font-medium">
                        <ShieldCheck size={12} />
                        Verified
                      </span>
                    ) : (
                      <button
                        onClick={() => onVerifyTask && onVerifyTask(task)}
                        className="flex items-center gap-1 text-[10px] text-amber-400 font-medium hover:text-amber-300 bg-amber-500/10 px-2 py-0.5 rounded-full border border-amber-500/30 hover:border-amber-500/60 transition"
                      >
                        <AlertCircle size={12} />
                        Verify Task
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
