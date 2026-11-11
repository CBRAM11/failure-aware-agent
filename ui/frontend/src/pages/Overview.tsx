import { motion } from 'framer-motion'
import { ArrowRight, FileCode2 } from 'lucide-react'
import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { Link } from 'react-router-dom'
import { AgentGraph } from '@/components/AgentGraph'
import { ModeDot } from '@/components/Field'
import { ErrorNote, Loading, PageHeader } from '@/components/Layout'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useApi, type NodeId, type Overview as OverviewData } from '@/lib/api'
import { NODE_DOCS } from '@/lib/graph'
import { MODE_SHORT, fmt, fmtK, signed } from '@/lib/modes'

function Stat({ label, value, sub, delay = 0 }: { label: string; value: React.ReactNode; sub?: React.ReactNode; delay?: number }) {
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay }}>
      <Card className="h-full gap-1 py-4">
        <CardContent className="px-4">
          <div className="text-xs text-muted-foreground">{label}</div>
          <div className="mt-1 text-2xl font-semibold tracking-tight">{value}</div>
          {sub && <div className="mt-0.5 text-xs text-muted-foreground">{sub}</div>}
        </CardContent>
      </Card>
    </motion.div>
  )
}

export default function Overview() {
  const { data, error } = useApi<OverviewData>('/overview')
  const [node, setNode] = useState<NodeId>('diagnose')
  if (error) return <ErrorNote error={error} />
  if (!data) return <Loading label="Computing results (bootstrap CIs)…" />
  const by = Object.fromEntries(data.modes.map((m) => [m.mode, m]))
  const full = by.full
  const none = by.none
  const diag = by.diag_only
  const pNone = data.paired_full?.none
  const doc = NODE_DOCS[node]
  return (
    <div>
      <PageHeader
        title="Failure-Aware Self-Learning Agent"
        description="A LangGraph agent that fixes broken Python project setups, learns structured lessons from its failures, and checks each lesson's context before reusing it. Everything on this page is read from results/main."
      >
        <div className="flex gap-2">
          <Button asChild variant="outline">
            <Link to="/results">All results</Link>
          </Button>
          <Button asChild>
            <Link to="/run?task=t24&mode=full&seed=0">
              Watch a trap replay <ArrowRight />
            </Link>
          </Button>
        </div>
      </PageHeader>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat
          label="Success, full method"
          value={fmt(full?.success?.mean)}
          sub={full?.success ? `95% CI ${fmt(full.success.lo)}–${fmt(full.success.hi)} · ${fmt(full.retries?.mean)} retries` : undefined}
        />
        <Stat
          label="Success, plain retry (none)"
          value={fmt(none?.success?.mean)}
          sub={pNone ? `paired Δ ${signed(pNone.success.mean)} [${signed(pNone.success.lo, 2)}, ${signed(pNone.success.hi, 2)}]` : undefined}
          delay={0.05}
        />
        <Stat
          label="Success, diagnosis only"
          value={fmt(diag?.success?.mean)}
          sub={diag?.tokens ? `${fmtK(diag.tokens.mean)} tokens/task vs ${fmtK(full?.tokens?.mean)}` : 'not in this run'}
          delay={0.1}
        />
        <Stat
          label="Experiment"
          value={`${data.n_results} runs`}
          sub={`${data.n_tasks} tasks · ${data.n_modes} modes · ${fmtK(data.total_tokens)} tokens · ≈$${data.total_usd.toFixed(2)}`}
          delay={0.15}
        />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Card className="gap-2">
          <CardHeader>
            <CardTitle>Architecture</CardTitle>
            <CardDescription>The LangGraph state machine. Click a node to see what it does.</CardDescription>
          </CardHeader>
          <CardContent className="px-2 sm:px-4">
            <AgentGraph selected={node} onSelect={setNode} active={node} className="h-[340px] sm:h-[400px]" />
          </CardContent>
        </Card>
        <motion.div key={node} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }}>
          <Card className="h-full">
            <CardHeader>
              <CardTitle className="text-lg">{doc.title}</CardTitle>
              <CardDescription>{doc.short}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5 text-sm leading-relaxed">
              {doc.body.map((p, i) => (
                <p key={i}>{p}</p>
              ))}
              <p className="flex items-center gap-1.5 pt-1 font-mono text-xs text-muted-foreground">
                <FileCode2 className="size-3.5" aria-hidden />
                {doc.file}
              </p>
            </CardContent>
          </Card>
        </motion.div>
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Modes</CardTitle>
            <CardDescription>Success and retries over all tasks and seeds (mean, 95% bootstrap CI).</CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-xs text-muted-foreground">
                  <th className="py-2 pr-2 font-medium">Mode</th>
                  <th className="py-2 pr-2 text-right font-medium">Success</th>
                  <th className="py-2 pr-2 text-right font-medium">Retries</th>
                  <th className="py-2 text-right font-medium">Tokens/task</th>
                </tr>
              </thead>
              <tbody>
                {data.modes.map((m) => (
                  <tr key={m.mode} className="border-b last:border-0">
                    <td className="py-2 pr-2">
                      <div className="flex items-center gap-2">
                        <ModeDot mode={m.mode} />
                        <span className="font-medium">{m.mode}</span>
                      </div>
                      <div className="pl-[18px] text-xs text-muted-foreground">{MODE_SHORT[m.mode] ?? m.info}</div>
                    </td>
                    <td className="py-2 pr-2 text-right tabular">
                      {fmt(m.success?.mean)} <span className="text-xs text-muted-foreground">[{fmt(m.success?.lo)}, {fmt(m.success?.hi)}]</span>
                    </td>
                    <td className="py-2 pr-2 text-right tabular">{fmt(m.retries?.mean)}</td>
                    <td className="py-2 text-right tabular">{fmtK(m.tokens?.mean)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Key findings</CardTitle>
            <CardDescription>From results/main/SUMMARY.md</CardDescription>
          </CardHeader>
          <CardContent>
            {data.findings.length ? (
              <ol className="space-y-4">
                {data.findings.map((f, i) => (
                  <li key={i} className="flex gap-3">
                    <span className="grid size-6 shrink-0 place-items-center rounded-full bg-muted text-xs font-semibold">{i + 1}</span>
                    <div className="prose-sm min-w-0 text-sm leading-relaxed [&_code]:rounded [&_code]:bg-muted [&_code]:px-1 [&_code]:text-xs [&_li]:mt-1 [&_strong]:font-semibold [&_ul]:mt-1 [&_ul]:list-disc [&_ul]:pl-4">
                      <ReactMarkdown>{f}</ReactMarkdown>
                    </div>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="text-sm text-muted-foreground">No SUMMARY.md findings in this run.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
