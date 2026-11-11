import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Fingerprint,
  GitCompare,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
  XCircle,
} from 'lucide-react'
import { useEffect, useRef } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Slider } from '@/components/ui/slider'
import { DiffView } from '@/components/DiffView'
import { LessonCard } from '@/components/LessonCard'
import type { Change, RunResult, Step } from '@/lib/api'
import type { Derived } from '@/lib/derive'
import { NODE_DOCS } from '@/lib/graph'
import { FAMILY_LABEL, fmt, fmtK } from '@/lib/modes'
import { cn } from '@/lib/utils'
import type { usePlayer } from '@/hooks/usePlayer'

const show = (v: unknown) => (typeof v === 'boolean' ? (v ? 'true' : 'false') : String(v))

function Panel({ title, icon: Icon, children, className, right }: { title: string; icon: typeof Brain; children: React.ReactNode; className?: string; right?: React.ReactNode }) {
  return (
    <Card className={cn('gap-3 py-4', className)}>
      <CardHeader className="px-4">
        <CardTitle className="flex items-center gap-2 text-sm">
          <Icon className="size-4 text-muted-foreground" aria-hidden />
          {title}
          <span className="ml-auto">{right}</span>
        </CardTitle>
      </CardHeader>
      <CardContent className="px-4">{children}</CardContent>
    </Card>
  )
}

export function ChangeList({ changes }: { changes: Change[] }) {
  if (!changes.length) return null
  return (
    <ul className="mt-2 space-y-1 text-xs">
      {changes.map((c, i) => (
        <li key={i} className="flex flex-wrap items-center gap-1.5">
          <code className="text-muted-foreground">{c.lesson}</code>
          <Badge
            variant="outline"
            className={cn(
              c.outcome === 'helped' && 'border-[var(--status-good)] text-[var(--status-good-text)]',
              c.outcome === 'harmed' && 'border-[var(--status-critical)] text-[var(--status-critical)]',
            )}
          >
            {c.outcome}
          </Badge>
          <span className="text-muted-foreground">{c.why}</span>
          {c.before != null && c.after != null && c.before !== c.after && (
            <span className="tabular">
              {fmt(c.before)} → {fmt(c.after)}
            </span>
          )}
          {c.retired && <Badge variant="destructive">retired</Badge>}
        </li>
      ))}
    </ul>
  )
}

