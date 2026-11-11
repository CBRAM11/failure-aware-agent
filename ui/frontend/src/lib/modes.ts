// Mode identity. Our agent (full) is blue, diagnosis-only is orange, every other mode is a distinct shade
// of gray (index.css --mode-*). Green and red are reserved for lesson status, never used for a mode.
// A mode keeps its color whatever a filter hides (color follows the entity, never its rank).
export const MODE_COLOR_VAR: Record<string, string> = {
  full: '--mode-full',
  diag_only: '--mode-diag',
  full_noctx: '--mode-g1',
  full_nolifecycle: '--mode-g2',
  full_nosig: '--mode-g3',
  success_only: '--mode-g4',
  freetext: '--mode-g3',
  reflexion: '--mode-g4',
  none: '--mode-g5',
}

export function modeColor(mode: string): string {
  return `var(${MODE_COLOR_VAR[mode] ?? '--mode-g3'})`
}

export const HIGHLIGHT_MODES = new Set(['full', 'diag_only'])

/** Friendly names (the code name is shown small underneath, see <ModeName>). */
export const MODE_NAME: Record<string, string> = {
  full: 'Our agent (diagnosis + memory)',
  diag_only: 'Diagnosis only, no memory',
  full_noctx: 'Our agent without the safety check',
  full_nolifecycle: 'Our agent without confidence scoring',
  full_nosig: 'Our agent with text-search memory',
  success_only: 'Remembers successful fixes only',
  freetext: 'Simple notes memory',
  reflexion: 'Reflects within a task only',
  none: 'Just retries',
}

/** Short names for tight chart axes (the full name is in the tooltip and table). */
export const MODE_SHORTNAME: Record<string, string> = {
  full: 'Our agent',
  diag_only: 'Diagnosis only',
  full_noctx: 'No safety check',
  full_nolifecycle: 'No confidence scoring',
  full_nosig: 'Text-search memory',
  success_only: 'Successful fixes only',
  freetext: 'Simple notes',
  reflexion: 'Reflects in task',
  none: 'Just retries',
}

/** One plain sentence per mode: what it does. */
export const MODE_SHORT: Record<string, string> = {
  full: 'Works out the cause of each error first, and remembers lessons from earlier tasks (with a safety check).',
  diag_only: 'Works out the cause of each error first, but remembers nothing between tasks.',
  full_noctx: 'Our agent with the safety check switched off: an old lesson is always reused, even if this repo is different.',
  full_nolifecycle: 'Our agent, but lessons never gain or lose trust, so bad lessons are never dropped.',
  full_nosig: 'Our agent, but lessons are found by text similarity instead of by error type, with no safety check.',
  success_only: 'Remembers the steps of earlier successful fixes.',
  freetext: 'Writes short free-text notes after each task and reads them later.',
  reflexion: 'Thinks about what went wrong after a failed attempt, but forgets everything between tasks.',
  none: 'Tries a fix, checks, and tries again. No diagnosis, no memory.',
}

/** Which part is removed, for the "versions with one part removed" (ablations). */
export const MODE_KIND: Record<string, 'ours' | 'removed' | 'baseline'> = {
  full: 'ours',
  diag_only: 'removed',
  full_noctx: 'removed',
  full_nolifecycle: 'removed',
  full_nosig: 'removed',
  success_only: 'baseline',
  freetext: 'baseline',
  reflexion: 'baseline',
  none: 'baseline',
}

export const SPLIT_INFO: Record<string, { label: string; blurb: string }> = {
  train: { label: 'First time', blurb: 'The first task of each kind of failure: lessons are learned here.' },
  near: { label: 'Similar', blurb: 'Same kind of failure, different package: an old lesson should help.' },
  trap: { label: 'Trap', blurb: 'Same error message, different cause: reusing the old lesson would be wrong.' },
  far: { label: 'Harder', blurb: 'Same cause, but it looks different (new error, new fix direction).' },
  custom: { label: 'Your new tasks', blurb: 'Built here in the UI. Not part of the evaluation.' },
}

export const FAMILY_LABEL: Record<string, string> = {
  missing_dependency: 'Missing package',
  api_removed: 'Function removed',
  dependency_conflict: 'Version conflict',
  python_version: 'Needs old Python',
  missing_config: 'Missing config file',
  missing_data: 'Missing data file',
  local_shadowing: 'Local file hides package',
  local_import: 'Local folder not found',
}

export const FAMILY_ORDER = [
  'missing_dependency',
  'api_removed',
  'missing_config',
  'dependency_conflict',
  'python_version',
  'local_shadowing',
  'local_import',
  'missing_data',
]

/** Failure types (families) have their own colors (Memory Explorer lines and filter chips). */
export function familyColor(f: string): string {
  const i = FAMILY_ORDER.indexOf(f)
  return `var(--family-${i < 0 ? 8 : i + 1})`
}

export const runLabel = (seed: number) => `Run ${seed + 1}`

export const fmt = (x: number | null | undefined, d = 2) => (x == null || Number.isNaN(x) ? '–' : x.toFixed(d))
export const pct = (x: number | null | undefined) => (x == null || Number.isNaN(x) ? '–' : `${Math.round(x * 100)}%`)
export const fmtK = (x: number | null | undefined) =>
  x == null ? '–' : x >= 1e6 ? `${(x / 1e6).toFixed(2)}M` : x >= 1e3 ? `${(x / 1e3).toFixed(1)}K` : `${Math.round(x)}`
export const signed = (x: number | null | undefined, d = 3) => (x == null ? '–' : `${x >= 0 ? '+' : '−'}${Math.abs(x).toFixed(d)}`)
/** Signed percentage points, e.g. +13 pts. */
export const pts = (x: number | null | undefined) => (x == null ? '–' : `${x >= 0 ? '+' : '−'}${Math.abs(Math.round(x * 100))} pts`)

/** How a mode reads inside a sentence (takeaways). */
export const MODE_PHRASE: Record<string, string> = {
  full: 'our agent',
  diag_only: 'diagnosis-only',
  full_noctx: 'the version without the safety check',
  full_nolifecycle: 'the version without confidence scoring',
  full_nosig: 'the text-search version',
  success_only: 'success-only memory',
  freetext: 'simple notes memory',
  reflexion: 'reflecting within a task',
  none: 'just retrying',
}
export const phrase = (m: string) => MODE_PHRASE[m] ?? m
export const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
