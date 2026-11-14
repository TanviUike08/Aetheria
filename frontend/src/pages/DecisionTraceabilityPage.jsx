import React, { useState, useEffect } from 'react';
import {
  GitMerge,
  ArrowRight,
  Clock,
  Calendar,
  Quote,
  Sparkles,
  ShieldCheck,
  Filter,
  CheckCircle2,
  AlertCircle
} from 'lucide-react';
import StatusBadge from '../components/common/StatusBadge';
import { assistantService } from '../services/assistantService';

export default function DecisionTraceabilityPage({ workspaceId, onNavigateMeeting }) {
  const [data, setData] = useState({ decisions: [], links: [] });
  const [loading, setLoading] = useState(true);
  const [filterType, setFilterType] = useState('all');

  useEffect(() => {
    async function fetchTimeline() {
      try {
        setLoading(true);
        const res = await assistantService.getDecisionTimeline(
          workspaceId || '00000000-0000-0000-0000-000000000010'
        );
        setData(res);
      } catch (err) {
        console.error('Failed to load decision timeline:', err);
      } finally {
        setLoading(false);
      }
    }
    fetchTimeline();
  }, [workspaceId]);

  if (loading) {
    return (
      <div className="h-96 flex flex-col items-center justify-center gap-3">
        <div className="w-8 h-8 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400 font-mono">Tracing cross-meeting decision graph...</p>
      </div>
    );
  }

  const { decisions = [], links = [] } = data;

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
              Maintains unbroken links between related discussions across multiple meetings. Tracks when earlier decisions are amended, confirmed, or superseded with timestamped proof.
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span className="px-3.5 py-2 rounded-xl bg-navy-900 border border-brand-purple/30 text-xs font-mono text-brand-glow font-semibold">
              {links.length} Connected Decisions
            </span>
          </div>
        </div>
      </div>

      {/* Cross-Meeting Link Highlights */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-white tracking-wide uppercase">
            Cross-Meeting Decision Evolution Links
          </h2>
          <span className="text-xs text-slate-400 font-mono">Semantic RAG Linkage</span>
        </div>

        <div className="space-y-4">
          {links.length === 0 ? (
            <div className="glass-panel rounded-xl p-8 text-center text-xs text-slate-500">
              No cross-meeting links detected yet. Upload additional meeting recordings to trace decisions over time.
            </div>
          ) : (
            links.map((link) => {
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
                        Relation: {link.relation_type}
                      </span>
                      <span className="text-xs font-mono text-emerald-400 font-bold">
                        {(link.confidence * 100).toFixed(0)}% Confidence Match
                      </span>
                    </div>

                    <span className="text-xs font-mono text-slate-400">
                      Link ID: {link.id}
                    </span>
                  </div>

                  {/* Decision Transition Diagram */}
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 items-center">
                    {/* Source / Previous Decision */}
                    <div className="p-4 rounded-xl bg-navy-900/80 border border-navy-800 space-y-2">
                      <div className="flex items-center justify-between text-[11px] text-slate-400 font-mono">
                        <span>Meeting 1 (Sprint 4 Sync)</span>
                        <span className="text-amber-400">Previous Decision</span>
                      </div>
                      <h4 className="text-xs font-bold text-slate-200">
                        {tgtDecision?.title || 'Ory Kratos for Auth'}
                      </h4>
                      <p className="text-[11px] text-slate-400">
                        {tgtDecision?.description || 'Initial decision on Monday to evaluate Ory Kratos.'}
                      </p>
                      {tgtDecision?.quote_text && (
                        <div className="p-2 rounded bg-navy-950 text-[10px] italic font-mono text-slate-400 border-l border-amber-500">
                          "{tgtDecision.quote_text}"
                        </div>
                      )}
                    </div>

                    {/* Target / Evolved Decision */}
                    <div className="p-4 rounded-xl bg-navy-900/80 border border-brand-purple/40 space-y-2">
                      <div className="flex items-center justify-between text-[11px] text-brand-glow font-mono">
                        <span>Meeting 2 (Sprint 5 Review)</span>
                        <span className="text-emerald-400">Amended Decision</span>
                      </div>
                      <h4 className="text-xs font-bold text-white">
                        {srcDecision?.title || 'Adopt Supabase Auth & RLS'}
                      </h4>
                      <p className="text-[11px] text-slate-300">
                        {srcDecision?.description || 'Supabase Auth adopted for out-of-the-box Row Level Security.'}
                      </p>
                      {srcDecision?.quote_text && (
                        <div className="p-2 rounded bg-navy-950 text-[10px] italic font-mono text-slate-300 border-l border-brand-glow">
                          "{srcDecision.quote_text}"
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Evolution Explanation */}
                  <div className="p-3 rounded-xl bg-navy-950/80 border border-navy-800 text-xs text-slate-300 flex items-start gap-2.5">
                    <Sparkles size={16} className="text-brand-glow shrink-0 mt-0.5" />
                    <div>
                      <span className="font-semibold text-brand-glow">Evolution Rationale: </span>
                      <span>{link.explanation}</span>
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Complete Historical Decision Archive */}
      <div className="space-y-4">
        <h2 className="text-sm font-bold text-white tracking-wide uppercase">
          Master Decision Repository
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {decisions.map((dec) => (
            <div
              key={dec.id}
              className="glass-panel rounded-xl p-5 border border-navy-800 space-y-2.5"
            >
              <div className="flex items-start justify-between gap-2">
                <h4 className="text-xs font-bold text-white">{dec.title}</h4>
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

              <div className="flex items-center justify-between text-[11px] text-slate-500 pt-2 border-t border-navy-800/80 font-mono">
                <span>Category: {dec.category}</span>
                {dec.evidence_timestamp && (
                  <span>Timestamp: @ {Math.floor(dec.evidence_timestamp / 60)}:{(dec.evidence_timestamp % 60).toString().padStart(2, '0')}s</span>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
