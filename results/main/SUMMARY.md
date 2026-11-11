# Main experiment: summary (complete: 6 modes × 3 seeds, 576 tasks)

- **Code:** the five original modes ran on tag `v1.1.1` (commit `5d10691`). `full_noctx` ran on tag `v1.2` (commit `d2d26c8`).
  v1.2 only adds the `full_noctx` mode and two analysis sections. A scripted smoke run of all seven pre-existing modes, before and
  after the change, gave identical results; the only difference was the order of two log lines in `full_nosig`, caused by random lesson IDs.
  LLM `groq:openai/gpt-oss-120b`, 32 tasks, 3 seeds. Each seed has its own shuffled task order, the same for every mode.
- **`full_noctx`** = `full` (signature retrieval, diagnosis, confidence lifecycle) with the **context check disabled**, so a
  retrieved lesson is never blocked.
- **Run:** `full`, `full_nolifecycle` and `none` ran 2026-11-10 12:10–14:28, in parallel. `reflexion` and `freetext` were stopped by
  Claude Code at about 15:12 for low system memory, then finished one at a time with `--resume` (done 2026-11-11 ~01:25).
  `full_noctx` ran 02:37–04:18 on 2026-11-11. **No Groq rate limits** (0 `RateLimitError`) and 0 tracebacks in any log.
- **Analysis:** `analyze.py results/main --price-in 0.15 --price-out 0.60`. Full output is in `analysis_all_rows.txt`; it now
  includes section 5 (paired comparison) and section 6 (first encounter vs. seen before). Figures: `results/main/*.png`.
  `analysis_seed0_only.txt` is the older seed-0-only output (five modes), kept for reference.

## Status

| Mode | Seed 0 | Seed 1 | Seed 2 | Tasks | crashed / aborted |
|---|---|---|---|---|---|
| `full` | 32 | 32 | 32 | 96/96 | 0 / 0 |
| `full_noctx` | 32 | 32 | 32 | 96/96 | 0 / 0 |
| `full_nolifecycle` | 32 | 32 | 32 | 96/96 | 0 / 0 |
| `reflexion` | 32 | 32 | 32 | 96/96 | 0 / 0 (resumed once after the memory stop) |
| `freetext` | 32 | 32 | 32 | 96/96 | 0 / 0 (resumed once after the memory stop) |
| `none` | 32 | 32 | 32 | 96/96 | 0 / 0 |

**Crashed or aborted tasks: none** (0 `crashed`, 0 `aborted` rows in all 576 results).

## 1. Success and retries per mode and split (mean [95% bootstrap CI])

| Mode | n | train | near | trap | far | **ALL success** | **ALL retries** |
|---|---|---|---|---|---|---|---|
| `full` | 96 | 1.00 [1.00,1.00] | 0.93 [0.83,1.00] | 1.00 [1.00,1.00] | 0.83 [0.67,0.96] | **0.94 [0.89,0.98]** | **1.45 [1.24,1.68]** |
| `full_noctx` | 96 | 0.93 [0.83,1.00] | 1.00 [1.00,1.00] | 1.00 [1.00,1.00] | 0.79 [0.62,0.92] | **0.93 [0.88,0.97]** | 1.48 [1.27,1.72] |
| `full_nolifecycle` | 96 | 0.93 [0.83,1.00] | 0.93 [0.83,1.00] | 1.00 [1.00,1.00] | 0.79 [0.62,0.92] | **0.91 [0.84,0.96]** | 1.50 [1.27,1.74] |
| `reflexion` | 96 | 0.77 [0.60,0.90] | 0.93 [0.83,1.00] | 0.83 [0.58,1.00] | 0.79 [0.62,0.96] | **0.83 [0.76,0.91]** | 2.04 [1.76,2.34] |
| `freetext` | 96 | 0.73 [0.57,0.87] | 0.83 [0.70,0.97] | 1.00 [1.00,1.00] | 0.88 [0.71,1.00] | **0.83 [0.76,0.90]** | 1.93 [1.62,2.23] |
| `none` | 96 | 0.73 [0.57,0.87] | 0.83 [0.70,0.97] | 0.92 [0.75,1.00] | 0.79 [0.62,0.96] | **0.80 [0.72,0.88]** | 2.15 [1.84,2.48] |

