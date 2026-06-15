# Context Manager

> Lightweight context handoff protocol for any AI Agent.  
> 轻量级 AI 项目上下文交接协议，让不同 Agent 通过同一份 `ailog/` 上下文无缝接力。

实际 Codex skill 包位于仓库同级目录 `../context-manager/`；本目录只保留 README、许可证和 demo 等支持资料，不应作为 skill 安装目录。

[中文](#中文) | [English](#english)

---

## 中文

### 它解决什么问题？

在同一个项目中，你可能会切换不同 AI Agent 或不同模型继续工作。Context Manager 用项目根目录下的 `ailog/` 文件夹保存“下一个 Agent 继续工作真正需要的事实”，避免每次都重新解释项目背景、进度、决策和待办。

它不是聊天记录器，而是项目交接协议。

### 文件位置

```text
你的项目/
└── ailog/
    ├── project_context.yaml          # 当前状态、最近进展、决策、待办
    └── project_context.archive.yaml  # 更早的摘要历史
```

所有 Agent 都围绕这两个文件接力。

### 核心工作流

| 时机 | 触发短语 | 作用 |
|------|----------|------|
| 通用入口 | `/进度管理` | 进入项目上下文/进度管理模式 |
| 第一次使用 | `context init` | 初始化 `ailog/project_context.yaml` |
| 开始工作前 | `context read` | 读取当前项目状态 |
| 完成有效进展后 | `context update` | 保存本次进展、下一步、决策或待办 |
| 历史变长后 | `context archive` | 将旧记录摘要归档，保持主文件精简 |

### 中文触发关键词

推荐统一使用这 4 个中文关键词：

```text
/进度管理
初始化上下文
读取上下文
更新上下文
归档上下文
```

对应关系：

| 英文短语 | 中文触发关键词 | 作用 |
|---------|----------------|------|
| 通用入口 | `/进度管理` | 进入项目上下文/进度管理模式 |
| `context init` | `初始化上下文` / `初始化项目上下文` | 创建 `ailog/project_context.yaml` |
| `context read` | `读取上下文` / `读取项目上下文` / `恢复上下文` | 开始工作前读取当前项目状态 |
| `context update` | `更新上下文` / `保存进展` / `记录进展` | 完成有效工作后保存本次进展 |
| `context archive` | `归档上下文` / `归档历史` / `整理历史记录` | 将旧记录移到归档文件 |

更自然的说法也可以：

```text
先读取项目上下文，再继续这个任务。
把这次进展更新到项目上下文。
把旧的上下文历史归档一下。
初始化当前项目的上下文记录。
/进度管理
```

### Agent 使用方式

对任意 Agent，都可以使用同一组规则：

```text
Before working, read ailog/project_context.yaml.
Use it as the project handoff state.
After meaningful progress, update ailog/project_context.yaml.
Do not store raw chat transcripts.
Record only current state, recent progress, decisions, todos, blockers, and milestones.
If scripts/update_context.py is available, prefer using it for init/read/update/archive.
```

中文理解：

- 开始前先读 `ailog/project_context.yaml`
- 做完一段有效工作后再更新它
- 不保存完整聊天
- 只保存项目事实、当前状态、最近进展、决策、待办和阻塞项
- 能运行脚本时，优先用脚本，减少手写 YAML 的格式漂移

### 在 Codex 中举例

如果在 Codex 中使用，可以把实际 skill 文件夹 `context-manager/` 放入 Codex skills 目录，或在项目中显式引用：

```text
使用 .trae/skills/context-manager 这个 skill，先执行 context read。
```

常用说法：

```text
context init
context read
context update
context archive
/进度管理
```

也可以更自然：

```text
先读取 ailog/project_context.yaml，再继续当前任务。
把这次进展更新到项目上下文。
把旧历史归档一下，保留最近 10 条 session。
```

### 在其他 Agent 中举例

不同工具配置方式不同，不需要完整复制 README。推荐只复制上面的“Agent 使用方式”最小规则，再按工具放到对应的自定义指令位置。

| Agent / 工具 | 建议 |
|-------------|------|
| Codex | 可安装为 Skill，或在项目中显式引用本目录 |
| Claude Code | 放入 `CLAUDE.md` 或自定义指令 |
| Cursor | 放入 `.cursor/rules/` 或项目规则 |
| GitHub Copilot | 放入 `.github/copilot-instructions.md` |
| Windsurf / Cline / Aider / Continue / Trae | 放入对应工具的 custom instructions，并尽量调用脚本 |
| 其他 Agent | 只要能读写 `ailog/` 文件，就可以接力 |

### 辅助脚本

脚本可以让不同 Agent 的写入格式更稳定：

```bash
# 初始化
python .trae/skills/context-manager/scripts/update_context.py init --root . --project "my-project" --context "项目背景"

# 读取
python .trae/skills/context-manager/scripts/update_context.py read --root .

# 更新
python .trae/skills/context-manager/scripts/update_context.py update --root . --task "商品搜索功能" --status in_progress --summary "完成模糊搜索，下一步加分类过滤" --next-step "实现分类过滤" --model "GPT-5" --platform "Codex"

# 归档
python .trae/skills/context-manager/scripts/update_context.py archive --root . --keep 10
```

`--root .` 表示项目根目录。脚本会自动读写：

```text
ailog/project_context.yaml
ailog/project_context.archive.yaml
```

### 记录什么？

```yaml
project: my-project
context: 项目背景描述

current_state:
  active_task: 当前任务
  status: in_progress
  summary: 当前状态摘要
  next_steps:
    - 下一步行动
  blockers: []
  updated_at: 2026-06-14 16:20
  source:
    model: GPT-5
    platform: Codex

recent_sessions:
  - at: 2026-06-14 16:10
    task: 本次任务
    status: completed
    summary: 本次做了什么
    outputs: []
    changed_files: []
    next_steps: []
    source:
      model: GPT-5
      platform: Codex
```

### 设计原则

- **Agent-neutral**: 不绑定具体 Agent，任何能读写文件的工具都能接力。
- **Handoff-first**: 记录接手所需事实，不记录完整聊天。
- **Lightweight**: 主文件保持短、清晰、可快速扫读。
- **Stable**: 尽量用脚本统一读写，减少格式漂移。
- **Safe**: 不保存密钥、Token、凭证和敏感个人信息。
- **Honest**: 不确定的信息写 `unknown`，不要猜测。

---

## English

### What is this?

Context Manager is a lightweight project context handoff protocol for any AI Agent. It stores durable handoff facts in `ailog/project_context.yaml` so different tools and models can continue from the same project state.

It is not a chat logger. It records the facts needed for continuity: current state, recent progress, decisions, todos, blockers, milestones, and compact history.

### Files

```text
your-project/
└── ailog/
    ├── project_context.yaml
    └── project_context.archive.yaml
```

### Core Workflow

| Moment | Phrase | Effect |
|--------|--------|--------|
| First use | `context init` | Create `ailog/project_context.yaml` |
| Before work | `context read` | Read current handoff state |
| After progress | `context update` | Save progress, decisions, todos, and next steps |
| When history grows | `context archive` | Move older summaries to archive |

### Minimal Agent Instructions

```text
Before working, read ailog/project_context.yaml.
Use it as the project handoff state.
After meaningful progress, update ailog/project_context.yaml.
Do not store raw chat transcripts.
Record only current state, recent progress, decisions, todos, blockers, and milestones.
If scripts/update_context.py is available, prefer using it for init/read/update/archive.
```

### Helper Script

```bash
python .trae/skills/context-manager/scripts/update_context.py init --root . --project "my-project"
python .trae/skills/context-manager/scripts/update_context.py read --root .
python .trae/skills/context-manager/scripts/update_context.py update --root . --task "Feature X" --status in_progress --summary "Done with basics" --model "GPT-5" --platform "Codex"
python .trae/skills/context-manager/scripts/update_context.py archive --root . --keep 10
```

### Principles

- Agent-neutral
- Handoff-first
- Lightweight
- Stable
- Safe
- Use `unknown` instead of guessing

## License

MIT
