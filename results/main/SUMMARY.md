# Main experiment: summary (complete: 7 modes × 3 seeds, 672 tasks)

- **Code:**
  - The five original modes ran on tag `v1.1.1` (commit `5d10691`).
  - `full_noctx` ran on `v1.2` (`d2d26c8`).
  - `diag_only` ran on `v1.3` (`7292ecc`).
  - v1.2 and v1.3 only add a mode, plus two analysis sections in v1.2. Before/after scripted smoke runs of every pre-existing
    mode gave identical results, except a log-line order in `full_nosig` caused by random lesson IDs (v1.2 check).
- **LLM and tasks:** `groq:openai/gpt-oss-120b`, 32 tasks, 3 seeds. Each seed has its own shuffled task order, the same for every mode.
- **Ablations:**
  - **`full_noctx`** = `full` with the context check disabled (retrieved lessons are never blocked).
  - **`diag_only`** = `full`'s diagnose and act steps with **no memory**: nothing stored, nothing retrieved, no lessons in any
    prompt. Its memory files are empty (`[]`) in all 3 seeds.
- **Runs:**

  | Mode(s) | When |
  |---|---|
  | `full`, `full_nolifecycle`, `none` | 2026-11-10 12:10–14:28, in parallel |
  | `reflexion`, `freetext` | stopped by Claude Code for low memory at about 15:12, then finished one at a time with `--resume` (2026-11-11 ~01:25) |
  | `full_noctx` | 2026-11-11 02:37–04:18 |
  | `diag_only` | 2026-11-11 12:46–14:19 |

  **No Groq rate limits** and 0 tracebacks in any log.
- **Analysis:** `analyze.py results/main --price-in 0.15 --price-out 0.60`.
  - Full output: `analysis_all_rows.txt`. Section 5 is the paired comparison vs. `full`; section 6 is first encounter vs. seen before.
  - Figures: `results/main/*.png`.
  - The `diag_only`-vs-others and per-group paired numbers below use the same `analyze.paired_comparison` function
    with `ref="diag_only"`, or on a subset of rows.

## Status

| Mode | Seed 0 | Seed 1 | Seed 2 | Tasks | crashed / aborted |
|---|---|---|---|---|---|
| `full` | 32 | 32 | 32 | 96/96 | 0 / 0 |
| `diag_only` | 32 | 32 | 32 | 96/96 | 0 / 0 |
| `full_noctx` | 32 | 32 | 32 | 96/96 | 0 / 0 |
| `full_nolifecycle` | 32 | 32 | 32 | 96/96 | 0 / 0 |
| `reflexion` | 32 | 32 | 32 | 96/96 | 0 / 0 (resumed once after the memory stop) |
| `freetext` | 32 | 32 | 32 | 96/96 | 0 / 0 (resumed once after the memory stop) |
| `none` | 32 | 32 | 32 | 96/96 | 0 / 0 |

**Crashed or aborted tasks: none** (0 `crashed`, 0 `aborted` rows in all 672 results).

## 1. Success and retries per mode and split (mean [95% bootstrap CI])

| Mode | n | train | near | trap | far | **ALL success** | **ALL retries** |
|---|---|---|---|---|---|---|---|
| `full` | 96 | 1.00 [1.00,1.00] | 0.93 [0.83,1.00] | 1.00 [1.00,1.00] | 0.83 [0.67,0.96] | **0.94 [0.89,0.98]** | 1.45 [1.24,1.68] |
| `diag_only` | 96 | 0.87 [0.73,0.97] | 1.00 [1.00,1.00] | 1.00 [1.00,1.00] | 0.92 [0.79,1.00] | **0.94 [0.89,0.98]** | **1.35 [1.17,1.56]** |
| `full_noctx` | 96 | 0.93 [0.83,1.00] | 1.00 [1.00,1.00] | 1.00 [1.00,1.00] | 0.79 [0.62,0.92] | **0.93 [0.88,0.97]** | 1.48 [1.27,1.72] |
| `full_nolifecycle` | 96 | 0.93 [0.83,1.00] | 0.93 [0.83,1.00] | 1.00 [1.00,1.00] | 0.79 [0.62,0.92] | **0.91 [0.84,0.96]** | 1.50 [1.27,1.74] |
| `reflexion` | 96 | 0.77 [0.60,0.90] | 0.93 [0.83,1.00] | 0.83 [0.58,1.00] | 0.79 [0.62,0.96] | **0.83 [0.76,0.91]** | 2.04 [1.76,2.34] |
| `freetext` | 96 | 0.73 [0.57,0.87] | 0.83 [0.70,0.97] | 1.00 [1.00,1.00] | 0.88 [0.71,1.00] | **0.83 [0.76,0.90]** | 1.93 [1.62,2.23] |
| `none` | 96 | 0.73 [0.57,0.87] | 0.83 [0.70,0.97] | 0.92 [0.75,1.00] | 0.79 [0.62,0.96] | **0.80 [0.72,0.88]** | 2.15 [1.84,2.48] |

