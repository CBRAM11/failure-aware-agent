// One plain-English sentence per replay step (presentation mode caption and the step list).
import type { Conflict, Lesson, Signature, Step } from './api'
import { FAMILY_LABEL } from './modes'

const q = (s?: string | null) => (s ? `‘${s}’` : 'it')

/** Shorten at a word boundary (never mid-word). A text the agent's log already cut ("…") loses its partial last word. */
export function clip(text: string, n = 140): string {
  // Code blocks are replaced by a short marker and runs of whitespace collapse, so captions stay one line of prose.
  let t = (text || '').replace(/```[\s\S]*?(```|$)/g, ' (code) ').replace(/\s+/g, ' ').trim()
  if (t.endsWith('…')) t = t.slice(0, -1).replace(/\s+\S*$/, '') + '…'
  if (t.length <= n) return t
  const cut = t.slice(0, n + 1)
  const sp = cut.lastIndexOf(' ')
  return (sp > n * 0.6 ? cut.slice(0, sp) : t.slice(0, n)).replace(/[\s,;:.\-–]+$/, '') + '…'
}

/** The error in plain words, from the error text and its signature. */
export function plainError(text: string, sig?: Signature | null): string {
  const t = text || ''
  let m = t.match(/module '([^']+)' has no attribute '([^']+)'/)
  if (m) return `the package ${q(m[1])} has no ${q(m[2])} (it was removed, renamed, or something else is named ${q(m[1])})`
  m = t.match(/cannot import name '([^']+)' from '([^']+)'/)
  if (m) return `${q(m[1])} cannot be imported from the package ${q(m[2])} (it was removed or renamed)`
  m = t.match(/No module named '([^']+)'/)
  if (m) return `Python cannot find a package or folder called ${q(m[1])}`
  m = t.match(/No such file or directory: '([^']+)'/)
  if (m) return `a file the demo needs is missing: ${q(m[1])}`
  if (/ResolutionImpossible|conflicting dependencies|Cannot install/i.test(t)) return 'two pinned versions in requirements.txt cannot be installed together'
  if (/Requires-Python|requires a different Python/i.test(t)) return 'the pinned version only installs on an older Python'
  m = t.match(/No matching distribution found for ([^\s]+)/)
  if (m) return `pip cannot find a version of ${q(m[1])} that installs here`
  if (/expected output line\(s\) missing/.test(t)) return 'the demo ran, but did not print the expected results'
  if (sig?.error_type) return `the demo stopped with a ${sig.error_type}`
  return 'the demo did not run'
}

const FACT_TEXT: Record<string, (v: unknown, s: string, c?: Conflict) => string> = {
  subject_is_local: (v, s, c) =>
    v
      ? c?.local?.kind === 'folder'
        ? `this repo has a local folder ${c.local.path}`
        : `this repo has a local file ${c?.local?.path ?? `${s}.py`}`
      : `in this repo ${s} is not a local file or folder`,
  subject_is_installable: (v, s) => (v ? `${s} is a real installable package here` : `${s} is not an installable package here`),
  example_file_exists: (v) => (v ? 'this repo has an example file to copy' : 'this repo has no example file to copy'),
}

/** Why a lesson was blocked, in plain words. */
export function blockReason(l: Lesson, subject?: string | null): string {
  const c = l.conflicts?.[0]
  const s = subject || l.subject || 'the package'
  if (!c) return 'this repo differs from the one the lesson came from'
  return FACT_TEXT[c.fact]?.(c.task, s, c) ?? `${c.fact} is ${String(c.task)} here, not ${String(c.lesson)}`
}

function tool(call: string): string {
  const c = call.trim()
  let m = c.match(/^read_file\s+(.+)/)
  if (m) return `reads ${m[1]}`
  m = c.match(/^write_file\s+(\S+)/)
  if (m) return `edits ${m[1]}`
  m = c.match(/^rename_file\s+(\S+)\s*->\s*(\S+)/)
  if (m) return `renames ${m[1]} to ${m[2]}`
  m = c.match(/^list_versions\s+(\S+)/)
  if (m) return `looks up which versions of ${m[1]} exist`
  m = c.match(/^search_packages\s+(\S+)/)
  if (m) return `searches the package list for ${m[1]}`
  if (c.startsWith('list_files')) return 'lists the files in the repo'
  m = c.match(/^\$\s*(pip install.*)/)
  if (m) return `installs packages (${clip(m[1], 60)})`
  m = c.match(/^\$\s*(python\s+\S+\.py)/)
  if (m) return `runs ${m[1]} to see what happens`
  if (c.startsWith('$')) return `runs a command: ${clip(c.slice(1), 70)}`
  return clip(c, 90)
}

export function caption(step: Step | null, ctx: { subject?: string | null } = {}): string {
  if (!step) return 'Press play: the agent starts by checking whether the project works.'
  switch (step.kind) {
    case 'fail':
      return `Check ${step.check ?? ''} failed: ${plainError(step.text, step.signature)}.`
    case 'pass':
      return 'Check passed: the demo runs and prints the expected results.'
    case 'memory': {
      const r = step.retrieved ?? []
      const b = step.blocked ?? []
      const subj = ctx.subject ?? step.signature?.subject
      if (b.length) return `Lesson blocked: ${blockReason(b[0], subj)}${r.length ? `; ${r.length} other lesson reused` : ''}.`
      if (r.length) return `Memory: a past lesson (learned on ${r[0].source_task ?? 'an earlier task'}) matches this error type and is reused.`
      return /no cross-task/.test(step.text)
        ? 'Memory: this version keeps no lessons between tasks.'
        : 'Memory: no past lesson matches this error type.'
    }
    case 'probe':
      return 'Diagnosis: the agent peeks at the repo before deciding.'
    case 'diagnosis':
      return `Diagnosis: the cause looks like “${FAMILY_LABEL[step.category ?? ''] ?? step.category ?? 'unknown'}”.`
    case 'call':
    case 'exec':
      return `Fix: the agent ${tool(step.text)}.`
    case 'skip':
      return 'Fix: a repeated or blocked step is skipped.'
    case 'stored':
      return `Learn: a lesson is saved for next time: “${clip(step.text, 160)}”`
    case 'end':
      return /nothing to store/.test(step.text) ? 'Done. This version saves nothing for later tasks.' : 'Done. No new lesson was saved.'
    case 'reflect':
      return 'Reflects on what went wrong before trying again.'
    default:
      return clip(step.text, 160)
  }
}
