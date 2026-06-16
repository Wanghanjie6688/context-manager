# Context File Schema / 上下文文件结构
Use this schema for task-centric handoffs. Keep it valid YAML and concise enough for another agent to scan quickly.

`ailog/` should carry two layers:
- `project_overview.yaml` for shared project state
- `tasks/*.yaml` for one task per file

## Project Overview

```yaml
project: ""
context: ""
status: unknown
summary: ""
next_steps: []
shared_blockers: []
active_tasks:
  - task_id: ""
    title: ""
    status: not_started
    owner: ""
    summary: ""
    parent_task_id: ""
    priority: medium
    updated_at: ""
decisions:
  - at: ""
    decision: ""
    reason: ""
    impact: ""
    source:
      model: unknown
      platform: unknown
todo:
  - task: ""
    priority: medium
    status: pending
    notes: ""
milestones:
  - at: ""
    event: ""
    summary: ""
updated_at: ""
source:
  model: unknown
  platform: unknown
```

## Task Card

```yaml
task_id: ""
title: ""
parent_task_id: ""
owner: ""
status: not_started
summary: ""
next_steps: []
blockers: []
recent_sessions:
  - at: ""
    task_id: ""
    task: ""
    status: unknown
    summary: ""
    outputs: []
    changed_files: []
    next_steps: []
    source:
      model: unknown
      platform: unknown
updated_at: ""
source:
  model: unknown
  platform: unknown
```

## Task Archive

```yaml
task_id: ""
title: ""
archive:
  - period: ""
    summary: ""
    sessions:
      - at: ""
        task_id: ""
        task: ""
        status: unknown
        summary: ""
        outputs: []
        changed_files: []
        next_steps: []
        source:
          model: unknown
          platform: unknown
```

Notes:
- `project_overview.yaml` is the shared entry point.
- Each task card is the handoff unit.
- Use `handoff_pending` when a task is paused but not finished.
- Keep task history in the task card; archive only when the card gets noisy.
