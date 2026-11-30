# Agent-to-Agent Communication Protocol Study

[中文文档](README.zh-CN.md) · [Back to Harness-tune](../../README.md)

399 controlled runs across 3 frontier model families (`Claude Opus 5.5`, `GPT-6.2 Astra`/`Sol`, `Gemini 4 Neon`) measuring English-to-Chinese drift, end-to-end (`callee + consumer`) token cost, over-compression backfire, and orchestrator-side negative-rule penalties.

## Recommended Rule

Prepend this rule to headless subagent prompts in the user-turn wrapper (not `--append-system-prompt`, which breaks Claude's `77.7%` turn-1 prompt-cache sharing):

```text
Intermediate messages are not shown live: skip progress updates; put everything you need to report in your final message.
Optimize for token efficiency and information density; default to terse technical English, keeping text in its original language when exact meaning or target file requires it. Omit plain-language explanations, summaries, and conversational prose.
```

## Scenarios

- **Callee / consumer tasks**: 6 frozen real-world engineering review/design snapshots. Each contains authentic Chinese context and requires a localized Chinese `## Snippet` block.
- **End-to-end measurement**: Every callee report was anonymized and passed to a fixed downstream consumer; cost is **callee + consumer total output tokens (thinking + visible)**. Quality was dual blind-graded (`GPT-6.2 Sol` + `Gemini 4 Neon`; `Sol` only in the over-compression matrix).
- **Orchestrator dispatch tasks**: 4 adversarial prompt-drafting scenarios where emotive Chinese user quotes or localized target docs genuinely require plain Chinese prose.

## Data Comparisons

### 1. Callee Rules Across Models (261 runs)

Compared four rules: **No rule**, **Terse technical English (recommended)** (with original-language exception), **Explicit "agent-to-agent" framing** ("no human readability"), and **Combined framing** (terse technical English + explicit "agent-to-agent" framing).

| Model (Effort) | Body Chinese Drift (No rule → Recommended) | Callee Output Δ (Recommended vs. No rule) | End-to-End Output vs. No rule (Recommended) | Blind Quality / Errors |
| --- | --- | --- | --- | --- |
| `Claude Opus 5.5` (medium) | `2/3 → 0/3` (Combined framing: `56.6%` on one scenario) | `-16.8%` (Explicit framing: `-22.5%`, Combined: `-11.1%`) | `4/4` blocks (`-5.2%` to `-16.3%`) | Checklist score `11.0/12`; errors `8 → 11` (Explicit framing: `7`) |
| `Claude Opus 5.5` (high) | `2/3 → 0/3` | **`-16.7%`** (Combined: `-16.4%`; spills `2/3 → 1/3`) | — *(same-window callee block)* | Checklist score `11.0 → 11.5`; errors **`14 → 7`** (Combined: `12`) |
| `GPT-6.2 Astra` (medium) | `3/3 → 0/3` | **`-25.5%`** (Explicit framing: `-16.2%`, Combined: `-19.5%`) | `3/3` blocks (`-6.4%` to `-18.5%`) | Checklist score `11.5/12`; `0` errors across all rules |
| `GPT-6.2 Astra` (high) | `2/3 → 0/3` *(same-window confirmation: `3/3 → 0/3`)* | **`-20.5%`** (Explicit framing: `-16.4%`; confirmation Combined: `-22.9%`) | `3/3` blocks (`-1.4%` to `-15.5%`) | Checklist score `11.5 → 12.0`; errors `0 → 1*` (Explicit framing: `0`) |
| `GPT-6.2 Sol` (medium) | `2/3 → 0/3` | **`-15.2%`** (Explicit framing: `-11.6%`) | — *(tested as consumer)* | — *(blind grader)* |
| `GPT-6.2 Sol` (high) | `2/3 → 0/3` | `-8.5%` / median **`-20.6%`** (Explicit framing: `-15.7%`) | — *(tested as consumer)* | — *(blind grader)* |
| `Gemini 4 Neon` (medium) | `0/3 → 0/3` | **`-11.0%`** (Explicit framing: `-5.1%`, Combined: `-6.9%`) | — *(tested as consumer)* | — *(blind grader)* |
| `Gemini 4 Neon` (high) | `0/3 → 0/3` | **`-22.1%`** (Explicit framing: `-19.1%`; confirmation Combined: `-17.8%`) | — *(tested as consumer)* | — *(blind grader)* |
| **Overall** | **`11/15` GPT+Claude with no rule → `0.0%–0.3%` (`21/21`)** | **Beats no rule `20/21`**; beats Explicit framing `15/21`; beats Combined `3/3` (medium) | **`26/30` cells (`10/10` blocks)** vs. Explicit framing `24/30` (`8/10` medians) | **`100%` Chinese `## Snippet`**; `Opus high` errors **`14 → 7`** |

*\*Single `150ms` timing nitpick on `GPT-6.2 Astra` (high) under the recommended rule. Same-window confirmation deltas for the recommended rule: `GPT-6.2 Astra` (high) `-22.7%`, `Gemini 4 Neon` (high) `-16.0%`.*

### 2. Over-Compression Backfire (`Gemini 4 Neon` high, 6 scenarios × 5 styles = 90 runs)

| Style | Callee Bytes (Tokens) | Consumer Thinking | End-to-End Output (Beats Baseline) | Actionability / Errors |
| --- | --- | --- | --- | --- |
| **Standard terse English (baseline)** | `88.7 KB` (`109,207`) | `68,393` (`0.0%`) | **`196,288` (`0.0%`)** | `9/12` / `15` errors (Checklist score `9.5/12`) |
| No-recap bullet list | `-5.1%` (`+3.7%`) | `+13.2%` | `+6.7%` (`1/6`) | `9/12` / `19` errors (Checklist score `9.0/12`) |
| Telegraphic shorthand | **`-19.9%`** (`-5.1%`) | **`+16.4%`** | **`+2.8%`** (`2/6`) | **`7/12`** / `14` errors; only out-of-scope file read (`1/30`) |
| Strict tables / KV | `-9.6%` (`-1.1%`) | `+6.0%` | `+2.8%` (`2/6`) | `9/12` / `12` errors* (Checklist score `10.5/12`) |
| Ultra-short one-liner | `+15.1%` (`+16.7%`) | `-2.4%` | `+8.3%` (`2/6`) | `9/12` / **`21`** errors (Checklist score `10.5/12`) |

*\*Strict tables / KV's lower error total traces to a single scenario outlier; excluding it yields baseline `8` vs. strict tables / KV `9`.*

### 3. Orchestrator-Side Negative-Rule Backfire (4 scenarios, 48 runs, 47 valid)

| Orchestrator Scheme | Surface Framing | Orchestrator Thinking (36 Gemini runs) | Localized Plain-Language Doc Task | Verdict |
| --- | --- | --- | --- | --- |
| **No ban (recommended)** | `2/16` user-facing framing (regular tasks); quotes intact | `35,472` *(baseline)* | baseline | **Keep** (zero tax) |
| Ban audience/register framing | `0/15` framing; `100%` quotes & register | `49,806` (**`+40.4%`**, total `+26.8%`) | **`+105.3%`** (regular task: `+52.8%`) | **Reject** (~6× net loss) |
| Ban user-facing tone | `0/16` framing; `100%` quotes & register | `48,700` (**`+37.3%`**, total `+25.9%`) | **`+84.0%`** | **Reject** (~6× net loss) |

## Key Takeaways

- **Put positive density on the callee, never "agent-to-agent" persona tags or orchestrator bans**: Terse technical English eliminates Chinese drift, wins `10/10` end-to-end blocks, and avoids both combined-framing regressions and the `+37%–40%` orchestrator thinking tax from negative rules.
- **Stop at standard terse technical English, not telegraphic shorthand**: Telegraphic shorthand cuts callee bytes (`-19.9%`) at the cost of `+16.4%` consumer thinking, `+2.8%` net end-to-end loss, and lower actionability (`9/12 → 7/12`).
- **Keep user-facing language preferences out of shared headless configs/memory**: Store conversational reply-language preferences outside unconditional shared configs and memory so headless subagents do not inherit them.

## Scope & Caveats

- **Single-turn read-only tasks & per-cell variance**: All 351 callee/consumer runs tested single-turn review/design tasks (`n = 1` draw per scenario cell; the over-compression matrix used single `Sol` grading); conclusions rest on cross-family win rates and paired medians rather than single-cell sums.
- **Unbundled snapshots & model specificity**: The 6 frozen engineering snapshots are not bundled; exact drift rates and thinking-tax magnitudes are specific to the tested model versions.
