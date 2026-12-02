import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bot,
  Send,
  Sparkles,
  Quote,
  Clock,
  HelpCircle,
  Trash2,
  AlertTriangle
} from 'lucide-react';
import { assistantService } from '../services/assistantService';
import { buildCitationMeetingUrl, formatCitationTimestamp } from '../components/audio/audioPlayerUtils';

const WELCOME_MESSAGE = {
  id: 'init-msg',
  role: 'assistant',
  text: 'Welcome to the Intelligent Meeting Memory Assistant. I synthesize answers across all meeting recordings in your workspace and ground every response in verified transcript timestamps and speaker quotes.',
  citations: [],
};

const SUGGESTED_QUESTIONS = [
  'What decisions were made regarding authentication across our meetings?',
  'What tasks are currently assigned to team members?',
  'What pending discussion topics remain unresolved?',
  'Was the architecture or database schema discussed in any meeting?'
];

export default function AssistantPage({ workspaceId, onNavigateMeeting }) {
  const navigate = useNavigate();
  const [messages, setMessages] = useState([WELCOME_MESSAGE]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [historyError, setHistoryError] = useState('');

  const loadHistory = useCallback(async () => {
    if (!workspaceId) {
      setMessages([WELCOME_MESSAGE]);
      setHistoryError('');
      return;
    }
    try {
      setLoadingHistory(true);
      setHistoryError('');
      const rows = await assistantService.getAssistantHistory(workspaceId);
      if (!rows || rows.length === 0) {
        setMessages([WELCOME_MESSAGE]);
      } else {
        const hydrated = [WELCOME_MESSAGE];
        rows.forEach((row) => {
          hydrated.push({
            id: `hist-u-${row.id}`,
            role: 'user',
            text: row.query,
          });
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
      console.warn('Failed to load assistant history:', err);
      const rawMsg = err?.response?.data?.detail || err?.message || 'Unable to load previous conversation history.';
      setHistoryError(
        rawMsg === 'Not Found'
          ? 'Assistant history endpoint returned 404 Not Found. Restart the backend server so the new /api/v1/assistant/history route is loaded.'
          : rawMsg
      );
      setMessages([WELCOME_MESSAGE]);
    } finally {
      setLoadingHistory(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleClearHistory = async () => {
    if (!workspaceId || clearing) return;
    setClearing(true);
    setHistoryError('');
    try {
      await assistantService.clearAssistantHistory(workspaceId);
      setMessages([WELCOME_MESSAGE]);
    } catch (err) {
      setHistoryError(err?.response?.data?.detail || err?.message || 'Failed to clear assistant history.');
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
  };

  const handleSend = async (queryOverride) => {
    const text = queryOverride || input;
    if (!text.trim() || loading) return;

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

    const userMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      text,
    };
    setMessages((prev) => [...prev, userMessage]);
    setInput('');
    setLoading(true);

    try {
      const result = await assistantService.queryAssistant(
        workspaceId,
        text
      );

      const aiResponse = {
        id: `ai-${Date.now()}`,
        role: 'assistant',
        text: result.answer,
        citations: result.citations || [],
        hasEvidence: result.has_evidence,
      };
      setMessages((prev) => [...prev, aiResponse]);
      if (result?.persisted === false) {
        setHistoryError('Answer generated, but this conversation could not be saved to workspace history.');
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          text: `Query failed: ${err.message}`,
          citations: [],
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6 animate-fadeIn h-[calc(100vh-8rem)] flex flex-col">
      {/* Page Header */}
      <div className="flex items-center justify-between pb-3 border-b border-navy-800 shrink-0">
        <div>
          <h1 className="text-xl font-bold text-white tracking-tight flex items-center gap-2">
            <Bot size={22} className="text-brand-glow" />
            <span>AI Meeting Memory & Cross-Meeting Q&A</span>
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Ask questions about previous decisions, task deadlines, and historical discussions.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {messages.length > 1 && workspaceId && (
            <button
              type="button"
              disabled={clearing || loading}
              onClick={handleClearHistory}
              className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-xs text-rose-300 font-medium disabled:opacity-40 transition"
            >
              <Trash2 size={12} />
              <span>{clearing ? 'Clearing...' : 'Clear History'}</span>
            </button>
          )}
          <span className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-brand-purple/15 border border-brand-purple/30 text-xs text-brand-glow font-mono">
            <Sparkles size={12} />
            <span>ChromaDB RAG Grounded</span>
          </span>
        </div>
      </div>

      {historyError && (
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-between gap-2 text-xs text-rose-300 shrink-0">
          <div className="flex items-center gap-2">
            <AlertTriangle size={14} className="text-rose-400 shrink-0" />
            <span>{historyError}</span>
          </div>
          <button
            type="button"
            onClick={() => setHistoryError('')}
            className="text-rose-200 hover:text-white font-medium"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Suggested Questions Pills */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1 shrink-0">
        <span className="text-[11px] font-semibold text-slate-400 shrink-0 flex items-center gap-1">
          <HelpCircle size={13} />
          <span>Suggestions:</span>
        </span>
        {SUGGESTED_QUESTIONS.map((q, idx) => (
          <button
            key={idx}
            onClick={() => handleSend(q)}
            className="px-3 py-1.5 rounded-lg bg-navy-900 border border-brand-purple/20 hover:border-brand-purple/50 text-slate-300 hover:text-white text-[11px] transition shrink-0 whitespace-nowrap"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Chat Messages Feed */}
      <div className="flex-1 glass-panel rounded-2xl p-5 overflow-y-auto space-y-4 border border-brand-purple/20">
        {loadingHistory ? (
          <div className="h-32 flex items-center justify-center gap-2 text-xs text-slate-400 font-mono">
            <div className="w-4 h-4 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
            <span>Loading your workspace conversation history...</span>
          </div>
        ) : messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
          >
            <div
              className={`max-w-[85%] rounded-2xl p-4 text-xs leading-relaxed space-y-2.5 ${msg.role === 'user'
                  ? 'bg-gradient-to-r from-brand-violet to-brand-purple text-white shadow-glow-sm'
                  : 'bg-navy-900/90 border border-navy-800 text-slate-200'
                }`}
            >
              <p>{msg.text}</p>

              {/* Citations Box */}
              {msg.citations && msg.citations.length > 0 && (
                <div className="pt-3 border-t border-brand-purple/20 space-y-2">
                  <div className="flex items-center gap-1.5 text-[10px] uppercase font-bold tracking-wider text-brand-glow font-mono">
                    <Quote size={12} />
                    <span>Verified Citations ({msg.citations.length})</span>
                  </div>

                  <div className="grid grid-cols-1 gap-2">
                    {msg.citations.map((cite, cIdx) => {
                      const canOpen = Boolean(cite?.meeting_id && String(cite.meeting_id).trim());
                      return (
                      <div
                        key={cIdx}
                        onClick={() => canOpen && handleMeetingClick(cite)}
                        className={`p-2.5 rounded-xl bg-navy-950/80 border border-navy-800 space-y-1 group transition ${
                          canOpen ? 'hover:border-brand-purple/50 cursor-pointer' : 'opacity-75 cursor-default'
                        }`}
                      >
                        <div className="flex items-center justify-between text-[11px] text-brand-glow">
                          <span className="font-semibold group-hover:text-white transition">
                            {cite.meeting_title || 'Meeting Recording'}
                          </span>
                          <span className="font-mono flex items-center gap-1 text-slate-400">
                            <Clock size={11} />
                            {formatCitationTimestamp(cite.timestamp)}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-300 italic font-mono line-clamp-2">
                          "{cite.quote}"
                        </p>
                      </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-2 p-3 rounded-xl bg-navy-900 border border-brand-purple/20 text-xs text-brand-glow w-fit animate-pulse">
            <Sparkles size={14} className="animate-spin" />
            <span>Searching meeting transcripts in ChromaDB and generating grounded answer...</span>
          </div>
        )}
      </div>

      {/* Query Input Box */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSend();
        }}
        className="flex items-center gap-2 shrink-0"
      >
        <div className="relative flex-1">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question about your team meetings (e.g. 'What was decided about the auth system?')..."
            className="w-full pl-4 pr-10 py-3 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple shadow-glow-sm"
          />
        </div>

        <button
          type="submit"
          disabled={!input.trim() || loading}
          className="px-5 py-3 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-white text-xs font-semibold shadow-glow-sm hover:shadow-glow-md disabled:opacity-40 transition active:scale-95 shrink-0 flex items-center gap-1.5"
        >
          <span>Ask</span>
          <Send size={14} />
        </button>
      </form>
    </div>
  );
}
