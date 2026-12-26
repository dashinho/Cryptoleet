// Multiplayer and concurrency test: plays two races AT THE SAME TIME over the real
// WebSocket protocol (no browser), through the same HTTPS origin players use.
//
//   Room A: 4 players.  Room B: 3 players.
//
// In each room every player sends a wrong submission at the same instant, then all but
// one send the right answer at the same instant, and the last one leaves (a forfeit).
// Afterwards it reads the saved results back through the REST API and checks them:
// every player is in the match, ranks are 1..N with no duplicates, the forfeit is last,
// and each player's profile counts exactly one race.
//
// It proves three things the subject asks for: 3+ players in one game, many users acting
// at the same moment, and no corrupted or duplicated data afterwards.
//
//   E2E_BASE_URL  site to test (default https://localhost:8443; self-signed certs accepted)
//   E2E_BANK      bank file with the problems' reference solutions
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import WebSocket from 'ws';

// The local stack uses a self-signed certificate; this test only ever talks to it.
process.env.NODE_TLS_REJECT_UNAUTHORIZED = '0';

const here = path.dirname(fileURLToPath(import.meta.url));
const BASE = (process.env.E2E_BASE_URL ?? 'https://localhost:8443').replace(/\/+$/, '');
const BANK = process.env.E2E_BANK ?? path.join(here, '../../bank-seed/starter-bank.json');
const SUBMIT_COOLDOWN_MS = 3000; // game server default
const WRONG = 'print(-1)\n';

// Problem title -> reference solution (Python) from the bank file.
const SOLUTIONS = new Map(
  JSON.parse(readFileSync(BANK, 'utf8')).problems.map((p) => [p.title, p.programs.find((g) => g.kind === 'reference')?.source]),
);

const suffix = Math.random().toString(36).slice(2, 6).padEnd(4, '0');
const t0 = Date.now();
const log = (...a) => console.log(`+${((Date.now() - t0) / 1000).toFixed(1)}s`, ...a);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function check(condition, message) {
  if (!condition) throw new Error(`CHECK FAILED: ${message}`);
}

// ------------------------------------------------------------------ REST helpers

/** Signs up a new user and returns their session cookie. */
async function signup(name) {
  const username = `e2e_${name}_${suffix}`; // same pattern as race.mjs, so cleanup removes it
  const res = await fetch(`${BASE}/api/auth/signup`, {
    method: 'POST',
    headers: { 'content-type': 'application/json', origin: BASE },
    body: JSON.stringify({ email: `${username}@example.com`, username, password: 'correct horse battery' }),
  });
  check(res.status === 201, `sign-up of ${username} returned ${res.status}`);
  const cookie = res.headers.get('set-cookie').split(';')[0];
  return { name, username, cookie };
}

async function getJson(url, cookie) {
  const res = await fetch(`${BASE}${url}`, { headers: cookie ? { cookie } : {} });
  check(res.ok, `GET ${url} returned ${res.status}`);
  return res.json();
}

// ------------------------------------------------------------------ WebSocket player

/** Opens the player's socket. `player.inbox` keeps every message received. */
function connect(player) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(`${BASE.replace(/^http/, 'ws')}/ws`, {
      headers: { origin: BASE, cookie: player.cookie },
      rejectUnauthorized: false,
    });
    player.ws = ws;
    player.inbox = [];
    player.waiters = [];
    ws.on('message', (data) => {
      const msg = JSON.parse(String(data));
      player.inbox.push(msg);
      if (msg.type === 'error') log(`${player.name}: server error`, msg.code, msg.message);
      for (const w of [...player.waiters]) {
        if (w.match(msg)) {
          player.waiters.splice(player.waiters.indexOf(w), 1);
          w.resolve(msg);
        }
      }
    });
    ws.once('open', () => resolve());
    ws.once('error', reject);
  });
}

/** Waits for the first message (already received or future) for which match() is true. */
function waitFor(player, match, what, timeoutMs = 60_000) {
  const old = player.inbox.find(match);
  if (old) return Promise.resolve(old);
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`${player.name}: timed out waiting for ${what}`)), timeoutMs);
    player.waiters.push({ match, resolve: (m) => (clearTimeout(timer), resolve(m)) });
  });
}

const send = (player, msg) => player.ws.send(JSON.stringify(msg));

// ------------------------------------------------------------------ one race

