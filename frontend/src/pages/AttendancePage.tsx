import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { Button, Empty, ErrorNote, Field, Input, PageHeader, Table } from '../components/ui';
import { fmtDate, fmtDuration, fmtTime, minutesBetween, todayLocal } from '../lib/format';
import { api, errorMessage } from '../services/api';
import type { Page, Visit } from '../types';

const SOURCE: Record<string, string> = { kiosk: 'Entrance', staff: 'Staff', auto: 'Automatic (9 PM)', biometric: 'Door' };

export default function AttendancePage() {
  const [params] = useSearchParams();
  const memberId = params.get('member');
  const today = todayLocal();
  const [from, setFrom] = useState(today);
  const [to, setTo] = useState(today);
  const [page, setPage] = useState(1);
  const [exportError, setExportError] = useState('');

  const query = { from, to, member_id: memberId ?? undefined };
  const { data, error } = useQuery({
    queryKey: ['visits', from, to, memberId, page],
    queryFn: async () => (await api.get<Page<Visit>>('/api/visits', { params: { ...query, page, page_size: 50 } })).data,
    placeholderData: keepPreviousData,
  });

  const download = async () => {
    setExportError('');
    try {
      const res = await api.get<Blob>('/api/visits/export.csv', { params: query, responseType: 'blob' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(res.data);
      a.download = `attendance_${from}_to_${to}.csv`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      setExportError(errorMessage(e));
    }
  };

  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div>
      <PageHeader title="Attendance">
        <Button variant="secondary" onClick={() => void download()}>
          Download for Excel
        </Button>
      </PageHeader>

      {memberId && data?.items[0] && (
        <p className="mb-4">
          Showing visits for <strong>{data.items[0].member_name}</strong>.{' '}
          <Link to="/attendance" className="underline">
            Show everyone
          </Link>
        </p>
      )}

      <div className="mb-4 flex flex-wrap items-end gap-4">
        <Field label="From">
          {(id) => <Input id={id} type="date" value={from} max={to} onChange={(e) => { setFrom(e.target.value); setPage(1); }} />}
        </Field>
        <Field label="To">
          {(id) => <Input id={id} type="date" value={to} min={from} onChange={(e) => { setTo(e.target.value); setPage(1); }} />}
        </Field>
        <p className="pb-2 text-muted">{data ? `${data.total} visits` : ''}</p>
      </div>

      <ErrorNote message={exportError || (error ? errorMessage(error) : '')} />

      <div className="rounded-xl border border-line bg-white">
        {data && data.items.length === 0 ? (
          <Empty>No visits in these dates.</Empty>
        ) : (
          <Table head={['Date', 'Member', 'In', 'Out', 'Time spent', 'Checked out by']}>
            {data?.items.map((v) => (
              <tr key={v.id}>
                <td className="px-3 py-2 whitespace-nowrap">{fmtDate(v.check_in_at)}</td>
                <td className="px-3 py-2">
                  <Link to={`/members/${v.member_id}`} className="font-semibold hover:underline">
                    {v.member_name}
                  </Link>{' '}
                  <span className="text-muted">{v.member_code}</span>
                </td>
                <td className="px-3 py-2 tabular-nums">{fmtTime(v.check_in_at)}</td>
                <td className="px-3 py-2 tabular-nums">{v.check_out_at ? fmtTime(v.check_out_at) : 'In the gym'}</td>
                <td className="px-3 py-2 tabular-nums">{fmtDuration(minutesBetween(v.check_in_at, v.check_out_at))}</td>
                <td className="px-3 py-2 text-muted">{v.check_out_source ? SOURCE[v.check_out_source] ?? v.check_out_source : ''}</td>
              </tr>
            ))}
          </Table>
        )}
      </div>

      {pages > 1 && (
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </div>
      )}
    </div>
  );
}
