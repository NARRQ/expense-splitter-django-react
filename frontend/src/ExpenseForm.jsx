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
