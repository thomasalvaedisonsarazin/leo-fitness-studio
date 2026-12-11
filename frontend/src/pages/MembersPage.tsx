import { keepPreviousData, useQuery } from '@tanstack/react-query';
import clsx from 'clsx';
import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { Button, Empty, Input, PageHeader, StatusBadge, Table } from '../components/ui';
import { fmtDate } from '../lib/format';
import { api } from '../services/api';
import type { Member, Page } from '../types';

const FILTERS: { value: string; label: string }[] = [
  { value: '', label: 'All' },
  { value: 'LIVE', label: 'Live' },
  { value: 'DUE_URGENT', label: 'Ends within 7 days' },
  { value: 'DUE_SOON', label: 'Ends in 8–15 days' },
  { value: 'EXPIRED', label: 'Expired' },
  { value: 'FROZEN', label: 'On hold' },
  { value: 'NO_PLAN', label: 'No plan' },
  { value: 'INACTIVE', label: 'Removed' },
];

export default function MembersPage() {
  const [params, setParams] = useSearchParams();
  const status = params.get('status') ?? '';
  const [search, setSearch] = useState(params.get('q') ?? '');
  const page = Number(params.get('page') ?? '1');

  const { data, isFetching } = useQuery({
    queryKey: ['members', status, params.get('q') ?? '', page],
    queryFn: async () =>
      (
        await api.get<Page<Member>>('/api/members', {
          params: { status, search: params.get('q') ?? '', page, page_size: 25 },
        })
      ).data,
    placeholderData: keepPreviousData,
  });

  const update = (next: Record<string, string>) => {
    const p = new URLSearchParams(params);
    Object.entries(next).forEach(([k, v]) => (v ? p.set(k, v) : p.delete(k)));
    if (!('page' in next)) p.delete('page');
    setParams(p);
  };

  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div>
      <PageHeader title="Members">
        <Link to="/members/new">
          <Button>Add member</Button>
        </Link>
      </PageHeader>

      <form
        className="mb-4 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          update({ q: search.trim() });
        }}
      >
        <Input
          type="search"
          placeholder="Search by name, member ID or phone"
          aria-label="Search members"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="max-w-md"
        />
        <Button type="submit" variant="secondary">
          Search
        </Button>
      </form>

      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Filter by membership status">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            type="button"
            aria-pressed={status === f.value}
            onClick={() => update({ status: f.value })}
            className={clsx(
              'rounded-full border px-3 py-1 text-sm font-semibold',
              status === f.value ? 'border-shield bg-shield text-white' : 'border-line bg-white hover:border-muted',
            )}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className={clsx('rounded-xl border border-line bg-white', isFetching && 'opacity-70')}>
        {data && data.items.length === 0 ? (
          <Empty>
            No members match. <Link to="/members/new" className="font-semibold underline">Add a member</Link>
          </Empty>
        ) : (
          <Table head={['Member ID', 'Name', 'Phone', 'Plan ends', 'Status']}>
            {data?.items.map((m) => (
              <tr key={m.id} className="hover:bg-paper">
                <td className="px-3 py-2.5 font-semibold tabular-nums">{m.member_code}</td>
                <td className="px-3 py-2.5">
                  <Link to={`/members/${m.id}`} className="font-semibold hover:underline">
                    {m.full_name}
                  </Link>
                </td>
                <td className="px-3 py-2.5 tabular-nums">{m.phone}</td>
                <td className="px-3 py-2.5 tabular-nums">{fmtDate(m.current_end_date)}</td>
                <td className="px-3 py-2.5">
                  <StatusBadge status={m.membership} />
                </td>
              </tr>
            ))}
          </Table>
        )}
      </div>

      {data && pages > 1 && (
        <div className="mt-4 flex items-center justify-between">
          <p className="text-muted">
            {data.total} members, page {page} of {pages}
          </p>
          <div className="flex gap-2">
            <Button variant="secondary" disabled={page <= 1} onClick={() => update({ page: String(page - 1) })}>
              Previous
            </Button>
            <Button variant="secondary" disabled={page >= pages} onClick={() => update({ page: String(page + 1) })}>
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
