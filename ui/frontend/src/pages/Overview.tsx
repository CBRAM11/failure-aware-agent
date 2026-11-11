import { AnimatePresence, motion } from 'framer-motion'
import { ArrowRight, ChevronDown, FileCode2, Play } from 'lucide-react'
import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { Link } from 'react-router-dom'
import { AgentGraph } from '@/components/AgentGraph'
import { ModeName, Takeaway, Term } from '@/components/help'
import { ErrorNote, Loading, PageHeader } from '@/components/Layout'
import { PairedChart } from '@/components/resultCharts'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useApi, type NodeId, type Overview as OverviewData } from '@/lib/api'
import { NODE_DOCS } from '@/lib/graph'
import { MODE_KIND, fmt, fmtK, pct, phrase, pts } from '@/lib/modes'
import { cn } from '@/lib/utils'

function Stat({ label, value, sub, delay = 0, accent }: { label: React.ReactNode; value: React.ReactNode; sub?: React.ReactNode; delay?: number; accent?: string }) {
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay }}>
      <Card className="h-full gap-1 py-4">
        <CardContent className="px-4">
          <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
            {accent && <span className="size-2 shrink-0 rounded-full" style={{ background: accent }} aria-hidden />}
            <span>{label}</span>
          </div>
          <div className="mt-1 text-2xl font-semibold tracking-tight">{value}</div>
          {sub && <div className="mt-0.5 text-xs text-muted-foreground">{sub}</div>}
        </CardContent>
      </Card>
    </motion.div>
  )
}

