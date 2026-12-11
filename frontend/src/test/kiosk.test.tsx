import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { Keypad } from '../components/kiosk/Keypad';
import { ResultPopup } from '../components/kiosk/ResultPopup';
import { COLOUR_CLASS, daysLeftLabel, fmtDuration } from '../lib/format';
import type { ScanResult } from '../types';

function result(over: Partial<ScanResult>): ScanResult {
  return {
    result: 'check_in',
    reason: 'ACTIVE',
    title: 'Welcome back, Ravi!',
    message: 'Have a great workout!',
    colour: 'active',
    time: '2026-12-11T01:30:00Z',
    member: { name: 'Ravi Kumar', code: 'LEO0012', photo: null },
    status: 'ACTIVE',
    days_left: 40,
    end_date: '2027-01-20',
    ...over,
  };
}

describe('ResultPopup', () => {
  it.each([
    ['active', 'bg-st-active'],
    ['soon', 'bg-st-soon'],
    ['urgent', 'bg-st-urgent'],
    ['denied', 'bg-st-denied'],
  ] as const)('floods the screen with the %s colour', (colour, cls) => {
    render(<ResultPopup result={result({ colour })} seconds={4} onClose={() => {}} />);
    const el = screen.getByTestId('scan-result');
    expect(el).toHaveAttribute('data-colour', colour);
    expect(el.className).toContain(cls);
  });

  it('shows the big days-left number only for reminders', () => {
    const { rerender } = render(
      <ResultPopup result={result({ colour: 'soon', status: 'DUE_SOON', days_left: 12 })} seconds={4} onClose={() => {}} />,
    );
    expect(screen.getByText('12')).toBeInTheDocument();
    expect(screen.getByText('days left')).toBeInTheDocument();
    rerender(<ResultPopup result={result({ colour: 'active' })} seconds={4} onClose={() => {}} />);
    expect(screen.queryByText('days left')).not.toBeInTheDocument();
  });

  it('closes itself after the set time, and on tap', async () => {
    vi.useFakeTimers();
    const onClose = vi.fn();
    render(<ResultPopup result={result({})} seconds={4} onClose={onClose} />);
    vi.advanceTimersByTime(3900);
    expect(onClose).not.toHaveBeenCalled();
    vi.advanceTimersByTime(200);
    expect(onClose).toHaveBeenCalledTimes(1);
    vi.useRealTimers();
    screen.getByTestId('scan-result').click();
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it('announces denials with the reason', () => {
    render(
      <ResultPopup
        result={result({ result: 'denied', colour: 'denied', title: 'Sorry Ravi, your subscription has ended', message: 'It ended on 02 Dec 2026.' })}
        seconds={4}
        onClose={() => {}}
      />,
    );
    expect(screen.getByRole('alertdialog', { name: /subscription has ended/ })).toBeInTheDocument();
    expect(screen.getByText('Entry not allowed')).toBeInTheDocument();
  });
});

describe('Keypad', () => {
  it('types digits, deletes and submits', async () => {
    const user = userEvent.setup();
    const onKey = vi.fn();
    const onBackspace = vi.fn();
    const onEnter = vi.fn();
    render(<Keypad onKey={onKey} onBackspace={onBackspace} onEnter={onEnter} />);
    await user.click(screen.getByRole('button', { name: '7' }));
    await user.click(screen.getByRole('button', { name: 'Delete last character' }));
    await user.click(screen.getByRole('button', { name: 'Enter' }));
    expect(onKey).toHaveBeenCalledWith('7');
    expect(onBackspace).toHaveBeenCalledOnce();
    expect(onEnter).toHaveBeenCalledOnce();
  });
});

describe('format helpers', () => {
  it('labels days left', () => {
    expect(daysLeftLabel(null)).toBe('No plan');
    expect(daysLeftLabel(-1)).toBe('Ended 1 day ago');
    expect(daysLeftLabel(-9)).toBe('Ended 9 days ago');
    expect(daysLeftLabel(0)).toBe('Ends today');
    expect(daysLeftLabel(1)).toBe('1 day left');
    expect(daysLeftLabel(12)).toBe('12 days left');
  });

  it('formats durations', () => {
    expect(fmtDuration(null)).toBe('—');
    expect(fmtDuration(45)).toBe('45 min');
    expect(fmtDuration(75)).toBe('1h 15m');
  });

  it('uses dark text on the light orange for readability', () => {
    expect(COLOUR_CLASS.soon).toContain('text-st-soon-ink');
    expect(COLOUR_CLASS.urgent).toContain('text-st-urgent-ink');
  });
});
