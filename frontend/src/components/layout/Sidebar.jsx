import React from 'react';
import {
  LayoutDashboard,
  Video,
  Upload,
  CheckSquare,
  GitMerge,
  Bot,
  BarChart3,
  Sparkles,
  Database
} from 'lucide-react';

const navItems = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'meetings', label: 'Meetings', icon: Video, count: '2' },
  { id: 'upload', label: 'Upload Recording', icon: Upload },
  { id: 'tasks', label: 'Action Items', icon: CheckSquare, count: '2' },
  { id: 'decisions', label: 'Decision Traceability', icon: GitMerge, badge: 'Novel' },
  { id: 'assistant', label: 'AI Meeting Memory', icon: Bot, badge: 'RAG' },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
];

export default function Sidebar({ activeTab, onTabChange }) {
  return (
    <aside className="w-64 border-r border-navy-800 bg-navy-950 flex flex-col shrink-0 min-h-screen">
      {/* Brand Header */}
      <div className="h-16 px-6 flex items-center gap-3 border-b border-navy-800">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-brand-violet to-brand-fuchsia flex items-center justify-center text-white shadow-glow-sm">
          <Sparkles size={18} />
        </div>
        <div>
          <span className="font-bold text-sm text-white tracking-wide block">
            AETHERIA
          </span>
          <span className="text-[10px] tracking-wider uppercase text-brand-glow block font-mono">
            Meeting Intelligence
          </span>
        </div>
      </div>

      {/* Navigation Links */}
      <nav className="p-4 space-y-1.5 flex-1">
        <div className="px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
          Core Platform
        </div>

        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onTabChange(item.id)}
              className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-lg text-sm font-medium transition-all duration-200 ${
                isActive
                  ? 'bg-gradient-to-r from-brand-violet/25 to-brand-electric/15 text-white border border-brand-purple/40 shadow-glow-sm'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-navy-900 border border-transparent'
              }`}
            >
              <div className="flex items-center gap-3">
                <Icon
                  size={18}
                  className={isActive ? 'text-brand-glow' : 'text-slate-400'}
                />
                <span>{item.label}</span>
              </div>

              {item.badge && (
                <span className="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-brand-violet/30 text-brand-glow border border-brand-purple/40 font-mono">
                  {item.badge}
                </span>
              )}

              {item.count && (
                <span className="px-2 py-0.5 rounded-full text-xs font-mono bg-navy-800 text-slate-400">
                  {item.count}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Novel Engine Footer Pill */}
      <div className="p-4 border-t border-navy-800 m-3 rounded-xl glass-panel">
        <div className="flex items-center gap-2 text-xs font-semibold text-brand-glow mb-1">
          <Database size={14} />
          <span>Vector Memory Active</span>
        </div>
        <p className="text-[11px] text-slate-400 leading-relaxed">
          ChromaDB workspace isolation & cross-meeting RAG indexing enabled.
        </p>
      </div>
    </aside>
  );
}
