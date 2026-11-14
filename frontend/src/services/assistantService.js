import api from './api';

export const assistantService = {
  async queryAssistant(workspaceId, question, meetingId = null) {
    const res = await api.post('/demo/assistant/query', {
      workspace_id: workspaceId,
      meeting_id: meetingId,
      question,
    });
    return res.data.data;
  },

  async getDecisionTimeline(workspaceId) {
    if (workspaceId) {
      try {
        const res = await api.get('/decisions/timeline', {
          params: { workspace_id: workspaceId },
        });
        return res.data.data;
      } catch (e) {
        console.warn('Real decision timeline unavailable, falling back to demo store');
      }
    }
    const fallback = await api.get('/demo/decisions/timeline', {
      params: { workspace_id: workspaceId },
    });
    return fallback.data.data;
  },
};
