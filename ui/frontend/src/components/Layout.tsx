import { AnimatePresence, motion } from 'framer-motion'
import {
  BarChart3,
  BookOpenText,
  Columns2,
  Database,
  LayoutDashboard,
  Monitor,
  Moon,
  PlayCircle,
  Presentation,
  Sparkles,
  Sun,
  X,
} from 'lucide-react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { HelpButton } from '@/components/help'
import { Intro, useIntro } from '@/components/Intro'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { usePresent } from '@/lib/present'
import { useTheme } from '@/lib/theme'
import { cn } from '@/lib/utils'

const NAV = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/run', label: 'Live Run', icon: PlayCircle },
  { to: '/compare', label: 'Compare', icon: Columns2 },
  { to: '/memory', label: 'Memory', icon: Database },
  { to: '/results', label: 'Results', icon: BarChart3 },
  { to: '/glossary', label: 'Glossary', icon: BookOpenText },
]

function ThemeToggle() {
  const { theme, setTheme } = useTheme()
  const next = theme === 'light' ? 'dark' : theme === 'dark' ? 'system' : 'light'
  const Icon = theme === 'light' ? Sun : theme === 'dark' ? Moon : Monitor
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button variant="ghost" size="icon" onClick={() => setTheme(next)} aria-label={`Theme: ${theme}. Switch to ${next}`}>
          <Icon />
        </Button>
      </TooltipTrigger>
      <TooltipContent>Theme: {theme}</TooltipContent>
    </Tooltip>
  )
}

export function PresentToggle({ className, label = true }: { className?: string; label?: boolean }) {
  const { present, setPresent } = usePresent()
  return (
    <Button variant={present ? 'default' : 'outline'} size="sm" className={className} onClick={() => setPresent(!present)} aria-pressed={present}>
      <Presentation /> {label && (present ? 'Exit presentation' : 'Presentation mode')}
    </Button>
  )
}

function Brand() {
  return (
    <div className="flex items-center gap-2">
      <div className="grid size-8 place-items-center rounded-lg bg-primary text-primary-foreground">
        <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden>
          <path d="M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3" strokeLinecap="round" />
          <path d="M18 3v4h-4M6 21v-4h4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>
      <div className="leading-tight">
        <div className="text-sm font-semibold">Failure-Aware Agent</div>
        <div className="text-[11px] text-muted-foreground">fixes broken project setups</div>
      </div>
    </div>
  )
}

export function Layout() {
  const loc = useLocation()
  const { present, setPresent } = usePresent()
  const intro = useIntro()
  return (
    <div className="flex min-h-dvh bg-background">
      {/* Desktop sidebar: sticky and full height in a flex row, so it never moves with long pages. */}
      {!present && (
        <div className="hidden min-h-dvh w-56 shrink-0 self-stretch border-r bg-sidebar md:block" data-sidebar-column>
        <aside className="sticky top-0 z-20 flex h-dvh flex-col overflow-y-auto px-3 py-4">
          <Brand />
          <nav className="mt-6 space-y-0.5" aria-label="Main">
            {NAV.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  cn(
                    'relative flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors hover:bg-sidebar-accent',
                    isActive ? 'font-medium text-foreground' : 'text-muted-foreground',
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <motion.span layoutId="nav-pill" className="absolute inset-0 rounded-lg bg-sidebar-accent" transition={{ type: 'spring', stiffness: 500, damping: 35 }} />
                    )}
                    <Icon className="relative size-4" aria-hidden />
                    <span className="relative">{label}</span>
                  </>
                )}
              </NavLink>
            ))}
          </nav>
          <div className="mt-6 space-y-1.5">
            <PresentToggle className="w-full justify-start" />
            <Button variant="ghost" size="sm" className="w-full justify-start text-muted-foreground" onClick={intro.show}>
              <Sparkles /> Show the intro again
            </Button>
          </div>
          <div className="mt-auto flex items-center justify-between px-1 pt-4">
            <span className="text-[11px] text-muted-foreground">data: results/main</span>
            <ThemeToggle />
          </div>
        </aside>
        </div>
      )}
      <div className="min-w-0 flex-1">
        {/* mobile top bar */}
        {!present && (
          <header className="sticky top-0 z-20 border-b bg-background/85 backdrop-blur md:hidden">
            <div className="flex items-center justify-between gap-2 px-4 py-2.5">
              <Brand />
              <div className="flex items-center">
                <Button variant="ghost" size="icon" onClick={() => setPresent(true)} aria-label="Presentation mode">
                  <Presentation />
                </Button>
                <ThemeToggle />
              </div>
            </div>
            <nav className="flex gap-1 overflow-x-auto px-3 pb-2" aria-label="Main">
              {NAV.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === '/'}
                  className={({ isActive }) =>
                    cn('flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1 text-xs', isActive ? 'border-foreground bg-foreground text-background' : 'text-muted-foreground')
                  }
                >
                  <Icon className="size-3.5" aria-hidden />
                  {label}
                </NavLink>
              ))}
            </nav>
          </header>
        )}
        {present && (
          <div className="fixed right-3 top-3 z-40 flex gap-1.5">
            <ThemeToggle />
            <Button size="sm" variant="secondary" onClick={() => setPresent(false)} aria-label="Exit presentation mode">
              <X /> Exit presentation (Esc)
            </Button>
          </div>
        )}
        <main>
          <AnimatePresence mode="wait">
            <motion.div
              key={loc.pathname}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.18 }}
              className={cn('mx-auto px-4 py-6 md:px-8', present ? 'max-w-[1700px] pt-14' : 'max-w-[1400px]')}
            >
              <Outlet />
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
      <Intro open={intro.open} onClose={intro.close} />
    </div>
  )
}

export function PageHeader({
  title,
  description,
  children,
  help,
}: {
  title: string
  description?: React.ReactNode
  children?: React.ReactNode
  help?: React.ReactNode[]
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 max-w-3xl text-sm text-muted-foreground">{description}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {children}
        {help && <HelpButton title={title} lines={help} />}
      </div>
    </div>
  )
}

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="grid place-items-center py-24 text-sm text-muted-foreground">
      <motion.div animate={{ opacity: [0.4, 1, 0.4] }} transition={{ duration: 1.4, repeat: Infinity }}>
        {label}
      </motion.div>
    </div>
  )
}

export function ErrorNote({ error }: { error: string }) {
  return <div className="rounded-lg border border-[var(--status-critical)] px-4 py-3 text-sm">Could not load: {error}</div>
}

