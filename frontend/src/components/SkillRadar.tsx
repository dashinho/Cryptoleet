import { memo, type CSSProperties } from 'react';
import { cx } from './ui';

export interface RadarAxis {
  key: string;
  /** "\n" breaks the label over two lines. */
  label: string;
  value: number | null;
}

const R = 100;
const RINGS = [0.2, 0.4, 0.6, 0.8, 1];
const LABEL_R = 1.12;
const LINE_EM = 1.15;
/** The drawing's coordinate box; labels sit outside the outer ring. */
export const RADAR_BOX = { x: -164, y: -146, w: 328, h: 274 };

const angleOf = (i: number, n: number) => (Math.PI * 2 * i) / n - Math.PI / 2;

function polar(i: number, n: number, r: number): { x: number; y: number } {
  const a = angleOf(i, n);
  return { x: Math.cos(a) * r * R, y: Math.sin(a) * r * R };
}

/** Where an axis value lands; values are clamped to 0..1, null sits at the centre. */
export function radarPoint(i: number, n: number, value: number | null): { x: number; y: number } {
  return polar(i, n, Math.min(1, Math.max(0, value ?? 0)));
}

function shapePath(axes: RadarAxis[]): string {
  return `${axes.map((ax, i) => {
    const { x, y } = radarPoint(i, axes.length, ax.value);
    return `${i ? 'L' : 'M'}${x.toFixed(2)} ${y.toFixed(2)}`;
  }).join(' ')} Z`;
}

function wedgePath(i: number, n: number): string {
  const half = Math.PI / n;
  const a = angleOf(i, n);
  const r = R * 1.32;
  const p = (t: number) => `${(Math.cos(t) * r).toFixed(2)} ${(Math.sin(t) * r).toFixed(2)}`;
  return `M0 0 L${p(a - half)} A${r} ${r} 0 0 1 ${p(a + half)} Z`;
}

/** Rings and spokes: they depend only on the number of axes, so hovering never redraws them. */
const Grid = memo(function Grid({ n }: { n: number }) {
  return (
    <g aria-hidden>
      {RINGS.map((ring) => (
        <circle key={ring} r={ring * R} fill="none" stroke="var(--color-line)" strokeWidth={ring === 1 ? 1.25 : 1} />
      ))}
      {Array.from({ length: n }, (_, i) => {
        const { x, y } = radarPoint(i, n, 1);
        return <line key={i} x1="0" y1="0" x2={x} y2={y} stroke="var(--color-line)" strokeWidth="1" />;
      })}
    </g>
  );
});

function SkillRadarImpl({
  axes,
  active,
  onActive,
  title,
}: {
  axes: RadarAxis[];
  active: string | null;
  onActive: (key: string | null, via: 'hover' | 'tap') => void;
  title: string;
}) {
  const n = axes.length;
  const hasShape = axes.some((a) => a.value !== null);
  const d = shapePath(axes);
  // CSS `d` lets Chrome and Firefox animate a changed shape; other browsers use the attribute.
  const shapeStyle = { d: `path("${d}")` } as CSSProperties;

  return (
    <svg
      viewBox={`${RADAR_BOX.x} ${RADAR_BOX.y} ${RADAR_BOX.w} ${RADAR_BOX.h}`}
      className="skill-radar block h-auto w-full select-none"
      role="img"
      aria-label={title}
      onPointerLeave={(e) => e.pointerType === 'mouse' && onActive(null, 'hover')}
    >
      <Grid n={n} />

      {hasShape && (
        <g className="skill-radar-shape">
          <path d={d} style={shapeStyle} fill="var(--color-amber)" fillOpacity="0.16" stroke="var(--color-amber)" strokeWidth="1.75" strokeLinejoin="round" />
        </g>
      )}

      {axes.map((ax, i) => {
        const on = active === ax.key;
        const spoke = radarPoint(i, n, 1);
        const label = polar(i, n, LABEL_R);
        const lines = ax.label.split('\n');
        const centred = Math.abs(label.x) < 1;
        const anchor = centred ? 'middle' : label.x > 0 ? 'start' : 'end';
        // First line's offset: stacked upward above the top, downward below the bottom,
        // and centred on the anchor at the sides.
        const firstDy = centred ? (label.y < 0 ? -0.2 - (lines.length - 1) * LINE_EM : 0.9) : 0.35 - ((lines.length - 1) * LINE_EM) / 2;
        const point = radarPoint(i, n, ax.value);
        return (
          <g key={ax.key} aria-hidden>
            {on && <line x1="0" y1="0" x2={spoke.x} y2={spoke.y} stroke="var(--color-amber)" strokeOpacity="0.6" strokeWidth="1" />}
            <text
              x={label.x}
              y={label.y}
              textAnchor={anchor}
              className={cx('skill-radar-label', on ? 'fill-amber' : ax.value === null ? 'fill-dim' : 'fill-muted')}
            >
              {lines.map((line, j) => (
                <tspan key={j} x={label.x} dy={`${j === 0 ? firstDy : LINE_EM}em`}>
                  {line}
                </tspan>
              ))}
            </text>
            {ax.value !== null && (
              <circle
                className="skill-radar-point"
                cx={point.x}
                cy={point.y}
                style={{ cx: point.x, cy: point.y } as CSSProperties}
                r={on ? 5 : 3.25}
                fill={on ? 'var(--color-amber)' : 'var(--color-bg)'}
                stroke="var(--color-amber)"
                strokeWidth="1.75"
              />
            )}
            {/* Invisible hit area: the whole wedge around the axis, labels included. */}
            <path
              d={wedgePath(i, n)}
              fill="transparent"
              className="cursor-pointer"
              onPointerEnter={(e) => e.pointerType === 'mouse' && onActive(ax.key, 'hover')}
              onClick={() => onActive(ax.key, 'tap')}
            />
          </g>
        );
      })}
    </svg>
  );
}

export const SkillRadar = memo(SkillRadarImpl);
