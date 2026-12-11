import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';

import { Button, Empty, ErrorNote, Field, Input, Modal, PageHeader, Panel, Select, StatusBadge, Table } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { daysLeftLabel, fmtDate, fmtDateTime, fmtDuration, fmtTime, inr, minutesBetween } from '../lib/format';
import { api, errorMessage } from '../services/api';
import type { MemberDetail, Plan } from '../types';

function addDays(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

function RenewModal({ member, onClose }: { member: MemberDetail; onClose: () => void }) {
  const qc = useQueryClient();
  const { data: plans } = useQuery({
    queryKey: ['plans'],
    queryFn: async () => (await api.get<Plan[]>('/api/plans')).data,
  });
  const [planId, setPlanId] = useState('');
  const [amount, setAmount] = useState('');
  const [note, setNote] = useState('');
  const [error, setError] = useState('');
  const active = plans?.filter((p) => p.is_active) ?? [];
  const plan = active.find((p) => String(p.id) === planId);

  // Same rule as the server: continue from the current end date, or start today.
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(new Date());
  const start =
    member.current_end_date && member.current_end_date >= today ? addDays(member.current_end_date, 1) : today;

  const renew = useMutation({
    mutationFn: () =>
      api.post(`/api/members/${member.id}/renew`, {
        plan_id: Number(planId),
        amount_paid_inr: amount ? Number(amount) : null,
        payment_note: note.trim() || null,
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['member', String(member.id)] });
      await qc.invalidateQueries({ queryKey: ['members'] });
      await qc.invalidateQueries({ queryKey: ['dashboard'] });
      onClose();
    },
    onError: (e) => setError(errorMessage(e)),
  });

  return (
    <Modal title={`Renew ${member.full_name}`} onClose={onClose}>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (planId) renew.mutate();
        }}
      >
        <Field label="Plan">
          {(id) => (
            <Select id={id} required value={planId} onChange={(e) => setPlanId(e.target.value)}>
              <option value="">Choose a plan</option>
              {active.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.duration_days} days{p.price_inr ? `, ${inr(p.price_inr)}` : ''})
                </option>
              ))}
            </Select>
          )}
        </Field>
        {plan && (
          <p className="rounded-lg bg-paper px-4 py-3">
            New dates: <strong>{fmtDate(start)}</strong> to <strong>{fmtDate(addDays(start, plan.duration_days - 1))}</strong>
            {start !== today && <span className="block text-sm text-muted">Continues from the current plan, so no days are lost.</span>}
          </p>
        )}
        <Field label="Amount paid in ₹ (optional)">
          {(id) => (
            <Input
              id={id}
              type="number"
              min={0}
              value={amount}
              placeholder={plan?.price_inr ? String(plan.price_inr) : ''}
              onChange={(e) => setAmount(e.target.value)}
            />
          )}
        </Field>
        <Field label="Payment note (optional)">
          {(id) => <Input id={id} value={note} placeholder="Cash, or UPI reference" onChange={(e) => setNote(e.target.value)} />}
        </Field>
        <ErrorNote message={error} />
        <div className="flex gap-2">
          <Button type="submit" disabled={!planId || renew.isPending}>
            {renew.isPending ? 'Renewing…' : 'Renew membership'}
          </Button>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
        </div>
      </form>
    </Modal>
  );
}

function MemberPhoto({ member }: { member: MemberDetail }) {
  const qc = useQueryClient();
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!member.has_photo) return;
    let revoke = '';
    api
      .get<Blob>(`/api/members/${member.id}/photo`, { responseType: 'blob', params: { v: member.created_at } })
      .then(({ data }) => {
        revoke = URL.createObjectURL(data);
        setUrl(revoke);
      })
      .catch(() => setUrl(null));
    return () => {
      if (revoke) URL.revokeObjectURL(revoke);
    };
  }, [member.id, member.has_photo, member.created_at]);

  const upload = async (file: File) => {
    setError('');
    const fd = new FormData();
    fd.append('file', file);
    try {
      await api.post(`/api/members/${member.id}/photo`, fd);
      const { data } = await api.get<Blob>(`/api/members/${member.id}/photo`, { responseType: 'blob' });
      setUrl(URL.createObjectURL(data));
      await qc.invalidateQueries({ queryKey: ['member', String(member.id)] });
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  return (
    <div className="flex flex-col items-center gap-2">
      <div className="flex h-32 w-32 items-center justify-center overflow-hidden rounded-full bg-paper font-display text-4xl text-muted">
        {url ? <img src={url} alt={member.full_name} className="h-full w-full object-cover" /> : member.full_name.slice(0, 1)}
      </div>
      <label className="cursor-pointer text-sm font-semibold text-shield underline">
        {member.has_photo ? 'Change photo' : 'Add photo'}
        <input
          type="file"
          accept="image/jpeg,image/png"
          className="sr-only"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void upload(f);
          }}
        />
      </label>
      {error && <p className="max-w-40 text-center text-sm text-st-denied">{error}</p>}
    </div>
  );
}

