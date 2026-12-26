// WebSocket protocol between the SPA and the game server: claude/interfaces.md, section 3.
// Mirrors backend/races/protocol.py; keep the two in step.

export type RoomStateName = 'lobby' | 'countdown' | 'running' | 'judging' | 'finished' | 'aborted';
export type JudgedVerdict = 'AC' | 'WA' | 'TLE' | 'MLE' | 'RE' | 'CE';
export type SubmissionVerdict = JudgedVerdict | 'pending' | 'dropped';
export type DifficultyBand = 'easy' | 'medium' | 'hard';

export type ErrorCode =
  | 'bad_message'
  | 'room_not_found'
  | 'room_full'
  | 'wrong_state'
  | 'not_in_room'
  | 'already_in_room'
  | 'already_solved'
  | 'rate_limited'
  | 'too_large'
  | 'unsupported_lang'
  | 'no_problem'
  | 'judge_error'
  | 'server_error';

export type ClientMessage =
  | { type: 'create' }
  | { type: 'join'; roomCode: string }
  | { type: 'spectate'; roomCode: string }
  | { type: 'ready'; roomId: string; ready: boolean }
  | { type: 'run'; roomId: string; lang: string; code: string }
  | { type: 'submit'; roomId: string; lang: string; code: string }
  | { type: 'leave'; roomId: string };

export interface PlayerView {
  id: string;
  username: string;
  /** Equipped avatar code, or null: shown as the player's initials. */
  avatar: string | null;
  ready: boolean;
  connected: boolean;
  forfeited: boolean;
}

export interface RankingView {
  playerId: string;
  rank: number;
  solved: boolean;
  solveTimeMs: number | null;
  adjustedTimeMs: number | null;
  testsPassed: number;
  forfeited: boolean;
}

export interface RoomStateMessage {
  type: 'room_state';
  roomId: string;
  roomCode: string;
  state: RoomStateName;
  players: PlayerView[];
  spectators: number;
  startsAt: number | null;
  endsAt: number | null;
  serverNow: number;
}

export interface ProblemMessage {
  type: 'problem';
  roomId: string;
  problemId: string;
  title: string;
  statementMd: string;
  samples: { input: string; output: string }[];
  limits: { timeMs: number; memoryMb: number };
  difficultyBand: DifficultyBand;
}

export interface RaceOverMessage {
  type: 'race_over';
  roomId: string;
  ranking: RankingView[];
  ratingDeltas: Record<string, number>;
  achievements: Record<string, string[]>;
  /** Avatars unlocked by this race, by player id. */
  avatars: Record<string, { code: string; name: string }[]>;
}

export type ServerMessage =
  | { type: 'hello'; user: { id: string; username: string }; languages: string[]; serverNow: number }
  | RoomStateMessage
  | ProblemMessage
  | { type: 'submission'; roomId: string; submissionId: string; receivedAt: number }
  | {
      type: 'verdict';
      roomId: string;
      submissionId: string;
      verdict: SubmissionVerdict;
      testsPassed: number | null;
      testsTotal: number | null;
      compileOutput?: string;
    }
  | {
      type: 'run_result';
      roomId: string;
      verdict: JudgedVerdict;
      tests: { passed: boolean; stdout: string }[];
      compileOutput?: string;
    }
  | { type: 'progress'; roomId: string; playerId: string; testsPassed: number; testsTotal: number | null; attempts: number }
  | { type: 'solved'; roomId: string; playerId: string; solveTimeMs: number; adjustedTimeMs: number; provisionalRank: number }
  | RaceOverMessage
  | { type: 'error'; code: ErrorCode; message: string; re?: string };

/** Close code the server uses when the same user opens a newer connection. */
export const CLOSE_REPLACED = 4000;

/** Largest Submit or Run the game server accepts (MAX_CODE_BYTES default). */
export const MAX_CODE_BYTES = 65_536;
