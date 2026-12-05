# Etap 4 — frontend Kwity

Plik generowany przez npm (pełna treść): [frontend/package-lock.json](frontend/package-lock.json).

## `frontend/index.html`

```html
<!doctype html>
<html lang="pl">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Kwita — wydatki grupowe</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
```

## `frontend/package.json`

```json
{"name":"kwita-frontend","private":true,"version":"0.1.0","type":"module","scripts":{"dev":"vite","build":"vite build","preview":"vite preview","test":"node --test"},"dependencies":{"axios":"^1.22.0","react":"^19.3.1","react-dom":"^19.3.1","react-router-dom":"^7.18.7"},"devDependencies":{"@vitejs/plugin-react":"^5.2.0","vite":"^7.3.8"}}```

## `frontend/vite.config.js`

```js
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } } },
});
```

## `frontend/src/Auth.jsx`

```jsx
import React, { useEffect, useRef, useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import api, { errorMessage, login } from './api';

function AuthForm({ register }) {
  const [destination, setDestination] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const request = useRef(null);
  useEffect(() => () => request.current?.abort(), []);

  async function submit(event) {
    event.preventDefault();
    if (request.current) return;
    const values = new FormData(event.currentTarget);
    const credentials = { username: values.get('username'), password: values.get('password') };
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setError('');
    try {
      if (register) {
        await api.post('auth/register/', credentials, { signal: controller.signal });
        setDestination('/login');
      } else {
        await login(credentials, controller.signal);
        setDestination('/groups');
      }
    } catch (err) {
      if (!controller.signal.aborted) setError(!register && err.response?.status === 401
        ? 'Nieprawidłowa nazwa użytkownika lub hasło.' : errorMessage(err));
    } finally {
      request.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  if (destination) return <Navigate to={destination} replace />;
  return (
    <section>
      <h1>{register ? 'Rejestracja' : 'Logowanie'}</h1>
      <form onSubmit={submit}>
        <label>Nazwa użytkownika <input name="username" autoComplete="username" required /></label>
        <label>Hasło <input name="password" type="password" autoComplete={register ? 'new-password' : 'current-password'} required /></label>
        {error && <p role="alert">{error}</p>}
        <button type="submit" disabled={busy}>{register ? 'Utwórz konto' : 'Zaloguj się'}</button>
      </form>
      <p>{register ? 'Masz już konto? ' : 'Nie masz konta? '}
        <Link to={register ? '/login' : '/register'}>{register ? 'Zaloguj się' : 'Zarejestruj się'}</Link>
      </p>
    </section>
  );
}

export default function Auth({ register = false }) {
  return <AuthForm key={register ? 'register' : 'login'} register={register} />;
}
```

## `frontend/src/ExpenseForm.jsx`

```jsx
import React, { useState } from 'react';
import { usePost } from './Groups.jsx';

function decimal(value) {
  const match = /^(\d{1,10})(?:[.,](\d{1,2}))?$/.exec(value.trim());
  return match && `${Number(match[1])}.${(match[2] || '').padEnd(2, '0')}`;
}
const cents = amount => BigInt(amount.replace('.', ''));

export default function ExpenseForm({ path, members, onSaved }) {
  const request = usePost(path);
  const [mode, setMode] = useState('equal');
  function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const amount = decimal(fields.get('amount'));
    if (!amount || cents(amount) === 0n) return request.setError('Podaj dodatnią kwotę z dokładnością do grosza.');
    const description = fields.get('description').trim();
    if (!description) return request.setError('Podaj opis wydatku.');
    const payload = { amount, description, date: fields.get('date'), payer: Number(fields.get('payer')), split_type: mode };
    if (mode === 'custom') {
      payload.splits = [];
      let sum = 0n;
      for (const member of members) {
        const value = fields.get(`share-${member.id}`).trim();
        if (!value) continue;
        const share = decimal(value);
        if (!share) return request.setError(`Nieprawidłowa kwota udziału: ${member.username}.`);
        payload.splits.push({ user: member.id, amount: share });
        sum += cents(share);
      }
      if (sum !== cents(amount)) return request.setError('Suma udziałów musi być równa kwocie wydatku.');
    }
    request.submit(payload, () => { form.reset(); setMode('equal'); onSaved(); });
  }
  return <form onSubmit={submit}><fieldset disabled={request.busy}><legend>Nowy wydatek</legend>
    <label>Opis <input name="description" required /></label>
    <label>Data <input name="date" type="date" required /></label>
    <label>Kwota <input name="amount" inputMode="decimal" required /></label>
    <label>Osoba płacąca <select name="payer" required>{members.map(m => <option key={m.id} value={m.id}>{m.username}</option>)}</select></label>
    <label>Podział <select value={mode} onChange={e => setMode(e.target.value)}><option value="equal">Po równo</option><option value="custom">Własne kwoty</option></select></label>
    {mode === 'custom' && <fieldset><legend>Udziały (pomiń osoby, których nie dotyczy wydatek)</legend>{members.map(m => <label key={m.id}>{m.username} <input inputMode="decimal" name={`share-${m.id}`} /></label>)}</fieldset>}
    <button>Dodaj wydatek</button>
  </fieldset>{request.error && <p role="alert">{request.error}</p>}</form>;
}
```

