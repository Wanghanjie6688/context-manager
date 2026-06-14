# Context Examples / 示例

Use these examples as patterns, not as fixed templates.

这些例子是参考写法，不是强制模板。真实项目里可以替换字段内容，但建议保持同样的信息密度和层次。

## Code Project / 代码项目

```yaml
project: ecommerce-admin
context: FastAPI 后台管理系统。当前重点是商品搜索和权限模块。

current_state:
  active_task: 商品搜索功能开发
  status: in_progress
  summary: 已完成基础关键词搜索接口，下一步补充模糊搜索、分类过滤和索引优化。
  next_steps:
    - 实现商品名称和描述的模糊搜索
    - 增加分类过滤参数
    - 评估是否需要新增数据库索引
  blockers:
    - 需要确认生产数据量级后决定索引方案
  updated_at: 2026-06-14 16:20
  source:
    model: GPT-5
    platform: Codex

recent_sessions:
  - at: 2026-06-14 16:10
    task: 商品搜索接口初版实现
    status: completed
    summary: 完成基础关键词搜索接口，支持分页，尚未加入模糊搜索和分类过滤。
    outputs:
      - 商品搜索接口初版
    changed_files:
      - src/search.py
      - tests/test_search.py
    next_steps:
      - 补充模糊搜索测试
    source:
      model: GPT-5
      platform: Codex

decisions:
  - at: 2026-06-14 16:15
    decision: 搜索接口先基于数据库实现，不先接入 Elasticsearch。
    reason: 当前数据量不大，优先降低系统复杂度。
    impact: 后续搜索优化优先考虑 SQL 查询和索引。
    source:
      model: GPT-5
      platform: Codex

todo:
  - task: 实现模糊搜索
    priority: high
    status: pending
    notes: 覆盖商品名称和描述字段
  - task: 设计索引优化方案
    priority: medium
    status: pending
    notes: 需要结合实际查询条件

milestones:
  - at: 2026-06-14
    event: 商品搜索接口启动
    summary: 搜索功能从商品模块中拆出独立接口。
```

这个例子强调：下一位 agent 先读取 `ailog/project_context.yaml`，再看 `current_state` 和最近一条 session，就能接着推进开发。

## Research Project / 研究项目

```yaml
project: competitor-pricing-research
context: 研究竞品定价策略，为新产品套餐设计提供依据。

current_state:
  active_task: 竞品定价数据整理
  status: in_progress
  summary: 已整理 3 家竞品的套餐维度，仍缺少 2 家竞品的用量限制和企业版报价。
  next_steps:
    - 补全竞品 D 和竞品 E 的企业版报价
    - 统一套餐字段口径
    - 输出一版定价策略建议
  blockers:
    - 部分企业版价格需要销售询价
  updated_at: 2026-06-14 18:00
  source:
    model: unknown
    platform: Trae

recent_sessions:
  - at: 2026-06-14 17:40
    task: 竞品 A-C 套餐对比
    status: completed
    summary: 汇总了三家竞品的基础版、专业版和企业版功能差异，发现多数按席位和用量混合计费。
    outputs:
      - competitor-pricing.xlsx
    changed_files:
      - reports/competitor-pricing.xlsx
    next_steps:
      - 补齐缺失企业版价格
    source:
      model: unknown
      platform: Trae

decisions:
  - at: 2026-06-14 17:55
    decision: 对比维度统一为价格、席位数、用量限制、核心功能和支持级别。
    reason: 这些字段能支撑后续套餐设计。
    impact: 后续收集数据时优先补齐这五类字段。
    source:
      model: unknown
      platform: Trae

todo:
  - task: 补齐竞品 D 和 E 的企业版报价
    priority: high
    status: pending
    notes: 需要从官网或销售材料确认

milestones:
  - at: 2026-06-14
    event: 竞品定价研究启动
    summary: 明确研究目标和核心对比字段。
```

这个例子强调：研究类项目也要记录“当前分析到哪一步、缺什么数据、下一步怎么补”，而不是只保存结论。
