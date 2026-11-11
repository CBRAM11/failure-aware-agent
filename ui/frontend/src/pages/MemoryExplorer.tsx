import { AnimatePresence, motion } from 'framer-motion'
import { Ban, Filter } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ChartCard, VizTooltip, axisProps, gridProps } from '@/components/charts'
import { Field, ModePicker, Picker } from '@/components/Field'
import { Takeaway, Term } from '@/components/help'
import { ErrorNote, Loading, PageHeader } from '@/components/Layout'
import { ConfidenceBar } from '@/components/LessonCard'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useApi, type Lesson, type MemoryView, type ModeInfo } from '@/lib/api'
import { NO_MEMORY_MODES } from '@/lib/graph'
import { FAMILY_LABEL, SPLIT_INFO, familyColor, fmt, phrase, runLabel } from '@/lib/modes'
import { cn } from '@/lib/utils'

const show = (v: unknown) => (typeof v === 'boolean' ? (v ? 'yes' : 'no') : String(v))

const EVENT_TEXT: Record<string, string> = { created: 'saved', helped: 'helped', harmed: 'made it worse', neutral: 'no effect' }
const FACT_PLAIN: Record<string, string> = {
  subject_is_local: 'Local file with the package’s name?',
  subject_is_installable: 'Installable package?',
  example_file_exists: 'Example file to copy?',
}

function LessonTile({ l, active, onHover, onSelect, retireBelow }: { l: Lesson; active: boolean; onHover: (id: string | null) => void; onSelect: (id: string) => void; retireBelow: number }) {
  return (
    <motion.button
      layout
      initial={{ opacity: 0, scale: 0.98 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0 }}
      onMouseEnter={() => onHover(l.id)}
      onMouseLeave={() => onHover(null)}
      onFocus={() => onHover(l.id)}
      onBlur={() => onHover(null)}
      onClick={() => onSelect(l.id)}
      className={cn('rounded-xl border border-l-4 bg-card p-3 text-left text-sm transition-shadow hover:shadow-md', active && 'ring-2 ring-[var(--node-glow)]', l.retired && 'opacity-60')}
      style={{ borderLeftColor: familyColor(l.family ?? '') }}
    >
      <div className="flex flex-wrap items-center gap-1.5">
        <code className="text-xs font-semibold">{l.id}</code>
        <Badge variant="secondary" className="gap-1.5">
          <span className="size-2 rounded-full" style={{ background: familyColor(l.family ?? '') }} aria-hidden />
          {FAMILY_LABEL[l.family ?? ''] ?? l.family}
        </Badge>
        {l.retired && <Badge variant="destructive">retired</Badge>}
        <span className="ml-auto text-xs tabular text-muted-foreground">trust {fmt(l.confidence)}</span>
      </div>
      {l.error_type && (
        <p className="mt-1.5 font-mono text-[11px] text-muted-foreground">
          {l.error_type}: {l.pattern}
        </p>
      )}
      <p className="mt-1.5 line-clamp-4 leading-snug">{l.fix || l.text}</p>
      <div className="mt-2">
        <ConfidenceBar value={l.confidence} retireBelow={retireBelow} />
      </div>
      <div className="mt-2 flex flex-wrap gap-x-3 text-[11px] text-muted-foreground">
        <span>learned on {l.source_task}</span>
        <span className="tabular">used {l.uses}×</span>
        <span className="tabular text-[var(--status-good-text)]">helped {l.helped}</span>
        <span className="tabular text-[var(--status-critical)]">made it worse {l.harmed}</span>
      </div>
    </motion.button>
  )
}

