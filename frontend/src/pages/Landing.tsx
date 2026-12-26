import { Navigate } from 'react-router';
import { ButtonLink, Card } from '../components/ui';
import { useAuth } from '../state/auth';

const SAMPLE = [
  ['k', 'from'], [' ', ' collections '], ['k', 'import'], [' ', ' deque\n\n'],
  ['k', 'def'], [' ', ' '], ['f', 'longest_calm'], [' ', '(a, k):\n'],
  [' ', '    hi, lo = deque(), deque()\n'],
  [' ', '    best = left = '], ['n', '0'], [' ', '\n'],
  [' ', '    '], ['k', 'for'], [' ', ' right, x '], ['k', 'in'], [' ', ' '], ['f', 'enumerate'], [' ', '(a):\n'],
  ['c', '        # keep max and min of the window\n'],
  [' ', '        '], ['k', 'while'], [' ', ' hi '], ['k', 'and'], [' ', ' a[hi[-'], ['n', '1'], [' ', ']] <= x: hi.pop()\n'],
  [' ', '        ...'],
] as const;

const colors: Record<string, string> = { k: 'text-[#c792ea]', f: 'text-[#82aaff]', n: 'text-[#f78c6c]', c: 'italic text-dim', ' ': '' };

const STEPS = [
  {
    n: '01 · Room',
    title: 'Invite, then ready up',
    text: 'Create a room and share its six-letter code or invite link. When every player is ready, a three-second countdown starts and the problem is revealed to all of you at the same server time.',
  },
  {
    n: '02 · Code',
    title: 'Run, then submit',
    text: 'Run checks your code on the sample tests and only you see the output. Submit runs the hidden tests. Opponents see how many tests you pass, never your code.',
  },
  {
    n: '03 · Rank',
    title: 'Ranked by server time',
    text: "Your solve time is when the server received your accepted submission, not when the judge finished. Each rejected submit adds 20 seconds; compile errors don't count.",
  },
];

export function Landing() {
  const { user } = useAuth();
  if (user) return <Navigate to="/home" replace />;
  return (
    <>
      <section className="grid gap-12 border-b border-line px-6 py-16 md:grid-cols-[1fr_470px] md:px-[75px] md:py-[76px]">
        <div>
          <div className="eyebrow">Live coding races · 2 to 8 players</div>
          <h1 className="mt-4 mb-6 text-[38px] leading-[1.1] font-bold tracking-tight md:text-[46px]">
            Same problem.
            <br />
            Same clock.
            <br />
            First to pass wins.
          </h1>
          <p className="max-w-[460px] text-base leading-relaxed text-[#c3c9d2]">
            Open a room, share its code with your friends, and race on one algorithmic problem revealed to everyone at the same moment. Write Python or C++
            in the browser; the judge runs it against hidden tests. Your Elo rating rises with every race you win.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <ButtonLink to="/signup" variant="primary" size="lg">
              Create an account
            </ButtonLink>
            <ButtonLink to="/login" size="lg">
              Log in
            </ButtonLink>
          </div>
          <p className="mt-4 text-xs text-dim">Free. An email and a password are all you need.</p>
        </div>
        <div aria-hidden className="self-center">
          <Card className="overflow-hidden">
            <div className="flex justify-between border-b border-line px-3.5 py-2.5 font-mono text-xs text-muted">
              <span>solution.py · Python 3</span>
              <span className="text-amber">06:05 left</span>
            </div>
            <pre className="overflow-hidden px-4 py-3.5 font-mono text-[13px] leading-[1.75]">
              {SAMPLE.map(([c, text], i) => (
                <span key={i} className={colors[c]}>
                  {text}
                </span>
              ))}
            </pre>
            <div className="flex items-center gap-2.5 border-t border-line px-3.5 py-2.5 font-mono text-xs text-muted">
              <span className="rounded bg-ok-bg px-2 py-0.5 font-semibold text-ok">ACCEPTED</span>
              12/12 hidden tests · solve time 08:55
            </div>
          </Card>
        </div>
      </section>

      <section className="border-b border-line px-6 py-16 md:px-[75px]">
        <h2 className="text-[26px] font-bold">How a race works</h2>
        <div className="mt-6 grid gap-4 md:grid-cols-3">
          {STEPS.map((s) => (
            <Card key={s.n} className="px-5 py-[18px]">
              <div className="mb-2.5 font-mono text-xs text-amber">{s.n}</div>
              <h3 className="mb-2 text-[15px] font-semibold">{s.title}</h3>
              <p className="text-[13px] leading-relaxed text-muted">{s.text}</p>
            </Card>
          ))}
        </div>
      </section>

      <section className="grid gap-12 px-6 py-16 md:grid-cols-[1fr_400px] md:px-[75px]">
        <div>
          <h2 className="mb-3.5 text-[26px] font-bold">Problems that learn how hard they are</h2>
          <p className="mb-3 leading-relaxed text-[#c3c9d2]">
            Every problem is drafted by an AI model, then checked in a sandbox against a reference solution, a brute-force cross-check and hidden tests,
            and approved by a person before it can appear in a race.
          </p>
          <p className="mb-3 leading-relaxed text-[#c3c9d2]">
            Each problem starts with an estimated difficulty. After every race it is rated like a player: solving it beats it, failing loses to it. Rooms
            get a problem near the players' average rating that none of them has seen.
          </p>
          <p className="text-[13px] text-dim">Only a topic and a target difficulty are sent to the AI model. None of your data is.</p>
        </div>
        <Card className="self-center p-5">
          <div className="label mb-3">Difficulty bands</div>
          {[
            ['EASY', 'bg-ok-bg text-ok', 'under 1,400'],
            ['MEDIUM', 'bg-amber-bg text-amber', '1,400 – 1,999'],
            ['HARD', 'bg-bad-bg text-bad', '2,000 and up'],
          ].map(([band, cls, range]) => (
            <div key={band} className="flex items-center justify-between border-b border-line py-2.5 last:border-b-0">
              <span className={`rounded px-2 py-0.5 font-mono text-[11px] font-semibold ${cls}`}>{band}</span>
              <span className="font-mono text-[13px] text-muted">{range}</span>
            </div>
          ))}
          <p className="mt-3 text-xs text-muted">Same scale as player ratings. Everyone starts at 1,200.</p>
        </Card>
      </section>
    </>
  );
}
