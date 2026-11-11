import { motion } from 'framer-motion'
import { Ban, CheckCircle2, ShieldAlert } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import type { Lesson } from '@/lib/api'
import { FAMILY_LABEL, fmt } from '@/lib/modes'
import { cn } from '@/lib/utils'

const show = (v: unknown) => (typeof v === 'boolean' ? (v ? 'true' : 'false') : String(v))

export function ConfidenceBar({ value, retireBelow = 0.3 }: { value?: number | null; retireBelow?: number }) {
  const v = value ?? 0
  return (
    <div className="relative h-1.5 w-full rounded-full bg-muted" role="img" aria-label={`confidence ${fmt(value)}`}>
      <div className="absolute inset-y-0 left-0 rounded-full bg-[var(--series-1)]" style={{ width: `${Math.min(100, v * 100)}%` }} />
      <div className="absolute inset-y-[-2px] w-px bg-[var(--status-critical)]" style={{ left: `${retireBelow * 100}%` }} title="retire threshold" />
    </div>
  )
}

/** A lesson as the agent saw it: retrieved (green, used as a fix) or blocked (red, with the fact that differed). */
export function LessonCard({ lesson, variant, compact }: { lesson: Lesson; variant: 'retrieved' | 'blocked' | 'neutral'; compact?: boolean }) {
  if (lesson.missing) {
    return <div className="rounded-lg border px-3 py-2 text-xs text-muted-foreground">lesson {lesson.id} (not in the saved memory)</div>
  }
  const conf = lesson.confidence_then ?? lesson.confidence
  const Icon = variant === 'blocked' ? Ban : variant === 'retrieved' ? CheckCircle2 : ShieldAlert
  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      className={cn(
        'rounded-lg border-l-4 border bg-card px-3 py-2.5 text-sm',
        variant === 'retrieved' && 'border-l-[var(--status-good)]',
        variant === 'blocked' && 'border-l-[var(--status-critical)]',
        lesson.retired && 'opacity-60',
      )}
    >
      <div className="flex flex-wrap items-center gap-1.5">
        <Icon
          className={cn(
            'size-4',
            variant === 'retrieved' && 'text-[var(--status-good-text)]',
            variant === 'blocked' && 'text-[var(--status-critical)]',
          )}
          aria-hidden
        />
        <span className="text-xs font-medium">
          {variant === 'retrieved' ? 'Retrieved' : variant === 'blocked' ? 'Blocked' : 'Lesson'}
        </span>
        <code className="text-xs text-muted-foreground">{lesson.id}</code>
        {lesson.family && <Badge variant="secondary">{FAMILY_LABEL[lesson.family] ?? lesson.family}</Badge>}
        {lesson.source_task && <span className="text-xs text-muted-foreground">from {lesson.source_task}</span>}
        {lesson.retired && <Badge variant="outline">retired</Badge>}
        <span className="ml-auto text-xs tabular text-muted-foreground">conf {fmt(conf)}</span>
      </div>
      {lesson.error_type && (
        <p className="mt-1.5 font-mono text-[11px] text-muted-foreground">
          {lesson.error_type}: {lesson.pattern}
          {lesson.subject ? ` · '${lesson.subject}'` : ''}
        </p>
      )}
      <p className={cn('mt-1.5 leading-snug', compact && 'line-clamp-3')}>{lesson.fix || lesson.text}</p>
      {!compact && lesson.not_when && (
        <p className="mt-1 text-xs text-muted-foreground">
          <span className="font-medium">NOT when:</span> {lesson.not_when}
        </p>
      )}
      {variant === 'blocked' && !!lesson.conflicts?.length && (
        <div className="mt-2 space-y-1 rounded-md bg-[color-mix(in_oklab,var(--status-critical)_10%,transparent)] px-2 py-1.5 text-xs">
          {lesson.conflicts.map((c) => (
            <div key={c.fact} className="flex flex-wrap items-center gap-x-1.5">
              <span className="font-medium">context differs:</span>
              <code>{c.fact}</code>
              <span>lesson {show(c.lesson)}</span>
              <span aria-hidden>≠</span>
              <span className="font-semibold">this repo {show(c.task)}</span>
            </div>
          ))}
        </div>
      )}
      {!compact && <ConfidenceBar value={conf} />}
    </motion.div>
  )
}
