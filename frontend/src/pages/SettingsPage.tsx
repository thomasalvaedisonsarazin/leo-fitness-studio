import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type ChangeEvent } from 'react';

import { Button, ErrorNote, Field, Input, PageHeader, Panel, Table } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { fmtDateTime } from '../lib/format';
import { api, errorMessage } from '../services/api';
import type { GymSettings, KioskDevice } from '../types';

type Editable = Omit<GymSettings, 'clock_confirmed_at' | 'last_backup_at' | 'last_usb_backup_at'>;

function editable(s: GymSettings): Editable {
  return {
    gym_name: s.gym_name,
    soon_days: s.soon_days,
    urgent_days: s.urgent_days,
    auto_checkout_time: s.auto_checkout_time,
    duplicate_window_seconds: s.duplicate_window_seconds,
    popup_seconds: s.popup_seconds,
    member_code_prefix: s.member_code_prefix,
    staff_idle_lock_minutes: s.staff_idle_lock_minutes,
  };
}

export default function SettingsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const qc = useQueryClient();
  const { data: s } = useQuery({ queryKey: ['settings'], queryFn: async () => (await api.get<GymSettings>('/api/settings')).data });
  // Unsaved edits sit on top of the saved settings; saving clears them.
  const [edits, setEdits] = useState<Partial<Editable>>({});
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');
  const form: Editable | null = s ? { ...editable(s), ...edits } : null;
  const setForm = (next: Editable) => setEdits(next);

  const save = useMutation({
    mutationFn: (body: Editable) => api.put('/api/settings', body),
    onSuccess: async () => {
      setMsg('Settings saved.');
      setError('');
      await qc.invalidateQueries({ queryKey: ['settings'] });
      setEdits({});
    },
    onError: (e) => setError(errorMessage(e)),
  });

  const backup = useMutation({
    mutationFn: async () => (await api.post<{ file: string; usb: string[] }>('/api/backup/run')).data,
    onSuccess: async (r) => {
      setMsg(r.usb.length ? `Backed up, and copied to the pen drive (${r.usb.join(', ')}).` : 'Backed up on this laptop. No pen drive with a LEO-BACKUP folder was found.');
      await qc.invalidateQueries({ queryKey: ['settings'] });
    },
    onError: (e) => setError(errorMessage(e)),
  });

  const { data: devices } = useQuery({
    queryKey: ['kiosk-devices'],
    queryFn: async () => (await api.get<KioskDevice[]>('/api/kiosk-devices')).data,
    enabled: isAdmin,
  });
  const revoke = useMutation({
    mutationFn: (id: number) => api.delete(`/api/kiosk-devices/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['kiosk-devices'] }),
  });

  const downloadBackup = async () => {
    try {
      const res = await api.get<Blob>('/api/backup/download', { responseType: 'blob' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(res.data);
      a.download = `leo-backup-${new Date().toISOString().slice(0, 10)}.db`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  if (!form || !s) return <p className="text-muted">Loadingâ€¦</p>;
  const num = (k: keyof Editable) => (e: ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: Number(e.target.value) });

  return (
    <div className="max-w-4xl space-y-6">
      <PageHeader title="Settings" />
      {msg && <p className="rounded-lg bg-st-active/10 px-4 py-2 font-semibold text-st-active" role="status">{msg}</p>}
      <ErrorNote message={error} />

      <Panel title="Gym and reminders">
        <form
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault();
            setMsg('');
            save.mutate(form);
          }}
        >
          <fieldset disabled={!isAdmin} className="contents">
            <Field label="Gym name" hint="Shown on the entrance screen.">
              {(id) => <Input id={id} value={form.gym_name} onChange={(e) => setForm({ ...form, gym_name: e.target.value })} />}
            </Field>
            <Field label="Member ID prefix" hint="New IDs look like LEO0024.">
              {(id) => <Input id={id} value={form.member_code_prefix} onChange={(e) => setForm({ ...form, member_code_prefix: e.target.value.toUpperCase() })} />}
            </Field>
            <Field label="Light orange reminder from (days left)">
              {(id) => <Input id={id} type="number" min={1} value={form.soon_days} onChange={num('soon_days')} />}
            </Field>
            <Field label="Bright orange reminder from (days left)">
              {(id) => <Input id={id} type="number" min={0} value={form.urgent_days} onChange={num('urgent_days')} />}
            </Field>
            <Field label="Automatic check-out time" hint="Anyone still checked in is checked out at this time.">
              {(id) => <Input id={id} type="time" value={form.auto_checkout_time} onChange={(e) => setForm({ ...form, auto_checkout_time: e.target.value })} />}
            </Field>
            <Field label="Welcome message shows for (seconds)">
              {(id) => <Input id={id} type="number" min={2} max={30} value={form.popup_seconds} onChange={num('popup_seconds')} />}
            </Field>
            <Field label="Ignore a repeat entry within (seconds)" hint="Stops a double tap from checking someone out.">
              {(id) => <Input id={id} type="number" min={0} value={form.duplicate_window_seconds} onChange={num('duplicate_window_seconds')} />}
            </Field>
            <Field label="Lock staff pages after (minutes idle)">
              {(id) => <Input id={id} type="number" min={1} value={form.staff_idle_lock_minutes} onChange={num('staff_idle_lock_minutes')} />}
            </Field>
            {isAdmin && (
              <div className="sm:col-span-2">
                <Button type="submit" disabled={save.isPending}>
                  Save settings
                </Button>
              </div>
            )}
          </fieldset>
          {!isAdmin && <p className="text-muted sm:col-span-2">Only the owner can change these.</p>}
        </form>
      </Panel>

      {isAdmin && (
        <Panel title="Backups">
          <p>
            A backup is saved on this laptop every night at 10 PM. When a pen drive with a folder named{' '}
            <strong>LEO-BACKUP</strong> is plugged in, the backup is copied to it too.
          </p>
          <dl className="mt-4 grid gap-2 sm:grid-cols-2">
            <div>
              <dt className="text-sm text-muted">Last backup on this laptop</dt>
              <dd className="font-semibold">{fmtDateTime(s.last_backup_at)}</dd>
            </div>
            <div>
              <dt className="text-sm text-muted">Last copy to a pen drive</dt>
              <dd className="font-semibold">{fmtDateTime(s.last_usb_backup_at)}</dd>
            </div>
          </dl>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button onClick={() => { setMsg(''); backup.mutate(); }} disabled={backup.isPending}>
              {backup.isPending ? 'Backing upâ€¦' : 'Back up now'}
            </Button>
            <Button variant="secondary" onClick={() => void downloadBackup()}>
              Download a backup file
            </Button>
          </div>
        </Panel>
      )}

      {isAdmin && (
        <Panel title="Entrance screens">
          <p className="mb-3 text-muted">Browsers set up as the entrance screen. Remove one to stop it checking members in.</p>
          <Table head={['Name', 'Set up', 'Last used', '']}>
            {devices?.map((d) => (
              <tr key={d.id} className={d.is_active ? '' : 'text-muted'}>
                <td className="px-3 py-2 font-semibold">{d.name}</td>
                <td className="px-3 py-2">{fmtDateTime(d.created_at)}</td>
                <td className="px-3 py-2">{fmtDateTime(d.last_seen_at)}</td>
                <td className="px-3 py-2 text-right">
                  {d.is_active ? (
                    <Button variant="ghost" className="text-st-denied" onClick={() => revoke.mutate(d.id)}>
                      Remove
                    </Button>
                  ) : (
                    'Removed'
                  )}
                </td>
              </tr>
            ))}
          </Table>
        </Panel>
      )}
    </div>
  );
}
