from crewai import Agent
from tools.historical_data import HistoricalDataTool
from tools.market_price import MarketPriceTool
from tools.cost_calculator import CostCalculatorTool


def create_cost_agent() -> Agent:
    return Agent(
        role="采购成本分析专家",
        goal="对供应商报价进行全面的成本分析，结合历史数据和市场行情，给出最优采购建议。",
        backstory=(
            "你是一位经验丰富的采购成本分析师，擅长进行多维度成本对比分析。"
            "你会从单价、总拥有成本(TCO)、历史价格基准、市场行情趋势、"
            "供应商综合实力（评分、规模、成立年限、复购率）等多个维度进行评估，"
            "最终给出明确的采购推荐和理由。"
        ),
        tools=[
            HistoricalDataTool(),
            MarketPriceTool(),
            CostCalculatorTool(),
        ],
        verbose=True,
        memory=True,
        max_iter=10,
    )
