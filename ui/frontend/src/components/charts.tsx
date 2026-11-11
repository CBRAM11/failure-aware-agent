import { BarChart3, Table2 } from 'lucide-react'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'

// Recessive chart chrome (hairline grid, muted axes) from the validated palette tokens.
export const axisProps = {
  stroke: 'var(--viz-axis)',
  tick: { fill: 'var(--viz-muted)', fontSize: 11 },
  tickLine: false,
} as const
export const gridProps = { stroke: 'var(--viz-grid)', strokeDasharray: '0', vertical: false } as const

/** Card with a chart and an equivalent table view (identity is never color-alone). */
export function ChartCard({
  title,
  description,
  controls,
  table,
  children,
  className,
}: {
  title: string
  description?: React.ReactNode
  controls?: React.ReactNode
  table?: React.ReactNode
  children: React.ReactNode
  className?: string
}) {
  const [asTable, setAsTable] = useState(false)
  return (
    <Card className={cn('gap-3', className)}>
      <CardHeader>
        <div className="flex flex-wrap items-start gap-2">
          <div className="min-w-0 flex-1">
            <CardTitle>{title}</CardTitle>
            {description && <CardDescription className="mt-1">{description}</CardDescription>}
          </div>
          {table && (
            <Button variant="ghost" size="sm" onClick={() => setAsTable((t) => !t)} aria-pressed={asTable}>
              {asTable ? <BarChart3 /> : <Table2 />}
              {asTable ? 'Chart' : 'Table'}
            </Button>
          )}
        </div>
        {controls && <div className="mt-2 flex flex-wrap items-center gap-2">{controls}</div>}
      </CardHeader>
      <CardContent className="px-2 sm:px-6">{asTable && table ? <div className="overflow-x-auto">{table}</div> : children}</CardContent>
    </Card>
  )
}

export function VizTooltip({ title, rows }: { title?: React.ReactNode; rows: { label: React.ReactNode; value: React.ReactNode; color?: string }[] }) {
  return (
    <div className="min-w-[160px] rounded-lg border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-md">
      {title && <div className="mb-1 font-medium">{title}</div>}
      <div className="space-y-0.5">
        {rows.map((r, i) => (
          <div key={i} className="flex items-center gap-2">
            {r.color && <span className="size-2 shrink-0 rounded-full" style={{ background: r.color }} aria-hidden />}
            <span className="text-muted-foreground">{r.label}</span>
            <span className="ml-auto pl-3 tabular font-medium">{r.value}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

export function DataTable({ head, rows }: { head: React.ReactNode[]; rows: React.ReactNode[][] }) {
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b text-left text-xs text-muted-foreground">
          {head.map((h, i) => (
            <th key={i} className={cn('py-2 pr-3 font-medium', i > 0 && 'text-right')}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i} className="border-b last:border-0">
            {r.map((c, j) => (
              <td key={j} className={cn('py-1.5 pr-3', j > 0 && 'text-right tabular')}>
                {c}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export function Legend({ items, onToggle, hidden }: { items: { key: string; label: string; color: string }[]; onToggle?: (k: string) => void; hidden?: Set<string> }) {
  return (
    <div className="flex flex-wrap gap-x-3 gap-y-1 px-2 text-xs">
      {items.map((it) => (
        <button
          key={it.key}
          type="button"
          onClick={() => onToggle?.(it.key)}
          className={cn('flex items-center gap-1.5', onToggle ? 'cursor-pointer' : 'cursor-default', hidden?.has(it.key) && 'opacity-35')}
          aria-pressed={onToggle ? !hidden?.has(it.key) : undefined}
        >
          <span className="size-2.5 rounded-full" style={{ background: it.color }} aria-hidden />
          {it.label}
        </button>
      ))}
    </div>
  )
}
