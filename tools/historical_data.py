import json
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type
from config import config


class HistoricalDataInput(BaseModel):
    product_name: str = Field(description="产品名称")


class HistoricalDataTool(BaseTool):
    name: str = "historical_data"
    description: str = "查询产品的历史采购价格数据，包括历史均价和每次采购记录。"
    args_schema: Type[BaseModel] = HistoricalDataInput

    def _run(self, product_name: str) -> str:
        try:
            with open(config.MOCK_HISTORY_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)

            if product_name in data:
                return json.dumps(data[product_name], ensure_ascii=False)

            for key in data:
                if product_name in key or key in product_name:
                    return json.dumps(data[key], ensure_ascii=False)

            return json.dumps({
                "message": f"未找到 {product_name} 的历史采购记录",
                "records": [],
                "average_price": None
            }, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
