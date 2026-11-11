import { FlaskConical, Hammer, Loader2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Field, Picker } from '@/components/Field'
import { Takeaway, Term } from '@/components/help'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { get, post, type Task } from '@/lib/api'

interface Options {
  failures: { id: string; label: string; plain: string; packages: { dist: string; module: string; version: string }[] }[]
}

/** The list of tasks built in the UI (benchmark/custom), reloadable after a build. */
export function useCustomTasks() {
  const [tasks, setTasks] = useState<Task[]>([])
  const reload = () =>
    get<{ tasks: Task[] }>('/custom')
      .then((r) => setTasks(r.tasks))
      .catch(() => setTasks([]))
  useEffect(() => {
    reload()
  }, [])
  return { tasks, reload }
}

/**
 * "Build a new broken repo": pick a failure type and a package from the fake package universe; the backend
 * writes the repo, checks it really fails, applies a reference fix to get the expected output, and saves it
 * under benchmark/custom/. These tasks are never part of the evaluation.
 */
export function CustomTaskPanel({ onBuilt, selected }: { onBuilt: (t: Task) => void; selected?: Task | null }) {
  const [opts, setOpts] = useState<Options | null>(null)
  const [failure, setFailure] = useState('api_removed')
  const [pkg, setPkg] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    get<Options>('/custom/options')
      .then(setOpts)
      .catch((e: Error) => setError(e.message))
  }, [])
  const f = opts?.failures.find((x) => x.id === failure)
  // The package must fit the failure type: fall back to its first package (derived, no effect needed).
  const pkgOk = f?.packages.some((p) => p.dist === pkg) ? pkg : (f?.packages[0]?.dist ?? '')

  const build = async () => {
    setBusy(true)
    setError(null)
    try {
      onBuilt(await post<Task>('/custom', { failure, package: pkgOk }))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const c = selected?.custom
  return (
    <Card className="gap-3 border-dashed py-4">
      <CardHeader className="px-4">
        <CardTitle className="flex flex-wrap items-center gap-2 text-sm">
          <FlaskConical className="size-4 text-muted-foreground" aria-hidden /> Build a new broken repo
          <Badge variant="outline" className="ml-auto">
            not part of the evaluation
          </Badge>
        </CardTitle>
        <Takeaway className="mt-1.5">Make up a fresh broken project and watch the agent try to fix it live.</Takeaway>
        <CardDescription className="mt-1">
          Pick what is broken and which (fake) package it uses. The new repo is checked to really fail, a reference fix gives its expected output, and it is saved under
          benchmark/custom/. <Term k="custom">New tasks</Term> are never counted in the results.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 px-4">
        {opts ? (
          <>
            <Field label={<Term k="family">What is broken</Term>}>
              <Picker value={failure} onChange={setFailure} ariaLabel="Failure type" options={opts.failures.map((x) => ({ value: x.id, label: x.label }))} />
            </Field>
            {f && <p className="text-xs text-muted-foreground">{f.plain}</p>}
            <Field label="Package">
              <Picker
                value={pkgOk}
                onChange={setPkg}
                ariaLabel="Package"
                options={(f?.packages ?? []).map((p) => ({ value: p.dist, label: p.module === p.dist ? p.dist : `${p.dist} (import ${p.module})` }))}
              />
            </Field>
            <Button className="w-full" variant="secondary" onClick={build} disabled={busy || !pkgOk}>
              {busy ? <Loader2 className="animate-spin" /> : <Hammer />}
              {busy ? 'Building and checking (about 20 s)…' : 'Build the broken repo'}
            </Button>
          </>
        ) : (
          !error && <p className="text-sm text-muted-foreground">Loading the package universe…</p>
        )}
        {error && <p className="whitespace-pre-wrap rounded-md border border-[var(--status-critical)] px-2 py-1.5 text-xs">{error}</p>}
        {c && selected && (
          <div className="space-y-2 rounded-lg border bg-muted/30 p-3 text-xs">
            <div className="flex flex-wrap items-center gap-1.5">
              <code className="font-semibold">{selected.id}</code>
              <span>{selected.title}</span>
            </div>
            <div>
              <span className="text-muted-foreground">Files: </span>
              {c.files.join(', ')}
            </div>
            <div>
              <span className="text-muted-foreground">Fails now with: </span>
              <code className="break-words">{c.broken_output.trim().split('\n').slice(-1)[0]}</code>
            </div>
            <div>
              <span className="text-muted-foreground">Reference fix: </span>
              {Object.entries(c.reference_fix).map(([k, v]) => (
                <span key={k} className="mr-2">
                  <code>{k}</code> {v === '(deleted)' ? '(renamed away)' : `→ ${v.trim().split('\n').join(' · ')}`}
                </span>
              ))}
            </div>
            <div>
              <span className="text-muted-foreground">Must print: </span>
              {['DEMO OK', ...(selected.expected_output ?? [])].map((e) => `“${e}”`).join(', ')}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
