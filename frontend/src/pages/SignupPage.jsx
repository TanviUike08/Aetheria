import React, { useState } from 'react';
import { Sparkles, Lock, Mail, User, Layers, ArrowRight, AlertTriangle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function SignupPage({ onNavigateLogin, onSignupSuccess }) {
  const { signup } = useAuth();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [workspaceName, setWorkspaceName] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [infoMessage, setInfoMessage] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!email || !password || !fullName) return;
    setLoading(true);
    setError('');
    setInfoMessage('');

    const res = await signup(email, password, fullName, workspaceName);
    setLoading(false);
    if (res.success) {
      if (res.requiresEmailConfirmation) {
        setInfoMessage(res.message || 'Registration successful! Please check your email to verify your account.');
      } else if (onSignupSuccess) {
        onSignupSuccess();
      }
    } else {
      setError(res.error || 'Failed to create account.');
    }
  };

  return (
    <div className="min-h-screen bg-background flex flex-col justify-center py-12 sm:px-6 lg:px-8 relative overflow-hidden animate-fadeIn">
      {/* Background glow effects */}
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 w-[500px] h-[500px] bg-brand-violet/15 rounded-full blur-3xl pointer-events-none" />

      <div className="sm:mx-auto sm:w-full sm:max-w-md relative z-10 text-center space-y-2">
        <div className="inline-flex w-12 h-12 rounded-2xl bg-gradient-to-tr from-brand-violet to-brand-electric items-center justify-center text-white shadow-glow-md mx-auto">
          <Sparkles size={24} />
        </div>
        <h2 className="text-2xl font-extrabold text-white tracking-tight">
          Create Team Workspace
        </h2>
        <p className="text-xs text-slate-400">
          Get started with AI-driven meeting intelligence and decision memory
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md relative z-10">
        <div className="glass-panel py-8 px-6 sm:px-10 rounded-2xl border border-brand-purple/30 shadow-glow-sm space-y-6">
          {error && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center gap-2 text-xs text-rose-300">
              <AlertTriangle size={15} className="text-rose-400 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {infoMessage && (
            <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-start gap-2.5 text-xs text-emerald-300">
              <Sparkles size={16} className="text-emerald-400 shrink-0 mt-0.5" />
              <div className="space-y-2">
                <p>{infoMessage}</p>
                <button
                  type="button"
                  onClick={onNavigateLogin}
                  className="inline-flex items-center gap-1.5 text-brand-electric hover:text-white font-semibold underline underline-offset-2"
                >
                  Proceed to Login <ArrowRight size={13} />
                </button>
              </div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                Your Full Name
              </label>
              <div className="relative">
                <User size={15} className="absolute left-3.5 top-3 text-slate-400" />
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g. Elena Rostova"
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                Email Address
              </label>
              <div className="relative">
                <Mail size={15} className="absolute left-3.5 top-3 text-slate-400" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="elena@company.com"
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                Password
              </label>
              <div className="relative">
                <Lock size={15} className="absolute left-3.5 top-3 text-slate-400" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 6 characters"
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                Workspace / Team Name
              </label>
              <div className="relative">
                <Layers size={15} className="absolute left-3.5 top-3 text-slate-400" />
                <input
                  type="text"
                  value={workspaceName}
                  onChange={(e) => setWorkspaceName(e.target.value)}
                  placeholder="e.g. Core Engineering Squad"
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-white text-xs font-semibold shadow-glow-sm hover:shadow-glow-md disabled:opacity-50 transition active:scale-95"
            >
              {loading ? (
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              ) : (
                <>
                  <span>Create Account & Workspace</span>
                  <ArrowRight size={14} />
                </>
              )}
            </button>
          </form>

          <div className="text-center pt-2">
            <span className="text-xs text-slate-400">Already registered? </span>
            <button
              onClick={onNavigateLogin}
              className="text-xs font-semibold text-brand-glow hover:text-white transition"
            >
              Sign In Instead
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
