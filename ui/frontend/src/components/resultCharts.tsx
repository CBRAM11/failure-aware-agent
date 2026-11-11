import { CartesianGrid, ErrorBar, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts'
import { ModeTick, VizTooltip, axisProps } from '@/components/charts'
import type { CI } from '@/lib/api'
import { HIGHLIGHT_MODES, MODE_NAME, fmt, modeColor, pct, signed } from '@/lib/modes'

export const err = (c?: CI | null) => (c && c.mean != null && c.lo != null && c.hi != null ? [c.mean - c.lo, c.hi - c.mean] : [0, 0])

type DotProps = { cx?: number; cy?: number; payload?: { mode: string; mean: number | null }; fmtValue?: (v: number) => string; labelSide?: 'right' | 'top' }

/** Dot for one mode: our agent and diagnosis-only are larger and carry a direct value label. */
function ModeDotShape({ cx = 0, cy = 0, payload, fmtValue = (v) => fmt(v), labelSide = 'right' }: DotProps) {
  const m = payload?.mode ?? ''
  const hi = HIGHLIGHT_MODES.has(m)
  return (
    <g>
      <circle cx={cx} cy={cy} r={hi ? 7 : 5} fill={modeColor(m)} stroke="var(--viz-surface)" strokeWidth={2} />
      {hi && payload?.mean != null && (
        <text
          x={labelSide === 'right' ? cx + 11 : cx}
          y={labelSide === 'right' ? cy + 4 : cy - 12}
          textAnchor={labelSide === 'right' ? 'start' : 'middle'}
          fontSize={11}
          fontWeight={600}
          fill="var(--viz-ink)"
        >
          {fmtValue(payload.mean)}
        </text>
      )}
    </g>
  )
}

/**
 * Sorted dot + likely-range (95% CI whisker) chart per mode. Success: best first, y axis ~0.6–1.0.
 * Retries: fewest first. Our agent (blue) and diagnosis-only (orange) are highlighted; others are gray.
 */
export function OutcomeDotChart({ rows, metric, height = 320 }: { rows: { mode: string; n: number; ci: CI }[]; metric: 'success' | 'retries'; height?: number }) {
  const data = rows
    .filter((r) => r.ci?.mean != null)
    .map((r) => ({ mode: r.mode, n: r.n, ci: r.ci, mean: r.ci.mean, err: err(r.ci) }))
    .sort((a, b) => (metric === 'success' ? (b.mean ?? 0) - (a.mean ?? 0) : (a.mean ?? 0) - (b.mean ?? 0)))
  const los = data.map((d) => d.ci.lo ?? d.mean ?? 0)
  const his = data.map((d) => d.ci.hi ?? d.mean ?? 0)
  const domain: [number, number] =
    metric === 'success' ? [Math.min(0.6, Math.floor(Math.min(...los, 1) * 10) / 10), 1] : [0, Math.max(0.5, Math.ceil(Math.max(...his, 0) * 2) / 2)]
  const ticks =
    metric === 'success'
      ? Array.from({ length: Math.round((1 - domain[0]) * 10) + 1 }, (_, i) => +(domain[0] + i * 0.1).toFixed(1))
      : undefined
  return (
    <div style={{ height }}>
      <ResponsiveContainer>
        <ScatterChart margin={{ top: 18, right: 12, bottom: 4, left: -8 }}>
          <CartesianGrid stroke="var(--viz-grid)" vertical={false} />
          <XAxis type="category" dataKey="mode" allowDuplicatedCategory={false} {...axisProps} interval={0} height={48} tick={<ModeTick />} />
          <YAxis
            type="number"
            dataKey="mean"
            {...axisProps}
            domain={domain}
            ticks={ticks}
            allowDataOverflow
            tickFormatter={(v) => (metric === 'success' ? pct(v) : fmt(v, 1))}
            width={48}
          />
          <ZAxis range={[100, 100]} />
          <Tooltip
            cursor={false}
            content={({ active, payload }) => {
              const p = payload?.[0]?.payload
              return active && p ? (
                <VizTooltip
                  title={MODE_NAME[p.mode] ?? p.mode}
                  rows={[
                    { label: metric === 'success' ? 'tasks fixed' : 'fix attempts needed', value: metric === 'success' ? pct(p.mean) : fmt(p.mean), color: modeColor(p.mode) },
                    { label: 'likely range (95% CI)', value: metric === 'success' ? `${pct(p.ci.lo)} – ${pct(p.ci.hi)}` : `${fmt(p.ci.lo)} – ${fmt(p.ci.hi)}` },
                    { label: 'task runs', value: p.n },
                  ]}
                />
              ) : null
            }}
          />
          <Scatter data={data} shape={<ModeDotShape fmtValue={(v) => (metric === 'success' ? pct(v) : fmt(v))} />} isAnimationActive>
            <ErrorBar dataKey="err" direction="y" width={7} strokeWidth={1.5} stroke="var(--viz-ink-2)" />
          </Scatter>
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  )
}

/** Paired difference (ref minus each mode, same task and run) with its likely range; 0 = no difference. */
export function PairedChart({ rows, refMode, metric, height = 300 }: { rows: { mode: string; ci: CI }[]; refMode: string; metric: 'success' | 'retries'; height?: number }) {
  const data = rows
    .filter((r) => r.ci?.mean != null)
    .map((r) => ({ mode: r.mode, ci: r.ci, x: r.ci.mean, y: r.mode, mean: r.ci.mean, err: err(r.ci) }))
    .sort((a, b) => (b.x ?? 0) - (a.x ?? 0))
  const asPts = (v: number | null | undefined) => (v == null ? '–' : metric === 'success' ? `${v >= 0 ? '+' : '−'}${Math.abs(Math.round(v * 100))} pts` : signed(v, 2))
  return (
    <div style={{ height }}>
      <ResponsiveContainer>
        <ScatterChart margin={{ top: 22, right: 40, bottom: 4, left: 4 }}>
          <CartesianGrid stroke="var(--viz-grid)" horizontal={false} />
          <XAxis type="number" dataKey="x" {...axisProps} domain={['auto', 'auto']} tickFormatter={(v) => asPts(v)} />
          <YAxis type="category" dataKey="y" {...axisProps} width={128} interval={0} tick={<ModeTick anchor="end" vertical />} />
          <ZAxis range={[90, 90]} />
          <ReferenceLine x={0} stroke="var(--viz-ink-2)" strokeDasharray="3 3" label={{ value: 'no difference', fill: 'var(--viz-muted)', fontSize: 10, position: 'top', offset: 8 }} />
          <Tooltip
            cursor={false}
            content={({ active, payload }) => {
              const p = payload?.[0]?.payload
              if (!active || !p) return null
              const sig = (p.ci.lo ?? 0) > 0 || (p.ci.hi ?? 0) < 0
              return (
                <VizTooltip
                  title={`${MODE_NAME[refMode] ?? refMode} minus ${MODE_NAME[p.mode] ?? p.mode}`}
                  rows={[
                    { label: metric === 'success' ? 'difference in tasks fixed' : 'difference in fix attempts', value: asPts(p.ci.mean), color: modeColor(p.mode) },
                    { label: 'likely range (95% CI)', value: `${asPts(p.ci.lo)} to ${asPts(p.ci.hi)}` },
                    { label: 'clearly different?', value: sig ? 'yes (range excludes 0)' : 'no (range includes 0)' },
                  ]}
                />
              )
            }}
          />
          <Scatter data={data} shape={<ModeDotShape fmtValue={asPts} labelSide="top" />} isAnimationActive>
            <ErrorBar dataKey="err" direction="x" width={6} strokeWidth={1.5} stroke="var(--viz-ink-2)" />
          </Scatter>
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  )
}
