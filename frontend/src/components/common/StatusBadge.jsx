import React from 'react';

const statusConfigs = {
  completed: {
    label: 'Completed',
    bg: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
    dot: 'bg-emerald-400',
  },
  processing: {
    label: 'Processing',
    bg: 'bg-brand-purple/15 text-brand-glow border-brand-purple/40 animate-pulse',
    dot: 'bg-brand-glow',
  },
  in_progress: {
    label: 'In Progress',
    bg: 'bg-sky-500/10 text-sky-400 border-sky-500/30',
    dot: 'bg-sky-400',
  },
  pending: {
    label: 'Pending',
    bg: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
    dot: 'bg-amber-400',
  },
  amended: {
    label: 'Amended',
    bg: 'bg-purple-500/15 text-purple-300 border-purple-500/30',
    dot: 'bg-purple-400',
  },
  active: {
    label: 'Active Decision',
    bg: 'bg-violet-500/15 text-violet-300 border-violet-500/40',
    dot: 'bg-violet-400',
  },
  failed: {
    label: 'Failed',
    bg: 'bg-rose-500/10 text-rose-400 border-rose-500/30',
    dot: 'bg-rose-400',
  },
};

export default function StatusBadge({ status = 'pending', labelOverride = null }) {
  const config = statusConfigs[status.toLowerCase()] || statusConfigs.pending;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${config.bg}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${config.dot}`} />
      {labelOverride || config.label}
    </span>
  );
}
