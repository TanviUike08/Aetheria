import api from './api';

export const assistantService = {
  async queryAssistant(workspaceId, question, meetingId = null) {
    if (!workspaceId) {
      throw new Error('Workspace ID is required to query assistant.');
    }
    const res = await api.post('/assistant/query', {
      workspace_id: workspaceId,
      meeting_id: meetingId,
      question,
    });
    return res.data?.data;
  },

  async getDecisionTimeline(workspaceId) {
    if (!workspaceId) return { decisions: [], links: [] };
    const res = await api.get('/decisions/timeline', {
      params: { workspace_id: workspaceId },
    });
    return res.data?.data || { decisions: [], links: [] };
  },

  async updateDecision(decisionId, updateData) {
    const res = await api.patch(`/decisions/${decisionId}`, updateData);
    return res.data?.data;
  },

  async getAssistantHistory(workspaceId, limit = 50) {
    if (!workspaceId) return [];
    const res = await api.get('/assistant/history', {
      params: { workspace_id: workspaceId, limit },
    });
    return res.data?.data || [];
  },

  async clearAssistantHistory(workspaceId) {
    if (!workspaceId) return { cleared: true, cleared_count: 0 };
    const res = await api.delete('/assistant/history', {
      params: { workspace_id: workspaceId },
    });
    return res.data?.data;
  },
};
