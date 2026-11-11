import { motion } from 'framer-motion'
import { ArrowLeftRight, CheckCircle2, XCircle } from 'lucide-react'
import { useEffect, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AgentGraph } from '@/components/AgentGraph'
import { Field, ModeDot, ModePicker, Picker, Segmented } from '@/components/Field'
import { ErrorNote, Loading, PageHeader } from '@/components/Layout'
import { FixesPanel, LessonsPanel, ReplayControls, VerdictBanner } from '@/components/RunPanels'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { usePlayer } from '@/hooks/usePlayer'
import { useApi, type ModeInfo, type Replay, type Step, type Task } from '@/lib/api'
import { derive } from '@/lib/derive'
import { FAMILY_LABEL, MODE_SHORT, SPLIT_INFO, fmtK } from '@/lib/modes'
import { cn } from '@/lib/utils'

/**
 * Two recorded runs of the same task on one clock. "step" sync advances both by one step per tick;
 * "check" sync lines the runs up at each verify (both reach check k together), so retries compare directly.
 */
function align(a: Step[], b: Step[], sync: 'step' | 'check'): [number[], number[]] {
  if (sync === 'step') {
    const n = Math.max(a.length, b.length)
    return [Array.from({ length: n }, (_, i) => Math.min(i, a.length - 1)), Array.from({ length: n }, (_, i) => Math.min(i, b.length - 1))]
  }
  const segs = (s: Step[]) => {
    const out: number[][] = [[]]
    s.forEach((x, i) => {
      out[out.length - 1].push(i)
      if (x.node === 'verify') out.push([])
    })
    return out.filter((g) => g.length)
  }
  const sa = segs(a)
  const sb = segs(b)
  const ia: number[] = []
  const ib: number[] = []
  let la = -1
  let lb = -1
  for (let k = 0; k < Math.max(sa.length, sb.length); k++) {
    const ga = sa[k] ?? []
    const gb = sb[k] ?? []
    for (let j = 0; j < Math.max(ga.length, gb.length); j++) {
      la = ga[Math.min(j, ga.length - 1)] ?? la
      lb = gb[Math.min(j, gb.length - 1)] ?? lb
      ia.push(la)
      ib.push(lb)
    }
  }
  return [ia, ib]
}

function Side({ mode, replay, index }: { mode: string; replay: Replay | null; index: number }) {
  const d = useMemo(() => derive(replay?.steps ?? [], index), [replay, index])
  const done = d.finished
  return (
    <div className="min-w-0 space-y-3">
      <Card className="gap-2 py-4">
        <CardHeader className="px-4">
          <div className="flex items-center gap-2">
            <ModeDot mode={mode} />
            <CardTitle className="text-base">{mode}</CardTitle>
            <span className="truncate text-xs text-muted-foreground">{MODE_SHORT[mode]}</span>
          </div>
        </CardHeader>
        <CardContent className="space-y-3 px-2 sm:px-4">
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-lg border px-2 py-1.5">
              <div className="text-[11px] text-muted-foreground">retries</div>
              <motion.div key={d.failedChecks} initial={{ scale: 1.3 }} animate={{ scale: 1 }} className="text-2xl font-semibold tabular">
                {d.failedChecks}
              </motion.div>
            </div>
            <div className="rounded-lg border px-2 py-1.5">
              <div className="text-[11px] text-muted-foreground">lessons</div>
              <div className="text-sm tabular">
                <span className="text-[var(--status-good-text)]">{d.retrieved.length}✓</span> <span className="text-[var(--status-critical)]">{d.blocked.length}⊘</span>
              </div>
            </div>
            <div className="rounded-lg border px-2 py-1.5">
              <div className="text-[11px] text-muted-foreground">result</div>
              {done ? (
                d.passed ? (
                  <span className="inline-flex items-center gap-1 text-sm font-semibold text-[var(--status-good-text)]">
                    <CheckCircle2 className="size-4" aria-hidden />
                    PASS
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-sm font-semibold text-[var(--status-critical)]">
                    <XCircle className="size-4" aria-hidden />
                    FAIL
                  </span>
                )
              ) : (
                <span className="text-sm text-muted-foreground">…</span>
              )}
            </div>
          </div>
          <AgentGraph mode={mode} active={d.active} previous={d.previous} visited={d.visited} verdict={d.verdict} memoryActive={d.memoryActive} compact className="h-[240px] sm:h-[280px]" />
          <VerdictBanner d={d} result={replay?.result} />
          {done && replay?.result && (
            <p className="text-xs text-muted-foreground">
              {fmtK(replay.result.tokens)} tokens · {replay.result.llm_calls} LLM calls · {replay.result.tool_calls} tool calls
            </p>
          )}
        </CardContent>
      </Card>
      <LessonsPanel d={d} mode={mode} />
      <FixesPanel d={d} finalDiff={replay?.result.final_diff} />
    </div>
  )
}

