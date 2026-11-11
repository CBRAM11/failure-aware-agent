import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ErrorBar, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Cell } from 'recharts'
import { ChartCard, DataTable, Legend, ModeTick, VizTooltip, axisProps, gridProps } from '@/components/charts'
import { ModePicker, Segmented } from '@/components/Field'
import { ModeName, Term } from '@/components/help'
import { ErrorNote, Loading, PageHeader } from '@/components/Layout'
import { OutcomeDotChart, PairedChart, err } from '@/components/resultCharts'
import { useApi, type CI, type Stats } from '@/lib/api'
import { MODE_KIND, MODE_NAME, MODE_SHORTNAME, SPLIT_INFO, capital, fmt, fmtK, modeColor, pct, phrase, pts } from '@/lib/modes'

type Metric = 'success' | 'retries'
const SPLITS = ['ALL', 'train', 'near', 'trap', 'far'] as const
const ciText = (c?: CI | null, d = 2) => (c ? `${fmt(c.mean, d)} [${fmt(c.lo, d)}, ${fmt(c.hi, d)}]` : '–')
const ciPct = (c?: CI | null) => (c ? `${pct(c.mean)} (${pct(c.lo)}–${pct(c.hi)})` : '–')
const barRadius: [number, number, number, number] = [4, 4, 0, 0]
const NO_MEMORY = new Set(['none', 'reflexion', 'diag_only'])

