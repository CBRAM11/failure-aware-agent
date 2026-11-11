import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { MODE_NAME, modeColor } from '@/lib/modes'
import { cn } from '@/lib/utils'

export function Field({ label, children, className }: { label: React.ReactNode; children: React.ReactNode; className?: string }) {
  return (
    <div className={cn('flex flex-col gap-1', className)}>
      <span className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{label}</span>
      {children}
    </div>
  )
}

export function Picker<T extends string | number>({
  value,
  onChange,
  options,
  className,
  ariaLabel,
}: {
  value: T
  onChange: (v: T) => void
  options: { value: T; label: React.ReactNode }[]
  className?: string
  ariaLabel?: string
}) {
  return (
    <Select value={String(value)} onValueChange={(v) => onChange((typeof value === 'number' ? Number(v) : v) as T)}>
      <SelectTrigger className={cn('w-full min-w-[120px]', className)} aria-label={ariaLabel}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {options.map((o) => (
          <SelectItem key={String(o.value)} value={String(o.value)}>
            {o.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

export function ModeDot({ mode, className }: { mode: string; className?: string }) {
  return <span className={cn('inline-block size-2.5 shrink-0 rounded-full', className)} style={{ background: modeColor(mode) }} aria-hidden />
}

export function ModePicker({ value, onChange, modes, ariaLabel = 'Mode' }: { value: string; onChange: (m: string) => void; modes: string[]; ariaLabel?: string }) {
  return (
    <Picker
      value={value}
      onChange={onChange}
      ariaLabel={ariaLabel}
      options={modes.map((m) => ({
        value: m,
        label: (
          <span className="flex min-w-0 items-center gap-2">
            <ModeDot mode={m} />
            <span className="truncate">{MODE_NAME[m] ?? m}</span>
            <span className="hidden font-mono text-[10px] text-muted-foreground sm:inline">{m}</span>
          </span>
        ),
      }))}
    />
  )
}

export function Segmented<T extends string>({
  value,
  onChange,
  options,
  ariaLabel,
  size = 'sm',
}: {
  value: T
  onChange: (v: T) => void
  options: { value: T; label: React.ReactNode }[]
  ariaLabel?: string
  size?: 'sm' | 'default'
}) {
  return (
    <ToggleGroup
      type="single"
      variant="outline"
      size={size}
      spacing={0}
      value={value}
      onValueChange={(v) => v && onChange(v as T)}
      aria-label={ariaLabel}
    >
      {options.map((o) => (
        <ToggleGroupItem key={o.value} value={o.value} className="px-3 text-xs">
          {o.label}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}
