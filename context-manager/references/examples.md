# Context Examples / 示例

Use these examples as patterns, not as fixed templates.

## Project Overview Example

```yaml
project: ecommerce-admin
context: FastAPI 后台管理系统，当前重点是登录链路、商品搜索和报表导出。
status: in_progress
summary: 项目正在并行推进多个问题，任务交接以 task card 为准。
next_steps:
  - 检查 T-A 登录超时的修复结果
  - 评估 T-B 报表导出的性能优化方案
shared_blockers:
  - 需要产品确认登录失败时的降级提示文案
active_tasks:
  - task_id: T-A
    title: 登录超时
    status: handoff_pending
    owner: ClaudeCode
    summary: 已定位到 token 刷新后的等待逻辑，等待下一位 agent 接手收尾
    parent_task_id: ""
    priority: high
    updated_at: 2026-06-15 09:20
  - task_id: T-B
    title: 报表导出
    status: in_progress
    owner: Codex
    summary: 正在压缩导出 SQL 和下载链路
    parent_task_id: ""
    priority: medium
    updated_at: 2026-06-15 09:18
decisions:
  - at: 2026-06-15 09:00
    decision: 登录问题拆成主任务 T-A 和并发子任务 T-A.1
    reason: 主线修复和并发问题可以并行推进
    impact: Trae 只处理 T-A.1，不直接改 T-A 主卡
    source:
      model: GPT-5
      platform: Codex
todo:
  - task: 回归登录主链路
    priority: high
    status: pending
    notes: 等 T-A.1 完成后执行
milestones:
  - at: 2026-06-15
    event: 上下文协议切换
    summary: 从单一 project_context 改为 overview + task cards
updated_at: 2026-06-15 09:20
source:
  model: GPT-5
  platform: Codex
```

## Task Card Example

```yaml
task_id: T-A
title: 登录超时
parent_task_id: ""
owner: ClaudeCode
status: handoff_pending
summary: 已定位问题在 token 刷新后的等待逻辑，主修复已完成，剩余回归和兜底逻辑。
next_steps:
  - 补 retry 逻辑
  - 回归登录链路
blockers:
  - 需要确认刷新失败时的降级策略
recent_sessions:
  - at: 2026-06-15 09:12
    task_id: T-A
    task: 登录超时
    status: in_progress
    summary: Codex 完成日志排查，定位到 token 刷新后的等待问题
    outputs:
      - 初步定位报告
    changed_files:
      - src/auth/login.ts
    next_steps:
      - 补 retry 逻辑
    source:
      model: GPT-5
      platform: Codex
  - at: 2026-06-15 09:20
    task_id: T-A
    task: 登录超时
    status: handoff_pending
    summary: ClaudeCode 接手后确认修复方向，准备交回主线收尾
    outputs: []
    changed_files:
      - src/auth/retry.ts
    next_steps:
      - 回归登录链路
    source:
      model: Claude Sonnet
      platform: ClaudeCode
updated_at: 2026-06-15 09:20
source:
  model: Claude Sonnet
  platform: ClaudeCode
```

## Child Task Example

```yaml
task_id: T-A.1
title: token refresh race
parent_task_id: T-A
owner: Trae
status: in_progress
summary: 处理 token 刷新并发问题，作为 T-A 的子任务独立推进。
next_steps:
  - 复现并发条件
  - 添加互斥保护
blockers: []
recent_sessions: []
updated_at: 2026-06-15 09:22
source:
  model: unknown
  platform: Trae
```

The working habit is:
- open the overview first
- then read the specific task card
- create child task cards when a problem branches
- use the task card as the handoff packet
