import { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';

import logo from '../assets/logo.png';
import { Button, ErrorNote, Field, Input } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { errorMessage } from '../services/api';

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/dashboard" replace />;

  return (
    <div className="flex min-h-full items-center justify-center bg-shield p-4">
      <form
        className="w-full max-w-sm rounded-2xl bg-white p-8"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError('');
          try {
            await login(email, password);
            navigate('/dashboard');
          } catch (err) {
            setError(errorMessage(err));
          } finally {
            setBusy(false);
          }
        }}
      >
        <img src={logo} alt="Leo Fitness Studio" className="mx-auto h-24 w-auto" />
        <h1 className="mt-4 text-center font-display text-3xl font-semibold">Staff log in</h1>
        <div className="mt-6 space-y-4">
          <Field label="Email">
            {(id) => <Input id={id} type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />}
          </Field>
          <Field label="Password">
            {(id) => (
              <Input id={id} type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
            )}
          </Field>
          <ErrorNote message={error} />
          <Button type="submit" disabled={busy} className="w-full">
            {busy ? 'Logging in…' : 'Log in'}
          </Button>
          <Button variant="ghost" className="w-full" onClick={() => navigate('/kiosk')}>
            Back to entrance screen
          </Button>
        </div>
      </form>
    </div>
  );
}
