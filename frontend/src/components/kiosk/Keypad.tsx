import clsx from 'clsx';

interface Props {
  onKey: (key: string) => void;
  onBackspace: () => void;
  onEnter: () => void;
  enterLabel?: string;
  disabled?: boolean;
  compact?: boolean;
}

const DIGITS = ['1', '2', '3', '4', '5', '6', '7', '8', '9'];

/** Big touch keypad. Members type their number; the laptop keyboard works too. */
export function Keypad({ onKey, onBackspace, onEnter, enterLabel = 'Enter', disabled, compact }: Props) {
  const key = clsx(
    'rounded-xl font-display font-medium select-none transition-colors',
    'bg-shield-2 text-white hover:bg-shield-3 active:bg-gold active:text-shield',
    'disabled:opacity-40',
    compact ? 'h-14 text-2xl' : 'h-20 text-4xl [@media(max-height:820px)]:h-16',
  );
  return (
    <div className="grid grid-cols-3 gap-3" role="group" aria-label="Number keypad">
      {DIGITS.map((d) => (
        <button key={d} type="button" className={key} disabled={disabled} onClick={() => onKey(d)}>
          {d}
        </button>
      ))}
      <button
        type="button"
        className={clsx(key, 'text-xl')}
        disabled={disabled}
        onClick={onBackspace}
        aria-label="Delete last character"
      >
        ⌫
      </button>
      <button type="button" className={key} disabled={disabled} onClick={() => onKey('0')}>
        0
      </button>
      <button
        type="button"
        disabled={disabled}
        onClick={onEnter}
        className={clsx(
          'rounded-xl font-display font-semibold tracking-wide select-none',
          'bg-gold text-shield hover:brightness-110 disabled:opacity-40',
          compact ? 'h-14 text-xl' : 'h-20 text-2xl [@media(max-height:820px)]:h-16',
        )}
      >
        {enterLabel}
      </button>
    </div>
  );
}
