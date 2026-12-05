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
