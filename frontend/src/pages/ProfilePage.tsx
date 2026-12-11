import { useState } from 'react';

import { Button, ErrorNote, Field, Input, PageHeader, Panel } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { api, errorMessage } from '../services/api';

export default function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [pin, setPin] = useState('');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  return (
    <div className="max-w-xl">
      <PageHeader title="My account" />
      <Panel>
        <p className="font-semibold">{user?.full_name}</p>
        <p className="text-muted">
          {user?.email}, {user?.role === 'admin' ? 'owner / admin' : 'front desk staff'}
        </p>
      </Panel>
      <Panel title="Change password and PIN" className="mt-6">
        <form
          className="space-y-4"
          onSubmit={async (e) => {
            e.preventDefault();
            setMsg('');
            setError('');
            try {
              await api.post('/auth/change-password', { current_password: current, new_password: next, new_pin: pin || null });
              await refreshUser();
              setCurrent('');
              setNext('');
              setPin('');
              setMsg(pin ? 'Password and PIN changed.' : 'Password changed.');
            } catch (err) {
              setError(errorMessage(err));
            }
          }}
        >
          <Field label="Current password">
            {(id) => <Input id={id} type="password" required value={current} onChange={(e) => setCurrent(e.target.value)} autoComplete="current-password" />}
          </Field>
          <Field label="New password" hint="At least 8 characters.">
            {(id) => <Input id={id} type="password" required minLength={8} value={next} onChange={(e) => setNext(e.target.value)} autoComplete="new-password" />}
          </Field>
          <Field label="New PIN (optional)" hint="4 to 6 digits for unlocking from the entrance screen.">
            {(id) => <Input id={id} inputMode="numeric" value={pin} onChange={(e) => setPin(e.target.value.replace(/\D/g, '').slice(0, 6))} autoComplete="off" />}
          </Field>
          <ErrorNote message={error} />
          {msg && <p className="font-semibold text-st-active" role="status">{msg}</p>}
          <Button type="submit">Change password</Button>
        </form>
      </Panel>
    </div>
  );
}
