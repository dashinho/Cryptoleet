import { Link } from 'react-router';
import { clock } from '../lib/format';
import { Badge, Card, cx, Delta, PlayerAvatar } from './ui';

export interface RankingRow {
  key: string;
  username: string;
  avatar: string | null;
  isMe: boolean;
  rank: number;
  solved: boolean;
  forfeited: boolean;
  solveTimeMs: number | null;
  adjustedTimeMs: number | null;
  testsPassed: number;
  testsTotal: number | null;
  ratingDelta: number | null;
  achievements: string[];
}

export function RankingTable({ rows }: { rows: RankingRow[] }) {
  return (
    <Card className="overflow-x-auto">
      <table className="w-full min-w-[640px] border-collapse text-sm">
        <thead>
          <tr className="border-b border-line text-left">
            {['#', 'Player', 'Result', 'Solve time', 'Penalty', 'Time', 'Tests', 'Rating'].map((h, i) => (
              <th key={h} scope="col" className={cx('label px-4 py-3 font-medium', i >= 3 && 'text-right')}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const penalty = r.solveTimeMs !== null && r.adjustedTimeMs !== null ? r.adjustedTimeMs - r.solveTimeMs : null;
            return (
              <tr key={r.key} className={cx('border-b border-line last:border-b-0', r.isMe && 'bg-amber-bg')}>
                <td className="px-4 py-2.5 font-mono">{r.rank}</td>
                <td className="px-4 py-2.5">
                  <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                    <span className="inline-flex items-center gap-2 whitespace-nowrap">
                      <PlayerAvatar name={r.username} avatar={r.avatar} size={24} />
                      <Link to={`/u/${r.username}`} className="text-ink no-underline hover:underline">
                        {r.username}
                      </Link>
                      {r.isMe && <span className="text-muted">(you)</span>}
                    </span>
                    {r.achievements.map((a) => (
                      <span key={a} className="inline-flex h-[22px] items-center rounded-full bg-amber-bg px-2 text-[11.5px] font-medium text-amber">
                        ★ {a}
                      </span>
                    ))}
                  </span>
                </td>
                <td className="px-4 py-2.5">
                  {r.solved ? <Badge tone="ok">SOLVED</Badge> : r.forfeited ? <Badge tone="outline">FORFEITED</Badge> : <Badge tone="bad">NOT SOLVED</Badge>}
                </td>
                <td className="px-4 py-2.5 text-right font-mono">{r.solveTimeMs !== null ? clock(r.solveTimeMs) : <span className="text-dim">—</span>}</td>
                <td className="px-4 py-2.5 text-right font-mono">{penalty !== null ? (penalty > 0 ? `+${clock(penalty)}` : '—') : <span className="text-dim">—</span>}</td>
                <td className="px-4 py-2.5 text-right font-mono">{r.adjustedTimeMs !== null ? clock(r.adjustedTimeMs) : <span className="text-dim">—</span>}</td>
                <td className="px-4 py-2.5 text-right font-mono">
                  {r.testsPassed}
                  {r.testsTotal !== null && `/${r.testsTotal}`}
                </td>
                <td className="px-4 py-2.5 text-right font-mono">{r.ratingDelta === null ? <span className="text-dim">—</span> : <Delta value={r.ratingDelta} />}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Card>
  );
}
