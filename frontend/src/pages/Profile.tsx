import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router';
import { ErrorBoundary } from '../components/ErrorBoundary';
import { Container } from '../components/Layout';
import { SkillsCard } from '../components/SkillsCard';
import { Button, ButtonLink, Card, Delta, ErrorBox, HistoryResult, Opponents, PlayerAvatar, Spinner, cx } from '../components/ui';
import { ACHIEVEMENTS } from '../lib/achievements';
import { api, ApiError, type HistoryItem, type Profile as ProfileData } from '../lib/api';
import { clock, monthYear, num, shortDate } from '../lib/format';
import { useAuth } from '../state/auth';
import { NotFound } from './NotFound';

/** Rating after each of the last races, oldest first, as a small line. */
function Sparkline({ items }: { items: HistoryItem[] }) {
  const points = [...items].reverse().slice(-20);
  if (points.length < 2) return null;
  const values = [points[0]!.ratingBefore, ...points.map((p) => p.ratingAfter)];
  const min = Math.min(...values);
  const max = Math.max(...values);
  const w = 150;
  const h = 40;
  const coords = values.map((v, i) => `${(i / (values.length - 1)) * w},${max === min ? h / 2 : h - 4 - ((v - min) / (max - min)) * (h - 8)}`);
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} role="img" aria-label={`Rating over the last ${points.length} races, from ${values[0]} to ${values.at(-1)}`}>
      <polyline fill="none" stroke="var(--color-amber)" strokeWidth="2" strokeLinejoin="round" points={coords.join(' ')} />
    </svg>
  );
}

