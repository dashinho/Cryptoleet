import { useEffect, useState } from 'react';
import { useParams } from 'react-router';
import { Container } from '../components/Layout';
import { Markdown } from '../components/Markdown';
import { RankingTable } from '../components/RankingTable';
import { BandBadge, Card, ErrorBox, PageTitle, Spinner } from '../components/ui';
import { api, ApiError, type Match } from '../lib/api';
import { bandOf, fullDate, num } from '../lib/format';
import { useAuth } from '../state/auth';
import { NotFound } from './NotFound';

export function MatchDetail() {
  const { id = '' } = useParams();
  const { user } = useAuth();
  const [match, setMatch] = useState<Match | null>(null);
  const [state, setState] = useState<'loading' | 'ok' | 'missing' | 'error'>('loading');

  useEffect(() => {
    let live = true;
    api
      .match(id)
      .then((m) => {
        if (!live) return;
        setMatch(m);
        setState('ok');
      })
      .catch((err) => live && setState(err instanceof ApiError && (err.status === 404 || err.status === 400) ? 'missing' : 'error'));
    return () => {
      live = false;
    };
  }, [id]);

  if (state === 'missing') return <NotFound what="race" />;
  if (state === 'error')
    return (
      <Container>
        <ErrorBox>Could not load this race. Try reloading the page.</ErrorBox>
      </Container>
    );
  if (!match)
    return (
      <Container>
        <Spinner />
      </Container>
    );

  return (
    <Container>
      <PageTitle eyebrow="Finished race" title={match.problem.title} sub={`${match.players.length} players · ${fullDate(match.startedAt)}`} />
      <Card className="mt-6 mb-6 flex flex-wrap items-center gap-3 px-[18px] py-3.5 text-[13px]">
        <span className="text-muted">Problem difficulty</span>
        <BandBadge band={bandOf(match.problem.estimatedDifficulty)} />
        <span className="font-mono">estimated {num(match.problem.estimatedDifficulty)}</span>
      </Card>
      <RankingTable
        rows={match.players.map((p) => ({
          key: p.username,
          username: p.username,
          avatar: p.avatar,
          isMe: p.username === user?.username,
          rank: p.rank,
          solved: p.solved,
          forfeited: p.forfeited,
          solveTimeMs: p.solveTimeMs,
          adjustedTimeMs: p.adjustedTimeMs,
          testsPassed: p.testsPassed,
          testsTotal: null,
          ratingDelta: p.ratingAfter - p.ratingBefore,
          achievements: [],
        }))}
      />
      {match.problem.statementMd && (
        <section className="mt-8">
          <h2 className="mb-3 text-base font-semibold">Statement</h2>
          <Card className="px-5 py-4">
            <Markdown>{match.problem.statementMd}</Markdown>
          </Card>
          <p className="mt-2 text-xs text-muted">Shown because you raced this problem.</p>
        </section>
      )}
    </Container>
  );
}