Retries per split:

| Mode | train | near | trap | far |
|---|---|---|---|---|
| `full` | 1.27 [1.03,1.57] | 1.47 [1.10,1.93] | 1.08 [1.00,1.25] | 1.83 [1.33,2.46] |
| `full_noctx` | 1.43 [1.13,1.83] | 1.33 [1.10,1.63] | 1.08 [1.00,1.25] | 1.92 [1.33,2.58] |
| `full_nolifecycle` | 1.43 [1.10,1.83] | 1.30 [1.00,1.70] | 1.08 [1.00,1.25] | 2.04 [1.46,2.71] |
| `reflexion` | 2.40 [1.83,2.97] | 1.73 [1.33,2.20] | 1.75 [1.00,2.67] | 2.12 [1.50,2.75] |
| `freetext` | 2.33 [1.73,2.93] | 1.97 [1.43,2.57] | 1.50 [1.08,1.92] | 1.58 [1.08,2.17] |
| `none` | 2.33 [1.73,3.00] | 2.20 [1.67,2.77] | 1.67 [1.08,2.33] | 2.08 [1.46,2.79] |

Success per seed: `full` 0.91 / 0.94 / 0.97 · `full_noctx` 0.91 / 0.94 / 0.94 · `full_nolifecycle` 0.91 / 0.94 / 0.88 ·
`reflexion` 0.81 / 0.84 / 0.84 · `freetext` 0.88 / 0.78 / 0.84 · `none` 0.75 / 0.75 / 0.91.

Failures (out of 96): `full` 6 (t15×2, t31×2, t06, t22), `full_noctx` 7 (t15×3, t04×2, t31×2, all `dependency_conflict`),
`full_nolifecycle` 9, `reflexion` 16, `freetext` 16, `none` 19. In every mode most failures are `dependency_conflict`.

Other columns: `diag_acc` is 0.97 for `full` and `full_noctx` and 0.94 for `full_nolifecycle`. It shows 0.00 for the modes
without a diagnose step only because it doesn't apply to them. `code_fix` is 0.07 / 0.12 / 0.09 for `full` / `full_noctx` /
`full_nolifecycle`, vs. 0.27 for all three modes without a diagnose step; it is mostly `sys.path` fixes in the local-import traps.

### Paired comparison: `full` minus each mode (same seed and task, 96 pairs; `analyze.py` section 5)

| `full` vs. | Δ success [95% CI] | Δ retries [95% CI] |
|---|---|---|
| `none` | **+0.135 [+0.062, +0.219]** | **−0.70 [−0.99, −0.41]** |
| `reflexion` | **+0.104 [+0.021, +0.188]** | **−0.59 [−0.90, −0.27]** |
| `freetext` | **+0.104 [+0.021, +0.188]** | **−0.48 [−0.81, −0.15]** |
| `full_nolifecycle` | +0.031 [−0.010, +0.073] | −0.05 [−0.20, +0.10] |
| `full_noctx` | +0.010 [−0.031, +0.052] | −0.03 [−0.18, +0.13] |

## 2. Trap tasks, highlighting `full` vs. `full_noctx`

| Mode | n | wrong lesson applied | wrong lesson blocked | right lesson reused | success | retries | tokens/task |
|---|---|---|---|---|---|---|---|
| **`full`** | 12 | **0.00** | **1.00** | 0.50 | **1.00** | 1.08 | 15,625 |
| **`full_noctx`** | 12 | **1.00** | **0.00** | 0.50 | **1.00** | 1.08 | 15,671 |
| `full_nolifecycle` | 12 | 0.00 | 1.00 | 0.50 | 1.00 | 1.08 | 18,468 |
| `freetext` | 12 | 0.50 | 0.00 | 0.00 | 1.00 | 1.50 | 21,110 |
| `none` | 12 | – (no memory) | – | – | 0.92 | 1.67 | 18,728 |
| `reflexion` | 12 | – (no cross-task memory) | – | – | 0.83 | 1.75 | 22,225 |

