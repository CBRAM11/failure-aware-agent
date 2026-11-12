import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Fingerprint,
  GitCompare,
  ListOrdered,
  MessageSquareText,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
  XCircle,
} from 'lucide-react'
import { useEffect, useRef } from 'react'
import { Takeaway, Term } from '@/components/help'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Slider } from '@/components/ui/slider'
import { DiffView } from '@/components/DiffView'
import { LessonCard } from '@/components/LessonCard'
import type { Change, RunResult, Step } from '@/lib/api'
import { blockReason, caption, clip, plainError } from '@/lib/captions'
import type { Derived } from '@/lib/derive'
import { NODE_DOCS, NO_MEMORY_MODES } from '@/lib/graph'
import { FAMILY_LABEL, fmt, fmtK } from '@/lib/modes'
import { cn } from '@/lib/utils'
import type { usePlayer } from '@/hooks/usePlayer'

const show = (v: unknown) => (typeof v === 'boolean' ? (v ? 'yes' : 'no') : String(v))
const FACT_LABEL: Record<string, string> = {
  subject_is_local: 'is a local file/folder in the repo',
  subject_is_installable: 'is an installable package',
  example_file_exists: 'an example file exists',
}

function Panel({
  title,
  icon: Icon,
  children,
  className,
  right,
  takeaway,
}: {
  title: React.ReactNode
  icon: typeof Brain
  children: React.ReactNode
  className?: string
  right?: React.ReactNode
  takeaway?: React.ReactNode
}) {
  return (
    <Card className={cn('gap-3 py-4', className)}>
      <CardHeader className="px-4">
        <CardTitle className="flex flex-wrap items-center gap-2 text-sm">
          <Icon className="size-4 text-muted-foreground" aria-hidden />
          {title}
          <span className="ml-auto">{right}</span>
        </CardTitle>
        {takeaway && <Takeaway className="mt-1.5">{takeaway}</Takeaway>}
      </CardHeader>
      <CardContent className="px-4">{children}</CardContent>
    </Card>
  )
}

const OUTCOME_TEXT: Record<string, string> = { helped: 'helped', harmed: 'made it worse', neutral: 'no effect' }

