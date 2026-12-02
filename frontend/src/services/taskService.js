import api from './api';

export const taskService = {
  async getTasks(workspaceId, status = null, meetingId = null) {
    if (!workspaceId) return [];
    const params = { workspace_id: workspaceId };
    if (status) params.status = status;
    if (meetingId) params.meeting_id = meetingId;
    const res = await api.get('/tasks', { params });
    return res.data?.data || [];
  },

  async createTask(payload) {
    const res = await api.post('/tasks', payload);
    return res.data?.data;
  },

  async updateTask(taskId, updateData) {
    const res = await api.patch(`/tasks/${taskId}`, updateData);
    return res.data?.data;
  },

  async deleteTask(taskId) {
    const res = await api.delete(`/tasks/${taskId}`);
    return res.data?.data;
  },
};
