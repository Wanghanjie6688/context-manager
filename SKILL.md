---
name: context-manager
description: Lightweight project context handoff protocol for AI-to-AI continuity. Use when the user asks to read, create, update, save, summarize, restore, or continue project context across model/tool switches; when a project_context.yaml file is present; or when meaningful project work needs durable handoff state such as current progress, recent history, decisions, todos, milestones, or archive summaries. 适用于跨模型/跨工具的项目上下文交接与续作。
---

# Context Manager

Use this skill as a project handoff protocol, not as a full conversation logger. Preserve the facts another AI needs to continue work: current state, recent progress, key decisions, next steps, blockers, and compact history.

将本 skill 视为“项目交接协议”，而不是“完整聊天记录器”。重点保留下一位 AI 真正需要的事实：当前状态、最近进展、关键决策、下一步、阻塞项，以及紧凑历史。

## Core Artifacts / 核心文件

- Primary context file: `ailog/project_context.yaml` under the relevant project root.
- Optional archive file: `ailog/project_context.archive.yaml` in the same directory.
- Helper script: `scripts/update_context.py` for deterministic `init`, `read`, `update`, and `archive` operations.
- Schema details: read `references/schema.md` when creating or repairing a context file.
- Examples: read `references/examples.md` when you need a concrete pattern for code or research projects.

主文件固定放在项目根目录的 `ailog/` 文件夹下，用于交接当前工作；归档文件也放在同一个文件夹中，用于保存更老的摘要历史。优先通过 `scripts/update_context.py` 统一读写，减少不同 AI 手写 YAML 时的格式漂移。创建或修复结构时看 `schema.md`，想快速套用模式时看 `examples.md`。

## Trigger Phrases / 触发短语

Strong trigger phrases:

- `context init`
- `context read`
- `context update`
- `context archive`

Natural language triggers:

- `initialize project context`
- `read project context`
- `update project context`
- `save this progress to project context`
- `continue from project_context.yaml`
- `continue from ailog/project_context.yaml`
- `archive old context history`

建议在跨 AI 工具切换时优先使用固定短语。最稳的四句就是：`context init`、`context read`、`context update`、`context archive`。

## Operating Rules / 运行原则

- Store project facts, not raw chat transcripts.
- Prefer concise summaries over exhaustive logs.
- Keep `current_state` immediately useful for the next agent.
- Keep model and platform as source metadata only; do not make them the main content.
- Preserve important history through `recent_sessions`, `decisions`, `milestones`, and archive summaries.
- Redact secrets, credentials, private tokens, and unnecessary personal data.
- Do not invent unknown metadata. Use `unknown` when the model, platform, or timestamp is unavailable.

规则上尽量做到：记录“项目事实”，不记录“逐轮聊天”；记录“可接手信息”，不记录“展示型细节”。

## Read Protocol / 读取流程

When asked to continue, inspect, or restore project context:

1. Locate `ailog/project_context.yaml` under the current project root. If multiple project roots are plausible, choose the closest relevant one and mention that assumption.
2. If the file does not exist, say that no context file exists yet. Create one only when the user asks to initialize/save context or when the current task clearly requires persistence.
3. Read `current_state` first and use it as the handoff summary.
4. Read the latest 1-3 entries in `recent_sessions` for immediate history.
5. Read `todo`, `blockers`, and relevant `decisions` before continuing work.
6. Read `milestones` only when the task requires project history or phase awareness.
7. Read `ailog/project_context.archive.yaml` only for older history, audits, retrospectives, or when recent context is insufficient.

After reading, summarize the current task, blockers, and next action before doing substantial follow-up work.

读完之后，先用一两句话确认：当前任务是什么、卡点是什么、下一步准备做什么，再继续深入工作。

When the helper script is available, prefer:

```bash
python scripts/update_context.py read --root .
```

如果脚本存在，优先用脚本读取，这样不同工具看到的摘要格式会更一致。

## Write Protocol / 写入流程

When asked to save/update context, or after meaningful work that should be persisted:

1. Update `current_state` with the active task, status, next steps, blockers, updated time, and source metadata.
2. Append one concise `recent_sessions` entry describing what changed, what was produced, and what remains.
3. Add a `decisions` entry only for stable choices that affect future work.
4. Add or update `todo` items so the next agent can act without rereading the conversation.
5. Add a `milestones` entry only for phase changes, releases, major deliverables, or irreversible project events.
6. Avoid storing raw conversation turns, temporary speculation, or noisy debugging details.
7. Keep file formatting valid YAML and preserve existing user-authored content unless it is clearly obsolete or being compacted.

写入时优先更新“可交接状态”，不要把整段讨论直接落盘。一次 session 一条简洁记录通常就够了。

When the helper script is available, prefer:

```bash
python scripts/update_context.py update --root . --task "..." --status in_progress --summary "..." --next-step "..." --model "..." --platform "..."
```

统一脚本能显著减少不同 AI 在字段顺序、列表格式、空值处理上的漂移。

## Initialization / 初始化

When creating `ailog/project_context.yaml`, use the minimal schema from `references/schema.md`. Fill only what is known:

- `project`
- `context`
- `current_state`
- `recent_sessions`
- `decisions`
- `todo`
- `milestones`

If project details are unclear, create placeholders with `unknown` or empty lists instead of guessing.

如果项目细节还不明确，宁可写 `unknown` 或空列表，也不要编造。

When the helper script is available, prefer:

```bash
python scripts/update_context.py init --root . --project "..." --context "..."
```

## Compaction And Archive / 压缩与归档

Keep the primary file optimized for handoff:

- Keep roughly the latest 10 meaningful `recent_sessions` in `ailog/project_context.yaml`.
- Move older session summaries into `ailog/project_context.archive.yaml` grouped by week, month, or project phase.
- Keep long-lived `decisions` and `milestones` in the primary file if they still affect current work.
- Remove completed `todo` items from the active list after they are captured in a session or milestone.
- If the primary file becomes hard to scan, compact repeated sessions into one summary before adding new entries.

Archive entries should remain summarized. Do not archive full transcripts unless the user explicitly asks for audit-grade records.

主文件应该始终易读；一旦最近 session 太多，就把旧内容汇总后移入归档，而不是无限追加。

When the helper script is available, prefer:

```bash
python scripts/update_context.py archive --root . --keep 10
```

## History Policy / 历史保留策略

History is preserved at different detail levels:

- Immediate history: `recent_sessions` in the primary file.
- Stable history: `decisions` and `milestones` in the primary file.
- Older working history: summarized entries in `ailog/project_context.archive.yaml`.
- Raw conversation history: do not store by default.

也就是说，历史会保留，但按层次保留：近历史放主文件，远历史放归档，原始聊天默认不存。

## User-Facing Behavior / 面向用户的行为

For read requests, report the project state briefly and identify the next practical step.

For save/update requests, update the files directly when possible and report what was captured.

For ambiguous requests, make a reasonable assumption based on the nearest project root. Ask only when writing to the wrong project would be likely or costly.

对用户来说，这个 skill 的体验应该是：先快速恢复项目状态，再继续做事；需要保存时，自动把这次成果整理成可交接的项目快照。

## Default Habit / 默认工作习惯

Use this three-step routine across AI tools:

1. Before substantial work, run `context read` or read `ailog/project_context.yaml`.
2. After meaningful progress, run `context update` or update the context file.
3. When recent history becomes noisy, run `context archive`.

这三步是实现“跨 AI 无缝衔接”的核心习惯：

1. 开始前先读
2. 完成后再写
3. 变长后归档
