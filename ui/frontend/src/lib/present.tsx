import { createContext, useContext, useEffect, useState } from 'react'

// Presentation mode: larger text (root font size), no sidebar, replays autoplay at a calm speed and show
// a big plain-English caption for every step. Remembered in localStorage so it survives switching
// screens; toggled from the sidebar or the Live Run header, Esc leaves it.
const Ctx = createContext<{ present: boolean; setPresent: (v: boolean) => void }>({ present: false, setPresent: () => {} })

const read = (k: string) => {
  try {
    return localStorage.getItem(k)
  } catch {
    return null
  }
}
export const write = (k: string, v: string) => {
  try {
    localStorage.setItem(k, v)
  } catch {
    /* storage blocked: the setting just isn't remembered */
  }
}
export const store = { read, write }

export function PresentProvider({ children }: { children: React.ReactNode }) {
  const [present, setPresentState] = useState(() => read('faa-present') === '1')
  const setPresent = (v: boolean) => {
    setPresentState(v)
    write('faa-present', v ? '1' : '0')
  }
  useEffect(() => {
    document.documentElement.classList.toggle('present', present)
  }, [present])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement
      if (el.closest('input, textarea, select, [contenteditable="true"], [role="combobox"]')) return
      if (e.key === 'Escape' && present) setPresent(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })
  return <Ctx.Provider value={{ present, setPresent }}>{children}</Ctx.Provider>
}

export const usePresent = () => useContext(Ctx)
