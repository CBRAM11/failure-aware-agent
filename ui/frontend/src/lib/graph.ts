import type { NodeId } from './api'

// What each graph node does, shown when a node is clicked (Overview) and as tooltips elsewhere.
export const NODE_DOCS: Record<NodeId, { title: string; short: string; body: string[]; file: string }> = {
  verify: {
    title: 'Verify',
    short: 'Run the demo in a fresh environment',
    body: [
      'Resets the sandbox venv to its baseline (packages installed by hand never count), installs requirements.txt and runs the demo.',
      'Pass = the demo prints DEMO OK and every expected output line. Exiting 0 is not enough, so rewriting the demo cannot fool it.',
      'On a failure it extracts a failure signature (error type + pattern + subject) and scores the lessons used in the attempt that just ended: helped, harmed or neutral.',
    ],
    file: 'faa/agent.py · verify()',
  },
  diagnose: {
    title: 'Diagnose',
    short: 'Retrieve lessons, then find the root cause',
    body: [
      'Computes repo facts for the signature (is the subject a local file? is it an installable package?) and retrieves lessons whose signature matches.',
      'Context check: a matching lesson whose recorded facts contradict this repo is BLOCKED and shown as a warning instead of a fix.',
      'Then one optional read-only probe and a structured diagnosis: category, hypothesis, proposed fix, and which lessons to use or reject.',
      'Modes without a diagnose step (none, freetext, reflexion) only do the retrieval here.',
    ],
    file: 'faa/agent.py · diagnose()',
  },
  act: {
    title: 'Act',
    short: 'The LLM proposes the next tool call',
    body: [
      'Gets the error, the diagnosis, the lessons to apply (and the blocked ones as warnings), and what was already tried.',
      'Has separate caps for read-only calls (6) and change steps (6) per attempt; read tools are hidden once their cap is hit.',
    ],
    file: 'faa/agent.py · act()',
  },
  tools: {
    title: 'Tools',
    short: 'Execute the call in the sandbox',
    body: [
      'list_files, read_file, write_file, rename_file, list_versions, search_packages and run_command (python / pip only, offline wheelhouse).',
      'Destructive or shell-chained commands are refused. The result goes back to Act.',
    ],
    file: 'faa/tools.py · faa/sandbox.py',
  },
  reflect: {
    title: 'Reflect',
    short: 'Reflexion baseline only',
    body: ['After a failed check the reflexion baseline writes a short reflection that is shown in the next attempt. It keeps nothing across tasks.'],
    file: 'faa/agent.py · reflect()',
  },
  learn: {
    title: 'Learn',
    short: 'Store a lesson after the task',
    body: [
      'After a success, each resolved failure becomes a structured lesson: signature + repo facts, root cause, fix (rule + concrete example), applies when / NOT when.',
      'The learn prompt sees the real diff and the commands that were run. A failed task gives every lesson it used one extra "harmed".',
    ],
    file: 'faa/agent.py · learn()',
  },
  memory: {
    title: 'Memory',
    short: 'Lessons with confidence',
    body: [
      'A JSON store of lessons per (mode, seed), starting empty for each seed and kept across the task sequence.',
      'Lifecycle: helped +0.15, harmed −0.25, retired below 0.30 (initial 0.60). full_nolifecycle never changes confidence.',
    ],
    file: 'faa/memory.py · LessonStore',
  },
}

export const NO_MEMORY_MODES = new Set(['none', 'reflexion', 'diag_only'])
export const DIAGNOSE_MODES = new Set(['full', 'full_nolifecycle', 'full_nosig', 'full_noctx', 'diag_only'])
