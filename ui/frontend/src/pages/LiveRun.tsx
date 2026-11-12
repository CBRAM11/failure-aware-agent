import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, BookOpen, ChevronLeft, ChevronRight, FlaskConical, ListTree, Loader2, Play, Radio, Square, X, Zap } from 'lucide-react'
import { useEffect, useMemo, useRef } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AgentGraph } from '@/components/AgentGraph'
import { CustomTaskPanel, useCustomTasks } from '@/components/CustomTaskPanel'
import { Field, ModePicker, Picker, Segmented } from '@/components/Field'
import { ModeName, Takeaway, Term } from '@/components/help'
import { ErrorNote, Loading, PageHeader, PresentToggle } from '@/components/Layout'
import { ErrorPanel, FixesPanel, LessonsPanel, ReplayControls, StepCaption, StepsPanel, VerdictBanner } from '@/components/RunPanels'
import { TaskPicker } from '@/components/TaskPicker'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useLive } from '@/hooks/useLive'
import { usePlayer } from '@/hooks/usePlayer'
import { useApi, type ModeInfo, type Replay, type RunResult, type Story, type Task } from '@/lib/api'
import { blockReason, clip } from '@/lib/captions'
import { derive } from '@/lib/derive'
import { NO_MEMORY_MODES } from '@/lib/graph'
import { FAMILY_LABEL, SPLIT_INFO, fmtK, runLabel } from '@/lib/modes'
import { usePresent } from '@/lib/present'
import { cn } from '@/lib/utils'

// The guided story is chosen from the recorded data by the backend (/api/story, see ui/backend/data.py story()):
// part 1 is a task that is the FIRST of its failure type in that run and whose first diagnosis was right; part 2 a
// later task of the same type that reuses the lesson; part 3 a trap task in the same run that blocks that lesson.
function storyParts(st: Story) {
  const fam = (f: string) => (FAMILY_LABEL[f] ?? f).toLowerCase()
  const why = st.trap.conflicts?.length ? blockReason({ id: st.lesson, conflicts: st.trap.conflicts }, st.trap.subject) : 'this project is different'
  const tries = (n: number) => (n === 0 ? 'on the first check' : `after ${n} failed check${n === 1 ? '' : 's'}`)
  return [
    {
      task: st.learn.task,
      title: 'Learning a lesson',
      text: `${st.learn.task} is the first “${fam(st.learn.family)}” task in this run, so memory has nothing to offer yet. The agent diagnoses the cause correctly, fixes it ${tries(st.learn.retries)}, and saves lesson ${st.lesson}: “${clip(st.lesson_fix, 120)}”`,
    },
    {
      task: st.reuse.task,
      title: 'Reusing it on a new project',
      text: `Later in the same run, ${st.reuse.task} breaks the same way with a different package. The agent finds lesson ${st.lesson} in memory, reuses it, and the project works ${tries(st.reuse.retries)}.`,
    },
    {
      task: st.trap.task,
      title: 'Refusing it when it does not fit',
      text: `${st.trap.task} is a trap: its error looks like a “${fam(st.learn.family)}” error, but ${why}. The safety check blocks lesson ${st.lesson}, and the agent fixes the real cause ${tries(st.trap.retries)}.`,
    },
  ]
}

