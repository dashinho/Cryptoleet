// Form rules, the same as the backend's (backend/README.md, backend/races/protocol.py).
// The backend checks again; these only give quick feedback.
import { z } from 'zod';

export const email = z.string().trim().toLowerCase().min(1, 'Enter your email.').max(254, 'That email is too long.').email('Enter a valid email.');

export const username = z
  .string()
  .min(3, 'Use at least 3 characters.')
  .max(20, 'Use at most 20 characters.')
  .regex(/^[a-z0-9_]+$/, 'Use lowercase letters, digits and underscores only.');

export const password = z.string().min(8, 'Use at least 8 characters.').max(128, 'Use at most 128 characters.');

export const signupForm = z.object({ email, username, password });
export const loginForm = z.object({ email, password: z.string().min(1, 'Enter your password.').max(128, 'Use at most 128 characters.') });

/** Room codes: 6 characters from A–Z without I and O, and 2–9. */
export const ROOM_CODE_RE = /^[A-HJ-NP-Z2-9]{6}$/;

/** Uppercases and strips anything that can't be in a room code, as the user types. */
export function normalizeRoomCode(input: string): string {
  return input
    .toUpperCase()
    .replace(/[^A-HJ-NP-Z2-9]/g, '')
    .slice(0, 6);
}

export type FieldErrors<K extends string> = Partial<Record<K, string>>;

/** First message per field, keyed by field name. */
export function fieldErrors<K extends string>(error: z.ZodError): FieldErrors<K> {
  const out: Partial<Record<string, string>> = {};
  for (const issue of error.issues) {
    const key = String(issue.path[0] ?? '');
    if (key && out[key] === undefined) out[key] = issue.message;
  }
  return out as FieldErrors<K>;
}

/** Size in bytes of code as the server measures it (UTF-8). */
export function codeBytes(code: string): number {
  return new TextEncoder().encode(code).length;
}
