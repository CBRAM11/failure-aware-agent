// Mode identity: a fixed categorical slot per mode (never re-assigned when a filter hides others),
// using the validated palette in index.css (--series-1..8).
export const MODE_SLOT: Record<string, number> = {
  full: 1,
  diag_only: 2,
  full_noctx: 3,
  full_nolifecycle: 4,
  freetext: 5,
  reflexion: 6,
  none: 7,
  full_nosig: 8,
  success_only: 8,
}

export const MODE_LABEL: Record<string, string> = {
  full: 'full',
  diag_only: 'diag_only',
  full_noctx: 'full_noctx',
  full_nolifecycle: 'full_nolifecycle',
  full_nosig: 'full_nosig',
  success_only: 'success_only',
  freetext: 'freetext',
  reflexion: 'reflexion',
  none: 'none',
}

export const MODE_SHORT: Record<string, string> = {
  full: 'Our method: diagnosis + structured memory',
  diag_only: 'Diagnosis, no memory',
  full_noctx: 'Full without context check',
  full_nolifecycle: 'Full without confidence lifecycle',
  full_nosig: 'Structured lessons, text retrieval',
  success_only: 'Successful trajectories',
  freetext: 'Free-text lessons',
  reflexion: 'Within-task reflection',
  none: 'Plain retry',
}

export function modeColor(mode: string): string {
  return `var(--series-${MODE_SLOT[mode] ?? 8})`
}

export const SPLIT_INFO: Record<string, { label: string; blurb: string }> = {
  train: { label: 'Train', blurb: 'First examples of each failure family; lessons are learned here.' },
  near: { label: 'Near', blurb: 'Same failure kind, different package: lessons should transfer.' },
  trap: { label: 'Trap', blurb: 'Same error text, different cause: an old lesson would mislead.' },
  far: { label: 'Far', blurb: 'Harder variants and new combinations.' },
}

export const FAMILY_LABEL: Record<string, string> = {
  missing_dependency: 'Missing dependency',
  api_removed: 'API removed',
  dependency_conflict: 'Dependency conflict',
  python_version: 'Python version',
  missing_config: 'Missing config',
  missing_data: 'Missing data',
  local_shadowing: 'Local shadowing',
  local_import: 'Local import',
}

export const fmt = (x: number | null | undefined, d = 2) => (x == null || Number.isNaN(x) ? '–' : x.toFixed(d))
export const fmtK = (x: number | null | undefined) =>
  x == null ? '–' : x >= 1e6 ? `${(x / 1e6).toFixed(2)}M` : x >= 1e3 ? `${(x / 1e3).toFixed(1)}K` : `${Math.round(x)}`
export const signed = (x: number | null | undefined, d = 3) => (x == null ? '–' : `${x >= 0 ? '+' : '−'}${Math.abs(x).toFixed(d)}`)