With the context check off, **every** trap task received the misleading lesson: the `api_removed` lesson from t18 on the
local-shadowing traps t08/t24, and the `missing_dependency` lesson from t01/t17 on the local-import traps t12/t28. Yet
`full_noctx` matched `full` exactly on success, retries and tokens. The task rows show why. In all 12 traps the diagnose step
named the local cause (category `local_shadowing` / `local_import`, with 2 of 12 naming the sibling local category) and did
not select the misleading lesson. None of the 12 misleading lessons was credited as *helped* or *harmed*, while the right-family
lesson, where one existed, was credited as *helped*. So in this run the **diagnose step**, not the context check, is what kept
the wrong lessons from doing damage.

## 3. First encounter vs. seen before (`analyze.py` section 6)

"Seen before" means a task of the same failure family came earlier in that seed's order. Per seed there are 8 first encounters
(one per family) and 24 seen-before tasks.

| Mode | first: success | first: retries | seen before: success | seen before: retries |
|---|---|---|---|---|
| `full` | **1.00 [1.00,1.00]** | 1.29 [1.04,1.62] | **0.92 [0.85,0.97]** | 1.50 [1.24,1.79] |
| `full_noctx` | 0.96 [0.88,1.00] | 1.25 [1.00,1.62] | 0.92 [0.85,0.97] | 1.56 [1.32,1.85] |
| `full_nolifecycle` | 0.96 [0.88,1.00] | 1.38 [1.12,1.75] | 0.89 [0.82,0.96] | 1.54 [1.28,1.85] |
| `reflexion` | 0.75 [0.54,0.92] | 2.33 [1.67,3.04] | 0.86 [0.78,0.93] | 1.94 [1.62,2.29] |
| `freetext` | 0.79 [0.62,0.96] | 2.21 [1.58,2.92] | 0.85 [0.76,0.92] | 1.83 [1.50,2.18] |
| `none` | 0.75 [0.54,0.92] | 2.25 [1.58,3.00] | 0.82 [0.72,0.90] | 2.11 [1.78,2.50] |

n = 24 first and 72 seen before per mode. The groups have different split mixes. First encounters are 15 train, 6 trap and 3 far tasks.
Seen-before tasks are 15 train, all 30 near, 6 trap and 21 far. So compare **modes within a group** (same tasks, same order).
Comparing first vs. seen-before within one mode is confounded by split.

## 4. Lesson confidence changes (during the run) and final memory

| Mode | helped | harmed | of which from failed tasks | neutral | retired | lessons | active | mean conf |
|---|---|---|---|---|---|---|---|---|
| `full` | 64 | 10 | 10 | 36 | **0** | 27 | 27 | 0.78 |
| `full_noctx` | 64 | 11 | 11 | 34 | 0 | 27 | 27 | 0.75 |
| `full_nolifecycle`* | 58 | 16 | 14 | 36 | 0 | 27 | 27 | 0.60 |
| `freetext` | 92 | 29 | 29 | 108 | 4 | 97 | 93 | 0.66 |

\* In `full_nolifecycle`, outcomes are logged but confidence never changes; it stays at the initial 0.60. That is the ablation.
Lessons are summed over the 3 seeds; each seed starts with empty memory. `none` and `reflexion` keep no cross-task lessons.

## 5. Cost

| Mode | tasks | tokens/task (mean [CI]) | LLM calls/task | s/task | $/task | $ total | rejected requests (uncounted) |
|---|---|---|---|---|---|---|---|
| `full` | 96 | 27,951 [22,548, 33,786] | 19.0 | 56.9 | 0.0052 | 0.496 | 323 |
| `full_noctx` | 96 | 26,714 [21,929, 32,242] | 19.1 | 56.6 | 0.0050 | 0.482 | 346 |
| `full_nolifecycle` | 96 | 28,121 [22,943, 33,641] | 19.2 | 58.2 | 0.0052 | 0.503 | 353 |
| `reflexion` | 96 | 29,283 [24,676, 34,044] | 22.7 | 74.2 | 0.0054 | 0.519 | 653 |
| `freetext` | 96 | 29,640 [24,607, 34,816] | 22.1 | 71.2 | 0.0055 | 0.523 | 649 |
| `none` | 96 | 29,486 [24,576, 34,805] | 23.3 | 79.3 | 0.0055 | 0.525 | 762 |
| **total** | 576 | **16.43M tokens** | | | | **≈ $3.05** | **3,086** |

