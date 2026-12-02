import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Sparkles,
  Send,
  Bot,
  X,
  Trash2,
  AlertTriangle
} from 'lucide-react';
import { assistantService } from '../../services/assistantService';
import { buildCitationMeetingUrl, formatCitationTimestamp } from '../audio/audioPlayerUtils';

const WELCOME_DRAWER_MESSAGE = {
  id: 'welcome',
  role: 'assistant',
  text: 'Hello! I am your Intelligent Meeting Memory Assistant. I retrieve answers grounded across all your team meetings, citing exact transcript timestamps and dates.',
  citations: [],
};

const SUGGESTED_QUERIES = [
  'What decisions were made regarding authentication?',
  'Which tasks are still pending from our meetings?',
  'What did the team agree to in the architecture review?',
];

export default function AssistantDrawer({ workspaceId, isOpen, onClose, onNavigateMeeting }) {
  const navigate = useNavigate();
  const [messages, setMessages] = useState([WELCOME_DRAWER_MESSAGE]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [historyError, setHistoryError] = useState('');

  const loadDrawerHistory = useCallback(async () => {
    if (!isOpen || !workspaceId) {
      if (!workspaceId) setMessages([WELCOME_DRAWER_MESSAGE]);
      return;
    }
    try {
      setLoadingHistory(true);
      setHistoryError('');
      const rows = await assistantService.getAssistantHistory(workspaceId);
      if (!rows || rows.length === 0) {
        setMessages([WELCOME_DRAWER_MESSAGE]);
      } else {
        const hydrated = [WELCOME_DRAWER_MESSAGE];
        rows.forEach((row) => {
          hydrated.push({ id: `hist-u-${row.id}`, role: 'user', text: row.query });
          hydrated.push({
            id: `hist-a-${row.id}`,
            role: 'assistant',
            text: row.response,
            citations: row.citations || [],
            hasEvidence: (row.citations || []).length > 0,
          });
        });
        setMessages(hydrated);
      }
    } catch (err) {
      console.warn('Failed to load drawer assistant history:', err);
      const rawMsg = err?.response?.data?.detail || err?.message || 'Unable to load history.';
      setHistoryError(
        rawMsg === 'Not Found'
          ? 'Assistant history endpoint returned 404 Not Found. Restart the backend server to load /api/v1/assistant/history.'
          : rawMsg
      );
      setMessages([WELCOME_DRAWER_MESSAGE]);
    } finally {
      setLoadingHistory(false);
    }
  }, [isOpen, workspaceId]);

  useEffect(() => {
    loadDrawerHistory();
  }, [loadDrawerHistory]);

  const handleClearHistory = async () => {
    if (!workspaceId || clearing) return;
    setClearing(true);
    setHistoryError('');
    try {
      await assistantService.clearAssistantHistory(workspaceId);
      setMessages([WELCOME_DRAWER_MESSAGE]);
    } catch (err) {
      setHistoryError(err?.response?.data?.detail || err?.message || 'Failed to clear history.');
    } finally {
      setClearing(false);
    }
  };

  const handleMeetingClick = (citation) => {
    const meetingId = citation?.meeting_id;
    if (!meetingId || !String(meetingId).trim()) return;
    if (onNavigateMeeting) {
      onNavigateMeeting(meetingId, citation);
    } else {
      const targetUrl = buildCitationMeetingUrl(meetingId, citation);
      if (targetUrl) {
        navigate(targetUrl, {
          state: {
            quote: citation.quote || '',
            segmentId: citation.segment_id || null,
            deepLinkAt: Date.now(),
          },
        });
      }
    }
    if (onClose) onClose();
  };

  const handleSend = async (queryText) => {
    const textToSend = queryText || input;
    if (!textToSend.trim() || loading) return;

    if (!workspaceId) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          text: 'Please select an active workspace before querying the assistant.',
          citations: [],
        },
      ]);
      return;
    }

    const userMsg = {
      id: `user-${Date.now()}`,
      role: 'user',
      text: textToSend,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      const res = await assistantService.queryAssistant(
        workspaceId,
        textToSend
      );

      const aiMsg = {
        id: `ai-${Date.now()}`,
        role: 'assistant',
        text: res.answer,
        citations: res.citations || [],
        hasEvidence: res.has_evidence,
      };
      setMessages((prev) => [...prev, aiMsg]);
      if (res?.persisted === false) {
        setHistoryError('Answer generated, but this conversation could not be saved to workspace history.');
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          text: `Error processing query: ${err.message}`,
          citations: [],
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-hidden flex justify-end">
      {/* Dimmed Backdrop */}
      <div
        onClick={onClose}
        className="absolute inset-0 bg-navy-950/70 backdrop-blur-sm transition-opacity"
      />

      {/* Slide-out Drawer Panel */}
      <div className="relative w-full max-w-md h-full bg-navy-900 border-l border-brand-purple/30 shadow-2xl flex flex-col z-10 animate-slideLeft">
        {/* Drawer Header */}
        <div className="p-4 border-b border-navy-800 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-brand-violet to-brand-electric flex items-center justify-center text-white shadow-glow-sm">
              <Bot size={18} />
            </div>
            <div>
              <h3 className="text-sm font-bold text-white leading-tight">
                Meeting Memory RAG
              </h3>
              <span className="text-[10px] text-brand-glow font-mono uppercase tracking-wider">
                ChromaDB Grounded
              </span>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            {messages.length > 1 && workspaceId && (
              <button
                type="button"
                disabled={clearing || loading}
                onClick={handleClearHistory}
                className="p-1.5 rounded-lg hover:bg-rose-500/15 text-slate-400 hover:text-rose-300 disabled:opacity-40 transition"
                title="Clear conversation history"
              >
                <Trash2 size={15} />
              </button>
            )}
            <button
              onClick={onClose}
              className="p-1.5 rounded-lg hover:bg-navy-800 text-slate-400 hover:text-white transition"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        {historyError && (
          <div className="mx-3 mt-2 p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 flex items-center gap-2 text-[11px] text-rose-300">
            <AlertTriangle size={13} className="text-rose-400 shrink-0" />
            <span className="truncate">{historyError}</span>
          </div>
        )}

        {/* Suggested Queries */}
        <div className="p-3 border-b border-navy-800/80 bg-navy-950/40">
          <div className="flex items-center gap-1.5 text-[10px] uppercase font-semibold text-slate-400 mb-2 font-mono">
            <Sparkles size={11} className="text-brand-glow" />
            <span>Suggested Queries</span>
          </div>
          <div className="space-y-1.5">
            {SUGGESTED_QUERIES.map((q, idx) => (
              <button
                key={idx}
                onClick={() => handleSend(q)}
                className="w-full text-left p-2 rounded-lg bg-navy-900/60 hover:bg-navy-800 border border-brand-purple/20 text-[11px] text-slate-300 hover:text-white transition line-clamp-1"
              >
                {q}
              </button>
            ))}
          </div>
        </div>

        {/* Message Stream */}
        <div className="flex-1 p-4 overflow-y-auto space-y-4">
          {loadingHistory ? (
            <div className="h-24 flex items-center justify-center gap-2 text-xs text-slate-400 font-mono">
              <div className="w-4 h-4 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
              <span>Loading history...</span>
            </div>
          ) : messages.map((m) => (
            <div
              key={m.id}
              className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}
            >
              <div
                className={`max-w-[90%] rounded-2xl p-3.5 text-xs leading-relaxed space-y-2 ${m.role === 'user'
                    ? 'bg-gradient-to-r from-brand-violet to-brand-purple text-white shadow-glow-sm'
                    : 'bg-navy-950/80 border border-brand-purple/20 text-slate-200'
                  }`}
              >
                <p>{m.text}</p>

                {/* Evidence citations */}
                {m.citations && m.citations.length > 0 && (
                  <div className="pt-2 border-t border-brand-purple/20 space-y-1.5">
                    <span className="text-[10px] uppercase font-bold text-brand-glow font-mono block">
                      Sources ({m.citations.length})
                    </span>
                    {m.citations.map((c, i) => {
                      const canOpen = Boolean(c?.meeting_id && String(c.meeting_id).trim());
                      return (
                      <div
                        key={i}
                        onClick={() => canOpen && handleMeetingClick(c)}
                        className={`p-2 rounded-lg bg-navy-900/90 border border-navy-800 transition text-[11px] group ${
                          canOpen ? 'hover:border-brand-purple/40 cursor-pointer' : 'opacity-75 cursor-default'
                        }`}
                      >
                        <div className="flex items-center justify-between text-brand-glow">
                          <span className="font-semibold group-hover:text-white transition">
                            {c.meeting_title || 'Meeting Recording'}
                          </span>
                          <span className="font-mono text-[10px] text-slate-400">
                            @{formatCitationTimestamp(c.timestamp)}
                          </span>
                        </div>
                        <p className="text-[10px] text-slate-300 italic font-mono mt-0.5 line-clamp-2">
                          "{c.quote}"
                        </p>
                      </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex items-center gap-2 p-3 rounded-xl bg-navy-950 border border-brand-purple/30 text-xs text-brand-glow w-fit animate-pulse">
              <Sparkles size={14} className="animate-spin" />
              <span>Synthesizing meeting memory...</span>
            </div>
          )}
        </div>

        {/* Input Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="p-4 border-t border-navy-800 bg-navy-950/80 flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask anything about meetings..."
            className="flex-1 px-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
          />
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="p-2.5 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric text-white disabled:opacity-40 transition shadow-glow-sm"
          >
            <Send size={15} />
          </button>
        </form>
      </div>
    </div>
  );
}
