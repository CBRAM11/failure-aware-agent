import { useCallback, useEffect, useRef, useState } from 'react'
import { get, post, type NodeId, type RunResult, type Signature, type Step } from '@/lib/api'

export interface LiveOptions {
  task: string
  mode: string
  provider: string
  memory: string | null
}

interface JobInfo {
  id: string
  task: string
  mode: string
  provider: string
  done: boolean
}

/** Start / attach to a live run and follow its Server-Sent Events stream. */
export function useLive() {
  const [steps, setSteps] = useState<Step[]>([])
  const [node, setNode] = useState<NodeId | null>(null)
  const [status, setStatus] = useState<string | null>(null)
  const [llm, setLlm] = useState<string | null>(null)
  const [tokens, setTokens] = useState(0)
  const [result, setResult] = useState<(RunResult & { signature?: Signature | null }) | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [running, setRunning] = useState(false)
  const [job, setJob] = useState<JobInfo | null>(null)
  const [busy, setBusy] = useState<JobInfo | null>(null)
  const es = useRef<EventSource | null>(null)

  const close = () => {
    es.current?.close()
    es.current = null
  }
  useEffect(() => {
    get<{ busy: JobInfo | null }>('/live')
      .then((r) => setBusy(r.busy))
      .catch(() => {})
    return close
  }, [])

  const follow = useCallback((j: JobInfo) => {
    close()
    setJob(j)
    setSteps([])
    setNode(null)
    setResult(null)
    setError(null)
    setTokens(0)
    setRunning(true)
    const src = new EventSource(`/api/live/${j.id}/stream`)
    es.current = src
    src.onmessage = (ev) => {
      const m = JSON.parse(ev.data)
      if (m.type === 'step') setSteps((s) => [...s, m.step as Step])
      else if (m.type === 'node') {
        setNode(m.node)
        setTokens(m.tokens ?? 0)
      } else if (m.type === 'status') setStatus(m.text)
      else if (m.type === 'start') {
        setLlm(m.llm)
        setStatus(`running with ${m.llm} · ${m.lessons_in_memory} lesson(s) in memory`)
      } else if (m.type === 'result') setResult({ ...m.result, signature: m.signature })
      else if (m.type === 'error') setError(m.error)
      else if (m.type === 'done') {
        setRunning(false)
        setNode(null)
        setBusy(null)
        close()
      }
    }
    src.onerror = () => {
      // The stream ends with a 'done' message; an error before that means the backend went away.
      if (es.current) {
        setError((e) => e ?? 'connection to the backend lost')
        setRunning(false)
        close()
      }
    }
  }, [])

  const start = useCallback(
    async (o: LiveOptions) => {
      setError(null)
      try {
        const j = await post<JobInfo>('/live', o)
        follow(j)
      } catch (e) {
        setError((e as Error).message)
        const r = await get<{ busy: JobInfo | null }>('/live').catch(() => ({ busy: null }))
        setBusy(r.busy)
      }
    },
    [follow],
  )

  const stop = useCallback(async () => {
    if (job) await post(`/live/${job.id}/stop`, {}).catch(() => {})
  }, [job])

  return { steps, node, status, llm, tokens, result, error, running, job, busy, start, stop, attach: follow }
}
