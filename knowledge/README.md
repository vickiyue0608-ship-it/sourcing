# 成本分析 Agent 知识库

本目录用于扩展成本分析 Agent 的知识和数据源。

## 如何添加新数据源

1. 在 `tools/` 目录下创建新的工具文件（继承 `BaseTool`）
2. 在 `agents/cost_agent.py` 中将新工具注册到 Agent 的 `tools` 列表
3. 在 `crew/srm_crew.py` 的成本分析任务描述中添加对新工具的使用说明

## 如何添加市场数据账号

1. 在 `.env` 中添加新的账号密码环境变量
2. 在 `config.py` 中添加对应的配置项
3. 在 `tools/market_price.py` 中添加新数据源的抓取逻辑

## 后续计划

- 对接隆众资讯（需要 Playwright 登录）
- 对接真实历史采购数据库
- 添加行业分析报告数据源
