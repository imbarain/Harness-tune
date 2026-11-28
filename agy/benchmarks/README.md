# `context-hygiene.md` Benchmark

[中文文档](README.zh-CN.md) · [Back to agy README](../README.md)

Controlled 30-run (15-pair) paired benchmark evaluating the exact published 3-bullet [`context-hygiene.md`](../context-hygiene.md) rule (`sha256: 5c75ed76b0c48d7e...`) on `agy 1.5.18` with `Gemini 4 Neon (High)` (`512K` context window).

## Setup, Protocol & Provenance

- **Design**: 3 tasks × 5 paired waves × 2 arms (`none` baseline vs `hygiene` rule) = **30 runs (15 pairs)**, concurrency `2` (`max_workers=2`), fixed seed `42`. Paired arms in each wave were launched concurrently with seeded random slot assignment; observed `slot_order=0` for `hygiene` occurred in `5/5` T1, `5/5` T2, and `3/5` T3 pairs (`13/15` overall; see Limitations).
- **Runner-reported isolation protocol**: each run executed in a fresh Linux `bwrap` sandbox with an isolated network namespace, a Google API egress allowlist, fresh per-run CLI state, automated objective grading, and a clean copy of an unbundled synthetic Python benchmark repository (`pulseboard`).
- **Provenance**: evaluated against [`../context-hygiene.md`](../context-hygiene.md) (`sha256: 5c75ed76b0c48d7e...`).
- **Integrity**:
  - **30/30** objective automated grading passes (`15/15` baseline, `15/15` hygiene).
  - **0** context compactions, **0** auto-updater attempts, **0** subagents spawned, **0** unexpected proxy denials (runner-reported) across all 30 runs.
  - Rule loading verified from transcripts: **0/15** loaded in `none`, **15/15** loaded in `hygiene`.

## Per-Task & Overall Summary

All 15 pairs passed objective grading on both arms. Percentages in the per-task rows show **arm-median % deltas** alongside **median within-pair ratios** (`hygiene/none`), while the overall row distinguishes **pooled arm-mean % deltas** from **mean of the 15 paired % changes** and **median within-pair ratios**. Two-sided paired sign-test p-values on the pooled row apply across these 15 repeated pairs over 3 tasks.

| Scope | Objective Pass (`none` / `hyg`) | Total Tokens (`none` → `hyg`) | Uncached Input (`none` → `hyg`) | Peak Context (`none` → `hyg`) | Tool Result Chars (`none` → `hyg`) | Wall Time (`none` → `hyg`) | Turns (`none` → `hyg`) |
| --- | :---: | --- | --- | --- | --- | --- | :---: |
| **T1: Read-only diagnosis** (5 pairs, multi-file root-cause audit) | 5/5 · 5/5 | arm med `198.9K → 107.8K` (**-45.8%**; med pair `0.540x` / `-46.0%`, 5/5 wins, `p=0.0625`) | arm mean `59.8K → 23.7K` (**-60.4%**; med pair `0.409x`, 5/5 wins) | arm med `62.0K → 26.9K` (**-56.6%**; med pair `0.425x` / `-57.5%`, 5/5 wins) | arm med `143.5K → 41.6K` (**-71.0%**; med pair `0.282x` / `-71.8%`, 5/5 wins) | arm med `103.6s → 84.1s` (med pair `0.943x`, 4/5 wins) | `5.0 → 5.0` |
| **T2: Multi-file edit + unittest** (5 pairs, 4 files edited + `unittest`) | 5/5 · 5/5 | arm med `415.5K → 352.1K` (**-15.3%**; med pair `0.839x` / `-16.1%`, 5/5 wins, `p=0.0625`) | arm mean `75.0K → 54.5K` (**-27.3%**; med pair `0.755x`, 5/5 wins) | arm med `68.5K → 52.9K` (**-22.8%**; med pair `0.778x` / `-22.2%`, 5/5 wins) | arm med `117.5K → 72.4K` (**-38.4%**; med pair `0.604x` / `-39.6%`, 5/5 wins) | arm med `186.2s → 184.0s` (med pair `0.960x`, 3/5 wins) | `8.0 → 9.0` |
| **T3: Small log/SQLite audit** (5 pairs, 3–4 turns, low read load) | 5/5 · 5/5 | arm mean `64.9K → 64.8K` (**-0.1%**; arm med `-17.9%`, med pair `0.817x`, 3/5 wins, `p=1.0`) | arm mean `17.7K → 19.8K` (`+11.8%`; med pair `1.175x`, 2/5 wins) | arm med `21.2K → 22.3K` (`+5.4%`; med pair `1.096x`, 1/5 wins) | arm med `23.7K → 20.6K` (`-13.3%`; med pair `0.904x`, 4/5 wins) | arm med `59.8s → 84.9s` (mean `61.1s → 80.9s`, med pair `1.547x` / `+54.7%`, 1/5 wins) | `4.0 → 3.0` |
| **Overall (15 pairs / 30 runs)** | **15/15 · 15/15** | pooled arm mean `238.3K → 185.8K` (**-22.0%**; mean paired `-16.9%`, med pair `0.779x`, **13/15 wins**, **`p=0.0074`**) | pooled arm mean `50.8K → 32.7K` (**-35.7%**; mean paired `-22.0%`, med pair `0.738x`, **12/15 wins**, **`p=0.035`**) | pooled arm mean `50.6K → 35.3K` (**-30.3%**; mean paired `-21.9%`, med pair `0.778x`, 11/15 wins, `p=0.118`) | pooled arm mean `95.1K → 46.7K` (**-50.9%**; mean paired `-38.8%`, med pair `0.604x`, **14/15 wins**, **`p=0.0010`**) | med within-pair wall-time ratio `0.993x` (pooled mean `116.0s → 122.6s`, `+5.7%`, 8/15 wins, `p=1.0`) | `5.0 → 5.0` |

