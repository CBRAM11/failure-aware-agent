// Typed client for the FastAPI backend (ui/backend/app.py). All reads go to results/<run>.
import { useEffect, useState } from 'react'

export type Split = 'train' | 'near' | 'trap' | 'far'
export type NodeId = 'verify' | 'diagnose' | 'act' | 'tools' | 'reflect' | 'learn' | 'memory'

export interface Task {
  id: string
  title: string
  family: string
  split: Split | 'custom'
  repo: string
  demo_cmd: string
  expected_output?: string[]
  /** Only on tasks built in the UI (benchmark/custom): never part of the evaluation. */
  custom?: {
    package: string
    failure_label: string
    plain: string
    reference_fix: Record<string, string>
    broken_output: string
    files: string[]
    seconds: number
    created: string
  }
}

export interface CI {
  mean: number | null
  lo: number | null
  hi: number | null
  n?: number
}

export interface Conflict {
  fact: string
  lesson: unknown
  task: unknown
  /** For subject_is_local: the local file or folder that hides the package. */
  local?: { kind: 'file' | 'folder'; path: string } | null
}

export interface StoryPart {
  task: string
  title: string
  family: string
  order: number
  retries: number
  split: string
  diagnosis?: string
  conflicts?: Conflict[]
  subject?: string
}

export interface Story {
  mode: string
  seed: number
  lesson: string
  lesson_fix: string
  learn: StoryPart
  reuse: StoryPart
  trap: StoryPart
}

export interface Lesson {
  id: string
  kind?: string
  missing?: boolean
  source_task?: string
  source_title?: string
  family?: string
  error_type?: string
  pattern?: string
  subject?: string
  context?: Record<string, unknown>
  category?: string
  root_cause?: string
  fix?: string
  applies_when?: string
  not_when?: string
  text?: string
  confidence?: number
  confidence_then?: number | null
  uses?: number
  helped?: number
  harmed?: number
  retired?: boolean
  conflicts?: Conflict[]
  history?: HistoryPoint[]
}

export interface HistoryPoint {
  order: number
  task: string
  confidence: number
  event: 'created' | 'helped' | 'harmed' | 'neutral'
  why: string
  retired: boolean
  task_failed: boolean
}

export interface Signature {
  error_type: string
  pattern: string
  subject: string
  message: string
  context: Record<string, unknown>
  key: string
}

export interface Change {
  lesson: string
  outcome: 'helped' | 'harmed' | 'neutral'
  why: string
  attempt: number | null
  task_failed: boolean
  before: number | null
  after: number | null
  retired: boolean
}

export interface Step {
  i: number
  node: NodeId
  kind: string
  text: string
  attempt: number
  retries: number
  signature?: Signature
  check?: number
  retrieved?: Lesson[]
  blocked?: Lesson[]
  category?: string
  lesson?: string
  fix_attempt?: number
  diff?: string
  changes?: Change[]
}

export interface RunResult {
  success: boolean | null
  status?: string
  retries: number
  tool_calls?: number
  llm_calls?: number
  tokens?: number
  tokens_in?: number
  tokens_out?: number
  seconds?: number
  diagnoses?: string[]
  diagnosis_correct?: boolean | null
  retrieved?: string[]
  blocked?: string[]
  stored?: string[]
  modified_demo?: boolean
  code_fix?: boolean
  final_diff?: string
  order?: number
  memory_size?: number
  llm?: string
}

export interface Replay {
  task: Task
  mode: string
  seed: number
  steps: Step[]
  result: RunResult
  signature: Signature | null
}

export interface ModeInfo {
  mode: string
  info: string
  seeds: number[]
  n: number
}

export interface Overview {
  run: string
  n_results: number
  n_crashed: number
  n_tasks: number
  n_modes: number
  modes: { mode: string; info: string; seeds: number[]; success: CI | null; retries: CI | null; tokens: CI | null; usd_total: number | null }[]
  findings: string[]
  total_tokens: number
  total_usd: number
  paired_full: Record<string, { mode: string; success: CI; retries: CI }>
  has_summary: boolean
}

export interface Stats {
  modes: string[]
  ref: string
  outcomes: { mode: string; split: Split | 'ALL'; n: number; success: CI; retries: CI; tokens: number }[]
  traps: { mode: string; n: number; wrong_applied: number; blocked: number; right_reused: number; success: number }[]
  paired: { mode: string; success: CI; retries: CI }[]
  first_seen: { mode: string; group: 'first' | 'seen_before'; n: number; success: CI; retries: CI }[]
  cost: { mode: string; n: number; tokens: CI; tokens_in: number; tokens_out: number; llm_calls: number; seconds: number; usd_per_task: number; usd_total: number }[]
  curve: { mode: string; order: number; cumulative: number; at: number }[]
  prices: { in: number; out: number }
}

export interface BlockEvent {
  task: string
  task_title: string
  task_family: string
  split: Split
  order: number
  lesson: string
  lesson_family: string
  lesson_fix: string
  source_task: string
  conflicts: Conflict[]
  success: boolean
}

export interface MemoryView {
  mode: string
  seed: number
  order: string[]
  lessons: Lesson[]
  blocking: BlockEvent[]
  families: string[]
  retire_below: number
  initial_confidence: number
}

export async function get<T>(path: string): Promise<T> {
  const r = await fetch(`/api${path}`)
  if (!r.ok) {
    let detail = r.statusText
    try {
      detail = (await r.json()).detail ?? detail
    } catch {
      /* not JSON */
    }
    throw new Error(`${r.status}: ${detail}`)
  }
  return r.json() as Promise<T>
}

export async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`/api${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) {
    let detail = r.statusText
    try {
      detail = (await r.json()).detail ?? detail
    } catch {
      /* not JSON */
    }
    throw new Error(detail)
  }
  return r.json() as Promise<T>
}

const cache = new Map<string, unknown>()

/** Fetch `path` (cached per session); null path = don't fetch. */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(path && cache.has(path) ? (cache.get(path) as T) : null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState<boolean>(!!path && !cache.has(path))
  useEffect(() => {
    if (!path) {
      setData(null)
      return
    }
    if (cache.has(path)) {
      setData(cache.get(path) as T)
      setLoading(false)
      setError(null)
      return
    }
    let alive = true
    setLoading(true)
    setError(null)
    get<T>(path)
      .then((d) => {
        cache.set(path, d)
        if (alive) setData(d)
      })
      .catch((e: Error) => alive && setError(e.message))
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [path])
  return { data, error, loading }
}
