import React, { useState, useEffect } from 'react';
import { KeyRound, Lock, Eye, EyeOff, ArrowRight, AlertTriangle, CheckCircle2, ArrowLeft } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function ResetPasswordPage({ onNavigateLogin }) {
  const { resetPassword, recoveryToken, recoveryError, clearRecoveryState } = useAuth();
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(recoveryError || '');
  const [success, setSuccess] = useState('');

  useEffect(() => {
    if (recoveryError) {
      setError(recoveryError);
    } else if (
      recoveryToken &&
      !recoveryToken.accessToken &&
      !recoveryToken.code &&
      !recoveryToken.tokenHash
    ) {
      setError('No recovery session detected. Please click the reset link in your email or request a new one.');
    }
  }, [recoveryError, recoveryToken]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!newPassword || !confirmPassword) {
      setError('Please provide and confirm your new password.');
      return;
    }

    if (newPassword.length < 6) {
      setError('Password must be at least 6 characters in length.');
      return;
    }

    if (newPassword !== confirmPassword) {
      setError('Passwords do not match. Please ensure both fields are identical.');
      return;
    }

    const hasRecoveryCredential = Boolean(
      recoveryToken?.accessToken ||
      recoveryToken?.code ||
      recoveryToken?.tokenHash
    );

    if (!hasRecoveryCredential) {
      setError('No valid recovery token detected. Please request a new password recovery link from the login page.');
      return;
    }

    setLoading(true);

    try {
      const res = await resetPassword(newPassword);
      setLoading(false);

      if (res.success) {
        setSuccess('Password updated successfully! Redirecting you to login...');
        setTimeout(() => {
          if (onNavigateLogin) {
            onNavigateLogin();
          }
        }, 2500);
      } else {
        setError(res.error || 'Failed to update password. Your recovery link may have expired.');
      }
    } catch (err) {
      setLoading(false);
      setError(err.message || 'An unexpected error occurred while resetting your password.');
    }
  };

  const handleBackToLogin = () => {
    if (clearRecoveryState) clearRecoveryState();
    if (onNavigateLogin) onNavigateLogin();
  };

  const passwordsMatch = newPassword && confirmPassword && newPassword === confirmPassword;

  return (
    <div className="min-h-screen bg-background flex flex-col justify-center py-12 sm:px-6 lg:px-8 relative overflow-hidden animate-fadeIn">
      {/* Background glow effects */}
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 w-[500px] h-[500px] bg-brand-violet/15 rounded-full blur-3xl pointer-events-none" />

      <div className="sm:mx-auto sm:w-full sm:max-w-md relative z-10 text-center space-y-2">
        <div className="inline-flex w-12 h-12 rounded-2xl bg-gradient-to-tr from-brand-violet to-brand-electric items-center justify-center text-white shadow-glow-md mx-auto">
          <KeyRound size={24} />
        </div>
        <h2 className="text-2xl font-extrabold text-white tracking-tight">
          Reset Your Password
        </h2>
        <p className="text-xs text-slate-400">
          Enter your new password to restore access to your Aetheria account
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md relative z-10">
        <div className="glass-panel py-8 px-6 sm:px-10 rounded-2xl border border-brand-purple/30 shadow-glow-sm space-y-6">
          {error && (
            <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-start gap-2 text-xs text-rose-300 animate-fadeIn">
              <AlertTriangle size={15} className="text-rose-400 shrink-0 mt-0.5" />
              <span className="leading-relaxed">{error}</span>
            </div>
          )}

          {success && (
            <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center gap-2.5 text-xs text-emerald-300 animate-fadeIn">
              <CheckCircle2 size={18} className="text-emerald-400 shrink-0" />
              <span className="font-medium">{success}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                New Password
              </label>
              <div className="relative">
                <Lock size={15} className="absolute left-3.5 top-3 text-slate-400" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Minimum 6 characters"
                  disabled={loading || Boolean(success)}
                  className="w-full pl-10 pr-10 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple transition disabled:opacity-50"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3.5 top-2.5 text-slate-400 hover:text-slate-200 transition"
                  tabIndex={-1}
                >
                  {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1">
                Confirm New Password
              </label>
              <div className="relative">
                <Lock size={15} className="absolute left-3.5 top-3 text-slate-400" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Confirm matching password"
                  disabled={loading || Boolean(success)}
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-800 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-brand-purple transition disabled:opacity-50"
                />
              </div>
              {confirmPassword && (
                <p className={`text-[11px] mt-1.5 font-medium ${passwordsMatch ? 'text-emerald-400' : 'text-rose-400'}`}>
                  {passwordsMatch ? '✓ Passwords match' : '✕ Passwords do not match'}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={loading || Boolean(success)}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-gradient-to-r from-brand-violet to-brand-electric hover:from-brand-purple text-white text-xs font-semibold shadow-glow-sm hover:shadow-glow-md disabled:opacity-50 transition active:scale-95"
            >
              {loading ? (
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              ) : (
                <>
                  <span>Save New Password</span>
                  <ArrowRight size={14} />
                </>
              )}
            </button>
          </form>

          <div className="text-center pt-2">
            <button
              type="button"
              onClick={handleBackToLogin}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-400 hover:text-white transition"
            >
              <ArrowLeft size={14} />
              <span>Back to Sign In</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