export default function MemberDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const qc = useQueryClient();
  const [renewing, setRenewing] = useState(false);
  const { data: m, isLoading, error } = useQuery({
    queryKey: ['member', id],
    queryFn: async () => (await api.get<MemberDetail>(`/api/members/${id}`)).data,
  });
  const removeMs = useMutation({
    mutationFn: (msId: number) => api.delete(`/api/memberships/${msId}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['member', id] }),
  });

  if (isLoading) return <p className="text-muted">Loading…</p>;
  if (error || !m) return <ErrorNote message={errorMessage(error, 'Member not found.')} />;

  return (
    <div className="space-y-6">
      <PageHeader title={m.full_name}>
        <Button onClick={() => setRenewing(true)}>Renew membership</Button>
        <Link to={`/members/${m.id}/edit`}>
          <Button variant="secondary">Edit details</Button>
        </Link>
      </PageHeader>

      <div className="flex flex-wrap items-center gap-8 rounded-xl border border-line bg-white p-6">
        <MemberPhoto member={m} />
        <dl className="grid flex-1 gap-x-10 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <dt className="text-sm text-muted">Member ID</dt>
            <dd className="text-3xl font-semibold tracking-wide">{m.member_code}</dd>
          </div>
          <div>
            <dt className="text-sm text-muted">Membership</dt>
            <dd className="mt-1">
              <StatusBadge status={m.membership} large />
            </dd>
          </div>
          <div>
            <dt className="text-sm text-muted">Plan ends</dt>
            <dd className="text-lg font-semibold">
              {fmtDate(m.current_end_date)}
              {m.membership && <span className="block text-sm font-normal text-muted">{daysLeftLabel(m.membership.days_left)}</span>}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-muted">Phone</dt>
            <dd>
              <a href={`tel:${m.phone}`} className="font-semibold hover:underline">
                {m.phone}
              </a>
            </dd>
          </div>
          {m.email && (
            <div>
              <dt className="text-sm text-muted">Email</dt>
              <dd>{m.email}</dd>
            </div>
          )}
          <div>
            <dt className="text-sm text-muted">Member since</dt>
            <dd>{fmtDate(m.created_at)}</dd>
          </div>
          {m.notes && (
            <div className="sm:col-span-2 lg:col-span-3">
              <dt className="text-sm text-muted">Notes</dt>
              <dd className="whitespace-pre-line">{m.notes}</dd>
            </div>
          )}
        </dl>
      </div>

      <Panel title="Plans and renewals">
        {m.memberships.length === 0 ? (
          <Empty>No plan yet. Use Renew membership to start one.</Empty>
        ) : (
          <Table head={['Plan', 'From', 'To', 'Paid', 'Note', 'Added', ...(user?.role === 'admin' ? [''] : [])]}>
            {m.memberships.map((ms) => (
              <tr key={ms.id}>
                <td className="px-3 py-2 font-semibold">{ms.plan_name}</td>
                <td className="px-3 py-2 tabular-nums">{fmtDate(ms.start_date)}</td>
                <td className="px-3 py-2 tabular-nums">{fmtDate(ms.end_date)}</td>
                <td className="px-3 py-2 tabular-nums">{inr(ms.amount_paid_inr)}</td>
                <td className="px-3 py-2">{ms.payment_note ?? ''}</td>
                <td className="px-3 py-2 text-sm text-muted">{fmtDateTime(ms.created_at)}</td>
                {user?.role === 'admin' && (
                  <td className="px-3 py-2 text-right">
                    <Button
                      variant="ghost"
                      className="text-st-denied"
                      onClick={() => {
                        if (window.confirm(`Remove the ${ms.plan_name} entry? Use this only to correct a mistake.`)) removeMs.mutate(ms.id);
                      }}
                    >
                      Remove
                    </Button>
                  </td>
                )}
              </tr>
            ))}
          </Table>
        )}
      </Panel>

      <Panel
        title="Recent visits"
        action={
          <Link to={`/attendance?member=${m.id}`} className="text-sm font-semibold underline">
            All visits
          </Link>
        }
      >
        {m.visits.length === 0 ? (
          <Empty>No visits yet.</Empty>
        ) : (
          <Table head={['Date', 'In', 'Out', 'Time spent']}>
            {m.visits.map((v) => (
              <tr key={v.id}>
                <td className="px-3 py-2">{fmtDate(v.check_in_at)}</td>
                <td className="px-3 py-2 tabular-nums">{fmtTime(v.check_in_at)}</td>
                <td className="px-3 py-2 tabular-nums">
                  {v.check_out_at ? fmtTime(v.check_out_at) : <span className="font-semibold text-st-active">In the gym</span>}
                  {v.check_out_source === 'auto' && <span className="ml-1 text-sm text-muted">(closed automatically)</span>}
                </td>
                <td className="px-3 py-2 tabular-nums">{fmtDuration(minutesBetween(v.check_in_at, v.check_out_at))}</td>
              </tr>
            ))}
          </Table>
        )}
      </Panel>

      {renewing && <RenewModal member={m} onClose={() => setRenewing(false)} />}
    </div>
  );
}
