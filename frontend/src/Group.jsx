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
