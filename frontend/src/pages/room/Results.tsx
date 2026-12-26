import { useNavigate } from 'react-router';
import { Container } from '../../components/Layout';
import { RankingTable, type RankingRow } from '../../components/RankingTable';
import { Button, ButtonLink, Card, PageTitle, PlayerAvatar } from '../../components/ui';
import { achievementName, ACHIEVEMENTS } from '../../lib/achievements';
import { clock, ordinal, signed } from '../../lib/format';
import { PENALTY_S } from '../../lib/rules';
import { useGame } from '../../state/game';
import { useRoomRequest } from '../useRoomRequest';

export function Results() {
  const { race, reset } = useGame();
  const navigate = useNavigate();
  const request = useRoomRequest();
  const over = race.raceOver!;
  const room = race.room!;
  const players = new Map(room.players.map((p) => [p.id, p]));
  const meId = race.me?.id;

  const rows: RankingRow[] = over.ranking.map((r) => ({
    key: r.playerId,
    username: players.get(r.playerId)?.username ?? 'unknown',
    avatar: players.get(r.playerId)?.avatar ?? null,
    isMe: r.playerId === meId,
    rank: r.rank,
    solved: r.solved,
    forfeited: r.forfeited,
    solveTimeMs: r.solveTimeMs,
    adjustedTimeMs: r.adjustedTimeMs,
    testsPassed: r.testsPassed,
    testsTotal: race.testsTotal,
    ratingDelta: over.ratingDeltas[r.playerId] ?? null,
    achievements: (over.achievements[r.playerId] ?? []).map(achievementName),
  }));

  const mine = over.ranking.find((r) => r.playerId === meId);
  const myDelta = meId ? over.ratingDeltas[meId] : undefined;
  const myAchievements = meId ? (over.achievements[meId] ?? []) : [];
  // Only avatars this race unlocked: the server reports each unlock once.
  const myNewAvatars = meId ? (over.avatars[meId] ?? []) : [];
  const penaltyMs = mine?.solveTimeMs != null && mine.adjustedTimeMs != null ? mine.adjustedTimeMs - mine.solveTimeMs : 0;

  return (
    <Container>
      <PageTitle
        eyebrow="Race over"
        title={`${race.problem?.title ?? 'Race'} · Final results`}
        sub={`Room ${room.roomCode} · ${over.ranking.length} players`}
        actions={
          <>
            <Button
              onClick={() => {
                reset();
                navigate('/home');
              }}
            >
              Back to home
            </Button>
            <Button variant="primary" onClick={() => request.go({ type: 'create' })} disabled={request.busy}>
              Create a new room
            </Button>
          </>
        }
      />

      {myNewAvatars.length > 0 && (
        <Card className="mt-6 flex flex-wrap items-center gap-4 border-[#5c4416] bg-amber-bg px-[18px] py-4">
          <div className="flex gap-2">
            {myNewAvatars.map((a) => (
              <PlayerAvatar key={a.code} name={a.name} avatar={a.code} size={56} />
            ))}
          </div>
          <div role="status" className="min-w-[200px] flex-1">
            <div className="font-semibold">{myNewAvatars.length === 1 ? 'New avatar unlocked!' : `${myNewAvatars.length} new avatars unlocked!`}</div>
            <div className="mt-0.5 text-[13px] text-muted">
              Congratulations, you earned <b className="text-ink">{myNewAvatars.map((a) => a.name).join(', ')}</b>. It's yours to keep.
            </div>
          </div>
          <ButtonLink to="/avatars" size="sm">
            See your avatars
          </ButtonLink>
        </Card>
      )}

      {mine && (
        <div className="mt-6 mb-8 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          <Card className="px-[18px] py-4">
            <div className="text-[13px] text-muted">Your placing</div>
            <div className="mt-1.5 font-mono text-[30px] font-medium">
              {ordinal(mine.rank)} <span className="font-sans text-[13px] text-muted">of {over.ranking.length}</span>
            </div>
          </Card>
          <Card className="px-[18px] py-4">
            <div className="text-[13px] text-muted">Your time</div>
            <div className="mt-1.5 font-mono text-[30px] font-medium">{mine.adjustedTimeMs !== null ? clock(mine.adjustedTimeMs) : '—'}</div>
            <div className="text-[11px] text-muted">
              {mine.solveTimeMs !== null
                ? `${clock(mine.solveTimeMs)} + ${Math.round(penaltyMs / 1000 / PENALTY_S)} rejected × ${PENALTY_S} s`
                : mine.forfeited
                  ? 'Forfeited'
                  : `Not solved · best ${mine.testsPassed} tests`}
            </div>
          </Card>
          <Card className="px-[18px] py-4">
            <div className="text-[13px] text-muted">Rating</div>
            <div className={`mt-1.5 font-mono text-[30px] font-medium ${myDelta && myDelta > 0 ? 'text-ok' : myDelta && myDelta < 0 ? 'text-bad' : ''}`}>
              {myDelta !== undefined ? signed(myDelta) : '—'}
            </div>
          </Card>
          <Card className="px-[18px] py-4">
            <div className="text-[13px] text-muted">{myAchievements.length ? 'Achievement unlocked' : 'Achievements'}</div>
            {myAchievements.length ? (
              myAchievements.map((code) => (
                <div key={code} className="mt-2">
                  <span className="inline-flex h-[22px] items-center rounded-full bg-amber-bg px-2 text-[11.5px] font-medium text-amber">★ {achievementName(code)}</span>
                  <div className="mt-1 text-[11px] text-muted">{ACHIEVEMENTS.find((a) => a.code === code)?.description}</div>
                </div>
              ))
            ) : (
              <div className="mt-2 text-[13px] text-muted">None new this race.</div>
            )}
          </Card>
        </div>
      )}

      {request.error && <p className="mb-4 text-[13px] text-bad">{request.error}</p>}

      <div className="mt-6 mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold">Final ranking</h2>
        <span className="text-xs text-muted">Solvers by time + {PENALTY_S} s per rejected submit; then by most hidden tests passed.</span>
      </div>
      <RankingTable rows={rows} />
      <p className="mt-4 text-[13px] text-muted">
        Time runs from the reveal to when the server <b>received</b> your accepted submission, not when the judge finished. Compile errors add no penalty.
      </p>
    </Container>
  );
}
