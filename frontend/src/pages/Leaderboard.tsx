import { useEffect, useState } from 'react';
import { Link } from 'react-router';
import { Container } from '../components/Layout';
import { Card, ErrorBox, PageTitle, PlayerAvatar, Spinner, cx } from '../components/ui';
import { api, type LeaderboardEntry } from '../lib/api';
import { num } from '../lib/format';
import { useAuth } from '../state/auth';

export function Leaderboard() {
  const { user } = useAuth();
  const [players, setPlayers] = useState<LeaderboardEntry[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    api
      .leaderboard(100)
      .then((p) => live && setPlayers(p))
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, []);

  const podium = players?.slice(0, 3) ?? [];
  const rest = players?.slice(3) ?? [];

  return (
    <Container>
      <PageTitle title="Leaderboard" sub="Every player with at least one finished race, by Elo rating. Everyone starts at 1,200." />
      {failed && (
        <div className="mt-6">
          <ErrorBox>Could not load the leaderboard. Try reloading the page.</ErrorBox>
        </div>
      )}
      {!players && !failed && (
        <div className="mt-6">
          <Spinner />
        </div>
      )}
      {players && players.length === 0 && <p className="mt-6 text-muted">Nobody has finished a race yet.</p>}

      {podium.length > 0 && (
        <ol className="mt-6 mb-7 grid gap-3.5 md:grid-cols-3">
          {podium.map((p) => (
            <li key={p.username}>
              <Card className={cx('flex items-center gap-3.5 px-[18px] py-4', p.username === user?.username && 'border-[#5c4416] bg-amber-bg')}>
                <span className="w-6 font-mono text-[26px] font-semibold text-amber">{p.rank}</span>
                <PlayerAvatar name={p.username} avatar={p.avatar} size={40} />
                <div className="min-w-0 flex-1">
                  <Link to={`/u/${p.username}`} className="font-semibold text-ink no-underline hover:underline">
                    {p.username}
                  </Link>
                  <div className="text-[11px] text-muted">{p.gamesPlayed} races</div>
                </div>
                <span className="font-mono text-lg">{num(p.rating)}</span>
              </Card>
            </li>
          ))}
        </ol>
      )}

      {rest.length > 0 && (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line text-left">
                <th scope="col" className="label w-[70px] px-4 py-3 font-medium">
                  Rank
                </th>
                <th scope="col" className="label px-4 py-3 font-medium">
                  Player
                </th>
                <th scope="col" className="label px-4 py-3 text-right font-medium">
                  Races
                </th>
                <th scope="col" className="label px-4 py-3 text-right font-medium">
                  Elo rating
                </th>
              </tr>
            </thead>
            <tbody>
              {rest.map((p) => {
                const me = p.username === user?.username;
                return (
                  <tr key={p.username} className={cx('border-b border-line last:border-b-0', me && 'bg-amber-bg')}>
                    <td className="px-4 py-2.5 font-mono">{p.rank}</td>
                    <td className="px-4 py-2.5">
                      <span className="flex items-center gap-2.5">
                        <PlayerAvatar name={p.username} avatar={p.avatar} size={24} />
                        <Link to={`/u/${p.username}`} className="text-ink no-underline hover:underline">
                          {p.username}
                        </Link>
                        {me && <span className="text-muted">(you)</span>}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono">{p.gamesPlayed}</td>
                    <td className="px-4 py-2.5 text-right font-mono">{num(p.rating)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}
    </Container>
  );
}