/** Plays one full race with these players; returns the match id and the final ranking. */
async function playRace(label, players) {
  const [host, ...guests] = players;
  await Promise.all(players.map(connect));

  send(host, { type: 'create' });
  const created = await waitFor(host, (m) => m.type === 'room_state', 'room_state after create');
  const { roomId, roomCode } = created;
  log(`${label}: room ${roomCode} created by ${host.name}`);

  for (const g of guests) send(g, { type: 'join', roomCode });
  await waitFor(host, (m) => m.type === 'room_state' && m.players.length === players.length, 'everyone joined');
  log(`${label}: ${players.length} players in the lobby`);

  for (const p of players) send(p, { type: 'ready', roomId, ready: true });
  const problems = await Promise.all(players.map((p) => waitFor(p, (m) => m.type === 'problem', 'the problem')));
  const title = problems[0].title;
  check(problems.every((pr) => pr.problemId === problems[0].problemId), 'every player got the same problem');
  const solution = SOLUTIONS.get(title);
  check(solution, `"${title}" is not in ${BANK}`);
  log(`${label}: race running on "${title}" — all ${players.length} players got it at the same time`);

  // Everyone submits a wrong answer at the same instant.
  for (const p of players) send(p, { type: 'submit', roomId, lang: 'python3', code: WRONG });
  await Promise.all(players.map((p) => waitFor(p, (m) => m.type === 'verdict' && m.verdict !== 'AC', 'a rejected verdict')));
  log(`${label}: ${players.length} simultaneous wrong submissions all judged and rejected`);

  // Then every player but the last submits the right answer at the same instant.
  await sleep(SUBMIT_COOLDOWN_MS + 200);
  const solvers = players.slice(0, -1);
  const quitter = players.at(-1);
  for (const p of solvers) send(p, { type: 'submit', roomId, lang: 'python3', code: solution });
  await Promise.all(solvers.map((p) => waitFor(p, (m) => m.type === 'verdict' && m.verdict === 'AC', 'an accepted verdict')));
  log(`${label}: ${solvers.length} simultaneous correct submissions accepted`);

  // The last player leaves: that is a forfeit, and nobody is left racing, so the race ends.
  send(quitter, { type: 'leave', roomId });
  const over = await Promise.all(solvers.map((p) => waitFor(p, (m) => m.type === 'race_over', 'race_over')));
  log(`${label}: race over, seen by all ${solvers.length} remaining players`);

  // Every remaining player must have received the very same final ranking.
  const rankings = over.map((m) => JSON.stringify(m.ranking));
  check(rankings.every((r) => r === rankings[0]), 'all players received the same ranking');
  for (const p of players) p.ws.close();
  return { roomId, ranking: over[0].ranking };
}

// ------------------------------------------------------------------ checks on saved data

async function checkSaved(label, players, roomId) {
  const match = await getJson(`/api/matches/${roomId}`);
  check(match.players.length === players.length, `${label}: match has ${match.players.length} players, expected ${players.length}`);

  const ranks = match.players.map((p) => p.rank).sort((a, b) => a - b);
  check(JSON.stringify(ranks) === JSON.stringify(players.map((_, i) => i + 1)), `${label}: ranks are 1..${players.length} without duplicates (got ${ranks})`);

  const quitter = match.players.find((p) => p.username === players.at(-1).username);
  check(quitter.forfeited && !quitter.solved && quitter.rank === players.length, `${label}: the player who left forfeited and is last`);
  check(match.players.filter((p) => p.solved).length === players.length - 1, `${label}: every other player solved`);

  for (const p of players) {
    const profile = await getJson(`/api/users/${p.username}`);
    check(profile.gamesPlayed === 1, `${label}: ${p.username} has ${profile.gamesPlayed} races, expected exactly 1`);
  }
  log(`${label}: saved results are consistent (${players.length} players, ranks 1..${players.length}, one race each)`);
}

// ------------------------------------------------------------------ main

try {
  log(`testing ${BASE}`);
  const roomA = await Promise.all(['ana', 'ben', 'cara', 'dev'].map(signup));
  const roomB = await Promise.all(['eli', 'fay', 'gus'].map(signup));
  log(`signed up ${roomA.length + roomB.length} players at the same time`);

  // Both races run at the same time.
  const [a, b] = await Promise.all([playRace('room A', roomA), playRace('room B', roomB)]);
  await checkSaved('room A', roomA, a.roomId);
  await checkSaved('room B', roomB, b.roomId);

  console.log(`\nRESULT: PASS in ${Math.round((Date.now() - t0) / 1000)} s`);
  process.exit(0);
} catch (err) {
  console.error(`\n${err.stack ?? err}`);
  console.log('\nRESULT: FAIL');
  process.exit(1);
}
