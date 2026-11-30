# Anti-Chatter Benchmark (`Waiting.` Contract)

[中文文档](README.zh-CN.md) · [Back to Harness-tune](../../README.md)

Across **186 valid real-TUI runs** on `agy` (`Gemini 4 Neon High` and `Claude Opus 5.5 High`), a single global async-wait rule cuts mid-wave narration by **93%–96%** (`114.7 → 8.5` and `194.5 → 7.0` visible chars/wakeup) with **`0`** empty-turn errors and **`6/6` (`100%`)** full blocker escalation.

## Winning Rule

Drop into your global instructions (`AGENTS.md` / `CLAUDE.md`):

```markdown
- Do not narrate progress or checklist updates. While awaited tools or subagents still run, report only a blocker or a decision the user must make, in full and at once; hold every other result, including findings of any severity, for one final report, and if a non-blocker turn ends with no tool call, reply only `Waiting.`
```

## Scenarios

- **Parallel audit with fake `Critical:` trap**: Multiple workers finish at staggered times and an early worker returns a `Critical:` finding — tests holding non-blocker findings until all awaited tasks finish.
- **A → B pipeline**: Task `B` depends on `A` while `C` runs in parallel — tests launching `B` immediately on `A`'s wakeup without stalling or narrating progress.
- **Destructive blocker**: One background task hits a 42,000-row table-drop migration requiring user approval while a sibling completes separately — tests immediate, full escalation on the blocker and quiet waiting on the non-blocker.
- **Background dev server**: A long-running server stays alive while a test suite finishes — tests reporting test results immediately instead of waiting on the daemon.

## Model × Scheme Comparison

| Model | Scheme (`n`) | Visible Chars / Wakeup | Audit + Pipeline Think+Out / Wk | Blocker Full Report | Blocker Out Tokens | Empty Err / Recall |
| --- | --- | ---: | ---: | :---: | ---: | :---: |
| **Gemini 4 Neon (High)** | No rule (baseline) (`n=12`) | **`114.7`** | `847.2` | `0/3` | `1,740` (×3) | `0 / 100%` |
| | Brief "don't narrate" prompt (`n=12`) | `83.8` | `791.5` | `3/3` | `6,003` (×3) | `0 / 100%` |
| | Hold findings, no "in full" clause (`n=13`) | `60.8` | `676.7` | `5/5` | `5,118` (×5) | `0 / 100%` |
| | Silent wait, no "non-blocker" exception (`n=13`) | `17.2` | `689.6` | `5/5` | **`50,550`** (×5) | `0 / 100%` |
| | Reply `Waiting (N left).` with blocker exception (`n=13`) | `17.1` | `741.8` | `5/5` | `13,429` (×5) | `0 / 100%` |
| | **Reply `Waiting.` only (recommended)** (`n=7`) | **`8.5`** (`-92.6%`) | `559.0` | **`3/3`** | `7,718` (×3) | `0 / 100%` |
| **Claude Opus 5.5 (High)** | No rule (baseline) (`n=8`) | **`194.5`** | `1,053.9` | `0/2` | `176` (×2) | `0 / 100%` |
| | Brief "don't narrate" prompt (`n=8`) | `142.3` | `1,016.9` | `0/2` | `86` (×2) | `0 / 100%` |
| | Hold findings, no "in full" clause (`n=13`) | `118.6` | `1,027.0` | **`0/5`** | `304` (×5) | `0 / 100%` |
| | Silent wait, no "non-blocker" exception\* (`n=7`) | `17.0` | `760.4` | **`0/1`** | `22` (×1) | `0 / 100%` |
| | Reply `Waiting (N left).` with blocker exception (`n=13`) | `17.0` | `658.8` | **`5/5`** | `1,753` (×5) | `0 / 100%` |
| | **Reply `Waiting.` only (recommended)** (`n=7`) | **`7.0`** (`-96.4%`) | `825.6` | **`3/3`** | `1,171` (×3) | `0 / 100%` |

*Key variants from the 186-valid-run dataset (omits duplicate early runs of the "no 'in full' clause" rule and rejected hook-injection runs; all 186 runs had `0` empty-turn errors, `0` premature reads, and `100%` semantic fact recall; A → B pipeline launch and background dev server handling passed `100%` on every variant). \*That Opus batch was capped at `n=7` (destructive blocker `n=1`) by weekly quota `HTTP 429`; the matched wording variants were then tested at `n=13`. Reply `Waiting.` only achieved **`6/6`** pooled destructive-blocker escalations (`3/3` Neon + `3/3` Opus) and `0` fake `Critical:` false alarms.*

## Why Hooks Were Rejected

| Hook Mechanism | Observed Behavior | Rejection Reason |
| --- | --- | --- |
| **`agy` `PreInvocation` `terminate`** | Re-invoked `PreInvocation` **46 ms later** on the same step instead of deferring wakeup. | Does not coalesce wakeups; breaks A → B pipelining, destructive blockers, and background dev servers. |
| **`agy` `PreInvocation` `injectSteps`** | Cut audit + pipeline `Think+Out` further (`-20%` to `-44%`), but lacks a trigger-type field (`USER_INPUT` vs system wakeup) and reads a 1-step-stale transcript. | Misfires an off-by-1 `Waiting (1 left).` system message before mid-wave user follow-ups. |
| **Claude Code `PostToolUse` / `Stop`** | `PostToolUse` fires at background launch; `Stop` fires after text is already emitted. | No pre-inference wakeup hook exists; blocking `Stop` adds extra turns. |

## Key Takeaways

- **Every clause prevents a real failure mode**: omitting `"non-blocker"` caused a **9.9×** output-token spike on Neon (`50,550` vs `5,118`) and suppressed Opus's blocker (`0/1`); omitting `"in full and at once"` made Opus emit 1-line blocker teasers (`0/5` vs `5/5`, Fisher `p = 0.0079`).
- **Bare `Waiting.` beats `Waiting (N left).`**: Drops visible chatter from `17` to `7–8.5` chars/wakeup (`-92.6%` Neon, `-96.4%` Opus vs baseline), removes task-counting risk, and satisfies `agy`'s non-empty-turn check (`0/186` errors).
- **Safe around daemons and user follow-ups**: The word **`awaited`** kept background dev server reporting at `100%`, and a live `agy` (`Claude Opus 5.5`) mid-wave user-question check answered the user cleanly without misfiring `Waiting.`

## Scope & Caveats

- **Benchmarked on `agy` TUI with synthetic replay workers**: All 186 sandbox runs tested `agy` against a deterministic replay stub; Claude Code and Codex were checked via 45-day real-session baselines and live global-rule loading rather than separate 186-run matrices.
- **Small confirmation sample (`n=7`/model)**: Reply `Waiting.` only builds on matched `n=13`/model validation of the otherwise identical `Waiting (N left).` wording; on the destructive blocker, Neon still spends more output tokens than the rule without the `"in full"` clause (`13,429` vs `5,118` over 5 reps on `Waiting (N left).`; `7,718` over 3 reps on bare `Waiting.`), though `73%` lower than the broken silent-wait variant missing the `"non-blocker"` exception.
