import React, { useState, useEffect, useCallback } from 'react';
import {
  Users,
  Layers,
  UserPlus,
  ShieldCheck,
  Trash2,
  Plus,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Copy,
  Check,
  Info
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { meetingService } from '../services/meetingService';
import Modal from '../components/common/Modal';

const ROLE_STYLES = {
  owner: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  admin: 'bg-brand-purple/20 text-brand-glow border-brand-purple/40',
  member: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  guest: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
};

export default function WorkspaceSettingsPage({
  activeWorkspace,
  onOpenCreateWorkspace,
  onWorkspaceChanged
}) {
  const { user } = useAuth();
  const [members, setMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Invite form state
  const [inviteMode, setInviteMode] = useState('email'); // email | user_id
  const [inviteIdentifier, setInviteIdentifier] = useState('');
  const [inviteRole, setInviteRole] = useState('member');
  const [inviting, setInviting] = useState(false);
  const [inviteError, setInviteError] = useState('');

  // Role mutation & removal state
  const [updatingMemberId, setUpdatingMemberId] = useState(null);
  const [memberToRemove, setMemberToRemove] = useState(null);
  const [removing, setRemoving] = useState(false);
  const [copiedId, setCopiedId] = useState(false);

  const callerRole =
    members.find((m) => String(m.user_id) === String(user?.id))?.role ||
    activeWorkspace?.role ||
    'member';
  const canManageMembers = callerRole === 'owner' || callerRole === 'admin';

  const fetchMembers = useCallback(async () => {
    if (!activeWorkspace?.id) {
      setMembers([]);
      setLoading(false);
      return;
    }
    try {
      setLoading(true);
      setError('');
      const data = await meetingService.getWorkspaceMembers(activeWorkspace.id);
      setMembers(data || []);
    } catch (err) {
      console.error('Failed to load workspace members:', err);
      setError(err?.response?.data?.detail || err?.message || 'Unable to load workspace members.');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace?.id]);

  useEffect(() => {
    fetchMembers();
  }, [fetchMembers]);

  const handleCopyWorkspaceId = async () => {
    if (!activeWorkspace?.id || !navigator?.clipboard) return;
    try {
      await navigator.clipboard.writeText(activeWorkspace.id);
      setCopiedId(true);
      setTimeout(() => setCopiedId(false), 2000);
    } catch {
      // Clipboard write unavailable in restricted context
    }
  };

  const handleInviteSubmit = async (e) => {
    e.preventDefault();
    if (!activeWorkspace?.id) return;
    const trimmed = inviteIdentifier.trim();
    if (!trimmed) {
      setInviteError(inviteMode === 'email' ? 'Please enter a registered email address.' : 'Please enter a user UUID.');
      return;
    }

    setInviting(true);
    setInviteError('');
    setSuccessMsg('');
    try {
      const payload =
        inviteMode === 'email'
          ? { email: trimmed.toLowerCase(), role: inviteRole }
          : { user_id: trimmed, role: inviteRole };

      await meetingService.inviteWorkspaceMember(activeWorkspace.id, payload);
      setInviteIdentifier('');
      setSuccessMsg(`Invited member (${trimmed}) as ${inviteRole}.`);
      setTimeout(() => setSuccessMsg(''), 4000);
      await fetchMembers();
    } catch (err) {
      setInviteError(err?.response?.data?.detail || err?.message || 'Failed to invite workspace member.');
    } finally {
      setInviting(false);
    }
  };

  const handleRoleChange = async (targetUserId, newRole) => {
    if (!activeWorkspace?.id) return;
    setUpdatingMemberId(targetUserId);
    setError('');
    setSuccessMsg('');
    try {
      await meetingService.updateWorkspaceMemberRole(activeWorkspace.id, targetUserId, newRole);
      setMembers((prev) =>
        prev.map((m) => (m.user_id === targetUserId ? { ...m, role: newRole } : m))
      );
      setSuccessMsg(`Updated member role to ${newRole}.`);
      setTimeout(() => setSuccessMsg(''), 3500);
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Failed to update member role.');
    } finally {
      setUpdatingMemberId(null);
    }
  };

  const handleConfirmRemove = async () => {
    if (!activeWorkspace?.id || !memberToRemove) return;
    setRemoving(true);
    setError('');
    setSuccessMsg('');
    try {
      const removingSelf = String(memberToRemove.user_id) === String(user?.id);
      await meetingService.removeWorkspaceMember(activeWorkspace.id, memberToRemove.user_id);
      setMemberToRemove(null);
      if (removingSelf && onWorkspaceChanged) {
        await onWorkspaceChanged();
      } else {
        setSuccessMsg(`Removed ${memberToRemove.full_name || memberToRemove.email || 'member'} from workspace.`);
        setTimeout(() => setSuccessMsg(''), 4000);
        await fetchMembers();
      }
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Failed to remove workspace member.');
      setMemberToRemove(null);
    } finally {
      setRemoving(false);
    }
  };

  if (!activeWorkspace?.id) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-4 glass-panel rounded-2xl border border-dashed border-slate-700 p-8 text-center">
        <Layers className="w-12 h-12 text-slate-500" />
        <div>
          <h3 className="text-base font-semibold text-slate-200">No Active Workspace</h3>
          <p className="text-xs text-slate-400 max-w-sm mt-1">
            Select an existing workspace or create a new multi-tenant workspace to manage team access.
          </p>
        </div>
        {onOpenCreateWorkspace && (
          <button
            type="button"
            onClick={onOpenCreateWorkspace}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric text-white text-xs font-semibold shadow-glow-sm"
          >
            <Plus size={14} />
            <span>Create Workspace</span>
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Workspace Header Card */}
      <div className="glass-panel rounded-2xl p-6 lg:p-8 border border-brand-purple/30 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-purple/15 border border-brand-purple/30 text-xs text-brand-glow font-medium">
            <Layers size={13} />
            <span>Multi-Tenant RLS Workspace</span>
          </div>
          <h1 className="text-2xl font-extrabold text-white tracking-tight">
            {activeWorkspace.name}
          </h1>
          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400 font-mono">
            <span>Slug: {activeWorkspace.slug}</span>
            <span>•</span>
            <span className={`px-2 py-0.5 rounded-full text-[11px] uppercase border ${ROLE_STYLES[callerRole] || ROLE_STYLES.member}`}>
              Your Role: {callerRole}
            </span>
            <span>•</span>
            <button
              type="button"
              onClick={handleCopyWorkspaceId}
              className="inline-flex items-center gap-1 text-slate-400 hover:text-brand-glow transition"
              title="Copy workspace ID"
            >
              <span>ID: {activeWorkspace.id.slice(0, 8)}...</span>
              {copiedId ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
            </button>
          </div>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={fetchMembers}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-navy-900 border border-navy-800 hover:border-brand-purple/40 text-xs font-semibold text-slate-300 hover:text-white transition"
          >
            <RefreshCw size={13} />
            <span>Refresh</span>
          </button>
          {onOpenCreateWorkspace && (
            <button
              type="button"
              onClick={onOpenCreateWorkspace}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-white text-xs font-semibold shadow-glow-sm transition"
            >
              <Plus size={14} />
              <span>Create Workspace</span>
            </button>
          )}
        </div>
      </div>

      {/* Feedback Banners */}
      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-between gap-3 text-xs text-rose-300">
          <div className="flex items-center gap-2">
            <AlertTriangle size={15} className="text-rose-400 shrink-0" />
            <span>{error}</span>
          </div>
          <button type="button" onClick={() => setError('')} className="text-rose-200 hover:text-white font-medium">
            Dismiss
          </button>
        </div>
      )}

      {successMsg && (
        <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center gap-2 text-xs text-emerald-300">
          <CheckCircle2 size={16} className="text-emerald-400 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Invite Member Panel */}
        <div className="glass-panel rounded-2xl p-6 space-y-4 border border-navy-800">
          <div className="flex items-center gap-2">
            <UserPlus size={18} className="text-brand-glow" />
            <h2 className="text-sm font-bold text-white">Invite Team Member</h2>
          </div>

          {!canManageMembers ? (
            <div className="p-4 rounded-xl bg-navy-900/70 border border-navy-800 text-xs text-slate-400 leading-relaxed">
              Only workspace <span className="text-slate-200 font-semibold">owners</span> and{' '}
              <span className="text-slate-200 font-semibold">admins</span> can invite members or modify member roles.
            </div>
          ) : (
            <form onSubmit={handleInviteSubmit} className="space-y-4">
              {inviteError && (
                <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300 flex items-start gap-2">
                  <AlertTriangle size={14} className="text-rose-400 shrink-0 mt-0.5" />
                  <span>{inviteError}</span>
                </div>
              )}

              <div className="flex items-center gap-1.5 p-1 rounded-lg bg-navy-900 border border-navy-800">
                {[
                  { id: 'email', label: 'By Email' },
                  { id: 'user_id', label: 'By User ID' },
                ].map((mode) => (
                  <button
                    key={mode.id}
                    type="button"
                    onClick={() => {
                      setInviteMode(mode.id);
                      setInviteError('');
                    }}
                    className={`flex-1 py-1.5 rounded-md text-xs font-semibold transition ${
                      inviteMode === mode.id
                        ? 'bg-brand-violet/30 text-white border border-brand-purple/40'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {mode.label}
                  </button>
                ))}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  {inviteMode === 'email' ? 'Registered User Email' : 'Registered User UUID'}
                </label>
                <input
                  type={inviteMode === 'email' ? 'email' : 'text'}
                  required
                  value={inviteIdentifier}
                  onChange={(e) => setInviteIdentifier(e.target.value)}
                  placeholder={inviteMode === 'email' ? 'teammate@company.com' : '00000000-0000-0000-0000-000000000000'}
                  className="w-full px-3.5 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Assigned Role
                </label>
                <select
                  value={inviteRole}
                  onChange={(e) => setInviteRole(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
                >
                  <option value="member">Member (Create & edit workspace content)</option>
                  <option value="guest">Guest (Read-only workspace access)</option>
                  {callerRole === 'owner' && (
                    <option value="admin">Admin (Manage members & meetings)</option>
                  )}
                </select>
              </div>

              <div className="p-3 rounded-xl bg-navy-950/80 border border-navy-800 text-[11px] text-slate-400 flex items-start gap-2 leading-relaxed">
                <Info size={14} className="text-brand-glow shrink-0 mt-0.5" />
                <span>
                  Enforces Supabase RLS: email lookup resolves registered co-members visible to your JWT. Use User ID to invite external registered accounts without cross-tenant email exposure.
                </span>
              </div>

              <button
                type="submit"
                disabled={inviting}
                className="w-full flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-xs font-semibold text-white shadow-glow-sm disabled:opacity-50 transition"
              >
                <UserPlus size={14} />
                <span>{inviting ? 'Inviting...' : 'Add Workspace Member'}</span>
              </button>
            </form>
          )}
        </div>

        {/* Members List Panel */}
        <div className="lg:col-span-2 glass-panel rounded-2xl p-6 space-y-4 border border-navy-800">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Users size={18} className="text-brand-glow" />
              <h2 className="text-sm font-bold text-white">
                Workspace Members ({members.length})
              </h2>
            </div>
            <span className="text-[11px] font-mono text-slate-400 flex items-center gap-1">
              <ShieldCheck size={13} className="text-emerald-400" />
              <span>RLS Protected</span>
            </span>
          </div>

          {loading ? (
            <div className="h-48 flex flex-col items-center justify-center gap-3">
              <div className="w-7 h-7 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
              <p className="text-xs text-slate-400 font-mono">Loading workspace roster...</p>
            </div>
          ) : members.length === 0 ? (
            <div className="p-8 text-center border border-dashed border-navy-800 rounded-xl text-xs text-slate-400">
              No members returned for this workspace.
            </div>
          ) : (
            <div className="space-y-3">
              {members.map((member) => {
                const isSelf = String(member.user_id) === String(user?.id);
                const isOwnerRow = member.role === 'owner';
                const canChangeRole =
                  !isOwnerRow &&
                  (callerRole === 'owner' ||
                    (callerRole === 'admin' && ['member', 'guest'].includes(member.role)));
                const canRemove =
                  !isOwnerRow &&
                  (isSelf ||
                    callerRole === 'owner' ||
                    (callerRole === 'admin' && ['member', 'guest'].includes(member.role)));

                return (
                  <div
                    key={member.id || member.user_id}
                    className="p-4 rounded-xl bg-navy-900/70 border border-navy-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <img
                        src={
                          member.avatar_url ||
                          `https://api.dicebear.com/7.x/avataaars/svg?seed=${encodeURIComponent(
                            member.full_name || member.user_id
                          )}`
                        }
                        alt={member.full_name || 'Member'}
                        className="w-9 h-9 rounded-full border border-brand-purple/30 bg-navy-800 shrink-0"
                      />
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold text-white truncate">
                            {member.full_name || 'Workspace Member'}
                          </span>
                          {isSelf && (
                            <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 text-[10px] font-mono">
                              You
                            </span>
                          )}
                        </div>
                        <p className="text-[11px] text-slate-400 truncate font-mono">
                          {member.email || member.user_id}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-2.5 shrink-0">
                      {canChangeRole ? (
                        <select
                          value={member.role}
                          disabled={updatingMemberId === member.user_id}
                          onChange={(e) => handleRoleChange(member.user_id, e.target.value)}
                          aria-label={`Role for ${member.full_name || member.email}`}
                          className="px-2.5 py-1.5 rounded-lg bg-navy-950 border border-navy-700 text-xs text-slate-200 focus:outline-none focus:border-brand-purple disabled:opacity-50"
                        >
                          {callerRole === 'owner' && <option value="admin">Admin</option>}
                          <option value="member">Member</option>
                          <option value="guest">Guest</option>
                        </select>
                      ) : (
                        <span
                          className={`px-2.5 py-1 rounded-full text-[11px] font-mono uppercase border ${
                            ROLE_STYLES[member.role] || ROLE_STYLES.member
                          }`}
                        >
                          {member.role}
                        </span>
                      )}

                      {canRemove && (
                        <button
                          type="button"
                          onClick={() => setMemberToRemove(member)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-300 text-xs font-semibold transition"
                          title={isSelf ? 'Leave workspace' : 'Remove member'}
                        >
                          <Trash2 size={13} />
                          <span>{isSelf ? 'Leave' : 'Remove'}</span>
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Confirm Removal Modal */}
      <Modal
        isOpen={Boolean(memberToRemove)}
        onClose={() => !removing && setMemberToRemove(null)}
        title={
          String(memberToRemove?.user_id) === String(user?.id)
            ? 'Leave Workspace'
            : 'Remove Workspace Member'
        }
        subtitle="Access to workspace meetings, decisions, tasks, and vector memory will be revoked immediately."
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/25 text-xs text-rose-200 leading-relaxed">
            {String(memberToRemove?.user_id) === String(user?.id)
              ? `Are you sure you want to leave "${activeWorkspace.name}"?`
              : `Are you sure you want to remove ${memberToRemove?.full_name || memberToRemove?.email || 'this member'} from "${activeWorkspace.name}"?`}
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              disabled={removing}
              onClick={() => setMemberToRemove(null)}
              className="px-4 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-xs font-semibold text-slate-300 transition disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={removing}
              onClick={handleConfirmRemove}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-500 text-xs font-semibold text-white transition disabled:opacity-50"
            >
              <Trash2 size={13} />
              <span>{removing ? 'Removing...' : 'Confirm'}</span>
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
