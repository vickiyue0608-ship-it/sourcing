import asyncio
import json
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type
from tools.browser_manager import browser_manager
from ws.manager import ws_manager


class ShopInfoInput(BaseModel):
    supplier_name: str = Field(description="供应商名称")
    supplier_url: str = Field(description="供应商或产品页面 URL")
    index: int = Field(description="供应商在列表中的序号")


class AlibabaShopInfoTool(BaseTool):
    name: str = "alibaba_shop_info"
    description: str = "抓取阿里巴巴供应商店铺信息：评分、成立年限、规模、复购率、所在地、主营产品。"
    args_schema: Type[BaseModel] = ShopInfoInput

    def _run(self, supplier_name: str, supplier_url: str, index: int) -> str:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, self._async_run(supplier_name, supplier_url, index))
                return future.result()
        return asyncio.run(self._async_run(supplier_name, supplier_url, index))

    async def _async_run(self, supplier_name: str, supplier_url: str, index: int) -> str:
        await ws_manager.send_progress("shop_info", "started", f"正在获取 {supplier_name} 的店铺信息")

        page = await browser_manager.get_page(f"shop_{index}")
        try:
            await page.goto(supplier_url, wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(2000)

            info = {
                "name": supplier_name,
                "url": supplier_url,
                "rating": None,
                "years_in_business": None,
                "company_scale": None,
                "location": None,
                "main_products": None,
                "transaction_volume": None,
                "repurchase_rate": None,
            }

            selectors = {
                "rating": ".shop-info-score, .score-num",
                "years_in_business": ".member-year, .yearNum",
                "company_scale": ".company-scale, .staff-num",
                "location": ".company-address, .region",
                "main_products": ".main-product, .mainProduct",
                "transaction_volume": ".trade-amount, .tradeAmount",
                "repurchase_rate": ".repurchase-rate, .buyerRate",
            }

            for key, selector in selectors.items():
                try:
                    el = await page.query_selector(selector)
                    if el:
                        text = await el.inner_text()
                        info[key] = text.strip()
                except Exception:
                    continue

            await ws_manager.send_supplier_update(index, info)
            await ws_manager.send_progress("shop_info", "success", f"已获取 {supplier_name} 的店铺信息")
            return json.dumps(info, ensure_ascii=False)

        except Exception as e:
            await ws_manager.send_progress("shop_info", "error", f"获取 {supplier_name} 信息出错：{str(e)}")
            return json.dumps({"name": supplier_name, "error": str(e)}, ensure_ascii=False)
