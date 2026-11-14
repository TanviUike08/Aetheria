import React, { useState, useEffect } from 'react';
import {
  Video,
  Clock,
  Calendar,
  Sparkles,
  GitMerge,
  CheckCircle2,
  FileText,
  Quote,
  ShieldCheck,
  AlertCircle,
  Layers,
  ArrowLeft
} from 'lucide-react';
import AudioPlayer from '../components/audio/AudioPlayer';
import TranscriptViewer from '../components/transcript/TranscriptViewer';
import StatusBadge from '../components/common/StatusBadge';
import { meetingService } from '../services/meetingService';

export default function MeetingDetailPage({ meetingId, onBack, onVerifyTask }) {
  const [meeting, setMeeting] = useState(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('summary'); // summary | transcript | decisions | tasks
  const [currentTime, setCurrentTime] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);

  useEffect(() => {
    async function fetchDetail() {
      try {
        setLoading(true);
        const data = await meetingService.getMeetingDetail(
          meetingId || '22222222-2222-2222-2222-222222222222'
        );
        setMeeting(data);
      } catch (err) {
        console.error('Error fetching meeting detail:', err);
      } finally {
        setLoading(false);
      }
    }
    fetchDetail();
  }, [meetingId]);

  if (loading || !meeting) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-3">
        <div className="w-8 h-8 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400 font-mono">Loading meeting intelligence & audio...</p>
      </div>
    );
  }

  const handleSeek = (timeInSeconds) => {
    setCurrentTime(timeInSeconds);
    setIsPlaying(true);
  };

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* Top Navigation & Breadcrumb */}
      <div className="flex items-center justify-between">
        <button
          onClick={onBack}
          className="flex items-center gap-1.5 text-xs font-semibold text-slate-400 hover:text-white transition px-3 py-1.5 rounded-lg bg-navy-900 border border-navy-800"
        >
          <ArrowLeft size={14} />
          <span>Back to Meetings</span>
        </button>

        <div className="flex items-center gap-2">
          <StatusBadge status={meeting.status} />
          <span className="text-xs font-mono text-slate-500">ID: {meeting.id.slice(0, 8)}...</span>
        </div>
      </div>

      {/* Meeting Header Hero */}
      <div className="glass-panel rounded-2xl p-6 lg:p-7 relative overflow-hidden border border-brand-purple/20">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-mono text-brand-glow mb-1.5">
              <Calendar size={13} />
              <span>{new Date(meeting.meeting_date).toLocaleDateString(undefined, { dateStyle: 'full' })}</span>
              <span>•</span>
              <Clock size={13} />
              <span>{Math.floor(meeting.duration_seconds / 60)} minutes</span>
            </div>
            <h1 className="text-xl lg:text-2xl font-extrabold text-white tracking-tight">
              {meeting.title}
            </h1>
            <p className="text-xs text-slate-300 mt-1 max-w-3xl leading-relaxed">
              {meeting.description}
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span className="px-3 py-1 rounded-full bg-navy-900 border border-brand-purple/20 text-xs font-mono text-slate-300">
              Media: {meeting.media_filename || 'audio.mp3'}
            </span>
          </div>
        </div>
      </div>

      {/* Persistent Synchronized Audio Player */}
      <AudioPlayer
        currentTime={currentTime}
        duration={meeting.duration_seconds || 60}
        onTimeUpdate={setCurrentTime}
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
              {meeting.summary?.executive_summary || 'No summary available.'}
            </p>

            <div className="pt-3 border-t border-navy-800 space-y-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Key Takeaways
              </h4>
              <ul className="space-y-1.5">
                {(meeting.summary?.key_points || []).map((pt, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-xs text-slate-300">
                    <span className="w-1.5 h-1.5 rounded-full bg-brand-glow shrink-0 mt-1.5" />
                    <span>{pt}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Topics Breakdown */}
          <div className="glass-panel rounded-2xl p-6 space-y-3">
            <h3 className="text-sm font-bold text-white">Discussion Topics</h3>
            <div className="space-y-2.5">
              {(meeting.summary?.topics || []).map((t, idx) => (
                <div
                  key={idx}
                  onClick={() => handleSeek(t.start_time)}
                  className="p-3 rounded-xl bg-navy-900/60 border border-navy-800 hover:border-brand-purple/40 transition cursor-pointer group"
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-200 group-hover:text-brand-glow transition">
                      {t.topic}
                    </span>
                    <span className="text-[10px] font-mono text-slate-400">
                      {Math.floor(t.start_time / 60)}:{(t.start_time % 60).toString().padStart(2, '0')}s
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1 line-clamp-2">
                    {t.summary}
                  </p>
                </div>
              ))}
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

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(meeting.decisions || []).map((dec) => (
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

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(meeting.tasks || []).map((task) => (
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
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