Retries per split:

| Mode | train | near | trap | far |
|---|---|---|---|---|
| `full` | 1.27 [1.03,1.57] | 1.47 [1.10,1.93] | 1.08 [1.00,1.25] | 1.83 [1.33,2.46] |
| `diag_only` | 1.63 [1.17,2.17] | 1.07 [1.00,1.17] | 1.00 [1.00,1.00] | 1.54 [1.08,2.08] |
| `full_noctx` | 1.43 [1.13,1.83] | 1.33 [1.10,1.63] | 1.08 [1.00,1.25] | 1.92 [1.33,2.58] |
| `full_nolifecycle` | 1.43 [1.10,1.83] | 1.30 [1.00,1.70] | 1.08 [1.00,1.25] | 2.04 [1.46,2.71] |
| `reflexion` | 2.40 [1.83,2.97] | 1.73 [1.33,2.20] | 1.75 [1.00,2.67] | 2.12 [1.50,2.75] |
| `freetext` | 2.33 [1.73,2.93] | 1.97 [1.43,2.57] | 1.50 [1.08,1.92] | 1.58 [1.08,2.17] |
| `none` | 2.33 [1.73,3.00] | 2.20 [1.67,2.77] | 1.67 [1.08,2.33] | 2.08 [1.46,2.79] |

Success per seed:

| Mode | Seed 0 | Seed 1 | Seed 2 |
|---|---|---|---|
| `full` | 0.91 | 0.94 | 0.97 |
| `diag_only` | 0.91 | 0.91 | 1.00 |
| `full_noctx` | 0.91 | 0.94 | 0.94 |
| `full_nolifecycle` | 0.91 | 0.94 | 0.88 |
| `reflexion` | 0.81 | 0.84 | 0.84 |
| `freetext` | 0.88 | 0.78 | 0.84 |
| `none` | 0.75 | 0.75 | 0.91 |

Failures (out of 96):

| Mode | Failures | Tasks |
|---|---|---|
| `full` | 6 | t15×2, t31×2, t06, t22 |
| `diag_only` | 6 | t04×2, t31×2, t20, t18 |
| `full_noctx` | 7 | t15×3, t04×2, t31×2 |
| `full_nolifecycle` | 9 | |
| `reflexion` | 16 | |
| `freetext` | 16 | |
| `none` | 19 | |

`full*` fails t15 (the "conflict fixed by **upgrading**" task) 2–3 times; `diag_only` never does.

Other columns:
- `diag_acc` is 0.97 for `full`, `full_noctx` and `diag_only`, and 0.94 for `full_nolifecycle`. It is 0.00 for the modes without a
  diagnose step only because it doesn't apply to them.
- `harmful` (a used lesson was harmful) is 0.00 for `diag_only` by construction, vs. 0.06–0.09 for the `full*` modes.

### Paired comparisons (same seed and task, 96 pairs, mean [95% bootstrap CI])

`full` minus each mode (`analyze.py` section 5):

| `full` vs. | Δ success | Δ retries |
|---|---|---|
| **`diag_only`** | **+0.000 [−0.062, +0.052]** | **+0.09 [−0.16, +0.34]** |
| `full_noctx` | +0.010 [−0.031, +0.052] | −0.03 [−0.18, +0.13] |
| `full_nolifecycle` | +0.031 [−0.010, +0.073] | −0.05 [−0.20, +0.10] |
| `reflexion` | +0.104 [+0.021, +0.188] | −0.59 [−0.90, −0.27] |
| `freetext` | +0.104 [+0.021, +0.188] | −0.48 [−0.81, −0.15] |
| `none` | +0.135 [+0.062, +0.219] | −0.70 [−0.99, −0.41] |

`diag_only` minus the no-diagnosis baselines:

| `diag_only` vs. | Δ success | Δ retries |
|---|---|---|
| **`none`** | **+0.135 [+0.062, +0.208]** | **−0.79 [−1.13, −0.48]** |
| `reflexion` | +0.104 [+0.031, +0.177] | −0.69 [−0.99, −0.39] |
| `freetext` | +0.104 [+0.031, +0.177] | −0.57 [−0.88, −0.28] |

`full` minus `diag_only`, within groups (exploratory, several comparisons, small n):

