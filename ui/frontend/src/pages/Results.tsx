import { useMemo, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ErrorBar,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  Cell,
  ZAxis,
} from 'recharts'
import { ChartCard, DataTable, Legend, VizTooltip, axisProps, gridProps } from '@/components/charts'
import { ModeDot, ModePicker, Segmented } from '@/components/Field'
import { ErrorNote, Loading, PageHeader } from '@/components/Layout'
import { useApi, type CI, type Stats } from '@/lib/api'
import { fmt, fmtK, modeColor, signed } from '@/lib/modes'

type Metric = 'success' | 'retries'
const SPLITS = ['ALL', 'train', 'near', 'trap', 'far'] as const
const err = (c?: CI | null) => (c && c.mean != null && c.lo != null && c.hi != null ? [c.mean - c.lo, c.hi - c.mean] : [0, 0])
const ciText = (c?: CI | null, d = 2) => (c ? `${fmt(c.mean, d)} [${fmt(c.lo, d)}, ${fmt(c.hi, d)}]` : '–')
const barRadius: [number, number, number, number] = [4, 4, 0, 0]

export default function Results() {
  const [ref, setRef] = useState('full')
  const { data, error } = useApi<Stats>(`/stats?ref=${ref}`)
  const [metric, setMetric] = useState<Metric>('success')
  const [split, setSplit] = useState<(typeof SPLITS)[number]>('ALL')
  const [pairMetric, setPairMetric] = useState<Metric>('success')
  const [fsMetric, setFsMetric] = useState<Metric>('success')
  const [hidden, setHidden] = useState<Set<string>>(new Set())

  const modes = data?.modes ?? []
  const outcome = useMemo(
    () =>
      (data?.outcomes ?? [])
        .filter((o) => o.split === split)
        .map((o) => ({ mode: o.mode, n: o.n, ci: o[metric], mean: o[metric].mean, err: err(o[metric]) })),
    [data, split, metric],
  )
  const paired = useMemo(
    () => (data?.paired ?? []).map((p) => ({ mode: p.mode, ci: p[pairMetric], x: p[pairMetric].mean, y: p.mode, err: err(p[pairMetric]) })),
    [data, pairMetric],
  )
  const firstSeen = useMemo(() => {
    const groups = ['first', 'seen_before'] as const
    return groups.map((g) => {
      const row: Record<string, unknown> = { group: g === 'first' ? 'First encounter' : 'Seen before' }
      for (const r of data?.first_seen ?? []) {
        if (r.group !== g) continue
        row[r.mode] = r[fsMetric].mean
        row[`${r.mode}_err`] = err(r[fsMetric])
        row[`${r.mode}_ci`] = r[fsMetric]
        row[`${r.mode}_n`] = r.n
      }
      return row
    })
  }, [data, fsMetric])
  const curve = useMemo(() => {
    const byOrder: Record<number, Record<string, number>> = {}
    for (const c of data?.curve ?? []) (byOrder[c.order] ??= { order: c.order })[c.mode] = c.cumulative
    return Object.values(byOrder).sort((a, b) => a.order - b.order)
  }, [data])

  if (error) return <ErrorNote error={error} />
  if (!data) return <Loading label="Computing statistics (2,000 bootstrap resamples)…" />
  const legend = modes.map((m) => ({ key: m, label: m, color: modeColor(m) }))
  const toggle = (k: string) =>
    setHidden((s) => {
      const n = new Set(s)
      if (n.has(k)) n.delete(k)
      else n.add(k)
      return n
    })
  const label = metric === 'success' ? 'Success rate' : 'Retries (failed checks)'

  return (
    <div>
      <PageHeader
        title="Results"
        description="Computed live from results/main with analyze.py's own functions (95% percentile bootstrap, 2,000 resamples over task rows pooled across seeds; paired: 5,000 resamples of (seed, task) pairs)."
      />
      <div className="grid gap-4 xl:grid-cols-2">
        {/* 1. success / retries per mode with CI */}
        <ChartCard
          title={`${label} per mode`}
          description={`Mean with 95% CI${split === 'ALL' ? ', all splits' : `, ${split} split`}.`}
          controls={
            <>
              <Segmented value={metric} onChange={setMetric} ariaLabel="Metric" options={[{ value: 'success', label: 'Success' }, { value: 'retries', label: 'Retries' }]} />
              <Segmented value={split} onChange={setSplit} ariaLabel="Split" options={SPLITS.map((s) => ({ value: s, label: s === 'ALL' ? 'All' : s }))} />
            </>
          }
          table={<DataTable head={['Mode', 'n', label]} rows={outcome.map((o) => [<span className="flex items-center gap-2"><ModeDot mode={o.mode} />{o.mode}</span>, o.n, ciText(o.ci)])} />}
        >
          <div className="h-[300px]">
            <ResponsiveContainer>
              <BarChart data={outcome} margin={{ top: 16, right: 8, bottom: 4, left: -12 }} barCategoryGap="22%">
                <CartesianGrid {...gridProps} />
                <XAxis dataKey="mode" {...axisProps} interval={0} angle={-20} textAnchor="end" height={50} />
                <YAxis {...axisProps} domain={metric === 'success' ? [0, 1] : [0, 'auto']} width={44} />
                <Tooltip
                  cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
                  content={({ active, payload }) =>
                    active && payload?.[0] ? (
                      <VizTooltip
                        title={payload[0].payload.mode}
                        rows={[
                          { label, value: fmt(payload[0].payload.mean), color: modeColor(payload[0].payload.mode) },
                          { label: '95% CI', value: `${fmt(payload[0].payload.ci.lo)} – ${fmt(payload[0].payload.ci.hi)}` },
                          { label: 'n', value: payload[0].payload.n },
                        ]}
                      />
                    ) : null
                  }
                />
                <Bar dataKey="mean" radius={barRadius} maxBarSize={44} isAnimationActive>
                  {outcome.map((o) => (
                    <Cell key={o.mode} fill={modeColor(o.mode)} />
                  ))}
                  <ErrorBar dataKey="err" width={8} strokeWidth={1.5} stroke="var(--viz-ink-2)" />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        {/* 2. paired differences */}
        <ChartCard
          title={`Paired difference: ${ref} minus each mode`}
          description={`Same seed and task, ${pairMetric === 'success' ? 'success (higher = ref better)' : 'retries (lower = ref better)'}. A CI that crosses 0 is not significant.`}
          controls={
            <>
              <div className="w-44">
                <ModePicker value={ref} onChange={setRef} modes={modes} ariaLabel="Reference mode" />
              </div>
              <Segmented value={pairMetric} onChange={setPairMetric} ariaLabel="Metric" options={[{ value: 'success', label: 'Success' }, { value: 'retries', label: 'Retries' }]} />
            </>
          }
          table={<DataTable head={['vs. mode', `Δ ${pairMetric}`, '95% CI']} rows={paired.map((p) => [p.mode, signed(p.ci.mean), `${signed(p.ci.lo)}, ${signed(p.ci.hi)}`])} />}
        >
          <div className="h-[300px]">
            <ResponsiveContainer>
              <ScatterChart margin={{ top: 8, right: 24, bottom: 4, left: 8 }}>
                <CartesianGrid stroke="var(--viz-grid)" horizontal={false} />
                <XAxis type="number" dataKey="x" {...axisProps} domain={['auto', 'auto']} tickFormatter={(v) => signed(v, 2)} />
                <YAxis type="category" dataKey="y" {...axisProps} width={110} />
                <ZAxis range={[90, 90]} />
                <ReferenceLine x={0} stroke="var(--viz-ink-2)" strokeDasharray="3 3" />
                <Tooltip
                  cursor={false}
                  content={({ active, payload }) =>
                    active && payload?.[0] ? (
                      <VizTooltip
                        title={`${ref} − ${payload[0].payload.mode}`}
                        rows={[
                          { label: `Δ ${pairMetric}`, value: signed(payload[0].payload.ci.mean), color: modeColor(payload[0].payload.mode) },
                          { label: '95% CI', value: `${signed(payload[0].payload.ci.lo)}, ${signed(payload[0].payload.ci.hi)}` },
                          { label: 'significant', value: payload[0].payload.ci.lo > 0 || payload[0].payload.ci.hi < 0 ? 'yes' : 'no' },
                        ]}
                      />
                    ) : null
                  }
                />
                <Scatter data={paired} isAnimationActive>
                  {paired.map((p) => (
                    <Cell key={p.mode} fill={modeColor(p.mode)} stroke="var(--viz-surface)" strokeWidth={2} />
                  ))}
                  <ErrorBar dataKey="err" direction="x" width={6} strokeWidth={1.5} stroke="var(--viz-ink-2)" />
                </Scatter>
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        {/* 3. first encounter vs seen before */}
        <ChartCard
          title="First encounter vs. seen before"
          description="Was a task of the same failure family earlier in that seed's order? Compare modes within a group: the groups differ in split mix."
          controls={<Segmented value={fsMetric} onChange={setFsMetric} ariaLabel="Metric" options={[{ value: 'success', label: 'Success' }, { value: 'retries', label: 'Retries' }]} />}
          table={
            <DataTable
              head={['Mode', 'First (n)', `First ${fsMetric}`, 'Seen (n)', `Seen ${fsMetric}`]}
              rows={modes.map((m) => {
                const f = data.first_seen.find((r) => r.mode === m && r.group === 'first')
                const s = data.first_seen.find((r) => r.mode === m && r.group === 'seen_before')
                return [m, f?.n ?? '–', ciText(f?.[fsMetric]), s?.n ?? '–', ciText(s?.[fsMetric])]
              })}
            />
          }
        >
          <div className="h-[300px]">
            <ResponsiveContainer>
              <BarChart data={firstSeen} margin={{ top: 16, right: 8, bottom: 4, left: -12 }} barGap={2} barCategoryGap="18%">
                <CartesianGrid {...gridProps} />
                <XAxis dataKey="group" {...axisProps} />
                <YAxis {...axisProps} domain={fsMetric === 'success' ? [0, 1] : [0, 'auto']} width={44} />
                <Tooltip
                  cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
                  content={({ active, payload, label: g }) =>
                    active && payload?.length ? (
                      <VizTooltip
                        title={g}
                        rows={payload.map((p) => ({
                          label: `${p.dataKey} (n ${p.payload[`${p.dataKey}_n`]})`,
                          value: ciText(p.payload[`${p.dataKey}_ci`]),
                          color: modeColor(String(p.dataKey)),
                        }))}
                      />
                    ) : null
                  }
                />
                {modes.map((m) => (
                  <Bar key={m} dataKey={m} fill={modeColor(m)} radius={barRadius} maxBarSize={26}>
                    <ErrorBar dataKey={`${m}_err`} width={4} strokeWidth={1.2} stroke="var(--viz-ink-2)" />
                  </Bar>
                ))}
              </BarChart>
            </ResponsiveContainer>
          </div>
          <Legend items={legend} />
        </ChartCard>

        {/* 4. traps */}
        <ChartCard
          title="Trap tasks: are misleading lessons used?"
          description="Share of the 12 trap tasks per mode where a lesson from another failure family was applied, was blocked by the context check, or the right lesson was reused."
          table={
            <DataTable
              head={['Mode', 'n', 'Wrong applied', 'Wrong blocked', 'Right reused', 'Success']}
              rows={data.traps.map((t) => [t.mode, t.n, fmt(t.wrong_applied), fmt(t.blocked), fmt(t.right_reused), fmt(t.success)])}
            />
          }
        >
          <div className="h-[300px]">
            <ResponsiveContainer>
              <BarChart data={data.traps} margin={{ top: 16, right: 8, bottom: 4, left: -12 }} barGap={2} barCategoryGap="20%">
                <CartesianGrid {...gridProps} />
                <XAxis dataKey="mode" {...axisProps} interval={0} angle={-20} textAnchor="end" height={50} />
                <YAxis {...axisProps} domain={[0, 1]} width={44} />
                <Tooltip
                  cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
                  content={({ active, payload }) =>
                    active && payload?.[0] ? (
                      <VizTooltip
                        title={payload[0].payload.mode}
                        rows={[
                          { label: 'wrong lesson applied', value: fmt(payload[0].payload.wrong_applied), color: 'var(--status-critical)' },
                          { label: 'wrong lesson blocked', value: fmt(payload[0].payload.blocked), color: 'var(--status-good)' },
                          { label: 'right lesson reused', value: fmt(payload[0].payload.right_reused), color: 'var(--series-1)' },
                          { label: 'trap success', value: fmt(payload[0].payload.success) },
                        ]}
                      />
                    ) : null
                  }
                />
                <Bar dataKey="wrong_applied" name="wrong applied" fill="var(--status-critical)" radius={barRadius} maxBarSize={22} />
                <Bar dataKey="blocked" name="blocked" fill="var(--status-good)" radius={barRadius} maxBarSize={22} />
                <Bar dataKey="right_reused" name="right reused" fill="var(--series-1)" radius={barRadius} maxBarSize={22} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <Legend
            items={[
              { key: 'w', label: '✕ wrong lesson applied', color: 'var(--status-critical)' },
              { key: 'b', label: '⊘ wrong lesson blocked', color: 'var(--status-good)' },
              { key: 'r', label: '✓ right lesson reused', color: 'var(--series-1)' },
            ]}
          />
        </ChartCard>

        {/* 5. cost */}
        <ChartCard
          title="Cost per task"
          description={`Tokens per task (mean, 95% CI). $ at ${data.prices.in}/1M in, ${data.prices.out}/1M out. Groq requests rejected with tool_use_failed report no usage and are not included.`}
          table={
            <DataTable
              head={['Mode', 'Tokens/task', 'LLM calls', 's/task', '$/task', '$ total']}
              rows={data.cost.map((c) => [c.mode, ciText(c.tokens, 0), fmt(c.llm_calls, 1), fmt(c.seconds, 1), c.usd_per_task.toFixed(4), c.usd_total.toFixed(3)])}
            />
          }
        >
          <div className="h-[300px]">
            <ResponsiveContainer>
              <BarChart data={data.cost.map((c) => ({ ...c, mean: c.tokens.mean, err: err(c.tokens) }))} margin={{ top: 16, right: 8, bottom: 4, left: 0 }}>
                <CartesianGrid {...gridProps} />
                <XAxis dataKey="mode" {...axisProps} interval={0} angle={-20} textAnchor="end" height={50} />
                <YAxis {...axisProps} tickFormatter={(v) => fmtK(v)} width={48} />
                <Tooltip
                  cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
                  content={({ active, payload }) => {
                    const c = payload?.[0]?.payload
                    return active && c ? (
                      <VizTooltip
                        title={c.mode}
                        rows={[
                          { label: 'tokens/task', value: fmtK(c.mean), color: modeColor(c.mode) },
                          { label: '95% CI', value: `${fmtK(c.tokens.lo)} – ${fmtK(c.tokens.hi)}` },
                          { label: 'LLM calls/task', value: fmt(c.llm_calls, 1) },
                          { label: '$/task', value: `$${c.usd_per_task.toFixed(4)}` },
                          { label: `$ total (${c.n} tasks)`, value: `$${c.usd_total.toFixed(3)}` },
                        ]}
                      />
                    ) : null
                  }}
                />
                <Bar dataKey="mean" radius={barRadius} maxBarSize={44}>
                  {data.cost.map((c) => (
                    <Cell key={c.mode} fill={modeColor(c.mode)} />
                  ))}
                  <ErrorBar dataKey="err" width={8} strokeWidth={1.5} stroke="var(--viz-ink-2)" />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        {/* 6. learning curve */}
        <ChartCard
          title="Learning curve"
          description="Cumulative success rate over the position in the task sequence (all seeds pooled). Click a legend entry to hide a mode."
          table={
            <DataTable
              head={['Mode', 'after 8', 'after 16', 'after 24', 'after 32']}
              rows={modes.map((m) => [m, ...[8, 16, 24, 32].map((k) => fmt(curve.find((c) => c.order === k)?.[m]))])}
            />
          }
        >
          <div className="h-[300px]">
            <ResponsiveContainer>
              <LineChart data={curve} margin={{ top: 8, right: 16, bottom: 4, left: -12 }}>
                <CartesianGrid {...gridProps} />
                <XAxis dataKey="order" {...axisProps} />
                <YAxis {...axisProps} domain={[0.3, 1]} ticks={[0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1]} tickFormatter={(v) => fmt(v, 1)} allowDataOverflow width={44} />
                <Tooltip
                  cursor={{ stroke: 'var(--viz-axis)' }}
                  content={({ active, payload, label: o }) =>
                    active && payload?.length ? (
                      <VizTooltip
                        title={`after task #${o}`}
                        rows={[...payload]
                          .sort((a, b) => Number(b.value) - Number(a.value))
                          .map((p) => ({ label: String(p.dataKey), value: fmt(Number(p.value)), color: modeColor(String(p.dataKey)) }))}
                      />
                    ) : null
                  }
                />
                {modes
                  .filter((m) => !hidden.has(m))
                  .map((m) => (
                    <Line key={m} type="monotone" dataKey={m} stroke={modeColor(m)} strokeWidth={m === 'full' ? 2.5 : 2} dot={false} activeDot={{ r: 4, strokeWidth: 2, stroke: 'var(--viz-surface)' }} />
                  ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
          <Legend items={legend} onToggle={toggle} hidden={hidden} />
        </ChartCard>
      </div>
    </div>
  )
}