## `frontend/src/Group.jsx`

```jsx
import React from 'react';
import { Link, useParams } from 'react-router-dom';
import { Resource, usePost, useResource } from './Groups.jsx';
import ExpenseForm from './ExpenseForm.jsx';

function Detail({ group }) {
  const base = `groups/${group.id}/`;
  const expenses = useResource(`${base}expenses/`);
  const balances = useResource(`${base}balances/`);
  const add = usePost(`${base}members/`);
  const [members, setMembers] = React.useState(group.members);
  const name = id => members.find(m => m.id === id)?.username ?? `Użytkownik ${id}`;
  function addMember(e) {
    e.preventDefault();
    const form = e.currentTarget;
    const username = new FormData(form).get('username').trim();
    if (!username) return add.setError('Podaj nazwę użytkownika.');
    add.submit({ username }, member => {
      setMembers(current => current.some(m => m.id === member.id) ? current : [...current, member]);
      form.reset();
      balances.refresh();
    });
  }
  return <><h1>{group.name}</h1><h2>Członkowie</h2>
    <ul>{members.map(m => <li key={m.id}>{m.username}</li>)}</ul>
    <form onSubmit={addMember}><label>Nazwa użytkownika <input name="username" required disabled={add.busy} /></label> <button disabled={add.busy}>Dodaj członka</button></form>
    {add.error && <p role="alert">{add.error}</p>}
    <h2>Wydatki</h2>
    <Resource resource={expenses}>{data => {
      const rows = data.results ?? data;
      return rows.length ? <ul>{rows.map(e => <li key={e.id}>{e.date}: {e.description} — {e.amount} (płaci: {name(e.payer)})</li>)}</ul> : <p>Brak wydatków.</p>;
    }}</Resource>
    <ExpenseForm path={`${base}expenses/`} members={members} onSaved={() => { expenses.refresh(); balances.refresh(); }} />
    <h2>Salda i rozliczenia</h2>
    <Resource resource={balances}>{data => <><ul>{data.balances.map(b => <li key={b.user_id}>{name(b.user_id)}: {b.balance}</li>)}</ul>
      {data.settlements.length ? <ul>{data.settlements.map(s => <li key={`${s.from_user_id}-${s.to_user_id}`}>{name(s.from_user_id)} → {name(s.to_user_id)}: {s.amount}</li>)}</ul> : <p>Nie ma przelewów do wykonania.</p>}</>}</Resource>
  </>;
}

export default function Group() {
  const { id } = useParams();
  const groups = useResource('groups/');
  return <main><Link to="/groups">Moje grupy</Link><Resource resource={groups}>{data => {
    const group = (data.results ?? data).find(g => String(g.id) === id);
    return group ? <Detail key={id} group={group} /> : <p role="alert">Nie znaleziono grupy.</p>;
  }}</Resource></main>;
}
```

## `frontend/src/Groups.jsx`

