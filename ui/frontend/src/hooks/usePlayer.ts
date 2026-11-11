import { useCallback, useEffect, useRef, useState } from 'react'

/** A step clock for replays: index into `total` steps, play/pause, speed (steps per second). */
export function usePlayer(total: number, opts: { speed?: number; autoplay?: boolean } = {}) {
  const [index, setIndex] = useState(-1)
  const [playing, setPlaying] = useState(!!opts.autoplay)
  const [speed, setSpeed] = useState(opts.speed ?? 2)
  const timer = useRef<number | null>(null)

  useEffect(() => {
    if (!playing) return
    if (index >= total - 1) {
      setPlaying(false)
      return
    }
    timer.current = window.setTimeout(() => setIndex((i) => Math.min(total - 1, i + 1)), 1000 / speed)
    return () => {
      if (timer.current) window.clearTimeout(timer.current)
    }
  }, [playing, index, total, speed])

  const reset = useCallback(() => {
    setIndex(-1)
    setPlaying(false)
  }, [])
  const toggle = useCallback(() => {
    setPlaying((p) => {
      if (!p && index >= total - 1) setIndex(-1)
      return !p
    })
  }, [index, total])

  return {
    index,
    setIndex: (i: number) => setIndex(Math.max(-1, Math.min(total - 1, i))),
    playing,
    setPlaying,
    toggle,
    speed,
    setSpeed,
    reset,
    stepForward: () => setIndex((i) => Math.min(total - 1, i + 1)),
    stepBack: () => setIndex((i) => Math.max(-1, i - 1)),
    end: () => {
      setIndex(total - 1)
      setPlaying(false)
    },
  }
}
