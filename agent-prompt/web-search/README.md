# Web Search & Page Reading Evaluation

[中文文档](README.zh-CN.md) · [Back to Harness-tune](../../README.md)

Empirical evaluation of **96 deterministic page-read runs and 737 LLM runs** across `Antigravity CLI` (`agy`), `Codex`, `Claude Code`, and a 4th CLI harness: **no single search backend wins everywhere**, and combining `defuddle → exa-contents → playwright` reaches **24/24 (100%)** page-read coverage—making it a viable alternative to Firecrawl for this workload.

## Pairing Exa with Claude Code

To pair `exa-search` with `Claude Code` without retry loops or masked credential errors, add this fallback rule to `rules/web.md`:

> `Web search: use exa-search first; fall back to WebSearch if Exa reports quota exhausted, or if its results still miss after one reworded query.`

## Scenarios

- **Page reading (96 runs)**: 24 stratified URLs (static HTML, CN/EN PDFs, Cloudflare, CN pricing tables, CSR SPAs; 104 content markers), 0 LLM calls.
- **Web search (480 runs)**: 30 verified questions (10 zero-tool-gated hard items + 16 fresh primary-source items + 4 false-premise traps), blind dual-graded by `Gemini 4 Neon` + `GPT-6.2 Astra` (`0` unresolved disagreements).
- **Rule wording & fallback (257 runs)**: Q&A vs. real tool trajectories (`30`), live page-read routing across 4 harnesses (`99` native-disabled + `64` native-enabled = `163`), and Claude Code `bwrap`+`curl` fallback-shim compliance (`64`).

## Data Comparisons

### 1. Page-Reading Tools (24 URLs × 4 Tools = 96 Runs)

| Tool | Full Hits | Marker Recall | Median / Avg | Cost & Limits |
| :--- | :---: | :---: | :---: | :--- |
| **`defuddle`** (local) | 13/24 | 60/104 (57.7%) | 2.9s / 4.1s | Free; cleanest markdown; fails PDF (`0/3`), CF (`1/3`), JS-redirect SPA, SVG-only shell; `9/9` stub-detected |
| **`exa-contents`** | **22/24** | **99/104 (95.2%)** | **0.8s / 1.4s** | `$10/mo` free (`10k` pages), flat `$0.001`/page incl. PDFs; `3/3` PDF & CF, `4/4` CN pricing; misses JS-redirect SPA (`1/1` detected) |
| **`firecrawl scrape`** | **24/24** | **104/104 (100%)** | 2.2s / 2.9s | `1,000` cr/mo; per-page PDF billing (`64` cr for 24 URLs); ~10 req/min; `5×–45×` nav bloat |
| **`playwright`** (headless) | 14/24 | 65/104 (62.5%) | 6.6s / 7.4s | Free; `4/4` CSR SPAs (JS-redirect SPA, Notion page); fails CF (`0/3`) & PDF (`0/3`) |

**Takeaway**: Combining `defuddle` → `exa-contents` → headless `playwright` reaches **24/24 (100%)** coverage, which can replace Firecrawl in this workflow.

### 2. Search Backends × Effort Across Harnesses (480 Runs)

| Harness / Model | Backend & Effort | Blind Hits | Silent Wrong | Avg Latency | Tokens / Cost Highlight |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`agy`** / `Gemini 4 Neon` | `native low` (2 passes) | 55/60 | 3 | 74–83s | `66–67k` out / 30q |
| **`agy`** / `Gemini 4 Neon` | `native medium` (2 passes) | 58/60 | 2 | 107–128s | `107–132k` out / 30q |
| **`agy`** / `Gemini 4 Neon` | `native high` (2 passes) | **60/60** | **0** | 158.7s | `191.9k` out (`9.51M` cache, pass 1); zero search API cost |
| **`agy`** / `Gemini 4 Neon` | `native xhigh` | 30/30 | 0 | 260.1s | `352.6k` out (`13.11M` cache) — negative ROI |
| **`agy`** / `Gemini 4 Neon` | **`exa-search low`** ★ | **30/30** | **0** | **54.4s** | **`46.6k` out — 2.9× faster, 4.1× fewer out vs `native high`** |
| **`agy`** / `Gemini 4 Neon` | `exa-search high` | 30/30 | 0 | 78.9s | `104.7k` out (`2.0×` faster vs `native high`) |
| **`agy`** / `Gemini 4 Neon` | `firecrawl` (10q paced) | 9/10 | 0 (`1` explicit miss) | 123.3s | ~4.7 cr/q, `0` additional rescues |
| **`Codex`** / `GPT-6.2 Sol` | `native low` | 29/30 | 0 (`1` explicit miss) | 29.1s | `14.7k` out / 30q (`0` fabrications) |
| **`Codex`** / `GPT-6.2 Sol` | **`native medium`** ★ | **30/30** | **0** | **36.9s** | **`20.7k` out (`fact=1.000`, `4/4` false-premise)** |
| **`Codex`** / `GPT-6.2 Sol` | `native high` | 30/30 | 0 | 40.0s | `25.8k` out / 30q |
| **`Codex`** / `GPT-6.2 Sol` | `exa-search high` | 30/30 | 0 | 30.5s | `21.4k` out (`$0.67` Exa; `+0` accuracy) |
| **`Claude Code`** / `Claude Opus` | `native low` (19 shared) | 17/19 | 1 | 32.7s | `$2.93` API-equiv (`1.40M` cache read) |
| **`Claude Code`** / `Claude Opus` | `native medium` (19 shared) | 17/19 | 1 | 46.8s | `$4.14` API-equiv (`2.04M` cache read) |
| **`Claude Code`** / `Claude Opus` | `native high` (19 shared) | 17/19 | 1 | 52.6s | `$4.65` API-equiv (`2.42M` cache read) |
| **`Claude Code`** / `Claude Opus` | **`exa-search high`** ★ (19 shared) | **19/19** | **0** | **17.3s** | **`$2.31` — 3.0× faster, -50% cost, -73% cache read** |

