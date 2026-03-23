import json
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type


class CostCalculatorInput(BaseModel):
    suppliers_json: str = Field(description="供应商列表 JSON 字符串，包含报价信息")
    quantity: int = Field(description="采购数量")
    historical_avg_price: float = Field(default=0, description="历史平均采购价")


class CostCalculatorTool(BaseTool):
    name: str = "cost_calculator"
    description: str = "计算各供应商的总拥有成本（TCO），包括单价、运费估算、MOQ资金占用、交期风险。输出排名。"
    args_schema: Type[BaseModel] = CostCalculatorInput

    def _run(self, suppliers_json: str, quantity: int, historical_avg_price: float = 0) -> str:
        try:
            suppliers = json.loads(suppliers_json)
        except json.JSONDecodeError:
            return json.dumps({"error": "供应商数据解析失败"}, ensure_ascii=False)

        results = []
        for s in suppliers:
            quote = s.get("quote", {})
            if not quote or not quote.get("unit_price"):
                continue

            unit_price = quote["unit_price"]
            moq = quote.get("moq", quantity)
            delivery_days = quote.get("delivery_days", 7)
            actual_qty = max(quantity, moq)

            base_cost = unit_price * actual_qty
            shipping_estimate = actual_qty * 0.02
            excess_cost = (actual_qty - quantity) * unit_price if actual_qty > quantity else 0
            delivery_risk = base_cost * (delivery_days / 100) * 0.05

            tco = base_cost + shipping_estimate + excess_cost + delivery_risk

            price_vs_history = ""
            if historical_avg_price > 0:
                diff_pct = ((unit_price - historical_avg_price) / historical_avg_price) * 100
                if diff_pct < 0:
                    price_vs_history = f"低于历史均价 {abs(diff_pct):.1f}%"
                else:
                    price_vs_history = f"高于历史均价 {diff_pct:.1f}%"

            results.append({
                "supplier": s.get("name", "未知"),
                "unit_price": unit_price,
                "actual_quantity": actual_qty,
                "base_cost": round(base_cost, 2),
                "shipping_estimate": round(shipping_estimate, 2),
                "excess_cost": round(excess_cost, 2),
                "delivery_risk_cost": round(delivery_risk, 2),
                "tco": round(tco, 2),
                "price_vs_history": price_vs_history,
                "rating": s.get("rating"),
                "repurchase_rate": s.get("repurchase_rate"),
            })

        results.sort(key=lambda x: x["tco"])

        return json.dumps({
            "tco_ranking": results,
            "best_supplier": results[0]["supplier"] if results else "无数据"
        }, ensure_ascii=False)
