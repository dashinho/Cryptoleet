// The race: statement, editor, Run/Submit, own results and the live board.
// Desktop: three columns. Narrow screens: Problem / Code / Board tabs.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router';
import { CodeEditor } from '../../components/CodeEditor';
import { Markdown } from '../../components/Markdown';
import { BandBadge, Button, cx, VerdictBadge, verdictTitle } from '../../components/ui';
import { clock, countdown } from '../../lib/format';
import { languageInfo } from '../../lib/languages';
import { MAX_CODE_BYTES, type ProblemMessage } from '../../lib/protocol';
import { canSubmit, myPlayer, type RaceState } from '../../lib/race';
import { PENALTY_S, SUBMIT_COOLDOWN_MS } from '../../lib/rules';
import { codeBytes } from '../../lib/validation';
import { useGame, useServerTime } from '../../state/game';
import { LiveBoard } from './LiveBoard';

type Tab = 'problem' | 'code' | 'board';

const draftKey = (problemId: string, lang: string) => `cl:draft:${problemId}:${lang}`;

function readDraft(problemId: string, lang: string): string {
  try {
    return localStorage.getItem(draftKey(problemId, lang)) ?? languageInfo(lang).template;
  } catch {
    return languageInfo(lang).template;
  }
}

/** The last language the player picked; null if none or if storage is blocked. */
function readSavedLanguage(): string | null {
  try {
    return localStorage.getItem('cl:lang');
  } catch {
    return null;
  }
}

function Statement({ problem, testsTotal }: { problem: ProblemMessage; testsTotal: number | null }) {
  return (
    <div className="text-[13px]">
      <div className="label mb-2">Problem</div>
      <Markdown>{problem.statementMd}</Markdown>
      <h3 className="label mt-4 mb-1.5">Samples</h3>
      {problem.samples.map((s, i) => (
        <div key={i} className="mb-2 grid grid-cols-2 gap-2">
          <div>
            <div className="mb-0.5 text-[11px] text-muted">input {i + 1}</div>
            <pre className="overflow-x-auto rounded-[5px] border border-line bg-panel px-2.5 py-2 font-mono text-xs">{s.input}</pre>
          </div>
          <div>
            <div className="mb-0.5 text-[11px] text-muted">output {i + 1}</div>
            <pre className="overflow-x-auto rounded-[5px] border border-line bg-panel px-2.5 py-2 font-mono text-xs">{s.output}</pre>
          </div>
        </div>
      ))}
      <p className="mt-2 text-[11px] text-muted">
        Limits: {problem.limits.timeMs / 1000} s · {problem.limits.memoryMb} MB per test
        {testsTotal !== null && ` · ${testsTotal} hidden tests`}
      </p>
    </div>
  );
}

