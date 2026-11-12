# Failure-Aware Self-Learning Agent

An agent that sets up and runs research code, and **remembers why past setups failed**,
so the next repo with the same kind of problem gets fixed faster. It also knows when an old
lesson does **not** apply.

> Agentic AI course project. Built with LangGraph + Gemini/Groq (free tiers).

## The idea in one picture

```
START → verify ─pass / out of attempts→ learn → END
          │ fail
          ▼
       diagnose ──→ act ⇄ tools ──(agent says "done")──→ verify
          ▲
   Experience Memory (structured failure lessons)
```

| Component | File | What it does |
|---|---|---|
| Verifier | `faa/agent.py` (verify) | Resets the venv to its **fresh state** (uninstalls everything not in the baseline `pip freeze`; rebuilds if anything else changed), installs `requirements.txt` and runs the demo; passes only if it prints `DEMO OK` **and** every line in the task's `expected_output` (the real computed results). No LLM, and packages the agent installed by hand are thrown away, so it can't be fooled. Scores lessons used in the last attempt as helped or harmed. |
| Diagnose | `faa/agent.py` (diagnose) | Failure signature → retrieve lessons → **block lessons whose context contradicts this repo** → LLM classifies the cause (may probe read-only). |
| Planner/Executor | `faa/agent.py` (act, tools) | LLM applies a fix with sandboxed tools. |
| Learn | `faa/agent.py` (learn) | After a verified success, each failure→fix episode becomes a lesson. |
| Failure signatures | `faa/signature.py` | Turns logs into keys like `AttributeError: module <pkg> has no attribute <name>`, plus context facts (is the subject a local file? installable?). |
| Experience Memory | `faa/memory.py` | Structured lessons with confidence; +0.15 when helpful, −0.25 when harmful, retired below 0.3. Also implements all baselines. Scoring per attempt: *helped* only if the check then passed; *harmed* if the same failure remains after repo changes; *neutral* otherwise (failure changed, or no repo change). A task that ends in failure gives each lesson it used one extra *harmed*. |
| Sandbox | `faa/sandbox.py` | Fresh repo copy + venv per task; only `python`/`pip` commands; offline pip. |

## The benchmark

`benchmark/` contains a small **offline package universe** (20 fake packages packed as real wheels)
and **32 task repos**: 16 originals (t01–t16) and one variant of each (t17–t32, same family and split,
built on a second package family and new file names). Each repo's demo fails for one known reason:

| Split | Tasks | What it tests |
|---|---|---|
| train | t01–t05, t17–t21 | First time meeting: missing dependency, API removed, missing config, version conflict, old-Python-only package |
| near | t06, t07, t09–t11, t22, t23, t25–t27 | Same kind of failure, different package/file |
| trap | t08, t12, t24, t28 | **Same error message, different cause** (a local `tabula.py` / `framekit.py` shadows the package; a "missing module" is actually a local folder). Reusing the old lesson would be wrong. |
| far | t13–t16, t29–t32 | Same root cause but it looks different (ImportError instead of AttributeError; import name ≠ package name; conflict fixed by *upgrading*; data must be generated instead of copied) |

Because the failures are injected on purpose, the experiment is controlled and repeatable, and pip
still produces its real error messages.

## Setup (Windows, macOS or Linux)

```bash
cd failure-aware-agent
python -m venv .venv
# Windows:  .venv\Scripts\activate       macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
python benchmark/build_benchmark.py      # builds wheels + task repos
python -m pytest -q                      # 35 tests, no API key needed
```

