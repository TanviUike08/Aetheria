import api from './api';

export const taskService = {
  async getTasks(workspaceId, status = null) {
    if (workspaceId) {
      try {
        const res = await api.get('/tasks', {
          params: { workspace_id: workspaceId, ...(status ? { status } : {}) },
        });
        return res.data.data;
      } catch (e) {
        console.warn('Real tasks endpoint unavailable, falling back to demo store');
      }
    }
    const fallback = await api.get('/demo/tasks', {
      params: status ? { status } : {},
    });
    return fallback.data.data;
  },

  async updateTask(taskId, updateData) {
    try {
      const res = await api.patch(`/tasks/${taskId}`, updateData);
      return res.data.data;
    } catch (e) {
      console.warn('Real task update unavailable, updating via demo endpoint:', e.message);
      const fallback = await api.patch(`/demo/tasks/${taskId}`, updateData);
      return fallback.data.data;
    }
  },
};
