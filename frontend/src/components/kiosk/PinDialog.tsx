import { useEffect, useRef, useState } from 'react';

import { errorMessage } from '../../services/api';
import { Keypad } from './Keypad';

interface Props {
  title: string;
  hint?: string;
  onSubmit: (pin: string) => Promise<void>;
  onCancel: () => void;
}

/** Staff PIN entry over the kiosk. PIN digits are never shown. */
export function PinDialog({ title, hint, onSubmit, onCancel }: Props) {
  const [pin, setPin] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    inputRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onCancel();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onCancel]);

  const submit = async () => {
    if (pin.length < 4) {
      setError('Enter your 4 to 6 digit staff PIN.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      await onSubmit(pin);
    } catch (e) {
      setError(errorMessage(e, 'That PIN did not work.'));
      setPin('');
      inputRef.current?.focus();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-shield/90 p-6" role="dialog" aria-modal="true" aria-labelledby="pin-title">
      <form
        className="w-full max-w-sm rounded-2xl border border-shield-3 bg-shield p-6 text-white shadow-2xl"
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <h2 id="pin-title" className="font-display text-3xl font-semibold">
          {title}
        </h2>
        {hint && <p className="mt-1 text-white/70">{hint}</p>}
        <input
          ref={inputRef}
          type="password"
          inputMode="numeric"
          autoComplete="off"
          aria-label="Staff PIN"
          value={pin}
          maxLength={6}
          onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))}
          className="mt-5 h-16 w-full rounded-xl bg-shield-2 text-center font-display text-4xl tracking-[0.5em] text-white outline-none focus:ring-3 focus:ring-gold"
        />
        <p className="mt-2 min-h-6 text-st-soon" role="alert">
          {error}
        </p>
        <div className="mt-2">
          <Keypad
            compact
            disabled={busy}
            enterLabel="Unlock"
            onKey={(k) => setPin((p) => (p + k).slice(0, 6))}
            onBackspace={() => setPin((p) => p.slice(0, -1))}
            onEnter={() => void submit()}
          />
        </div>
        <button type="button" onClick={onCancel} className="mt-4 w-full py-2 text-white/70 hover:text-white">
          Cancel
        </button>
      </form>
    </div>
  );
}
