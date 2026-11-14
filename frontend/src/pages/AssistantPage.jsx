import React, { useState } from 'react';
import {
  Bot,
  Send,
  Sparkles,
  Quote,
  Clock,
  Calendar,
  ExternalLink,
  MessageSquare,
  HelpCircle,
  ShieldCheck
} from 'lucide-react';
import { assistantService } from '../services/assistantService';

const SUGGESTED_QUESTIONS = [
  'What decisions were made regarding authentication across our meetings?',
  'What tasks are currently assigned to Elena and Rahul?',
  'What pending discussion topics remain unresolved?',
  'Was the payment gateway or billing discussed in any meeting?'
];

export default function AssistantPage({ workspaceId, onNavigateMeeting }) {
  const [messages, setMessages] = useState([
    {
      id: 'init-msg',
      role: 'assistant',
      text: 'Welcome to the Intelligent Meeting Memory Assistant. I synthesize answers across all meeting recordings in your workspace and ground every response in verified transcript timestamps and speaker quotes.',
      citations: [],
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSend = async (queryOverride) => {
    const text = queryOverride || input;
    if (!text.trim() || loading) return;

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
        workspaceId || '00000000-0000-0000-0000-000000000010',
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

        <span className="px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-xs font-mono text-emerald-400 font-medium">
          Zero-Hallucination Mode Active
        </span>
      </div>

      {/* Suggested Questions */}
      <div className="shrink-0 flex gap-2 overflow-x-auto pb-2 no-scrollbar">
        {SUGGESTED_QUESTIONS.map((q, idx) => (
          <button
            key={idx}
            onClick={() => handleSend(q)}
            className="shrink-0 px-3 py-1.5 rounded-full bg-navy-900 border border-brand-purple/20 hover:border-brand-purple/50 text-xs text-slate-300 hover:text-white transition"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Chat Messages Feed */}
      <div className="flex-1 glass-panel rounded-2xl p-5 overflow-y-auto space-y-4 border border-brand-purple/20">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
          >
            <div
              className={`max-w-[85%] rounded-2xl p-4 text-xs leading-relaxed space-y-2.5 ${
                msg.role === 'user'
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
                    {msg.citations.map((cite, cIdx) => (
                      <div
                        key={cIdx}
                        onClick={() => onNavigateMeeting && onNavigateMeeting(cite.meeting_id)}
                        className="p-2.5 rounded-xl bg-navy-950/80 border border-navy-800 hover:border-brand-purple/50 transition cursor-pointer space-y-1 group"
                      >
                        <div className="flex items-center justify-between text-[11px] text-brand-glow">
                          <span className="font-semibold group-hover:text-white transition">
                            {cite.meeting_title}
                          </span>
                          <span className="font-mono flex items-center gap-1 text-slate-400">
                            <Clock size={11} />
                            {Math.floor(cite.timestamp / 60)}:{(cite.timestamp % 60).toString().padStart(2, '0')}s
                          </span>
                        </div>

                        <p className="italic text-slate-400 font-mono text-[11px]">
                          "{cite.quote}"
                        </p>

                        <div className="flex items-center justify-between text-[10px] text-slate-500 pt-1">
                          <span>Speaker: {cite.speaker || 'Team Member'}</span>
                          <span>Date: {cite.meeting_date}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-2 p-3 text-xs text-brand-glow font-mono">
            <Sparkles size={16} className="animate-spin text-brand-electric" />
            <span>Scanning ChromaDB vector chunks and retrieving grounded citations...</span>
          </div>
        )}
      </div>

      {/* Input Bar */}
      <div className="shrink-0 glass-panel rounded-2xl p-2.5 border border-brand-purple/30">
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
            placeholder="Ask anything across all previous meetings..."
            className="flex-1 px-4 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
          />
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-xs font-semibold text-white shadow-glow-sm disabled:opacity-40 transition active:scale-95"
          >
            <Send size={14} />
            <span>Ask Memory</span>
          </button>
        </form>
      </div>
    </div>
  );
}
