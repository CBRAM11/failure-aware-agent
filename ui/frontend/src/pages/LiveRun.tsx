import { AlertTriangle, ListTree, Loader2, Radio, Square, Zap } from 'lucide-react'
import { useEffect, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AgentGraph } from '@/components/AgentGraph'
import { Field, ModePicker, Picker, Segmented } from '@/components/Field'
import { ErrorNote, Loading, PageHeader } from '@/components/Layout'
import { ErrorPanel, FixesPanel, LessonsPanel, ReplayControls, StepTimeline, VerdictBanner } from '@/components/RunPanels'
import { TaskPicker } from '@/components/TaskPicker'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useLive } from '@/hooks/useLive'
import { usePlayer } from '@/hooks/usePlayer'
import { useApi, type ModeInfo, type Replay, type RunResult, type Task } from '@/lib/api'
import { derive } from '@/lib/derive'
import { NO_MEMORY_MODES } from '@/lib/graph'
import { FAMILY_LABEL, MODE_SHORT, SPLIT_INFO, fmtK } from '@/lib/modes'

export default function LiveRun() {
  const [params, setParams] = useSearchParams()
  const taskId = params.get('task') ?? 't24'
  const mode = params.get('mode') ?? 'full'
  const seed = Number(params.get('seed') ?? 0)
  const source = (params.get('source') ?? 'replay') as 'replay' | 'live'
  const provider = params.get('provider') ?? 'groq'
  const memory = params.get('memory') ?? 'recorded'
  const set = (k: string, v: string | number) => {
    const p = new URLSearchParams(params)
    p.set(k, String(v))
    setParams(p, { replace: true })
  }

  const tasks = useApi<{ tasks: Task[] }>('/tasks')
  const modes = useApi<{ modes: ModeInfo[] }>('/modes')
  const rows = useApi<{ rows: (RunResult & { task: string })[] }>(`/results/${mode}/${seed}`)
  const replay = useApi<Replay>(source === 'replay' ? `/replay/${mode}/${seed}/${taskId}` : null)
  const live = useLive()

  const steps = source === 'replay' ? (replay.data?.steps ?? []) : live.steps
  const player = usePlayer(steps.length, { speed: 3 })
  useEffect(() => {
    player.reset()
    if (source === 'replay' && replay.data) player.setPlaying(true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [replay.data, source])

  const index = source === 'replay' ? player.index : steps.length - 1
  const derived = useMemo(() => derive(steps, index), [steps, index])
  // Live: the node currently running comes from the stream (it may not have logged a step yet).
  const d =
    source === 'live' && live.running && live.node && live.node !== derived.active
      ? { ...derived, previous: derived.active, active: live.node }
      : derived

  const task = tasks.data?.tasks.find((t) => t.id === taskId)
  const outcome = useMemo(
    () => Object.fromEntries((rows.data?.rows ?? []).map((r) => [r.task, { success: r.success, retries: r.retries }])),
    [rows.data],
  )
  const modeList = modes.data?.modes.map((m) => m.mode) ?? [mode]
  const seeds = modes.data?.modes.find((m) => m.mode === mode)?.seeds ?? [0]
  const allModes = ['full', 'diag_only', 'full_noctx', 'full_nolifecycle', 'full_nosig', 'success_only', 'freetext', 'reflexion', 'none']
  const result = source === 'replay' ? replay.data?.result : live.result

  const startLive = () =>
    live.start({
      task: taskId,
      mode,
      provider,
      memory: memory === 'recorded' && !NO_MEMORY_MODES.has(mode) && modeList.includes(mode) ? `main/${mode}/${seed}` : null,
    })

  return (
    <div>
      <PageHeader
        title="Live Run"
        description="Pick a task and a mode. Replay steps through a recorded run from results/main; Live runs the real agent on the task right now and streams every graph node."
      />
      <div className="grid gap-4 lg:grid-cols-[360px_minmax(0,1fr)]">
        {/* ---------------------------------------------------------------- controls */}
        <div className="space-y-4">
          <Card className="gap-3 py-4">
            <CardContent className="space-y-3 px-4">
              <Segmented
                value={source}
                onChange={(v) => set('source', v)}
                ariaLabel="Source"
                options={[
                  { value: 'replay', label: <span className="flex items-center gap-1.5"><ListTree className="size-3.5" />Replay</span> },
                  { value: 'live', label: <span className="flex items-center gap-1.5"><Radio className="size-3.5" />Live</span> },
                ]}
              />
              <div className="grid grid-cols-2 gap-2">
                <Field label="Mode">
                  <ModePicker value={mode} onChange={(m) => set('mode', m)} modes={source === 'live' ? allModes : modeList} />
                </Field>
                <Field label={source === 'live' ? 'Memory from seed' : 'Seed'}>
                  <Picker value={seed} onChange={(s) => set('seed', s)} options={seeds.map((s) => ({ value: s, label: `seed ${s}` }))} ariaLabel="Seed" />
                </Field>
              </div>
              <p className="text-xs text-muted-foreground">{MODE_SHORT[mode]}</p>
              {source === 'live' && (
                <div className="space-y-3 border-t pt-3">
                  <div className="grid grid-cols-2 gap-2">
                    <Field label="LLM">
                      <Picker
                        value={provider}
                        onChange={(p) => set('provider', p)}
                        ariaLabel="LLM provider"
                        options={[
                          { value: 'groq', label: 'Groq' },
                          { value: 'gemini', label: 'Gemini' },
                          { value: 'scripted', label: 'Scripted (offline)' },
                        ]}
                      />
                    </Field>
                    <Field label="Start memory">
                      <Picker
                        value={memory}
                        onChange={(m) => set('memory', m)}
                        ariaLabel="Start memory"
                        options={[
                          { value: 'recorded', label: 'Recorded (copy)' },
                          { value: 'empty', label: 'Empty' },
                        ]}
                      />
                    </Field>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {memory === 'recorded' && !NO_MEMORY_MODES.has(mode)
                      ? `Starts from a copy of the final memory of ${mode} seed ${seed}; results/ is never written.`
                      : 'Starts with empty memory.'}{' '}
                    {provider !== 'scripted' && 'Uses API tokens (about 15–40K per task).'}
                  </p>
                  {live.running ? (
                    <Button variant="destructive" className="w-full" onClick={live.stop}>
                      <Square /> Stop
                    </Button>
                  ) : (
                    <Button className="w-full" onClick={startLive}>
                      <Zap /> Run {taskId} live
                    </Button>
                  )}
                  {live.busy && !live.running && (
                    <Button variant="outline" className="w-full" onClick={() => live.attach(live.busy!)}>
                      Attach to running {live.busy.task} ({live.busy.mode})
                    </Button>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
          <Card className="gap-3 py-4">
            <CardHeader className="px-4">
              <CardTitle className="text-sm">Task</CardTitle>
            </CardHeader>
            <CardContent className="max-h-[560px] overflow-y-auto px-4">
              {tasks.data ? (
                <TaskPicker tasks={tasks.data.tasks} value={taskId} onChange={(t) => set('task', t)} outcome={source === 'replay' ? outcome : undefined} />
              ) : (
                <Loading />
              )}
            </CardContent>
          </Card>
        </div>

        {/* -------------------------------------------------------------------- stage */}
        <div className="min-w-0 space-y-4">
          <Card className="gap-3 py-4">
            <CardHeader className="px-4">
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="text-base">
                  <code>{taskId}</code> {task?.title}
                </CardTitle>
                {task && <Badge variant="secondary">{SPLIT_INFO[task.split]?.label}</Badge>}
                {task && <Badge variant="outline">{FAMILY_LABEL[task.family] ?? task.family}</Badge>}
                <span className="ml-auto flex items-center gap-3 text-xs text-muted-foreground">
                  <span className="tabular">
                    retries <span className="text-base font-semibold text-foreground">{d.failedChecks}</span>
                  </span>
                  {source === 'live' && <span className="tabular">{fmtK(live.tokens)} tokens</span>}
                </span>
              </div>
              {task && (
                <p className="text-xs text-muted-foreground">
                  <code>{task.demo_cmd}</code> must print DEMO OK and {task.expected_output?.map((e) => `"${e}"`).join(', ')}
                </p>
              )}
            </CardHeader>
            <CardContent className="space-y-3 px-2 sm:px-4">
              <AgentGraph mode={mode} active={d.active} previous={d.previous} visited={d.visited} verdict={d.verdict} memoryActive={d.memoryActive} className="h-[300px] sm:h-[380px]" />
              {source === 'replay' ? (
                replay.error ? (
                  <ErrorNote error={replay.error} />
                ) : (
                  <ReplayControls player={player} total={steps.length} />
                )
              ) : (
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  {live.running && <Loader2 className="size-4 animate-spin" aria-hidden />}
                  <span className="text-muted-foreground">{live.status ?? 'Not started. Choose a task, mode and LLM, then press Run.'}</span>
                  {live.error && (
                    <span className="flex items-center gap-1 text-[var(--status-critical)]">
                      <AlertTriangle className="size-4" aria-hidden /> {live.error}
                    </span>
                  )}
                </div>
              )}
              <VerdictBanner d={d} result={result} />
            </CardContent>
          </Card>
          {source === 'replay' && replay.loading && <Loading label="Loading replay…" />}
          <div className="grid gap-4 xl:grid-cols-2">
            <ErrorPanel d={d} />
            <LessonsPanel d={d} mode={mode} />
            <FixesPanel d={d} finalDiff={result?.final_diff} />
            <Card className="gap-3 py-4">
              <CardHeader className="px-4">
                <CardTitle className="text-sm">Steps</CardTitle>
              </CardHeader>
              <CardContent className="px-2">
                {steps.length ? (
                  <StepTimeline steps={steps} index={index} onSeek={(i) => (source === 'replay' ? (player.setPlaying(false), player.setIndex(i)) : undefined)} />
                ) : (
                  <p className="px-2 text-sm text-muted-foreground">No steps yet.</p>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </div>
  )
}
