import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button, Empty, ErrorNote, Field, Input, PageHeader, Panel, Select, Table } from '../components/ui';
import { fmtDateTime } from '../lib/format';
import { api, errorMessage } from '../services/api';
import type { AccessDevice } from '../types';

export default function DevicesPage() {
  const qc = useQueryClient();
  const { data: devices } = useQuery({ queryKey: ['devices'], queryFn: async () => (await api.get<AccessDevice[]>('/api/devices')).data });
  const [name, setName] = useState('');
  const [model, setModel] = useState('');
  const [address, setAddress] = useState('');
  const [direction, setDirection] = useState<AccessDevice['direction']>('both');
  const [error, setError] = useState('');

  const add = useMutation({
    mutationFn: () => api.post('/api/devices', { name, model: model || null, address: address || null, direction, vendor: 'mock' }),
    onSuccess: async () => {
      setName('');
      setModel('');
      setAddress('');
      await qc.invalidateQueries({ queryKey: ['devices'] });
    },
    onError: (e) => setError(errorMessage(e)),
  });

  return (
    <div className="max-w-4xl space-y-6">
      <PageHeader title="Door devices" />
      <div className="rounded-xl border border-gold bg-gold/10 px-5 py-4">
        <p className="font-semibold">Fingerprint and face doors come in Phase 2.</p>
        <p className="text-muted">
          The software is ready to open the door only for live members. Once you know the device make and model, it gets
          connected to this laptop by cable. No internet is needed. You can list the device here now.
        </p>
      </div>

      <Panel title="Devices">
        {devices && devices.length === 0 ? (
          <Empty>No door devices yet.</Empty>
        ) : (
          <Table head={['Name', 'Model', 'Connection', 'Used for', 'Last seen']}>
            {devices?.map((d) => (
              <tr key={d.id}>
                <td className="px-3 py-2 font-semibold">{d.name}</td>
                <td className="px-3 py-2">{d.model ?? '—'}</td>
                <td className="px-3 py-2">{d.address ?? '—'}</td>
                <td className="px-3 py-2">{{ in: 'Entry', out: 'Exit', both: 'Entry and exit' }[d.direction]}</td>
                <td className="px-3 py-2">{fmtDateTime(d.last_seen_at)}</td>
              </tr>
            ))}
          </Table>
        )}
      </Panel>

      <Panel title="Add a device">
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); setError(''); add.mutate(); }}>
          <Field label="Name">{(id) => <Input id={id} required placeholder="Main door" value={name} onChange={(e) => setName(e.target.value)} />}</Field>
          <Field label="Make and model (optional)">{(id) => <Input id={id} placeholder="e.g. eSSL or ZKTeco model" value={model} onChange={(e) => setModel(e.target.value)} />}</Field>
          <Field label="Connection (optional)" hint="The device's cable address, for example 192.168.1.201.">
            {(id) => <Input id={id} value={address} onChange={(e) => setAddress(e.target.value)} />}
          </Field>
          <Field label="Used for">
            {(id) => (
              <Select id={id} value={direction} onChange={(e) => setDirection(e.target.value as AccessDevice['direction'])}>
                <option value="both">Entry and exit</option>
                <option value="in">Entry only</option>
                <option value="out">Exit only</option>
              </Select>
            )}
          </Field>
          <div className="sm:col-span-2">
            <ErrorNote message={error} />
            <Button type="submit" disabled={add.isPending} className="mt-2">
              Add device
            </Button>
          </div>
        </form>
      </Panel>
    </div>
  );
}
