import { Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { ModeName } from '@/components/help'
import { PageHeader } from '@/components/Layout'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { GLOSSARY } from '@/lib/glossary'
import { MODE_KIND, MODE_SHORT, SPLIT_INFO } from '@/lib/modes'

const MODES = ['full', 'diag_only', 'full_noctx', 'full_nolifecycle', 'freetext', 'reflexion', 'none']

export default function Glossary() {
  const [q, setQ] = useState('')
  const entries = useMemo(() => {
    const s = q.trim().toLowerCase()
    return Object.entries(GLOSSARY)
      .filter(([, g]) => !s || `${g.label} ${g.term} ${g.plain}`.toLowerCase().includes(s))
      .sort(([, a], [, b]) => a.label.localeCompare(b.label))
  }, [q])
  return (
    <div>
      <PageHeader
        title="Glossary"
        description="Every word this site uses, in plain language, with the technical term it stands for."
        help={[
          'Left column: the word the site uses. Small grey text: the technical term behind it.',
          'Anywhere on the site, a dotted underline means you can hover the word to see this explanation.',
          'Below the terms: what each version of the agent does.',
        ]}
      />
      <div className="relative mb-4 max-w-md">
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search terms…"
          aria-label="Search terms"
          className="h-9 w-full rounded-lg border bg-background pl-9 pr-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring/50"
        />
      </div>
      <Card className="mb-6">
        <CardContent className="divide-y px-4 sm:px-6">
          {entries.map(([k, g]) => (
            <div key={k} id={k} className="grid gap-1 py-3 sm:grid-cols-[240px_minmax(0,1fr)] sm:gap-6">
              <div>
                <div className="font-medium">{g.label}</div>
                <div className="font-mono text-[11px] text-muted-foreground">{g.term}</div>
              </div>
              <p className="text-sm leading-relaxed">{g.plain}</p>
            </div>
          ))}
          {!entries.length && <p className="py-6 text-sm text-muted-foreground">No term matches “{q}”.</p>}
        </CardContent>
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>The versions of the agent</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {MODES.map((m) => (
              <div key={m} className="grid gap-1 sm:grid-cols-[250px_minmax(0,1fr)] sm:gap-4">
                <div>
                  <ModeName mode={m} />
                  <div className="pl-[18px] text-[11px] text-muted-foreground">
                    {MODE_KIND[m] === 'ours' ? 'our method' : MODE_KIND[m] === 'removed' ? 'version with one part removed' : 'simpler method to compare against'}
                  </div>
                </div>
                <p className="text-sm leading-relaxed">{MODE_SHORT[m]}</p>
              </div>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>The task groups</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {(['train', 'near', 'trap', 'far', 'custom'] as const).map((s) => (
              <div key={s} className="grid gap-1 sm:grid-cols-[160px_minmax(0,1fr)] sm:gap-4">
                <div>
                  <div className="font-medium">{SPLIT_INFO[s].label}</div>
                  <div className="font-mono text-[11px] text-muted-foreground">{s === 'custom' ? 'benchmark/custom' : `${s} split`}</div>
                </div>
                <p className="text-sm leading-relaxed">{SPLIT_INFO[s].blurb}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
