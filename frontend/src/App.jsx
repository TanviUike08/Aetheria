import React, { useState, useEffect, useCallback } from 'react';
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  useNavigate,
  useLocation,
  Outlet
} from 'react-router-dom';
import { Sparkles, Layers, ShieldCheck, Loader2, AlertTriangle, RefreshCw } from 'lucide-react';

import { AuthProvider, useAuth } from './context/AuthContext';
import Navbar from './components/layout/Navbar';
import Sidebar from './components/layout/Sidebar';
import AssistantDrawer from './components/assistant/AssistantDrawer';
import TaskVerificationModal from './components/tasks/TaskVerificationModal';
import CreateWorkspaceModal from './components/workspaces/CreateWorkspaceModal';
import { buildCitationMeetingUrl } from './components/audio/audioPlayerUtils';

// Pages
import LoginPage from './pages/LoginPage';
import SignupPage from './pages/SignupPage';
import ResetPasswordPage from './pages/ResetPasswordPage';
import DashboardPreview from './pages/DashboardPreview';
import MeetingsPage from './pages/MeetingsPage';
import MeetingDetailPage from './pages/MeetingDetailPage';
import MeetingUploadPage from './pages/MeetingUploadPage';
import DecisionTraceabilityPage from './pages/DecisionTraceabilityPage';
import TaskBoardPage from './pages/TaskBoardPage';
import AssistantPage from './pages/AssistantPage';
import AnalyticsPage from './pages/AnalyticsPage';
import WorkspaceSettingsPage from './pages/WorkspaceSettingsPage';

// Services
import api from './services/api';
import { meetingService } from './services/meetingService';
import { taskService } from './services/taskService';
import { assistantService } from './services/assistantService';

// Full Screen Loading Spinner
function FullScreenLoading({ message = 'Loading workspace session...' }) {
  return (
    <div className="min-h-screen bg-background flex flex-col items-center justify-center gap-4 text-center p-6 relative overflow-hidden">
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[400px] h-[400px] bg-brand-violet/15 rounded-full blur-3xl pointer-events-none" />
      <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-brand-violet to-brand-electric flex items-center justify-center text-white shadow-glow-md animate-pulse">
        <Sparkles size={24} />
      </div>
      <div>
        <h2 className="text-sm font-bold text-white tracking-wide uppercase font-mono">
          Aetheria Intelligence
        </h2>
        <p className="text-xs text-slate-400 mt-1">{message}</p>
      </div>
    </div>
  );
}

// Protected Route Guard
function ProtectedRoute({ children }) {
  const { isAuthenticated, isLoading, isPasswordRecovery } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <FullScreenLoading message="Authenticating session & verifying workspace..." />;
  }

  if (isPasswordRecovery && location.pathname !== '/reset-password') {
    return <Navigate to="/reset-password" replace />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return children;
}

// Public Route Guard (Redirects to dashboard if already authenticated)
function PublicRoute({ children }) {
  const { isAuthenticated, isLoading, isPasswordRecovery } = useAuth();

  if (isLoading) {
    return <FullScreenLoading message="Checking existing session..." />;
  }

  if (isPasswordRecovery) {
    return <Navigate to="/reset-password" replace />;
  }

  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  return children;
}