```jsx
import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import api, { errorMessage } from './api.js';

export function useResource(path) {
  const [revision, refresh] = React.useReducer(n => n + 1, 0);
  const [result, setResult] = useState({});
  useEffect(() => {
    const controller = new AbortController();
    api.get(path, { signal: controller.signal }).then(({ data }) => {
      if (!controller.signal.aborted) setResult({ path, revision, data });
    }).catch(error => {
      if (!controller.signal.aborted) setResult({ path, revision, error: errorMessage(error) });
    });
    return () => controller.abort();
  }, [path, revision]);
  return { ...(result.path === path && result.revision === revision ? result : {}), refresh };
}

export function usePost(path) {
  const active = useRef(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => () => active.current?.abort(), []);
  async function submit(payload, onSuccess) {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setBusy(true);
    setError('');
    try {
      const { data } = await api.post(path, payload, { signal: controller.signal });
      if (!controller.signal.aborted) onSuccess(data);
    } catch (e) {
      if (!controller.signal.aborted) setError(errorMessage(e));
    } finally {
      active.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  return { submit, busy, error, setError };
}

export function Resource({ resource, children }) {
  if (resource.error) return <p role="alert">{resource.error} <button onClick={resource.refresh}>Spróbuj ponownie</button></p>;
  if (!resource.data) return <p role="status">Ładowanie…</p>;
  return children(resource.data);
}

export default function Groups() {
  const groups = useResource('groups/');
  const create = usePost('groups/');
  const navigate = useNavigate();
  function submit(e) {
    e.preventDefault();
    const name = new FormData(e.currentTarget).get('name').trim();
    if (!name) return create.setError('Podaj nazwę grupy.');
    create.submit({ name }, group => navigate(`/groups/${group.id}`));
  }
  return <main><h1>Moje grupy</h1>
    <Resource resource={groups}>{data => {
      const rows = data.results ?? data;
      return rows.length ? <ul>{rows.map(g => <li key={g.id}><Link to={`/groups/${g.id}`}>{g.name}</Link></li>)}</ul> : <p>Nie należysz jeszcze do żadnej grupy.</p>;
    }}</Resource>
    <h2>Nowa grupa</h2><form onSubmit={submit}><label>Nazwa grupy <input name="name" required /></label> <button disabled={create.busy}>Utwórz grupę</button></form>
    {create.error && <p role="alert">{create.error}</p>}
  </main>;
}
```

## `frontend/src/api.js`

```js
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
```

## `frontend/src/main.jsx`

```jsx
import { StrictMode, useSyncExternalStore } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom';
import { isLoggedIn, logout } from './api.js';
import Auth from './Auth.jsx';
import Group from './Group.jsx';
import Groups from './Groups.jsx';
import './style.css';

function subscribe(notify) {
  window.addEventListener('kwita-session', notify);
  return () => window.removeEventListener('kwita-session', notify);
}

function App() {
  const signedIn = useSyncExternalStore(subscribe, isLoggedIn);
  const home = <Navigate replace to={signedIn ? '/groups' : '/login'} />;
  return <>
    <header><Link to="/">Kwita</Link>{signedIn && <button onClick={logout}>Wyloguj się</button>}</header>
    <Routes>
      <Route path="/login" element={signedIn ? home : <Auth />} />
      <Route path="/register" element={signedIn ? home : <Auth register />} />
      <Route path="/groups" element={signedIn ? <Groups /> : home} />
      <Route path="/groups/:id" element={signedIn ? <Group /> : home} />
      <Route path="*" element={home} />
    </Routes>
  </>;
}

createRoot(document.getElementById('root')).render(<StrictMode><BrowserRouter><App /></BrowserRouter></StrictMode>);
```

## `frontend/src/style.css`

```css
:root { font: 1rem/1.5 system-ui, sans-serif; color: #183833; background: #f2f7f5; }
* { box-sizing: border-box; }
body { margin: 0 auto; max-width: 52rem; padding: 1rem; }
header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 1rem; }
header a { font-size: 1.6rem; font-weight: bold; text-decoration: none; }
a { color: #086052; }
main, section { background: white; border: 1px solid #d5e0dc; border-radius: .75rem; padding: clamp(1rem, 4vw, 2rem); }
h1 { margin-top: .5rem; } h2 { margin-top: 2rem; }
form, fieldset, label { display: grid; gap: .5rem; }
form { max-width: 32rem; gap: 1rem; }
fieldset { min-width: 0; border: 1px solid #bacdc7; }
input, select, button { font: inherit; border: 1px solid #79938b; border-radius: .35rem; padding: .5rem .75rem; }
button { width: fit-content; color: white; background: #086052; cursor: pointer; }
button:disabled { opacity: .6; cursor: wait; }
[role="alert"] { color: #9c231f; }
```

## `frontend/test/session.test.js`

```js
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
```
