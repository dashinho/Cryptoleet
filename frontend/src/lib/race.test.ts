import { describe, expect, it } from 'vitest';
import type { RoomStateMessage, ServerMessage } from './protocol';
import { boardRows, canSubmit, initialRace, raceReducer, type RaceAction, type RaceState } from './race';

const ROOM = '00000000-0000-4000-8000-000000000001';
const me = { id: 'u-me', username: 'mkoss' };

function room(state: RoomStateMessage['state'], extra: Partial<RoomStateMessage> = {}): ServerMessage {
  return {
    type: 'room_state',
    roomId: ROOM,
    roomCode: '7KQ2MX',
    state,
    players: [
      { id: 'u-me', username: 'mkoss', avatar: null, ready: true, connected: true, forfeited: false },
      { id: 'u-ray', username: 'reorg_ray', avatar: null, ready: true, connected: true, forfeited: false },
      { id: 'u-kat', username: 'calldata_kat', avatar: null, ready: true, connected: false, forfeited: false },
    ],
    spectators: 0,
    startsAt: 1000,
    endsAt: 901_000,
    serverNow: 1000,
    ...extra,
  };
}

function play(...actions: (ServerMessage | RaceAction)[]): RaceState {
  return actions.reduce<RaceState>((s, a) => raceReducer(s, 'kind' in a ? a : { kind: 'server', msg: a }), initialRace);
}

const hello: ServerMessage = { type: 'hello', user: me, languages: ['python3', 'cpp17'], serverNow: 0 };

describe('raceReducer', () => {
  it('knows whether we play or watch from the player list', () => {
    expect(play(hello, room('lobby')).role).toBe('player');
    expect(play({ ...hello, user: { id: 'u-erin', username: 'erin' } }, room('running')).role).toBe('spectator');
  });

  it('matches Submit acknowledgements to the language sent, in order', () => {
    const s = play(
      hello,
      room('running'),
      { kind: 'sent', msg: { type: 'submit', roomId: ROOM, lang: 'cpp17', code: 'x' } },
      { type: 'submission', roomId: ROOM, submissionId: 's1', receivedAt: 5000 },
      { type: 'verdict', roomId: ROOM, submissionId: 's1', verdict: 'CE', testsPassed: 0, testsTotal: 12, compileOutput: 'error' },
      { kind: 'sent', msg: { type: 'submit', roomId: ROOM, lang: 'python3', code: 'y' } },
      { type: 'submission', roomId: ROOM, submissionId: 's2', receivedAt: 9000 },
    );
    expect(s.submissions.map((x) => [x.submissionId, x.lang, x.verdict])).toEqual([
      ['s2', 'python3', 'pending'],
      ['s1', 'cpp17', 'CE'],
    ]);
    expect(s.submissions[1]!.compileOutput).toBe('error');
    expect(s.testsTotal).toBe(12);
    expect(s.pendingSubmits).toEqual([]);
  });

  it('a rejected Submit frees its pending slot and shows the reason', () => {
    const s = play(hello, room('running'), { kind: 'sent', msg: { type: 'submit', roomId: ROOM, lang: 'python3', code: 'x' } }, {
      type: 'error',
      code: 'rate_limited',
      message: 'wait',
      re: 'submit',
    });
    expect(s.pendingSubmits).toEqual([]);
    expect(s.notice?.code).toBe('rate_limited');
  });

  it('replayed submissions after a reconnect are not duplicated', () => {
    const sub: ServerMessage = { type: 'submission', roomId: ROOM, submissionId: 's1', receivedAt: 5000 };
    const s = play(hello, room('running'), sub, sub);
    expect(s.submissions).toHaveLength(1);
    expect(s.submissions[0]!.lang).toBeNull();
  });

  it('ignores messages for another room and starts clean in a new one', () => {
    const other = '00000000-0000-4000-8000-000000000002';
    let s = play(hello, room('running'), { type: 'progress', roomId: other, playerId: 'u-ray', testsPassed: 3, testsTotal: 10, attempts: 1 });
    expect(s.progress).toEqual({});
    s = play(hello, room('running'), { type: 'progress', roomId: ROOM, playerId: 'u-ray', testsPassed: 3, testsTotal: 10, attempts: 1 });
    s = raceReducer(s, { kind: 'server', msg: { ...(room('lobby') as RoomStateMessage), roomId: other } });
    expect(s.progress).toEqual({});
    expect(s.me).toEqual(me);
  });

  it('Run results are private and clear the pending flag', () => {
    const s = play(hello, room('running'), { kind: 'sent', msg: { type: 'run', roomId: ROOM, lang: 'python3', code: 'x' } }, {
      type: 'run_result',
      roomId: ROOM,
      verdict: 'WA',
      tests: [{ passed: true, stdout: '4' }, { passed: false, stdout: '2' }],
    });
    expect(s.runPending).toBeNull();
    expect(s.runResult).toEqual({ lang: 'python3', verdict: 'WA', tests: [{ passed: true, stdout: '4' }, { passed: false, stdout: '2' }] });
  });

  it('leaving forgets the room', () => {
    const s = play(hello, room('lobby'), { kind: 'sent', msg: { type: 'leave', roomId: ROOM } });
    expect(s.room).toBeNull();
    expect(s.me).toEqual(me);
  });
});

describe('board and rules', () => {
  it('orders solvers by provisional rank, then by tests passed, forfeits last', () => {
    const s = play(
      hello,
      room('running', {
        players: [
          { id: 'u-me', username: 'mkoss', avatar: null, ready: true, connected: true, forfeited: false },
          { id: 'u-ray', username: 'reorg_ray', avatar: null, ready: true, connected: true, forfeited: false },
          { id: 'u-kat', username: 'calldata_kat', avatar: null, ready: true, connected: false, forfeited: true },
          { id: 'u-np', username: 'nullptr', avatar: null, ready: true, connected: true, forfeited: false },
        ],
      }),
      { type: 'progress', roomId: ROOM, playerId: 'u-me', testsPassed: 7, testsTotal: 12, attempts: 2 },
      { type: 'progress', roomId: ROOM, playerId: 'u-kat', testsPassed: 9, testsTotal: 12, attempts: 1 },
      { type: 'solved', roomId: ROOM, playerId: 'u-np', solveTimeMs: 400_000, adjustedTimeMs: 400_000, provisionalRank: 2 },
      { type: 'solved', roomId: ROOM, playerId: 'u-ray', solveTimeMs: 300_000, adjustedTimeMs: 320_000, provisionalRank: 1 },
    );
    expect(boardRows(s).map((r) => r.player.username)).toEqual(['reorg_ray', 'nullptr', 'mkoss', 'calldata_kat']);
    expect(boardRows(s).find((r) => r.isMe)?.progress?.testsPassed).toBe(7);
  });

  it('a player who solved can no longer submit; spectators never can', () => {
    let s = play(hello, room('running'));
    expect(canSubmit(s)).toBe(true);
    s = raceReducer(s, { kind: 'server', msg: { type: 'solved', roomId: ROOM, playerId: 'u-me', solveTimeMs: 1, adjustedTimeMs: 1, provisionalRank: 1 } });
    expect(canSubmit(s)).toBe(false);
    expect(canSubmit(play({ ...hello, user: { id: 'u-erin', username: 'erin' } }, room('running')))).toBe(false);
    expect(canSubmit(play(hello, room('judging')))).toBe(false);
  });
});
