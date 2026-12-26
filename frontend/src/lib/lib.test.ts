import { describe, expect, it } from 'vitest';
import { ClockSync } from './clock';
import { clock, countdown, initials, ordinal, signed } from './format';
import { codeBytes, fieldErrors, loginForm, normalizeRoomCode, ROOM_CODE_RE, signupForm } from './validation';
import { socketUrl } from './socket';

describe('ClockSync', () => {
  it('uses the sample with the shortest delay', () => {
    const c = new ClockSync();
    expect(c.offset).toBe(0);
    c.add(10_000, 9_000); // 1000 ahead, after some delay
    c.add(20_000, 18_900); // 1100: a faster message
    c.add(30_000, 29_500);
    expect(c.offset).toBe(1100);
    expect(c.serverNow(50_000)).toBe(51_100);
  });

  it('forgets old samples', () => {
    const c = new ClockSync(2);
    c.add(5000, 0);
    c.add(100, 0);
    c.add(200, 0);
    expect(c.offset).toBe(200);
  });
});

describe('format', () => {
  it('formats durations', () => {
    expect(clock(0)).toBe('00:00');
    expect(clock(551_000)).toBe('09:11');
    expect(clock(3_725_000)).toBe('1:02:05');
    expect(clock(-5)).toBe('00:00');
    expect(countdown(365_001)).toBe('06:06');
    expect(countdown(365_000)).toBe('06:05');
  });

  it('formats ranks, deltas and initials', () => {
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22, 111].map(ordinal)).toEqual(['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd', '111th']);
    expect([4, -18, 0].map(signed)).toEqual(['+4', '−18', '0']);
    expect(initials('reorg_ray')).toBe('RR');
    expect(initials('mkoss')).toBe('MK');
  });
});

describe('validation', () => {
  it('applies the backend rules to sign-up', () => {
    const ok = signupForm.safeParse({ email: '  MKoss@Example.com ', username: 'mkoss', password: 'longenough' });
    expect(ok.success && ok.data.email).toBe('mkoss@example.com');
    const bad = signupForm.safeParse({ email: 'nope', username: 'Bad Name', password: 'short' });
    expect(bad.success).toBe(false);
    if (!bad.success) expect(Object.keys(fieldErrors(bad.error)).sort()).toEqual(['email', 'password', 'username']);
    expect(loginForm.safeParse({ email: 'a@b.co', password: '' }).success).toBe(false);
  });

  it('normalizes room codes as typed', () => {
    expect(normalizeRoomCode('7kq-2mx')).toBe('7KQ2MX');
    expect(normalizeRoomCode('io01abcdefgh')).toBe('ABCDEF');
    expect(ROOM_CODE_RE.test('7KQ2MX')).toBe(true);
    expect(ROOM_CODE_RE.test('7KQ2MO')).toBe(false);
  });

  it('measures code size in UTF-8 bytes', () => {
    expect(codeBytes('ab')).toBe(2);
    expect(codeBytes('é')).toBe(2);
  });

  it('uses wss behind HTTPS', () => {
    expect(socketUrl({ protocol: 'https:', host: 'localhost:8443' })).toBe('wss://localhost:8443/ws');
    expect(socketUrl({ protocol: 'http:', host: 'localhost:5173' })).toBe('ws://localhost:5173/ws');
  });
});
