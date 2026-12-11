import { AnimatePresence } from 'framer-motion';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import logo from '../assets/logo.png';
import { Keypad } from '../components/kiosk/Keypad';
import { PinDialog } from '../components/kiosk/PinDialog';
import { ResultPopup } from '../components/kiosk/ResultPopup';
import { useAuth } from '../context/AuthContext';
import { useClock } from '../hooks/useClock';
import { api, errorMessage, kioskApi, kioskToken } from '../services/api';
import type { DemoInfo, KioskConfig, ScanResult } from '../types';

const TZ = 'Asia/Kolkata';
const LOGO_TAPS_TO_UNLOCK = 5;

export default function KioskPage() {
  const navigate = useNavigate();
  const { pinLogin, logout } = useAuth();
  const now = useClock();
  const inputRef = useRef<HTMLInputElement>(null);

  const [hasToken, setHasToken] = useState(() => Boolean(kioskToken.get()));
  const [config, setConfig] = useState<KioskConfig | null>(null);
  const [demo, setDemo] = useState<DemoInfo | null>(null);
  const [code, setCode] = useState('');
  const [result, setResult] = useState<ScanResult | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [pinMode, setPinMode] = useState<'unlock' | 'setup' | null>(null);
  const taps = useRef<number[]>([]);

  // Demo build: the kiosk works straight away with the public demo token.
  useEffect(() => {
    api
      .get<DemoInfo>('/api/demo/info')
      .then(({ data }) => {
        setDemo(data);
        if (!kioskToken.get()) {
          kioskToken.set(data.kiosk_token);
          setHasToken(true);
        }
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    if (!hasToken) return;
    kioskApi
      .get<KioskConfig>('/api/kiosk/config')
      .then(({ data }) => setConfig(data))
      .catch(() => {
        kioskToken.clear();
        setHasToken(false);
      });
  }, [hasToken]);

  const focusInput = useCallback(() => inputRef.current?.focus(), []);
  useEffect(focusInput, [focusInput, result, pinMode]);

  // Hidden staff shortcut: Ctrl+Shift+L opens the PIN unlock.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 'l') {
        e.preventDefault();
        setPinMode('unlock');
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const onLogoTap = () => {
    const t = Date.now();
    taps.current = [...taps.current.filter((x) => t - x < 3000), t];
    if (taps.current.length >= LOGO_TAPS_TO_UNLOCK) {
      taps.current = [];
      setPinMode('unlock');
    }
  };

  const submit = async (value = code) => {
    const v = value.trim();
    if (!v || busy) return;
    setBusy(true);
    setError('');
    try {
      const { data } = await kioskApi.post<ScanResult>('/api/kiosk/scan', { member_code: v });
      setResult(data);
      setCode('');
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const closeResult = useCallback(() => setResult(null), []);

  const unlock = async (pin: string) => {
    await pinLogin(pin);
    setPinMode(null);
    navigate('/dashboard');
  };

  const setupKiosk = async (pin: string) => {
    await pinLogin(pin);
    const { data } = await api.post<{ token: string }>('/api/kiosk-devices', { name: 'Front Desk Laptop' });
    kioskToken.set(data.token);
    await logout(); // the kiosk never stays logged in as staff
    setPinMode(null);
    setHasToken(true);
  };

  const parts = new Intl.DateTimeFormat('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true, timeZone: TZ }).formatToParts(now);
  const hhmm = parts.filter((p) => p.type === 'hour' || p.type === 'minute' || p.type === 'literal').map((p) => p.value).join('').trim();
  const ampm = parts.find((p) => p.type === 'dayPeriod')?.value.toUpperCase() ?? '';
  const date = now.toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long', timeZone: TZ });

  return (
    <div className="flex min-h-full flex-col bg-shield text-white lg:flex-row">
      {/* Left: identity and time */}
      <section className="flex flex-col justify-between gap-10 p-8 lg:w-[46%] lg:p-14">
        <div className="flex items-center gap-5">
          <button
            type="button"
            onClick={onLogoTap}
            className="shrink-0 rounded-lg"
            aria-label="Leo Fitness Studio"
            tabIndex={-1}
          >
            <img src={logo} alt="" className="h-24 w-auto lg:h-32" draggable={false} />
          </button>
          <div>
            <p className="font-display text-3xl font-semibold tracking-wide lg:text-4xl">
              {config?.gym_name ?? 'LEO FITNESS STUDIO'}
            </p>
            <p className="text-lg text-white/60">Muthialpet, Puducherry</p>
          </div>
        </div>

        <div>
          <p className="font-display leading-none font-semibold whitespace-nowrap tabular-nums" aria-live="off">
            <span className="text-7xl sm:text-8xl lg:text-[8.5rem]">{hhmm}</span>
            <span className="ml-3 text-3xl text-white/70 lg:text-5xl">{ampm}</span>
          </p>
          <p className="mt-3 text-2xl text-white/70">{date}</p>
        </div>

        <p className="hidden max-w-md text-xl leading-relaxed text-white/60 lg:block">
          Sweat today, shine tomorrow. Enter your member ID when you arrive and again when you leave.
        </p>
      </section>

      {/* Right: the keypad */}
      <section className="flex flex-1 flex-col justify-center bg-shield-2/40 p-8 lg:p-14">
        {!hasToken ? (
          <div className="mx-auto max-w-md text-center">
            <h1 className="font-display text-4xl font-semibold">This screen is not set up yet</h1>
            <p className="mt-4 text-xl text-white/70">
              A staff member needs to set up this laptop as the entrance screen, once.
            </p>
            <button
              type="button"
              onClick={() => setPinMode('setup')}
              className="mt-8 h-16 w-full rounded-xl bg-gold font-display text-2xl font-semibold text-shield"
            >
              Set up with staff PIN
            </button>
            <button type="button" onClick={() => navigate('/login')} className="mt-4 text-white/60 underline">
              Log in with email instead
            </button>
          </div>
        ) : (
          <form
            className="mx-auto w-full max-w-md"
            onSubmit={(e) => {
              e.preventDefault();
              void submit();
            }}
          >
            <label htmlFor="member-code" className="font-display text-3xl font-medium">
              Your member ID
            </label>
            <input
              id="member-code"
              ref={inputRef}
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase().slice(0, 20))}
              autoComplete="off"
              autoCapitalize="characters"
              spellCheck={false}
              placeholder="e.g. 12 or LEO0012"
              className="mt-4 h-24 w-full rounded-2xl border-2 border-shield-3 bg-shield px-6 text-center font-sans text-5xl font-semibold tracking-widest text-white placeholder:text-2xl placeholder:font-normal placeholder:tracking-normal placeholder:text-white/30 focus:border-gold focus:outline-none [@media(max-height:820px)]:h-20"
            />
            <p className="mt-2 min-h-7 text-lg text-st-soon" role="alert">
              {error}
            </p>
            <div className="mt-3">
              <Keypad
                disabled={busy}
                onKey={(k) => setCode((c) => (c + k).slice(0, 20))}
                onBackspace={() => setCode((c) => c.slice(0, -1))}
                onEnter={() => void submit()}
              />
            </div>
          </form>
        )}

        {demo && hasToken && (
          <aside className="mx-auto mt-6 w-full max-w-md rounded-xl border border-gold/40 p-3" aria-label="Demo help">
            <p className="font-medium text-gold">Demo: tap an ID to try it</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {demo.try_ids.map((t) => (
                <button
                  key={t.code}
                  type="button"
                  onClick={() => void submit(t.code)}
                  className="rounded-lg bg-shield-2 px-2.5 py-1 text-left text-xs hover:bg-shield-3"
                >
                  <span className="font-semibold">{t.code}</span>
                  <span className="block text-white/60">{t.label}</span>
                </button>
              ))}
            </div>
            <p className="mt-3 text-sm text-white/60">
              Staff panel: press Ctrl+Shift+L, or tap the logo 5 times, then enter PIN {demo.logins[0].pin}.
            </p>
          </aside>
        )}
      </section>

      <AnimatePresence>
        {result && <ResultPopup key={result.time} result={result} seconds={config?.popup_seconds ?? 4} onClose={closeResult} />}
      </AnimatePresence>

      {pinMode && (
        <PinDialog
          title={pinMode === 'setup' ? 'Set up entrance screen' : 'Staff unlock'}
          hint={pinMode === 'setup' ? 'Enter your staff PIN to make this laptop the entrance screen.' : 'Enter your staff PIN.'}
          onSubmit={pinMode === 'setup' ? setupKiosk : unlock}
          onCancel={() => setPinMode(null)}
        />
      )}
    </div>
  );
}
