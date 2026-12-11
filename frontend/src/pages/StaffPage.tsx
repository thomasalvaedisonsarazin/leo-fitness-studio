import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button, ErrorNote, Field, Input, Modal, PageHeader, Select, Table } from '../components/ui';
import { fmtDateTime } from '../lib/format';
import { api, errorMessage } from '../services/api';
import type { Role, User } from '../types';

function StaffModal({ staff, onClose }: { staff: User | null; onClose: () => void }) {
  const qc = useQueryClient();
  const [email, setEmail] = useState(staff?.email ?? '');
  const [name, setName] = useState(staff?.full_name ?? '');
  const [role, setRole] = useState<Role>(staff?.role ?? 'staff');
  const [password, setPassword] = useState('');
  const [pin, setPin] = useState('');
  const [active, setActive] = useState(staff?.is_active ?? true);
  const [error, setError] = useState('');

  const save = useMutation({
    mutationFn: async (): Promise<void> => {
      if (staff) {
        await api.put(`/api/users/${staff.id}`, { full_name: name, role, is_active: active, password: password || null, pin: pin || null });
      } else {
        await api.post('/api/users', { email, full_name: name, role, password, pin: pin || null });
      }
    },
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['users'] });
      onClose();
    },
    onError: (e) => setError(errorMessage(e)),
  });

  return (
    <Modal title={staff ? `Edit ${staff.full_name}` : 'Add staff member'} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        {!staff && (
          <Field label="Email">{(id) => <Input id={id} type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />}</Field>
        )}
        <Field label="Name">{(id) => <Input id={id} required value={name} onChange={(e) => setName(e.target.value)} />}</Field>
        <Field label="Role" hint="Owners can also change plans, settings and staff.">
          {(id) => (
            <Select id={id} value={role} onChange={(e) => setRole(e.target.value as Role)}>
              <option value="staff">Front desk staff</option>
              <option value="admin">Owner / admin</option>
            </Select>
          )}
        </Field>
        <Field label={staff ? 'New password (leave empty to keep)' : 'Password'} hint="At least 8 characters.">
          {(id) => <Input id={id} type="password" minLength={8} required={!staff} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />}
        </Field>
        <Field label={staff ? 'New PIN (leave empty to keep)' : 'PIN'} hint="4 to 6 digits, used to unlock the staff pages from the entrance screen. Each person needs a different PIN.">
          {(id) => (
            <Input id={id} inputMode="numeric" pattern="\d{4,6}" value={pin} onChange={(e) => setPin(e.target.value.replace(/\D/g, '').slice(0, 6))} autoComplete="off" />
          )}
        </Field>
        {staff && (
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} className="h-4 w-4" />
            Can log in
          </label>
        )}
        <ErrorNote message={error} />
        <Button type="submit" disabled={save.isPending}>
          {staff ? 'Save' : 'Add staff member'}
        </Button>
      </form>
    </Modal>
  );
}

export default function StaffPage() {
  const [editing, setEditing] = useState<User | 'new' | null>(null);
  const { data: users } = useQuery({ queryKey: ['users'], queryFn: async () => (await api.get<User[]>('/api/users')).data });
  return (
    <div className="max-w-4xl">
      <PageHeader title="Staff">
        <Button onClick={() => setEditing('new')}>Add staff member</Button>
      </PageHeader>
      <div className="rounded-xl border border-line bg-white">
        <Table head={['Name', 'Email', 'Role', 'PIN', 'Last login', '']}>
          {users?.map((u) => (
            <tr key={u.id} className={u.is_active ? '' : 'text-muted'}>
              <td className="px-3 py-2.5 font-semibold">{u.full_name}</td>
              <td className="px-3 py-2.5">{u.email}</td>
              <td className="px-3 py-2.5">{u.role === 'admin' ? 'Owner / admin' : 'Front desk'}{!u.is_active && ', disabled'}</td>
              <td className="px-3 py-2.5">{u.has_pin ? 'Set' : 'Not set'}</td>
              <td className="px-3 py-2.5">{fmtDateTime(u.last_login_at)}</td>
              <td className="px-3 py-2.5 text-right">
                <Button variant="ghost" onClick={() => setEditing(u)}>
                  Edit
                </Button>
              </td>
            </tr>
          ))}
        </Table>
      </div>
      {editing && <StaffModal staff={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />}
    </div>
  );
}
