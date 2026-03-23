import asyncio
import json
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type
from tools.browser_manager import browser_manager
from ws.manager import ws_manager


class AlibabaSearchInput(BaseModel):
    keyword: str = Field(description="搜索关键词，如'M8不锈钢螺栓'")
    max_results: int = Field(default=5, description="最多返回供应商数量")


class AlibabaSearchTool(BaseTool):
    name: str = "alibaba_search"
    description: str = "在阿里巴巴1688上搜索产品，返回供应商列表（名称、URL）。"
    args_schema: Type[BaseModel] = AlibabaSearchInput

    def _run(self, keyword: str, max_results: int = 5) -> str:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, self._async_run(keyword, max_results))
                return future.result()
        return asyncio.run(self._async_run(keyword, max_results))

    async def _async_run(self, keyword: str, max_results: int = 5) -> str:
        await ws_manager.send_progress("search", "started", f"正在搜索：{keyword}")

        page = await browser_manager.get_page("search")
        try:
            search_url = f"https://s.1688.com/selloffer/offer_search.htm?keywords={keyword}"
            await page.goto(search_url, wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(3000)

            suppliers = []
            items = await page.query_selector_all(".sm-offer-item, .offer-list-row-offer")
            for i, item in enumerate(items[:max_results]):
                try:
                    name_el = await item.query_selector(".offer-attr-company, .company-name a")
                    name = await name_el.inner_text() if name_el else f"供应商{i+1}"

                    link_el = await item.query_selector("a[href*='offer']")
                    url = await link_el.get_attribute("href") if link_el else ""
                    if url and not url.startswith("http"):
                        url = "https:" + url

                    price_el = await item.query_selector(".sm-offer-priceNum, .price em")
                    price_text = await price_el.inner_text() if price_el else ""

                    suppliers.append({
                        "name": name.strip(),
                        "url": url,
                        "page_price": price_text.strip(),
                        "index": i
                    })
                except Exception:
                    continue

            await ws_manager.send_progress("search", "success", f"搜索到 {len(suppliers)} 家供应商")
            return json.dumps(suppliers, ensure_ascii=False)

        except Exception as e:
            await ws_manager.send_progress("search", "error", f"搜索出错：{str(e)}")
            return f"搜索出错：{str(e)}"
        finally:
            await browser_manager.close_page("search")
