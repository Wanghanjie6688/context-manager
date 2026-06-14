# Context File Schema / 上下文文件结构

Use this schema for `ailog/project_context.yaml`. Keep it valid YAML and concise enough for another agent to scan quickly.

将 `ailog/project_context.yaml` 视为“交接快照”，不是“完整日志数据库”。结构要稳定、简洁、容易扫读。

```yaml
project: ""
context: ""

current_state:
  active_task: ""
  status: unknown
  summary: ""
  next_steps: []
  blockers: []
  updated_at: ""
  source:
    model: unknown
    platform: unknown

recent_sessions:
  - at: ""
    task: ""
    status: unknown
    summary: ""
    outputs: []
    changed_files: []
    next_steps: []
    source:
      model: unknown
      platform: unknown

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
```

## Field Guidance / 字段说明

- `project`: Human-readable project name.
- `context`: Stable project background that should survive model/tool switches.
- `current_state.active_task`: The work the next agent should assume is active.
- `current_state.status`: Use `not_started`, `in_progress`, `blocked`, `completed`, or `unknown`.
- `current_state.summary`: One short paragraph describing the current handoff state.
- `current_state.next_steps`: Concrete actions, not vague goals.
- `current_state.blockers`: External dependencies, missing decisions, failing checks, or unresolved risks.
- `source.model`: Current or last-known model name. Use `unknown` if unavailable.
- `source.platform`: Tool or environment name, such as `Codex`, `Trae`, `Cursor`, or `unknown`.
- `recent_sessions`: Recent meaningful work only. Do not add one entry per chat turn.
- `outputs`: User-facing deliverables, generated docs, reports, assets, or notable results.
- `changed_files`: Project files changed during the session.
- `decisions`: Durable choices that affect future work. Do not record every minor preference.
- `todo`: Active next work. Remove or mark completed items when done.
- `milestones`: Important project events, releases, phase changes, or completed deliverables.

中文理解可以记成：

- `project`: 项目名
- `context`: 稳定背景
- `current_state`: 当前交接状态
- `recent_sessions`: 最近关键工作
- `decisions`: 长期有效决策
- `todo`: 下一步事项
- `milestones`: 阶段性里程碑

## Archive Schema / 归档结构

Use this schema for `ailog/project_context.archive.yaml` when older history needs to be retained.

```yaml
project: ""
archive:
  - period: ""
    summary: ""
    sessions:
      - at: ""
        task: ""
        summary: ""
        outputs: []
        source:
          model: unknown
          platform: unknown
    decisions: []
    milestones: []
```

Keep archive entries summarized. The archive should help reconstruct history without forcing every future agent to load old detail.

归档的目标是“保留历史脉络”，不是“让每次接手都读旧账”。因此归档内容应保持摘要化。