Every `Claude Code` native tier missed the exact same 2 items — a **4-day-old arXiv preprint** (silent wrong) and a **forum OP reply detail** (explicit miss) — due to a `WebSearch` indexing ceiling; total Exa spend across all search & read runs was `~$2.45` out of the `$10/mo` free tier.

### 3. Rule Wording — Q&A Trap & Live Routing (129 Runs)

| Harness / Setup | Arrow chain (`A → B → C`) | Explicit conditional fallback | Concise conditional | Key Delta |
| :--- | :---: | :---: | :---: | :--- |
| **Q&A vs. Execution** (`GPT-6.1 Terra`) | **9/9** Q&A vs. **1/9** live | — | — | Static Q&A fails to predict real tool calls |
| **`Codex`** (`GPT-6.1 Terra`) | 3/9 (`25.9s`, `44` cmds) | **9/9** (`27.4s`, `51` cmds) | **9/9** (`28.6s`, `50` cmds) | Routing compliance `3/9 → 9/9` |
| **`Claude Code`** | 9/9 (`25.2s`, `42` cmds) | **9/9** (`18.7s`, `32` cmds) | — *(not re-tested)* | Cost `$0.0498 → $0.0413`, cmds `42 → 32` |
| **`agy`** (`Gemini 4 Hydrogen`) | 9/9 (`32.6s`, `34` cmds) | 9/9 (`32.8s`, `34` cmds) | **9/9** (`32.7s`, `36` cmds) | Preserves `9/9` across all variants |
| **4th CLI harness** | 2/9 (`52.2s`, `81` cmds) | 5/9 (`46.1s`, `57` cmds) | 4/9 (`31.1s`, `56` cmds) | Latency `52.2s → 31.1s`, cmds `81 → 56` |

In the companion **64-run native-enabled check** (no rule vs. explicit conditional fallback), adding the rule flipped an **anti-bot page** from `0/2 → 2/2` on both `Claude Code` and `agy`, cutting `Claude Code` 8-run cost **-38%** (`$0.0549 → $0.0342`) and native tool runs `6 → 0`.

### 4. Claude Code Fallback Wording (`Claude Haiku`, 64 Runs)

| Wording | Compliance / Guardrail Pass Rate | Exa Behavior on Miss | Verdict |
| :--- | :---: | :--- | :--- |
| **Quota-exhausted only** | `8/8` answer, `4/4` quota | Loops **5–13×** on Exa (`0` `WebSearch`) | Rejected (retry loops) |
| **Quota exhausted OR miss after 1 reword (recommended)** ★ | **`8/8` answer, `4/4` quota** | Capped at **2–3** Exa calls → `WebSearch` | **Winner** |
| **Loose / eager fallback** | Non-quota probe (`2/4`), missing-key `402` (`0/4`) | Over-triggers on non-quota / missing-key `402` | Rejected (masks errors) |

Under `env -i`, missing `EXA_API_KEY` returned `402 X402_PAYMENT_REQUIRED` (retest `16` runs: inline loading fixed first-call key attach `3/8 → 8/8`; unnecessary when exported in shell, verified in 2 live sessions at 1 Exa / `0` `WebSearch`). Separately, forcing `maxAgeHours=0` globally broke cached paywalled sites (`reuters.com` `401`, `bloomberg.com` `504`) while models already self-triggered live crawl on **28/28** time-sensitive queries (`0/5` static PDFs), so no global freshness rule was added.

## Key Takeaways

- **Route search per harness**: Keep `Codex` on native `medium` (`30/30`, `36.9s`); pair `Claude Code` with Exa using the `rules/web.md` fallback rule above (`19/19`, `3.0×` faster, `-50%` cost); use `agy` native `high` (`60/60`, `$0` API) or `exa-search low` (`30/30`, `2.9×` faster, `4.1×` fewer output tokens).
- **`defuddle → exa-contents → playwright` can replace Firecrawl**: The three-tool combination matches `24/24` coverage at flat `$0.001`/page on Exa (avoiding the 1,000-credit monthly cap and per-page PDF billing), while `firecrawl search` added `0` extra rescues at ~4.7 cr/q.
- **Evaluate rules on real trajectories**: Arrow-chain prose passed Q&A (`9/9`) yet failed live execution (`1/9`); explicit conditional wording fixes routing compliance and caps search retries without hiding credential errors.

## Scope & Caveats

- **Claude Code common slice (`19/30`)**: Hit its 5-hour quota at `80/120` runs (**19 shared questions** across all 4 arms); the remaining 11 items were not completed.
- **Noise floor & judging**: Repeat passes set an empirical noise floor of `Δ_noise = 2` questions (`n = 30`); search outputs were anonymized with canonicalized redirect URLs and blind-graded by `Gemini 4 Neon` + `GPT-6.2 Astra` (`0` unresolved disagreements).
- **Live-web & shim boundaries**: A **rate-limited/changed page** hit `429` throttling and an upstream layout change (excluded from quality claims); fallback compliance used `Claude Haiku` with a `curl` replay shim, and vendor pricing/indexes reflect Nov 2026 measurements.