| Subset | pairs | Δ success | Δ retries |
|---|---|---|---|
| first encounter | 24 | +0.083 [+0.000, +0.208] | −0.04 [−0.29, +0.17] |
| seen before | 72 | −0.028 [−0.097, +0.042] | +0.14 [−0.18, +0.47] |
| train | 30 | **+0.133 [+0.033, +0.267]** | −0.37 [−0.83, +0.03] |
| near | 30 | −0.067 [−0.167, +0.000] | +0.40 [+0.00, +0.87] |
| trap | 12 | +0.000 | +0.08 [+0.00, +0.25] |
| far | 24 | −0.083 [−0.208, +0.000] | +0.29 [−0.25, +0.88] |

## 2. Trap tasks

| Mode | n | wrong lesson applied | wrong lesson blocked | right lesson reused | success | retries | tokens/task |
|---|---|---|---|---|---|---|---|
| `full` | 12 | 0.00 | 1.00 | 0.50 | 1.00 | 1.08 | 15,625 |
| `full_noctx` | 12 | 1.00 | 0.00 | 0.50 | 1.00 | 1.08 | 15,671 |
| `diag_only` | 12 | – (no memory) | – | – | 1.00 | **1.00** | **9,473** |
| `full_nolifecycle` | 12 | 0.00 | 1.00 | 0.50 | 1.00 | 1.08 | 18,468 |
| `freetext` | 12 | 0.50 | 0.00 | 0.00 | 1.00 | 1.50 | 21,110 |
| `none` | 12 | – (no memory) | – | – | 0.92 | 1.67 | 18,728 |
| `reflexion` | 12 | – (no cross-task memory) | – | – | 0.83 | 1.75 | 22,225 |

`full_noctx` was handed the misleading lesson in every trap and still matched `full`. In all 12 traps its diagnose step named
the local cause (`local_shadowing` / `local_import`, with 2 of 12 naming the sibling local category). It did not select the
misleading lesson, and none of the 12 misleading lessons was credited as helped or harmed. `diag_only`, which never sees a lesson,
solved every trap on the first fix attempt with the fewest tokens.

## 3. First encounter vs. seen before (`analyze.py` section 6)

"Seen before" means a task of the same failure family came earlier in that seed's order. That gives 24 first encounters and 72
seen-before tasks per mode.

| Mode | first: success | first: retries | seen before: success | seen before: retries |
|---|---|---|---|---|
| `full` | **1.00 [1.00,1.00]** | 1.29 [1.04,1.62] | 0.92 [0.85,0.97] | 1.50 [1.24,1.79] |
| `diag_only` | 0.92 [0.79,1.00] | 1.33 [1.00,1.83] | **0.94 [0.89,0.99]** | **1.36 [1.15,1.61]** |
| `full_noctx` | 0.96 [0.88,1.00] | 1.25 [1.00,1.62] | 0.92 [0.85,0.97] | 1.56 [1.32,1.85] |
| `full_nolifecycle` | 0.96 [0.88,1.00] | 1.38 [1.12,1.75] | 0.89 [0.82,0.96] | 1.54 [1.28,1.85] |
| `reflexion` | 0.75 [0.54,0.92] | 2.33 [1.67,3.04] | 0.86 [0.78,0.93] | 1.94 [1.62,2.29] |
| `freetext` | 0.79 [0.62,0.96] | 2.21 [1.58,2.92] | 0.85 [0.76,0.92] | 1.83 [1.50,2.18] |
| `none` | 0.75 [0.54,0.92] | 2.25 [1.58,3.00] | 0.82 [0.72,0.90] | 2.11 [1.78,2.50] |

The groups have different split mixes:
- First encounters: 15 train, 6 trap and 3 far tasks.
- Seen before: 15 train, all 30 near, 6 trap and 21 far.

So compare **modes within a group** (same tasks, same order); comparing first vs. seen-before within one mode is confounded by split.
Memory cannot act on a first encounter, so `full` and `diag_only` have the same mechanism there; the 1.00 vs. 0.92 gap
(+0.08 [0.00, +0.21]) is 2 tasks and is likely noise.

## 4. Lesson confidence changes (during the run) and final memory

| Mode | helped | harmed | of which from failed tasks | neutral | retired | lessons | active | mean conf |
|---|---|---|---|---|---|---|---|---|
| `full` | 64 | 10 | 10 | 36 | **0** | 27 | 27 | 0.78 |
| `full_noctx` | 64 | 11 | 11 | 34 | 0 | 27 | 27 | 0.75 |
| `full_nolifecycle`* | 58 | 16 | 14 | 36 | 0 | 27 | 27 | 0.60 |
| `freetext` | 92 | 29 | 29 | 108 | 4 | 97 | 93 | 0.66 |

\* In `full_nolifecycle`, outcomes are logged but confidence never changes (it stays at 0.60); that is the ablation.
Lessons are summed over the 3 seeds. `none`, `reflexion` and `diag_only` keep no cross-task lessons.

