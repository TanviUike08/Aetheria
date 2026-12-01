import React, { useState } from 'react';
import { Layers, ShieldCheck, Plus, Bot, LogOut, ChevronDown, Settings } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export default function Navbar({
  onNewMeeting,
  onToggleAssistant,
  systemHealth,
  workspacesOverride = null,
  activeWorkspaceOverride = null,
  onSelectWorkspace = null,
  onOpenCreateWorkspace = null,
  onOpenWorkspaceSettings = null,
}) {
  const {
    user,
    workspaces: authWorkspaces,
    activeWorkspace: authActiveWorkspace,
    switchWorkspace,
    logout,
    token,
  } = useAuth();
  const [showWorkspaceMenu, setShowWorkspaceMenu] = useState(false);
  const [showUserMenu, setShowUserMenu] = useState(false);

  const workspaces = workspacesOverride || authWorkspaces;
  const activeWorkspace = activeWorkspaceOverride || authActiveWorkspace;

  const isDemo = token === 'demo-token';
  const avatarUrl = user?.avatar_url || `https://api.dicebear.com/7.x/avataaars/svg?seed=${user?.full_name || 'Alex'}`;

  const handleWorkspaceSelect = (wsId) => {
    if (onSelectWorkspace) {
      onSelectWorkspace(wsId);
    } else {
      switchWorkspace(wsId);
    }
    setShowWorkspaceMenu(false);
  };

  return (
    <header className="h-16 border-b border-navy-800 bg-navy-950/80 backdrop-blur-md px-6 flex items-center justify-between sticky top-0 z-30">
      <div className="flex items-center gap-4">
        {/* Workspace Selector Dropdown */}
        <div className="relative">
          <button
            onClick={() => setShowWorkspaceMenu(!showWorkspaceMenu)}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-navy-900 border border-brand-purple/20 hover:border-brand-purple/40 text-sm font-medium text-slate-200 transition"
          >
            <Layers size={16} className="text-brand-glow" />
            <span className="font-semibold">{activeWorkspace?.name || 'Workspace'}</span>
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-brand-purple/20 text-brand-glow uppercase font-mono">
              {activeWorkspace?.role || 'owner'}
            </span>
            <ChevronDown size={14} className="text-slate-400" />
          </button>

          {showWorkspaceMenu && (
            <div className="absolute left-0 mt-2 w-64 glass-panel rounded-xl border border-brand-purple/30 shadow-glow-sm py-2 z-50 animate-fadeIn">
              <div className="px-3 py-1 text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                Switch Workspace
              </div>
              {workspaces?.map((ws) => (
                <button
                  key={ws.id}
                  onClick={() => handleWorkspaceSelect(ws.id)}
                  className={`w-full text-left px-3 py-2 text-xs flex items-center justify-between hover:bg-brand-purple/10 transition ${
                    activeWorkspace?.id === ws.id ? 'text-brand-glow font-semibold bg-brand-purple/5' : 'text-slate-300'
                  }`}
                >
                  <span className="truncate">{ws.name}</span>
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-navy-800 text-slate-400 uppercase font-mono">
                    {ws.role || 'member'}
                  </span>
                </button>
              ))}

              {(onOpenCreateWorkspace || onOpenWorkspaceSettings) && (
                <div className="mt-1.5 pt-1.5 border-t border-navy-800 space-y-0.5">
                  {onOpenCreateWorkspace && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowWorkspaceMenu(false);
                        onOpenCreateWorkspace();
                      }}
                      className="w-full text-left px-3 py-2 text-xs flex items-center gap-2 text-brand-glow hover:bg-brand-purple/10 font-semibold transition"
                    >
                      <Plus size={13} />
                      <span>Create Workspace</span>
                    </button>
                  )}
                  {onOpenWorkspaceSettings && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowWorkspaceMenu(false);
                        onOpenWorkspaceSettings();
                      }}
                      className="w-full text-left px-3 py-2 text-xs flex items-center gap-2 text-slate-300 hover:text-white hover:bg-brand-purple/10 transition"
                    >
                      <Settings size={13} />
                      <span>Workspace & Team Settings</span>
                    </button>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Backend & Model Status Indicator */}
        <div className="hidden md:flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300">
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span>Backend: {systemHealth?.status || 'Online'}</span>
          <span className="text-slate-500">•</span>
          <span className="font-mono text-slate-400">Gemini: {systemHealth?.services?.gemini_api?.model || 'gemini-3.8-flash'}</span>
        </div>

        {/* Mode Indicator */}
        {isDemo && (
          <div className="hidden lg:flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-amber-500/10 border border-amber-500/30 text-[11px] text-amber-300">
            <ShieldCheck size={12} />
            <span>Demo Session</span>
          </div>
        )}
      </div>

      <div className="flex items-center gap-3">
        {/* Toggle Assistant Drawer */}
        <button
          onClick={onToggleAssistant}
          className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-navy-900 border border-brand-purple/30 hover:border-brand-purple text-xs font-semibold text-brand-glow hover:text-white transition"
          title="Open AI Meeting Assistant"
        >
          <Bot size={15} />
          <span className="hidden sm:inline">Ask Memory</span>
        </button>

        {/* New Meeting CTA */}
        <button
          onClick={onNewMeeting}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple hover:to-brand-fuchsia text-white text-sm font-semibold shadow-glow-sm hover:shadow-glow-md transition-all duration-300 active:scale-95"
        >
          <Plus size={16} />
          <span>Upload Recording</span>
        </button>

        {/* User Profile Menu */}
        <div className="relative pl-2 border-l border-navy-800">
          <button
            onClick={() => setShowUserMenu(!showUserMenu)}
            className="flex items-center gap-2.5 p-1 rounded-lg hover:bg-navy-900 transition text-left"
          >
            <img
              src={avatarUrl}
              alt="Avatar"
              className="w-8 h-8 rounded-full border border-brand-purple/40 bg-navy-800"
            />
            <div className="hidden lg:block">
              <div className="text-xs font-semibold text-slate-200 leading-tight">
                {user?.full_name || 'Alex Chen'}
              </div>
              <div className="text-[10px] text-slate-400 leading-tight truncate max-w-[120px]">
                {user?.email || 'Authenticated'}
              </div>
            </div>
            <ChevronDown size={12} className="text-slate-400 hidden lg:block" />
          </button>

          {showUserMenu && (
            <div className="absolute right-0 mt-2 w-52 glass-panel rounded-xl border border-brand-purple/30 shadow-glow-md py-2 z-50 animate-fadeIn">
              <div className="px-3 py-2 border-b border-navy-800">
                <p className="text-xs font-semibold text-white truncate">{user?.full_name}</p>
                <p className="text-[10px] text-slate-400 truncate">{user?.email}</p>
              </div>
              <button
                onClick={async () => {
                  setShowUserMenu(false);
                  await logout();
                }}
                className="w-full text-left px-3 py-2 text-xs flex items-center gap-2 text-rose-300 hover:bg-rose-500/10 transition mt-1"
              >
                <LogOut size={14} className="text-rose-400" />
                <span>Sign Out</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
