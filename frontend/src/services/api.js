import axios from 'axios';

const api = axios.create({
  baseURL: '/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor: attaches Bearer token if an active session exists
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('auth_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Queue to hold pending requests while a refresh is in progress
let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

// Response interceptor: handles 401 errors mid-session with token refresh and loop prevention
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // Only attempt refresh on 401, when not already retried, and not for auth endpoints
    const isAuthEndpoint =
      originalRequest?.url?.includes('/auth/login') ||
      originalRequest?.url?.includes('/auth/refresh') ||
      originalRequest?.url?.includes('/auth/signup') ||
      originalRequest?.url?.includes('/auth/demo-login');

    if (
      error.response?.status === 401 &&
      !originalRequest?._retry &&
      !isAuthEndpoint
    ) {
      const refreshToken = localStorage.getItem('auth_refresh_token');

      // If no valid refresh token is available, clear session and reject
      if (!refreshToken || refreshToken === 'demo-token') {
        return Promise.reject(extractError(error));
      }

      if (isRefreshing) {
        // Queue the request until the active refresh completes
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            originalRequest.headers.Authorization = `Bearer ${token}`;
            return api(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const refreshResponse = await axios.post('/api/v1/auth/refresh', {
          refresh_token: refreshToken,
        });

        const authData = refreshResponse.data?.data;
        if (authData?.access_token) {
          localStorage.setItem('auth_token', authData.access_token);
          if (authData.refresh_token) {
            localStorage.setItem('auth_refresh_token', authData.refresh_token);
          }
          if (authData.user) {
            localStorage.setItem('auth_user', JSON.stringify(authData.user));
          }

          api.defaults.headers.common.Authorization = `Bearer ${authData.access_token}`;
          originalRequest.headers.Authorization = `Bearer ${authData.access_token}`;

          processQueue(null, authData.access_token);
          return api(originalRequest);
        }
        throw new Error('Refresh response missing access token');
      } catch (refreshErr) {
        processQueue(refreshErr, null);
        // Clean up expired session state
        localStorage.removeItem('auth_token');
        localStorage.removeItem('auth_refresh_token');
        localStorage.removeItem('auth_user');
        localStorage.removeItem('auth_workspace_id');
        window.dispatchEvent(new Event('auth:session_expired'));
        return Promise.reject(extractError(refreshErr));
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(extractError(error));
  }
);

function extractError(error) {
  const customMessage =
    error.response?.data?.detail ||
    error.response?.data?.message ||
    error.message ||
    'An unexpected error occurred';
  return new Error(customMessage);
}

export default api;