Prices: $0.15 / 1M input, $0.60 / 1M output tokens (as given).

**Uncounted rejected requests.** When Groq rejects a reply with `400 tool_use_failed`, the client retries. The rejected request
returns no usage data, so its tokens are **not** in the token or $ columns. These are mostly gpt-oss calling a read tool after it
was hidden, plus a few made-up tool names. Counts come from the `[llm]` recovery lines in the logs, including the resume logs.
If Groq bills them, the true cost is higher: at 1.5–2.5K prompt tokens each, roughly another 4.6–7.7M input tokens (+$0.7–1.2).
The three modes without a diagnose step have about twice as many rejections as the `full*` modes (650–760 vs. 320–350), so
`full`'s real cost advantage is probably larger than shown.

## Three findings: `full` vs. the baselines

1. **`full` beats every non-ablation baseline on success and retries.** `full` solves 0.94 of tasks, vs. 0.83 for `reflexion` and
   `freetext` and 0.80 for `none`. Paired by seed and task, the gain is +0.10 to +0.14, and the CIs exclude zero against all three. It
   also needs 0.5–0.7 fewer retries (CIs exclude zero) and is not more expensive (28.0K tokens/task vs. 29.3–29.6K). The
   largest split gap is on train (1.00 vs. 0.73–0.77). Against its own ablations the differences are small and not significant:
   +0.03 vs. `full_nolifecycle`, +0.01 vs. `full_noctx`.

2. **Much of the gain comes from diagnosis, not from lesson reuse.** On **first encounters**, where no lesson of that family exists
   yet, `full` solves 24/24 (1.00) vs. 0.75–0.79 for `none`, `reflexion` and `freetext`, with about 1.3 vs. 2.2–2.3 retries. On
   **seen-before** tasks, where memory can help, the gap is smaller: 0.92 vs. 0.82–0.86. A plain retry with memory (`freetext`) gains
   little over `none` in either group (+0.04 / +0.03). So the diagnose-before-retry step drives the improvement, and the structured
   lessons add a smaller increment on top. The first-encounter group is small (24 per mode) and train-heavy, but all modes are compared on the same 24 tasks.

3. **The context check blocks misleading lessons, but this benchmark doesn't show it mattering for outcomes.** With the check on,
   `full` blocked the wrong lesson in 12/12 traps. With it off, `full_noctx` was handed the wrong lesson in 12/12 traps, and still
   solved all 12 with the same retries (1.08) and tokens as `full`, because the diagnose step identified the local cause and did not
   select the misleading lesson. `freetext` (wrong lesson in 6/12, no diagnosis) also solved all traps, though with more retries
   (1.50). The traps are too easy to separate these mechanisms once diagnosis is present: the context check's measured value is
   **prevention** (0 vs. 12 misleading lessons shown), not success. A harder trap set is needed to test it, for example one where the
   local cause is less visible to a single probe. Also unresolved: on the far split no mode clearly beats `none`. `full`'s
   remaining failures are the "fixed by **upgrading**" conflicts t15/t31, where a downgrade lesson is applied in the wrong direction. The
   lifecycle lowers such lessons' confidence but retired none in any seed.

*Caveats:* single model; 3 seeds. The bootstrap CIs in sections 1, 3 and 4 resample task rows pooled over seeds, which understates
between-seed variance; the paired comparison removes per-task difficulty but not seed effects. `full_noctx` ran on a different day and code tag
from the other five modes (same model and settings; the smoke test confirms the existing modes are unchanged). The reported cost
excludes the 3,086 rejected requests.
