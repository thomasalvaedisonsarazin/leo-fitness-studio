import clsx from 'clsx';
import { motion, useReducedMotion } from 'framer-motion';
import { useEffect } from 'react';

import { COLOUR_CLASS, fmtDate, fmtTime } from '../../lib/format';
import type { ScanResult } from '../../types';

interface Props {
  result: ScanResult;
  seconds: number;
  onClose: () => void;
}

const HEADLINE: Record<ScanResult['result'], string> = {
  check_in: 'Checked in',
  check_out: 'Checked out',
  denied: 'Entry not allowed',
  duplicate: 'Already done',
};

/**
 * The one big moment of the app: the screen floods with the member's status colour,
 * rising from the floor like a gate opening. Auto-closes, or tap anywhere.
 */
export function ResultPopup({ result, seconds, onClose }: Props) {
  const reduce = useReducedMotion();
  useEffect(() => {
    const t = window.setTimeout(onClose, seconds * 1000);
    return () => window.clearTimeout(t);
  }, [onClose, seconds]);

  const showDays =
    result.result === 'check_in' &&
    (result.colour === 'soon' || result.colour === 'urgent') &&
    result.days_left !== null;

  return (
    <motion.div
      role="alertdialog"
      aria-live="assertive"
      aria-label={result.title}
      data-testid="scan-result"
      data-colour={result.colour}
      onClick={onClose}
      className={clsx('fixed inset-0 z-50 flex cursor-pointer flex-col', COLOUR_CLASS[result.colour])}
      initial={reduce ? { opacity: 0 } : { clipPath: 'inset(100% 0 0 0)' }}
      animate={reduce ? { opacity: 1 } : { clipPath: 'inset(0% 0 0 0)' }}
      exit={reduce ? { opacity: 0 } : { clipPath: 'inset(0 0 100% 0)' }}
      transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
    >
      <div className="flex items-center justify-between px-10 pt-8 text-lg font-medium opacity-80">
        <span>{HEADLINE[result.result]}</span>
        <span>{fmtTime(result.time)}</span>
      </div>

      <div className="flex flex-1 items-center gap-12 px-10 pb-10 lg:px-20">
        {result.member?.photo && (
          <img
            src={result.member.photo}
            alt=""
            className="hidden h-64 w-64 shrink-0 rounded-full border-8 border-current/20 object-cover md:block"
          />
        )}
        <div className="min-w-0 flex-1">
          <motion.h1
            className="font-display text-6xl leading-[1.02] font-bold text-balance lg:text-8xl"
            initial={reduce ? false : { y: 24, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: 0.18, duration: 0.4 }}
          >
            {result.title}
          </motion.h1>
          <p className="mt-6 max-w-3xl text-2xl leading-snug font-medium lg:text-3xl">{result.message}</p>
          {result.member && (
            <p className="mt-6 text-lg opacity-75">
              Member ID {result.member.code}
              {/* Reminders and denials already state the date in the message. */}
              {result.end_date && result.colour === 'active' && <>, plan ends {fmtDate(result.end_date)}</>}
            </p>
          )}
        </div>
        {showDays && (
          <div className="hidden shrink-0 text-center sm:block" aria-hidden="true">
            <div className="font-display text-[11rem] leading-none font-bold tabular-nums">{result.days_left}</div>
            <div className="font-display text-3xl">{result.days_left === 1 ? 'day left' : 'days left'}</div>
          </div>
        )}
      </div>

      <motion.div
        className="h-2 origin-left bg-current/30"
        initial={{ scaleX: 1 }}
        animate={{ scaleX: 0 }}
        transition={{ duration: seconds, ease: 'linear' }}
        aria-hidden="true"
      />
    </motion.div>
  );
}
