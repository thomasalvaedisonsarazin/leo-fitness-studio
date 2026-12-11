import type { Colour, StatusCode } from '../types';

const TZ = 'Asia/Kolkata';

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = iso.length === 10 ? new Date(`${iso}T00:00:00+05:30`) : new Date(iso);
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric', timeZone: TZ });
}

export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleTimeString('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
    timeZone: TZ,
  });
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  return `${fmtDate(iso)}, ${fmtTime(iso)}`;
}

export function minutesBetween(a: string, b: string | null): number | null {
  if (!b) return null;
  return Math.round((new Date(b).getTime() - new Date(a).getTime()) / 60000);
}

export function fmtDuration(mins: number | null): string {
  if (mins === null) return '—';
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return h ? `${h}h ${m}m` : `${m} min`;
}

/** Today's date in the gym's timezone, as YYYY-MM-DD. */
export function todayLocal(): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: TZ }).format(new Date());
}

export function daysLeftLabel(days: number | null): string {
  if (days === null) return 'No plan';
  if (days < 0) return `Ended ${-days} day${days === -1 ? '' : 's'} ago`;
  if (days === 0) return 'Ends today';
  return `${days} day${days === 1 ? '' : 's'} left`;
}

export const STATUS_LABEL: Record<StatusCode, string> = {
  ACTIVE: 'Active',
  DUE_SOON: 'Due soon',
  DUE_URGENT: 'Due very soon',
  EXPIRED: 'Expired',
  FROZEN: 'On hold',
  INACTIVE: 'Removed',
  NO_PLAN: 'No plan',
};

/** Tailwind classes per status colour: background + readable text. */
export const COLOUR_CLASS: Record<Colour, string> = {
  active: 'bg-st-active text-white',
  soon: 'bg-st-soon text-st-soon-ink',
  urgent: 'bg-st-urgent text-st-urgent-ink',
  denied: 'bg-st-denied text-white',
  checkout: 'bg-st-checkout text-white',
};

export function inr(amount: number | null): string {
  if (amount === null) return '—';
  return `₹${amount.toLocaleString('en-IN')}`;
}
