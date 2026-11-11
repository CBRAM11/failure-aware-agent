import { AnimatePresence, motion } from 'framer-motion'
import { BarChart3, Columns2, Database, LayoutDashboard, Monitor, Moon, PlayCircle, Sun } from 'lucide-react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useTheme } from '@/lib/theme'
import { cn } from '@/lib/utils'

const NAV = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/run', label: 'Live Run', icon: PlayCircle },
  { to: '/compare', label: 'Compare', icon: Columns2 },
  { to: '/memory', label: 'Memory', icon: Database },
  { to: '/results', label: 'Results', icon: BarChart3 },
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
        <div className="text-[11px] text-muted-foreground">self-learning setup agent</div>
      </div>
    </div>
  )
}

export function Layout() {
  const loc = useLocation()
  return (
    <div className="min-h-dvh bg-background">
      {/* desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-56 flex-col border-r bg-sidebar px-3 py-4 md:flex">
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
        <div className="mt-auto flex items-center justify-between px-1">
          <span className="text-[11px] text-muted-foreground">results/main</span>
          <ThemeToggle />
        </div>
      </aside>
      {/* mobile top bar */}
      <header className="sticky top-0 z-20 border-b bg-background/85 backdrop-blur md:hidden">
        <div className="flex items-center justify-between px-4 py-2.5">
          <Brand />
          <ThemeToggle />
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
      <main className="md:pl-56">
        <AnimatePresence mode="wait">
          <motion.div
            key={loc.pathname}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.18 }}
            className="mx-auto max-w-[1400px] px-4 py-6 md:px-8"
          >
            <Outlet />
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  )
}

export function PageHeader({ title, description, children }: { title: string; description?: string; children?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 max-w-3xl text-sm text-muted-foreground">{description}</p>}
      </div>
      {children}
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