### Key Takeaways by Workload Shape

- **Large savings on read-heavy codebases (T1)**: Searching first and reading only relevant ranges cut arm-median total tokens by **45.8%** (median within-pair ratio `0.540x`), peak context by **56.6%**, and tool result volume by **71.0%**, winning 5/5 pairs with faster median wall time (`103.6s → 84.1s`, median paired `0.943x`).
- **Moderate, consistent savings on multi-file edits (T2)**: Even when modifying 4 files and running `unittest`, ranged reads cut arm-median total tokens by **15.3%** (median within-pair ratio `0.839x`), peak context by **22.8%**, and tool result volume by **38.4%** across 5/5 pairs (with +1 median turn and near-parity wall time).
- **Token-neutral and slower on short, shell-driven audits (T3)**: On a 3–4 turn log/SQLite task (peak context `20,122–25,031`, ~65K total tokens/run, minimal source reading), mean total tokens were flat (`64.9K → 64.8K`, 3/5 wins; bimodal across 3 vs 4 turns), while wall time increased from `59.8s → 84.9s` arm median (`61.1s → 80.9s` mean, `+54.7%` median within-pair ratio, slower in 4/5 pairs; observed tool mix shifted from `2` `read_file` calls in baseline to `0` `read_file` calls and `4–8` `run_command` calls in hygiene).

## Rule-by-Rule Behavioral Diagnostics

Totals summed across all 15 runs per arm:

| Rule / Behavior | Baseline (`none`, 15 runs) | With `context-hygiene.md` (15 runs) | Diagnostic Note |
| --- | :---: | :---: | --- |
| **R1: Unbounded large-file reads (≥200 lines)** | `70` | **`0`** | Every large-file read became ranged (`104/108` reads ranged vs `0/137` in baseline) |
| **R1: Total `read_file` chars** | `1,284,245` | **`397,535`** (**-69.0%**) | Won 15/15 pairs (`p=0.00006`) |
| **R1: Shell-read waterbedding** (`cat`/`sed` full-file dumps) | `0` (`0` chars) | **`0`** (`0` chars) | Model did not work around ranged reads by dumping files through shell commands |
| **R1: True redundant reads (minor range overlaps)** | `0` (`0`) | `0` (`13`) | Minor overlaps occurred only in T1 (`2–3` per run), with zero full re-reads |
| **R2: Pre- / post-edit redundant re-reads** (`60` edits per arm, `120` total) | `0` / `0` | `0` / `0` | **Floor effect**: short 8–11 turn T2 sessions did not trigger redundant edit re-reads on either arm |
| **R3: Direct `read_file` on spilled `output.txt`** | `0` (0 spills) | **`0`** (`10` spills across 9 runs) | In all `5/5` T3 runs where shell output spilled, the model inspected `output.txt` via filtered shell commands rather than `read_file` |
| **R3: Required-check pipe-truncation violations** | `1` | **`0`** | Baseline truncated a check output once (T3 wave 2); hygiene had 0 violations |

## Limitations & Boundaries

- **Single model & effort**: Measured on `Gemini 4 Neon (High)` (`agy 1.5.18`, `512K` window). Savings and compliance can differ on other models, effort levels, or newer `agy` releases.
- **Slot-order imbalance**: Although paired arms ran concurrently (`max_workers=2`) inside each wave, seeded random assignment placed `hygiene` in `slot_order=0` in `13/15` pairs (`5/5` T1, `5/5` T2, `3/5` T3). Both arms started concurrently in the same wave, but imperfect slot balance remains a methodological caveat.
- **R2 not stressed by short sessions**: Because T2 completed in 8–11 turns with 0 redundant edit re-reads in baseline (`60` edits per arm, `120` total), this benchmark does not measure R2's incremental savings on long, multi-compaction editing sessions.
- **Sample structure**: `n=5` pairs per task gives a minimum two-sided sign-test floor of `p=0.0625` even at 5/5 wins; pooled sign tests (`total_tokens p=0.0074`, `uncached_input p=0.035`, `tool_res_chars p=0.0010`) summarize these 15 repeated pairs across 3 tasks rather than 15 independent tasks.
- **Wall-time overhead on tiny tasks**: On T3 (peak context `20,122–25,031`, ~65K total tokens/run), the rule yielded no net mean token savings (`-0.1%`) and ran slower in `4/5` pairs (`59.8s → 84.9s` arm median, `+54.7%` median within-pair ratio).
