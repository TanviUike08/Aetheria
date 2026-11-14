import React, { useState } from 'react';
import {
  Sparkles,
  Send,
  Bot,
  User,
  Quote,
  Clock,
  ExternalLink,
  HelpCircle,
  X
} from 'lucide-react';
import { assistantService } from '../../services/assistantService';

const SUGGESTED_QUERIES = [
  'What decisions were made regarding authentication?',
  'Which tasks are still pending from our meetings?',
  'What did Elena commit to in the Sprint 5 review?',
];

export default function AssistantDrawer({ workspaceId, isOpen, onClose, onNavigateMeeting }) {
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      text: 'Hello! I am your Intelligent Meeting Memory Assistant. I retrieve answers grounded across all your team meetings, citing exact transcript timestamps and dates.',
      citations: [],
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSend = async (queryText) => {
    const textToSend = queryText || input;
    if (!textToSend.trim() || loading) return;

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
        workspaceId || '00000000-0000-0000-0000-000000000010',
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
    <div className="fixed inset-y-0 right-0 w-full sm:w-[450px] z-50 bg-navy-950/95 backdrop-blur-xl border-l border-brand-purple/30 shadow-glow-lg flex flex-col animate-slideLeft">
      {/* Header */}
      <div className="h-16 px-6 border-b border-navy-800 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-brand-violet to-brand-electric flex items-center justify-center text-white shadow-glow-sm">
            <Bot size={18} />
          </div>
          <div>
            <h3 className="text-sm font-bold text-white tracking-wide">
              AI Meeting Memory
            </h3>
            <span className="text-[10px] text-brand-glow font-mono uppercase tracking-wider block">
              Grounded RAG Engine
            </span>
          </div>
        </div>

        <button
          onClick={onClose}
          className="p-1.5 rounded-lg bg-navy-900 text-slate-400 hover:text-white hover:bg-navy-800 transition"
        >
          <X size={18} />
        </button>
      </div>

      {/* Suggested Queries */}
      <div className="p-3 bg-navy-900/40 border-b border-navy-850 overflow-x-auto flex gap-2 no-scrollbar">
        {SUGGESTED_QUERIES.map((q, idx) => (
          <button
            key={idx}
            onClick={() => handleSend(q)}
            className="shrink-0 px-2.5 py-1 rounded-full bg-navy-850 hover:bg-brand-violet/20 border border-brand-purple/20 hover:border-brand-purple/40 text-[11px] text-slate-300 transition"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Messages Feed */}
      <div className="flex-1 p-4 overflow-y-auto space-y-4">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
          >
            <div
              className={`max-w-[85%] rounded-2xl p-3.5 text-xs leading-relaxed ${
                msg.role === 'user'
                  ? 'bg-gradient-to-r from-brand-violet to-brand-purple text-white shadow-glow-sm'
                  : 'bg-navy-900/90 border border-navy-800 text-slate-200'
              }`}
            >
              <p>{msg.text}</p>

              {/* Citations Block */}
              {msg.citations && msg.citations.length > 0 && (
                <div className="mt-3 pt-2.5 border-t border-brand-purple/20 space-y-2">
                  <div className="flex items-center gap-1 text-[10px] uppercase font-bold tracking-wider text-brand-glow font-mono">
                    <Quote size={11} />
                    <span>Supporting Evidence ({msg.citations.length})</span>
                  </div>

                  {msg.citations.map((cite, cIdx) => (
                    <div
                      key={cIdx}
                      className="p-2 rounded-lg bg-navy-950/80 border border-navy-800 text-[11px] text-slate-300 space-y-1 hover:border-brand-purple/40 transition cursor-pointer"
                      onClick={() => onNavigateMeeting && onNavigateMeeting(cite.meeting_id)}
                    >
                      <div className="flex items-center justify-between text-[10px] text-brand-glow font-medium">
                        <span className="font-semibold truncate max-w-[200px]">{cite.meeting_title}</span>
                        <span className="font-mono flex items-center gap-0.5">
                          <Clock size={10} />
                          {Math.floor(cite.timestamp / 60)}:{(cite.timestamp % 60).toString().padStart(2, '0')}s
                        </span>
                      </div>
                      <p className="italic text-slate-400 font-mono text-[10px] line-clamp-2">
                        "{cite.quote}"
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-2 p-3 text-xs text-brand-glow font-mono">
            <Sparkles size={14} className="animate-spin" />
            <span>Searching meeting memory & synthesizing citations...</span>
          </div>
        )}
      </div>

      {/* Input Box */}
      <div className="p-4 border-t border-navy-800 bg-navy-950">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about past decisions or commitments..."
            className="flex-1 px-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
          />
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="p-2.5 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-white shadow-glow-sm disabled:opacity-40 transition active:scale-95"
          >
            <Send size={15} />
          </button>
        </form>
      </div>
    </div>
  );
}
