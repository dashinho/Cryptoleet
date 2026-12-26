// Client-side room and race state, rebuilt from server messages. Pure: the GameProvider
// feeds it every message the socket receives and every message the client sends.
// The server is authoritative; this only keeps what the screens need to show.
import type {
  ClientMessage,
  ErrorCode,
  JudgedVerdict,
  PlayerView,
  ProblemMessage,
  RaceOverMessage,
  RoomStateMessage,
  ServerMessage,
  SubmissionVerdict,
} from './protocol';

export interface MySubmission {
  submissionId: string;
  receivedAt: number;
  /** Unknown for submissions replayed after a reconnect. */
  lang: string | null;
  verdict: SubmissionVerdict;
  testsPassed: number | null;
  testsTotal: number | null;
  compileOutput?: string;
}

export interface RunResult {
  lang: string | null;
  verdict: JudgedVerdict;
  tests: { passed: boolean; stdout: string }[];
  compileOutput?: string;
}

export interface Progress {
  testsPassed: number;
  testsTotal: number | null;
  attempts: number;
}

export interface Solved {
  solveTimeMs: number;
  adjustedTimeMs: number;
  provisionalRank: number;
}

export interface Notice {
  code: ErrorCode;
  message: string;
  re?: string;
}

export interface RaceState {
  me: { id: string; username: string } | null;
  languages: string[];
  room: RoomStateMessage | null;
  role: 'player' | 'spectator' | null;
  problem: ProblemMessage | null;
  progress: Record<string, Progress>;
  solved: Record<string, Solved>;
  /** Newest first. */
  submissions: MySubmission[];
  /** Languages of Submits sent but not yet acknowledged with `submission`, oldest first. */
  pendingSubmits: string[];
  runPending: string | null;
  runResult: RunResult | null;
  raceOver: RaceOverMessage | null;
  /** Hidden test count, once any verdict or progress message has told us. */
  testsTotal: number | null;
  notice: Notice | null;
}

export type RaceAction =
  | { kind: 'server'; msg: ServerMessage }
  | { kind: 'sent'; msg: ClientMessage }
  | { kind: 'reset' }
  | { kind: 'dismiss' };

export const initialRace: RaceState = {
  me: null,
  languages: [],
  room: null,
  role: null,
  problem: null,
  progress: {},
  solved: {},
  submissions: [],
  pendingSubmits: [],
  runPending: null,
  runResult: null,
  raceOver: null,
  testsTotal: null,
  notice: null,
};

/** Clears everything tied to one room, keeping who we are. */
function leaveRoom(s: RaceState): RaceState {
  return { ...initialRace, me: s.me, languages: s.languages };
}

function forThisRoom(s: RaceState, roomId: string): boolean {
  return s.room !== null && s.room.roomId === roomId;
}

export function raceReducer(s: RaceState, action: RaceAction): RaceState {
  switch (action.kind) {
    case 'reset':
      return leaveRoom(s);
    case 'dismiss':
      return { ...s, notice: null };
    case 'sent':
      return onSent(s, action.msg);
    case 'server':
      return onServer(s, action.msg);
  }
}

function onSent(s: RaceState, msg: ClientMessage): RaceState {
  switch (msg.type) {
    case 'submit':
      return { ...s, pendingSubmits: [...s.pendingSubmits, msg.lang], notice: null };
    case 'run':
      return { ...s, runPending: msg.lang, notice: null };
    case 'leave':
      return leaveRoom(s);
    default:
      return { ...s, notice: null };
  }
}