export default function MemoryExplorer() {
  const [params, setParams] = useSearchParams()
  const modes = useApi<{ modes: ModeInfo[] }>('/modes')
  const memModes = (modes.data?.modes ?? []).filter((m) => !NO_MEMORY_MODES.has(m.mode)).map((m) => m.mode)
  const mode = params.get('mode') ?? 'full'
  const seed = Number(params.get('seed') ?? 0)
  const set = (k: string, v: string | number) => {
    const p = new URLSearchParams(params)
    p.set(k, String(v))
    setParams(p, { replace: true })
  }
  const { data, error } = useApi<MemoryView>(`/memory/${mode}/${seed}`)
  const [families, setFamilies] = useState<Set<string>>(new Set())
  const [hover, setHover] = useState<string | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const seeds = modes.data?.modes.find((m) => m.mode === mode)?.seeds ?? [0]

  const lessons = useMemo(() => (data?.lessons ?? []).filter((l) => !families.size || families.has(l.family ?? '')), [data, families])
  const focus = hover ?? selected
  // One row per position in the task order; one column per lesson (confidence after that task).
  const series = useMemo(() => {
    if (!data) return []
    return data.order.map((task, i) => {
      const row: Record<string, number | string | null> = { pos: i + 1, task }
      for (const l of lessons) {
        const pts = (l.history ?? []).filter((p) => p.order <= i + 1)
        row[l.id] = pts.length ? pts[pts.length - 1].confidence : null
      }
      return row
    })
  }, [data, lessons])
  const eventsAt = useMemo(() => {
    const m: Record<string, { lesson: string; event: string; why: string; confidence: number }[]> = {}
    for (const l of lessons) for (const p of l.history ?? []) (m[p.order] ??= []).push({ lesson: l.id, event: p.event, why: p.why, confidence: p.confidence })
    return m
  }, [lessons])
  const toggleFamily = (f: string) =>
    setFamilies((s) => {
      const n = new Set(s)
      if (n.has(f)) n.delete(f)
      else n.add(f)
      return n
    })
  const blocking = (data?.blocking ?? []).filter((b) => !families.size || families.has(b.lesson_family) || families.has(b.task_family))
  const familyOf = Object.fromEntries((data?.lessons ?? []).map((l) => [l.id, l.family ?? '']))
  const name = phrase(mode)
  const gained = lessons.filter((l) => (l.confidence ?? 0) > (data?.initial_confidence ?? 0.6)).length
  const retired = lessons.filter((l) => l.retired).length
  const confTakeaway = data
    ? lessons.length
      ? `In ${runLabel(seed)}, ${name} saved ${lessons.length} lesson${lessons.length === 1 ? '' : 's'}${families.size ? ' of the chosen types' : ''}: ${gained} gained trust${retired ? `, ${retired} ${retired === 1 ? 'was' : 'were'} retired` : ', none was retired'}.`
      : 'No lessons of the chosen types.'
    : null
  const fixedAfterBlock = blocking.filter((b) => b.success).length
  const blockTakeaway = blocking.length
    ? `The safety check blocked a lesson ${blocking.length} time${blocking.length === 1 ? '' : 's'}; ${fixedAfterBlock} of those tasks were still fixed.`
    : 'Nothing was blocked in this run.'

  return (
    <div>
      <PageHeader
        title="Memory Explorer"
        description={
          <>
            Every <Term k="lesson">lesson</Term> one version saved during one run, how much it was trusted over time, and every time the <Term k="context">safety check</Term> blocked a
            lesson.
          </>
        }
        help={[
          'The agent writes a lesson after each fixed task. This page shows all lessons one version saved during one run (choose them at the top).',
          'The chart shows each lesson’s trust score over the task list: up when it helped, down when it made things worse; below the red line it is retired.',
          'Colors are failure types and match the filter chips; hover a lesson card to highlight its line.',
          'The table at the bottom lists every time a lesson was blocked because the project was different, and which fact differed.',
        ]}
      />
      <Card className="mb-4 gap-3 py-4">
        <CardContent className="flex flex-wrap items-end gap-3 px-4">
          <Field label={<Term k="mode">Version</Term>} className="w-72 max-w-full">
            <ModePicker value={mode} onChange={(m) => set('mode', m)} modes={memModes.length ? memModes : [mode]} />
          </Field>
          <Field label={<Term k="seed">Run</Term>} className="w-28">
            <Picker value={seed} onChange={(s) => set('seed', s)} options={seeds.map((s) => ({ value: s, label: runLabel(s) }))} ariaLabel="Run" />
          </Field>
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <span className="flex items-center gap-1 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
              <Filter className="size-3" aria-hidden /> <Term k="family">Failure type</Term>
            </span>
            <div className="flex flex-wrap gap-1">
              {(data?.families ?? []).map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => toggleFamily(f)}
                  aria-pressed={families.has(f)}
                  className={cn('flex items-center gap-1.5 rounded-full border-2 px-2.5 py-0.5 text-xs transition-colors', families.has(f) ? 'bg-accent font-medium text-foreground' : 'border-transparent bg-muted/50 text-muted-foreground hover:bg-accent')}
                  style={families.has(f) ? { borderColor: familyColor(f) } : undefined}
                >
                  <span className="size-2.5 rounded-full" style={{ background: familyColor(f) }} aria-hidden />
                  {FAMILY_LABEL[f] ?? f}
                </button>
              ))}
              {!!families.size && (
                <button type="button" className="px-2 text-xs underline" onClick={() => setFamilies(new Set())}>
                  clear
                </button>
              )}
            </div>
          </div>
        </CardContent>
      </Card>
      {error ? (
        <ErrorNote error={error} />
      ) : !data ? (
        <Loading />
      ) : (
        <div className="space-y-4">
          <ChartCard
            title={<><Term k="confidence">Trust score</Term> of each lesson across the task list</>}
            takeaway={confTakeaway}
            description={
              <>
                Each line is one lesson, colored by failure type (hover a card to highlight it). It starts at {data.initial_confidence} when saved; +0.15 when it helped, −0.25 when it made
                things worse; below {data.retire_below} it is retired. {mode === 'full_nolifecycle' && 'In this version trust never changes.'}
              </>
            }
          >
            <div className="h-[300px]">
              <ResponsiveContainer>
                <LineChart data={series} margin={{ top: 8, right: 16, bottom: 4, left: -8 }}>
                  <CartesianGrid {...gridProps} />
                  <XAxis dataKey="pos" {...axisProps} tickFormatter={(p) => data.order[p - 1] ?? ''} interval="preserveStartEnd" minTickGap={14} />
                  <YAxis domain={[0, 1]} ticks={[0, 0.3, 0.6, 0.9]} {...axisProps} width={40} />
                  <ReferenceLine y={data.retire_below} stroke="var(--status-critical)" strokeDasharray="4 3" label={{ value: 'retired below this', fill: 'var(--viz-muted)', fontSize: 10, position: 'insideBottomRight' }} />
                  <Tooltip
                    cursor={{ stroke: 'var(--viz-axis)' }}
                    content={({ active, label }) => {
                      if (!active || label == null) return null
                      const evs = eventsAt[label as number] ?? []
                      return (
                        <VizTooltip
                          title={`#${label} · ${data.order[(label as number) - 1]}`}
                          rows={evs.length ? evs.map((e) => ({ label: `${e.lesson} ${EVENT_TEXT[e.event] ?? e.event}`, value: fmt(e.confidence), color: familyColor(familyOf[e.lesson] ?? '') })) : [{ label: 'no lesson changed', value: '' }]}
                        />
                      )
                    }}
                  />
                  {lessons.map((l) => (
                    <Line
                      key={l.id}
                      type="stepAfter"
                      dataKey={l.id}
                      connectNulls={false}
                      dot={false}
                      activeDot={false}
                      isAnimationActive={false}
                      stroke={familyColor(l.family ?? '')}
                      strokeOpacity={focus && focus !== l.id ? 0.2 : focus === l.id ? 1 : 0.85}
                      strokeWidth={focus === l.id ? 3 : 1.75}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          <div>
            <h2 className="mb-2 text-sm font-semibold">
              {lessons.length} lesson{lessons.length === 1 ? '' : 's'}
              <span className="ml-2 font-normal text-muted-foreground">as they were after all {data.order.length} tasks</span>
            </h2>
            {lessons.length ? (
              <motion.div layout className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                <AnimatePresence>
                  {lessons.map((l) => (
                    <LessonTile key={l.id} l={l} active={focus === l.id} onHover={setHover} onSelect={(id) => setSelected((s) => (s === id ? null : id))} retireBelow={data.retire_below} />
                  ))}
                </AnimatePresence>
              </motion.div>
            ) : (
              <p className="text-sm text-muted-foreground">No lessons match.</p>
            )}
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Ban className="size-4 text-[var(--status-critical)]" aria-hidden /> <Term k="blocked">Blocked lessons</Term> ({blocking.length})
              </CardTitle>
              <Takeaway className="mt-1">{blockTakeaway}</Takeaway>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              {blocking.length ? (
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b text-left text-xs text-muted-foreground">
                      <th className="py-2 pr-3 font-medium">#</th>
                      <th className="py-2 pr-3 font-medium">Task</th>
                      <th className="py-2 pr-3 font-medium">Blocked lesson</th>
                      <th className="py-2 pr-3 font-medium">What was different in this project</th>
                      <th className="py-2 font-medium">Task result</th>
                    </tr>
                  </thead>
                  <tbody>
                    {blocking.map((b, i) => (
                      <tr key={i} className="border-b align-top last:border-0">
                        <td className="py-2 pr-3 tabular text-muted-foreground">{b.order}</td>
                        <td className="py-2 pr-3">
                          <code className="font-semibold">{b.task}</code> <span className="text-xs text-muted-foreground">{SPLIT_INFO[b.split]?.label ?? b.split}</span>
                          <div className="text-xs text-muted-foreground">{FAMILY_LABEL[b.task_family] ?? b.task_family}</div>
                        </td>
                        <td className="max-w-[340px] py-2 pr-3">
                          <code>{b.lesson}</code> <span className="text-xs text-muted-foreground">learned on {b.source_task} · {FAMILY_LABEL[b.lesson_family] ?? b.lesson_family}</span>
                          <div className="line-clamp-2 text-xs">{b.lesson_fix}</div>
                        </td>
                        <td className="py-2 pr-3 text-xs">
                          {b.conflicts.length
                            ? b.conflicts.map((c) => (
                                <div key={c.fact}>
                                  {FACT_PLAIN[c.fact] ?? c.fact} lesson: {show(c.lesson)}, this project: <span className="font-semibold">{show(c.task)}</span>
                                  <div className="font-mono text-[10px] text-muted-foreground">{c.fact}</div>
                                </div>
                              ))
                            : <span className="text-muted-foreground">blocked on a later attempt, after the failure or the repo had changed</span>}
                        </td>
                        <td className="py-2 text-xs">
                          <span className={b.success ? 'text-[var(--status-good-text)]' : 'text-[var(--status-critical)]'}>{b.success ? 'fixed' : 'not fixed'}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="text-sm text-muted-foreground">{['full_noctx', 'freetext', 'full_nosig'].includes(mode) ? 'This version has no safety check, so nothing is ever blocked.' : 'No lessons were blocked.'}</p>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}
