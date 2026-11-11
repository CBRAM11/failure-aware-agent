import { CircleHelp, Lightbulb, X } from 'lucide-react'
import { Popover as P } from 'radix-ui'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { GLOSSARY } from '@/lib/glossary'
import { MODE_NAME, MODE_SHORT, modeColor } from '@/lib/modes'
import { cn } from '@/lib/utils'

/** A plain-language label; hovering (or focusing) shows the technical term and what it means. */
export function Term({ k, children, className }: { k: string; children?: React.ReactNode; className?: string }) {
  const g = GLOSSARY[k]
  if (!g) return <>{children}</>
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          className={cn('cursor-help underline decoration-dotted decoration-muted-foreground/60 underline-offset-[3px]', className)}
        >
          {children ?? g.label}
        </span>
      </TooltipTrigger>
      <TooltipContent className="block max-w-[300px] text-left leading-snug">
        <span className="block text-[11px] uppercase tracking-wide opacity-70">Technical term: {g.term}</span>
        <span className="mt-0.5 block">{g.plain}</span>
      </TooltipContent>
    </Tooltip>
  )
}

/** Friendly mode name with the code name small underneath (and a hover explanation). */
export function ModeName({ mode, dot = true, className, short }: { mode: string; dot?: boolean; className?: string; short?: boolean }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span className={cn('inline-flex min-w-0 items-start gap-2 text-left', className)} tabIndex={0}>
          {dot && <span className="mt-[5px] inline-block size-2.5 shrink-0 rounded-full" style={{ background: modeColor(mode) }} aria-hidden />}
          <span className="min-w-0 leading-tight">
            <span className="block font-medium">{MODE_NAME[mode] ?? mode}</span>
            {!short && <span className="block font-mono text-[10px] font-normal text-muted-foreground">{mode}</span>}
          </span>
        </span>
      </TooltipTrigger>
      <TooltipContent className="block max-w-[280px] text-left leading-snug">
        <span className="block font-mono text-[11px] opacity-70">{mode}</span>
        {MODE_SHORT[mode]}
      </TooltipContent>
    </Tooltip>
  )
}

/** The one-sentence plain-English takeaway shown above a chart or panel. */
export function Takeaway({ children, className }: { children: React.ReactNode; className?: string }) {
  if (!children) return null
  return (
    <p className={cn('flex items-start gap-1.5 text-sm font-medium leading-snug text-foreground', className)} data-takeaway>
      <Lightbulb className="mt-0.5 size-4 shrink-0 text-[var(--node-glow)]" aria-hidden />
      <span>{children}</span>
    </p>
  )
}

/** "What am I looking at?" button: a short explanation of the screen. */
export function HelpButton({ title, lines }: { title: string; lines: React.ReactNode[] }) {
  return (
    <P.Root>
      <P.Trigger asChild>
        <Button variant="outline" size="sm" className="gap-1.5" aria-label={`What am I looking at? (${title})`}>
          <CircleHelp /> What am I looking at?
        </Button>
      </P.Trigger>
      <P.Portal>
        <P.Content
          align="end"
          sideOffset={6}
          collisionPadding={12}
          className="z-50 w-[min(380px,calc(100vw-24px))] rounded-xl border bg-popover p-4 text-sm text-popover-foreground shadow-lg data-[state=open]:animate-in data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95"
        >
          <div className="mb-2 flex items-center gap-2">
            <CircleHelp className="size-4 text-[var(--node-glow)]" aria-hidden />
            <span className="font-semibold">{title}</span>
            <P.Close className="ml-auto rounded p-0.5 text-muted-foreground hover:bg-accent" aria-label="Close">
              <X className="size-4" />
            </P.Close>
          </div>
          <ul className="space-y-1.5 leading-snug">
            {lines.map((l, i) => (
              <li key={i} className="flex gap-2">
                <span className="mt-[7px] size-1.5 shrink-0 rounded-full bg-muted-foreground/60" aria-hidden />
                <span>{l}</span>
              </li>
            ))}
          </ul>
          <Link to="/glossary" className="mt-3 inline-block text-xs underline underline-offset-2">
            Open the glossary
          </Link>
          <P.Arrow className="fill-popover" />
        </P.Content>
      </P.Portal>
    </P.Root>
  )
}