function OutputPanel({ race }: { race: RaceState }) {
  const run = race.runResult;
  return (
    <div className="grid min-h-0 grid-cols-1 border-t border-line sm:h-[196px] sm:grid-cols-2">
      <section className="min-h-0 overflow-y-auto px-4 py-3" aria-live="polite">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="label">Run · samples</h2>
          <span className="text-[11px] text-dim">only you see this</span>
        </div>
        {race.runPending ? (
          <p className="text-xs text-info">Running on the samples…</p>
        ) : !run ? (
          <p className="text-xs text-muted">Run checks your code on the sample tests. Runs never count toward penalties.</p>
        ) : run.verdict === 'CE' ? (
          <>
            <VerdictBadge verdict="CE" />
            <pre className="mt-2 font-mono text-[11px] whitespace-pre-wrap text-muted">{run.compileOutput}</pre>
          </>
        ) : (
          <>
            {run.tests.map((t, i) => (
              <div key={i} className="flex items-start gap-2 border-b border-line py-1.5 text-xs last:border-b-0">
                {t.passed ? <VerdictBadge verdict="AC" /> : <VerdictBadge verdict={run.verdict === 'AC' ? 'WA' : run.verdict} />}
                <div className="min-w-0 flex-1">
                  Sample {i + 1} · output <code className="font-mono">{t.stdout.length > 60 ? `${t.stdout.slice(0, 60)}…` : t.stdout || '(empty)'}</code>
                </div>
              </div>
            ))}
            {run.verdict === 'AC' && <p className="mt-2 text-[11px] text-muted">Samples pass. Submit to run the hidden tests.</p>}
          </>
        )}
      </section>
      <section className="min-h-0 overflow-y-auto border-t border-line px-4 py-3 sm:border-t-0 sm:border-l" aria-live="polite">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="label">Your submissions</h2>
          <span className="text-[11px] text-dim">one every {SUBMIT_COOLDOWN_MS / 1000} s</span>
        </div>
        {race.pendingSubmits.length > 0 && <p className="mb-1 text-xs text-info">Sending…</p>}
        {race.submissions.length === 0 && race.pendingSubmits.length === 0 && <p className="text-xs text-muted">Submit runs the hidden tests. Rejected submits add {PENALTY_S} s; compile errors don't.</p>}
        {race.submissions.map((s, i) => {
          const n = race.submissions.length - i;
          const at = race.room?.startsAt != null ? clock(s.receivedAt - race.room.startsAt) : '';
          return (
            <div key={s.submissionId} className="flex items-start gap-2 border-b border-line py-1.5 text-xs last:border-b-0">
              <VerdictBadge verdict={s.verdict} />
              <div className="min-w-0 flex-1">
                #{n} · {at}
                {s.lang && ` · ${languageInfo(s.lang).label}`}
                <div className="text-[11px] text-muted">
                  {s.verdict === 'pending'
                    ? 'Waiting for the judge…'
                    : s.verdict === 'dropped'
                      ? "Couldn't be judged. It doesn't count; submit again."
                      : s.verdict === 'CE'
                        ? 'Compile error · no penalty'
                        : s.verdict === 'AC'
                          ? `Accepted · ${s.testsTotal ?? ''} of ${s.testsTotal ?? ''} hidden tests`
                          : `${verdictTitle(s.verdict)} · ${s.testsPassed ?? 0} of ${s.testsTotal ?? '?'} hidden tests passed · +${PENALTY_S} s`}
                </div>
                {s.compileOutput && <pre className="mt-1 max-h-24 overflow-auto font-mono text-[11px] whitespace-pre-wrap text-muted">{s.compileOutput}</pre>}
              </div>
            </div>
          );
        })}
      </section>
    </div>
  );
}

export function RaceView() {
  const { race, send, dismiss } = useGame();
  const now = useServerTime(250);
  const room = race.room!;
  const problem = race.problem;
  const isPlayer = race.role === 'player';
  const me = myPlayer(race);
  const mySolve = race.me ? race.solved[race.me.id] : undefined;
  const allowed = canSubmit(race);
  const [tab, setTab] = useState<Tab>(isPlayer ? 'code' : 'board');

  const languages = race.languages.length ? race.languages : ['python3'];
  const [lang, setLang] = useState(() => {
    const saved = readSavedLanguage();
    return saved && languages.includes(saved) ? saved : languages[0]!;
  });
  const codeRef = useRef('');
  const [localError, setLocalError] = useState<string | null>(null);
  const [lastSubmitAt, setLastSubmitAt] = useState(0);
  const [, forceTick] = useState(0);

  const docKey = problem ? `${problem.problemId}:${lang}` : 'none';
  const initialDoc = useMemo(() => (problem ? readDraft(problem.problemId, lang) : ''), [problem, lang]);
  // The editor is recreated for each problem and language; start from its saved draft.
  useEffect(() => {
    codeRef.current = initialDoc;
  }, [docKey, initialDoc]);

  const onChange = useCallback(
    (doc: string) => {
      codeRef.current = doc;
      if (!problem) return;
      try {
        localStorage.setItem(draftKey(problem.problemId, lang), doc);
      } catch {
        // storage full or disabled: the draft just isn't kept
      }
    },
    [problem, lang],
  );

  function check(): string | null {
    const code = codeRef.current;
    if (code.trim().length === 0) return 'Write some code first.';
    if (codeBytes(code) > MAX_CODE_BYTES) return `Your code is over ${MAX_CODE_BYTES / 1024} KB. Shorten it to submit.`;
    return null;
  }

  function run() {
    const err = check();
    setLocalError(err);
    if (err || !allowed || race.runPending) return;
    send({ type: 'run', roomId: room.roomId, lang, code: codeRef.current });
  }

  const cooling = Date.now() - lastSubmitAt < SUBMIT_COOLDOWN_MS;
  useEffect(() => {
    if (!cooling) return;
    const t = setTimeout(() => forceTick((x) => x + 1), SUBMIT_COOLDOWN_MS - (Date.now() - lastSubmitAt) + 10);
    return () => clearTimeout(t);
  }, [cooling, lastSubmitAt]);

  function submit() {
    const err = check();
    setLocalError(err);
    if (err || !allowed || cooling) return;
    if (send({ type: 'submit', roomId: room.roomId, lang, code: codeRef.current })) setLastSubmitAt(Date.now());
  }

  function leave() {
    const text = mySolve
      ? 'Leave the room? Your solve still counts.'
      : 'Leave the race? You forfeit and rank last. This cannot be undone.';
    if (window.confirm(text)) send({ type: 'leave', roomId: room.roomId });
  }

  const remaining = room.endsAt !== null ? room.endsAt - now : 0;

  const actions = (
    <>
      {isPlayer && (
        <>
          <Button onClick={run} disabled={!allowed || race.runPending !== null || !problem}>
            {race.runPending ? 'Running…' : 'Run samples'}
          </Button>
          <Button variant="primary" onClick={submit} disabled={!allowed || cooling || race.pendingSubmits.length > 0 || !problem}>
            Submit
          </Button>
        </>
      )}
      <Button variant="ghost" onClick={isPlayer ? leave : () => send({ type: 'leave', roomId: room.roomId })}>
        {isPlayer ? 'Leave' : 'Stop watching'}
      </Button>
    </>
  );
  const notice = race.notice;

  const statusLine = mySolve
    ? `Solved in ${clock(mySolve.adjustedTimeMs)} · provisional rank ${mySolve.provisionalRank}. Waiting for the others.`
    : me?.forfeited
      ? 'You left this race. You can still watch it.'
      : room.state === 'judging'
        ? "Time's up. Judging the last submissions…"
        : null;

  return (
    <div className="flex h-screen min-h-[560px] flex-col">
      <header className="border-b border-line bg-bg2 px-4 py-2">
        <div className="flex min-h-11 items-center gap-3 sm:gap-4">
          <Link to="/home" className="font-mono text-[17px] font-semibold text-ink no-underline" aria-label="Home (the race keeps going)">
            c<span className="text-amber">l</span>
          </Link>
          <div className="min-w-0 flex-1">
            <div className="truncate text-[11px] text-muted">
              Room {room.roomCode} · {room.players.length} players · {room.spectators} watching
              {!isPlayer && ' · you are watching'}
            </div>
            <div className="flex min-w-0 items-center gap-2 font-semibold">
              <span className="truncate" data-testid="problem-title">
                {problem?.title ?? 'Loading the problem…'}
              </span>
              {problem && <BandBadge band={problem.difficultyBand} />}
            </div>
          </div>
          <span className="hidden text-[11px] text-muted md:inline">{room.state === 'judging' ? 'judging' : 'time left'}</span>
          <span className="font-mono text-[22px] font-semibold text-amber sm:text-[26px]" role="timer" aria-label="Time left">
            {room.state === 'judging' ? '00:00' : countdown(remaining)}
          </span>
          <div className="hidden gap-2 sm:flex">{actions}</div>
        </div>
        <div className="mt-2 flex gap-2 sm:hidden [&>button]:flex-1">{actions}</div>
      </header>

      {(statusLine || notice || localError) && (
        <div className="flex flex-wrap items-center gap-3 border-b border-line bg-panel px-4 py-2 text-[13px]" role="status">
          {statusLine && <span className={mySolve ? 'text-ok' : 'text-muted'}>{statusLine}</span>}
          {(localError || notice) && <span className="text-bad">{localError ?? notice!.message}</span>}
          {notice && (
            <button type="button" className="cursor-pointer text-xs text-muted hover:text-ink" onClick={dismiss}>
              Dismiss
            </button>
          )}
        </div>
      )}

      <nav className="grid grid-cols-3 border-b border-line bg-bg2 lg:hidden" aria-label="Race panels">
        {(['problem', 'code', 'board'] as Tab[])
          .filter((t) => isPlayer || t !== 'code')
          .map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              aria-pressed={tab === t}
              className={cx('cursor-pointer py-3 text-[13px] capitalize', tab === t ? 'text-amber shadow-[inset_0_-2px_0_var(--color-amber)]' : 'text-muted')}
            >
              {t}
            </button>
          ))}
      </nav>

      <div className={cx('grid min-h-0 flex-1', isPlayer ? 'lg:grid-cols-[300px_1fr_250px]' : 'lg:grid-cols-[1fr_320px]')}>
        <aside className={cx('min-h-0 overflow-y-auto border-line px-[18px] py-4 lg:block lg:border-r', tab === 'problem' ? 'block' : 'hidden')}>
          {problem ? <Statement problem={problem} testsTotal={race.testsTotal} /> : <p className="text-muted">The problem appears here.</p>}
        </aside>

        {isPlayer && (
          <section className={cx('min-h-0 min-w-0 flex-col lg:flex', tab === 'code' ? 'flex' : 'hidden')} aria-label="Code">
            <div className="flex h-[42px] items-center gap-3 border-b border-line px-3.5">
              <span className="border-b-2 border-amber py-[11px] font-mono text-[12.5px]">{languageInfo(lang).fileName}</span>
              <div className="flex-1" />
              <label htmlFor="lang" className="sr-only">
                Language
              </label>
              <select
                id="lang"
                value={lang}
                onChange={(e) => {
                  setLang(e.target.value);
                  try {
                    localStorage.setItem('cl:lang', e.target.value);
                  } catch {
                    // ignore
                  }
                }}
                className="h-[30px] rounded-md border border-line bg-panel px-2.5 text-[13px] text-ink"
              >
                {languages.map((l) => (
                  <option key={l} value={l}>
                    {languageInfo(l).label}
                  </option>
                ))}
              </select>
            </div>
            <div className="min-h-[240px] flex-1 overflow-hidden">
              {problem && (
                <CodeEditor
                  docKey={docKey}
                  initialDoc={initialDoc}
                  lang={lang}
                  onChange={onChange}
                  onRunShortcut={run}
                  readOnly={!allowed}
                  label={`${languageInfo(lang).label} code editor`}
                />
              )}
            </div>
            <OutputPanel race={race} />
          </section>
        )}

        <aside className={cx('min-h-0 border-line px-3.5 py-4 lg:block lg:border-l', tab === 'board' ? 'block' : 'hidden')}>
          <LiveBoard race={race} live={room.state === 'running'} />
        </aside>
      </div>
    </div>
  );
}