export function ErrorPanel({ d }: { d: Derived }) {
  return (
    <Panel title="Error & failure signature" icon={Fingerprint} right={d.failedChecks ? <Badge variant="outline" className="tabular">check #{d.failedChecks}</Badge> : null}>
      {d.error ? (
        <div className="space-y-2">
          <pre className="whitespace-pre-wrap break-words rounded-md bg-muted/60 px-2.5 py-2 font-mono text-xs">{d.error}</pre>
          {d.signature && (
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
              <dt className="text-muted-foreground">type</dt>
              <dd className="font-mono">{d.signature.error_type}</dd>
              <dt className="text-muted-foreground">pattern</dt>
              <dd className="font-mono">{d.signature.pattern}</dd>
              {d.signature.subject && (
                <>
                  <dt className="text-muted-foreground">subject</dt>
                  <dd className="font-mono">{d.signature.subject}</dd>
                </>
              )}
              {Object.entries(d.signature.context ?? {}).map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="text-muted-foreground">{k}</dt>
                  <dd className="font-mono">{show(v)}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">{d.passed ? 'No failure left.' : 'Waiting for the first check…'}</p>
      )}
    </Panel>
  )
}

export function LessonsPanel({ d, mode }: { d: Derived; mode: string }) {
  const none = !d.retrieved.length && !d.blocked.length
  return (
    <Panel
      title="Lessons"
      icon={AlertTriangle}
      right={
        <span className="flex gap-1">
          <Badge variant="outline" className="border-[var(--status-good)] tabular text-[var(--status-good-text)]">{d.retrieved.length} retrieved</Badge>
          <Badge variant="outline" className="border-[var(--status-critical)] tabular text-[var(--status-critical)]">{d.blocked.length} blocked</Badge>
        </span>
      }
    >
      {none ? (
        <p className="text-sm text-muted-foreground">
          {['none', 'reflexion', 'diag_only'].includes(mode) ? 'This mode keeps no cross-task memory.' : 'No matching lessons in memory for this failure.'}
        </p>
      ) : (
        <div className="space-y-2">
          <AnimatePresence initial={false}>
            {d.retrieved.map((l) => (
              <LessonCard key={`r-${l.id}`} lesson={l} variant="retrieved" />
            ))}
            {d.blocked.map((l) => (
              <LessonCard key={`b-${l.id}`} lesson={l} variant="blocked" />
            ))}
          </AnimatePresence>
        </div>
      )}
      {d.diagnosis && (
        <div className="mt-3 rounded-md border bg-muted/30 px-3 py-2">
          <div className="flex items-center gap-1.5 text-xs font-medium">
            <Brain className="size-3.5" aria-hidden /> Diagnosis
            {d.diagnosis.category && <Badge variant="secondary">{FAMILY_LABEL[d.diagnosis.category] ?? d.diagnosis.category}</Badge>}
          </div>
          <p className="mt-1 text-xs leading-snug">{d.diagnosis.text}</p>
        </div>
      )}
    </Panel>
  )
}

export function FixesPanel({ d, finalDiff }: { d: Derived; finalDiff?: string | null }) {
  return (
    <Panel title="Fix attempts" icon={GitCompare} right={<Badge variant="outline" className="tabular">{d.attempts.length} checked</Badge>}>
      {!d.attempts.length ? (
        <p className="text-sm text-muted-foreground">No fix attempt checked yet.</p>
      ) : (
        <div className="space-y-3">
          {d.attempts.map((a) => (
            <motion.div key={a.attempt} initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              <div className="mb-1 flex items-center gap-2 text-xs">
                <span className="font-medium">Attempt {a.attempt}</span>
                {a.verdict === 'pass' ? (
                  <span className="flex items-center gap-1 text-[var(--status-good-text)]">
                    <CheckCircle2 className="size-3.5" aria-hidden /> check passed
                  </span>
                ) : (
                  <span className="flex min-w-0 items-center gap-1 text-[var(--status-critical)]">
                    <XCircle className="size-3.5 shrink-0" aria-hidden /> <span className="truncate">still failing: {a.failure}</span>
                  </span>
                )}
              </div>
              <DiffView diff={a.diff} empty="This attempt changed no repo files." />
              <ChangeList changes={a.changes} />
            </motion.div>
          ))}
          {d.finished && finalDiff != null && d.attempts.length > 1 && (
            <details className="text-xs">
              <summary className="cursor-pointer text-muted-foreground">Net change of the whole task</summary>
              <DiffView diff={finalDiff} className="mt-2" />
            </details>
          )}
        </div>
      )}
    </Panel>
  )
}

export function VerdictBanner({ d, result }: { d: Derived; result?: RunResult | null }) {
  return (
    <AnimatePresence>
      {d.finished && (
        <motion.div
          initial={{ opacity: 0, scale: 0.97 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0 }}
          className={cn(
            'flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl border-2 px-4 py-3',
            d.passed ? 'border-[var(--status-good)]' : 'border-[var(--status-critical)]',
          )}
        >
          <span className={cn('flex items-center gap-2 text-lg font-semibold', d.passed ? 'text-[var(--status-good-text)]' : 'text-[var(--status-critical)]')}>
            {d.passed ? <CheckCircle2 className="size-5" aria-hidden /> : <XCircle className="size-5" aria-hidden />}
            {d.passed ? 'PASS' : 'FAIL'}
          </span>
          <span className="text-sm text-muted-foreground">
            {d.failedChecks} failed check{d.failedChecks === 1 ? '' : 's'}
            {result?.tokens != null && ` · ${fmtK(result.tokens)} tokens`}
            {result?.llm_calls != null && ` · ${result.llm_calls} LLM calls`}
            {result?.seconds != null && ` · ${result.seconds}s`}
          </span>
          {!!d.stored.length && <Badge variant="secondary">stored lesson {d.stored.join(', ')}</Badge>}
          {result?.modified_demo && <Badge variant="outline">modified demo</Badge>}
          {d.learnChanges.length > 0 && <ChangeList changes={d.learnChanges} />}
        </motion.div>
      )}
    </AnimatePresence>
  )
}

const KIND_LABEL: Record<string, string> = {
  fail: 'check failed',
  pass: 'check passed',
  memory: 'memory',
  probe: 'probe',
  diagnosis: 'diagnosis',
  call: 'tool call',
  exec: 'executed',
  skip: 'skipped',
  stored: 'lesson stored',
  end: 'end',
  reflect: 'reflection',
  note: 'note',
}

export function StepTimeline({ steps, index, onSeek, className }: { steps: Step[]; index: number; onSeek: (i: number) => void; className?: string }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    ref.current?.querySelector(`[data-i="${index}"]`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [index])
  // tools steps duplicate the act call: show them merged
  const rows = steps.filter((s) => s.node !== 'tools')
  return (
    <div ref={ref} className={cn('max-h-[320px] space-y-0.5 overflow-y-auto pr-1', className)}>
      {rows.map((s) => {
        const past = s.i <= index
        const cur = s.i === index || (steps[index]?.node === 'tools' && s.i === index - 1)
        return (
          <button
            key={s.i}
            data-i={s.i}
            onClick={() => onSeek(s.i)}
            className={cn(
              'flex w-full items-start gap-2 rounded-md px-2 py-1 text-left text-xs transition-colors hover:bg-accent',
              !past && 'opacity-40',
              cur && 'bg-accent',
            )}
          >
            <span
              className={cn(
                'mt-1 size-2 shrink-0 rounded-full',
                s.kind === 'fail' ? 'bg-[var(--status-critical)]' : s.kind === 'pass' ? 'bg-[var(--status-good)]' : 'bg-muted-foreground/50',
              )}
              aria-hidden
            />
            <span className="w-16 shrink-0 font-medium">{NODE_DOCS[s.node].title}</span>
            <span className="w-20 shrink-0 text-muted-foreground">{KIND_LABEL[s.kind] ?? s.kind}</span>
            <span className="min-w-0 flex-1 truncate font-mono text-[11px]" title={s.text}>
              {s.text}
            </span>
          </button>
        )
      })}
    </div>
  )
}

export function ReplayControls({ player, total, className }: { player: ReturnType<typeof usePlayer>; total: number; className?: string }) {
  return (
    <div className={cn('flex flex-wrap items-center gap-2', className)}>
      <Button size="icon" variant="outline" onClick={player.reset} aria-label="Restart">
        <RotateCcw />
      </Button>
      <Button size="icon" variant="outline" onClick={player.stepBack} aria-label="Previous step">
        <ChevronLeft />
      </Button>
      <Button size="icon" onClick={player.toggle} aria-label={player.playing ? 'Pause' : 'Play'}>
        {player.playing ? <Pause /> : <Play />}
      </Button>
      <Button size="icon" variant="outline" onClick={player.stepForward} aria-label="Next step">
        <ChevronRight />
      </Button>
      <Button size="icon" variant="outline" onClick={player.end} aria-label="Jump to end">
        <SkipForward />
      </Button>
      <span className="tabular text-xs text-muted-foreground">
        step {Math.max(0, player.index + 1)} / {total}
      </span>
      <div className="ml-auto flex min-w-[180px] items-center gap-2">
        <span className="text-xs text-muted-foreground">speed</span>
        <Slider min={0.5} max={12} step={0.5} value={[player.speed]} onValueChange={(v) => player.setSpeed(v[0])} className="w-28" aria-label="Replay speed" />
        <span className="w-14 tabular text-xs">{player.speed} st/s</span>
      </div>
    </div>
  )
}
