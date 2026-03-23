import asyncio
import json
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type
from tools.browser_manager import browser_manager
from ws.manager import ws_manager
from config import config


class AlibabaChatInput(BaseModel):
    supplier_name: str = Field(description="供应商名称")
    supplier_url: str = Field(description="供应商页面 URL")
    product_name: str = Field(description="产品名称")
    quantity: str = Field(description="采购数量")
    index: int = Field(description="供应商序号")


class AlibabaChatTool(BaseTool):
    name: str = "alibaba_chat"
    description: str = "通过阿里巴巴聊天窗口向供应商发送询价消息。"
    args_schema: Type[BaseModel] = AlibabaChatInput

    def _run(self, supplier_name: str, supplier_url: str, product_name: str, quantity: str, index: int) -> str:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(
                    asyncio.run,
                    self._async_run(supplier_name, supplier_url, product_name, quantity, index)
                )
                return future.result()
        return asyncio.run(self._async_run(supplier_name, supplier_url, product_name, quantity, index))

    async def _async_run(self, supplier_name: str, supplier_url: str, product_name: str, quantity: str, index: int) -> str:
        await ws_manager.send_progress("inquiry", "started", f"正在向 {supplier_name} 发送询价")
        await ws_manager.send_supplier_update(index, {"name": supplier_name, "status": "chatting"})

        page = await browser_manager.get_page(f"chat_{index}")
        try:
            await page.goto(supplier_url, wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(2000)

            contact_btn = await page.query_selector(
                "a[data-component='contactSupplier'], .contact-btn, .J_ContactSupplier, "
                "button:has-text('联系'), a:has-text('联系供应商'), a:has-text('在线联系')"
            )
            if contact_btn:
                await contact_btn.click()
                await page.wait_for_timeout(3000)

            inquiry_msg = (
                f"你好，我需要采购 {product_name}，数量 {quantity}，"
                f"请问单价多少？最小起订量是多少？交期多久？支持什么付款方式？"
            )

            input_box = await page.query_selector(
                "textarea.chat-input, .message-input textarea, "
                "[contenteditable='true'], textarea[placeholder]"
            )
            if input_box:
                await input_box.fill(inquiry_msg)
                await page.wait_for_timeout(500)
                send_btn = await page.query_selector(
                    "button.send-btn, button:has-text('发送'), .J_SendBtn"
                )
                if send_btn:
                    await send_btn.click()
                else:
                    await input_box.press("Enter")
                await page.wait_for_timeout(1000)

                await ws_manager.send_progress("inquiry", "success", f"已向 {supplier_name} 发送询价")
                return json.dumps({"supplier": supplier_name, "status": "message_sent"}, ensure_ascii=False)
            else:
                await ws_manager.send_progress("inquiry", "error", f"未找到 {supplier_name} 的聊天输入框")
                return json.dumps({"supplier": supplier_name, "status": "input_not_found"}, ensure_ascii=False)

        except Exception as e:
            await ws_manager.send_progress("inquiry", "error", f"向 {supplier_name} 发送询价出错：{str(e)}")
            return json.dumps({"supplier": supplier_name, "error": str(e)}, ensure_ascii=False)
