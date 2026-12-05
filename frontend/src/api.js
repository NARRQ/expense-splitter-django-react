import axios from 'axios';

const api = axios.create({ baseURL: '/api/' });
const auth = axios.create({ baseURL: '/api/' });
let generation = 0;
let pendingRefresh = null;

function sessionChanged() {
  generation++;
  pendingRefresh = null;
  window.dispatchEvent(new Event('kwita-session'));
}

export function isLoggedIn() {
  return Boolean(sessionStorage.getItem('access') && sessionStorage.getItem('refresh'));
}

export function logout() {
  sessionStorage.removeItem('access');
  sessionStorage.removeItem('refresh');
  sessionChanged();
}

export async function login(credentials, signal) {
  const started = generation;
  const { data } = await auth.post('auth/login/', credentials, { signal });
  if (started !== generation || signal?.aborted) throw new Error('Sesja uległa zmianie.');
  sessionStorage.setItem('access', data.access);
  sessionStorage.setItem('refresh', data.refresh);
  sessionChanged();
}

function refresh(started, token) {
  if (!pendingRefresh) {
    pendingRefresh = auth.post('auth/refresh/', { refresh: token }).then(({ data }) => {
      if (started !== generation) throw new Error('Sesja uległa zmianie.');
      sessionStorage.setItem('access', data.access);
      if (data.refresh) sessionStorage.setItem('refresh', data.refresh);
    }).catch(error => {
      if (started === generation && [400, 401, 403].includes(error.response?.status)) logout();
      throw error;
    }).finally(() => {
      if (started === generation) pendingRefresh = null;
    });
  }
  return pendingRefresh;
}

api.interceptors.request.use(config => {
  if (config._retried && config._generation !== generation) throw new Error('Sesja uległa zmianie.');
  config._generation = generation;
  config._access = sessionStorage.getItem('access');
  if (config._access && !config.url?.startsWith('auth/')) config.headers.Authorization = `Bearer ${config._access}`;
  return config;
});

api.interceptors.response.use(response => response, async error => {
  const config = error.config;
  const token = sessionStorage.getItem('refresh');
  if (error.response?.status !== 401 || !config?._access || config._retried ||
      config.url?.startsWith('auth/') || config._generation !== generation || !token) throw error;
  config._retried = true;
  // A delayed 401 may arrive after another request has already refreshed the token.
  if (config._access === sessionStorage.getItem('access')) await refresh(config._generation, token);
  return api.request(config);
});

export function errorMessage(error, fallback = 'Nie udało się wykonać operacji. Spróbuj ponownie.') {
  const data = error?.response?.data;
  if (typeof data?.detail === 'string') return data.detail;
  if (data && typeof data === 'object') {
    const messages = Object.values(data).flat().filter(value => typeof value === 'string');
    if (messages.length) return messages.join(' ');
  }
  return fallback;
}

export default api;
