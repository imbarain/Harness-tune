# agy Harness Toolkit

[中文文档](README.zh-CN.md) · [Back to Harness-tune](../../README.md)

Written for AI agents (or operators) installing and maintaining the `agy` CLI harness. Covers `agy` CLI harness behavior only — no model-selection advice, and no Desktop app (`Antigravity.app`) support. Every component is modular and optional: adopt the full set or install only the pieces you need.

## 1. Scope & Components

- **Supported platforms**: Linux x86-64 ELF and macOS arm64 Mach-O `agy` CLI (macOS automatically runs ad-hoc `codesign` after patching).
- **Prerequisites**: Python 3.11+ (standard library only; macOS system `python3` is too old and needs a separate install), `rg` (ripgrep, recommended for the hygiene rule; `git grep -n` works as a fallback in Git repos), and the native `agy` CLI binary. `uv` and `jq` are optional (the rule prefers them when installed).

| File | Target Location | Purpose |
| --- | --- | --- |
| `patch-context.py` | Checkout / package dir | CLI binary patcher (disables Clearcut telemetry uploads) |
| `agy-update.sh` | Checkout / package dir | Wraps `agy update` and re-applies the patch after an upgrade |
| `context-hygiene.md` | `~/.gemini/config/rules/context-hygiene.md` | Curbs full-file reads, redundant re-reads, and reading spilled output logs |
| `settings-snippet.json` | Merged into `~/.gemini/antigravity-cli/settings.json` | Permission defaults, cross-workspace access, adaptive color scheme, `/resume` grouping, disabled feedback surveys, status line and title hooks |
| `statusline.py` | `~/.gemini/antigravity-cli/statusline.py` | Status bar: fixed 1M-scale usage bar, reduced-window badge, model name, 5h/1w quota (Gemini and third-party Claude/GPT buckets), compaction count |
| `title.py` | `~/.gemini/antigravity-cli/title.py` | Terminal/tab title: fills in missing generated titles for new sessions |

You can run directly from a Git checkout (`cd harness/agy`), or copy/extract this directory to a fixed local path (examples below use `~/.local/share/agy-share/`).

## 2. Harness Issues Addressed

