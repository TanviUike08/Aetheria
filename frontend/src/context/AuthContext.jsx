import React, { createContext, useContext, useState, useEffect } from 'react';
import { authService } from '../services/authService';
import { meetingService } from '../services/meetingService';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('auth_token') || null);
  const [workspaces, setWorkspaces] = useState([]);
  const [activeWorkspace, setActiveWorkspace] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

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

  // Restore Session on Mount
  useEffect(() => {
    async function restoreSession() {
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
          const matched = (me.workspaces || []).find((w) => w.id === savedWsId) || me.workspaces?.[0];
          setActiveWorkspace(matched || null);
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
      localStorage.removeItem('auth_refresh_token');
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

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        workspaces,
        activeWorkspace,
        isAuthenticated: Boolean(user),
        isLoading,
        login,
        loginDemo,
        signup,
        logout,
        switchWorkspace,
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
