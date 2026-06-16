---
name: context-manager
description: "进度管理 - 轻量级任务交接协议。用于跨模型、跨工具、跨会话读取、创建、更新、保存、恢复或继续项目进度；当需要让多个 agent 围绕同一项目并行处理不同问题、切换会话继续任务、或把任务拆成子任务时使用。触发词：/进度管理、context init、context read、context update、context archive。"
---

# Context Manager

Use this skill as a task-centric handoff protocol, not as a full conversation logger.

Preserve the facts another AI needs to continue work:
- shared project state
- active task list
- task card summaries
- next steps
- blockers
- durable decisions

Do not store raw chat transcripts.

## Core Artifacts

- Shared overview file: `ailog/project_overview.yaml`
- Task cards directory: `ailog/tasks/`
- Optional task archives: `ailog/archive/tasks/`
- Helper script: `scripts/update_context.py`
- Schema details: `references/schema.md`
- Examples: `references/examples.md`

Use `project_overview.yaml` for project-wide facts.

Use one task card per problem:
- `ailog/tasks/T-A.yaml`
- `ailog/tasks/T-B.yaml`
- `ailog/tasks/T-A.1.yaml`

The task card is the handoff packet.

## Trigger Phrases

Strong trigger phrases:

- `context init`
- `context read`
- `context update`
- `context archive`
- `/进度管理`

Natural language triggers:

- `initialize project overview`
- `read project overview`
- `read task card T-A`
- `update task card`
- `save this progress to task T-A`
- `continue from project_overview.yaml`
- `continue from tasks/T-A.yaml`
- `archive task history`

## Operating Rules

- Store project facts, not chat transcripts.
- Prefer concise handoff summaries over exhaustive logs.
- Keep shared facts in the overview and task-specific facts in task cards.
- Default to updating the task card, not the overview.
- Create a child task card when one problem branches into another.
- Keep model and platform as source metadata only.
- Redact secrets, credentials, tokens, and unnecessary personal data.
- Use `unknown` when metadata is unavailable.

## Read Protocol

When asked to continue, inspect, or restore project context:

1. Read `ailog/project_overview.yaml` first.
2. Identify which task card is relevant.
3. Read `ailog/tasks/T-xxx.yaml` for the active task.
4. Read the latest 1-3 `recent_sessions` in that task card.
5. Read `next_steps`, `blockers`, and overview `decisions` before continuing work.
6. Read `ailog/archive/tasks/T-xxx.archive.yaml` only when recent task context is insufficient.

After reading, briefly summarize:
- the current task
- the blockers
- the next action

When the helper script is available, prefer:

```bash
python scripts/update_context.py read --root .
python scripts/update_context.py read --root . --task-id T-A
```

## Write Protocol

When asked to save/update context, or after meaningful work that should be persisted:

1. Update the task card for the task you are actively handling.
2. Set `owner`, `status`, `summary`, `next_steps`, `blockers`, and `updated_at`.
3. Append one concise `recent_sessions` entry describing what changed and what remains.
4. Update the overview only for shared facts:
   - active task list
   - global blockers
   - durable decisions
   - milestones
   - project-level todo
5. Create a child task card when a new sub-problem should be tracked independently.
6. Avoid storing noisy debugging detail unless it changes handoff quality.

When the helper script is available, prefer:

```bash
python scripts/update_context.py update --root . --task-id T-A --status in_progress --owner Codex --summary "..."
python scripts/update_context.py update --root . --summary "project-level update"
```

## Initialization

When creating context files:

- initialize `ailog/project_overview.yaml`
- create a task card only when a concrete problem exists
- fill only known fields
- use `unknown` or empty lists instead of guessing

When the helper script is available, prefer:

```bash
python scripts/update_context.py init --root . --project "..." --context "..."
```

## Archive

Keep the main task card easy to scan:

- keep roughly the latest 10 meaningful `recent_sessions` in `ailog/tasks/T-xxx.yaml`
- move older task session summaries into `ailog/archive/tasks/T-xxx.archive.yaml`
- keep durable task summary, blockers, and next steps in the active card

When the helper script is available, prefer:

```bash
python scripts/update_context.py archive --root . --task-id T-A --keep 10
```

## Default Habit

Use this three-step routine across AI tools:

1. Before substantial work, read the overview and the relevant task card.
2. After meaningful progress, update the task card.
3. When a task card gets noisy, archive older task sessions.

One-sentence principle:

`总览管全局，任务卡管接力，子任务管分叉。`
