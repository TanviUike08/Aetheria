import React, { useState, useEffect } from 'react';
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
import { BarChart3, TrendingUp, CheckCircle, Clock, Video } from 'lucide-react';
import MetricCard from '../components/common/MetricCard';
import { meetingService } from '../services/meetingService';

const STATUS_COLORS = {
  pending: '#F59E0B',
  in_progress: '#0EA5E9',
  completed: '#10B981',
  blocked: '#F43F5E',
};

export default function AnalyticsPage({ workspaceId }) {
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadStats() {
      try {
        setLoading(true);
        const data = await meetingService.getDashboardAnalytics(
          workspaceId || '00000000-0000-0000-0000-000000000010'
        );
        setAnalytics(data);
      } catch (err) {
        console.error('Failed to load analytics:', err);
      } finally {
        setLoading(false);
      }
    }
    loadStats();
  }, [workspaceId]);

  if (loading || !analytics) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-3">
        <div className="w-8 h-8 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400 font-mono">Aggregating workspace metrics...</p>
      </div>
    );
  }

  // Format task status for pie chart
  const taskStatusData = Object.entries(analytics.tasks_by_status || {})
    .filter(([_, count]) => count > 0)
    .map(([status, count]) => ({
      name: status.replace('_', ' ').toUpperCase(),
      value: count,
      color: STATUS_COLORS[status] || '#8B5CF6',
    }));

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2">
          <BarChart3 size={24} className="text-brand-glow" />
          <span>Meeting & Productivity Analytics</span>
        </h1>
        <p className="text-xs text-slate-400 mt-1">
          Performance indicators, duration distributions, and action item follow-through metrics.
        </p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Meetings"
          value={analytics.total_meetings}
          subtitle="Processed in workspace"
          icon={Video}
        />
        <MetricCard
          title="Total Hours"
          value={`${analytics.total_hours} hrs`}
          subtitle="Recorded audio content"
          icon={Clock}
        />
        <MetricCard
          title="Tracked Tasks"
          value={analytics.total_tasks}
          subtitle="Extracted commitments"
          icon={CheckCircle}
        />
        <MetricCard
          title="Decision Links"
          value={analytics.links_discovered}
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

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.meeting_durations || []}>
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
        </div>

        {/* Task Status Distribution */}
        <div className="glass-panel rounded-2xl p-6 space-y-4">
          <div>
            <h3 className="text-sm font-bold text-white">Action Items Velocity</h3>
            <p className="text-xs text-slate-400">Distribution of tasks by current status</p>
          </div>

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
        </div>
      </div>
    </div>
  );
}
