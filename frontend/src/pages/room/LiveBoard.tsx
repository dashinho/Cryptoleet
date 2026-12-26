import { Badge, Bar, cx, PlayerAvatar } from '../../components/ui';
import { clock } from '../../lib/format';
import { boardRows, type RaceState } from '../../lib/race';
import { PENALTY_S } from '../../lib/rules';

export function LiveBoard({ race, live }: { race: RaceState; live: boolean }) {
  const rows = boardRows(race);
  const total = race.testsTotal;
  return (
    <section aria-labelledby="board-title" className="flex h-full min-h-0 flex-col">
      <div className="mb-2 flex items-center justify-between">
        <h2 id="board-title" className="label">
          Live board
        </h2>
        {live && <span className="text-[11px] text-ok">● live</span>}
      </div>
      <ol className="min-h-0 flex-1 overflow-y-auto" aria-live="polite">
        {rows.map((r) => {
          const tests = r.progress?.testsPassed ?? 0;
          const shownTotal = r.progress?.testsTotal ?? total;
          return (
            <li key={r.player.id} className={cx('border-b border-line px-2 py-2 last:border-b-0', r.isMe && 'rounded bg-amber-bg')}>
              <div className="mb-1.5 flex items-center gap-2 text-[13px]">
                <span className="w-3.5 font-mono text-xs text-dim">{r.solved ? r.solved.provisionalRank : '–'}</span>
                <PlayerAvatar name={r.player.username} avatar={r.player.avatar} size={20} />
                <span className={cx('min-w-0 flex-1 truncate', (r.player.forfeited || !r.player.connected) && !r.solved && 'text-dim')}>
                  {r.player.username}
                  {r.isMe && <span className="text-muted"> (you)</span>}
                </span>
                {r.solved ? (
                  <span title={`Solve time ${clock(r.solved.solveTimeMs)} plus penalties`}>
                    <Badge tone="ok">{clock(r.solved.adjustedTimeMs)}</Badge>
                  </span>
                ) : r.player.forfeited ? (
                  <span className="font-mono text-[11px] text-dim">forfeited</span>
                ) : !r.player.connected ? (
                  <span className="font-mono text-[11px] text-amber">away</span>
                ) : (
                  <span className="shrink-0 font-mono text-[11px] text-muted">
                    {tests}
                    {shownTotal !== null && `/${shownTotal}`} · {r.progress?.attempts ?? 0} {r.progress?.attempts === 1 ? 'try' : 'tries'}
                  </span>
                )}
              </div>
              <Bar value={r.solved ? 1 : shownTotal ? tests / shownTotal : 0} tone={r.solved ? 'ok' : 'amber'} />
            </li>
          );
        })}
      </ol>
      <p className="mt-3 text-[11px] leading-relaxed text-muted">
        Times are solve time + {PENALTY_S} s per rejected submit. Ranks are provisional until the race ends. You see test counts, never code.
      </p>
    </section>
  );
}
