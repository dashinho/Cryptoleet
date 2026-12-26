// REST client for the API service: claude/interfaces.md section 4, backend/README.md.
// Same-origin requests only; the session lives in the HttpOnly `sid` cookie.

export interface User {
  id: string;
  username: string;
  email: string;
  /** Equipped avatar code (an SVG in public/img/avatars), or null for the neutral icon. */
  avatar: string | null;
  createdAt: string;
}

export interface Achievement {
  code: string;
  name: string;
  description: string;
  earnedAt: string;
}

export interface Profile {
  username: string;
  avatar: string | null;
  joinedAt: string;
  rating: number;
  gamesPlayed: number;
  wins: number;
  solves: number;
  achievements: Achievement[];
  /** One entry per algorithm topic, rated from finished races (lib/skills.ts names them). */
  skills: TopicSkill[];
}

export type TopicKey = 'dp' | 'backtracking' | 'graphs' | 'trees' | 'greedy' | 'binary_search' | 'sorting' | 'data_structures' | 'strings' | 'math' | 'implementation';

export interface TopicSkill {
  key: TopicKey;
  /** Performance rating on the Elo scale; null before the first race on the topic. */
  rating: number | null;
  /** 42-style level, 0 to 10 with two decimals (6.42 = level 6, 42% to level 7); null like rating. */
  level: number | null;
  attempts: number;
  solves: number;
  hardestSolved: number | null;
}

/** One requirement of an avatar and the player's progress, e.g. "Wins 4 / 10". */
export interface AvatarRequirement {
  label: string;
  current: number;
  target: number;
}

/** One card of the avatar catalogue. The API decides what is unlocked. */
export interface AvatarCard {
  code: string;
  name: string;
  description: string;
  requirements: AvatarRequirement[];
  unlocked: boolean;
  equipped: boolean;
}

export interface HistoryItem {
  matchId: string;
  startedAt: string;
  problem: { id: string; title: string };
  players: number;
  rank: number;
  solved: boolean;
  solveTimeMs: number | null;
  adjustedTimeMs: number | null;
  forfeited: boolean;
  ratingBefore: number;
  ratingAfter: number;
  opponents: { username: string; avatar: string | null }[];
}

export interface MatchPlayer {
  username: string;
  avatar: string | null;
  rank: number;
  solved: boolean;
  solveTimeMs: number | null;
  adjustedTimeMs: number | null;
  rejectedCount: number;
  testsPassed: number;
  forfeited: boolean;
  ratingBefore: number;
  ratingAfter: number;
}

export interface Match {
  id: string;
  startedAt: string;
  endedAt: string;
  durationS: number;
  problem: { id: string; title: string; estimatedDifficulty: number; statementMd?: string };
  players: MatchPlayer[];
}

export interface LeaderboardEntry {
  rank: number;
  username: string;
  avatar: string | null;
  rating: number;
  gamesPlayed: number;
}

export interface Issue {
  path: string;
  message: string;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly issues: Issue[] = [],
  ) {
    super(message);
  }
}

async function request<T>(method: 'GET' | 'POST' | 'PUT', path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method,
      credentials: 'same-origin',
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, 'network', 'Could not reach the server. Check your connection.');
  }
  if (res.status === 204) return undefined as T;
  const data: unknown = await res.json().catch(() => null);
  if (!res.ok) {
    const e = (data ?? {}) as { error?: string; message?: string; issues?: Issue[] };
    throw new ApiError(res.status, e.error ?? 'error', e.message ?? `Request failed (${res.status})`, e.issues ?? []);
  }
  return data as T;
}

const enc = encodeURIComponent;

export const api = {
  signup: (body: { email: string; username: string; password: string }) =>
    request<{ user: User }>('POST', '/auth/signup', body).then((r) => r.user),
  login: (body: { email: string; password: string }) => request<{ user: User }>('POST', '/auth/login', body).then((r) => r.user),
  logout: () => request<void>('POST', '/auth/logout'),
  // Guests get 200 { user: null }, so there is no 401 to handle here.
  me: () => request<{ user: User | null }>('GET', '/auth/me').then((r) => r.user),
  profile: (username: string) => request<Profile>('GET', `/users/${enc(username)}`),
  matches: (username: string, opts: { limit?: number; before?: string } = {}) => {
    const q = new URLSearchParams();
    if (opts.limit) q.set('limit', String(opts.limit));
    if (opts.before) q.set('before', opts.before);
    const qs = q.toString();
    return request<{ items: HistoryItem[]; nextCursor: string | null }>('GET', `/users/${enc(username)}/matches${qs ? `?${qs}` : ''}`);
  },
  match: (id: string) => request<Match>('GET', `/matches/${enc(id)}`),
  avatars: () => request<{ avatars: AvatarCard[] }>('GET', '/me/avatars').then((r) => r.avatars),
  equipAvatar: (avatar: string | null) => request<{ avatar: string | null }>('PUT', '/me/avatar', { avatar }).then((r) => r.avatar),
  leaderboard: (limit = 50) => request<{ players: LeaderboardEntry[] }>('GET', `/leaderboard?limit=${limit}`).then((r) => r.players),
};
