import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router';
import { Container } from '../components/Layout';
import { Button, Card, Delta, ErrorBox, HistoryResult, Opponents, PlayerAvatar, Spinner } from '../components/ui';
import { api, type HistoryItem, type LeaderboardEntry, type Profile } from '../lib/api';
import { num, ordinal, shortDate } from '../lib/format';
import { isActiveRoom } from '../lib/race';
import { normalizeRoomCode, ROOM_CODE_RE } from '../lib/validation';
import { useAuth } from '../state/auth';
import { useGame } from '../state/game';
import { useRoomRequest } from './useRoomRequest';

export function Home() {
  const { user } = useAuth();
  const { race } = useGame();
  const navigate = useNavigate();
  const request = useRoomRequest();
  const [code, setCode] = useState('');
  const [codeError, setCodeError] = useState<string | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [recent, setRecent] = useState<HistoryItem[] | null>(null);
  const [top, setTop] = useState<LeaderboardEntry[] | null>(null);
  const [rank, setRank] = useState<number | null>(null);
  const [loadError, setLoadError] = useState(false);
  const username = user!.username;

  useEffect(() => {
    let live = true;
    Promise.all([api.profile(username), api.matches(username, { limit: 5 }), api.leaderboard(100)])
      .then(([p, m, lb]) => {
        if (!live) return;
        setProfile(p);
        setRecent(m.items);
        setTop(lb.slice(0, 5));
        setRank(lb.find((e) => e.username === username)?.rank ?? null);
      })
      .catch(() => live && setLoadError(true));
    return () => {
      live = false;
    };
  }, [username]);

  const inRoom = isActiveRoom(race);

  function submitCode(e: FormEvent, mode: 'join' | 'spectate') {
    e.preventDefault();
    if (!ROOM_CODE_RE.test(code)) {
      setCodeError('Room codes are 6 letters and digits, like 7KQ2MX.');
      return;
    }
    setCodeError(null);
    request.go({ type: mode, roomCode: code });
  }

  return (
    <Container>
      <h1 className="text-[26px] font-bold">Welcome back, {username}</h1>

      {inRoom ? (
        <Card className="mt-6 mb-8 flex flex-wrap items-center justify-between gap-4 px-6 py-5">
          <div>
            <div className="eyebrow">You're in a room</div>
            <div className="mt-1 font-mono text-xl">{race.room!.roomCode}</div>
          </div>
          <Button variant="primary" onClick={() => navigate('/room')}>
            Go back to the room
          </Button>
        </Card>
      ) : (
        <Card className="mt-6 mb-8 grid gap-7 px-6 py-6 md:grid-cols-[1fr_1px_1fr]">
          <div>
            <div className="eyebrow">New race</div>
            <h2 className="mt-2 text-base font-semibold">Create a room</h2>
            <p className="mt-1.5 mb-4 text-[13px] text-muted">You get a room code and an invite link to share. The race starts when 2 to 8 players are ready.</p>
            <Button variant="primary" onClick={() => request.go({ type: 'create' })} disabled={request.busy}>
              Create a room
            </Button>
          </div>
          <div className="hidden bg-line md:block" />
          <form onSubmit={(e) => submitCode(e, 'join')} noValidate>
            <div className="eyebrow">Have a code?</div>
            <h2 className="mt-2 text-base font-semibold">Join a room</h2>
            <p className="mt-1.5 mb-4 text-[13px] text-muted">Enter the six-letter code a friend sent you, or watch their race as a spectator.</p>
            <label htmlFor="room-code" className="sr-only">
              Room code
            </label>
            <div className="flex flex-wrap gap-2">
              <input
                id="room-code"
                value={code}
                onChange={(e) => {
                  setCode(normalizeRoomCode(e.target.value));
                  setCodeError(null);
                }}
                placeholder="7KQ2MX"
                autoComplete="off"
                autoCapitalize="characters"
                spellCheck={false}
                aria-invalid={codeError ? true : undefined}
                aria-describedby={codeError ? 'room-code-error' : undefined}
                className="h-[38px] w-[170px] rounded-md border border-line bg-bg2 px-3 font-mono text-base tracking-[0.35em] placeholder:text-dim focus:border-amber focus:outline-none"
              />
              <Button type="submit" variant="primary" disabled={request.busy}>
                Join
              </Button>
              <Button onClick={(e) => submitCode(e, 'spectate')} disabled={request.busy}>
                Watch
              </Button>
            </div>
            {codeError && (
              <p id="room-code-error" className="mt-1.5 text-xs text-bad">
                {codeError}
              </p>
            )}
          </form>
        </Card>
      )}
      {request.error && (
        <div className="-mt-4 mb-6">
          <ErrorBox>{request.error}</ErrorBox>
        </div>
      )}

      {loadError && <ErrorBox>Could not load your races. Try reloading the page.</ErrorBox>}

      <div className="grid gap-6 md:grid-cols-[1fr_300px]">
        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-semibold">Your recent races</h2>
            <Link to={`/u/${username}`} className="text-[13px]">
              Full history
            </Link>
          </div>
          <Card>
            {recent === null ? (
              <div className="p-4">
                <Spinner />
              </div>
            ) : recent.length === 0 ? (
              <p className="p-4 text-[13px] text-muted">No finished races yet. Create a room and invite someone.</p>
            ) : (
              <ul>
                {recent.map((m) => (
                  <li key={m.matchId} className="flex items-center gap-3.5 border-b border-line px-4 py-3 last:border-b-0">
                    <span className="w-12 font-mono text-[13px]">
                      {ordinal(m.rank)}
                      <span className="text-dim">/{m.players}</span>
                    </span>
                    <div className="min-w-0 flex-1">
                      <Link to={`/matches/${m.matchId}`} className="font-medium text-ink no-underline hover:underline">
                        {m.problem.title}
                      </Link>
                      <div className="flex items-center gap-1.5 overflow-hidden text-[11px] whitespace-nowrap text-muted">
                        vs <Opponents list={m.opponents} /> · {shortDate(m.startedAt)}
                      </div>
                    </div>
                    <HistoryResult item={m} />
                    <span className="w-11 text-right font-mono text-[13px]">
                      <Delta value={m.ratingAfter - m.ratingBefore} />
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </section>

        <aside>
          <h2 className="mb-3 text-base font-semibold">Your rating</h2>
          <Card className="px-[18px] py-4">
            {profile ? (
              <>
                <div className="flex items-baseline justify-between">
                  <span className="font-mono text-[30px] font-medium">{num(profile.rating)}</span>
                  {rank !== null && <span className="text-[13px] text-muted">rank #{rank}</span>}
                </div>
                <div className="mt-3.5 grid grid-cols-3 gap-2">
                  {[
                    [profile.gamesPlayed, 'races'],
                    [profile.wins, 'wins'],
                    [profile.solves, 'solves'],
                  ].map(([v, l]) => (
                    <div key={l} className="rounded-md border border-line bg-bg2 px-2.5 py-2">
                      <b className="block font-mono text-base font-medium">{v}</b>
                      <span className="text-[11px] text-muted">{l}</span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <Spinner />
            )}
          </Card>

          <div className="mt-6 mb-3 flex items-center justify-between">
            <h2 className="text-base font-semibold">Top players</h2>
            <Link to="/leaderboard" className="text-[13px]">
              Leaderboard
            </Link>
          </div>
          <Card>
            {top === null ? (
              <div className="p-4">
                <Spinner />
              </div>
            ) : top.length === 0 ? (
              <p className="p-4 text-[13px] text-muted">Nobody has finished a race yet.</p>
            ) : (
              <ol>
                {top.map((p) => (
                  <li key={p.username} className="flex items-center gap-2.5 border-b border-line px-4 py-2 text-[13px] last:border-b-0">
                    <span className="font-mono text-dim">{p.rank}</span>
                    <PlayerAvatar name={p.username} avatar={p.avatar} size={20} />
                    <Link to={`/u/${p.username}`} className="flex-1 text-ink no-underline hover:underline">
                      {p.username}
                    </Link>
                    <span className="font-mono">{num(p.rating)}</span>
                  </li>
                ))}
              </ol>
            )}
          </Card>
        </aside>
      </div>
    </Container>
  );
}
