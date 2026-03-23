import json
import asyncio
from crewai import Crew, Task, Process
from agents.sourcing_agent import create_sourcing_agent
from agents.cost_agent import create_cost_agent
from ws.manager import ws_manager


class SRMCrew:
    def __init__(self):
        self.sourcing_agent = create_sourcing_agent()
        self.cost_agent = create_cost_agent()

    async def run(self, requirement: str) -> dict:
        """执行采购寻源和成本分析流程"""

        sourcing_task = Task(
            description=(
                f"用户的采购需求：{requirement}\n\n"
                "请按以下步骤执行：\n"
                "1. 使用 alibaba_login 登录阿里巴巴\n"
                "2. 使用 alibaba_search 搜索相关产品，获取 Top 5 供应商\n"
                "3. 对每个供应商使用 alibaba_shop_info 获取店铺详情\n"
                "4. 对每个供应商使用 alibaba_chat 发送询价消息\n"
                "5. 使用 alibaba_collect 收集每个供应商的回复\n"
                "6. 汇总所有供应商信息和报价，以 JSON 格式返回"
            ),
            expected_output="JSON 格式的供应商列表，包含店铺信息和报价",
            agent=self.sourcing_agent,
            callback=self._on_sourcing_complete,
        )

        cost_task = Task(
            description=(
                f"用户的采购需求：{requirement}\n\n"
                "基于寻源结果，请执行以下分析：\n"
                "1. 使用 historical_data 查询该产品的历史采购价格\n"
                "2. 使用 market_price 获取相关原材料的市场行情\n"
                "3. 使用 cost_calculator 计算各供应商的 TCO\n"
                "4. 综合评估后给出采购推荐，包含推荐供应商、理由和详细分析\n"
                "5. 以 JSON 格式返回完整的分析报告"
            ),
            expected_output="JSON 格式的采购推荐报告，包含推荐供应商、理由和详细分析",
            agent=self.cost_agent,
            context=[sourcing_task],
            callback=self._on_analysis_complete,
        )

        crew = Crew(
            agents=[self.sourcing_agent, self.cost_agent],
            tasks=[sourcing_task, cost_task],
            process=Process.sequential,
            verbose=True,
        )

        # CrewAI kickoff 是同步的，放到线程池中执行
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, crew.kickoff)

        try:
            report = json.loads(str(result))
        except (json.JSONDecodeError, TypeError):
            report = {"raw_result": str(result)}

        await ws_manager.send_report(report)
        return report

    def _on_sourcing_complete(self, output):
        """寻源任务完成回调"""
        try:
            loop = asyncio.get_event_loop()
            loop.create_task(
                ws_manager.send_progress("search", "success", "寻源阶段完成，开始成本分析")
            )
        except Exception:
            pass

    def _on_analysis_complete(self, output):
        """成本分析任务完成回调"""
        try:
            loop = asyncio.get_event_loop()
            loop.create_task(
                ws_manager.send_progress("analysis", "success", "成本分析完成")
            )
        except Exception:
            pass
