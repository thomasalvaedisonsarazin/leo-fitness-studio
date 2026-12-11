import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router-dom';

import { Button, ErrorNote, Field, Input, PageHeader, Panel, Select } from '../components/ui';
import { inr, todayLocal } from '../lib/format';
import { api, errorMessage } from '../services/api';
import type { Member, MemberState, Plan } from '../types';

interface FormState {
  member_code: string;
  full_name: string;
  phone: string;
  email: string;
  gender: '' | 'male' | 'female' | 'other';
  date_of_birth: string;
  notes: string;
  biometric_user_id: string;
  status: MemberState;
  plan_id: string;
  start_date: string;
  amount_paid_inr: string;
  payment_note: string;
}

const EMPTY: FormState = {
  member_code: '',
  full_name: '',
  phone: '',
  email: '',
  gender: '',
  date_of_birth: '',
  notes: '',
  biometric_user_id: '',
  status: 'active',
  plan_id: '',
  start_date: todayLocal(),
  amount_paid_inr: '',
  payment_note: '',
};

function fromMember(member: Member): FormState {
  return {
    ...EMPTY,
    member_code: member.member_code,
    full_name: member.full_name,
    phone: member.phone,
    email: member.email ?? '',
    gender: member.gender ?? '',
    date_of_birth: member.date_of_birth ?? '',
    notes: member.notes ?? '',
    biometric_user_id: member.biometric_user_id ?? '',
    status: member.status,
  };
}

/** Loads the member (when editing), then opens the form already filled in. */
export default function MemberFormPage() {
  const { id } = useParams();
  const { data: member, isLoading } = useQuery({
    queryKey: ['member', id],
    queryFn: async () => (await api.get<Member>(`/api/members/${id}`)).data,
    enabled: Boolean(id),
  });
  if (id && (isLoading || !member)) return <p className="text-muted">Loading…</p>;
  return <MemberForm key={id ?? 'new'} id={id} member={member} />;
}

function MemberForm({ id, member }: { id?: string; member?: Member }) {
  const editing = Boolean(id);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [form, setForm] = useState<FormState>(() => (member ? fromMember(member) : EMPTY));
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const { data: plans } = useQuery({
    queryKey: ['plans'],
    queryFn: async () => (await api.get<Plan[]>('/api/plans')).data,
  });

  const set = <K extends keyof FormState>(k: K, v: FormState[K]) => setForm((f) => ({ ...f, [k]: v }));
  const activePlans = plans?.filter((p) => p.is_active) ?? [];

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    const base = {
      member_code: form.member_code.trim() || null,
      full_name: form.full_name.trim(),
      phone: form.phone.trim(),
      email: form.email.trim() || null,
      gender: form.gender || null,
      date_of_birth: form.date_of_birth || null,
      notes: form.notes.trim() || null,
      biometric_user_id: form.biometric_user_id.trim() || null,
    };
    try {
      let saved: Member;
      if (editing) {
        saved = (await api.put<Member>(`/api/members/${id}`, { ...base, status: form.status })).data;
      } else {
        saved = (
          await api.post<Member>('/api/members', {
            ...base,
            plan_id: form.plan_id ? Number(form.plan_id) : null,
            start_date: form.plan_id ? form.start_date : null,
            amount_paid_inr: form.amount_paid_inr ? Number(form.amount_paid_inr) : null,
            payment_note: form.payment_note.trim() || null,
          })
        ).data;
      }
      await qc.invalidateQueries({ queryKey: ['members'] });
      await qc.invalidateQueries({ queryKey: ['member', String(saved.id)] });
      navigate(`/members/${saved.id}`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="max-w-3xl space-y-6">
      <PageHeader title={editing ? `Edit ${member?.full_name ?? 'member'}` : 'Add member'} />

      <Panel title="Member details">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Full name">
            {(fid) => <Input id={fid} required value={form.full_name} onChange={(e) => set('full_name', e.target.value)} />}
          </Field>
          <Field label="Phone">
            {(fid) => <Input id={fid} required inputMode="tel" value={form.phone} onChange={(e) => set('phone', e.target.value)} />}
          </Field>
          <Field label="Member ID" hint={editing ? 'What they type at the entrance.' : 'Leave empty to create the next number, like LEO0024.'}>
            {(fid) => (
              <Input id={fid} value={form.member_code} onChange={(e) => set('member_code', e.target.value.toUpperCase())} />
            )}
          </Field>
          <Field label="Email (optional)">
            {(fid) => <Input id={fid} type="email" value={form.email} onChange={(e) => set('email', e.target.value)} />}
          </Field>
          <Field label="Gender (optional)">
            {(fid) => (
              <Select id={fid} value={form.gender} onChange={(e) => set('gender', e.target.value as FormState['gender'])}>
                <option value="">Not given</option>
                <option value="female">Female</option>
                <option value="male">Male</option>
                <option value="other">Other</option>
              </Select>
            )}
          </Field>
          <Field label="Date of birth (optional)">
            {(fid) => <Input id={fid} type="date" value={form.date_of_birth} onChange={(e) => set('date_of_birth', e.target.value)} />}
          </Field>
          {editing && (
            <Field label="Membership" hint="On hold stops entry without losing the plan.">
              {(fid) => (
                <Select id={fid} value={form.status} onChange={(e) => set('status', e.target.value as MemberState)}>
                  <option value="active">Normal</option>
                  <option value="frozen">On hold</option>
                  <option value="inactive">Removed</option>
                </Select>
              )}
            </Field>
          )}
          <Field label="Fingerprint/face ID (optional)" hint="The user number on the door device. Used from Phase 2.">
            {(fid) => <Input id={fid} value={form.biometric_user_id} onChange={(e) => set('biometric_user_id', e.target.value)} />}
          </Field>
          <div className="sm:col-span-2">
            <Field label="Notes (optional)">
              {(fid) => (
                <textarea
                  id={fid}
                  rows={3}
                  value={form.notes}
                  onChange={(e) => set('notes', e.target.value)}
                  className="w-full rounded-lg border border-line px-3 py-2 focus:border-shield focus:outline-none"
                />
              )}
            </Field>
          </div>
        </div>
      </Panel>

      {!editing && (
        <Panel title="First plan">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Plan" hint="Choose none to add the plan later.">
              {(fid) => (
                <Select id={fid} value={form.plan_id} onChange={(e) => set('plan_id', e.target.value)}>
                  <option value="">No plan yet</option>
                  {activePlans.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.duration_days} days{p.price_inr ? `, ${inr(p.price_inr)}` : ''})
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            {form.plan_id && (
              <>
                <Field label="Starts on">
                  {(fid) => <Input id={fid} type="date" required value={form.start_date} onChange={(e) => set('start_date', e.target.value)} />}
                </Field>
                <Field label="Amount paid in ₹ (optional)">
                  {(fid) => (
                    <Input id={fid} type="number" min={0} inputMode="numeric" value={form.amount_paid_inr} onChange={(e) => set('amount_paid_inr', e.target.value)} />
                  )}
                </Field>
                <Field label="Payment note (optional)" hint="For example: cash, or the UPI reference.">
                  {(fid) => <Input id={fid} value={form.payment_note} onChange={(e) => set('payment_note', e.target.value)} />}
                </Field>
              </>
            )}
          </div>
        </Panel>
      )}

      <ErrorNote message={error} />
      <div className="flex gap-2">
        <Button type="submit" disabled={busy}>
          {busy ? 'Saving…' : editing ? 'Save changes' : 'Add member'}
        </Button>
        <Button variant="secondary" onClick={() => navigate(-1)}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
