import asyncio
import json
import re
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type
from tools.browser_manager import browser_manager
from ws.manager import ws_manager
from config import config


class AlibabaCollectInput(BaseModel):
    supplier_name: str = Field(description="供应商名称")
    index: int = Field(description="供应商序号")
    timeout_seconds: int = Field(default=300, description="等待回复的超时秒数")


class AlibabaCollectTool(BaseTool):
    name: str = "alibaba_collect"
    description: str = "等待并收集供应商的聊天回复，提取报价信息。如供应商询问公司信息，自动回复'深圳奥义电子，主营小家电'。"
    args_schema: Type[BaseModel] = AlibabaCollectInput

    def _run(self, supplier_name: str, index: int, timeout_seconds: int = 300) -> str:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, self._async_run(supplier_name, index, timeout_seconds))
                return future.result()
        return asyncio.run(self._async_run(supplier_name, index, timeout_seconds))

    async def _async_run(self, supplier_name: str, index: int, timeout_seconds: int = 300) -> str:
        await ws_manager.send_progress("collect", "started", f"正在等待 {supplier_name} 的回复")

        page = await browser_manager.get_page(f"chat_{index}")
        company_reply = f"{config.COMPANY_NAME}，{config.COMPANY_BUSINESS}"
        last_msg_count = 0

        try:
            for elapsed in range(0, timeout_seconds, 5):
                await page.wait_for_timeout(5000)

                messages = await page.query_selector_all(
                    ".message-item, .chat-message, .msg-item"
                )
                current_count = len(messages)

                if current_count > last_msg_count:
                    last_msg_el = messages[-1]
                    last_msg_text = await last_msg_el.inner_text()
                    last_msg_text = last_msg_text.strip()

                    company_keywords = ["哪家公司", "什么公司", "公司名", "贵司", "哪里的"]
                    if any(kw in last_msg_text for kw in company_keywords):
                        input_box = await page.query_selector(
                            "textarea.chat-input, .message-input textarea, "
                            "[contenteditable='true'], textarea[placeholder]"
                        )
                        if input_box:
                            await input_box.fill(company_reply)
                            send_btn = await page.query_selector(
                                "button.send-btn, button:has-text('发送')"
                            )
                            if send_btn:
                                await send_btn.click()
                            else:
                                await input_box.press("Enter")
                            await page.wait_for_timeout(1000)
                        last_msg_count = current_count + 1
                        continue

                    quote = self._extract_quote(last_msg_text)
                    if quote:
                        supplier_data = {
                            "name": supplier_name,
                            "quote": quote,
                            "status": "quoted"
                        }
                        await ws_manager.send_supplier_update(index, supplier_data)
                        await ws_manager.send_progress("collect", "success", f"{supplier_name} 已回复报价")
                        return json.dumps(supplier_data, ensure_ascii=False)

                    last_msg_count = current_count

            await ws_manager.send_supplier_update(index, {"name": supplier_name, "status": "timeout"})
            await ws_manager.send_progress("collect", "success", f"{supplier_name} 回复超时")
            return json.dumps({"supplier": supplier_name, "status": "timeout"}, ensure_ascii=False)

        except Exception as e:
            await ws_manager.send_supplier_update(index, {"name": supplier_name, "status": "error"})
            return json.dumps({"supplier": supplier_name, "error": str(e)}, ensure_ascii=False)

    def _extract_quote(self, text: str) -> dict | None:
        """从聊天文本中提取报价信息"""
        quote = {}
        price_match = re.search(r'(\d+\.?\d*)\s*元|单价[：:]\s*(\d+\.?\d*)', text)
        if price_match:
            quote["unit_price"] = float(price_match.group(1) or price_match.group(2))
            quote["currency"] = "CNY"

        moq_match = re.search(r'起订[量：:]\s*(\d+)|最[少小][：:]\s*(\d+)|(\d+)\s*[个件只]起', text)
        if moq_match:
            quote["moq"] = int(moq_match.group(1) or moq_match.group(2) or moq_match.group(3))

        delivery_match = re.search(r'(\d+)\s*天|交期[：:]\s*(\d+)', text)
        if delivery_match:
            quote["delivery_days"] = int(delivery_match.group(1) or delivery_match.group(2))

        payment_keywords = ["支付宝", "微信", "银行转账", "月结", "担保交易", "货到付款"]
        for kw in payment_keywords:
            if kw in text:
                quote["payment_terms"] = kw
                break

        return quote if quote else None
