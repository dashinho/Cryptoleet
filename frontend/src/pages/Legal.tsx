// Privacy Policy and Terms of Service: required by the subject, linked from every footer.
// Every statement here must stay true: check the code when you change a rule it describes
// (session length: backend/config/settings.py; log limits: docker-compose.yml; log retention:
// infra/elk/setup/elasticsearch-setup.sh).
import type { ReactNode } from 'react';
import { NavLink } from 'react-router';
import { cx } from '../components/ui';

const UPDATED = '15 December 2026';

function LegalLayout({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mx-auto grid w-full max-w-[930px] gap-12 px-4 py-10 sm:px-6 md:grid-cols-[200px_1fr]">
      <nav aria-label="Legal pages">
        <div className="label px-2.5 pb-2.5">Legal</div>
        {[
          ['/privacy', 'Privacy Policy'],
          ['/terms', 'Terms of Service'],
        ].map(([to, text]) => (
          <NavLink key={to} to={to!} className={({ isActive }) => cx('block rounded-md px-2.5 py-[7px] text-[13px] no-underline', isActive ? 'bg-panel2 text-ink' : 'text-muted hover:text-ink')}>
            {text}
          </NavLink>
        ))}
      </nav>
      <article className="max-w-[640px] [&_h2]:mt-6 [&_h2]:mb-2 [&_h2]:text-[17px] [&_h2]:font-semibold [&_li]:mb-1 [&_li]:leading-relaxed [&_li]:text-[#c9ced6] [&_p]:leading-relaxed [&_p]:text-[#c9ced6] [&_ul]:list-disc [&_ul]:pl-5">
        <h1 className="text-[26px] font-bold">{title}</h1>
        <div className="mt-1 text-xs text-muted">Last updated {UPDATED}</div>
        {children}
      </article>
    </div>
  );
}

export function Privacy() {
  return (
    <LegalLayout title="Privacy Policy">
      <h2>What we store</h2>
      <ul>
        <li>
          <b>Your account:</b> email address and username. Your password is stored only as an argon2id hash; we never keep the password itself.
        </li>
        <li>
          <b>Your session:</b> one cookie, <code className="font-mono text-xs">sid</code>, that keeps you logged in for up to 30 days. We store only a hash of it.
        </li>
        <li>
          <b>Your races:</b> the code you submit, its verdicts and times, your final placing, your rating and your achievements.
        </li>
        <li>
          <b>Requests:</b> your IP address is used to limit how many requests one client can make per minute (kept in memory only), and it appears in the
          server's request logs. Each service keeps at most 30 MB of logs on disk. A copy of the logs (without passwords, tokens or
          session cookies) is kept in our log search tool for 7 days, and nightly backups of it are kept for 30 days. Only the team can
          open these tools, after logging in.
        </li>
      </ul>
      <h2>What other players see</h2>
      <p>
        Your username, rating, match history and achievements are public on your profile and the leaderboard. During a race, opponents see how many hidden
        tests you pass, never your code. Your email is never shown.
      </p>
      <h2>AI-generated problems</h2>
      <p>
        Problems are written by an AI model before any race takes place. Only a topic and a target difficulty are sent to the model's provider. None of your
        data or code is ever sent.
      </p>
      <h2>Cookies</h2>
      <p>We use only the session cookie above. There are no analytics, advertising or tracking cookies.</p>
      <h2>How long we keep it</h2>
      <ul>
        <li>Your account, submitted code and match history are kept as long as your account exists.</li>
        <li>A session ends after 30 days or when you log out; expired sessions are deleted within an hour.</li>
        <li>Server logs are deleted automatically: on disk once they reach the size limit above, in the log search tool after 7 days,
          and in its backups after 30 days.</li>
      </ul>
      <h2>Where it is stored</h2>
      <p>
        Everything is stored in the project's own database, on the machine that runs Cryptoleet. Every connection between your browser and the server is
        encrypted (HTTPS). We don't sell or share your data with anyone.
      </p>
      <h2>Your rights</h2>
      <p>
        You can ask to see, correct or delete your data. Contact one of the team members listed in the project's README. We answer within 30 days; deleting
        your account also deletes your sessions, submissions and results.
      </p>
    </LegalLayout>
  );
}

export function Terms() {
  return (
    <LegalLayout title="Terms of Service">
      <h2>The service</h2>
      <p>
        Cryptoleet is a student project built for the 42 curriculum. It runs live coding races: players in a room get the same problem at the same time and
        race to pass its hidden tests. It is provided as is, without any guarantee that it is available or free of errors.
      </p>
      <h2>Your account</h2>
      <ul>
        <li>One account per person. Keep your password to yourself; you're responsible for what happens under your account.</li>
        <li>Pick a username that isn't offensive and doesn't pretend to be someone else. We may rename or remove accounts that break this.</li>
      </ul>
      <h2>Fair play</h2>
      <ul>
        <li>Write your own code during a race. Don't share solutions with other players in the same race.</li>
        <li>Don't use more than one account in the same room.</li>
        <li>Your code runs in an isolated sandbox. Don't try to escape it, attack the judge, read the hidden tests or slow the service down for others.</li>
      </ul>
      <p>We may remove results, reset ratings or close accounts that break these rules.</p>
      <h2>Your code</h2>
      <p>
        You keep the rights to the code you submit. You allow us to store it, run it against our tests, and keep it with your match history as described
        in the Privacy Policy. Other players never see it.
      </p>
      <h2>Problems</h2>
      <p>
        Problems are generated with an AI model and reviewed by the team. If a problem looks wrong, tell one of the team members listed in the project's
        README; we may retire it, but past results stand.
      </p>
      <h2>Changes</h2>
      <p>We may update these terms. The date at the top shows the latest version.</p>
    </LegalLayout>
  );
}
