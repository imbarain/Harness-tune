# Harness-tune

[English](README.md)

市面上大部分 AI Harness 调优都在教你**做加法**——不断堆提示词、Hook 和插件，幻想随便加个机制就能完美解决问题，这往往事与愿违。

本仓库提供相反的方向：**先做减法，再辅以极其克制、经大量实验验证的少量调整**，从而提高 AI 的 Token 效率——省钱只是副产物，提升工作质量才是真正目标。

## Agent 提示词与实验

跨模型、跨 Harness 的方法论与对照实验放在 [`agent-prompt/`](agent-prompt/) 目录下：

- **防碎嘴**（[中文文档](agent-prompt/anti-chatter/README.zh-CN.md) · [English](agent-prompt/anti-chatter/README.md)）——在异步工具与子代理等待期间消除中间进度播报（`186` 次有效运行，覆盖 `Gemini 4 Neon` 与 `Claude Opus 5.5`：等待碎嘴降 `93%–96%`、`0` 空回合报错、`100%` 阻塞上报，以及为何 Hook 方案行不通）。
- **Agent 间通信**（[中文文档](agent-prompt/communication/README.zh-CN.md) · [English](agent-prompt/communication/README.md)）——中英文漂移、端到端（被调用方 + 消费方）Token 成本、过度压缩反噬与编排端禁令 `+37%–40%` 思考税（`399` 次运行，覆盖 `Claude Opus 5.5`、`GPT-6.2` 与 `Gemini 4 Neon`）。
- **多 Harness 联网搜索与页面读取**（[中文文档](agent-prompt/web-search/README.zh-CN.md) · [English](agent-prompt/web-search/README.md)）——跨 `Antigravity CLI`、`Codex`、`Claude Code` 与第四款 CLI 工具评测搜索后端、推理档位、读页工具链与回退措辞（`96` 次读页 + `737` 次 LLM 运行），含 Exa 与 Claude Code 搭配方案。

## 按 Harness 分类的工具包

具体到单个 CLI 工具的配置、补丁与脚本放在 [`harness/`](harness/) 目录下：

### `harness/agy`（Antigravity CLI）

- **使用文档**：[中文文档](harness/agy/README.zh-CN.md) · [English](harness/agy/README.md)
- **上下文卫生评测**：[中文评测](harness/agy/context-hygiene/README.zh-CN.md) · [English](harness/agy/context-hygiene/README.md)
- **组件**（均可按需选用）：
  - `harness/agy/context-hygiene.md` — 常驻规则，抑制整文件读取、编辑前后重复读盘与直接读取溢出的命令日志。
  - `harness/agy/patch-context.py` & `harness/agy/agy-update.sh` — 关闭 Linux x86-64 ELF 与 macOS arm64 Mach-O 上 Clearcut 遥测上传的二进制补丁及更新后自动重打补丁脚本。
  - `harness/agy/statusline.py` & `harness/agy/title.py` — 仅依赖标准库的状态栏（固定 1M 满格用量条、缩减档位标记、Gemini 及第三方 5h/1w 配额、压缩次数）与终端标题脚本。
  - `harness/agy/settings-snippet.json` — 可合并的默认配置片段（权限、自适应配色、`/resume` 分组、关闭满意度调查弹窗、状态栏与标题钩子）。

## 许可协议

[MIT](LICENSE)