- **Client-side Clearcut telemetry uploads**: Disables `clearcut.(*Client).Log` and `handleUpstreamClearcutForwarding` via early-return entry patches.
- **Silent background auto-updates overwriting patches**: Export native `AGY_CLI_DISABLE_AUTO_UPDATE=true` (only literal `true` is recognized) in your shell environment, and update manually through the wrapped `agy update` command so patches are re-applied.
- **Custom auto-compact threshold**: Since `agy 1.5.15`, native `AGY_CLI_AUTO_COMPACT_OVERRIDE` works on eligible models (accepts `700000`, `600K`, `0.6M`, `80%`, etc., capped at the model's own window) with no binary patch required; native `/context` and `/model` both reflect the active threshold.
- **Context-bloat habits**: Built-in prompts encourage whole-file reads, spilled command output lands in `output.txt` tempting the model to read it verbatim, and models habitually re-read files around edits. `context-hygiene.md` explicitly overrides the whole-file guidance and enforces filtering at the source (benchmark summary in Section 5).
- **Interaction & display**: Reduces confirmation interruptions, groups `/resume` by workspace, and restores live tab titles and an accurate status bar.

## 3. Installation

Follow the steps in order, skipping any optional component you do not want (for example, skip step 4 and the `agy()` wrapper in step 9 if you do not want the binary patch, or install only `context-hygiene.md` for context savings). Sections 4 and 5 explain each step in detail.

1. Clone or check out this repository and `cd harness/agy` (or extract an archive to a fixed directory such as `~/.local/share/agy-share/` and `cd` into it). Run the commands below from this directory.
2. Check `python3` (≥3.11), `rg` (or `git grep`), and the native `agy` binary path; back up the original `agy` binary (the patcher does not create backups) and `~/.gemini/antigravity-cli/settings.json`.
3. Exit all running `agy` processes so `agy` does not overwrite `settings.json` on startup/exit and the patched binary takes effect cleanly on the next launch; keep them closed until step 7 finishes.
4. Apply the binary patch (optional):

   ```bash
   (
     python3 patch-context.py --mode check && exit 0
     rc=$?
     if [ "$rc" -ne 1 ]; then
       printf 'patch check failed (exit %s)\n' "$rc" >&2
       exit "$rc"
     fi
     python3 patch-context.py --mode apply && python3 patch-context.py --mode check
   )
   ```

   If the first `check` exits `0`, skip `apply`; if it exits `1`, run `apply` and then `check`, which must return `0`. If any step exits `2`, stop immediately and report it — never force-replace the binary. **Note**: `check` only inspects the two Clearcut patch sites; run it against an unmodified official `agy` binary.
5. Install `context-hygiene.md` (optional): run `mkdir -p ~/.gemini/config/rules` and copy `context-hygiene.md` to `~/.gemini/config/rules/context-hygiene.md`.
6. Install display hooks (optional): run `mkdir -p ~/.gemini/antigravity-cli` and copy `statusline.py` and `title.py` to `~/.gemini/antigravity-cli/`. If you place these scripts elsewhere, also update their paths in `settings-snippet.json` before step 7.
7. Merge `settings-snippet.json` (preserving unrelated keys; optional — remove any keys for components you skipped):

   **Permission warning**: `settings-snippet.json` sets `"toolPermission": "always-proceed"` and `"allowNonWorkspaceAccess": true`, which skips per-call confirmations and allows cross-workspace access (trusted environments only). If you want interactive confirmation and workspace-scoped access, explicitly set `"toolPermission": "request-review"` and `"allowNonWorkspaceAccess": false` in the snippet (do not simply omit those keys, as dict merging preserves any pre-existing permissive values), check your CLI execution mode (e.g. ensure you are not running in an unattended auto-proceed mode, rather than assuming changing `toolPermission` alone overrides `auto` mode), and verify the resulting merged `~/.gemini/antigravity-cli/settings.json` after running:

   ```bash
   python3 - <<'PY'
   import json
   import os
   import tempfile
   from pathlib import Path

   target = Path.home() / ".gemini/antigravity-cli/settings.json"
   target.parent.mkdir(parents=True, exist_ok=True)
   settings = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
   snippet = json.loads(Path("settings-snippet.json").read_text(encoding="utf-8"))
   for key, value in snippet.items():
       if isinstance(value, dict) and isinstance(settings.get(key), dict):
           settings[key].update(value)
       else:
           settings[key] = value
   payload = json.dumps(settings, ensure_ascii=False, indent=2) + "\n"
   with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, prefix=".settings.", delete=False) as fh:
       tmp = Path(fh.name)
       fh.write(payload)
   os.replace(tmp, target)
   PY
   ```

8. Self-check (if you installed `statusline.py` and `title.py`). The three commands should output in order: ① an 18% usage bar + `Gemini 4 Neon 512k` + quota (note: if `AGY_CLI_AUTO_COMPACT_OVERRIDE` is already exported in your shell, it overrides the displayed `512k` badge — place `AGY_CLI_AUTO_COMPACT_OVERRIDE=` on the right-hand side of the pipe immediately before `python3`, i.e. `... | AGY_CLI_AUTO_COMPACT_OVERRIDE= python3 ~/.gemini/antigravity-cli/statusline.py`, to verify the sample `512k` badge); ② `statusline error: JSONDecodeError`; ③ `Sample task`:

   ```bash
   printf '%s\n' '{"product":"antigravity","model":{"id":"gemini-4-neon-xhigh","display_name":"Gemini 4 Neon (XHigh)"},"context_window":{"context_window_size":512000,"current_usage":{"input_tokens":20000,"cache_read_input_tokens":160000}},"quota":{"gemini-5h":{"remaining_fraction":0.75,"reset_time":"2026-01-01T12:00:00Z"},"gemini-weekly":{"remaining_fraction":0.6}}}' | python3 ~/.gemini/antigravity-cli/statusline.py
   printf '%s\n' '{' | python3 ~/.gemini/antigravity-cli/statusline.py
   printf '%s\n' '{"conversation_title":"Sample task"}' | python3 ~/.gemini/antigravity-cli/title.py
   ```

9. Add the environment variables and `agy()` wrapper to `~/.zshrc` or `~/.bashrc` (adjust the path to your checkout or `~/.local/share/agy-share/`; skip `AGY_CLI_DISABLE_AUTO_UPDATE` and `agy()` if you did not apply the binary patch; reload with `source ~/.zshrc` or `source ~/.bashrc`, and export these variables explicitly in non-interactive scripts or CI where shell rc files are not sourced; no need to trigger a live update just to test):

   ```bash
   export AGY_CLI_DISABLE_AUTO_UPDATE=true
   # Uncomment to customize the auto-compact threshold (supports 600K / 0.6M / 80%, etc.):
   # export AGY_CLI_AUTO_COMPACT_OVERRIDE=512K

   agy() {
     if [[ ${1-} == update ]]; then
       shift
       bash "$HOME/.local/share/agy-share/agy-update.sh" "$@"
     else
       command agy "$@"
     fi
   }
   ```

10. Hand off to the user to launch `agy` and verify the installed components: status bar renders normally, a new session updates the terminal/tab title once generated, and `/context` shows the active auto-compact threshold.

## 4. Binary Patch Details

- **Exit codes**: `0` = already patched; `1` = needs patching; `2` = error or missing symbols.
- **Binary discovery**: Auto-discovers `~/.local/bin/agy` and native `agy` on `PATH`. If installed elsewhere or if `PATH` points to a wrapper script, pass `--binary /path/to/native-agy`; use `--locate --binary ...` to inspect symbol addresses when troubleshooting (exits `2` if any target symbol is missing or ambiguous).
- **Patch scope**:
  - Clearcut (`clearcut.(*Client).Log`, `handleUpstreamClearcutForwarding`): Disables Clearcut telemetry uploads and upstream forwarding via early returns. `--mode check` only verifies these two sites, so always start from an unmodified official `agy` binary.
- **macOS signing**: Runs ad-hoc `codesign` and verifies the signature after writing (patching a Mach-O binary on a non-macOS host is rejected with exit `2`). If a macOS release rejects ad-hoc signed binaries, reinstall the official `agy` binary to recover.
- **Update wrapper**: `agy-update.sh` runs `agy update` using `agy` from `PATH` and re-patches that exact binary only after a successful update. If `PATH` resolves to a wrapper script, change the `--binary` argument in `agy-update.sh` to the native binary path. Failures during update or patching are reported with their exit code.

## 5. Rules, Settings & Display Scripts

- **Rules**: `trigger: always_on` in the frontmatter of `context-hygiene.md` loads it automatically. Keep any existing `~/.gemini/config/AGENTS.md` (shared by `agy` CLI/IDE/Desktop); **do not** write to `~/.gemini/GEMINI.md` (also read by Gemini CLI).
- **Settings**:
  - `toolPermission: "always-proceed"`, `allowNonWorkspaceAccess: true`: skips per-tool confirmations and permits cross-workspace access (trusted environments only). To retain confirmations and stay inside the workspace, explicitly set `"toolPermission": "request-review"` and `"allowNonWorkspaceAccess": false` (omitting them during merge leaves any pre-existing permissive values untouched), verify your CLI execution mode (do not assume `toolPermission` alone overrides unattended `auto` execution), verify the resulting merged `~/.gemini/antigravity-cli/settings.json`, and configure `permissions.allow` as needed, e.g. `["command(pwd)", "command(ls)", "command(rg)", "command(git status)", "command(git diff)"]`. `agentMode` keeps the official default (`auto`).
  - `colorScheme: "adaptive"` (requires `agy 1.5.23+`): switches automatically between light and dark schemes following the terminal background (defaults to `light` / `dark`; override with `lightColorScheme` / `darkColorScheme` if desired).
  - `pickerGrouping: "grouped"`: groups `/resume` by workspace.
  - `showFeedbackSurvey: false`: disables proactive satisfaction survey popups.
  - `statusLine`, `title`: hooks the display scripts; if you relocate the scripts, update their paths in `settings.json`, and replace `python3` with an absolute path if `agy`'s environment cannot find it on `PATH`.
- **Display scripts**: Standard library only; open local SQLite databases read-only.
  - `statusline.py`: Usage bar uses a fixed 1,000,000-token scale (yellow at 30%, red at 50%, supports `--theme light|dark`); shows a window badge only for reduced tiers (`128k` / `256k` / `512k`); prefers the conversation SQLite DB to avoid stale post-compaction payload data and falls back to `AGY_CLI_AUTO_COMPACT_OVERRIDE` before the first turn; renders 5h/1w quota for both Gemini (`gemini-5h`, `gemini-weekly` / `gemini-argon-wtu-weekly`) and third-party Claude/GPT (`3p-5h`, `3p-weekly`) models.
  - `title.py`: Prefers `conversation_title` from the payload, falls back to `~/.gemini/antigravity-cli/conversation_summaries.db`, and defaults to `agy`.
  - Both scripts follow `ANTIGRAVITY_APP_DATA_DIR` automatically (`CONFIG_DIR` in `statusline.py` and `SUMMARIES` in `title.py` are used only as fallbacks when that variable is unset).

### `context-hygiene.md` Benchmark

In a controlled 30-run (15-pair) benchmark on `agy 1.5.18` (`Gemini 4 Neon High`, `512K`), `context-hygiene.md` preserved a **30/30** objective pass rate while cutting pooled mean total tokens by **22.0%** (`-16.9%` mean paired change; `13/15` pairs, `p=0.0074`) and pooled mean tool result volume by **50.9%** (`-38.8%` mean paired change; `14/15` pairs, `p=0.0010`), with a `0.993x` median within-pair wall-time ratio. Savings were largest on read-heavy diagnosis (`-45.8%` arm-median total tokens, `5/5` wins), moderate on multi-file editing (`-15.3%`, `5/5` wins), and roughly neutral on short 3–4 turn shell/SQLite audits (`-0.1%` arm mean, `3/5` wins). See [context-hygiene/README.md](context-hygiene/README.md) for the full per-task breakdown, rule-by-rule diagnostics, and limitations.

## 6. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Telemetry patch lost after upgrade | CLI binary replaced outside `agy-update.sh` | Exit `agy`, run `--mode check`; if exit `1`, run `apply` then `check` |
| `check` / `apply` exits `2` | Upstream symbol change, corrupt binary, or native binary not found | Stop and wait for an updated patcher; do not force-modify |
| Blank status bar or `statusline error` | Wrong Python path/version, or payload/DB schema change | Run the step 8 self-check in Section 3 and inspect stdout/stderr |
| Title stays `agy` | Title not yet generated, or `conversation_summaries.db` path/schema mismatch | Verify `ANTIGRAVITY_APP_DATA_DIR` (or fallback `SUMMARIES` in `title.py`) path/schema and confirm a title has been generated for the session |
| macOS refuses to launch patched binary | OS rejected ad-hoc code signature | Reinstall the official `agy` CLI to recover |

## 7. Headless Invocation (`agy -p`)

Headless invocation is policy-sensitive. Under consumer subscriptions, wrapping `agy` inside third-party coding agents or applications (such as invoking `agy -p` from Claude Code or Codex) is not supported, breaches Additional Terms of Service Section 6, and risks account suspension or termination; direct invocation from your own scripts or CI is supported. See the [official FAQ](https://antigravity.google/docs/faq).

In practice, normal personal use has not run into issues; avoid high-frequency automated bursts or republishing it as a public API proxy, and judge boundaries against official policy and your own account risk tolerance.
