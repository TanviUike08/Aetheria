import api from './api';

export const meetingService = {
  async getWorkspaces() {
    try {
      const res = await api.get('/workspaces');
      if (res.data?.data && res.data.data.length > 0) {
        return res.data.data;
      }
    } catch (e) {
      console.warn('Real workspaces endpoint unavailable, falling back to demo store');
    }
    const fallback = await api.get('/demo/workspaces');
    return fallback.data.data;
  },

  async createWorkspace(data) {
    const res = await api.post('/workspaces', data);
    return res.data.data;
  },

  async getMeetings(workspaceId) {
    if (!workspaceId) return [];
    try {
      const res = await api.get('/meetings', {
        params: { workspace_id: workspaceId },
      });
      return res.data.data;
    } catch (e) {
      console.warn('Real meetings endpoint unavailable, falling back to demo store:', e.message);
      const fallback = await api.get('/demo/meetings', {
        params: { workspace_id: workspaceId },
      });
      return fallback.data.data;
    }
  },

  async getMeetingDetail(meetingId) {
    try {
      const res = await api.get(`/meetings/${meetingId}`);
      return res.data.data;
    } catch (e) {
      console.warn('Real meeting detail unavailable, falling back to demo store:', e.message);
      const fallback = await api.get(`/demo/meetings/${meetingId}`);
      return fallback.data.data;
    }
  },

  async createMeeting(data) {
    const res = await api.post('/meetings', data);
    return res.data.data;
  },

  async uploadMeeting(formData, onProgress) {
    // For upload in Phase 2/3, uses demo upload handler with validation
    const res = await api.post('/demo/meetings/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          onProgress(percent);
        }
      },
    });
    return res.data.data;
  },

  async getDashboardAnalytics(workspaceId) {
    const res = await api.get('/demo/analytics/dashboard', {
      params: { workspace_id: workspaceId },
    });
    return res.data.data;
  },
};
