import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { Profile, TopicKey } from '../lib/api';
import { computeSkills, MAX_LEVEL, PROVISIONAL_RACES, skillLevel, type Skill } from '../lib/skills';
import { RADAR_BOX, radarPoint, SkillRadar, type RadarAxis } from './SkillRadar';
import { Bar, ButtonLink, Card, cx } from './ui';

const TIP_W = 212;

function Tooltip({ skill, index, count }: { skill: Skill; index: number; count: number }) {
  const p = radarPoint(index, count, skill.score ?? 1);
  const left = ((p.x - RADAR_BOX.x) / RADAR_BOX.w) * 100;
  const top = ((p.y - RADAR_BOX.y) / RADAR_BOX.h) * 100;
  const x = p.x < -1 ? `calc(${left}% - ${TIP_W + 14}px)` : `calc(${left}% + 14px)`;
  const lv = skill.level !== null ? skillLevel(skill.level) : null;
  return (
    <div
      role="tooltip"
      className="pointer-events-none absolute z-10 -translate-y-1/2 rounded-md border border-line bg-panel2 px-3 py-2.5 text-left shadow-[0_8px_24px_rgba(0,0,0,0.45)]"
      style={{
        width: TIP_W,
        left: `clamp(0px, ${x}, calc(100% - ${TIP_W}px))`,
        top: `clamp(64px, ${top}%, calc(100% - 64px))`,
      }}
    >
      <div className="flex items-baseline justify-between gap-2">
        <b className="text-[13px]">{skill.label}</b>
        <span className="font-mono text-[12px] text-amber">{lv ? `Lv ${lv.level}` : '—'}</span>
      </div>
      {lv && (
        <div className="mt-1.5">
          <Bar value={lv.progress} />
          <div className="mt-1 text-[11px] text-dim">{lv.level === MAX_LEVEL ? 'Maximum level' : `${Math.round(lv.progress * 100)}% to level ${lv.level + 1}`}</div>
        </div>
      )}
      <div className="mt-1.5 text-[12px] text-ink">{skill.detail}</div>
      <div className="mt-0.5 text-[11px] leading-snug text-muted">{skill.description}</div>
    </div>
  );
}

function SkillRow({ skill, active, onHover }: { skill: Skill; active: boolean; onHover: (key: TopicKey | null) => void }) {
  const lv = skill.level !== null ? skillLevel(skill.level) : null;
  return (
    <li
      onPointerEnter={(e) => e.pointerType === 'mouse' && onHover(skill.key)}
      onPointerLeave={(e) => e.pointerType === 'mouse' && onHover(null)}
      className={cx('rounded-md px-2.5 py-1.5 transition-colors sm:py-[7px]', active && 'bg-panel2')}
    >
      <div className="flex items-baseline gap-3">
        <span className={cx('shrink-0 text-[13px] font-medium', !lv && 'text-muted')}>{skill.label}</span>
        {/* Wide screens: the numbers share the name's line; narrow ones get them below the bar. */}
        <span className="hidden min-w-0 flex-1 truncate text-right text-[11px] text-dim sm:block" aria-hidden>
          {skill.detail}
        </span>
        <span className={cx('ml-auto shrink-0 font-mono text-[12px] sm:ml-0', lv ? 'text-ink' : 'text-dim')}>{lv ? `Lv ${lv.level}` : '—'}</span>
      </div>
      <div className="mt-1">
        <Bar value={skill.score ?? 0} />
      </div>
      <div className="mt-0.5 truncate text-[11px] text-dim sm:sr-only">{skill.detail}</div>
      <span className="sr-only">{skill.description}</span>
    </li>
  );
}

export function SkillsCard({ profile, isMe }: { profile: Profile; isMe: boolean }) {
  const skills = useMemo(() => computeSkills(profile), [profile]);
  const axes = useMemo<RadarAxis[]>(() => skills.map((s) => ({ key: s.key, label: s.graphLabel, value: s.score })), [skills]);
  const [active, setActive] = useState<TopicKey | null>(null);
  const [pinned, setPinned] = useState(false); // opened by a tap: stays until the next tap outside
  const wrapRef = useRef<HTMLDivElement>(null);
  const races = profile.gamesPlayed;

  const onActive = useCallback((key: string | null, via: 'hover' | 'tap') => {
    setActive(key as TopicKey | null);
    setPinned(via === 'tap' && key !== null);
  }, []);
  const onRowHover = useCallback((key: TopicKey | null) => onActive(key, 'hover'), [onActive]);

  // A tapped tooltip closes on a tap elsewhere or on Escape. Listeners exist only while it's open.
  useEffect(() => {
    if (!pinned) return;
    const away = (e: PointerEvent) => {
      if (!wrapRef.current?.contains(e.target as Node)) onActive(null, 'hover');
    };
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && onActive(null, 'hover');
    document.addEventListener('pointerdown', away);
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('pointerdown', away);
      document.removeEventListener('keydown', esc);
    };
  }, [pinned, onActive]);

  const scored = skills.filter((s) => s.level !== null);
  const summary = scored.length
    ? `Algorithm skills for ${profile.username}: ${scored.map((s) => `${s.label} level ${skillLevel(s.level!).level}`).join(', ')}; other topics not practiced yet.`
    : `Algorithm skills for ${profile.username}: no finished races yet.`;
  const activeIndex = active ? skills.findIndex((s) => s.key === active) : -1;

  return (
    <section aria-labelledby="skills-heading" className="mb-8">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 id="skills-heading" className="text-base font-semibold">
          Algorithm skills
        </h2>
        <span className="text-xs text-muted">
          {races === 0
            ? 'Unlocks after the first race'
            : races < PROVISIONAL_RACES
              ? `Provisional · ${races} of ${PROVISIONAL_RACES} races`
              : `From ${races} finished races`}
        </span>
      </div>
      <Card className="grid items-center gap-x-8 gap-y-5 p-4 sm:p-6 md:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <div ref={wrapRef} className="relative mx-auto w-full max-w-[480px]">
          <SkillRadar axes={axes} active={active} onActive={onActive} title={summary} />
          {activeIndex >= 0 && <Tooltip skill={skills[activeIndex]!} index={activeIndex} count={skills.length} />}
          {races === 0 && (
            <div className="absolute inset-0 grid place-items-center">
              <p className="max-w-[170px] rounded-md bg-panel/90 px-3 py-2 text-center text-[12.5px] text-muted">
                {isMe ? 'Finish a race to draw your skill graph.' : 'No finished races yet.'}
              </p>
            </div>
          )}
        </div>
        <div className="min-w-0">
          <ul className="grid gap-0.5" aria-label={`${profile.username}'s skills`}>
            {skills.map((s) => (
              <SkillRow key={s.key} skill={s} active={active === s.key} onHover={onRowHover} />
            ))}
          </ul>
          {races === 0 && isMe && (
            <div className="mt-4 px-2.5">
              <ButtonLink to="/home" variant="primary" size="sm">
                Start a race
              </ButtonLink>
            </div>
          )}
        </div>
      </Card>
    </section>
  );
}
