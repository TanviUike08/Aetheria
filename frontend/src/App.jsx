import React, { useState, useEffect } from 'react';
import Navbar from './components/layout/Navbar';
import Sidebar from './components/layout/Sidebar';
import DashboardPreview from './pages/DashboardPreview';
import MeetingUploadPage from './pages/MeetingUploadPage';
import MeetingDetailPage from './pages/MeetingDetailPage';
import TaskBoardPage from './pages/TaskBoardPage';
import DecisionTraceabilityPage from './pages/DecisionTraceabilityPage';
import AssistantPage from './pages/AssistantPage';
import MeetingsPage from './pages/MeetingsPage';
import AnalyticsPage from './pages/AnalyticsPage';
import LoginPage from './pages/LoginPage';
import SignupPage from './pages/SignupPage';
import TaskVerificationModal from './components/tasks/TaskVerificationModal';
import AssistantDrawer from './components/assistant/AssistantDrawer';
import { AuthProvider, useAuth } from './context/AuthContext';
import { meetingService } from './services/meetingService';
import { taskService } from './services/taskService';
import { assistantService } from './services/assistantService';
import axios from 'axios';

function AppShell() {
  const { user, isAuthenticated, isLoading: authLoading, activeWorkspace } = useAuth();
  const [authView, setAuthView] = useState('login'); // 'login' | 'signup'
  const [activeTab, setActiveTab] = useState('dashboard');
  const [systemHealth, setSystemHealth] = useState(null);
  const [meetings, setMeetings] = useState([]);
  const [selectedMeetingId, setSelectedMeetingId] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [decisions, setDecisions] = useState([]);
  const [links, setLinks] = useState([]);
  const [verifyingTask, setVerifyingTask] = useState(null);
  const [isAssistantDrawerOpen, setIsAssistantDrawerOpen] = useState(false);
  const [dataLoading, setDataLoading] = useState(false);

  // System Health Check
  useEffect(() => {
    async function checkBackendHealth() {
      try {
        const healthRes = await axios.get('/api/v1/health');
        setSystemHealth(healthRes.data);
      } catch (e) {
        console.warn('Backend running in offline or demo fallback mode');
      }
    }
    checkBackendHealth();
  }, []);

  // Reload Workspace-scoped Data when activeWorkspace changes
  useEffect(() => {
    if (!isAuthenticated || !activeWorkspace?.id) return;

    async function loadWorkspaceData() {
      try {
        setDataLoading(true);

        // 1. Fetch meetings for this workspace
        const meets = await meetingService.getMeetings(activeWorkspace.id);
        setMeetings(meets);
        if (meets.length > 0) {
          setSelectedMeetingId(meets[0].id);
        } else {
          setSelectedMeetingId(null);
        }

        // 2. Fetch tasks for this workspace
        const taskList = await taskService.getTasks(activeWorkspace.id);
        setTasks(taskList);

        // 3. Fetch decision timeline for this workspace
        const timeline = await assistantService.getDecisionTimeline(activeWorkspace.id);
        setDecisions(timeline.decisions || []);
        setLinks(timeline.links || []);
      } catch (err) {
        console.error('Failed loading workspace data:', err);
      } finally {
        setDataLoading(false);
      }
    }

    loadWorkspaceData();
  }, [isAuthenticated, activeWorkspace?.id]);

  // Loading Session State
  if (authLoading) {
    return (
      <div className="min-h-screen bg-background flex flex-col items-center justify-center gap-3">
        <div className="w-9 h-9 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-400 font-mono tracking-wider">Verifying Aetheria Session...</p>
      </div>
    );
  }

  // Unauthenticated / Auth Gateway Views
  if (!isAuthenticated) {
    if (authView === 'signup') {
      return (
        <SignupPage
          onNavigateLogin={() => setAuthView('login')}
          onSignupSuccess={() => setActiveTab('dashboard')}
        />
      );
    }
    return (
      <LoginPage
        onNavigateSignup={() => setAuthView('signup')}
        onLoginSuccess={() => setActiveTab('dashboard')}
      />
    );
  }

  // Navigation & Workspace Handlers
  const handleSelectMeeting = (id) => {
    setSelectedMeetingId(id);
    setActiveTab('meeting-detail');
  };

  const handleUploadSuccess = (newMeeting) => {
    setMeetings((prev) => [newMeeting, ...prev]);
    setSelectedMeetingId(newMeeting.id);
    setActiveTab('meeting-detail');
  };

  const handleTaskUpdate = (taskId, updateData) => {
    setTasks((prev) =>
      prev.map((t) => (t.id === taskId ? { ...t, ...updateData } : t))
    );
  };

  const handleSaveVerifiedTask = async (updatedTask) => {
    try {
      await taskService.updateTask(updatedTask.id, updatedTask);
      handleTaskUpdate(updatedTask.id, updatedTask);
    } catch (err) {
      console.error('Error saving verified task:', err);
    }
  };

  return (
    <div className="flex min-h-screen bg-background text-slate-100 selection:bg-brand-purple/30 selection:text-brand-glow">
      {/* Persistent SaaS Sidebar Navigation */}
      <Sidebar
        activeTab={activeTab === 'meeting-detail' ? 'meetings' : activeTab}
        onTabChange={(tab) => {
          setActiveTab(tab);
        }}
      />

      {/* Main Workspace Frame */}
      <div className="flex-1 flex flex-col min-w-0">
        <Navbar
          systemHealth={systemHealth}
          onNewMeeting={() => setActiveTab('upload')}
          onToggleAssistant={() => setIsAssistantDrawerOpen(true)}
        />

        <main className="flex-1 p-6 lg:p-8 max-w-7xl mx-auto w-full">
          {dataLoading ? (
            <div className="h-96 flex flex-col items-center justify-center gap-3">
              <div className="w-8 h-8 border-2 border-brand-purple border-t-transparent rounded-full animate-spin" />
              <p className="text-xs text-slate-400 font-mono">Synchronizing Workspace Intelligence...</p>
            </div>
          ) : (
            <>
              {activeTab === 'dashboard' && (
                <DashboardPreview
                  meetings={meetings}
                  tasks={tasks}
                  decisions={decisions}
                  links={links}
                  onSelectMeeting={handleSelectMeeting}
                  onVerifyTask={(task) => setVerifyingTask(task)}
                />
              )}

              {activeTab === 'meetings' && (
                <MeetingsPage
                  meetings={meetings}
                  onSelectMeeting={handleSelectMeeting}
                  onNewMeeting={() => setActiveTab('upload')}
                />
              )}

              {activeTab === 'upload' && (
                <MeetingUploadPage
                  activeWorkspace={activeWorkspace}
                  onUploadSuccess={handleUploadSuccess}
                />
              )}

              {activeTab === 'meeting-detail' && (
                <MeetingDetailPage
                  meetingId={selectedMeetingId}
                  onBack={() => setActiveTab('meetings')}
                  onVerifyTask={(task) => setVerifyingTask(task)}
                />
              )}

              {activeTab === 'tasks' && (
                <TaskBoardPage
                  tasks={tasks}
                  onTaskUpdate={handleTaskUpdate}
                  onVerifyTask={(task) => setVerifyingTask(task)}
                />
              )}

              {activeTab === 'decisions' && (
                <DecisionTraceabilityPage
                  workspaceId={activeWorkspace?.id}
                  onNavigateMeeting={handleSelectMeeting}
                />
              )}

              {activeTab === 'assistant' && (
                <AssistantPage
                  workspaceId={activeWorkspace?.id}
                  onNavigateMeeting={handleSelectMeeting}
                />
              )}

              {activeTab === 'analytics' && (
                <AnalyticsPage workspaceId={activeWorkspace?.id} />
              )}
            </>
          )}
        </main>
      </div>

      {/* Task Verification Modal */}
      <TaskVerificationModal
        isOpen={Boolean(verifyingTask)}
        onClose={() => setVerifyingTask(null)}
        task={verifyingTask}
        onSave={handleSaveVerifiedTask}
      />

      {/* Slide-out Global Assistant Drawer */}
      <AssistantDrawer
        workspaceId={activeWorkspace?.id}
        isOpen={isAssistantDrawerOpen}
        onClose={() => setIsAssistantDrawerOpen(false)}
        onNavigateMeeting={handleSelectMeeting}
      />
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}
