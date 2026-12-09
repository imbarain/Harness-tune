# agy Harness 增强包

[English](README.md) · [返回 Harness-tune](../../README.zh-CN.md)

面向负责安装与维护的 AI Agent（或维护者）。仅处理 `agy` CLI harness 行为，不涉及模型选择建议，不支持桌面应用（Antigravity.app）。所有组件均可按需独立选用：既可完整安装，也可只取需要的部分。

## 1. 适用范围与文件清单

- **支持平台**：Linux x86-64 ELF、macOS arm64 Mach-O 的 `agy` CLI（macOS 写入后自动执行 ad-hoc `codesign`）。
- **前置依赖**：Python 3.11+（仅用标准库；macOS 自带的 `python3` 版本过低，需另装）、`rg`（ripgrep，推荐安装供规则生效；Git 仓库内也可退回 `git grep -n`）、原生 `agy` CLI 二进制。`uv`、`jq` 可选，规则在有时优先使用。

| 文件 | 目标位置 | 作用 |
| --- | --- | --- |
| `patch-context.py` | 仓库检出目录 / 包目录 | CLI 二进制补丁器（禁 Clearcut 遥测上传） |
| `agy-update.sh` | 仓库检出目录 / 包目录 | 包装 `agy update`，升级后自动重打补丁 |
| `context-hygiene.md` | `~/.gemini/config/rules/context-hygiene.md` | 约束 harness 减少整文件读取、重复读取与读取溢出日志 |
| `settings-snippet.json` | 合并进 `~/.gemini/antigravity-cli/settings.json` | 免确认权限、跨工作区访问、自适应配色、`/resume` 分组、关闭满意度调查弹窗、状态栏与标题钩子 |
| `statusline.py` | `~/.gemini/antigravity-cli/statusline.py` | 状态栏：固定 1M 满格用量条、缩减档位标记、模型名、5h/1w 配额（Gemini 及 Claude/GPT 第三方配额）、压缩次数 |
| `title.py` | `~/.gemini/antigravity-cli/title.py` | 终端/标签页标题：补齐新建会话缺失的生成标题 |

可直接从 Git 检出目录运行（`cd harness/agy`），或将本目录复制/解压到固定位置，下文示例以 `~/.local/share/agy-share/` 为例。

## 2. 本包解决的 Harness 问题

- **客户端 Clearcut 遥测上报**：通过入口提前返回禁用 `clearcut.(*Client).Log` 与 `handleUpstreamClearcutForwarding`。
- **后台静默自更新冲掉补丁**：在 shell 环境导出原生 `AGY_CLI_DISABLE_AUTO_UPDATE=true`（仅识别字面量 `true`），改由包装后的 `agy update` 手动更新并自动重打。
- **自定义自动压缩阈值**：自 `agy 1.5.15` 起，官方原生 `AGY_CLI_AUTO_COMPACT_OVERRIDE` 已支持符合条件的模型（支持 `700000`、`600K`、`0.6M`、`80%` 等，不能超过模型自身容量），无需二进制补丁；原生 `/context` 与 `/model` 均显示生效阈值。
- **上下文膨胀习惯**：内置系统提示鼓励整读大文件，命令输出超限后会落盘到 `output.txt` 诱导模型直接整段读入，编辑前后也易机械重读；由 `context-hygiene.md` 显式覆盖整读指引并约束源头过滤（实测摘要见第 5 节）。
- **交互与显示**：减少工具确认打断、`/resume` 按工作区分组、补齐实时标题与准确状态栏。

## 3. 安装步骤

按顺序执行，不需要的可选组件可直接跳过（例如不打二进制补丁可跳过第 4 步及第 9 步中的 `agy()` 包装；只控上下文可仅安装 `context-hygiene.md`）。第 4、5 节是各步骤的详细说明。

