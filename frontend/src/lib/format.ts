// Display helpers. Times are shown as m:ss (or h:mm:ss) and never go below zero.
import type { DifficultyBand } from './protocol';

export function clock(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const ss = String(s).padStart(2, '0');
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${String(m).padStart(2, '0')}:${ss}`;
}

/** Remaining time rounded up, so 0:00 is shown only once time is really up. */
export function countdown(ms: number): string {
  return clock(Math.ceil(Math.max(0, ms) / 1000) * 1000);
}

export function ordinal(n: number): string {
  const mod100 = n % 100;
  if (mod100 >= 11 && mod100 <= 13) return `${n}th`;
  return `${n}${({ 1: 'st', 2: 'nd', 3: 'rd' } as Record<number, string>)[n % 10] ?? 'th'}`;
}

export function signed(n: number): string {
  if (n > 0) return `+${n}`;
  if (n < 0) return `−${Math.abs(n)}`;
  return '0';
}

const numberFmt = new Intl.NumberFormat('en-US');
export function num(n: number): string {
  return numberFmt.format(Math.round(n));
}

const dayFmt = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' });
const fullFmt = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const monthFmt = new Intl.DateTimeFormat('en-GB', { month: 'long', year: 'numeric' });

export const shortDate = (iso: string) => dayFmt.format(new Date(iso));
export const fullDate = (iso: string) => fullFmt.format(new Date(iso));
export const monthYear = (iso: string) => monthFmt.format(new Date(iso));

export function bandOf(rating: number): DifficultyBand {
  if (rating < 1400) return 'easy';
  if (rating < 2000) return 'medium';
  return 'hard';
}

export function initials(username: string): string {
  const parts = username.split('_').filter(Boolean);
  const letters = parts.length >= 2 ? parts[0]![0]! + parts[1]![0]! : username.slice(0, 2);
  return letters.toUpperCase();
}
