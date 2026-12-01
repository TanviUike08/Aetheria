import React, { createContext, useContext, useState, useEffect } from 'react';
import { authService } from '../services/authService';
import { meetingService } from '../services/meetingService';

const AuthContext = createContext(null);

function parseRecoveryParams() {
  if (typeof window === 'undefined') return null;

  // 1. Check URL Hash (Standard Supabase Implicit Flow: #access_token=...&type=recovery)
  if (window.location.hash) {
    const hashStr = window.location.hash.substring(1);
    const params = new URLSearchParams(hashStr);
    const accessToken = params.get('access_token');
    const refreshToken = params.get('refresh_token');
    const type = params.get('type');
    const errorCode = params.get('error_code');
    const errorDesc = params.get('error_description') || params.get('error');

    if (errorDesc || errorCode) {
      return {
        isRecovery: true,
        error: errorDesc ? decodeURIComponent(errorDesc.replace(/\+/g, ' ')) : 'Password recovery link is invalid or has expired.',
        accessToken: null,
        refreshToken: null,
        code: null,
        tokenHash: null,
      };
    }

    if (type === 'recovery' || (accessToken && window.location.pathname === '/reset-password')) {
      return {
        isRecovery: true,
        error: null,
        accessToken,
        refreshToken,
        code: null,
        tokenHash: null,
        type: 'recovery',
      };
    }
  }

  // 2. Check URL Query Parameters (PKCE Flow / Direct Links: ?code=... or ?token_hash=... or ?type=recovery)
  if (window.location.search) {
    const searchParams = new URLSearchParams(window.location.search);
    const code = searchParams.get('code');
    const type = searchParams.get('type');
    const tokenHash = searchParams.get('token_hash');
    const accessToken = searchParams.get('access_token');
    const refreshToken = searchParams.get('refresh_token');
    const errorCode = searchParams.get('error_code');
    const errorDesc = searchParams.get('error_description') || searchParams.get('error');

    if (errorDesc || errorCode) {
      return {
        isRecovery: true,
        error: errorDesc ? decodeURIComponent(errorDesc.replace(/\+/g, ' ')) : 'Password recovery link is invalid or has expired.',
        accessToken: null,
        refreshToken: null,
        code: null,
        tokenHash: null,
      };
    }

    if (type === 'recovery' || code || tokenHash || (accessToken && window.location.pathname === '/reset-password')) {
      return {
        isRecovery: true,
        error: null,
        code: code || null,
        tokenHash: tokenHash || null,
        accessToken: accessToken || null, // NEVER assign code or tokenHash as accessToken!
        refreshToken: refreshToken || null,
        type: 'recovery',
      };
    }
  }

  // 3. Dedicated /reset-password route directly loaded
  if (window.location.pathname === '/reset-password') {
    return {
      isRecovery: true,
      error: null,
      accessToken: null,
      refreshToken: null,
      code: null,
      tokenHash: null,
      type: 'recovery',
    };
  }

  return null;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('auth_token') || null);
  const [workspaces, setWorkspaces] = useState([]);
  const [activeWorkspace, setActiveWorkspace] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isPasswordRecovery, setIsPasswordRecovery] = useState(false);
  const [recoveryToken, setRecoveryToken] = useState(null);
  const [recoveryError, setRecoveryError] = useState(null);

  // Clear all local session credentials and state
  const clearSession = () => {
    setUser(null);
    setToken(null);
    setWorkspaces([]);
    setActiveWorkspace(null);
    localStorage.removeItem('auth_token');
    localStorage.removeItem('auth_refresh_token');
    localStorage.removeItem('auth_user');
    localStorage.removeItem('auth_workspace_id');
  };

  // Listen for broadcast session expiration from API interceptor
  useEffect(() => {
    const handleExpired = () => {
      clearSession();
    };
    window.addEventListener('auth:session_expired', handleExpired);
    return () => window.removeEventListener('auth:session_expired', handleExpired);
  }, []);

  // Listen for PASSWORD_RECOVERY authentication events
  useEffect(() => {
    const handleRecoveryEvent = (e) => {
      if (e?.detail?.event === 'PASSWORD_RECOVERY') {
        setIsPasswordRecovery(true);
        const session = e.detail.session;
        if (session) {
          setRecoveryToken({
            accessToken: session.accessToken || session.access_token || null,
            refreshToken: session.refreshToken || session.refresh_token || null,
            code: session.code || null,
            tokenHash: session.tokenHash || session.token_hash || null,
          });
        }
        if (session?.error || e.detail.error) {
          setRecoveryError(session?.error || e.detail.error);
        }
      }
    };
    window.addEventListener('supabase:auth', handleRecoveryEvent);
    return () => window.removeEventListener('supabase:auth', handleRecoveryEvent);
  }, []);

  // Restore Session or Process Recovery on Mount
  useEffect(() => {
    async function restoreSession() {
      // 0. Check for Supabase PASSWORD_RECOVERY context first
      const recovery = parseRecoveryParams();
      if (recovery?.isRecovery) {
        setIsPasswordRecovery(true);
        if (recovery.accessToken || recovery.code || recovery.tokenHash) {
          setRecoveryToken({
            accessToken: recovery.accessToken,
            refreshToken: recovery.refreshToken,
            code: recovery.code,
            tokenHash: recovery.tokenHash,
          });
        }
        if (recovery.error) {
          setRecoveryError(recovery.error);
        }

        // Broadcast Supabase PASSWORD_RECOVERY event
        window.dispatchEvent(new CustomEvent('supabase:auth', {
          detail: { event: 'PASSWORD_RECOVERY', session: recovery }
        }));

        setIsLoading(false);
        return;
      }

      const storedToken = localStorage.getItem('auth_token');
      const storedRefreshToken = localStorage.getItem('auth_refresh_token');

      // 1. No token in storage -> Unauthenticated visitor; route to login
      if (!storedToken) {
        setUser(null);
        setToken(null);
        setWorkspaces([]);
        setActiveWorkspace(null);
        setIsLoading(false);
        return;
      }

      // 2. Explicit Demo Mode session previously chosen by the user
      if (storedToken === 'demo-token') {
        try {
          const demoWorkspaces = await meetingService.getWorkspaces();
          setUser({
            id: '00000000-0000-0000-0000-000000000001',
            email: 'alex.chen@intelligentmeeting.local',
            full_name: 'Alex Chen',
            role: 'owner',
            avatar_url: 'https://api.dicebear.com/7.x/avataaars/svg?seed=Alex',
          });
          setToken('demo-token');
          setWorkspaces(demoWorkspaces);
          const savedWsId = localStorage.getItem('auth_workspace_id');
          const matched = demoWorkspaces.find((w) => w.id === savedWsId) || demoWorkspaces[0];
          setActiveWorkspace(matched || null);
        } catch {
          clearSession();
        } finally {
          setIsLoading(false);
        }
        return;
      }

      // 3. Real Authenticated Session verification
      try {
        setToken(storedToken);
        const me = await authService.getMe();
        if (me?.user) {
          setUser(me.user);
          setWorkspaces(me.workspaces || []);
          const savedWsId = localStorage.getItem('auth_workspace_id');
          // Clean stale demo workspace ID ('00000000-0000-0000-0000-000000000010') for real authenticated accounts
          const isDemoWsId = savedWsId === '00000000-0000-0000-0000-000000000010';
          const matched = (!isDemoWsId && (me.workspaces || []).find((w) => w.id === savedWsId)) || me.workspaces?.[0];
          setActiveWorkspace(matched || null);
          if (matched) {
            localStorage.setItem('auth_workspace_id', matched.id);
          } else {
            localStorage.removeItem('auth_workspace_id');
          }
          setIsLoading(false);
          return;
        }
        throw new Error('User profile response empty');
      } catch {
        // Access token is invalid or expired. Attempt refresh using refresh token if available.
        if (storedRefreshToken) {
          try {
            const refreshed = await authService.refreshToken(storedRefreshToken);
            // Require both a valid access token string AND a valid user object with id and email
            if (
              refreshed?.access_token &&
              typeof refreshed.access_token === 'string' &&
              refreshed?.user?.id &&
              refreshed?.user?.email
            ) {
              localStorage.setItem('auth_token', refreshed.access_token);
              if (refreshed.refresh_token) {
                localStorage.setItem('auth_refresh_token', refreshed.refresh_token);
              }
              localStorage.setItem('auth_user', JSON.stringify(refreshed.user));
              const defaultWs = refreshed.workspaces?.[0] || null;
              if (defaultWs) {
                localStorage.setItem('auth_workspace_id', defaultWs.id);
              }

              setToken(refreshed.access_token);
              setUser(refreshed.user);
              setWorkspaces(refreshed.workspaces || []);
              setActiveWorkspace(defaultWs);
              setIsLoading(false);
              return;
            }
          } catch {
            // Token refresh failed, expired, or was rejected
          }
        }

        // Both verification and refresh failed: clear session and redirect to login
        clearSession();
        setIsLoading(false);
      }
    }

    restoreSession();
  }, []);

  const login = async (email, password) => {
    setIsLoading(true);
    try {
      const authData = await authService.login({ email, password });
      if (!authData?.access_token || !authData?.user?.id) {
        throw new Error('Invalid authentication response from server.');
      }
      setUser(authData.user);
      setToken(authData.access_token);
      setWorkspaces(authData.workspaces || []);
      const defaultWs = authData.workspaces?.[0] || null;
      setActiveWorkspace(defaultWs);

      localStorage.setItem('auth_token', authData.access_token);
      if (authData.refresh_token) {
        localStorage.setItem('auth_refresh_token', authData.refresh_token);
      }
      localStorage.setItem('auth_user', JSON.stringify(authData.user));
      if (defaultWs) {
        localStorage.setItem('auth_workspace_id', defaultWs.id);
      }
      return { success: true };
    } catch (err) {
      return { success: false, error: err.message };
    } finally {
      setIsLoading(false);
    }
  };

  const loginDemo = async () => {
    setIsLoading(true);
    try {
      const authData = await authService.demoLogin();
      if (!authData?.access_token || !authData?.user?.id) {
        throw new Error('Invalid demo session response.');
      }
      setUser(authData.user);
      setToken(authData.access_token);
      setWorkspaces(authData.workspaces || []);
      const defaultWs = authData.workspaces?.[0] || null;
      setActiveWorkspace(defaultWs);

      localStorage.setItem('auth_token', authData.access_token);
      if (authData.refresh_token) {
        localStorage.setItem('auth_refresh_token', authData.refresh_token);
      } else {
        localStorage.removeItem('auth_refresh_token');
      }
      localStorage.setItem('auth_user', JSON.stringify(authData.user));
      if (defaultWs) {
        localStorage.setItem('auth_workspace_id', defaultWs.id);
      }
      return { success: true };
    } catch (err) {
      return { success: false, error: err.message };
    } finally {
      setIsLoading(false);
    }
  };

  const signup = async (email, password, full_name, workspace_name) => {
    setIsLoading(true);
    try {
      const authData = await authService.signup({
        email,
        password,
        full_name,
        workspace_name: workspace_name || `${full_name}'s Team`,
      });

      // Handle unconfirmed email scenario (requires user verification)
      if (authData?.requires_email_confirmation || !authData?.access_token) {
        return {
          success: true,
          requiresEmailConfirmation: true,
          message: 'Registration successful! Please check your email to verify your account before logging in.'
        };
      }

      if (!authData?.user?.id) {
        throw new Error('Invalid registration response from server.');
      }
      setUser(authData.user);
      setToken(authData.access_token);
      setWorkspaces(authData.workspaces || []);
      const defaultWs = authData.workspaces?.[0] || null;
      setActiveWorkspace(defaultWs);

      localStorage.setItem('auth_token', authData.access_token);
      if (authData.refresh_token) {
        localStorage.setItem('auth_refresh_token', authData.refresh_token);
      }
      localStorage.setItem('auth_user', JSON.stringify(authData.user));
      if (defaultWs) {
        localStorage.setItem('auth_workspace_id', defaultWs.id);
      }
      return { success: true };
    } catch (err) {
      return { success: false, error: err.message };
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    try {
      await authService.logout();
    } catch {
      // Ignore API failure during logout; client state must be cleared regardless
    } finally {
      clearSession();
    }
  };

  const switchWorkspace = (wsId) => {
    const matched = workspaces.find((w) => w.id === wsId);
    if (matched) {
      setActiveWorkspace(matched);
      localStorage.setItem('auth_workspace_id', matched.id);
    }
  };

  const requestPasswordReset = async (email) => {
    try {
      const res = await authService.forgotPassword(email);
      return { success: true, message: res.message };
    } catch (err) {
      const errMsg = err?.response?.data?.detail || err.message || 'Failed to send recovery link.';
      return { success: false, error: errMsg };
    }
  };

  const resetPassword = async (newPassword) => {
    const accessToken = recoveryToken?.accessToken || (token !== 'demo-token' ? token : null);
    const code = recoveryToken?.code || null;
    const tokenHash = recoveryToken?.tokenHash || null;
    const refreshToken = recoveryToken?.refreshToken || null;

    if (!accessToken && !code && !tokenHash) {
      return {
        success: false,
        error: 'No active recovery session or token found. Please click the reset link in your email again or request a new one.',
      };
    }
    try {
      const res = await authService.resetPassword({
        newPassword,
        accessToken,
        refreshToken,
        code,
        tokenHash,
      });
      // Clear recovery state upon successful reset
      setIsPasswordRecovery(false);
      setRecoveryToken(null);
      setRecoveryError(null);
      return { success: true, message: res.message };
    } catch (err) {
      const errMsg = err?.response?.data?.detail || err.message || 'Failed to update password.';
      return { success: false, error: errMsg };
    }
  };

  const clearRecoveryState = () => {
    setIsPasswordRecovery(false);
    setRecoveryToken(null);
    setRecoveryError(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        workspaces,
        activeWorkspace,
        isAuthenticated: Boolean(user),
        isLoading,
        isPasswordRecovery,
        recoveryToken,
        recoveryError,
        login,
        loginDemo,
        signup,
        logout,
        switchWorkspace,
        requestPasswordReset,
        resetPassword,
        clearRecoveryState,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
