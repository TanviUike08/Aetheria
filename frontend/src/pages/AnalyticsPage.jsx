import React, { useState, useEffect, useCallback } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend
} from 'recharts';
import {
  BarChart3,
  TrendingUp,
  CheckCircle,
  Clock,
  Video,
  AlertTriangle,
  RefreshCw,
  Sparkles,
  Inbox
} from 'lucide-react';
import MetricCard from '../components/common/MetricCard';
import { meetingService } from '../services/meetingService';

const STATUS_COLORS = {
  pending: '#F59E0B',
  in_progress: '#0EA5E9',
  completed: '#10B981',
  blocked: '#F43F5E',
  cancelled: '#64748B',
};

export default function AnalyticsPage({ workspaceId }) {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadStats = useCallback(async () => {
    if (!workspaceId) {
      setAnalytics(null);
      setError('');
      setLoading(false);
      return;
    }
    try {
      setLoading(true);
      setError('');
      const data = await meetingService.getDashboardAnalytics(workspaceId);
      setAnalytics(data || null);
    } catch (err) {
      console.error('Failed to load analytics:', err);
      setError(err?.message || 'Unable to load workspace analytics.');
    } finally {
      setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    loadStats();
  }, [loadStats]);

  if (!workspaceId) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-3 glass-panel rounded-2xl border border-dashed border-slate-700 p-8 text-center">
        <TrendingUp className="w-12 h-12 text-slate-500" />
        <h3 className="text-base font-semibold text-slate-200">No Workspace Selected</h3>
        <p className="text-sm text-slate-400 max-w-sm">Please select a workspace from the top navigation to view analytics and metrics.</p>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-3">
        <div className="w-8 h-8 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400 font-mono">Aggregating workspace metrics...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-4 glass-panel rounded-2xl border border-rose-500/30 p-8 text-center">
        <div className="w-12 h-12 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-center text-rose-400">
          <AlertTriangle size={24} />
        </div>
        <div>
          <h3 className="text-base font-bold text-white">Failed to Load Analytics</h3>
          <p className="text-xs text-slate-400 mt-1 max-w-md">{error}</p>
        </div>
        <button
          type="button"
          onClick={loadStats}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-navy-900 border border-brand-purple/40 hover:border-brand-purple text-xs font-semibold text-brand-glow hover:text-white transition"
        >
          <RefreshCw size={14} />
          <span>Retry</span>
        </button>
      </div>
    );
  }

  if (!analytics) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-3 glass-panel rounded-2xl border border-dashed border-navy-800 p-8 text-center">
        <Inbox className="w-10 h-10 text-slate-600" />
        <h3 className="text-base font-semibold text-slate-200">No Analytics Available</h3>
        <p className="text-xs text-slate-400 max-w-sm">Upload and process meeting recordings in this workspace to populate analytics.</p>
      </div>
    );
  }

  const meetingDurations = analytics.meeting_durations || [];
  const topTopics = analytics.top_topics || [];
  const maxTopicCount = topTopics.reduce((max, item) => Math.max(max, Number(item?.count || 0)), 1);

  // Format task status for pie chart
  const taskStatusData = Object.entries(analytics.tasks_by_status || {})
    .filter(([, count]) => count > 0)
    .map(([status, count]) => ({
      name: status.replace('_', ' ').toUpperCase(),
      value: count,
      color: STATUS_COLORS[status] || '#8B5CF6',
    }));

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2">
            <BarChart3 size={24} className="text-brand-glow" />
            <span>Meeting & Productivity Analytics</span>
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Performance indicators, duration distributions, top recurring topics, and action item follow-through metrics.
          </p>
        </div>

        <button
          type="button"
          onClick={loadStats}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-900 border border-navy-800 hover:border-brand-purple/40 text-xs font-semibold text-slate-300 hover:text-white transition shrink-0"
        >
          <RefreshCw size={13} />
          <span>Refresh</span>
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Meetings"
          value={analytics.total_meetings ?? 0}
          subtitle="Processed in workspace"
          icon={Video}
        />
        <MetricCard
          title="Total Hours"
          value={`${analytics.total_hours ?? 0} hrs`}
          subtitle="Recorded audio content"
          icon={Clock}
        />
        <MetricCard
          title="Tracked Tasks"
          value={analytics.total_tasks ?? 0}
          subtitle="Extracted commitments"
          icon={CheckCircle}
        />
        <MetricCard
          title="Decision Links"
          value={analytics.links_discovered ?? 0}
          subtitle="Cross-meeting relations"
          icon={TrendingUp}
        />
      </div>

      {/* Visual Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Meeting Durations Bar Chart */}
        <div className="glass-panel rounded-2xl p-6 space-y-4">
          <div>
            <h3 className="text-sm font-bold text-white">Meeting Durations</h3>
            <p className="text-xs text-slate-400">Duration in minutes across recent sessions</p>
          </div>

          {meetingDurations.length === 0 ? (
            <div className="h-64 flex flex-col items-center justify-center text-center border border-dashed border-navy-800 rounded-xl p-6 gap-2">
              <Clock size={22} className="text-slate-600" />
              <p className="text-xs text-slate-400">No processed meeting durations recorded yet.</p>
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={meetingDurations}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                  <XAxis dataKey="date" stroke="#94A3B8" fontSize={11} />
                  <YAxis stroke="#94A3B8" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0F172A',
                      borderColor: '#7C3AED',
                      borderRadius: '8px',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="duration_minutes" fill="#8B5CF6" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Task Status Distribution */}
        <div className="glass-panel rounded-2xl p-6 space-y-4">
          <div>
            <h3 className="text-sm font-bold text-white">Action Items Velocity</h3>
            <p className="text-xs text-slate-400">Distribution of tasks by current status</p>
          </div>

          {taskStatusData.length === 0 ? (
            <div className="h-64 flex flex-col items-center justify-center text-center border border-dashed border-navy-800 rounded-xl p-6 gap-2">
              <CheckCircle size={22} className="text-slate-600" />
              <p className="text-xs text-slate-400">No action items tracked in this workspace yet.</p>
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={taskStatusData}
                    cx="50%"
                    cy="50%"
                    innerRadius={60}
                    outerRadius={85}
                    paddingAngle={5}
                    dataKey="value"
                  >
                    {taskStatusData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0F172A',
                      borderColor: '#7C3AED',
                      borderRadius: '8px',
                      fontSize: '12px',
                    }}
                  />
                  <Legend
                    verticalAlign="bottom"
                    height={36}
                    formatter={(value) => <span className="text-xs text-slate-300">{value}</span>}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Top Discussion Topics */}
      <div className="glass-panel rounded-2xl p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Sparkles size={16} className="text-brand-glow" />
              <span>Top Recurring Discussion Topics</span>
            </h3>
            <p className="text-xs text-slate-400">Most frequent AI-extracted themes across workspace meeting summaries</p>
          </div>
          <span className="text-xs font-mono text-slate-400">{topTopics.length} Topics</span>
        </div>

        {topTopics.length === 0 ? (
          <div className="p-6 text-center border border-dashed border-navy-800 rounded-xl text-xs text-slate-400">
            No recurring discussion topics extracted yet. Process meeting recordings with Gemini to populate topic intelligence.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {topTopics.map((item, idx) => {
              const count = Number(item?.count || 0);
              const pct = Math.max(8, Math.round((count / maxTopicCount) * 100));
              return (
                <div
                  key={`${item.topic}-${idx}`}
                  className="p-3.5 rounded-xl bg-navy-900/70 border border-navy-800 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-semibold text-slate-200 truncate">{item.topic}</span>
                    <span className="px-2 py-0.5 rounded-full bg-brand-purple/20 text-brand-glow font-mono text-[11px] shrink-0">
                      {count} {count === 1 ? 'meeting' : 'meetings'}
                    </span>
                  </div>
                  <div className="h-1.5 w-full bg-navy-950 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-gradient-to-r from-brand-violet to-brand-electric rounded-full"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
