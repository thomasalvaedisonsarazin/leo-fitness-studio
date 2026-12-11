import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import clsx from 'clsx';
import { Link } from 'react-router-dom';

import { Button, Empty, PageHeader, Panel, Table } from '../components/ui';
import { useClock } from '../hooks/useClock';
import { fmtDateTime, fmtTime } from '../lib/format';
import { api } from '../services/api';
import type { Dashboard, DueItem } from '../types';

function DueList({ items, tone }: { items: DueItem[]; tone: 'soon' | 'urgent' | 'denied' }) {
  if (items.length === 0) return <Empty>Nobody here right now.</Empty>;
  const chip = {
    soon: 'bg-st-soon text-st-soon-ink',
    urgent: 'bg-st-urgent text-st-urgent-ink',
    denied: 'bg-st-denied text-white',
  }[tone];
  return (
    <ul className="divide-y divide-line">
      {items.map((m) => (
        <li key={m.member_id} className="flex items-center justify-between gap-3 py-2.5">
          <div className="min-w-0">
            <Link to={`/members/${m.member_id}`} className="font-semibold hover:underline">
              {m.full_name}
            </Link>
            <p className="text-sm text-muted">
              {m.member_code}, <a href={`tel:${m.phone}`} className="hover:underline">{m.phone}</a>
            </p>
          </div>
          <span className={clsx('shrink-0 rounded-full px-2.5 py-0.5 text-sm font-semibold tabular-nums', chip)}>
            {m.days_left < 0 ? `ended ${-m.days_left}d ago` : m.days_left === 0 ? 'today' : `${m.days_left}d`}
          </span>
        </li>
      ))}
    </ul>
  );
}

export default function DashboardPage() {
  const qc = useQueryClient();
  const now = useClock(15_000);
  const { data, isLoading } = useQuery({
    queryKey: ['dashboard'],
    queryFn: async () => (await api.get<Dashboard>('/api/dashboard')).data,
    refetchInterval: 30_000,
  });
  const checkout = useMutation({
    mutationFn: (id: number) => api.post(`/api/visits/${id}/checkout`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dashboard'] }),
  });
  const clockOk = useMutation({
    mutationFn: () => api.post('/api/settings/clock-ok'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dashboard'] }),
  });

  if (isLoading || !data) return <p className="text-muted">Loading today…</p>;

  const confirmedToday =
    data.clock_confirmed_at &&
    new Date(data.clock_confirmed_at).toDateString() === new Date().toDateString();

  return (
    <div className="space-y-6">
      <PageHeader title="Today">
        <Link to="/members/new">
          <Button>Add member</Button>
        </Link>
      </PageHeader>

      {/* Clock: with no internet the laptop clock is the only source of time. */}
      <div
        className={clsx(
          'flex flex-wrap items-center justify-between gap-4 rounded-xl border px-5 py-4',
          data.clock_warning ? 'border-st-denied bg-st-denied/5' : 'border-line bg-white',
        )}
      >
        <div>
          <p className="text-sm text-muted">This laptop's date and time</p>
          <p className="font-display text-3xl font-semibold tabular-nums">{fmtDateTime(now.toISOString())}</p>
          {data.clock_warning && <p className="mt-1 font-semibold text-st-denied">{data.clock_warning}</p>}
        </div>
        {confirmedToday && !data.clock_warning ? (
          <p className="text-muted">Checked today at {fmtTime(data.clock_confirmed_at)}</p>
        ) : (
          <Button onClick={() => clockOk.mutate()} disabled={clockOk.isPending}>
            Date and time are correct
          </Button>
        )}
      </div>

      {data.usb_backup_overdue && (
        <div className="rounded-xl border border-st-urgent bg-st-urgent/10 px-5 py-4" role="status">
          <p className="font-semibold">
            {data.last_usb_backup_at
              ? `Last copy to a pen drive was on ${fmtDateTime(data.last_usb_backup_at)}.`
              : 'Member data has never been copied to a pen drive.'}
          </p>
          <p className="text-muted">
            If this laptop breaks, that copy is the only one left. Plug in the pen drive with the LEO-BACKUP folder, then
            use Settings, Back up now.
          </p>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        {[
          { n: data.inside_now.length, label: 'in the gym now' },
          { n: data.today_checkins, label: 'check-ins today' },
          { n: data.live_members, label: `live memberships of ${data.total_members}` },
        ].map((s) => (
          <div key={s.label} className="rounded-xl border border-line bg-white px-5 py-4">
            <p className="font-display text-5xl font-semibold tabular-nums">{s.n}</p>
            <p className="text-muted">{s.label}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <Panel title={`Ends within 7 days (${data.due_urgent.length})`} className="border-t-4 border-t-st-urgent">
          <DueList items={data.due_urgent} tone="urgent" />
        </Panel>
        <Panel title={`Ends in 8 to 15 days (${data.due_soon.length})`} className="border-t-4 border-t-st-soon">
          <DueList items={data.due_soon} tone="soon" />
        </Panel>
        <Panel title={`Ended in the last 30 days (${data.expired_recent.length})`} className="border-t-4 border-t-st-denied">
          <DueList items={data.expired_recent} tone="denied" />
        </Panel>
      </div>

      <Panel title="In the gym now">
        {data.inside_now.length === 0 ? (
          <Empty>Nobody is checked in.</Empty>
        ) : (
          <Table head={['Member', 'Checked in', '']}>
            {data.inside_now.map((v) => (
              <tr key={v.id}>
                <td className="px-3 py-2">
                  <Link to={`/members/${v.member_id}`} className="font-semibold hover:underline">
                    {v.member_name}
                  </Link>{' '}
                  <span className="text-muted">{v.member_code}</span>
                </td>
                <td className="px-3 py-2 tabular-nums">{fmtTime(v.check_in_at)}</td>
                <td className="px-3 py-2 text-right">
                  <Button variant="secondary" onClick={() => checkout.mutate(v.id)} disabled={checkout.isPending}>
                    Check out
                  </Button>
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Panel>

      <Panel title="Turned away today">
        {data.denied_today.length === 0 ? (
          <Empty>No one was turned away today.</Empty>
        ) : (
          <Table head={['Time', 'ID typed', 'Member', 'Reason']}>
            {data.denied_today.map((a) => (
              <tr key={a.id}>
                <td className="px-3 py-2 tabular-nums">{fmtTime(a.created_at)}</td>
                <td className="px-3 py-2 font-mono">{a.member_code_entered}</td>
                <td className="px-3 py-2">{a.member_name ?? <span className="text-muted">Unknown ID</span>}</td>
                <td className="px-3 py-2">{REASON[a.reason] ?? a.reason}</td>
              </tr>
            ))}
          </Table>
        )}
      </Panel>
    </div>
  );
}

const REASON: Record<string, string> = {
  NOT_FOUND: 'ID not found',
  EXPIRED: 'Membership ended',
  FROZEN: 'On hold',
  INACTIVE: 'Removed member',
  NO_PLAN: 'No plan',
};
