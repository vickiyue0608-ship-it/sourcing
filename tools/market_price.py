import json
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type


class MarketPriceInput(BaseModel):
    material: str = Field(description="原材料名称，如'不锈钢'、'铜'")


class MarketPriceTool(BaseTool):
    name: str = "market_price"
    description: str = "获取原材料的市场行情价格和趋势。MVP 阶段使用模拟数据，后续对接隆众资讯等。"
    args_schema: Type[BaseModel] = MarketPriceInput

    def _run(self, material: str) -> str:
        mock_market_data = {
            "不锈钢": {
                "current_price": "15800元/吨",
                "trend": "平稳",
                "change_30d": "-1.2%",
                "advice": "价格平稳，建议正常采购"
            },
            "铜": {
                "current_price": "72000元/吨",
                "trend": "上涨",
                "change_30d": "+3.5%",
                "advice": "铜价近期上涨，建议尽快采购或锁价"
            },
            "塑料": {
                "current_price": "9500元/吨",
                "trend": "下降",
                "change_30d": "-2.8%",
                "advice": "价格下行趋势，可适当观望"
            },
            "铝": {
                "current_price": "19200元/吨",
                "trend": "平稳",
                "change_30d": "+0.5%",
                "advice": "价格平稳，建议正常采购"
            },
        }

        for key in mock_market_data:
            if key in material or material in key:
                result = mock_market_data[key]
                result["material"] = key
                return json.dumps(result, ensure_ascii=False)

        return json.dumps({
            "material": material,
            "current_price": "暂无数据",
            "trend": "未知",
            "advice": "未找到该材料的市场行情数据"
        }, ensure_ascii=False)