export default function LiveRun() {
  const [params, setParams] = useSearchParams()
  const { present } = usePresent()
  const storyStep = Number(params.get('story') ?? 0) // 1..3 while the guided story runs
  const storyData = useApi<Story>(storyStep ? '/story' : null)
  const STORY = useMemo(() => (storyData.data ? storyParts(storyData.data) : []), [storyData.data])
  const STORY_SEED = storyData.data?.seed ?? 0
  const story = storyStep >= 1 && storyStep <= STORY.length ? STORY[storyStep - 1] : null
  const waitingStory = storyStep > 0 && !storyData.data && !storyData.error
  const taskId = story ? story.task : (params.get('task') ?? 't24')
  const mode = story ? (storyData.data?.mode ?? 'full') : (params.get('mode') ?? 'full')
  const seed = story ? STORY_SEED : Number(params.get('seed') ?? 0)
  const isCustom = /^c\d+$/.test(taskId)
  const source = (isCustom ? 'live' : story ? 'replay' : (params.get('source') ?? 'replay')) as 'replay' | 'live'
  const provider = params.get('provider') ?? 'groq'
  const memory = params.get('memory') ?? 'recorded'
  const set = (o: Record<string, string | number | null>) => {
    const p = new URLSearchParams(params)
    for (const [k, v] of Object.entries(o)) {
      if (v == null) p.delete(k)
      else p.set(k, String(v))
    }
    setParams(p, { replace: true })
  }

  const tasks = useApi<{ tasks: Task[] }>('/tasks')
  const custom = useCustomTasks()
  const modes = useApi<{ modes: ModeInfo[] }>('/modes')
  const rows = useApi<{ rows: (RunResult & { task: string })[] }>(`/results/${mode}/${seed}`)
  const replay = useApi<Replay>(source === 'replay' && !waitingStory ? `/replay/${mode}/${seed}/${taskId}` : null)
  const live = useLive()

  const steps = source === 'replay' ? (replay.data?.steps ?? []) : live.steps
  const calm = present || !!story
  const player = usePlayer(steps.length, { speed: calm ? 1.5 : 3 })
  useEffect(() => {
    player.reset()
    player.setSpeed(calm ? 1.5 : 3)
    if (source === 'replay' && replay.data) player.setPlaying(true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [replay.data, source])

  const index = source === 'replay' ? player.index : steps.length - 1
  const derived = useMemo(() => derive(steps, index), [steps, index])
  // Live: the node currently running comes from the stream (it may not have logged a step yet).
  const d =
    source === 'live' && live.running && !!live.job && live.node && live.node !== derived.active
      ? { ...derived, previous: derived.active, active: live.node }
      : derived

  // Guided story: when a replay finishes, move on to the next part after a short pause.
  const advance = useRef<number | null>(null)
  useEffect(() => {
    if (advance.current) window.clearTimeout(advance.current)
    if (story && derived.finished && player.index === steps.length - 1 && storyStep < STORY.length && !player.playing) {
      advance.current = window.setTimeout(() => set({ story: storyStep + 1 }), 3500)
    }
    return () => {
      if (advance.current) window.clearTimeout(advance.current)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [story, derived.finished, player.index, player.playing, steps.length, storyStep])

  const allTasks = useMemo(() => [...custom.tasks, ...(tasks.data?.tasks ?? [])], [custom.tasks, tasks.data])
  const task = allTasks.find((t) => t.id === taskId)
  const outcome = useMemo(
    () => Object.fromEntries((rows.data?.rows ?? []).map((r) => [r.task, { success: r.success, retries: r.retries }])),
    [rows.data],
  )
  const modeList = modes.data?.modes.map((m) => m.mode) ?? [mode]
  const seeds = modes.data?.modes.find((m) => m.mode === mode)?.seeds ?? [0]
  const allModes = ['full', 'diag_only', 'full_noctx', 'full_nolifecycle', 'full_nosig', 'success_only', 'freetext', 'reflexion', 'none']
  const result = source === 'replay' ? replay.data?.result : live.result
  // "Stop" only while a run this page started (or attached to) is actually going.
  const isRunning = source === 'live' && live.running && !!live.job && !live.result && !live.error

  const startLive = () =>
    live.start({
      task: taskId,
      mode,
      provider,
      memory: memory === 'recorded' && !NO_MEMORY_MODES.has(mode) && modeList.includes(mode) ? `main/${mode}/${seed}` : null,
    })

  const stageTakeaway = !d.current
    ? source === 'live'
      ? 'Press “Run live” to start the agent on this task.'
      : 'The highlighted box is the step the agent is doing now.'
    : d.finished
      ? d.passed
        ? `Fixed after ${d.failedChecks} failed check${d.failedChecks === 1 ? '' : 's'}.`
        : `Not fixed: the agent gave up after ${d.failedChecks} failed checks.`
      : 'The highlighted box is the step the agent is doing now; the sentence below says what is happening.'

  return (
    <div>
      {!present && (
        <PageHeader
          title="Live Run"
          description={
            <>
              Pick a task and a version of the agent. <Term k="replay">Replay</Term> plays back what it did in the experiment; <Term k="live">Live</Term> runs the real agent now.
            </>
          }
          help={[
            'The diagram shows the agent’s steps; the glowing box is the step it is doing right now, and the sentence under the diagram says what is happening in plain words.',
            'Below it: the error, the lessons from earlier tasks (green = reused, red = blocked because this project is different), each fix attempt, and every step.',
            'On the left you pick the task and the version. “Guided story” plays three short replays that show the main idea.',
            'You can also build a brand-new broken project and run the agent on it live (it is not counted in the results).',
          ]}
        >
          {!story && (
            <Button onClick={() => set({ story: 1 })}>
              <BookOpen /> Guided story
            </Button>
          )}
          <PresentToggle />
        </PageHeader>
      )}

      <AnimatePresence>
        {storyStep > 0 && storyData.error && <ErrorNote error={`guided story: ${storyData.error}`} />}
        {story && (
          <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
            <Card className="mb-4 gap-2 border-[var(--node-glow)] py-4">
              <CardContent className="flex flex-wrap items-start gap-3 px-4">
                <div className="flex gap-1.5 pt-1" aria-hidden>
                  {STORY.map((_, k) => (
                    <span key={k} className={cn('h-1.5 w-8 rounded-full', k < storyStep ? 'bg-[var(--node-glow)]' : 'bg-muted')} />
                  ))}
                </div>
                <div className="min-w-0 flex-1 basis-80">
                  <div className="text-xs text-muted-foreground">
                    Guided story · part {storyStep} of {STORY.length} · our agent, {runLabel(STORY_SEED)} · task {story.task} (chosen automatically from the recorded runs)
                  </div>
                  <div className={cn('font-semibold', present ? 'text-2xl' : 'text-lg')}>{story.title}</div>
                  <p className={cn('mt-1 break-words leading-snug', present ? 'text-base' : 'text-sm')}>{story.text}</p>
                </div>
                <div className="flex gap-1.5">
                  <Button variant="outline" size="sm" disabled={storyStep <= 1} onClick={() => set({ story: storyStep - 1 })}>
                    <ChevronLeft /> Back
                  </Button>
                  {storyStep < STORY.length ? (
                    <Button size="sm" onClick={() => set({ story: storyStep + 1 })}>
                      Next <ChevronRight />
                    </Button>
                  ) : (
                    <Button size="sm" variant="secondary" onClick={() => set({ story: 1 })}>
                      <Play /> Again
                    </Button>
                  )}
                  <Button variant="ghost" size="sm" onClick={() => set({ story: null, task: taskId, mode, seed })} aria-label="Leave the guided story">
                    <X /> Leave
                  </Button>
                </div>
              </CardContent>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>

      <div className={cn('grid gap-4', !present && 'lg:grid-cols-[360px_minmax(0,1fr)]')}>
        {/* ---------------------------------------------------------------- controls */}
        {!present && (
          <div className="space-y-4">
            <Card className="gap-3 py-4">
              <CardContent className="space-y-3 px-4">
                <Segmented
                  value={source}
                  onChange={(v) => set({ source: v, story: null })}
                  ariaLabel="Source"
                  options={[
                    { value: 'replay', label: <span className="flex items-center gap-1.5"><ListTree className="size-3.5" />Replay</span> },
                    { value: 'live', label: <span className="flex items-center gap-1.5"><Radio className="size-3.5" />Live</span> },
                  ]}
                />
                <div className="grid grid-cols-[minmax(0,1fr)_110px] gap-2">
                  <Field label={<Term k="mode">Version</Term>}>
                    <ModePicker value={mode} onChange={(m) => set({ mode: m, story: null, task: taskId })} modes={source === 'live' ? allModes : modeList} />
                  </Field>
                  <Field label={<Term k="seed">{source === 'live' ? 'Memory of run' : 'Run'}</Term>}>
                    <Picker value={seed} onChange={(s) => set({ seed: s, story: null, task: taskId })} options={seeds.map((s) => ({ value: s, label: runLabel(s) }))} ariaLabel="Run" />
                  </Field>
                </div>
                <ModeName mode={mode} className="text-xs" />
                {source === 'live' && (
                  <div className="space-y-3 border-t pt-3">
                    <div className="grid grid-cols-2 gap-2">
                      <Field label={<Term k="llm">AI model</Term>}>
                        <Picker
                          value={provider}
                          onChange={(p) => set({ provider: p })}
                          ariaLabel="AI model"
                          options={[
                            { value: 'groq', label: 'Real AI (Groq, gpt-oss-120b)' },
                            { value: 'gemini', label: 'Real AI (Gemini)' },
                            { value: 'scripted', label: 'Practice mode (fake AI, no cost)' },
                          ]}
                        />
                      </Field>
                      <Field label={<Term k="memory">Start memory</Term>}>
                        <Picker
                          value={memory}
                          onChange={(m) => set({ memory: m })}
                          ariaLabel="Start memory"
                          options={[
                            { value: 'recorded', label: 'Lessons from the run' },
                            { value: 'empty', label: 'Empty' },
                          ]}
                        />
                      </Field>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {memory === 'recorded' && !NO_MEMORY_MODES.has(mode)
                        ? `Starts with a copy of the lessons this version had at the end of ${runLabel(seed)}; the saved results are never changed.`
                        : 'Starts with no lessons.'}{' '}
                      {provider !== 'scripted' && 'Uses the real AI service (about 15–40K tokens per task, a fraction of a cent).'}
                    </p>
                    {provider === 'scripted' && (
                      <p className="flex items-start gap-2 rounded-md border border-[var(--status-warning)] bg-[color-mix(in_oklab,var(--status-warning)_12%,transparent)] px-2.5 py-2 text-xs" role="note" data-practice-note>
                        <FlaskConical className="mt-0.5 size-3.5 shrink-0" aria-hidden />
                        <span>
                          <span className="font-semibold">Practice mode:</span> a rule-based fake AI follows fixed rules instead of thinking. It is free and works offline, but
                          its runs are <span className="font-semibold">not real results</span>.
                        </span>
                      </p>
                    )}
                    {isRunning ? (
                      <Button variant="destructive" className="w-full" onClick={live.stop}>
                        <Square /> Stop
                      </Button>
                    ) : (
                      <Button className="w-full" onClick={startLive}>
                        <Zap /> Run live
                      </Button>
                    )}
                    {live.busy && !isRunning && (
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
                <CardTitle className="text-sm">
                  <Term k="task">Task</Term>
                </CardTitle>
                <Takeaway className="mt-1">Each card is one broken project. The dot shows whether this version fixed it in the chosen run.</Takeaway>
              </CardHeader>
              <CardContent className="max-h-[560px] overflow-y-auto px-4">
                {tasks.data ? (
                  <TaskPicker
                    tasks={allTasks}
                    value={taskId}
                    onChange={(t) => set({ task: t, story: null, ...(/^c\d+$/.test(t) ? { source: 'live' } : {}) })}
                    outcome={source === 'replay' ? outcome : undefined}
                  />
                ) : (
                  <Loading />
                )}
              </CardContent>
            </Card>
            <CustomTaskPanel
              selected={isCustom ? task : null}
              onBuilt={(t) => {
                custom.reload()
                set({ task: t.id, source: 'live', story: null })
              }}
            />
          </div>
        )}

        {/* -------------------------------------------------------------------- stage */}
        <div className="min-w-0 space-y-4">
          <Card className="gap-3 py-4">
            <CardHeader className="px-4">
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className={present ? 'text-xl' : 'text-base'}>
                  <code>{taskId}</code> {task?.title}
                </CardTitle>
                {task && <Badge variant={task.split === 'custom' ? 'outline' : 'secondary'}>{SPLIT_INFO[task.split]?.label}</Badge>}
                {task && <Badge variant="outline">{FAMILY_LABEL[task.family] ?? task.family}</Badge>}
                {isCustom && <Badge variant="outline" className="border-dashed">new task · not part of the evaluation</Badge>}
                <span className="ml-auto flex items-center gap-3 text-xs text-muted-foreground">
                  {present && <ModeName mode={mode} short />}
                  <span className="tabular">
                    <Term k="retries">failed checks</Term> <span className="text-base font-semibold text-foreground">{d.failedChecks}</span>
                  </span>
                  {source === 'live' && <span className="tabular">{fmtK(live.tokens)} tokens</span>}
                </span>
              </div>
              <Takeaway className="mt-1">{stageTakeaway}</Takeaway>
              {task && (
                <p className="text-xs text-muted-foreground">
                  Goal: <code>{task.demo_cmd}</code> must print “DEMO OK” and {task.expected_output?.map((e) => `“${e}”`).join(', ')}
                </p>
              )}
            </CardHeader>
            <CardContent className="space-y-3 px-2 sm:px-4">
              <AgentGraph
                mode={mode}
                active={d.active}
                previous={d.previous}
                visited={d.visited}
                verdict={d.verdict}
                memoryActive={d.memoryActive}
                hideReflect={mode !== 'reflexion'}
                className={present ? 'h-[420px]' : 'h-[300px] sm:h-[380px]'}
              />
              <StepCaption d={d} big={present || !!story} />
              {source === 'replay' ? (
                replay.error ? (
                  <ErrorNote error={replay.error} />
                ) : (
                  <ReplayControls player={player} total={steps.length} />
                )
              ) : (
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  {isRunning && <Loader2 className="size-4 animate-spin" aria-hidden />}
                  <span className="text-muted-foreground">{live.status ?? 'Not started. Choose a task, version and AI model, then press Run.'}</span>
                  {live.error && (
                    <span className="flex items-center gap-1 text-[var(--status-critical)]">
                      <AlertTriangle className="size-4" aria-hidden /> {live.error}
                    </span>
                  )}
                  {present && !isRunning && (
                    <Button size="sm" onClick={startLive}>
                      <Zap /> Run live
                    </Button>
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
            <StepsPanel steps={steps} index={index} d={d} onSeek={(i) => (source === 'replay' ? (player.setPlaying(false), player.setIndex(i)) : undefined)} />
          </div>
        </div>
      </div>
    </div>
  )
}
