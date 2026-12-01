import api from './api';

export const meetingService = {
  async getWorkspaces() {
    const res = await api.get('/workspaces');
    return res.data?.data || [];
  },

  async createWorkspace(data) {
    const res = await api.post('/workspaces', data);
    return res.data?.data;
  },

  async getWorkspaceMembers(workspaceId) {
    if (!workspaceId) return [];
    const res = await api.get(`/workspaces/${workspaceId}/members`);
    return res.data?.data || [];
  },

  async inviteWorkspaceMember(workspaceId, payload) {
    const res = await api.post(`/workspaces/${workspaceId}/members`, payload);
    return res.data?.data;
  },

  async updateWorkspaceMemberRole(workspaceId, targetUserId, role) {
    const res = await api.patch(`/workspaces/${workspaceId}/members/${targetUserId}`, { role });
    return res.data?.data;
  },

  async removeWorkspaceMember(workspaceId, targetUserId) {
    const res = await api.delete(`/workspaces/${workspaceId}/members/${targetUserId}`);
    return res.data?.data;
  },

  async getMeetings(workspaceId) {
    if (!workspaceId) return [];
    const res = await api.get('/meetings', {
      params: { workspace_id: workspaceId },
    });
    return res.data?.data || [];
  },

  async getMeetingDetail(meetingId) {
    const res = await api.get(`/meetings/${meetingId}`);
    return res.data?.data;
  },

  async createMeeting(data) {
    const res = await api.post('/meetings', data);
    return res.data?.data;
  },

  async uploadMeeting(formData, onProgress) {
    const res = await api.post('/meetings/upload', formData, {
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
    return res.data?.data;
  },

  async getDashboardAnalytics(workspaceId) {
    if (!workspaceId) return null;
    const res = await api.get('/analytics/dashboard', {
      params: { workspace_id: workspaceId },
    });
    return res.data?.data;
  },

  async updateMeeting(meetingId, updateData) {
    const res = await api.patch(`/meetings/${meetingId}`, updateData);
    return res.data?.data;
  },

  async deleteMeeting(meetingId) {
    const res = await api.delete(`/meetings/${meetingId}`);
    return res.data?.data;
  },
};
