# Harness-tune

[中文文档](README.zh-CN.md)

Most advice on tuning AI harnesses teaches addition—piling on prompts, hooks, and plugins in the hope that bolting on one more mechanism will solve everything cleanly. In practice, that usually backfires.

This repo takes the opposite direction: **subtraction first**, paired with **highly restrained, heavily experiment-backed small adjustments** to raise AI token efficiency—where saving money is secondary, and higher work quality is the real goal.

## Agent Prompts & Experiments

Cross-harness studies live under [`agent-prompt/`](agent-prompt/):

- **Anti-Chatter** ([English](agent-prompt/anti-chatter/README.md) · [中文文档](agent-prompt/anti-chatter/README.zh-CN.md)) — Suppressing intermediate progress chatter during async tool/subagent waits (`186` valid runs across `Gemini 4 Neon` and `Claude Opus 5.5`: `-93%` to `-96%` wait chatter, `0` empty-turn errors, `100%` blocker escalation, and why hooks failed).
- **Agent-to-Agent Communication** ([English](agent-prompt/communication/README.md) · [中文文档](agent-prompt/communication/README.zh-CN.md)) — English vs. Chinese drift, end-to-end (`callee + consumer`) token cost, why over-compression backfires, and why orchestrator-side bans add a `+37%–40%` thinking tax (`399` runs across `Claude Opus 5.5`, `GPT-6.2`, and `Gemini 4 Neon`).
- **Multi-Harness Web Search & Page Reading** ([English](agent-prompt/web-search/README.md) · [中文文档](agent-prompt/web-search/README.zh-CN.md)) — Comparing search backends, effort tiers, page-reading stacks, and fallback wording across `Antigravity CLI`, `Codex`, `Claude Code`, and a fourth CLI harness (`96` page-read runs + `737` LLM runs), including how to pair Exa with Claude Code.

## Harness Toolkits

Harness-specific configs, patches, and helpers live under [`harness/`](harness/):

### `harness/agy` (Antigravity CLI)

- **Documentation**: [English](harness/agy/README.md) · [中文文档](harness/agy/README.zh-CN.md)
- **Context Hygiene Evaluation**: [English](harness/agy/context-hygiene/README.md) · [中文评测](harness/agy/context-hygiene/README.zh-CN.md)
- **Components** (all optional):
  - `harness/agy/context-hygiene.md` — Always-on rule curbing whole-file reads, redundant re-reads, and reading spilled command output logs.
  - `harness/agy/patch-context.py` & `harness/agy/agy-update.sh` — Binary patcher disabling Clearcut telemetry uploads on Linux x86-64 ELF and macOS arm64 Mach-O, plus an update wrapper that re-applies the patch.
  - `harness/agy/statusline.py` & `harness/agy/title.py` — Stdlib-only status bar (1M-scale usage bar, reduced-window badge, Gemini & third-party 5h/1w quota, compaction count) and terminal/tab title helper.
  - `harness/agy/settings-snippet.json` — Mergeable settings defaults for permissions, adaptive color scheme, `/resume` grouping, disabled feedback surveys, status line, and title hooks.

## License

[MIT](LICENSE)
