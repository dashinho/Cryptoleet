// Small building blocks shared by every page.
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from 'react';
import { Link } from 'react-router';
import type { HistoryItem } from '../lib/api';
import { clock, initials, signed } from '../lib/format';
import type { DifficultyBand, SubmissionVerdict } from '../lib/protocol';

export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(' ');
}

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
const buttonBase =
  'inline-flex items-center justify-center gap-2 rounded-md border font-medium whitespace-nowrap no-underline transition-colors disabled:cursor-not-allowed disabled:opacity-50';
const buttonVariants: Record<ButtonVariant, string> = {
  primary: 'border-amber bg-amber text-[#17120a] font-semibold hover:bg-[#ffb53d]',
  secondary: 'border-line bg-panel text-ink hover:bg-panel2',
  ghost: 'border-line bg-transparent text-ink hover:bg-panel',
  danger: 'border-[#5a2a28] bg-bad-bg text-bad hover:bg-[#3a1a19]',
};
const buttonSizes = { sm: 'h-[30px] px-3 text-[13px]', md: 'h-[38px] px-4 text-sm', lg: 'h-11 px-5 text-sm' };

export function buttonClass(variant: ButtonVariant = 'secondary', size: keyof typeof buttonSizes = 'md', extra?: string): string {
  return cx(buttonBase, buttonVariants[variant], buttonSizes[size], extra);
}

export function Button({
  variant = 'secondary',
  size = 'md',
  className,
  type = 'button',
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant; size?: keyof typeof buttonSizes }) {
  return <button type={type} className={buttonClass(variant, size, className)} {...rest} />;
}

export function ButtonLink({ to, variant = 'secondary', size = 'md', className, children }: { to: string; variant?: ButtonVariant; size?: keyof typeof buttonSizes; className?: string; children: ReactNode }) {
  return (
    <Link to={to} className={buttonClass(variant, size, className)}>
      {children}
    </Link>
  );
}

export function Card({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cx('rounded-lg border border-line bg-panel', className)}>{children}</div>;
}