/** A SUMMARY.md finding: the bold headline is always visible, the details fold out. */
function Finding({ md, i, open, onToggle }: { md: string; i: number; open: boolean; onToggle: () => void }) {
  const m = md.match(/^\*\*(.+?)\*\*\s*([\s\S]*)$/)
  const head = m ? m[1] : md.split('\n')[0]
  const rest = m ? m[2] : md.split('\n').slice(1).join('\n')
  return (
    <li className="rounded-lg border">
      <button type="button" onClick={onToggle} aria-expanded={open} className="flex w-full items-start gap-3 px-3 py-2.5 text-left hover:bg-accent/50">
        <span className="grid size-6 shrink-0 place-items-center rounded-full bg-muted text-xs font-semibold">{i + 1}</span>
        <span className="min-w-0 flex-1 text-sm font-semibold leading-snug">{head}</span>
        <ChevronDown className={cn('mt-0.5 size-4 shrink-0 text-muted-foreground transition-transform', open && 'rotate-180')} aria-hidden />
      </button>
      <AnimatePresence initial={false}>
        {open && rest.trim() && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <div className="prose-sm min-w-0 px-3 pb-3 pl-12 text-sm leading-relaxed [&_code]:rounded [&_code]:bg-muted [&_code]:px-1 [&_code]:text-xs [&_li]:mt-1 [&_strong]:font-semibold [&_ul]:list-disc [&_ul]:pl-4">
              <ReactMarkdown>{rest}</ReactMarkdown>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </li>
  )
}

export default function Overview() {
  const { data, error } = useApi<OverviewData>('/overview')
  const [node, setNode] = useState<NodeId>('diagnose')
  const [openFinding, setOpenFinding] = useState<number | null>(null)
  const [baseline, setBaseline] = useState(false)
  if (error) return <ErrorNote error={error} />
  if (!data) return <Loading label="Computing results (bootstrap CIs)…" />
  const by = Object.fromEntries(data.modes.map((m) => [m.mode, m]))
  const full = by.full
  const none = by.none
  const diag = by.diag_only
  const pNone = data.paired_full?.none
  const pDiag = data.paired_full?.diag_only
  const doc = NODE_DOCS[node]
  const paired = Object.values(data.paired_full ?? {}).map((p) => ({ mode: p.mode, ci: p.success }))
  const better = paired.filter((p) => (p.ci.lo ?? 0) > 0)
  return (
    <div>
      <PageHeader
        title="Failure-Aware Self-Learning Agent"
        description={
          <>
            <span className="font-medium text-foreground">
              Finding the cause before retrying lifts the share of broken projects fixed from {pct(none?.success?.mean)} to {pct(diag?.success?.mean ?? full?.success?.mean)}.
            </span>{' '}
            Memory and its <Term k="context">safety check</Term> are tested as <Term k="ablation">versions with one part removed</Term>.
          </>
        }
        help={[
          'This page is the summary of the whole project: what the agent is, and what the experiment found.',
          'The four boxes at the top are the headline numbers. The diagram shows the agent’s steps; click a box in it to read what that step does.',
          'The table lists every version of the agent that was tested, and the chart under it shows how much better our agent is on the same tasks.',
          'Key findings are the conclusions; click one to read the evidence.',
        ]}
      >
        <Button asChild variant="outline">
          <Link to="/results">All results</Link>
        </Button>
        <Button asChild>
          <Link to="/run?story=1">
            <Play /> Guided story
          </Link>
        </Button>
      </PageHeader>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat
          label={<><Term k="success">Tasks fixed</Term>, our agent</>}
          accent="var(--mode-full)"
          value={pct(full?.success?.mean)}
          sub={full?.success ? <><Term k="ci">likely range</Term> {pct(full.success.lo)}–{pct(full.success.hi)} · {fmt(full.retries?.mean)} <Term k="retries">failed checks</Term>/task</> : undefined}
        />
        <Stat
          label="Tasks fixed, just retrying"
          accent="var(--mode-g5)"
          value={pct(none?.success?.mean)}
          sub={pNone ? <>our agent {pts(pNone.success.mean)} <Term k="paired">on the same tasks</Term> ({pts(pNone.success.lo)} to {pts(pNone.success.hi)})</> : undefined}
          delay={0.05}
        />
        <Stat
          label="Tasks fixed, diagnosis only (no memory)"
          accent="var(--mode-diag)"
          value={pct(diag?.success?.mean)}
          sub={pDiag ? <>our agent {pts(pDiag.success.mean)} on the same tasks; {fmtK(diag?.tokens?.mean)} vs {fmtK(full?.tokens?.mean)} <Term k="tokens">tokens</Term>/task</> : 'not in this run'}
          delay={0.1}
        />
        <Stat
          label="The experiment"
          value={`${data.n_results} task runs`}
          sub={`${data.n_tasks} tasks × ${data.n_modes} versions × 3 runs · ${fmtK(data.total_tokens)} tokens · ≈$${data.total_usd.toFixed(2)}`}
          delay={0.15}
        />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Card className="gap-2">
          <CardHeader>
            <CardTitle>How the agent works</CardTitle>
            <Takeaway className="mt-1">Check, find the cause, fix, check again, and save a lesson.</Takeaway>
            <CardDescription className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span>Click a box to see what that step does. Dashed lines are the memory.</span>
              <label className="ml-auto inline-flex cursor-pointer items-center gap-1.5 text-xs">
                <input
                  type="checkbox"
                  checked={baseline}
                  onChange={(e) => {
                    setBaseline(e.target.checked)
                    if (!e.target.checked && node === 'reflect') setNode('diagnose')
                  }}
                  className="size-3.5 accent-[var(--node-glow)]"
                />
                show baseline steps
              </label>
            </CardDescription>
          </CardHeader>
          <CardContent className="px-2 sm:px-4">
            <AgentGraph selected={node} onSelect={setNode} active={node} hideReflect={!baseline} className={baseline ? 'h-[340px] sm:h-[400px]' : 'h-[300px] sm:h-[330px]'} />
          </CardContent>
        </Card>
        <motion.div key={node} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }}>
          <Card className="h-full">
            <CardHeader>
              <CardTitle className="text-lg">{doc.title}</CardTitle>
              <Takeaway className="mt-1">{doc.plain}</Takeaway>
              <CardDescription>{doc.short}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5 text-sm leading-relaxed">
              <details className="group">
                <summary className="cursor-pointer text-xs text-muted-foreground">Technical details</summary>
                <div className="mt-2 space-y-2">
                  {doc.body.map((p, i) => (
                    <p key={i}>{p}</p>
                  ))}
                  <p className="flex items-center gap-1.5 pt-1 font-mono text-xs text-muted-foreground">
                    <FileCode2 className="size-3.5" aria-hidden />
                    {doc.file}
                  </p>
                </div>
              </details>
            </CardContent>
          </Card>
        </motion.div>
      </div>

      <div className="mt-6 grid items-start gap-4 lg:grid-cols-2">
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>The versions that were tested</CardTitle>
              <Takeaway className="mt-1">
                Our agent and diagnosis-only fix the most tasks ({pct(full?.success?.mean)}); just retrying fixes {pct(none?.success?.mean)}.
              </Takeaway>
              <CardDescription>
                All tasks and runs. <Term k="success">Tasks fixed</Term> with its <Term k="ci">likely range</Term>.
              </CardDescription>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-xs text-muted-foreground">
                    <th className="py-2 pr-2 font-medium">Version</th>
                    <th className="py-2 pr-2 text-right font-medium">Tasks fixed</th>
                    <th className="py-2 pr-2 text-right font-medium">
                      <Term k="retries">Failed checks</Term>
                    </th>
                    <th className="py-2 text-right font-medium">
                      <Term k="tokens">Tokens</Term>/task
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.modes.map((m) => (
                    <tr key={m.mode} className="border-b last:border-0">
                      <td className="py-2 pr-2">
                        <ModeName mode={m.mode} />
                        <div className="pl-[18px] text-[11px] text-muted-foreground">
                          {MODE_KIND[m.mode] === 'ours' ? 'our method' : MODE_KIND[m.mode] === 'removed' ? 'one part removed' : 'simpler method'}
                        </div>
                      </td>
                      <td className="py-2 pr-2 text-right tabular">
                        {pct(m.success?.mean)}{' '}
                        <span className="text-xs text-muted-foreground">
                          ({pct(m.success?.lo)}–{pct(m.success?.hi)})
                        </span>
                      </td>
                      <td className="py-2 pr-2 text-right tabular">{fmt(m.retries?.mean)}</td>
                      <td className="py-2 text-right tabular">{fmtK(m.tokens?.mean)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
          <Card className="gap-3">
            <CardHeader>
              <CardTitle>
                Our agent vs. each version, <Term k="paired">on the same tasks</Term>
              </CardTitle>
              <Takeaway className="mt-1">
                {better.length && better.every((b) => MODE_KIND[b.mode] === 'baseline')
                  ? `Our agent beats the ${better.length === 3 ? 'three ' : ''}simpler methods. Against diagnosis-only and the other one-part-removed versions, the difference could be luck.`
                  : `Our agent clearly beats ${better.map((b) => phrase(b.mode)).join(', ') || 'no other version'}; the other differences could be luck.`}
              </Takeaway>
              <CardDescription>Difference in tasks fixed (percentage points) with its likely range. Right of the dashed line = our agent fixes more.</CardDescription>
            </CardHeader>
            <CardContent className="px-2 sm:px-6">
              <PairedChart rows={paired} refMode="full" metric="success" height={260} />
            </CardContent>
          </Card>
        </div>
        <Card>
          <CardHeader>
            <CardTitle>Key findings</CardTitle>
            <Takeaway className="mt-1">Finding the cause first is what matters; memory adds nothing on top.</Takeaway>
            <CardDescription>From results/main/SUMMARY.md. Click a finding to read the evidence.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.findings.length ? (
              <ol className="space-y-2">
                {data.findings.map((f, i) => (
                  <Finding key={i} md={f} i={i} open={openFinding === i} onToggle={() => setOpenFinding((o) => (o === i ? null : i))} />
                ))}
              </ol>
            ) : (
              <p className="text-sm text-muted-foreground">No SUMMARY.md findings in this run.</p>
            )}
            <Link to="/glossary" className="mt-4 inline-flex items-center gap-1 text-xs underline underline-offset-2">
              New to the terms? Open the glossary <ArrowRight className="size-3" />
            </Link>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
