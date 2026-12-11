import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button, ErrorNote, Field, Input, Modal, PageHeader, Table } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { inr } from '../lib/format';
import { api, errorMessage } from '../services/api';
import type { Plan } from '../types';

function PlanModal({ plan, onClose }: { plan: Plan | null; onClose: () => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState(plan?.name ?? '');
  const [days, setDays] = useState(String(plan?.duration_days ?? 30));
  const [price, setPrice] = useState(plan?.price_inr != null ? String(plan.price_inr) : '');
  const [active, setActive] = useState(plan?.is_active ?? true);
  const [error, setError] = useState('');
  const save = useMutation({
    mutationFn: () => {
      const body = { name: name.trim(), duration_days: Number(days), price_inr: price ? Number(price) : null, is_active: active };
      return plan ? api.put(`/api/plans/${plan.id}`, body) : api.post('/api/plans', body);
    },
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['plans'] });
      onClose();
    },
    onError: (e) => setError(errorMessage(e)),
  });
  return (
    <Modal title={plan ? 'Edit plan' : 'Add plan'} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <Field label="Name">{(id) => <Input id={id} required value={name} onChange={(e) => setName(e.target.value)} />}</Field>
        <Field label="Length in days" hint="1 month = 30, 3 months = 90, 1 year = 365.">
          {(id) => <Input id={id} type="number" min={1} required value={days} onChange={(e) => setDays(e.target.value)} />}
        </Field>
        <Field label="Price in ₹ (optional)">
          {(id) => <Input id={id} type="number" min={0} value={price} onChange={(e) => setPrice(e.target.value)} />}
        </Field>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} className="h-4 w-4" />
          Offered to members
        </label>
        <ErrorNote message={error} />
        <Button type="submit" disabled={save.isPending}>
          {plan ? 'Save plan' : 'Add plan'}
        </Button>
      </form>
    </Modal>
  );
}

export default function PlansPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [editing, setEditing] = useState<Plan | 'new' | null>(null);
  const { data: plans } = useQuery({ queryKey: ['plans'], queryFn: async () => (await api.get<Plan[]>('/api/plans')).data });

  return (
    <div className="max-w-4xl">
      <PageHeader title="Plans">{isAdmin && <Button onClick={() => setEditing('new')}>Add plan</Button>}</PageHeader>
      <div className="rounded-xl border border-line bg-white">
        <Table head={['Plan', 'Length', 'Price', 'Offered', ...(isAdmin ? [''] : [])]}>
          {plans?.map((p) => (
            <tr key={p.id} className={p.is_active ? '' : 'text-muted'}>
              <td className="px-3 py-2.5 font-semibold">{p.name}</td>
              <td className="px-3 py-2.5 tabular-nums">{p.duration_days} days</td>
              <td className="px-3 py-2.5 tabular-nums">{inr(p.price_inr)}</td>
              <td className="px-3 py-2.5">{p.is_active ? 'Yes' : 'No'}</td>
              {isAdmin && (
                <td className="px-3 py-2.5 text-right">
                  <Button variant="ghost" onClick={() => setEditing(p)}>
                    Edit
                  </Button>
                </td>
              )}
            </tr>
          ))}
        </Table>
      </div>
      {!isAdmin && <p className="mt-3 text-muted">Only the owner can change plans and prices.</p>}
      {editing && <PlanModal plan={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />}
    </div>
  );
}
