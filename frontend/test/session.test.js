import assert from 'node:assert/strict';
import test from 'node:test';
import axios from 'axios';

test('dwa żądania ze starym JWT wspólnie odświeżają sesję', async () => {
  const storage = new Map();
  Object.defineProperty(globalThis, 'sessionStorage', { configurable: true, value: {
    getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value), removeItem: key => storage.delete(key),
  } });
  globalThis.window = new EventTarget();
  let refreshes = 0;
  axios.defaults.adapter = async config => {
    if (config.url === 'auth/login/') return { data: { access: 'old', refresh: 'token' } };
    if (config.url === 'auth/refresh/') { refreshes++; return { data: { access: 'fresh' } }; }
    if (config.headers.Authorization === 'Bearer old') throw Object.assign(new Error(), { config, response: { status: 401 } });
    assert.equal(config.headers.Authorization, 'Bearer fresh');
    return { data: [] };
  };
  const { default: api, login, logout, isLoggedIn } = await import('../src/api.js');
  await login({ username: 'test', password: 'test' });
  await Promise.all([api.get('groups/'), api.get('groups/1/balances/')]);
  assert.equal(refreshes, 1);
  assert.equal(isLoggedIn(), true);
  logout();
  assert.equal(isLoggedIn(), false);
});
