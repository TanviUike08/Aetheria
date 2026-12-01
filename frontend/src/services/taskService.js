import api from './api';

export const taskService = {
  async getTasks(workspaceId, status = null) {
    if (!workspaceId) return [];
    const res = await api.get('/tasks', {
      params: { workspace_id: workspaceId, ...(status ? { status } : {}) },
    });
    return res.data?.data || [];
  },

  async updateTask(taskId, updateData) {
    const res = await api.patch(`/tasks/${taskId}`, updateData);
    return res.data?.data;
  },
};
