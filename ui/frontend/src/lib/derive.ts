import type { Change, Lesson, NodeId, Signature, Step } from './api'

export interface Attempt {
  attempt: number
  diff: string
  changes: Change[]
  verdict: 'pass' | 'fail' | null
  failure?: string
}

export interface Derived {
  active: NodeId | null
  previous: NodeId | null // node the run came from into `active` (its edge is highlighted)
  visited: Partial<Record<NodeId, number>> // times each node was entered
  verdict: 'pass' | 'fail' | null
  memoryActive: boolean
  error: string | null
  signature: Signature | null
  retrieved: Lesson[]
  blocked: Lesson[]
  diagnosis: { category?: string; text: string } | null
  attempts: Attempt[]
  failedChecks: number
  passed: boolean
  finished: boolean
  stored: string[]
  learnChanges: Change[]
  current: Step | null
}

/** State of a run after steps[0..index] (index -1 = nothing yet). */
export function derive(steps: Step[], index: number): Derived {
  const seen = steps.slice(0, index + 1)
  const d: Derived = {
    active: null,
    previous: null,
    visited: {},
    verdict: null,
    memoryActive: false,
    error: null,
    signature: null,
    retrieved: [],
    blocked: [],
    diagnosis: null,
    attempts: [],
    failedChecks: 0,
    passed: false,
    finished: false,
    stored: [],
    learnChanges: [],
    current: seen[seen.length - 1] ?? null,
  }
  let last: NodeId | null = null
  for (const s of seen) {
    if (s.node !== last) {
      d.visited[s.node] = (d.visited[s.node] ?? 0) + 1
      d.previous = last
      last = s.node
    }
    if (s.node === 'verify') {
      if (s.fix_attempt) {
        d.attempts = d.attempts.filter((a) => a.attempt !== s.fix_attempt)
        d.attempts.push({
          attempt: s.fix_attempt,
          diff: s.diff ?? '',
          changes: s.changes ?? [],
          verdict: s.kind === 'pass' ? 'pass' : 'fail',
          failure: s.kind === 'fail' ? s.text : undefined,
        })
      }
      if (s.kind === 'fail') {
        d.failedChecks = s.check ?? d.failedChecks + 1
        d.error = s.text
        d.signature = s.signature ?? d.signature
        d.verdict = 'fail'
      } else {
        d.passed = true
        d.verdict = 'pass'
      }
    }
    if (s.kind === 'memory') {
      d.retrieved = s.retrieved ?? []
      d.blocked = s.blocked ?? []
    }
    if (s.kind === 'diagnosis') d.diagnosis = { category: s.category, text: s.text }
    if (s.node === 'learn') {
      d.finished = true
      if (s.lesson) d.stored.push(s.lesson)
      if (s.changes?.length) d.learnChanges = s.changes
    }
  }
  d.active = last
  const cur = d.current
  d.memoryActive =
    !!cur && ((cur.kind === 'memory' && (cur.retrieved?.length ?? 0) + (cur.blocked?.length ?? 0) > 0) || cur.kind === 'stored')
  return d
}
