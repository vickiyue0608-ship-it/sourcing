import json
import os
import asyncio
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from config import config


class BrowserManager:
    def __init__(self):
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._pages: dict[str, Page] = {}

    async def start(self):
        """启动浏览器"""
        if self._browser is not None:
            return
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"]
        )
        if os.path.exists(config.COOKIES_PATH):
            with open(config.COOKIES_PATH, "r") as f:
                cookies = json.load(f)
            self._context = await self._browser.new_context()
            await self._context.add_cookies(cookies)
        else:
            self._context = await self._browser.new_context()

    async def get_page(self, name: str = "default") -> Page:
        """获取或创建命名页面"""
        if name not in self._pages or self._pages[name].is_closed():
            self._pages[name] = await self._context.new_page()
        return self._pages[name]

    async def save_cookies(self):
        """保存 Cookie 到文件"""
        if self._context:
            cookies = await self._context.cookies()
            os.makedirs(os.path.dirname(config.COOKIES_PATH), exist_ok=True)
            with open(config.COOKIES_PATH, "w") as f:
                json.dump(cookies, f, ensure_ascii=False)

    async def close_page(self, name: str):
        """关闭指定页面"""
        if name in self._pages and not self._pages[name].is_closed():
            await self._pages[name].close()
            del self._pages[name]

    async def close(self):
        """关闭浏览器并保存 Cookie"""
        try:
            await self.save_cookies()
        except Exception:
            pass
        for page in list(self._pages.values()):
            try:
                await page.close()
            except Exception:
                pass
        self._pages.clear()
        if self._context:
            await self._context.close()
            self._context = None
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None

    @property
    def context(self) -> BrowserContext | None:
        return self._context


browser_manager = BrowserManager()