export function ChangeList({ changes }: { changes: Change[] }) {
  if (!changes.length) return null
  return (
    <ul className="mt-2 space-y-1 text-xs">
      {changes.map((c, i) => (
        <li key={i} className="flex flex-wrap items-center gap-1.5">
          <span className="text-muted-foreground">
            lesson <code>{c.lesson}</code>
          </span>
          <Badge
            variant="outline"
            className={cn(
              c.outcome === 'helped' && 'border-[var(--status-good)] text-[var(--status-good-text)]',
              c.outcome === 'harmed' && 'border-[var(--status-critical)] text-[var(--status-critical)]',
            )}
          >
            {OUTCOME_TEXT[c.outcome] ?? c.outcome}
          </Badge>
          <span className="text-muted-foreground">{c.why}</span>
          {c.before != null && c.after != null && c.before !== c.after && (
            <span className="tabular">
              <Term k="confidence">trust</Term> {fmt(c.before)} → {fmt(c.after)}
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
    <Panel
      title="What went wrong"
      icon={Fingerprint}
      takeaway={d.error ? `The demo failed because ${plainError(d.error, d.signature)}.` : null}
      right={d.failedChecks ? <Badge variant="outline" className="tabular">check #{d.failedChecks}</Badge> : null}
    >
      {d.error ? (
        <div className="space-y-2">
          <pre className="whitespace-pre-wrap break-words rounded-md bg-muted/60 px-2.5 py-2 font-mono text-xs">{d.error}</pre>
          {d.signature && (
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
              <dt className="text-muted-foreground">
                <Term k="signature">error type</Term>
              </dt>
              <dd className="font-mono">
                {d.signature.error_type}: {d.signature.pattern}
              </dd>
              {d.signature.subject && (
                <>
                  <dt className="text-muted-foreground">about</dt>
                  <dd className="font-mono">{d.signature.subject}</dd>
                </>
              )}
              {Object.entries(d.signature.context ?? {}).map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="text-muted-foreground" title={k}>
                    {d.signature?.subject ? `‘${d.signature.subject}’ ` : ''}
                    {FACT_LABEL[k] ?? k}?
                  </dt>
                  <dd className="font-mono" title={`${k} = ${String(v)}`}>
                    {show(v)} <span className="text-muted-foreground">({k})</span>
                  </dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">{d.passed ? 'Nothing is failing any more.' : 'Waiting for the first check…'}</p>
      )}
    </Panel>
  )
}

export function LessonsPanel({ d, mode }: { d: Derived; mode: string }) {
  const none = !d.retrieved.length && !d.blocked.length
  const subject = d.signature?.subject
  const takeaway = NO_MEMORY_MODES.has(mode)
    ? 'This version keeps no lessons between tasks, so it starts from zero every time.'
    : !d.current
      ? null
      : none
        ? 'No saved lesson matches this type of error yet.'
        : d.blocked.length
          ? `${d.blocked.length} past lesson${d.blocked.length > 1 ? 's were' : ' was'} blocked because ${blockReason(d.blocked[0], subject)}${d.retrieved.length ? `; ${d.retrieved.length} fitting lesson${d.retrieved.length > 1 ? 's were' : ' was'} reused` : ''}.`
          : `${d.retrieved.length} past lesson${d.retrieved.length > 1 ? 's match' : ' matches'} this error type and ${d.retrieved.length > 1 ? 'are' : 'is'} reused.`
  return (
    <Panel
      title={<Term k="lesson">Lessons from earlier tasks</Term>}
      icon={AlertTriangle}
      takeaway={takeaway}
      right={
        <span className="flex gap-1">
          <Badge variant="outline" className="border-[var(--status-good)] tabular text-[var(--status-good-text)]">{d.retrieved.length} reused</Badge>
          <Badge variant="outline" className="border-[var(--status-critical)] tabular text-[var(--status-critical)]">{d.blocked.length} blocked</Badge>
        </span>
      }
    >
      {none ? (
        <p className="text-sm text-muted-foreground">{NO_MEMORY_MODES.has(mode) ? 'No memory in this version.' : 'Nothing found in memory for this error.'}</p>
      ) : (
        <div className="space-y-2">
          <AnimatePresence initial={false}>
            {d.retrieved.map((l) => (
              <LessonCard key={`r-${l.id}`} lesson={l} variant="retrieved" />
            ))}
            {d.blocked.map((l) => (
              <LessonCard key={`b-${l.id}`} lesson={l} variant="blocked" subject={subject} />
            ))}
          </AnimatePresence>
        </div>
      )}
      {d.diagnosis && (
        <div className="mt-3 rounded-md border bg-muted/30 px-3 py-2">
          <div className="flex items-center gap-1.5 text-xs font-medium">
            <Brain className="size-3.5" aria-hidden /> <Term k="diagnosis">Diagnosis</Term>
            {d.diagnosis.category && <Badge variant="secondary">{FAMILY_LABEL[d.diagnosis.category] ?? d.diagnosis.category}</Badge>}
          </div>
          <p className="mt-1 text-xs leading-snug">{clip(d.diagnosis.text, 400)}</p>
        </div>
      )}
    </Panel>
  )
}

export function FixesPanel({ d, finalDiff }: { d: Derived; finalDiff?: string | null }) {
  const last = d.attempts[d.attempts.length - 1]
  const takeaway = !d.attempts.length
    ? null
    : `${d.attempts.length} fix${d.attempts.length > 1 ? 'es' : ''} checked so far; the last one ${last?.verdict === 'pass' ? 'worked' : 'still failed'}.`
  return (
    <Panel title="Fixes tried" icon={GitCompare} takeaway={takeaway} right={<Badge variant="outline" className="tabular">{d.attempts.length} checked</Badge>}>
      {!d.attempts.length ? (
        <p className="text-sm text-muted-foreground">No fix checked yet.</p>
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
              <DiffView diff={a.diff} empty="This attempt changed no files in the project." />
              <ChangeList changes={a.changes} />
            </motion.div>
          ))}
          {d.finished && finalDiff != null && d.attempts.length > 1 && (
            <details className="text-xs">
              <summary className="cursor-pointer text-muted-foreground">Everything the agent changed in this task</summary>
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
          <span className="text-sm">{d.passed ? 'Fixed: the demo prints the expected results.' : 'Not fixed: the agent ran out of attempts.'}</span>
          <span className="text-sm text-muted-foreground">
            {d.failedChecks} <Term k="retries">failed check{d.failedChecks === 1 ? '' : 's'}</Term>
            {result?.tokens != null && <> · {fmtK(result.tokens)} <Term k="tokens">tokens</Term></>}
            {result?.llm_calls != null && ` · ${result.llm_calls} AI calls`}
            {result?.seconds != null && ` · ${result.seconds}s`}
          </span>
          {!!d.stored.length && <Badge variant="secondary">lesson saved: {d.stored.join(', ')}</Badge>}
          {result?.modified_demo && <Badge variant="outline">edited the demo file</Badge>}
          {d.learnChanges.length > 0 && <ChangeList changes={d.learnChanges} />}
        </motion.div>
      )}
    </AnimatePresence>
  )
}

/** The plain-English sentence for the current step (big in presentation mode). */
export function StepCaption({ d, big, className }: { d: Derived; big?: boolean; className?: string }) {
  const text = caption(d.current, { subject: d.signature?.subject })
  const tone = d.current?.kind === 'fail' ? 'critical' : d.current?.kind === 'pass' ? 'good' : d.current?.kind === 'memory' && d.blocked.length ? 'critical' : null
  return (
    <div
      className={cn(
        'flex items-start gap-2 rounded-xl border bg-muted/40 px-3 py-2',
        big && 'px-4 py-3',
        tone === 'critical' && 'border-[var(--status-critical)]',
        tone === 'good' && 'border-[var(--status-good)]',
        className,
      )}
      aria-live="polite"
      data-caption
    >
      <MessageSquareText className={cn('mt-0.5 shrink-0 text-muted-foreground', big ? 'size-5' : 'size-4')} aria-hidden />
      <AnimatePresence mode="wait">
        <motion.p
          key={text}
          initial={{ opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.15 }}
          className={cn('min-w-0 break-words leading-snug', big ? 'text-lg font-medium' : 'text-sm')}
        >
          {text}
        </motion.p>
      </AnimatePresence>
    </div>
  )
}

export function StepTimeline({ steps, index, onSeek, className, subject }: { steps: Step[]; index: number; onSeek: (i: number) => void; className?: string; subject?: string | null }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    // Scroll only this list (scrollIntoView would also scroll the page and drag everything with it).
    const box = ref.current
    const row = box?.querySelector<HTMLElement>(`[data-i="${index}"]`)
    if (!box || !row) return
    const top = row.offsetTop // the box is `relative`, so this is relative to the box
    if (top < box.scrollTop || top + row.offsetHeight > box.scrollTop + box.clientHeight) {
      box.scrollTo({ top: top - box.clientHeight / 2, behavior: 'smooth' })
    }
  }, [index])
  // tools steps duplicate the act call: show them merged
  const rows = steps.filter((s) => s.node !== 'tools')
  return (
    <div ref={ref} className={cn('relative max-h-[320px] space-y-0.5 overflow-y-auto pr-1', className)}>
      {rows.map((s) => {
        const past = s.i <= index
        const cur = s.i === index || (steps[index]?.node === 'tools' && s.i === index - 1)
        return (
          <button
            key={s.i}
            data-i={s.i}
            onClick={() => onSeek(s.i)}
            title={s.text}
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
            <span className="w-20 shrink-0 font-medium">{NODE_DOCS[s.node].title}</span>
            <span className="min-w-0 flex-1 break-words leading-snug">{caption(s, { subject })}</span>
          </button>
        )
      })}
    </div>
  )
}

export function StepsPanel({ steps, index, onSeek, d }: { steps: Step[]; index: number; onSeek: (i: number) => void; d: Derived }) {
  const shown = steps.filter((s) => s.node !== 'tools')
  const actions = shown.filter((s) => s.kind === 'call').length
  const checks = shown.filter((s) => s.kind === 'fail' || s.kind === 'pass').length
  return (
    <Panel
      title="Every step"
      icon={ListOrdered}
      takeaway={steps.length ? `${shown.length} steps in total: ${checks} check${checks === 1 ? '' : 's'} and ${actions} action${actions === 1 ? '' : 's'} by the agent. Click one to jump there.` : null}
    >
      {steps.length ? <StepTimeline steps={steps} index={index} onSeek={onSeek} subject={d.signature?.subject} className="-mx-2" /> : <p className="text-sm text-muted-foreground">No steps yet.</p>}
    </Panel>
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
        <span className="w-20 tabular text-xs">{player.speed} steps/s</span>
      </div>
    </div>
  )
}