## 5. Cost

| Mode | tasks | tokens/task (mean [CI]) | LLM calls/task | s/task | $/task | $ total | rejected requests (uncounted) |
|---|---|---|---|---|---|---|---|
| `diag_only` | 96 | **20,548 [17,040, 24,133]** | 16.6 | 51.0 | **0.0038** | 0.367 | 308 |
| `full_noctx` | 96 | 26,714 [21,929, 32,242] | 19.1 | 56.6 | 0.0050 | 0.482 | 346 |
| `full` | 96 | 27,951 [22,548, 33,786] | 19.0 | 56.9 | 0.0052 | 0.496 | 323 |
| `full_nolifecycle` | 96 | 28,121 [22,943, 33,641] | 19.2 | 58.2 | 0.0052 | 0.503 | 353 |
| `reflexion` | 96 | 29,283 [24,676, 34,044] | 22.7 | 74.2 | 0.0054 | 0.519 | 653 |
| `none` | 96 | 29,486 [24,576, 34,805] | 23.3 | 79.3 | 0.0055 | 0.525 | 762 |
| `freetext` | 96 | 29,640 [24,607, 34,816] | 22.1 | 71.2 | 0.0055 | 0.523 | 649 |
| **total** | 672 | **18.40M tokens** | | | | **≈ $3.42** | **3,394** |

Prices: $0.15 / 1M input, $0.60 / 1M output tokens (as given).

**Uncounted rejected requests.**
- When Groq rejects a reply with `400 tool_use_failed`, the client retries, but the rejected request returns no usage data, so
  its tokens are **not** in the token or $ columns.
- They are mostly gpt-oss calling a read tool after it was hidden.
- Counts come from the `[llm]` recovery lines in the logs, including the resume logs.
- If Groq bills them, the true cost is higher: at 1.5–2.5K prompt tokens each, roughly another 5.1–8.5M input tokens (+$0.8–1.3).
- The diagnose modes have about half the rejections of the others (308–353 vs. 650–760), so their cost advantage is probably
  understated.

## Three findings

1. **The whole gain comes from the diagnose step, not from memory.**
   - `diag_only` (diagnosis, no memory) solves exactly as many tasks as `full`: 0.94 vs. 0.94, paired Δ +0.000 [−0.06, +0.05].
   - It needs slightly fewer retries (1.35 vs. 1.45, n.s.) and **26% fewer tokens** (20.5K vs. 28.0K per task).
   - Against `none`, `diag_only` gains +0.135 success [+0.06, +0.21] and −0.79 retries [−1.13, −0.48]. That is the same gain as
     `full` vs. `none` (+0.135, −0.70).
   - Every memory-only baseline (`freetext`, and `reflexion`'s within-task reflection) gains about +0.03 over `none`, and all three
     no-diagnosis modes are well below the four diagnosis modes.

2. **Memory on top of diagnosis helps on train and costs elsewhere, netting to zero.**
   - Paired `full` − `diag_only`: **+0.13 on train** [+0.03, +0.27], where the variants t17–t21 directly reuse lessons from
     t01–t05.
   - It is −0.07 on near, −0.08 on far, and +0.40 / +0.29 retries there.
   - Seen-before tasks overall: −0.03 success, +0.14 retries.
   - The far-split cost is the known failure: `full*` applies a downgrade lesson to the "fixed by upgrading" conflict t15 and
     fails it 2–3 times. `diag_only`, with no lesson to mislead it, never fails t15. The lifecycle lowers such lessons'
     confidence but retired none.
   - The per-split comparisons are exploratory (six subsets, 12–30 pairs each).

3. **The context check works mechanically, but in this benchmark it isn't needed once diagnosis is present.**
   - `full` blocked the misleading lesson in 12/12 traps, and `full_noctx` received it in 12/12.
   - Both solved every trap with identical retries (1.08), because diagnosis identified the local cause and ignored the misleading lesson.
   - `diag_only` did best on traps: 1.00 retries and 9.5K tokens vs. 15.6K for `full`, because the prompts contain no lessons, right or wrong.
   - Testing whether structured memory and its safety checks pay off would need:
     - harder traps, where one probe doesn't reveal the local cause;
     - longer task sequences, so lessons are reused more and misleading ones can be retired;
     - near/far tasks where diagnosis alone is not enough.

*Caveats:*
- Single model; 3 seeds.
- The bootstrap CIs resample task rows pooled over seeds, which understates between-seed variance. The paired comparison removes
  per-task difficulty but not seed effects.
- `full_noctx` and `diag_only` ran on later days and code tags than the other five modes (same model and settings; the smoke tests
  confirm the existing modes are unchanged).
- The reported cost excludes the 3,394 rejected requests.
