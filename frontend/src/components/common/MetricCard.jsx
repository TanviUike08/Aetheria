import React from 'react';

export default function MetricCard({ title, value, subtitle, icon: Icon, trend }) {
  return (
    <div className="glass-panel glass-panel-hover rounded-xl p-5 relative overflow-hidden group">
      {/* Subtle background glow circle */}
      <div className="absolute -right-6 -bottom-6 w-24 h-24 bg-brand-violet/10 rounded-full blur-xl group-hover:bg-brand-violet/20 transition-all duration-500 pointer-events-none" />

      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold tracking-wider text-slate-400 uppercase">
          {title}
        </span>
        {Icon && (
          <div className="w-9 h-9 rounded-lg bg-navy-800 border border-brand-purple/20 flex items-center justify-center text-brand-glow shadow-glow-sm">
            <Icon size={18} />
          </div>
        )}
      </div>

      <div className="mt-3 flex items-baseline gap-2">
        <span className="text-2xl lg:text-3xl font-bold tracking-tight text-white font-mono">
          {value}
        </span>
        {trend && (
          <span className="text-xs font-medium text-emerald-400 flex items-center">
            {trend}
          </span>
        )}
      </div>

      {subtitle && (
        <p className="mt-1 text-xs text-slate-400 line-clamp-1">
          {subtitle}
        </p>
      )}
    </div>
  );
}
