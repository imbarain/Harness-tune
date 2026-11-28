# Harness-tune

99% of advice on tuning AI harnesses is wrong. The only goal is token efficiency—saving money is secondary; raising work quality is what matters. A methodology backed by extensive experimental data to fit out commercial harnesses for a team of one. No gimmicks, no fragile hacks—just durable principles.

## Toolkits

### `agy` (Antigravity CLI)

- **Documentation**: [English](agy/README.md) · [中文文档](agy/README.zh-CN.md)
- **Benchmarks**: [English](agy/benchmarks/README.md) · [中文评测](agy/benchmarks/README.zh-CN.md)
- **Components** (all optional):
  - `agy/context-hygiene.md` — Always-on rule curbing whole-file reads, redundant re-reads, and reading spilled command output logs.
  - `agy/patch-context.py` & `agy/agy-update.sh` — Binary patcher disabling Clearcut telemetry uploads on Linux x86-64 ELF and macOS arm64 Mach-O, plus an update wrapper that re-applies the patch.
  - `agy/statusline.py` & `agy/title.py` — Stdlib-only status bar (1M-scale usage bar, reduced-window badge, Gemini & third-party 5h/1w quota, compaction count) and terminal/tab title helper.
  - `agy/settings-snippet.json` — Mergeable settings defaults for permissions, `/resume` grouping, status line, and title hooks.

## License

[MIT](LICENSE)
