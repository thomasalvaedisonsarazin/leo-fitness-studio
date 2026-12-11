import { useQuery } from '@tanstack/react-query';
import clsx from 'clsx';
import { useCallback, useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';

import logo from '../assets/logo.png';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import type { DemoInfo, GymSettings } from '../types';

const NAV: { to: string; label: string; admin?: boolean }[] = [
  { to: '/dashboard', label: 'Today' },
  { to: '/members', label: 'Members' },
  { to: '/attendance', label: 'Attendance' },
  { to: '/plans', label: 'Plans' },
  { to: '/settings', label: 'Settings' },
  { to: '/staff', label: 'Staff', admin: true },
  { to: '/devices', label: 'Door devices', admin: true },
];

export function AppShell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  const { data: settings } = useQuery({
    queryKey: ['settings'],
    queryFn: async () => (await api.get<GymSettings>('/api/settings')).data,
  });
  const { data: demo } = useQuery({
    queryKey: ['demo'],
    queryFn: async () => (await api.get<DemoInfo>('/api/demo/info')).data,
    retry: false,
    staleTime: Infinity,
  });

  const lockToKiosk = useCallback(async () => {
    await logout();
    navigate('/kiosk');
  }, [logout, navigate]);

  // One laptop is both kiosk and staff desk: walk away and it locks back to the kiosk.
  const idleMinutes = settings?.staff_idle_lock_minutes ?? 5;
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => {
    const reset = () => {
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => void lockToKiosk(), idleMinutes * 60_000);
    };
    const events = ['mousemove', 'mousedown', 'keydown', 'touchstart', 'scroll'] as const;
    events.forEach((e) => window.addEventListener(e, reset, { passive: true }));
    reset();
    return () => {
      window.clearTimeout(timer.current);
      events.forEach((e) => window.removeEventListener(e, reset));
    };
  }, [idleMinutes, lockToKiosk]);

  const links = NAV.filter((n) => !n.admin || user?.role === 'admin');

  return (
    <div className="flex min-h-full flex-col">
      {demo && (
        <div className="bg-gold px-4 py-2 text-center text-sm font-medium text-shield">
          Demo version with sample members. Data resets every night. Try the{' '}
          <NavLink to="/kiosk" className="underline">
            entrance screen
          </NavLink>
          .
        </div>
      )}
      <div className="flex flex-1 flex-col md:flex-row">
        <aside className="bg-shield text-white md:sticky md:top-0 md:flex md:h-screen md:w-60 md:shrink-0 md:flex-col">
          <div className="flex items-center justify-between gap-3 p-4 md:block">
            <div className="flex items-center gap-3">
              <img src={logo} alt="" className="h-12 w-auto" />
              <div className="leading-tight">
                <p className="font-display text-lg font-semibold">Leo Fitness</p>
                <p className="text-sm text-white/60">Front desk</p>
              </div>
            </div>
            <button
              type="button"
              className="rounded-lg px-3 py-2 md:hidden"
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen((o) => !o)}
            >
              Menu
            </button>
          </div>
          <nav className={clsx('flex-col gap-1 px-3 pb-4 md:flex md:flex-1', menuOpen ? 'flex' : 'hidden')}>
            {links.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                onClick={() => setMenuOpen(false)}
                className={({ isActive }) =>
                  clsx(
                    'rounded-lg px-3 py-2 text-lg font-medium transition-colors',
                    isActive ? 'bg-white text-shield' : 'text-white/80 hover:bg-shield-2 hover:text-white',
                  )
                }
              >
                {n.label}
              </NavLink>
            ))}
            <div className="mt-auto space-y-2 border-t border-shield-3 pt-4">
              <NavLink to="/profile" className="block px-3 text-sm text-white/70 hover:text-white">
                {user?.full_name}
                <span className="block text-white/50">{user?.role === 'admin' ? 'Owner / admin' : 'Staff'}</span>
              </NavLink>
              <button
                type="button"
                onClick={() => void lockToKiosk()}
                className="w-full rounded-lg bg-gold px-3 py-2.5 font-display text-lg font-semibold text-shield hover:brightness-110"
              >
                Lock and show entrance
              </button>
            </div>
          </nav>
        </aside>
        <main className="min-w-0 flex-1 p-4 md:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