1. 克隆/检出本仓库并执行 `cd harness/agy`（或将发行归档解压至固定目录如 `~/.local/share/agy-share/` 并 `cd` 进入），后续命令均在本目录内执行。
2. 检查 `python3`（≥3.11）、`rg`（或 `git grep`）与原生 `agy` 二进制路径；备份原版 `agy` 二进制（脚本不自动备份）与 `~/.gemini/antigravity-cli/settings.json`。
3. 退出全部 `agy` 进程，避免 `agy` 在启动或退出时覆盖 `settings.json`，并确保新打补丁的二进制在下次启动时干净生效；直到第 7 步完成前保持退出。
4. 打二进制补丁（可选）：

   ```bash
   (
     python3 patch-context.py --mode check && exit 0
     rc=$?
     if [ "$rc" -ne 1 ]; then
       printf '补丁检查失败（退出码 %s）\n' "$rc" >&2
       exit "$rc"
     fi
     python3 patch-context.py --mode apply && python3 patch-context.py --mode check
   )
   ```

   首次 `check` 返回 `0` 可跳过 `apply`；返回 `1` 则 `apply` 后再 `check`，须返回 `0`。任一步返回 `2` 立即停止并报告，禁止强行替换。**注意**：`check` 仅核验 Clearcut 两处补丁，请基于未经修改的官方原版 `agy` 二进制执行本步骤。
5. 安装 `context-hygiene.md`（可选）：先执行 `mkdir -p ~/.gemini/config/rules`，再复制 `context-hygiene.md` 至 `~/.gemini/config/rules/context-hygiene.md`。
6. 安装显示钩子（可选）：先执行 `mkdir -p ~/.gemini/antigravity-cli`，再复制 `statusline.py`、`title.py` 至 `~/.gemini/antigravity-cli/`。若将脚本放到其他路径，请在第 7 步前同步修改 `settings-snippet.json` 中的命令路径。
7. 合并 `settings-snippet.json`（保留原有其他键；可选，如跳过了某些组件请先删去对应键）：

   **权限提示**：`settings-snippet.json` 默认写入 `"toolPermission": "always-proceed"` 和 `"allowNonWorkspaceAccess": true`，会跳过逐次确认并允许跨工作区访问（仅限可信环境）。如需保留交互确认并限制在工作区内，请先在片段中显式设为 `"toolPermission": "request-review"` 和 `"allowNonWorkspaceAccess": false`（切勿仅删去这两项，否则字典合并会保留既有宽松配置），**同时**确认当前 CLI 的执行模式（例如不要处于无人值守自动放行模式，勿假设仅改 `toolPermission` 就能覆盖 `auto` 模式），并在执行后核对合并生成的 `~/.gemini/antigravity-cli/settings.json`：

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

8. 自检（如已安装 `statusline.py` 与 `title.py`），三条依次应输出：① 18% 用量条 + `Gemini 4 Neon 512k` + 配额（注意：若当前 shell 已导出 `AGY_CLI_AUTO_COMPACT_OVERRIDE`，会覆盖此处显示的 `512k` 角标；需把 `AGY_CLI_AUTO_COMPACT_OVERRIDE=` 放在管道右侧紧邻 `python3` 之前，即 `... | AGY_CLI_AUTO_COMPACT_OVERRIDE= python3 ~/.gemini/antigravity-cli/statusline.py`，才能验证示例 `512k` 显示）；② `statusline error: JSONDecodeError`；③ `示例任务`：

   ```bash
   printf '%s\n' '{"product":"antigravity","model":{"id":"gemini-4-neon-xhigh","display_name":"Gemini 4 Neon (XHigh)"},"context_window":{"context_window_size":512000,"current_usage":{"input_tokens":20000,"cache_read_input_tokens":160000}},"quota":{"gemini-5h":{"remaining_fraction":0.75,"reset_time":"2026-01-01T12:00:00Z"},"gemini-weekly":{"remaining_fraction":0.6}}}' | python3 ~/.gemini/antigravity-cli/statusline.py
   printf '%s\n' '{' | python3 ~/.gemini/antigravity-cli/statusline.py
   printf '%s\n' '{"conversation_title":"示例任务"}' | python3 ~/.gemini/antigravity-cli/title.py
   ```