function onServer(s: RaceState, msg: ServerMessage): RaceState {
  switch (msg.type) {
    case 'hello':
      // hello also arrives after a reconnect: a Run result sent to the old socket is lost.
      return { ...s, me: msg.user, languages: msg.languages, runPending: null };

    case 'room_state': {
      const base = forThisRoom(s, msg.roomId) ? s : leaveRoom(s);
      const isPlayer = s.me !== null && msg.players.some((p) => p.id === s.me!.id);
      const next: RaceState = { ...base, room: msg, role: isPlayer ? 'player' : 'spectator' };
      // A countdown that was cancelled goes back to the lobby: nothing from a race to keep.
      if (msg.state === 'lobby' || msg.state === 'countdown') return { ...next, problem: null, raceOver: null };
      return next;
    }

    case 'problem':
      if (!forThisRoom(s, msg.roomId)) return s;
      return { ...s, problem: msg };

    case 'submission': {
      if (!forThisRoom(s, msg.roomId)) return s;
      if (s.submissions.some((x) => x.submissionId === msg.submissionId)) return s;
      const [lang = null, ...rest] = s.pendingSubmits;
      const sub: MySubmission = { submissionId: msg.submissionId, receivedAt: msg.receivedAt, lang, verdict: 'pending', testsPassed: null, testsTotal: null };
      const submissions = [sub, ...s.submissions].sort((a, b) => b.receivedAt - a.receivedAt);
      return { ...s, submissions, pendingSubmits: rest };
    }

    case 'verdict': {
      if (!forThisRoom(s, msg.roomId)) return s;
      const submissions = s.submissions.map((x) =>
        x.submissionId === msg.submissionId
          ? {
              ...x,
              verdict: msg.verdict,
              testsPassed: msg.testsPassed,
              testsTotal: msg.testsTotal,
              ...(msg.compileOutput !== undefined && { compileOutput: msg.compileOutput }),
            }
          : x,
      );
      return { ...s, submissions, testsTotal: msg.testsTotal ?? s.testsTotal };
    }

    case 'run_result':
      if (!forThisRoom(s, msg.roomId)) return s;
      return {
        ...s,
        runPending: null,
        runResult: {
          lang: s.runPending,
          verdict: msg.verdict,
          tests: msg.tests,
          ...(msg.compileOutput !== undefined && { compileOutput: msg.compileOutput }),
        },
      };

    case 'progress':
      if (!forThisRoom(s, msg.roomId)) return s;
      return {
        ...s,
        progress: { ...s.progress, [msg.playerId]: { testsPassed: msg.testsPassed, testsTotal: msg.testsTotal, attempts: msg.attempts } },
        testsTotal: msg.testsTotal ?? s.testsTotal,
      };

    case 'solved':
      if (!forThisRoom(s, msg.roomId)) return s;
      return {
        ...s,
        solved: { ...s.solved, [msg.playerId]: { solveTimeMs: msg.solveTimeMs, adjustedTimeMs: msg.adjustedTimeMs, provisionalRank: msg.provisionalRank } },
      };

    case 'race_over':
      if (!forThisRoom(s, msg.roomId)) return s;
      return { ...s, raceOver: msg };

    case 'error': {
      const notice: Notice = { code: msg.code, message: msg.message, ...(msg.re !== undefined && { re: msg.re }) };
      if (msg.re === 'submit') return { ...s, pendingSubmits: s.pendingSubmits.slice(1), notice };
      if (msg.re === 'run') return { ...s, runPending: null, notice };
      return { ...s, notice };
    }
  }
}

// ------------------------------------------------------------------ derived views

export interface BoardRow {
  player: PlayerView;
  isMe: boolean;
  progress: Progress | null;
  solved: Solved | null;
}

/**
 * The live board: solvers by provisional rank, then players still racing by most tests
 * passed, then those who forfeited. Ranks are provisional until `race_over`.
 */
export function boardRows(s: RaceState): BoardRow[] {
  if (!s.room) return [];
  const rows = s.room.players.map((player) => ({
    player,
    isMe: player.id === s.me?.id,
    progress: s.progress[player.id] ?? null,
    solved: s.solved[player.id] ?? null,
  }));
  const group = (r: BoardRow) => (r.solved ? 0 : r.player.forfeited ? 2 : 1);
  return rows.sort((a, b) => {
    const g = group(a) - group(b);
    if (g !== 0) return g;
    if (a.solved && b.solved) return a.solved.provisionalRank - b.solved.provisionalRank;
    const t = (b.progress?.testsPassed ?? 0) - (a.progress?.testsPassed ?? 0);
    if (t !== 0) return t;
    return a.player.username.localeCompare(b.player.username);
  });
}

export function myPlayer(s: RaceState): PlayerView | null {
  return s.room?.players.find((p) => p.id === s.me?.id) ?? null;
}

/** Whether this client may still Run or Submit. */
export function canSubmit(s: RaceState): boolean {
  const p = myPlayer(s);
  return s.room?.state === 'running' && s.role === 'player' && p !== null && !p.forfeited && s.me !== null && !s.solved[s.me.id];
}

export function isActiveRoom(s: RaceState): boolean {
  return s.room !== null && s.room.state !== 'finished' && s.room.state !== 'aborted';
}
