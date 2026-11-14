import api from './api';

export const authService = {
  async signup(data) {
    const res = await api.post('/auth/signup', data);
    return res.data.data;
  },

  async login(data) {
    const res = await api.post('/auth/login', data);
    return res.data.data;
  },

  async demoLogin() {
    const res = await api.post('/auth/demo-login');
    return res.data.data;
  },

  async refreshToken(refreshToken) {
    const res = await api.post('/auth/refresh', { refresh_token: refreshToken });
    return res.data.data;
  },

  async logout() {
    try {
      await api.post('/auth/logout');
    } catch (e) {
      // Ignore API errors during logout; client-side cleanup will proceed
    }
  },

  async getMe() {
    const res = await api.get('/auth/me');
    return res.data.data;
  },
};
