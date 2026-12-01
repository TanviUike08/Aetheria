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

  async forgotPassword(email) {
    const res = await api.post('/auth/forgot-password', { email });
    return res.data;
  },

  async resetPassword({ newPassword, accessToken, refreshToken, code, tokenHash }) {
    // Only attach Authorization header if accessToken is a valid 3-part JWT
    const isJwt = typeof accessToken === 'string' && accessToken.trim().split('.').length === 3;
    const headers = isJwt ? { Authorization: `Bearer ${accessToken.trim()}` } : {};

    const payload = {
      new_password: newPassword,
    };
    if (isJwt) {
      payload.access_token = accessToken.trim();
    }
    if (code) {
      payload.code = code.trim();
    }
    if (tokenHash) {
      payload.token_hash = tokenHash.trim();
    }
    if (refreshToken) {
      payload.refresh_token = refreshToken.trim();
    }

    const res = await api.post('/auth/reset-password', payload, { headers });
    return res.data;
  },
};