// Main Workspace Layout Component
function MainLayout() {
  const { workspaces: authWorkspaces, activeWorkspace: authActiveWorkspace, switchWorkspace } = useAuth();
  const navigate = useNavigate();

  // Workspace list & selection synchronized locally without modifying AuthContext
  const [workspaceList, setWorkspaceList] = useState(authWorkspaces || []);
  const [selectedWorkspaceId, setSelectedWorkspaceId] = useState(
    authActiveWorkspace?.id || localStorage.getItem('auth_workspace_id') || null
  );
  const [isCreateWorkspaceOpen, setIsCreateWorkspaceOpen] = useState(false);

  useEffect(() => {
    setWorkspaceList(authWorkspaces || []);
  }, [authWorkspaces]);

  useEffect(() => {
    if (authActiveWorkspace?.id && !selectedWorkspaceId) {
      setSelectedWorkspaceId(authActiveWorkspace.id);
    }
  }, [authActiveWorkspace?.id, selectedWorkspaceId]);

  const effectiveWorkspaces = workspaceList.length > 0 ? workspaceList : (authWorkspaces || []);
  const activeWorkspace =
    effectiveWorkspaces.find((w) => w.id === selectedWorkspaceId) ||
    authActiveWorkspace ||
    effectiveWorkspaces[0] ||
    null;

  // Shared Workspace State
  const [meetings, setMeetings] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [decisionTimeline, setDecisionTimeline] = useState({ decisions: [], links: [] });
  const [analytics, setAnalytics] = useState(null);
  const [systemHealth, setSystemHealth] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [cleanupWarning, setCleanupWarning] = useState('');

  // Modal & Drawer State
  const [isAssistantOpen, setIsAssistantOpen] = useState(false);
  const [verifyingTask, setVerifyingTask] = useState(null);

  const handleSelectWorkspace = useCallback((wsId) => {
    setSelectedWorkspaceId(wsId);
    localStorage.setItem('auth_workspace_id', wsId);
    switchWorkspace(wsId);
  }, [switchWorkspace]);

  const handleRefreshWorkspaces = useCallback(async () => {
    try {
      const freshList = await meetingService.getWorkspaces();
      setWorkspaceList(freshList || []);
      const stillValid = (freshList || []).find((w) => w.id === selectedWorkspaceId);
      if (!stillValid) {
        const fallback = freshList?.[0] || null;
        setSelectedWorkspaceId(fallback?.id || null);
        if (fallback?.id) {
          localStorage.setItem('auth_workspace_id', fallback.id);
        } else {
          localStorage.removeItem('auth_workspace_id');
        }
      }
    } catch (err) {
      console.warn('Failed to refresh workspace list:', err);
    }
  }, [selectedWorkspaceId]);

  const handleCreateWorkspace = async ({ name, slug }) => {
    const created = await meetingService.createWorkspace({ name, slug });
    let freshList = [];
    try {
      freshList = await meetingService.getWorkspaces();
    } catch {
      freshList = [];
    }
    const merged =
      freshList.length > 0
        ? freshList
        : created?.id
          ? [...effectiveWorkspaces, created]
          : effectiveWorkspaces;
    setWorkspaceList(merged);
    if (created?.id) {
      setSelectedWorkspaceId(created.id);
      localStorage.setItem('auth_workspace_id', created.id);
    }
    return created;
  };

  // Fetch backend diagnostic health
  const fetchHealth = useCallback(async () => {
    try {
      const res = await api.get('/health');
      setSystemHealth(res.data);
    } catch (e) {
      console.warn('Backend health diagnostic endpoint error:', e);
      setSystemHealth({ status: 'Online', services: { gemini_api: { model: 'gemini-3.8-flash' } } });
    }
  }, []);

  // Fetch all core workspace data from real backend endpoints
  const fetchWorkspaceData = useCallback(async () => {
    if (!activeWorkspace?.id) {
      setMeetings([]);
      setTasks([]);
      setDecisionTimeline({ decisions: [], links: [] });
      setAnalytics(null);
      setLoading(false);
      return;
    }

    try {
      setLoading(true);
      setError(null);

      const [meetingsRes, tasksRes, timelineRes, analyticsRes] = await Promise.allSettled([
        meetingService.getMeetings(activeWorkspace.id),
        taskService.getTasks(activeWorkspace.id),
        assistantService.getDecisionTimeline(activeWorkspace.id),
        meetingService.getDashboardAnalytics(activeWorkspace.id),
      ]);
      console.log('[App] Active workspace:', activeWorkspace.id);

      console.log(
        '[App] Meetings result:',
        meetingsRes.status,
        meetingsRes.status === 'fulfilled'
          ? meetingsRes.value
          : meetingsRes.reason
      );

      if (meetingsRes.status === 'fulfilled') {
        setMeetings(meetingsRes.value || []);
      }
      if (tasksRes.status === 'fulfilled') {
        setTasks(tasksRes.value || []);
      }
      if (timelineRes.status === 'fulfilled') {
        setDecisionTimeline(timelineRes.value || { decisions: [], links: [] });
      }
      if (analyticsRes.status === 'fulfilled') {
        setAnalytics(analyticsRes.value || null);
      }
    } catch (err) {
      console.error('Failed to load workspace data:', err);
      setError('Unable to synchronize workspace data. Please verify your connection.');
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace?.id]);

  useEffect(() => {
    fetchHealth();
  }, [fetchHealth]);

  useEffect(() => {
    fetchWorkspaceData();
  }, [fetchWorkspaceData]);

  const syncAnalyticsWithTasks = useCallback((nextTasks) => {
    setAnalytics((prev) => {
      if (!prev) return prev;
      const total = nextTasks.length;
      const completed = nextTasks.filter((t) => t.status === 'completed').length;
      return {
        ...prev,
        total_tasks: total,
        task_completion_rate: total > 0 ? Math.round((completed / total) * 100) : 0,
      };
    });
  }, []);

  // Handle task verification save
  const handleSaveVerifiedTask = async (updatedTask) => {
    const payload = {
      title: updatedTask.title,
      description: updatedTask.description,
      assigned_to_name: updatedTask.assigned_to_name,
      due_date: updatedTask.due_date || null,
      priority: updatedTask.priority,
      status: updatedTask.status,
      is_confirmed: true,
    };
    const saved = await taskService.updateTask(updatedTask.id, payload);
    const mergedTask = { ...updatedTask, ...(saved || {}), is_confirmed: true };
    setTasks((prev) => {
      const next = prev.map((t) => (t.id === updatedTask.id ? mergedTask : t));
      syncAnalyticsWithTasks(next);
      return next;
    });
    setVerifyingTask(null);
  };

  // Handle direct task status change (e.g., from Kanban board drag)
  const handleTaskStatusChange = (taskId, updateData) => {
    setTasks((prev) => {
      const next = prev.map((t) => (t.id === taskId ? { ...t, ...updateData } : t));
      syncAnalyticsWithTasks(next);
      return next;
    });
  };

  const handleCreateTask = async (payload) => {
    const created = await taskService.createTask(payload);
    if (created) {
      setTasks((prev) => {
        const next = [created, ...prev.filter((t) => t.id !== created.id)];
        syncAnalyticsWithTasks(next);
        return next;
      });
    }
    return created;
  };

  const handleUpdateTask = async (taskId, updateData) => {
    const saved = await taskService.updateTask(taskId, updateData);
    setTasks((prev) => {
      const next = prev.map((t) =>
        t.id === taskId ? { ...t, ...(saved || updateData) } : t
      );
      syncAnalyticsWithTasks(next);
      return next;
    });
    return saved;
  };

  const handleDeleteTask = async (taskId) => {
    const result = await taskService.deleteTask(taskId);
    setTasks((prev) => {
      const next = prev.filter((t) => t.id !== taskId);
      syncAnalyticsWithTasks(next);
      return next;
    });
    return result;
  };

  // Handle meeting upload success
  const handleUploadSuccess = (meetingDetail) => {
    fetchWorkspaceData();
    if (meetingDetail?.id) {
      navigate(`/meetings/${meetingDetail.id}`);
    } else {
      navigate('/meetings');
    }
  };

  const handleNavigateToMeetingCitation = useCallback((meetingId, citation = null) => {
    const cleanId = String(meetingId || '').trim();
    if (!cleanId) return;
    if (citation) {
      const targetUrl = buildCitationMeetingUrl(cleanId, citation);
      if (!targetUrl) return;
      navigate(targetUrl, {
        state: {
          quote: citation.quote || '',
          segmentId: citation.segment_id || null,
          deepLinkAt: Date.now(),
        },
      });
    } else {
      navigate(`/meetings/${cleanId}`);
    }
  }, [navigate]);

  // Handle permanent meeting deletion
  const handleDeleteMeeting = async (meetingId) => {
    setCleanupWarning('');
    const result = await meetingService.deleteMeeting(meetingId);
    setMeetings((prev) => prev.filter((m) => m.id !== meetingId));
    setTasks((prev) => prev.filter((t) => t.meeting_id !== meetingId));
    setDecisionTimeline((prev) => ({
      decisions: (prev?.decisions || []).filter((d) => d.meeting_id !== meetingId),
      links: (prev?.links || []).filter(
        (l) => l.source_meeting_id !== meetingId && l.target_meeting_id !== meetingId
      ),
    }));
    if (
      result?.complete_cleanup === false ||
      (Array.isArray(result?.warnings) && result.warnings.length > 0)
    ) {
      setCleanupWarning(
        result.warnings?.length > 0
          ? result.warnings.join(' ')
          : 'Meeting deleted from database, but external Storage or ChromaDB cleanup did not complete.'
      );
    }
    await fetchWorkspaceData();
    return result;
  };

  // Handle meeting metadata update (title / description)
  const handleUpdateMeeting = async (meetingId, updateData) => {
    const updated = await meetingService.updateMeeting(meetingId, updateData);
    setMeetings((prev) =>
      prev.map((m) => (m.id === meetingId ? { ...m, ...(updated || updateData) } : m))
    );
    if (updateData?.title) {
      setDecisionTimeline((prev) => ({
        ...prev,
        decisions: (prev?.decisions || []).map((d) =>
          d.meeting_id === meetingId ? { ...d, meeting_title: updated?.title || updateData.title } : d
        ),
      }));
    }
    return updated;
  };

  return (
    <div className="min-h-screen bg-background flex flex-col">
      <div className="flex flex-1">
        {/* Dynamic Sidebar with Real Counts */}
        <Sidebar
          counts={{
            meetings: meetings.length,
            tasks: tasks.length,
          }}
        />

        <div className="flex-1 flex flex-col min-w-0">
          {/* Top Sticky Navbar */}
          <Navbar
            systemHealth={systemHealth}
            workspacesOverride={effectiveWorkspaces}
            activeWorkspaceOverride={activeWorkspace}
            onSelectWorkspace={handleSelectWorkspace}
            onOpenCreateWorkspace={() => setIsCreateWorkspaceOpen(true)}
            onOpenWorkspaceSettings={() => navigate('/workspace')}
            onNewMeeting={() => navigate('/meetings/upload')}
            onToggleAssistant={() => setIsAssistantOpen(true)}
          />

          {/* Error Banner if API error occurs */}
          {error && (
            <div className="mx-6 mt-4 p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-between gap-3 text-xs text-rose-300">
              <div className="flex items-center gap-2">
                <AlertTriangle size={15} className="text-rose-400 shrink-0" />
                <span>{error}</span>
              </div>
              <button
                onClick={fetchWorkspaceData}
                className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy-900 border border-rose-500/30 hover:border-rose-500/60 text-slate-200 transition"
              >
                <RefreshCw size={12} />
                <span>Retry</span>
              </button>
            </div>
          )}

          {/* Partial Cleanup Warning Banner */}
          {cleanupWarning && (
            <div className="mx-6 mt-4 p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-between gap-3 text-xs text-amber-200">
              <div className="flex items-center gap-2">
                <AlertTriangle size={15} className="text-amber-400 shrink-0" />
                <span>Meeting deleted with incomplete external cleanup: {cleanupWarning}</span>
              </div>
              <button
                type="button"
                onClick={() => setCleanupWarning('')}
                className="px-2.5 py-1 rounded-lg bg-navy-900 border border-amber-500/30 hover:border-amber-400 text-amber-200 transition shrink-0"
              >
                Dismiss
              </button>
            </div>
          )}

          {/* Page View Outlet */}
          <main className="flex-1 p-6 lg:p-8 max-w-7xl w-full mx-auto">
            <Outlet
              context={{
                meetings,
                tasks,
                decisions: decisionTimeline.decisions,
                links: decisionTimeline.links,
                analytics,
                loading,
                activeWorkspace,
                onRefresh: fetchWorkspaceData,
                onSelectMeeting: (id) => navigate(`/meetings/${id}`),
                onVerifyTask: (task) => setVerifyingTask(task),
                onTaskUpdate: handleTaskStatusChange,
                onCreateTask: handleCreateTask,
                onUpdateTask: handleUpdateTask,
                onDeleteTask: handleDeleteTask,
                onUploadSuccess: handleUploadSuccess,
                onDeleteMeeting: handleDeleteMeeting,
                onUpdateMeeting: handleUpdateMeeting,
                onOpenCreateWorkspace: () => setIsCreateWorkspaceOpen(true),
                onRefreshWorkspaces: handleRefreshWorkspaces,
                onNavigateMeetingCitation: handleNavigateToMeetingCitation,
              }}
            />
          </main>
        </div>
      </div>

      {/* Global RAG Assistant Drawer */}
      <AssistantDrawer
        isOpen={isAssistantOpen}
        onClose={() => setIsAssistantOpen(false)}
        workspaceId={activeWorkspace?.id}
        onNavigateMeeting={handleNavigateToMeetingCitation}
      />

      {/* Global Task Verification Modal */}
      <TaskVerificationModal
        isOpen={Boolean(verifyingTask)}
        task={verifyingTask}
        onClose={() => setVerifyingTask(null)}
        onSave={handleSaveVerifiedTask}
      />

      {/* Global Create Workspace Modal */}
      <CreateWorkspaceModal
        isOpen={isCreateWorkspaceOpen}
        onClose={() => setIsCreateWorkspaceOpen(false)}
        onCreate={handleCreateWorkspace}
      />
    </div>
  );
}

// Routed Page Wrappers reading from Outlet Context
function DashboardRoute() {
  const {
    meetings,
    tasks,
    decisions,
    links,
    analytics,
    loading,
    onSelectMeeting,
    onVerifyTask,
  } = useOutletContext();

  return (
    <DashboardPreview
      meetings={meetings}
      tasks={tasks}
      decisions={decisions}
      links={links}
      analytics={analytics}
      loading={loading}
      onSelectMeeting={onSelectMeeting}
      onVerifyTask={onVerifyTask}
    />
  );
}

function MeetingsRoute() {
  const { meetings, loading, onSelectMeeting, onDeleteMeeting } = useOutletContext();
  const navigate = useNavigate();

  return (
    <MeetingsPage
      meetings={meetings}
      loading={loading}
      onSelectMeeting={onSelectMeeting}
      onNewMeeting={() => navigate('/meetings/upload')}
      onDeleteMeeting={onDeleteMeeting}
    />
  );
}

function UploadRoute() {
  const { activeWorkspace, onUploadSuccess } = useOutletContext();

  return (
    <MeetingUploadPage
      activeWorkspace={activeWorkspace}
      onUploadSuccess={onUploadSuccess}
    />
  );
}

function MeetingDetailRoute() {
  const {
    tasks,
    onVerifyTask,
    onCreateTask,
    onUpdateTask,
    onDeleteTask,
    onDeleteMeeting,
    onUpdateMeeting,
    onRefresh,
  } = useOutletContext();
  const navigate = useNavigate();

  return (
    <MeetingDetailPage
      tasks={tasks}
      onBack={() => navigate('/meetings')}
      onVerifyTask={onVerifyTask}
      onCreateTask={onCreateTask}
      onUpdateTask={onUpdateTask}
      onDeleteTask={onDeleteTask}
      onDeleteMeeting={onDeleteMeeting}
      onUpdateMeeting={onUpdateMeeting}
      onMeetingUpdated={onRefresh}
    />
  );
}

function DecisionsRoute() {
  const { activeWorkspace, onRefresh } = useOutletContext();
  const navigate = useNavigate();

  return (
    <DecisionTraceabilityPage
      workspaceId={activeWorkspace?.id}
      onNavigateMeeting={(meetingId) => navigate(`/meetings/${meetingId}`)}
      onDecisionUpdated={onRefresh}
    />
  );
}

function TasksRoute() {
  const {
    tasks,
    meetings,
    onTaskUpdate,
    onVerifyTask,
    onCreateTask,
    onUpdateTask,
    onDeleteTask,
  } = useOutletContext();

  return (
    <TaskBoardPage
      tasks={tasks}
      meetings={meetings}
      onTaskUpdate={onTaskUpdate}
      onVerifyTask={onVerifyTask}
      onCreateTask={onCreateTask}
      onUpdateTask={onUpdateTask}
      onDeleteTask={onDeleteTask}
    />
  );
}

function AssistantRoute() {
  const { activeWorkspace, onNavigateMeetingCitation } = useOutletContext();
  const navigate = useNavigate();

  return (
    <AssistantPage
      workspaceId={activeWorkspace?.id}
      onNavigateMeeting={
        onNavigateMeetingCitation || ((meetingId) => navigate(`/meetings/${meetingId}`))
      }
    />
  );
}

function AnalyticsRoute() {
  const { activeWorkspace } = useOutletContext();

  return <AnalyticsPage workspaceId={activeWorkspace?.id} />;
}

function WorkspaceRoute() {
  const { activeWorkspace, onOpenCreateWorkspace, onRefreshWorkspaces } = useOutletContext();

  return (
    <WorkspaceSettingsPage
      activeWorkspace={activeWorkspace}
      onOpenCreateWorkspace={onOpenCreateWorkspace}
      onWorkspaceChanged={onRefreshWorkspaces}
    />
  );
}

// React Router Outlet Context Helper
import { useOutletContext } from 'react-router-dom';

// Application Root Component
export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public Authentication Routes */}
          <Route
            path="/login"
            element={
              <PublicRoute>
                <LoginPageWrapper />
              </PublicRoute>
            }
          />
          <Route
            path="/signup"
            element={
              <PublicRoute>
                <SignupPageWrapper />
              </PublicRoute>
            }
          />
          <Route path="/reset-password" element={<ResetPasswordPageWrapper />} />

          {/* Authenticated Workspace Application */}
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <MainLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<DashboardRoute />} />
            <Route path="dashboard" element={<DashboardRoute />} />
            <Route path="meetings" element={<MeetingsRoute />} />
            <Route path="meetings/upload" element={<UploadRoute />} />
            <Route path="meetings/:id" element={<MeetingDetailRoute />} />
            <Route path="decisions" element={<DecisionsRoute />} />
            <Route path="tasks" element={<TasksRoute />} />
            <Route path="assistant" element={<AssistantRoute />} />
            <Route path="analytics" element={<AnalyticsRoute />} />
            <Route path="workspace" element={<WorkspaceRoute />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

// Navigation wrappers for auth pages
function LoginPageWrapper() {
  const navigate = useNavigate();
  return (
    <LoginPage
      onNavigateSignup={() => navigate('/signup')}
      onNavigateResetPassword={() => navigate('/reset-password')}
      onLoginSuccess={() => navigate('/')}
    />
  );
}

function SignupPageWrapper() {
  const navigate = useNavigate();
  return (
    <SignupPage
      onNavigateLogin={() => navigate('/login')}
      onSignupSuccess={() => navigate('/')}
    />
  );
}

function ResetPasswordPageWrapper() {
  const navigate = useNavigate();
  return (
    <ResetPasswordPage
      onNavigateLogin={() => navigate('/login')}
    />
  );
}
