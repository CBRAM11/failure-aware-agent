// Plain-language labels with the technical term behind them. <Term k="..."> shows `label` with a
// dotted underline; hovering shows the technical term and the explanation. The Glossary page lists all.
export interface GlossaryEntry {
  label: string // what the UI says
  term: string // the technical term
  plain: string // one or two plain sentences
}

export const GLOSSARY: Record<string, GlossaryEntry> = {
  agent: {
    label: 'Agent',
    term: 'LLM agent',
    plain: 'A program that uses an AI language model to decide what to do next, step by step, and can run tools (read a file, edit it, run a command).',
  },
  task: {
    label: 'Task',
    term: 'benchmark task',
    plain: 'A small Python project whose setup is broken on purpose. The agent must make its demo script run and print the right results.',
  },
  success: {
    label: 'Tasks fixed',
    term: 'success rate',
    plain: 'The share of tasks where the agent got the demo to print the expected results within its attempt limit. 0.94 means 94 of every 100 tasks.',
  },
  retries: {
    label: 'Failed checks',
    term: 'retries',
    plain: 'How many times the fix had to be tried again: each failed check means the project still did not work and the agent tried another fix. Fewer is better.',
  },
  seed: {
    label: 'Run',
    term: 'seed',
    plain: 'The whole experiment was repeated three times (Run 1, 2, 3), each with the tasks in a different random order, to see how stable the results are.',
  },
  ci: {
    label: 'likely range',
    term: '95% confidence interval (bootstrap)',
    plain: 'The range the true value very likely lies in, given the luck of which tasks and runs we had. If two ranges overlap a lot, the difference may be luck.',
  },
  paired: {
    label: 'difference on the same tasks',
    term: 'paired Δ (paired bootstrap difference)',
    plain: 'Compares two versions task by task on the exact same task and run, then averages. More precise than comparing two overall averages.',
  },
  signature: {
    label: 'Error type',
    term: 'failure signature',
    plain: 'A short key that describes the error without the specific names, e.g. “module <pkg> has no attribute <name>”. Lessons are filed under it.',
  },
  ablation: {
    label: 'version with one part removed',
    term: 'ablation',
    plain: 'A copy of our agent with exactly one part switched off. If results drop, that part mattered.',
  },
  mode: {
    label: 'Version',
    term: 'mode (method / baseline)',
    plain: 'One way of running the agent: ours, a version with one part removed, or a simpler method from earlier research to compare against.',
  },
  lesson: {
    label: 'Lesson',
    term: 'structured failure lesson',
    plain: 'What the agent writes down after fixing a task: the error type, what the repo looked like, the root cause, the fix, and when NOT to use it.',
  },
  memory: {
    label: 'Memory',
    term: 'experience memory (lesson store)',
    plain: 'The saved lessons. It starts empty at the beginning of each run and grows as the agent works through the tasks.',
  },
  retrieved: {
    label: 'Lesson reused',
    term: 'retrieved lesson',
    plain: 'A past lesson filed under the same error type was found and shown to the agent as a likely fix.',
  },
  blocked: {
    label: 'Lesson blocked',
    term: 'blocked by the context check',
    plain: 'A past lesson matched the error, but a fact about this repo is different (e.g. here a local file has the package’s name), so it is shown as a warning instead.',
  },
  context: {
    label: 'Safety check',
    term: 'context check',
    plain: 'Before reusing a lesson, the agent compares the facts recorded with the lesson against this repo. If they contradict, the lesson is blocked.',
  },
  confidence: {
    label: 'Trust score',
    term: 'lesson confidence (lifecycle)',
    plain: 'Each lesson starts at 0.60. It goes up 0.15 when it helps and down 0.25 when it makes things worse. Below 0.30 it is retired and no longer used.',
  },
  retired: {
    label: 'Retired',
    term: 'retired lesson',
    plain: 'A lesson whose trust score fell below 0.30. It stays in the file but is never offered again.',
  },
  diagnosis: {
    label: 'Diagnosis',
    term: 'diagnose step',
    plain: 'Before trying a fix, the agent looks at the error (and may peek at files) and writes down the likely cause and the fix it will try.',
  },
  verify: {
    label: 'Check',
    term: 'verifier',
    plain: 'A fresh install of the project plus a run of the demo. It passes only if the demo prints “DEMO OK” and every expected result line. No AI is involved, so it cannot be fooled.',
  },
  family: {
    label: 'Failure type',
    term: 'failure family (ground-truth cause)',
    plain: 'The real reason a task is broken, e.g. a missing package or a function removed in a new version. We know it because the failures were put in on purpose.',
  },
  split: {
    label: 'Task group',
    term: 'split (train / near / trap / far)',
    plain: 'First time (a new kind of failure), Similar (same kind, different package), Trap (same error message, different cause) and Harder (same cause, looks different).',
  },
  firstSeen: {
    label: 'First time vs. seen before',
    term: 'first encounter vs. seen-before',
    plain: 'Whether a task of the same failure type came earlier in that run. Memory can only help on “seen before” tasks.',
  },
  curve: {
    label: 'Progress over the task list',
    term: 'learning curve (cumulative success)',
    plain: 'The share of tasks fixed so far, after each position in the task order. A rising line means the agent gets better as it goes.',
  },
  tokens: {
    label: 'AI text used',
    term: 'tokens',
    plain: 'Language models are billed by the amount of text read and written, counted in tokens (about ¾ of a word each).',
  },
  llm: {
    label: 'AI model',
    term: 'LLM (large language model)',
    plain: 'The AI that reads the error and proposes the next step. The experiment used gpt-oss-120b through the Groq service.',
  },
  sandbox: {
    label: 'Sandbox',
    term: 'sandbox (repo copy + virtual environment)',
    plain: 'A throw-away copy of the project with its own Python installation. The agent can only run python / pip there and only read or write files inside it.',
  },
  trap: {
    label: 'Trap task',
    term: 'trap split',
    plain: 'A task whose error message looks exactly like an earlier one, but the cause is different. Reusing the old lesson would make things worse.',
  },
  reflexion: {
    label: 'Reflects within a task',
    term: 'Reflexion (baseline)',
    plain: 'A well-known earlier method: after a failed attempt the agent writes a short reflection and reads it on the next attempt, but forgets it after the task.',
  },
  replay: {
    label: 'Replay',
    term: 'recorded run',
    plain: 'Plays back exactly what the agent did during the experiment, step by step. Free and instant.',
  },
  live: {
    label: 'Live',
    term: 'live run (Server-Sent Events)',
    plain: 'Runs the real agent now and shows each step as it happens. Uses the AI service (costs tokens), unless you pick the offline scripted model.',
  },
  scripted: {
    label: 'Practice mode (fake AI, no cost)',
    term: 'scripted fake LLM',
    plain: 'A rule-based stand-in for the AI, for testing without an API key. Its results are NOT real results.',
  },
  custom: {
    label: 'New broken repo',
    term: 'custom task (not in the evaluation)',
    plain: 'A task you build here from the same fake package universe. Its expected output comes from a reference fix. It is never counted in the results.',
  },
}

export const term = (k: string) => GLOSSARY[k]?.label ?? k
