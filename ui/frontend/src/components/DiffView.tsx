import { FileDiff, MoveRight } from 'lucide-react'
import { cn } from '@/lib/utils'

// Viewer for the agent's repo diffs: unified diffs (--- a/x, +++ b/x, @@ hunks) plus "rename a -> b" lines,
// exactly as faa.agent.repo_diff writes them.
interface FileBlock {
  kind: 'diff' | 'rename' | 'note'
  from?: string
  to?: string
  lines: { type: 'add' | 'del' | 'ctx' | 'hunk'; text: string; oldNo?: number; newNo?: number }[]
}

function parse(diff: string): FileBlock[] {
  const blocks: FileBlock[] = []
  let cur: FileBlock | null = null
  let o = 0
  let n = 0
  for (const raw of diff.split('\n')) {
    const rename = raw.match(/^rename (.+) -> (.+)$/)
    if (rename) {
      blocks.push({ kind: 'rename', from: rename[1], to: rename[2], lines: [] })
      cur = null
      continue
    }
    if (raw.startsWith('--- ')) {
      cur = { kind: 'diff', from: raw.slice(4).replace(/^a\//, ''), lines: [] }
      blocks.push(cur)
      continue
    }
    if (raw.startsWith('+++ ') && cur) {
      cur.to = raw.slice(4).replace(/^b\//, '')
      continue
    }
    const h = raw.match(/^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/)
    if (h && cur) {
      o = +h[1]
      n = +h[2]
      cur.lines.push({ type: 'hunk', text: raw })
      continue
    }
    if (!cur) {
      if (raw.trim()) blocks.push({ kind: 'note', lines: [{ type: 'ctx', text: raw }] })
      continue
    }
    if (raw.startsWith('+')) cur.lines.push({ type: 'add', text: raw.slice(1), newNo: n++ })
    else if (raw.startsWith('-')) cur.lines.push({ type: 'del', text: raw.slice(1), oldNo: o++ })
    else if (raw.startsWith(' ')) cur.lines.push({ type: 'ctx', text: raw.slice(1), oldNo: o++, newNo: n++ })
  }
  return blocks
}

export function DiffView({ diff, empty = 'No repo files changed.', className }: { diff?: string | null; empty?: string; className?: string }) {
  if (!diff || !diff.trim()) return <p className={cn('text-sm text-muted-foreground', className)}>{empty}</p>
  const blocks = parse(diff)
  return (
    <div className={cn('space-y-2', className)}>
      {blocks.map((b, i) =>
        b.kind === 'rename' ? (
          <div key={i} className="flex items-center gap-2 rounded-lg border bg-muted/40 px-3 py-2 font-mono text-xs">
            <span className="rounded bg-background px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-muted-foreground">rename</span>
            <span>{b.from}</span>
            <MoveRight className="size-3.5 text-muted-foreground" aria-hidden />
            <span className="font-semibold">{b.to}</span>
          </div>
        ) : b.kind === 'note' ? (
          <p key={i} className="font-mono text-xs text-muted-foreground">{b.lines[0].text}</p>
        ) : (
          <div key={i} className="overflow-hidden rounded-lg border">
            <div className="flex items-center gap-2 border-b bg-muted/50 px-3 py-1.5 font-mono text-xs">
              <FileDiff className="size-3.5 text-muted-foreground" aria-hidden />
              <span className="truncate">{b.to === '/dev/null' ? `${b.from} (deleted)` : b.from === '/dev/null' ? `${b.to} (new)` : b.to}</span>
              <span className="ml-auto tabular text-[11px]">
                <span className="text-[var(--status-good-text)]">+{b.lines.filter((l) => l.type === 'add').length}</span>{' '}
                <span className="text-[var(--status-critical)]">−{b.lines.filter((l) => l.type === 'del').length}</span>
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse font-mono text-xs leading-5">
                <tbody>
                  {b.lines.map((l, j) =>
                    l.type === 'hunk' ? (
                      <tr key={j} className="bg-muted/40 text-muted-foreground">
                        <td colSpan={3} className="px-3 py-0.5">{l.text}</td>
                      </tr>
                    ) : (
                      <tr
                        key={j}
                        className={cn(
                          l.type === 'add' && 'bg-[color-mix(in_oklab,var(--status-good)_14%,transparent)]',
                          l.type === 'del' && 'bg-[color-mix(in_oklab,var(--status-critical)_14%,transparent)]',
                        )}
                      >
                        <td className="w-8 select-none px-1.5 text-right tabular text-muted-foreground/70">{l.oldNo ?? ''}</td>
                        <td className="w-8 select-none px-1.5 text-right tabular text-muted-foreground/70">{l.newNo ?? ''}</td>
                        <td className="whitespace-pre px-2">
                          <span className="mr-2 select-none text-muted-foreground">{l.type === 'add' ? '+' : l.type === 'del' ? '−' : ' '}</span>
                          {l.text}
                        </td>
                      </tr>
                    ),
                  )}
                </tbody>
              </table>
            </div>
          </div>
        ),
      )}
    </div>
  )
}
