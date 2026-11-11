import { AnimatePresence, motion } from 'framer-motion'
import { ArrowRight, Bot, FileWarning, MousePointerClick } from 'lucide-react'
import { Dialog as D } from 'radix-ui'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { store } from '@/lib/present'
import { cn } from '@/lib/utils'

const KEY = 'faa-intro-seen'

export function useIntro() {
  const [open, setOpen] = useState(() => store.read(KEY) !== '1')
  return {
    open,
    show: () => setOpen(true),
    close: () => {
      store.write(KEY, '1')
      setOpen(false)
    },
  }
}

const STEPS = [
  {
    icon: Bot,
    title: 'What the agent does',
    body: [
      'Researchers often share code that no longer installs or runs on someone else’s computer.',
      'This agent is an AI program that tries to fix such setups by itself: it reads the error, works out the cause, edits files, and checks again.',
      'After each fix it writes down a short lesson, so the next project with the same kind of problem goes faster. It also checks whether an old lesson really fits before reusing it.',
    ],
  },
  {
    icon: FileWarning,
    title: 'What a task is',
    body: [
      'A task is a tiny Python project that we broke on purpose, for example a missing package or a function that was removed in a newer version.',
      'The agent wins a task when the project’s demo runs and prints the right results. A strict automatic check decides this, not the AI.',
      'There are 32 tasks. Each version of the agent did all of them three times (Run 1, 2, 3).',
    ],
  },
  {
    icon: MousePointerClick,
    title: 'What to click first',
    body: [
      'Start with the Guided story: three short replays showing the agent learn a lesson, reuse it, and refuse it when it does not fit.',
      'Then look at Results for the numbers. Every chart has a one-line takeaway above it, and any dotted-underlined word explains itself when you hover it.',
      'The (?) button on each screen explains what you are looking at, and the Glossary lists every term.',
    ],
  },
]

export function Intro({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [i, setI] = useState(0)
  const nav = useNavigate()
  const s = STEPS[i]
  const last = i === STEPS.length - 1
  const close = () => {
    onClose()
    setI(0)
  }
  return (
    <D.Root open={open} onOpenChange={(o) => !o && close()}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[2px] data-[state=open]:animate-in data-[state=open]:fade-in-0" />
        <D.Content
          className="fixed left-1/2 top-1/2 z-50 w-[min(560px,calc(100vw-32px))] -translate-x-1/2 -translate-y-1/2 rounded-2xl border bg-card p-6 shadow-xl data-[state=open]:animate-in data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95"
          aria-describedby={undefined}
        >
          <div className="mb-4 flex items-center gap-1.5" aria-hidden>
            {STEPS.map((_, k) => (
              <span key={k} className={cn('h-1 flex-1 rounded-full transition-colors', k <= i ? 'bg-[var(--node-glow)]' : 'bg-muted')} />
            ))}
          </div>
          <AnimatePresence mode="wait">
            <motion.div key={i} initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -12 }} transition={{ duration: 0.18 }}>
              <div className="flex items-center gap-3">
                <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-muted">
                  <s.icon className="size-5" aria-hidden />
                </div>
                <div>
                  <div className="text-xs text-muted-foreground">
                    Step {i + 1} of {STEPS.length}
                  </div>
                  <D.Title className="text-lg font-semibold">{s.title}</D.Title>
                </div>
              </div>
              <div className="mt-4 space-y-2.5 text-sm leading-relaxed">
                {s.body.map((p, k) => (
                  <p key={k}>{p}</p>
                ))}
              </div>
            </motion.div>
          </AnimatePresence>
          <div className="mt-6 flex flex-wrap items-center gap-2">
            <Button variant="ghost" onClick={close}>
              Skip intro
            </Button>
            <div className="ml-auto flex gap-2">
              {i > 0 && (
                <Button variant="outline" onClick={() => setI(i - 1)}>
                  Back
                </Button>
              )}
              {last ? (
                <Button
                  onClick={() => {
                    close()
                    nav('/run?story=1')
                  }}
                >
                  Start the guided story <ArrowRight />
                </Button>
              ) : (
                <Button onClick={() => setI(i + 1)}>
                  Next <ArrowRight />
                </Button>
              )}
            </div>
          </div>
        </D.Content>
      </D.Portal>
    </D.Root>
  )
}
