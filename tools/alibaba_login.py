import asyncio
import base64
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type
from tools.browser_manager import browser_manager
from ws.manager import ws_manager
from config import config


class AlibabaLoginInput(BaseModel):
    username: str = Field(default="", description="阿里巴巴用户名，留空使用配置")
    password: str = Field(default="", description="阿里巴巴密码，留空使用配置")


class AlibabaLoginTool(BaseTool):
    name: str = "alibaba_login"
    description: str = "登录阿里巴巴账号。如果已有有效 Cookie 会自动跳过登录。"
    args_schema: Type[BaseModel] = AlibabaLoginInput

    def _run(self, username: str = "", password: str = "") -> str:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, self._async_run(username, password))
                return future.result()
        return asyncio.run(self._async_run(username, password))

    async def _async_run(self, username: str = "", password: str = "") -> str:
        username = username or config.ALIBABA_USERNAME
        password = password or config.ALIBABA_PASSWORD

        await browser_manager.start()
        page = await browser_manager.get_page("login")

        try:
            await page.goto("https://www.1688.com/", wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(2000)

            logged_in = await page.query_selector(".sm-widget-myalibaba")
            if logged_in:
                await ws_manager.send_progress("login", "success", "已登录阿里巴巴（Cookie 有效）")
                return "已登录阿里巴巴"

            await ws_manager.send_progress("login", "started", "正在登录阿里巴巴...")
            await page.goto("https://login.1688.com/member/signin.htm", wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(2000)

            await page.fill("#fm-login-id", username)
            await page.fill("#fm-login-password", password)
            await page.click("#fm-login-submit")
            await page.wait_for_timeout(3000)

            captcha = await page.query_selector("#nocaptcha, .nc-container, .baxia-dialog")
            if captcha:
                screenshot = await page.screenshot()
                img_base64 = base64.b64encode(screenshot).decode()
                await ws_manager.send_captcha(img_base64, "login_captcha")
                await ws_manager.send_progress("login", "started", "需要输入验证码，请在浏览器窗口中完成验证")
                for _ in range(60):
                    await page.wait_for_timeout(1000)
                    if "login" not in page.url:
                        break

            if "login" not in page.url:
                await browser_manager.save_cookies()
                await ws_manager.send_progress("login", "success", "阿里巴巴登录成功")
                return "阿里巴巴登录成功"
            else:
                await ws_manager.send_progress("login", "error", "登录失败，请检查账号密码")
                return "登录失败"

        except Exception as e:
            await ws_manager.send_progress("login", "error", f"登录出错：{str(e)}")
            return f"登录出错：{str(e)}"
        finally:
            await browser_manager.close_page("login")
