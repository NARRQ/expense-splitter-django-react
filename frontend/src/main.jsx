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