9. 把下面的环境变量与 `agy()` 函数写入用户的 `~/.zshrc` 或 `~/.bashrc`（按实际检出目录或 `~/.local/share/agy-share/` 改路径；若未打二进制补丁可跳过 `AGY_CLI_DISABLE_AUTO_UPDATE` 与 `agy()`；写入后执行 `source ~/.zshrc` 或 `source ~/.bashrc` 使其生效，非交互脚本或 CI 不会加载 shell rc 文件，需显式设置环境变量；无需为测试执行真实更新）：

   ```bash
   export AGY_CLI_DISABLE_AUTO_UPDATE=true
   # 如需自定义自动压缩阈值，按需取消注释（支持 600K / 0.6M / 80% 等）：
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

10. 交由用户启动 `agy` 实测已安装组件：状态栏正常、新会话生成标题后标签页更新、`/context` 显示当前自动压缩阈值。

## 4. 二进制补丁说明

- **退出码**：`0` = 已满足；`1` = 待应用；`2` = 错误/符号缺失。
- **目标定位**：默认自动查找 `~/.local/bin/agy` 与 PATH 上的原生 `agy`。若路径不同或 PATH 指向包装脚本，显式传 `--binary /path/to/native-agy`；排障时可用 `--locate --binary ...` 列出符号地址（若有目标符号缺失或歧义则返回退出码 `2`）。
- **补丁项与校验范围**：
  - Clearcut（`clearcut.(*Client).Log`、`handleUpstreamClearcutForwarding`）：通过入口提前返回禁用 Clearcut 遥测上传与代理转发。`--mode check` 仅验证这两处状态，请确保输入为未经修改的官方原版 `agy` 二进制。
- **macOS 签名**：写入后自动执行 ad-hoc `codesign` 并验证（在非 macOS 宿主机上对 Mach-O 二进制打补丁会被拒绝并返回退出码 `2`）。若某 macOS 版本拒绝运行临时签名二进制，重装官方 `agy` 恢复即可。
- **更新包装器**：`agy-update.sh` 使用 PATH 中的 `agy` 执行更新，成功后才对同一路径重打补丁。若 PATH 指向包装脚本，将 `agy-update.sh` 中的 `--binary` 参数改为原生二进制路径。更新或补丁失败时，脚本报告错误并返回对应退出码。

## 5. 规则、设置与显示脚本说明

- **规则**：`context-hygiene.md` 顶部 `trigger: always_on` 使其自动加载。保留用户已有的 `~/.gemini/config/AGENTS.md`（`agy` CLI/IDE/桌面共用）；**禁止**写入 `~/.gemini/GEMINI.md`（Gemini CLI 也会读取）。
- **设置**：
  - `toolPermission: "always-proceed"`、`allowNonWorkspaceAccess: true`：免逐次确认并允许跨工作区访问（仅在可信环境使用）。如需保留确认并限制访问范围，请显式设为 `"toolPermission": "request-review"` 和 `"allowNonWorkspaceAccess": false`（合并时省略键会保留原有宽松值），同时确认 CLI 执行模式（勿假设 `toolPermission` 单独可覆盖无人值守 `auto` 执行）、核对合并后的 `~/.gemini/antigravity-cli/settings.json`，并按需配置 `permissions.allow`，如 `["command(pwd)", "command(ls)", "command(rg)", "command(git status)", "command(git diff)"]`。`agentMode` 沿用官方默认值（`auto`）。
  - `colorScheme: "adaptive"`（需 `agy 1.5.23+`）：随终端背景明暗自动切换浅色/深色配色（默认 `light` / `dark`，可按需通过 `lightColorScheme` / `darkColorScheme` 覆盖）。
  - `pickerGrouping: "grouped"`：`/resume` 按工作区分组。
  - `showFeedbackSurvey: false`：关闭主动弹出的满意度调查提示。
  - `statusLine`、`title`：挂载显示脚本；若移动了脚本位置需同步修改 `settings.json` 中的路径；若 `agy` 环境找不到 `python3`，将其替换为绝对路径。
- **显示脚本**：均为纯标准库、只读打开本地 SQLite。
  - `statusline.py`：用量条固定 1,000,000 tokens 满格（30% 黄、50% 红，支持 `--theme light|dark`）；仅对 `128k` / `256k` / `512k` 缩减档位显示容量角标；优先读会话库防压缩后脏数据，首轮前回退读取 `AGY_CLI_AUTO_COMPACT_OVERRIDE`；同时支持 Gemini（`gemini-5h`、`gemini-weekly` / `gemini-argon-wtu-weekly`）与 Claude/GPT 第三方模型（`3p-5h`、`3p-weekly`）的 5h/1w 配额显示。
  - `title.py`：优先读载荷 `conversation_title`，缺失时查 `~/.gemini/antigravity-cli/conversation_summaries.db`，仍无则回退 `agy`。
  - 两个脚本都会自动跟随 `ANTIGRAVITY_APP_DATA_DIR`（仅在该变量未设置时回退到 `statusline.py` 的 `CONFIG_DIR` 与 `title.py` 的 `SUMMARIES`）。

### `context-hygiene.md` 实测效果

在 `agy 1.5.18`（`Gemini 4 Neon High`、`512K`）上的 30 次运行（15 对）隔离对照基准中，`context-hygiene.md` 保持了 **30/30** 客观验收全通过，同时将总 tokens 合并均值压低 **22.0%**（15 对配对变化均值 `-16.9%`；`13/15` 对胜出，`p=0.0074`）、工具结果字符合并均值压低 **50.9%**（配对变化均值 `-38.8%`；`14/15` 对胜出，`p=0.0010`），逐对耗时中位比值为 `0.993x`。分任务看，重阅读排障省幅最大（组中位总 tokens `-45.8%`，5/5 胜），多文件修改收益稳健（`-15.3%`，5/5 胜），极短的 3–4 轮命令行/SQLite 审计基本中性（组均值 `-0.1%`，3/5 胜）。完整分任务数据、逐条规则诊断与局限说明见 [context-hygiene/README.zh-CN.md](context-hygiene/README.zh-CN.md)。

## 6. 故障速查

| 症状 | 原因 | 处理 |
| --- | --- | --- |
| 升级后遥测补丁失效 | 包装脚本外替换了 CLI | 退出 `agy`，跑 `--mode check`，返回 `1` 时 `apply` 再 `check` |
| `check` / `apply` 退出码 `2` | 新版符号变更、二进制损坏或未找到原生二进制 | 停止等待适配，禁止强改 |
| 状态栏空白或 `statusline error` | Python 路径或版本不符，或载荷/数据库结构变更 | 跑第 3 节第 8 步自检查 stdout/stderr |
| 标题始终显示 `agy` | 尚未生成标题，或 `conversation_summaries.db` 路径/表结构不符 | 核对 `ANTIGRAVITY_APP_DATA_DIR`（或 `title.py` 中回退 `SUMMARIES`）的路径与表结构，并确认该会话已生成标题 |
| macOS 补丁后无法启动 | 系统拒绝 ad-hoc 签名 | 重装官方 `agy` CLI 恢复 |

## 7. 无头调用（`agy -p`）

无头调用比较敏感。官方政策：消费者订阅下，不支持把 `agy` 包装进第三方编程代理或应用（例如由 Claude Code、Codex 调用 `agy -p`），这类用法违反附加服务条款第 6 条并存在账号停用或封禁风险；用户自己的脚本或 CI 直接调用属于支持用法。见 [官方 FAQ](https://antigravity.google/docs/faq)。

实测个人自用问题不大；避免高频并发刷量或二次包装成公开 API 代理，具体边界请以官方政策与自身账号风险承受度为准。
