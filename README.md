# Context Manager

> 轻量级项目交接协议，适合多 agent、多个会话、跨工具接力。

它不记录完整聊天，只记录下一位接手者真正需要的事实。

## 解决什么问题

同一个项目里，Codex、Claude Code、Trae 等工具可能同时处理不同问题，或在中途互相接力。  
Context Manager 用“任务卡”做交接包，避免上下文丢失、互相覆盖、来回翻聊天记录。

## 文件结构

```text
your-project/
└─ ailog/
   ├─ project_overview.yaml      # 全局总览
   ├─ tasks/
   │  ├─ T-A.yaml                # 单个任务卡
   │  └─ T-B.yaml
   └─ archive/
      └─ tasks/
         └─ T-A.archive.yaml     # 任务归档
```

## 使用规则

1. 先读 `ailog/project_overview.yaml`
2. 再读这次要接手的 `tasks/T-xxx.yaml`
3. 只更新自己负责的任务卡
4. 任务分叉时，新建子任务卡，例如 `T-A.1`
5. 任务完成后，再把关键结果回写总览

## 核心文件

`project_overview.yaml`
- 项目背景
- 全局状态
- 活跃任务列表
- 共享 blocker
- 关键决策
- 里程碑

`tasks/T-xxx.yaml`
- 任务目标
- 当前 owner
- 当前状态
- 已完成内容
- 下一步
- 阻塞点
- 最近会话记录

## 推荐命令

```bash
python scripts/update_context.py init --root . --project "my-project" --context "project background"
python scripts/update_context.py read --root .
python scripts/update_context.py read --root . --task-id T-A
python scripts/update_context.py update --root . --task-id T-A --status in_progress --owner Codex --summary "continue task"
python scripts/update_context.py update --root . --summary "project level update"
python scripts/update_context.py archive --root . --task-id T-A --keep 10
```

## 适用场景

- 一个项目同时开多个会话
- 不同 agent 并行处理不同任务
- 任务中途换工具继续做
- 一个问题拆出多个子任务

## 一句话原则

**总览管全局，任务卡管接力，子任务管分叉。**