export function Field({ id, label, error, hint, ...input }: InputHTMLAttributes<HTMLInputElement> & { id: string; label: string; error?: string | undefined; hint?: ReactNode }) {
  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined;
  return (
    <div className="mb-4">
      <label htmlFor={id} className="mb-1.5 block text-[13px] font-medium">
        {label}
      </label>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={cx(
          'h-[38px] w-full rounded-md border bg-bg2 px-3 text-sm text-ink placeholder:text-dim focus:border-amber focus:ring-3 focus:ring-amber/15 focus:outline-none',
          error ? 'border-bad' : 'border-line',
        )}
        {...input}
      />
      {error ? (
        <p id={`${id}-error`} className="mt-1.5 text-xs text-bad">
          {error}
        </p>
      ) : hint ? (
        <p id={`${id}-hint`} className="mt-1.5 text-xs text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

type BadgeTone = 'ok' | 'bad' | 'neutral' | 'info' | 'amber' | 'outline';
const tones: Record<BadgeTone, string> = {
  ok: 'bg-ok-bg text-ok',
  bad: 'bg-bad-bg text-bad',
  neutral: 'bg-[#232831] text-[#b8c0cc]',
  info: 'bg-info-bg text-info',
  amber: 'bg-amber-bg text-amber',
  outline: 'border border-line text-muted',
};

export function Badge({ tone = 'neutral', children, className }: { tone?: BadgeTone; children: ReactNode; className?: string }) {
  return <span className={cx('inline-flex h-[22px] items-center rounded px-2 font-mono text-[11px] font-semibold tracking-wide whitespace-nowrap', tones[tone], className)}>{children}</span>;
}

const VERDICTS: Record<SubmissionVerdict, { label: string; tone: BadgeTone; title: string }> = {
  AC: { label: 'AC', tone: 'ok', title: 'Accepted' },
  WA: { label: 'WA', tone: 'bad', title: 'Wrong answer' },
  TLE: { label: 'TLE', tone: 'bad', title: 'Time limit exceeded' },
  MLE: { label: 'MLE', tone: 'bad', title: 'Memory limit exceeded' },
  RE: { label: 'RE', tone: 'bad', title: 'Runtime error' },
  CE: { label: 'CE', tone: 'neutral', title: 'Compile error' },
  pending: { label: 'JUDGING', tone: 'info', title: 'Waiting for the judge' },
  dropped: { label: 'DROPPED', tone: 'outline', title: 'Not judged; it does not count' },
};

export function verdictTitle(v: SubmissionVerdict): string {
  return VERDICTS[v].title;
}

export function VerdictBadge({ verdict }: { verdict: SubmissionVerdict }) {
  const v = VERDICTS[verdict];
  return (
    <span title={v.title}>
      <Badge tone={v.tone}>{v.label}</Badge>
    </span>
  );
}

export function HistoryResult({ item }: { item: HistoryItem }) {
  if (item.solved) return <Badge tone="ok">SOLVED {clock(item.adjustedTimeMs ?? 0)}</Badge>;
  if (item.forfeited) return <Badge tone="outline">FORFEITED</Badge>;
  return <Badge tone="bad">NOT SOLVED</Badge>;
}

/** A rating change such as +12 (green) or -8 (red). */
export function Delta({ value }: { value: number }) {
  let color = 'text-muted';
  if (value > 0) color = 'text-ok';
  if (value < 0) color = 'text-bad';
  return <span className={color}>{signed(value)}</span>;
}

export function BandBadge({ band }: { band: DifficultyBand }) {
  const tone: BadgeTone = band === 'easy' ? 'ok' : band === 'medium' ? 'amber' : 'bad';
  return <Badge tone={tone}>{band.toUpperCase()}</Badge>;
}


export function PlayerAvatar({ name, avatar, size = 34 }: { name: string; avatar: string | null; size?: number }) {
  if (avatar) return <img src={`/img/avatars/${avatar}.svg`} alt="" aria-hidden width={size} height={size} className="shrink-0 rounded-[22%]" />;
  return (
    <span aria-hidden className="grid shrink-0 place-items-center rounded-[22%] bg-[#2a313c] font-semibold" style={{ width: size, height: size, fontSize: Math.round(size * 0.36) }}>
      {initials(name)}
    </span>
  );
}

export function Opponents({ list, max = 3 }: { list: { username: string; avatar: string | null }[]; max?: number }) {
  return (
    <span className="inline-flex items-center gap-2">
      {list.slice(0, max).map((o) => (
        <span key={o.username} className="inline-flex items-center gap-1">
          <PlayerAvatar name={o.username} avatar={o.avatar} size={16} />
          {o.username}
        </span>
      ))}
      {list.length > max && <span>+{list.length - max}</span>}
    </span>
  );
}

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-2 text-sm text-muted">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-line border-t-amber" />
      {label}…
    </div>
  );
}

export function ErrorBox({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="rounded-md border border-[#5a2a28] bg-bad-bg px-3 py-2.5 text-[13px] text-[#f4b4b0]">
      {children}
    </div>
  );
}

export function Bar({ value, tone = 'amber' }: { value: number; tone?: 'amber' | 'ok' }) {
  return (
    <div className="h-1.5 overflow-hidden rounded-sm bg-line">
      <div className={cx('h-full rounded-sm', tone === 'ok' ? 'bg-ok' : 'bg-amber')} style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} />
    </div>
  );
}

export function PageTitle({ eyebrow, title, sub, actions }: { eyebrow?: string; title: ReactNode; sub?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        {eyebrow && <div className="eyebrow mb-1.5">{eyebrow}</div>}
        <h1 className="text-[26px] font-bold tracking-tight">{title}</h1>
        {sub && <div className="mt-1 text-muted">{sub}</div>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}