/** Trap chart axis tick: versions without memory get a "no memory, nothing to block" note in their empty slot. */
function TrapTick(props: { x?: number; y?: number; payload?: { value: string } }) {
  const m = props.payload?.value ?? ''
  const x = props.x ?? 0
  const y = props.y ?? 0
  return (
    <g>
      <ModeTick {...props} />
      {NO_MEMORY.has(m) && (
        <text x={x} y={y - 46} textAnchor="middle" fontSize={10} fill="var(--viz-muted)" data-nomem>
          {['no memory,', 'nothing', 'to block'].map((l, k) => (
            <tspan key={k} x={x} dy={k ? 12 : 0}>
              {l}
            </tspan>
          ))}
        </text>
      )}
    </g>
  )
}
const name = (m: string) => MODE_SHORTNAME[m] ?? m
const metricOptions = [
  { value: 'success' as const, label: 'Tasks fixed' },
  { value: 'retries' as const, label: 'Failed checks' },
]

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
    () => (data?.outcomes ?? []).filter((o) => o.split === split).map((o) => ({ mode: o.mode, n: o.n, ci: o[metric] })),
    [data, split, metric],
  )
  const firstSeen = useMemo(() => {
    const groups = ['first', 'seen_before'] as const
    return groups.map((g) => {
      const row: Record<string, unknown> = { group: g === 'first' ? 'First time' : 'Seen before' }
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

  // ---------------------------------------------------------------- plain-English takeaways
  const oc = (m: string) => outcome.find((o) => o.mode === m)?.ci
  const splitWords = split === 'ALL' ? '' : `On “${SPLIT_INFO[split].label}” tasks, `
  const our = splitWords ? 'our' : 'Our'
  const outcomeTakeaway =
    metric === 'success'
      ? `${splitWords}${our} agent and diagnosis-only fix ${pct(oc('full')?.mean)} and ${pct(oc('diag_only')?.mean)} of tasks; just retrying fixes ${pct(oc('none')?.mean)}.`
      : `${splitWords}${our} agent has ${fmt(oc('full')?.mean)} failed checks per task, diagnosis-only ${fmt(oc('diag_only')?.mean)}, just retrying ${fmt(oc('none')?.mean)}.`
  const better = data.paired.filter((p) => (pairMetric === 'success' ? (p[pairMetric].lo ?? 0) > 0 : (p[pairMetric].hi ?? 0) < 0))
  // One simple sentence: who the reference clearly beats; everything else could be luck.
  const nBetter = better.length
  const beatsSimpler = nBetter > 0 && better.every((p) => MODE_KIND[p.mode] === 'baseline')
  const pairedTakeaway =
    ref === 'full' && beatsSimpler
      ? `Our agent beats the ${nBetter === 3 ? 'three ' : ''}simpler methods. Against diagnosis-only and the other one-part-removed versions, the difference could be luck.`
      : nBetter
        ? `${capital(phrase(ref))} clearly beats ${better.map((p) => phrase(p.mode)).join(', ')}; the other differences could be luck.`
        : `${capital(phrase(ref))} is not clearly better than any other version.`
  const fs = (m: string, g: 'first' | 'seen_before') => data.first_seen.find((r) => r.mode === m && r.group === g)?.[fsMetric]?.mean
  const fsTakeaway =
    fsMetric === 'success'
      ? `Memory does not help on repeated failure types here: ${pct(fs('full', 'seen_before'))} for our agent vs. ${pct(fs('diag_only', 'seen_before'))} for diagnosis-only.`
      : `On repeated failure types, our agent has ${fmt(fs('full', 'seen_before'))} failed checks per task vs. ${fmt(fs('diag_only', 'seen_before'))} for diagnosis-only.`
  const trap = (m: string) => data.traps.find((t) => t.mode === m)
  const trapTakeaway = `Our agent blocked ${pct(trap('full')?.blocked)} of misleading lessons, but without the safety check it still fixed ${pct(trap('full_noctx')?.success)} of traps.`
  const cost = (m: string) => data.cost.find((c) => c.mode === m)
  const costTakeaway = `Diagnosis-only is the cheapest (${fmtK(cost('diag_only')?.tokens.mean)} tokens per task); our agent uses ${fmtK(cost('full')?.tokens.mean)}.`
  const lastRow = curve[curve.length - 1] ?? {}
  const curveTakeaway = `By the end, our agent and diagnosis-only are at ${pct(lastRow.full)}; just retrying is at ${pct(lastRow.none)}.`

  const legend = modes.map((m) => ({ key: m, label: name(m), color: modeColor(m) }))
  const toggle = (k: string) =>
    setHidden((s) => {
      const n = new Set(s)
      if (n.has(k)) n.delete(k)
      else n.add(k)
      return n
    })
  const metricLabel = metric === 'success' ? 'Tasks fixed' : 'Failed checks'

  return (
    <div>
      <PageHeader
        title="Results"
        description={
          <>
            All numbers come straight from the experiment files (results/main), computed with the project’s own analysis code. Ranges are{' '}
            <Term k="ci">likely ranges</Term>; differences are <Term k="paired">differences on the same tasks</Term>.
          </>
        }
        help={[
          'Each chart compares the versions of the agent: blue is our agent, orange is diagnosis-only, the grays are versions with one part removed and simpler methods.',
          'A dot is the average; the line through it is the likely range. If two ranges overlap a lot, the gap may be luck.',
          'The bold sentence above each chart says what it shows. “Table” switches any chart to exact numbers.',
          'Hover any dot or bar for details; hover a dotted-underlined word for its meaning.',
        ]}
      />
      <div className="grid gap-4 xl:grid-cols-2">
        {/* 1. success / retries per mode: sorted dots with likely-range whiskers */}
        <ChartCard
          title={<>{metric === 'success' ? <Term k="success">Tasks fixed</Term> : <Term k="retries">Failed checks</Term>} per version</>}
          takeaway={outcomeTakeaway}
          description={<>Average with its <Term k="ci">likely range</Term>{split === 'ALL' ? ', all tasks' : `, ${SPLIT_INFO[split].label} tasks only`}. Sorted best first.</>}
          controls={
            <>
              <Segmented value={metric} onChange={setMetric} ariaLabel="Metric" options={metricOptions} />
              <Segmented value={split} onChange={setSplit} ariaLabel="Task group" options={SPLITS.map((s) => ({ value: s, label: s === 'ALL' ? 'All' : SPLIT_INFO[s].label }))} />
            </>
          }
          table={<DataTable head={['Version', 'task runs', metricLabel]} rows={outcome.map((o) => [<ModeName key="m" mode={o.mode} />, o.n, metric === 'success' ? ciPct(o.ci) : ciText(o.ci)])} />}
        >
          <OutcomeDotChart rows={outcome} metric={metric} />
        </ChartCard>

        {/* 2. paired differences */}
        <ChartCard
          title={<><Term k="paired">Difference on the same tasks</Term>: {phrase(ref)} minus each version</>}
          takeaway={pairedTakeaway}
          description={`Same run and task, compared one by one. ${pairMetric === 'success' ? 'Right of 0 = the reference fixes more.' : 'Left of 0 = the reference needs fewer attempts.'} A range that crosses 0 could be luck.`}
          controls={
            <>
              <div className="w-60">
                <ModePicker value={ref} onChange={setRef} modes={modes} ariaLabel="Reference version" />
              </div>
              <Segmented value={pairMetric} onChange={setPairMetric} ariaLabel="Metric" options={metricOptions} />
            </>
          }
          table={
            <DataTable
              head={['vs. version', 'difference', 'likely range']}
              rows={data.paired.map((p) => [<ModeName key="m" mode={p.mode} />, pairMetric === 'success' ? pts(p.success.mean) : fmt(p.retries.mean), pairMetric === 'success' ? `${pts(p.success.lo)} to ${pts(p.success.hi)}` : `${fmt(p.retries.lo)} to ${fmt(p.retries.hi)}`])}
            />
          }
        >
          <PairedChart rows={data.paired.map((p) => ({ mode: p.mode, ci: p[pairMetric] }))} refMode={ref} metric={pairMetric} />
        </ChartCard>

        {/* 3. first encounter vs seen before */}
        <ChartCard
          title={<Term k="firstSeen">First time vs. seen before</Term>}
          takeaway={fsTakeaway}
          description="Had a task with the same failure type already come up earlier in that run? Memory can only help on “seen before”. Compare versions within a group (the groups contain different task mixes)."
          controls={<Segmented value={fsMetric} onChange={setFsMetric} ariaLabel="Metric" options={metricOptions} />}
          table={
            <DataTable
              head={['Version', 'First (n)', 'First time', 'Seen (n)', 'Seen before']}
              rows={modes.map((m) => {
                const f = data.first_seen.find((r) => r.mode === m && r.group === 'first')
                const s = data.first_seen.find((r) => r.mode === m && r.group === 'seen_before')
                return [<ModeName key="m" mode={m} />, f?.n ?? '–', fsMetric === 'success' ? ciPct(f?.[fsMetric]) : ciText(f?.[fsMetric]), s?.n ?? '–', fsMetric === 'success' ? ciPct(s?.[fsMetric]) : ciText(s?.[fsMetric])]
              })}
            />
          }
        >
          <div className="h-[300px]">
            <ResponsiveContainer>
              <BarChart data={firstSeen} margin={{ top: 16, right: 8, bottom: 4, left: -8 }} barGap={2} barCategoryGap="18%">
                <CartesianGrid {...gridProps} />
                <XAxis dataKey="group" {...axisProps} />
                <YAxis {...axisProps} domain={fsMetric === 'success' ? [0, 1] : [0, 'auto']} tickFormatter={(v) => (fsMetric === 'success' ? pct(v) : fmt(v, 1))} width={48} />
                <Tooltip
                  cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
                  content={({ active, payload, label: g }) =>
                    active && payload?.length ? (
                      <VizTooltip
                        title={g}
                        rows={payload.map((p) => ({
                          label: `${name(String(p.dataKey))} (${p.payload[`${p.dataKey}_n`]} runs)`,
                          value: fsMetric === 'success' ? ciPct(p.payload[`${p.dataKey}_ci`]) : ciText(p.payload[`${p.dataKey}_ci`]),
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

        {/* 4. traps: green = correct lesson behaviour, red = wrong lesson applied */}
        <ChartCard
          title={<><Term k="trap">Trap tasks</Term>: are misleading lessons used?</>}
          takeaway={trapTakeaway}
          description="Share of the 12 trap task runs per version where a lesson from a different failure type was applied (red), was blocked by the safety check (green), or the right lesson was reused (light green)."
          table={
            <DataTable
              head={['Version', 'runs', 'Wrong lesson applied', 'Wrong lesson blocked', 'Right lesson reused', 'Fixed']}
              rows={data.traps.map((t) => [<ModeName key="m" mode={t.mode} />, t.n, pct(t.wrong_applied), pct(t.blocked), pct(t.right_reused), pct(t.success)])}
            />
          }
        >
          <div className="h-[300px]">
            <ResponsiveContainer>
              <BarChart data={data.traps} margin={{ top: 16, right: 8, bottom: 4, left: -8 }} barGap={2} barCategoryGap="20%">
                <CartesianGrid {...gridProps} />
                <XAxis dataKey="mode" {...axisProps} interval={0} height={48} tick={<TrapTick />} />
                <YAxis {...axisProps} domain={[0, 1]} tickFormatter={(v) => pct(v)} width={48} />
                <Tooltip
                  cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
                  content={({ active, payload }) =>
                    active && payload?.[0] ? (
                      <VizTooltip
                        title={MODE_NAME[payload[0].payload.mode]}
                        rows={[
                          { label: 'wrong lesson applied', value: pct(payload[0].payload.wrong_applied), color: 'var(--status-critical)' },
                          { label: 'wrong lesson blocked', value: pct(payload[0].payload.blocked), color: 'var(--status-good)' },
                          { label: 'right lesson reused', value: pct(payload[0].payload.right_reused), color: 'var(--status-good-soft)' },
                          { label: 'trap tasks fixed', value: pct(payload[0].payload.success) },
                        ]}
                      />
                    ) : null
                  }
                />
                <Bar dataKey="wrong_applied" name="wrong applied" fill="var(--status-critical)" radius={barRadius} maxBarSize={22} />
                <Bar dataKey="blocked" name="blocked" fill="var(--status-good)" radius={barRadius} maxBarSize={22} />
                <Bar dataKey="right_reused" name="right reused" fill="var(--status-good-soft)" radius={barRadius} maxBarSize={22} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <Legend
            items={[
              { key: 'w', label: '✕ wrong lesson applied', color: 'var(--status-critical)' },
              { key: 'b', label: '⊘ wrong lesson blocked', color: 'var(--status-good)' },
              { key: 'r', label: '✓ right lesson reused', color: 'var(--status-good-soft)' },
            ]}
          />
        </ChartCard>

        {/* 5. cost */}
        <ChartCard
          title={<>Cost per task (<Term k="tokens">AI text used</Term>)</>}
          takeaway={costTakeaway}
          description={`Tokens per task with the likely range. $ at ${data.prices.in} per million tokens read, ${data.prices.out} per million written. Requests the AI service rejected report no usage and are not included.`}
          table={
            <DataTable
              head={['Version', 'Tokens/task', 'AI calls', 'seconds/task', '$/task', '$ total']}
              rows={data.cost.map((c) => [<ModeName key="m" mode={c.mode} />, ciText(c.tokens, 0), fmt(c.llm_calls, 1), fmt(c.seconds, 1), c.usd_per_task.toFixed(4), c.usd_total.toFixed(3)])}
            />
          }
        >
          <div className="h-[300px]">
            <ResponsiveContainer>
              <BarChart data={data.cost.map((c) => ({ ...c, mean: c.tokens.mean, err: err(c.tokens) }))} margin={{ top: 16, right: 8, bottom: 4, left: 0 }}>
                <CartesianGrid {...gridProps} />
                <XAxis dataKey="mode" {...axisProps} interval={0} height={48} tick={<ModeTick />} />
                <YAxis {...axisProps} tickFormatter={(v) => fmtK(v)} width={48} />
                <Tooltip
                  cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
                  content={({ active, payload }) => {
                    const c = payload?.[0]?.payload
                    return active && c ? (
                      <VizTooltip
                        title={MODE_NAME[c.mode]}
                        rows={[
                          { label: 'tokens per task', value: fmtK(c.mean), color: modeColor(c.mode) },
                          { label: 'likely range', value: `${fmtK(c.tokens.lo)} – ${fmtK(c.tokens.hi)}` },
                          { label: 'AI calls per task', value: fmt(c.llm_calls, 1) },
                          { label: '$ per task', value: `$${c.usd_per_task.toFixed(4)}` },
                          { label: `$ total (${c.n} task runs)`, value: `$${c.usd_total.toFixed(3)}` },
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
          title={<Term k="curve">Progress over the task list</Term>}
          takeaway={curveTakeaway}
          description="Share of tasks fixed so far, after each position in the task order (all three runs together). Click a name below the chart to hide that version."
          table={
            <DataTable
              head={['Version', 'after 8', 'after 16', 'after 24', 'after 32']}
              rows={modes.map((m) => [<ModeName key="m" mode={m} />, ...[8, 16, 24, 32].map((k) => pct(curve.find((c) => c.order === k)?.[m]))])}
            />
          }
        >
          <div className="h-[300px]">
            <ResponsiveContainer>
              <LineChart data={curve} margin={{ top: 8, right: 16, bottom: 4, left: -8 }}>
                <CartesianGrid {...gridProps} />
                <XAxis dataKey="order" {...axisProps} />
                <YAxis {...axisProps} domain={[0.3, 1]} ticks={[0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1]} tickFormatter={(v) => pct(v)} allowDataOverflow width={48} />
                <Tooltip
                  cursor={{ stroke: 'var(--viz-axis)' }}
                  content={({ active, payload, label: o }) =>
                    active && payload?.length ? (
                      <VizTooltip
                        title={`after task #${o}`}
                        rows={[...payload]
                          .sort((a, b) => Number(b.value) - Number(a.value))
                          .map((p) => ({ label: name(String(p.dataKey)), value: pct(Number(p.value)), color: modeColor(String(p.dataKey)) }))}
                      />
                    ) : null
                  }
                />
                {modes
                  .filter((m) => !hidden.has(m))
                  .map((m) => (
                    <Line
                      key={m}
                      type="monotone"
                      dataKey={m}
                      stroke={modeColor(m)}
                      strokeWidth={m === 'full' || m === 'diag_only' ? 2.75 : 1.75}
                      dot={false}
                      activeDot={{ r: 4, strokeWidth: 2, stroke: 'var(--viz-surface)' }}
                    />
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