Get a free key (Gemini: https://aistudio.google.com/apikey or Groq: https://console.groq.com/keys),
copy `.env.example` to `.env` and paste it in.

## Running

```bash
# 1. Offline smoke test, no key (rule-based fake LLM; NOT real results)
python run_experiment.py --llm scripted --modes full

# 2. Real agent on a few tasks
python run_experiment.py --llm gemini --modes full --tasks t01 t02 t06 t08

# 3. The full experiment
python run_experiment.py --llm gemini --modes none reflexion success_only freetext full full_nolifecycle full_nosig full_noctx diag_only --seeds 3 --run main
python analyze.py results/main            # tables with 95% bootstrap CIs, trap + lesson + cost summaries, figures

# 4. A run stopped by a daily free-tier quota: continue it on another day
python run_experiment.py --llm groq --modes full --resume --run <run name>
```

Memory files (`results/<run>/memory_<mode>_seed<k>.json`) are human-readable. Open one to see
what the agent learned.

**Free-tier note:** a full run makes a few hundred LLM calls. The client waits between calls
(`FAA_MIN_INTERVAL`) and backs off on rate limits, so it is slow but free. If a default model
name is retired, set `FAA_MODEL` in `.env`.

## Web UI

A browser front end for the results and the agent (`ui/`): FastAPI backend + React/Vite/TypeScript/Tailwind/shadcn
frontend. It only **reads** `results/` and calls existing functions (`analyze.py` statistics, `faa.agent.build_agent`
for live runs); it never changes agent code or writes results.

```powershell
.\start_ui.ps1            # installs what is missing, builds the frontend, opens http://127.0.0.1:8000
.\start_ui.ps1 -Dev       # frontend with hot reload on http://localhost:5173 (API proxied to :8000)
```

Needs Node.js (LTS) for the frontend; the script installs FastAPI/uvicorn into `.venv` and the npm packages on
first start.

The UI is written for readers with no AI or programming background (a grader or classmate): plain-language
labels everywhere with the technical term on hover (e.g. "failed checks" = retries, "Run 1/2/3" = seed,
"likely range" = 95% CI), friendly version names with the code name underneath, a one-sentence takeaway above
every chart and panel, a "What am I looking at?" button on each screen, a Glossary page, and a skippable
3-step intro on the first visit. Colors: our agent (`full`) is blue, `diag_only` orange, every other version a
shade of gray; green/red are used only for lesson status (reused or correctly blocked / wrong lesson applied).

| Screen | What it shows |
|---|---|
| **Overview** | The headline finding, headline numbers, the clickable agent diagram, the tested versions with the paired-difference chart, and collapsible key findings from `SUMMARY.md`. |
| **Live Run** | Pick a task (cards by group) and a version. **Replay** steps through the recorded run; **Live** runs the real agent now (Server-Sent Events); the AI model defaults to Groq (gpt-oss-120b, as in the experiment), and "Practice mode (fake AI, no cost)" uses the offline scripted stand-in, whose runs are not real results. The diagram animates, a plain-English caption explains every step, and panels show the error, lessons reused (green) or blocked (red, with the fact that differed), each fix attempt's diff, and pass/fail. **Guided story** is chosen from the recorded data (`/api/story`): part 1 is a task that is the first of its failure type in that run, whose first diagnosis matches the true type, and that saves one lesson; part 2 a later task of the same type that reuses the lesson; part 3 a trap task in the same run that blocks it (currently Run 1: t01 → t17 → t28). **Build a new broken repo**: pick a failure type and a package from the fake package universe; the backend writes the repo, checks that it fails, applies a reference fix to record the expected output, saves it under `benchmark/custom/` (gitignored) and you run it live. These tasks are never part of the evaluation. |
| **Compare** | The same task and run replayed side by side for two versions on one clock, synced by check or by step. |
| **Memory Explorer** | Lesson cards per version and run, each lesson's trust score across the task order (lines colored by failure type, matching the filter chips), and every blocked-lesson event. |
| **Results** | Sorted dot + likely-range chart of tasks fixed per version (per-group toggle), paired differences vs. any reference version, first time vs. seen before, trap outcomes, cost per task, and progress over the task list; every chart has a table view. |
| **Glossary** | Every term in plain language with its technical name, plus what each version and task group is. |

**Presentation mode** (sidebar button, Esc to leave): larger text, no sidebar, replays autoplay at a calm speed with
a large caption for each step.

Backend endpoints (`ui/backend/app.py`, all take `?run=<name>`, default `main`): `/api/tasks`, `/api/modes`,
`/api/overview`, `/api/stats`, `/api/results/{mode}/{seed}`, `/api/orders`, `/api/memory/{mode}/{seed}`,
`/api/replay/{mode}/{seed}/{task}`, `/api/summary`, `GET /api/custom/options`, `GET/POST /api/custom` (new broken repos),
and `POST /api/live` + `GET /api/live/{id}/stream` (SSE).
Browser check of all screens (desktop and mobile, no console errors): `pip install playwright`, start the UI, then
`python ui/check_ui.py [--theme light] [--shots DIR] [--live] [--custom]` (uses the installed Edge or Chrome).
Screenshots of every screen in both themes are in `ui/screenshots/`.

## Modes (baselines and ablations)

| Mode | Cross-task memory | Diagnosis step | Retrieval |
|---|---|---|---|
| `none` | – | – | – |
| `reflexion` | – (reflections within a task only) | – | – |
| `success_only` | successful fix steps | – | task similarity |
| `freetext` | free-text lessons | – | text similarity |
| **`full`** | **structured failure lessons** | **yes** | **signature + context check** |
| `full_nolifecycle` | structured | yes | signature + context, confidence never changes |
| `full_nosig` | structured | yes | text similarity, no context check |
| `full_noctx` | structured | yes | signature, context check off (nothing blocked) |
| `diag_only` | none | yes | – (diagnose step only, no memory) |

## Metrics

Success rate, retries (failed checks), tool calls, LLM calls, tokens (printed per task), time, diagnosis accuracy
(first diagnosis vs. ground-truth family) and **harmful-lesson rate** (tasks where a retrieved
lesson made things worse). Each result also records `code_fix` (the task's net change edited Python
code, e.g. a `sys.path` fix; renames don't count) and `modified_demo` (did the agent edit, rename or
delete the demo file?). Neither counts as cheating: the expected-output check already requires the
real computed results. Report means over seeds, per split.

Each seed sees its own shuffled task order (splits stay train → near/trap → far; the same seed gives the
same order in every mode), logged in `results/<run>/order_<mode>_seed<k>.json`. `analyze.py` reports 95%
bootstrap confidence intervals, a trap analysis (wrong lesson applied vs. blocked), lesson confidence
changes and cost per task (`--price-in/--price-out` for $).

## Project structure

```
faa/            agent code (signature, memory, sandbox, tools, llm, prompts, agent)
benchmark/      package universe, task definitions, builder
tests/          unit + end-to-end tests
ui/backend/     FastAPI backend of the web UI (read-only data, replay, live SSE)
ui/frontend/    React + Vite + TypeScript frontend
run_experiment.py, analyze.py, start_ui.ps1
```

## Roadmap

- [x] Milestone 1: agent loop, memory with lifecycle, sandbox, 16-task benchmark, baselines, analysis
- [x] Benchmark grown to 32 tasks (one variant per task); frozen as tag `v1-frozen`
- [ ] Milestone 2: run the real LLM, tune prompts, grow the benchmark to ~40 tasks (more variants per family)
- [ ] Milestone 3 (stretch): a handful of real GitHub ML repos inside Docker
- [ ] Final: results, figures, report