export default function Compare() {
  const [params, setParams] = useSearchParams()
  const taskId = params.get('task') ?? 't24'
  const a = params.get('a') ?? 'full'
  const b = params.get('b') ?? 'full_noctx'
  const seed = Number(params.get('seed') ?? 0)
  const sync = (params.get('sync') ?? 'check') as 'step' | 'check'
  const set = (o: Record<string, string | number>) => {
    const p = new URLSearchParams(params)
    for (const [k, v] of Object.entries(o)) p.set(k, String(v))
    setParams(p, { replace: true })
  }
  const tasks = useApi<{ tasks: Task[] }>('/tasks')
  const modes = useApi<{ modes: ModeInfo[] }>('/modes')
  const ra = useApi<Replay>(`/replay/${a}/${seed}/${taskId}`)
  const rb = useApi<Replay>(`/replay/${b}/${seed}/${taskId}`)
  const [ia, ib] = useMemo(() => align(ra.data?.steps ?? [], rb.data?.steps ?? [], sync), [ra.data, rb.data, sync])
  const player = usePlayer(ia.length, { speed: 3 })
  useEffect(() => {
    player.reset()
    if (ra.data && rb.data) player.setPlaying(true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ra.data, rb.data, sync])

  const modeList = modes.data?.modes.map((m) => m.mode) ?? []
  const seeds = modes.data?.modes.find((m) => m.mode === a)?.seeds ?? [0]
  const task = tasks.data?.tasks.find((t) => t.id === taskId)
  const i = player.index
  const pos = (arr: number[]) => (i < 0 ? -1 : arr[Math.min(i, arr.length - 1)] ?? -1)

  return (
    <div>
      <PageHeader title="Compare" description="The same task and seed replayed side by side for two modes, on one clock." />
      <Card className="mb-4 gap-3 py-4">
        <CardContent className="flex flex-wrap items-end gap-3 px-4">
          <Field label="Task" className="w-full sm:w-64">
            <Picker
              value={taskId}
              onChange={(t) => set({ task: t })}
              ariaLabel="Task"
              options={(tasks.data?.tasks ?? []).map((t) => ({ value: t.id, label: `${t.id} · ${SPLIT_INFO[t.split]?.label} · ${t.title.replace(/\s*\(.*\)$/, '')}` }))}
            />
          </Field>
          <Field label="Mode A" className="w-44">
            <ModePicker value={a} onChange={(m) => set({ a: m })} modes={modeList} ariaLabel="Mode A" />
          </Field>
          <Button variant="ghost" size="icon" onClick={() => set({ a: b, b: a })} aria-label="Swap modes" className="mb-0.5">
            <ArrowLeftRight />
          </Button>
          <Field label="Mode B" className="w-44">
            <ModePicker value={b} onChange={(m) => set({ b: m })} modes={modeList} ariaLabel="Mode B" />
          </Field>
          <Field label="Seed" className="w-28">
            <Picker value={seed} onChange={(s) => set({ seed: s })} options={seeds.map((s) => ({ value: s, label: `seed ${s}` }))} ariaLabel="Seed" />
          </Field>
          <Field label="Sync">
            <Segmented value={sync} onChange={(v) => set({ sync: v })} ariaLabel="Sync" options={[{ value: 'check', label: 'by check' }, { value: 'step', label: 'by step' }]} />
          </Field>
        </CardContent>
      </Card>
      {task && (
        <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
          <code className="font-semibold">{task.id}</code>
          <span>{task.title}</span>
          <Badge variant="secondary">{SPLIT_INFO[task.split]?.label}</Badge>
          <Badge variant="outline">{FAMILY_LABEL[task.family] ?? task.family}</Badge>
        </div>
      )}
      <div className={cn('sticky top-[88px] z-10 mb-4 rounded-xl border bg-background/90 px-3 py-2 backdrop-blur md:top-2')}>
        <ReplayControls player={player} total={ia.length} />
      </div>
      {ra.error || rb.error ? (
        <ErrorNote error={(ra.error || rb.error)!} />
      ) : !ra.data || !rb.data ? (
        <Loading label="Loading both replays…" />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Side mode={a} replay={ra.data} index={pos(ia)} />
          <Side mode={b} replay={rb.data} index={pos(ib)} />
        </div>
      )}
    </div>
  )
}
