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
