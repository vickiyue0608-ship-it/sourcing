import asyncio
from pathlib import Path
import sys

from playwright.async_api import async_playwright


TEST_REQUIREMENT = (
    "需要寻找做塑胶原材料 PC 的供应商，珠三角两个小时车程，营收大于5亿，成立大于5年，"
    "需要 RoHS 2.0、密度测试仪、阻燃仪、水分分析仪，通用级、光学级、阻燃级 PC、ABS "
    "开发经验，有改性工程师，本科以上，PC 聚合能力优先，打样小于7天"
)


async def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    screenshot_path = Path("data/test_briefs/pc_supplier_ui_result.png")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1365, "height": 900})
        await page.goto("http://127.0.0.1:8011/", wait_until="networkidle")
        await page.wait_for_function("window.ws && window.ws.readyState === WebSocket.OPEN", timeout=30_000)
        await page.fill("#requirement", TEST_REQUIREMENT)
        await page.click("#btnSubmit")
        await page.wait_for_selector("#reportSection", state="visible", timeout=180_000)
        await page.wait_for_function(
            "() => document.querySelectorAll('.supplier-intel-card').length > 0 || document.querySelector('#reportContent')?.innerText.includes('没有可展示候选')",
            timeout=180_000,
        )
        report_text = await page.locator("#reportContent").inner_text()
        await page.screenshot(path=str(screenshot_path), full_page=True)
        await browser.close()
    print(report_text[:2500])
    print(f"\nSCREENSHOT={screenshot_path}")


if __name__ == "__main__":
    asyncio.run(main())
