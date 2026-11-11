import { motion } from 'framer-motion'
import type { Task } from '@/lib/api'
import { FAMILY_LABEL, SPLIT_INFO } from '@/lib/modes'
import { cn } from '@/lib/utils'

const SPLITS = ['custom', 'train', 'near', 'trap', 'far'] as const

/** Task cards grouped by split. `outcome` (optional) marks each task's recorded result for the chosen mode/seed. */
export function TaskPicker({
  tasks,
  value,
  onChange,
  outcome,
}: {
  tasks: Task[]
  value: string | null
  onChange: (id: string) => void
  outcome?: Record<string, { success: boolean | null; retries: number }>
}) {
  return (
    <div className="space-y-4">
      {SPLITS.map((s) => {
        const group = tasks.filter((t) => t.split === s)
        if (!group.length) return null
        return (
          <section key={s}>
            <div className="mb-1.5 flex items-baseline gap-2">
              <h3 className="shrink-0 text-xs font-semibold uppercase tracking-wide">{SPLIT_INFO[s].label}</h3>
              <span className="text-xs text-muted-foreground">{SPLIT_INFO[s].blurb}</span>
            </div>
            <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3 lg:grid-cols-2 xl:grid-cols-3">
              {group.map((t) => {
                const o = outcome?.[t.id]
                const sel = value === t.id
                return (
                  <motion.button
                    key={t.id}
                    whileHover={{ y: -1 }}
                    whileTap={{ scale: 0.98 }}
                    onClick={() => onChange(t.id)}
                    className={cn(
                      'rounded-lg border bg-card px-2.5 py-2 text-left transition-colors hover:bg-accent',
                      t.split === 'custom' && 'border-dashed',
                      sel && 'border-[var(--node-glow)] ring-1 ring-[var(--node-glow)]',
                    )}
                    aria-pressed={sel}
                  >
                    <div className="flex items-center gap-1.5">
                      <code className="text-xs font-semibold">{t.id}</code>
                      {o && (
                        <span
                          className={cn(
                            'ml-auto size-2 rounded-full',
                            o.success ? 'bg-[var(--status-good)]' : 'bg-[var(--status-critical)]',
                          )}
                          title={`${o.success ? 'fixed' : 'not fixed'} in the recorded run · ${o.retries} failed fix attempts`}
                          aria-label={o.success ? 'fixed' : 'not fixed'}
                        />
                      )}
                    </div>
                    <p className="mt-0.5 line-clamp-2 text-[11px] leading-snug text-muted-foreground">
                      {t.title.replace(/\s*\(.*\)$/, '')}
                    </p>
                    <p className="mt-0.5 text-[10px] text-muted-foreground/80">{FAMILY_LABEL[t.family] ?? t.family}</p>
                  </motion.button>
                )
              })}
            </div>
          </section>
        )
      })}
    </div>
  )
}