export function Profile() {
  const { username = '' } = useParams();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [profile, setProfile] = useState<ProfileData | null>(null);
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [rank, setRank] = useState<number | null>(null);
  const [state, setState] = useState<'loading' | 'ok' | 'missing' | 'error'>('loading');
  const [loadingMore, setLoadingMore] = useState(false);
  const [moreFailed, setMoreFailed] = useState(false);
  const isMe = user?.username === username;

  useEffect(() => {
    let live = true;
    setState('loading');
    Promise.all([api.profile(username), api.matches(username, { limit: 20 }), api.leaderboard(100)])
      .then(([p, m, lb]) => {
        if (!live) return;
        setProfile(p);
        setItems(m.items);
        setCursor(m.nextCursor);
        setRank(lb.find((e) => e.username === username)?.rank ?? null);
        setState('ok');
      })
      .catch((err) => live && setState(err instanceof ApiError && (err.status === 404 || err.status === 400) ? 'missing' : 'error'));
    return () => {
      live = false;
    };
  }, [username]);

  async function more() {
    if (!cursor) return;
    setLoadingMore(true);
    setMoreFailed(false);
    try {
      const m = await api.matches(username, { limit: 20, before: cursor });
      setItems((xs) => [...xs, ...m.items]);
      setCursor(m.nextCursor);
    } catch {
      setMoreFailed(true);
    } finally {
      setLoadingMore(false);
    }
  }

  if (state === 'missing') return <NotFound what="player" />;
  if (state === 'error')
    return (
      <Container>
        <ErrorBox>Could not load this profile. Try reloading the page.</ErrorBox>
      </Container>
    );
  if (!profile)
    return (
      <Container>
        <Spinner />
      </Container>
    );

  const earned = new Map(profile.achievements.map((a) => [a.code, a]));

  return (
    <Container>
      <div className="flex flex-wrap items-center gap-[18px]">
        <PlayerAvatar name={profile.username} avatar={profile.avatar} size={64} />
        <div className="flex-1">
          <h1 className="text-[26px] font-bold">{profile.username}</h1>
          <div className="text-muted">
            Joined {monthYear(profile.joinedAt)}
            {rank !== null && ` · rank #${rank} on the leaderboard`}
          </div>
        </div>
        {isMe && (
          <div className="flex gap-2">
            <ButtonLink to="/avatars">Change avatar</ButtonLink>
            <Button
              onClick={() => {
                void logout().then(() => navigate('/'));
              }}
            >
              Log out
            </Button>
          </div>
        )}
      </div>

      <div className="mt-6 mb-8 grid grid-cols-2 gap-3.5 md:grid-cols-[1.4fr_1fr_1fr_1fr_1fr]">
        <Card className="col-span-2 px-[18px] py-4 md:col-span-1">
          <div className="flex justify-between text-[13px] text-muted">
            <span>Elo rating</span>
            {items.length >= 2 && <span className="text-[11px] text-dim">last races</span>}
          </div>
          <div className="flex items-end justify-between">
            <span className="mt-1 font-mono text-[28px] font-medium">{num(profile.rating)}</span>
            <Sparkline items={items} />
          </div>
        </Card>
        {[
          ['Races', profile.gamesPlayed],
          ['Wins', profile.wins],
          // A win is finishing first by solving; every other finished race is a loss.
          ['Losses', profile.gamesPlayed - profile.wins],
          ['Solves', profile.solves],
        ].map(([l, v]) => (
          <Card key={l} className="px-[18px] py-4">
            <div className="text-[13px] text-muted">{l}</div>
            <div className="mt-1 font-mono text-[28px] font-medium">{v}</div>
          </Card>
        ))}
      </div>

      {/* A drawing bug must never cost the rest of the profile. */}
      <ErrorBoundary>
        <SkillsCard profile={profile} isMe={isMe} />
      </ErrorBoundary>

      <h2 className="text-base font-semibold">
        Achievements{' '}
        <span className="font-normal text-muted">
          {profile.achievements.length} of {ACHIEVEMENTS.length}
        </span>
      </h2>
      <ul className="mt-3 mb-8 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {ACHIEVEMENTS.map((a) => {
          const got = earned.get(a.code);
          return (
            <li key={a.code}>
              <Card className={cx('h-full px-3.5 py-3.5', !got && 'opacity-50')}>
                <div className={cx('mb-2.5 grid h-[34px] w-[34px] place-items-center rounded-full', got ? 'bg-amber-bg text-amber' : 'bg-[#232831] text-dim')} aria-hidden>
                  ★
                </div>
                <b className="text-[13.5px]">{got?.name ?? a.name}</b>
                <p className="mt-0.5 text-xs leading-snug text-muted">{got?.description ?? a.description}</p>
                <div className="mt-2 font-mono text-[11px] text-dim">{got ? shortDate(got.earnedAt) : 'not yet'}</div>
              </Card>
            </li>
          );
        })}
      </ul>

      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-base font-semibold">Match history</h2>
        <span className="text-xs text-muted">Finished races, newest first</span>
      </div>
      <Card className="overflow-x-auto">
        {items.length === 0 ? (
          <p className="p-4 text-[13px] text-muted">No finished races yet.</p>
        ) : (
          <table className="w-full min-w-[640px] text-sm">
            <thead>
              <tr className="border-b border-line text-left">
                {['Date', 'Problem', 'Opponents', 'Place', 'Result', 'Time', 'Rating'].map((h, i) => (
                  <th key={h} scope="col" className={cx('label px-4 py-3 font-medium', (i === 3 || i >= 5) && 'text-right')}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((m) => (
                <tr key={m.matchId} className="border-b border-line last:border-b-0">
                  <td className="px-4 py-2.5 font-mono text-xs">{shortDate(m.startedAt)}</td>
                  <td className="px-4 py-2.5">
                    <Link to={`/matches/${m.matchId}`} className="text-ink no-underline hover:underline">
                      {m.problem.title}
                    </Link>
                  </td>
                  <td className="px-4 py-2.5 text-xs whitespace-nowrap text-muted">
                    <Opponents list={m.opponents} />
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono">
                    {m.rank}/{m.players}
                  </td>
                  <td className="px-4 py-2.5">
                    <HistoryResult item={m} />
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono">{m.adjustedTimeMs !== null ? clock(m.adjustedTimeMs) : <span className="text-dim">—</span>}</td>
                  <td className="px-4 py-2.5 text-right font-mono">
                    <Delta value={m.ratingAfter - m.ratingBefore} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      {cursor && (
        <div className="mt-4 text-center">
          {moreFailed && <p className="mb-2 text-[13px] text-bad">Could not load older races. Try again.</p>}
          <Button size="sm" onClick={() => void more()} disabled={loadingMore}>
            {loadingMore ? 'Loading…' : 'Show older races'}
          </Button>
        </div>
      )}
    </Container>
  );
}
