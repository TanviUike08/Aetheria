import React, { useState } from 'react';
import { Sparkles, Lock, Mail, ArrowRight, AlertTriangle, ShieldCheck, CheckCircle2, KeyRound } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import Modal from '../components/common/Modal';

export default function LoginPage({ onNavigateSignup, onNavigateResetPassword, onLoginSuccess }) {
  const { login, loginDemo, requestPasswordReset } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Forgot Password Modal State
  const [forgotModalOpen, setForgotModalOpen] = useState(false);
  const [forgotEmail, setForgotEmail] = useState('');
  const [forgotLoading, setForgotLoading] = useState(false);
  const [forgotSuccess, setForgotSuccess] = useState('');
  const [forgotError, setForgotError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!email || !password) return;
    setLoading(true);
    setError('');

    const res = await login(email, password);
    setLoading(false);
    if (res.success) {
      if (onLoginSuccess) onLoginSuccess();
    } else {
      setError(res.error || 'Failed to sign in. Please verify your credentials.');
    }
  };

  const handleQuickDemo = async () => {
    setEmail('alex.chen@intelligentmeeting.local');
    setPassword('DemoPassword123!');
    setLoading(true);
    setError('');

    const res = await loginDemo();
    setLoading(false);
    if (res.success) {
      if (onLoginSuccess) onLoginSuccess();
    } else {
      setError(res.error || 'Failed to initialize demo session.');
    }
  };

  const handleSendRecoveryEmail = async (e) => {
    e.preventDefault();
    if (!forgotEmail) return;
    setForgotLoading(true);
    setForgotError('');
    setForgotSuccess('');

    const res = await requestPasswordReset(forgotEmail);
    setForgotLoading(false);

    if (res.success) {
      setForgotSuccess(
        res.message || 'Password recovery link has been sent to your email. Please check your inbox and click the link to reset your password.'
      );
    } else {
      setForgotError(res.error || 'Failed to send recovery email. Please verify the address.');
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
          Sign In to Aetheria
        </h2>
        <p className="text-xs text-slate-400">
          Cloud-Based Intelligent Meeting Analysis & Traceability System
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

          <form onSubmit={handleSubmit} className="space-y-4">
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
                  placeholder="name@company.com"
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-xs font-semibold text-slate-300">
                  Password
                </label>
                <button
                  type="button"
                  onClick={() => {
                    setForgotModalOpen(true);
                    setForgotEmail(email);
                    setForgotError('');
                    setForgotSuccess('');
                  }}
                  className="text-[11px] font-medium text-brand-glow hover:text-white transition"
                >
                  Forgot password?
                </button>
              </div>
              <div className="relative">
                <Lock size={15} className="absolute left-3.5 top-3 text-slate-400" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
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
                  <span>Sign In</span>
                  <ArrowRight size={14} />
                </>
              )}
            </button>
          </form>

          {/* Quick Demo Login Option */}
          <div className="pt-4 border-t border-navy-800">
            <button
              type="button"
              onClick={handleQuickDemo}
              disabled={loading}
              className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl bg-navy-850 hover:bg-navy-800 border border-brand-purple/20 text-xs font-medium text-brand-glow hover:border-brand-purple/40 transition"
            >
              <ShieldCheck size={14} />
              <span>Instant Demo Account Sign In</span>
            </button>
          </div>

          <div className="text-center pt-2">
            <span className="text-xs text-slate-400">Don't have an account? </span>
            <button
              onClick={onNavigateSignup}
              className="text-xs font-semibold text-brand-glow hover:text-white transition"
            >
              Create Team Workspace
            </button>
          </div>
        </div>
      </div>

      {/* Forgot Password Request Modal */}
      <Modal
        isOpen={forgotModalOpen}
        onClose={() => setForgotModalOpen(false)}
        title="Forgot Password"
        subtitle="Enter your email address to receive a secure password reset link"
        maxWidth="max-w-md"
      >
        <div className="space-y-4 pt-1">
          {forgotError && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-start gap-2 text-xs text-rose-300">
              <AlertTriangle size={15} className="text-rose-400 shrink-0 mt-0.5" />
              <span>{forgotError}</span>
            </div>
          )}

          {forgotSuccess && (
            <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-start gap-2 text-xs text-emerald-300">
              <CheckCircle2 size={16} className="text-emerald-400 shrink-0 mt-0.5" />
              <div className="space-y-1">
                <p className="font-semibold">{forgotSuccess}</p>
                <p className="text-[11px] text-emerald-300/80">
                  The link will direct you to <code>/reset-password</code> to securely update your credentials.
                </p>
              </div>
            </div>
          )}

          {!forgotSuccess ? (
            <form onSubmit={handleSendRecoveryEmail} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Registered Email Address
                </label>
                <div className="relative">
                  <Mail size={15} className="absolute left-3.5 top-3 text-slate-400" />
                  <input
                    type="email"
                    required
                    value={forgotEmail}
                    onChange={(e) => setForgotEmail(e.target.value)}
                    placeholder="name@company.com"
                    className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple"
                  />
                </div>
              </div>

              <div className="flex gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => setForgotModalOpen(false)}
                  className="flex-1 py-2 px-3 rounded-xl bg-navy-900 hover:bg-navy-800 border border-navy-800 text-xs text-slate-300 transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={forgotLoading || !forgotEmail}
                  className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-white text-xs font-semibold shadow-glow-sm disabled:opacity-50 transition"
                >
                  {forgotLoading ? (
                    <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                  ) : (
                    <span>Send Reset Link</span>
                  )}
                </button>
              </div>
            </form>
          ) : (
            <div className="pt-2 flex flex-col gap-2">
              <button
                type="button"
                onClick={() => {
                  setForgotModalOpen(false);
                  if (onNavigateResetPassword) onNavigateResetPassword();
                }}
                className="w-full py-2.5 px-3 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric text-white text-xs font-semibold shadow-glow-sm transition"
              >
                Go to Password Reset Page
              </button>
              <button
                type="button"
                onClick={() => setForgotModalOpen(false)}
                className="w-full py-2 px-3 rounded-xl bg-navy-900 text-xs text-slate-400 hover:text-white transition"
              >
                Close
              </button>
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
}
