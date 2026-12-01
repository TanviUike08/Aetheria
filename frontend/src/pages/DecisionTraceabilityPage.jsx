import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  GitMerge,
  Sparkles,
  ShieldCheck,
  Filter,
  Search,
  Edit3,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Inbox,
  ExternalLink
} from 'lucide-react';
import StatusBadge from '../components/common/StatusBadge';
import Modal from '../components/common/Modal';
import { assistantService } from '../services/assistantService';

function formatSeconds(secs) {
  const total = Math.max(0, Math.floor(Number(secs) || 0));
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
}

function getContinuityBadge(decision, links) {
  const outgoingLink = links.find((l) => l.source_decision_id === decision.id);
  if (outgoingLink) {
    switch (outgoingLink.relation_type) {
      case 'confirmed':
      case 'revisited':
        return { label: 'Repeated', style: 'bg-sky-500/15 text-sky-300 border-sky-500/30' };
      case 'amended':
        return { label: 'Updated', style: 'bg-purple-500/20 text-brand-glow border-brand-purple/40' };
      case 'superseded':
      case 'contradicted':
        return { label: 'Superseded Prior', style: 'bg-amber-500/15 text-amber-300 border-amber-500/30' };
      default:
        return { label: 'Related', style: 'bg-violet-500/15 text-violet-300 border-violet-500/30' };
    }
  }
  if (decision.status === 'deprecated') {
    return { label: 'Superseded', style: 'bg-amber-500/15 text-amber-300 border-amber-500/30' };
  }
  if (decision.status === 'amended') {
    return { label: 'Updated', style: 'bg-purple-500/20 text-brand-glow border-brand-purple/40' };
  }
  return { label: 'New', style: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30' };
}

function getRelationLabel(relationType) {
  switch ((relationType || '').toLowerCase()) {
    case 'confirmed':
      return 'Repeated / Confirmed';
    case 'revisited':
      return 'Revisited';
    case 'amended':
      return 'Updated / Amended';
    case 'superseded':
      return 'Superseded';
    case 'contradicted':
      return 'Contradicted';
    default:
      return 'Related';
  }
}

export default function DecisionTraceabilityPage({ workspaceId, onNavigateMeeting, onDecisionUpdated }) {
  const navigate = useNavigate();
  const [data, setData] = useState({ decisions: [], links: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Filters
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all'); // all | active | amended | deprecated | revoked
  const [relationFilter, setRelationFilter] = useState('all'); // all | confirmed | amended | superseded | related

  // Edit Decision Modal State
  const [editingDecision, setEditingDecision] = useState(null);
  const [editForm, setEditForm] = useState({
    title: '',
    description: '',
    category: 'general',
    status: 'active',
    is_confirmed: false,
  });
  const [savingEdit, setSavingEdit] = useState(false);
  const [editError, setEditError] = useState('');

  const fetchTimeline = useCallback(async () => {
    if (!workspaceId) {
      setData({ decisions: [], links: [] });
      setLoading(false);
      return;
    }
    try {
      setLoading(true);
      setError('');
      const res = await assistantService.getDecisionTimeline(workspaceId);
      setData(res || { decisions: [], links: [] });
    } catch (err) {
      console.error('Failed to load decision timeline:', err);
      setError(err?.message || 'Failed to load decision traceability timeline.');
    } finally {
      setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    fetchTimeline();
  }, [fetchTimeline]);

  const handleMeetingNavigate = (meetingId) => {
    if (!meetingId) return;
    if (onNavigateMeeting) {
      onNavigateMeeting(meetingId);
    } else {
      navigate(`/meetings/${meetingId}`);
    }
  };

  const openEditModal = (e, decision) => {
    e.stopPropagation();
    setEditingDecision(decision);
    setEditForm({
      title: decision.title || '',
      description: decision.description || '',
      category: decision.category || 'general',
      status: decision.status || 'active',
      is_confirmed: Boolean(decision.is_confirmed),
    });
    setEditError('');
  };

  const handleSaveDecision = async (e) => {
    e.preventDefault();
    if (!editingDecision) return;
    if (!editForm.title.trim()) {
      setEditError('Decision title cannot be empty.');
      return;
    }

    setSavingEdit(true);
    setEditError('');
    try {
      const updated = await assistantService.updateDecision(editingDecision.id, {
        title: editForm.title.trim(),
        description: editForm.description.trim(),
        category: editForm.category.trim() || 'general',
        status: editForm.status,
        is_confirmed: editForm.is_confirmed,
      });

      setData((prev) => ({
        ...prev,
        decisions: prev.decisions.map((d) =>
          d.id === editingDecision.id ? { ...d, ...updated } : d
        ),
      }));
      setEditingDecision(null);
      setSuccessMsg(`Updated decision "${updated.title || editForm.title.trim()}".`);
      if (onDecisionUpdated) {
        onDecisionUpdated(updated);
      }
      setTimeout(() => setSuccessMsg(''), 4000);
    } catch (err) {
      setEditError(err?.message || 'Failed to update decision.');
    } finally {
      setSavingEdit(false);
    }
  };

  if (!workspaceId) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-3 glass-panel rounded-2xl border border-dashed border-slate-700 p-8 text-center">
        <GitMerge className="w-12 h-12 text-slate-500" />
        <h3 className="text-base font-semibold text-slate-200">No Workspace Selected</h3>
        <p className="text-sm text-slate-400 max-w-sm">Please select a workspace from the top navigation to view decision continuity.</p>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-3">
        <div className="w-8 h-8 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400 font-mono">Tracing cross-meeting decision graph...</p>
      </div>
    );
  }

  const { decisions = [], links = [] } = data;

  const filteredLinks = links.filter((link) => {
    if (relationFilter !== 'all') {
      if (relationFilter === 'superseded') {
        if (!['superseded', 'contradicted'].includes(link.relation_type)) return false;
      } else if (relationFilter === 'confirmed') {
        if (!['confirmed', 'revisited'].includes(link.relation_type)) return false;
      } else if (link.relation_type !== relationFilter) {
        return false;
      }
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const src = decisions.find((d) => d.id === link.source_decision_id);
      const tgt = decisions.find((d) => d.id === link.target_decision_id);
      const haystack = `${link.explanation || ''} ${src?.title || ''} ${tgt?.title || ''}`.toLowerCase();
      if (!haystack.includes(q)) return false;
    }
    return true;
  });

  const filteredDecisions = decisions.filter((dec) => {
    const matchesStatus = statusFilter === 'all' || (dec.status || 'active') === statusFilter;
    const q = searchQuery.trim().toLowerCase();
    const matchesSearch =
      !q ||
      (dec.title || '').toLowerCase().includes(q) ||
      (dec.description || '').toLowerCase().includes(q) ||
      (dec.quote_text || '').toLowerCase().includes(q) ||
      (dec.category || '').toLowerCase().includes(q) ||
      (dec.meeting_title || '').toLowerCase().includes(q);
    return matchesStatus && matchesSearch;
  });

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Page Header Banner */}
      <div className="glass-panel rounded-2xl p-6 lg:p-8 border border-brand-purple/30 relative overflow-hidden">
        <div className="absolute -right-10 -top-10 w-80 h-80 bg-brand-violet/10 rounded-full blur-3xl pointer-events-none" />
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-purple/15 border border-brand-purple/30 text-xs text-brand-glow font-medium mb-2.5">
              <GitMerge size={14} />
              <span>Novel Feature: Cross-Meeting Traceability Engine</span>
            </div>
            <h1 className="text-2xl font-extrabold text-white tracking-tight">
              Decision Evolution & Continuity Graph
            </h1>
            <p className="text-xs text-slate-300 mt-1 max-w-2xl leading-relaxed">
              Maintains unbroken links between related discussions across multiple meetings. Automatically tracks whether decisions are new, repeated, updated, or superseded with timestamped proof.
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span className="px-3.5 py-2 rounded-xl bg-navy-900 border border-brand-purple/30 text-xs font-mono text-brand-glow font-semibold">
              {links.length} Cross-Meeting Links
            </span>
          </div>
        </div>
      </div>

      {/* Feedback Banners */}
      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-between gap-3 text-xs text-rose-300">
          <div className="flex items-center gap-2">
            <AlertTriangle size={15} className="text-rose-400 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={fetchTimeline}
            className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy-900 border border-rose-500/30 text-slate-200 hover:border-rose-400 transition"
          >
            <RefreshCw size={12} />
            <span>Retry</span>
          </button>
        </div>
      )}

      {successMsg && (
        <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center gap-2 text-xs text-emerald-300">
          <CheckCircle2 size={16} className="text-emerald-400 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Search & Filter Toolbar */}
      <div className="glass-panel rounded-xl p-4 space-y-3">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div className="relative flex-1 max-w-md">
            <Search size={14} className="absolute left-3.5 top-3 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search decisions, quotes, categories, or meetings..."
              className="w-full pl-9 pr-4 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] text-slate-400 flex items-center gap-1 mr-1">
              <Filter size={12} />
              <span>Status:</span>
            </span>
            {[
              { id: 'all', label: 'All' },
              { id: 'active', label: 'Active' },
              { id: 'amended', label: 'Updated' },
              { id: 'deprecated', label: 'Superseded' },
              { id: 'revoked', label: 'Revoked' },
            ].map((st) => (
              <button
                key={st.id}
                type="button"
                onClick={() => setStatusFilter(st.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  statusFilter === st.id
                    ? 'bg-brand-violet/30 border border-brand-purple text-white font-bold'
                    : 'bg-navy-900 border border-navy-800 text-slate-400 hover:text-white'
                }`}
              >
                {st.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Cross-Meeting Link Highlights */}
      <div className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-white tracking-wide uppercase">
            Cross-Meeting Decision Evolution Links ({filteredLinks.length})
          </h2>

          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { id: 'all', label: 'All Relations' },
              { id: 'confirmed', label: 'Repeated' },
              { id: 'amended', label: 'Updated' },
              { id: 'superseded', label: 'Superseded' },
              { id: 'related', label: 'Related' },
            ].map((rel) => (
              <button
                key={rel.id}
                type="button"
                onClick={() => setRelationFilter(rel.id)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-mono transition ${
                  relationFilter === rel.id
                    ? 'bg-purple-500/25 border border-brand-purple text-brand-glow font-semibold'
                    : 'bg-navy-900 border border-navy-800 text-slate-400 hover:text-slate-200'
                }`}
              >
                {rel.label}
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-4">
          {filteredLinks.length === 0 ? (
            <div className="glass-panel rounded-xl p-8 text-center text-xs text-slate-400 border border-dashed border-navy-800 space-y-2">
              <GitMerge className="w-8 h-8 text-slate-600 mx-auto" />
              <p>
                {links.length === 0
                  ? 'No cross-meeting links detected yet. When decisions across multiple meetings revisit, repeat, update, or supersede earlier topics, links will automatically appear here.'
                  : 'No evolution links match your current search or relation filter.'}
              </p>
            </div>
          ) : (
            filteredLinks.map((link) => {
              const srcDecision = decisions.find((d) => d.id === link.source_decision_id);
              const tgtDecision = decisions.find((d) => d.id === link.target_decision_id);

              return (
                <div
                  key={link.id}
                  className="glass-panel rounded-2xl p-6 border border-brand-purple/30 hover:border-brand-purple/60 transition shadow-glow-sm space-y-4"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-navy-800 pb-3">
                    <div className="flex items-center gap-2.5">
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase font-mono bg-purple-500/20 text-brand-glow border border-brand-purple/40">
                        {getRelationLabel(link.relation_type)}
                      </span>
                      {link.confidence && (
                        <span className="text-xs font-mono text-emerald-400 font-bold">
                          {(link.confidence * 100).toFixed(0)}% Confidence Match
                        </span>
                      )}
                    </div>

                    <span className="text-xs font-mono text-slate-400">
                      Link ID: {link.id ? link.id.slice(0, 8) : '...'}
                    </span>
                  </div>

                  {/* Decision Transition Diagram */}
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 items-stretch">
                    {/* Target / Original Decision */}
                    <div
                      onClick={() => tgtDecision?.meeting_id && handleMeetingNavigate(tgtDecision.meeting_id)}
                      className={`p-4 rounded-xl bg-navy-900/80 border border-navy-800 space-y-2 ${
                        tgtDecision?.meeting_id ? 'cursor-pointer hover:border-amber-500/40 transition' : ''
                      }`}
                    >
                      <div className="flex items-center justify-between text-[11px] text-slate-400 font-mono">
                        <span className="truncate">{tgtDecision?.meeting_title || 'Earlier Meeting'}</span>
                        <span className="text-amber-400 shrink-0">Prior Decision</span>
                      </div>
                      <h4 className="text-xs font-bold text-slate-200">
                        {tgtDecision?.title || 'Prior Decision'}
                      </h4>
                      <p className="text-[11px] text-slate-400">
                        {tgtDecision?.description || 'Original decision recorded in earlier meeting session.'}
                      </p>
                      {tgtDecision?.quote_text && (
                        <div className="p-2 rounded bg-navy-950 text-[10px] italic font-mono text-slate-400 border-l border-amber-500">
                          "{tgtDecision.quote_text}"
                        </div>
                      )}
                    </div>

                    {/* Source / Current Decision */}
                    <div
                      onClick={() => srcDecision?.meeting_id && handleMeetingNavigate(srcDecision.meeting_id)}
                      className={`p-4 rounded-xl bg-navy-900/80 border border-brand-purple/40 space-y-2 ${
                        srcDecision?.meeting_id ? 'cursor-pointer hover:border-brand-purple/70 transition' : ''
                      }`}
                    >
                      <div className="flex items-center justify-between text-[11px] text-brand-glow font-mono">
                        <span className="truncate">{srcDecision?.meeting_title || 'Subsequent Meeting'}</span>
                        <span className="text-emerald-400 shrink-0">{getRelationLabel(link.relation_type)}</span>
                      </div>
                      <h4 className="text-xs font-bold text-white">
                        {srcDecision?.title || 'Current Decision'}
                      </h4>
                      <p className="text-[11px] text-slate-300">
                        {srcDecision?.description || 'Updated or confirmed decision in subsequent session.'}
                      </p>
                      {srcDecision?.quote_text && (
                        <div className="p-2 rounded bg-navy-950 text-[10px] italic font-mono text-slate-300 border-l border-brand-glow">
                          "{srcDecision.quote_text}"
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Evolution Explanation */}
                  {link.explanation && (
                    <div className="p-3 rounded-xl bg-navy-950/80 border border-navy-800 text-xs text-slate-300 flex items-start gap-2.5">
                      <Sparkles size={16} className="text-brand-glow shrink-0 mt-0.5" />
                      <div>
                        <span className="font-semibold text-brand-glow">Evolution Rationale: </span>
                        <span>{link.explanation}</span>
                      </div>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Complete Historical Decision Archive */}
      <div className="space-y-4">
        <h2 className="text-sm font-bold text-white tracking-wide uppercase">
          Master Decision Repository ({filteredDecisions.length})
        </h2>

        {filteredDecisions.length === 0 ? (
          <div className="glass-panel rounded-xl p-8 text-center text-xs text-slate-400 border border-dashed border-navy-800 space-y-2">
            <Inbox className="w-8 h-8 text-slate-600 mx-auto" />
            <p>
              {decisions.length === 0
                ? 'No decisions tracked in this workspace yet. When meeting audio is analyzed by Gemini, decisions with transcript evidence will be logged here.'
                : 'No decisions match your current search or status filter.'}
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {filteredDecisions.map((dec) => {
              const continuity = getContinuityBadge(dec, links);
              return (
                <div
                  key={dec.id}
                  onClick={() => dec.meeting_id && handleMeetingNavigate(dec.meeting_id)}
                  className={`glass-panel rounded-xl p-5 border border-navy-800 space-y-3 ${
                    dec.meeting_id ? 'cursor-pointer hover:border-brand-purple/40 transition' : ''
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold border ${continuity.style}`}>
                          {continuity.label}
                        </span>
                        {dec.is_confirmed && (
                          <span className="inline-flex items-center gap-1 text-[10px] text-emerald-400 font-medium">
                            <ShieldCheck size={12} />
                            Confirmed
                          </span>
                        )}
                      </div>
                      <h4 className="text-xs font-bold text-white leading-snug">{dec.title}</h4>
                    </div>
                    <StatusBadge status={dec.status} />
                  </div>

                  <p className="text-xs text-slate-400 leading-relaxed">
                    {dec.description}
                  </p>

                  {dec.quote_text && (
                    <div className="p-2.5 rounded-lg bg-navy-950 border-l-2 border-brand-purple text-[11px] italic font-mono text-slate-300">
                      "{dec.quote_text}"
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 pt-2 border-t border-navy-800/80 font-mono">
                    <div className="flex items-center gap-2 truncate">
                      <span>{dec.category || 'general'}</span>
                      {dec.meeting_title && (
                        <>
                          <span>•</span>
                          <span className="text-slate-400 truncate max-w-[140px]">{dec.meeting_title}</span>
                        </>
                      )}
                      {dec.evidence_timestamp !== null && dec.evidence_timestamp !== undefined && (
                        <>
                          <span>•</span>
                          <span>@{formatSeconds(dec.evidence_timestamp)}</span>
                        </>
                      )}
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={(e) => openEditModal(e, dec)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy-900 hover:bg-navy-800 border border-brand-purple/30 text-brand-glow hover:text-white text-[11px] font-sans font-semibold transition"
                      >
                        <Edit3 size={11} />
                        <span>Edit</span>
                      </button>
                      {dec.meeting_id && (
                        <span className="text-slate-400 hover:text-white inline-flex items-center gap-1">
                          <ExternalLink size={12} />
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Edit / Verify Decision Modal */}
      <Modal
        isOpen={Boolean(editingDecision)}
        onClose={() => !savingEdit && setEditingDecision(null)}
        title="Edit & Verify Decision"
        subtitle="Update decision status, details, or confirm human verification."
        maxWidth="max-w-lg"
      >
        <form onSubmit={handleSaveDecision} className="space-y-4">
          {editError && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center gap-2 text-xs text-rose-300">
              <AlertTriangle size={14} className="text-rose-400 shrink-0" />
              <span>{editError}</span>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">
              Decision Title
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
              Description & Rationale
            </label>
            <textarea
              rows={3}
              value={editForm.description}
              onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
              className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                Category
              </label>
              <input
                type="text"
                value={editForm.category}
                onChange={(e) => setEditForm({ ...editForm, category: e.target.value })}
                className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                Status
              </label>
              <select
                value={editForm.status}
                onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}
                className="w-full px-3 py-2 rounded-lg bg-navy-900 border border-navy-800 text-xs text-slate-100 focus:outline-none focus:border-brand-purple"
              >
                <option value="active">Active</option>
                <option value="amended">Updated / Amended</option>
                <option value="deprecated">Superseded / Deprecated</option>
                <option value="revoked">Revoked</option>
              </select>
            </div>
          </div>

          <label className="flex items-center gap-2.5 p-3 rounded-xl bg-navy-900/70 border border-navy-800 cursor-pointer">
            <input
              type="checkbox"
              checked={editForm.is_confirmed}
              onChange={(e) => setEditForm({ ...editForm, is_confirmed: e.target.checked })}
              className="rounded border-navy-700 bg-navy-950 text-brand-purple focus:ring-brand-purple"
            />
            <span className="text-xs text-slate-200 font-medium">
              Mark decision as human-verified & confirmed
            </span>
          </label>

          <div className="flex items-center justify-end gap-3 pt-4 border-t border-navy-800">
            <button
              type="button"
              disabled={savingEdit}
              onClick={() => setEditingDecision(null)}
              className="px-4 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-xs font-semibold text-slate-300 transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingEdit}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-xs font-semibold text-white shadow-glow-sm disabled:opacity-50 transition"
            >
              <ShieldCheck size={15} />
              <span>{savingEdit ? 'Saving...' : 'Save Decision'}</span>
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
