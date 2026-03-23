# SRM 多 Agent 系统实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**目标：** 构建一个基于 CrewAI 的多 Agent SRM 系统，包含寻源 Agent 和成本分析 Agent，通过 Web 界面提交采购需求并实时展示结果。

**架构：** FastAPI 后端 + WebSocket 实时通信 + CrewAI 编排两个 Agent（寻源 + 成本分析），Playwright 自动化操作阿里巴巴，前端原生 HTML/JS 单页应用。

**技术栈：** Python 3.11+, CrewAI 1.x, Playwright, FastAPI, Pydantic, asyncio

**设计文档：** `docs/superpowers/specs/2026-03-23-srm-multi-agent-design.md`

---

## 文件结构

```
D:\qq lab\SRM 项目\srm-agent\
├── main.py                      # FastAPI 入口，WebSocket 端点，静态文件挂载
├── config.py                    # 配置类（从 .env 读取）
├── .env                         # 环境变量模板
├── requirements.txt             # 依赖
├── .gitignore
│
├── agents/
│   ├── __init__.py
│   ├── sourcing_agent.py        # 寻源 Agent 定义（角色、目标、工具绑定）
│   └── cost_agent.py            # 成本分析 Agent 定义
│
├── tools/
│   ├── __init__.py
│   ├── browser_manager.py       # Playwright 单例管理器
│   ├── alibaba_login.py         # 阿里巴巴登录工具
│   ├── alibaba_search.py        # 阿里巴巴搜索工具
│   ├── alibaba_shop_info.py     # 店铺信息抓取工具
│   ├── alibaba_chat.py          # 阿里巴巴聊天工具
│   ├── alibaba_collect.py       # 收集回复工具
│   ├── historical_data.py       # 历史采购数据工具
│   ├── market_price.py          # 市场行情工具
│   └── cost_calculator.py       # TCO 计算工具
│
├── data/
│   ├── mock_history.json        # 模拟历史采购数据
│   └── cookies.json             # 浏览器 Cookie 持久化（自动生成）
│
├── knowledge/
│   └── README.md                # 知识库扩展说明
│
├── crew/
│   ├── __init__.py
│   └── srm_crew.py              # CrewAI Crew 编排
│
├── models/
│   ├── __init__.py
│   └── schemas.py               # Pydantic 数据模型（供应商、报价、报告等）
│
├── ws/
│   ├── __init__.py
│   └── manager.py               # WebSocket 连接管理器 + 消息协议
│
└── web/
    ├── index.html               # 前端页面
    ├── app.js                   # WebSocket 客户端 + 表格渲染 + 排序筛选对比
    └── style.css                # 样式
```

---

## 任务 1：项目初始化与依赖配置

**文件：**
- 创建：`requirements.txt`, `.env`, `.gitignore`, `config.py`, `models/__init__.py`, `models/schemas.py`

- [ ] **步骤 1：创建 requirements.txt**

```txt
crewai>=1.1.0
crewai-tools>=0.40.0
playwright>=1.40.0
fastapi>=0.110.0
uvicorn>=0.27.0
python-dotenv>=1.0.0
pydantic>=2.0.0
websockets>=12.0
```

- [ ] **步骤 2：创建 .env 模板**

```env
ANTHROPIC_API_KEY=your_api_key_here
ALIBABA_USERNAME=your_username
ALIBABA_PASSWORD=your_password
LONGZHONG_USERNAME=
LONGZHONG_PASSWORD=
```

- [ ] **步骤 3：创建 .gitignore**

```
.env
data/cookies.json
__pycache__/
*.pyc
.venv/
```

- [ ] **步骤 4：创建 config.py**

```python
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    ALIBABA_USERNAME: str = os.getenv("ALIBABA_USERNAME", "")
    ALIBABA_PASSWORD: str = os.getenv("ALIBABA_PASSWORD", "")
    LONGZHONG_USERNAME: str = os.getenv("LONGZHONG_USERNAME", "")
    LONGZHONG_PASSWORD: str = os.getenv("LONGZHONG_PASSWORD", "")
    COOKIES_PATH: str = "data/cookies.json"
    MOCK_HISTORY_PATH: str = "data/mock_history.json"
    COMPANY_NAME: str = "深圳奥义电子"
    COMPANY_BUSINESS: str = "主营小家电"
    SUPPLIER_TIMEOUT: int = 300  # 每家供应商超时秒数
    GLOBAL_TIMEOUT: int = 600   # 全局询价超时秒数
    MAX_SUPPLIERS: int = 5      # 最多寻源供应商数量

config = Config()
```

- [ ] **步骤 5：创建 Pydantic 数据模型 models/schemas.py**

```python
from pydantic import BaseModel
from typing import Optional
from enum import Enum

class SupplierStatus(str, Enum):
    SEARCHING = "searching"
    CHATTING = "chatting"
    QUOTED = "quoted"
    TIMEOUT = "timeout"
    ERROR = "error"

class Quote(BaseModel):
    unit_price: Optional[float] = None
    currency: str = "CNY"
    moq: Optional[int] = None
    delivery_days: Optional[int] = None
    payment_terms: Optional[str] = None

class Supplier(BaseModel):
    name: str
    url: Optional[str] = None
    rating: Optional[float] = None
    years_in_business: Optional[int] = None
    company_scale: Optional[str] = None
    location: Optional[str] = None
    main_products: Optional[str] = None
    transaction_volume: Optional[str] = None
    repurchase_rate: Optional[str] = None
    quote: Optional[Quote] = None
    status: SupplierStatus = SupplierStatus.SEARCHING

class CostAnalysis(BaseModel):
    price_comparison: list[dict] = []
    historical_benchmark: str = ""
    market_trend: str = ""
    tco_ranking: list[dict] = []

class Recommendation(BaseModel):
    supplier: str
    reason: str

class ProcurementReport(BaseModel):
    recommendation: Optional[Recommendation] = None
    analysis: Optional[CostAnalysis] = None
    suppliers: list[Supplier] = []

class WSMessage(BaseModel):
    type: str
    step: Optional[str] = None
    status: Optional[str] = None
    message: Optional[str] = None
    index: Optional[int] = None
    supplier: Optional[dict] = None
    image_base64: Optional[str] = None
    session_id: Optional[str] = None
    data: Optional[dict] = None
```

- [ ] **步骤 6：创建 models/__init__.py**

```python
from .schemas import (
    Supplier, Quote, SupplierStatus,
    CostAnalysis, Recommendation, ProcurementReport, WSMessage
)
```

- [ ] **步骤 7：安装依赖并初始化 Playwright**

运行：
```bash
cd "D:\qq lab\SRM 项目\srm-agent"
pip install -r requirements.txt
playwright install chromium
```

- [ ] **步骤 8：初始化 git 仓库并提交**

```bash
cd "D:\qq lab\SRM 项目\srm-agent"
git init
git add requirements.txt .env .gitignore config.py models/
git commit -m "feat: 项目初始化，添加依赖和数据模型"
```

---

## 任务 2：WebSocket 管理器与消息协议

**文件：**
- 创建：`ws/__init__.py`, `ws/manager.py`

- [ ] **步骤 1：创建 ws/manager.py**

```python
import json
from fastapi import WebSocket
from typing import Optional
from models.schemas import WSMessage

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def send_message(self, message: WSMessage):
        data = json.dumps(message.model_dump(exclude_none=True), ensure_ascii=False)
        for conn in self.active_connections:
            try:
                await conn.send_text(data)
            except Exception:
                self.disconnect(conn)

    async def send_progress(self, step: str, status: str, message: str):
        await self.send_message(WSMessage(
            type="progress", step=step, status=status, message=message
        ))

    async def send_supplier_update(self, index: int, supplier: dict):
        await self.send_message(WSMessage(
            type="supplier_update", index=index, supplier=supplier
        ))

    async def send_captcha(self, image_base64: str, session_id: str):
        await self.send_message(WSMessage(
            type="captcha", image_base64=image_base64, session_id=session_id
        ))

    async def send_report(self, data: dict):
        await self.send_message(WSMessage(type="report", data=data))

    async def send_error(self, message: str):
        await self.send_message(WSMessage(type="error", message=message))

    async def wait_for_captcha_response(self, websocket: WebSocket) -> Optional[str]:
        """等待用户输入验证码"""
        try:
            data = await websocket.receive_text()
            msg = json.loads(data)
            if msg.get("type") == "captcha_response":
                return msg.get("code")
        except Exception:
            pass
        return None

ws_manager = ConnectionManager()
```

- [ ] **步骤 2：创建 ws/__init__.py**

```python
from .manager import ws_manager, ConnectionManager
```

- [ ] **步骤 3：提交**

```bash
git add ws/
git commit -m "feat: WebSocket 连接管理器和消息协议"
```

---

## 任务 3：Playwright 浏览器管理器

**文件：**
- 创建：`tools/__init__.py`, `tools/browser_manager.py`

- [ ] **步骤 1：创建 tools/browser_manager.py**

```python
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
            headless=False,  # 需要可视化处理验证码
            args=["--disable-blink-features=AutomationControlled"]
        )
        # 尝试加载已保存的 Cookie
        if os.path.exists(config.COOKIES_PATH):
            with open(config.COOKIES_PATH, "r") as f:
                cookies = json.load(f)
            self._context = await self._browser.new_context()
            await self._context.add_cookies(cookies)
        else:
            self._context = await self._browser.new_context()

    async def get_page(self, name: str = "default") -> Page:
        """获取或创建命名页面（用于并行操作多个供应商）"""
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

# 全局单例
browser_manager = BrowserManager()
```

- [ ] **步骤 2：创建 tools/__init__.py**

```python
from .browser_manager import browser_manager
```

- [ ] **步骤 3：提交**

```bash
git add tools/__init__.py tools/browser_manager.py
git commit -m "feat: Playwright 浏览器单例管理器，支持 Cookie 持久化和多页面并发"
```

---

## 任务 4：阿里巴巴工具集

**文件：**
- 创建：`tools/alibaba_login.py`, `tools/alibaba_search.py`, `tools/alibaba_shop_info.py`, `tools/alibaba_chat.py`, `tools/alibaba_collect.py`

- [ ] **步骤 1：创建 tools/alibaba_login.py**

```python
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
        return asyncio.run(self._async_run(username, password))

    async def _async_run(self, username: str = "", password: str = "") -> str:
        username = username or config.ALIBABA_USERNAME
        password = password or config.ALIBABA_PASSWORD

        await browser_manager.start()
        page = await browser_manager.get_page("login")

        try:
            # 先尝试访问首页检查是否已登录
            await page.goto("https://www.1688.com/", wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(2000)

            # 检查是否已登录（页面上有用户名显示）
            logged_in = await page.query_selector(".sm-widget-myalibaba")
            if logged_in:
                await ws_manager.send_progress("login", "success", "已登录阿里巴巴（Cookie 有效）")
                return "已登录阿里巴巴"

            # 未登录，执行登录流程
            await ws_manager.send_progress("login", "started", "正在登录阿里巴巴...")
            await page.goto("https://login.1688.com/member/signin.htm", wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(2000)

            # 输入用户名密码
            await page.fill("#fm-login-id", username)
            await page.fill("#fm-login-password", password)
            await page.click("#fm-login-submit")
            await page.wait_for_timeout(3000)

            # 检查是否有验证码
            captcha = await page.query_selector("#nocaptcha, .nc-container, .baxia-dialog")
            if captcha:
                # 截图发送到前端
                screenshot = await page.screenshot()
                img_base64 = base64.b64encode(screenshot).decode()
                await ws_manager.send_captcha(img_base64, "login_captcha")
                await ws_manager.send_progress("login", "started", "需要输入验证码，请在页面上完成验证")
                # 等待用户在浏览器中手动完成验证码
                # 轮询检查页面是否跳转成功
                for _ in range(60):  # 最多等60秒
                    await page.wait_for_timeout(1000)
                    if "login" not in page.url:
                        break

            # 验证登录结果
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
```

- [ ] **步骤 2：创建 tools/alibaba_search.py**

```python
import asyncio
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
        return asyncio.run(self._async_run(keyword, max_results))

    async def _async_run(self, keyword: str, max_results: int = 5) -> str:
        import json
        await ws_manager.send_progress("search", "started", f"正在搜索：{keyword}")

        page = await browser_manager.get_page("search")
        try:
            search_url = f"https://s.1688.com/selloffer/offer_search.htm?keywords={keyword}"
            await page.goto(search_url, wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(3000)

            # 提取供应商列表
            suppliers = []
            items = await page.query_selector_all(".sm-offer-item, .offer-list-row-offer")
            for i, item in enumerate(items[:max_results]):
                try:
                    # 供应商名称
                    name_el = await item.query_selector(".offer-attr-company, .company-name a")
                    name = await name_el.inner_text() if name_el else f"供应商{i+1}"

                    # 供应商链接
                    link_el = await item.query_selector("a[href*='offer']")
                    url = await link_el.get_attribute("href") if link_el else ""
                    if url and not url.startswith("http"):
                        url = "https:" + url

                    # 价格（页面上显示的参考价）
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
```

- [ ] **步骤 3：创建 tools/alibaba_shop_info.py**

```python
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

            # 尝试提取店铺信息（选择器可能随页面更新变化）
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

            # 发送实时更新
            await ws_manager.send_supplier_update(index, info)
            await ws_manager.send_progress("shop_info", "success", f"已获取 {supplier_name} 的店铺信息")
            return json.dumps(info, ensure_ascii=False)

        except Exception as e:
            await ws_manager.send_progress("shop_info", "error", f"获取 {supplier_name} 信息出错：{str(e)}")
            return json.dumps({"name": supplier_name, "error": str(e)}, ensure_ascii=False)
```

- [ ] **步骤 4：创建 tools/alibaba_chat.py**

```python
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
        return asyncio.run(self._async_run(supplier_name, supplier_url, product_name, quantity, index))

    async def _async_run(self, supplier_name: str, supplier_url: str, product_name: str, quantity: str, index: int) -> str:
        await ws_manager.send_progress("inquiry", "started", f"正在向 {supplier_name} 发送询价")
        await ws_manager.send_supplier_update(index, {"name": supplier_name, "status": "chatting"})

        page = await browser_manager.get_page(f"chat_{index}")
        try:
            await page.goto(supplier_url, wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(2000)

            # 查找并点击"联系供应商"按钮
            contact_btn = await page.query_selector(
                "a[data-component='contactSupplier'], .contact-btn, .J_ContactSupplier, "
                "button:has-text('联系'), a:has-text('联系供应商'), a:has-text('在线联系')"
            )
            if contact_btn:
                await contact_btn.click()
                await page.wait_for_timeout(3000)

            # 构造询价消息
            inquiry_msg = (
                f"你好，我需要采购 {product_name}，数量 {quantity}，"
                f"请问单价多少？最小起订量是多少？交期多久？支持什么付款方式？"
            )

            # 在聊天输入框中输入消息
            input_box = await page.query_selector(
                "textarea.chat-input, .message-input textarea, "
                "[contenteditable='true'], textarea[placeholder]"
            )
            if input_box:
                await input_box.fill(inquiry_msg)
                await page.wait_for_timeout(500)
                # 发送消息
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
```

- [ ] **步骤 5：创建 tools/alibaba_collect.py**

```python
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
    description: str = "等待并收集供应商的聊天回复，提取报价信息。如供应商询问公司信息，自动回复。"
    args_schema: Type[BaseModel] = AlibabaCollectInput

    def _run(self, supplier_name: str, index: int, timeout_seconds: int = 300) -> str:
        return asyncio.run(self._async_run(supplier_name, index, timeout_seconds))

    async def _async_run(self, supplier_name: str, index: int, timeout_seconds: int = 300) -> str:
        await ws_manager.send_progress("collect", "started", f"正在等待 {supplier_name} 的回复")

        page = await browser_manager.get_page(f"chat_{index}")
        company_reply = f"{config.COMPANY_NAME}，{config.COMPANY_BUSINESS}"
        last_msg_count = 0

        try:
            for elapsed in range(0, timeout_seconds, 5):
                await page.wait_for_timeout(5000)

                # 获取聊天记录
                messages = await page.query_selector_all(
                    ".message-item, .chat-message, .msg-item"
                )
                current_count = len(messages)

                if current_count > last_msg_count:
                    # 有新消息，检查最后一条
                    last_msg_el = messages[-1]
                    last_msg_text = await last_msg_el.inner_text()
                    last_msg_text = last_msg_text.strip()

                    # 检查是否在问公司信息
                    company_keywords = ["哪家公司", "什么公司", "公司名", "贵司", "哪里的"]
                    if any(kw in last_msg_text for kw in company_keywords):
                        # 自动回复公司信息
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

                    # 尝试从回复中提取报价信息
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

            # 超时
            await ws_manager.send_supplier_update(index, {"name": supplier_name, "status": "timeout"})
            await ws_manager.send_progress("collect", "success", f"{supplier_name} 回复超时")
            return json.dumps({"supplier": supplier_name, "status": "timeout"}, ensure_ascii=False)

        except Exception as e:
            await ws_manager.send_supplier_update(index, {"name": supplier_name, "status": "error"})
            return json.dumps({"supplier": supplier_name, "error": str(e)}, ensure_ascii=False)

    def _extract_quote(self, text: str) -> dict | None:
        """从聊天文本中提取报价信息"""
        quote = {}
        # 提取价格
        price_match = re.search(r'(\d+\.?\d*)\s*元|单价[：:]\s*(\d+\.?\d*)', text)
        if price_match:
            quote["unit_price"] = float(price_match.group(1) or price_match.group(2))
            quote["currency"] = "CNY"

        # 提取 MOQ
        moq_match = re.search(r'起订[量：:]\s*(\d+)|最[少小][：:]\s*(\d+)|(\d+)\s*[个件只]起', text)
        if moq_match:
            quote["moq"] = int(moq_match.group(1) or moq_match.group(2) or moq_match.group(3))

        # 提取交期
        delivery_match = re.search(r'(\d+)\s*天|交期[：:]\s*(\d+)', text)
        if delivery_match:
            quote["delivery_days"] = int(delivery_match.group(1) or delivery_match.group(2))

        # 提取付款方式
        payment_keywords = ["支付宝", "微信", "银行转账", "月结", "担保交易", "货到付款"]
        for kw in payment_keywords:
            if kw in text:
                quote["payment_terms"] = kw
                break

        return quote if quote else None
```

- [ ] **步骤 6：提交**

```bash
git add tools/alibaba_login.py tools/alibaba_search.py tools/alibaba_shop_info.py tools/alibaba_chat.py tools/alibaba_collect.py
git commit -m "feat: 阿里巴巴工具集（登录、搜索、店铺信息、聊天、收集回复）"
```

---

## 任务 5：成本分析工具集

**文件：**
- 创建：`tools/historical_data.py`, `tools/market_price.py`, `tools/cost_calculator.py`, `data/mock_history.json`

- [ ] **步骤 1：创建 data/mock_history.json**

```json
{
  "M8不锈钢螺栓": {
    "records": [
      {"date": "2025-12", "unit_price": 0.38, "supplier": "深圳xx五金", "quantity": 2000},
      {"date": "2025-09", "unit_price": 0.40, "supplier": "东莞yy制品", "quantity": 1000},
      {"date": "2025-06", "unit_price": 0.42, "supplier": "深圳xx五金", "quantity": 5000},
      {"date": "2025-03", "unit_price": 0.45, "supplier": "广州zz实业", "quantity": 3000}
    ],
    "average_price": 0.4125
  },
  "电源适配器": {
    "records": [
      {"date": "2025-12", "unit_price": 12.5, "supplier": "东莞aa电子", "quantity": 500},
      {"date": "2025-09", "unit_price": 13.0, "supplier": "深圳bb科技", "quantity": 800}
    ],
    "average_price": 12.75
  }
}
```

- [ ] **步骤 2：创建 tools/historical_data.py**

```python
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

            # 精确匹配或模糊匹配
            if product_name in data:
                return json.dumps(data[product_name], ensure_ascii=False)

            # 模糊匹配
            for key in data:
                if product_name in key or key in product_name:
                    return json.dumps(data[key], ensure_ascii=False)

            return json.dumps({"message": f"未找到 {product_name} 的历史采购记录", "records": [], "average_price": None}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
```

- [ ] **步骤 3：创建 tools/market_price.py**

```python
import asyncio
import json
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type
from ws.manager import ws_manager

class MarketPriceInput(BaseModel):
    material: str = Field(description="原材料名称，如'不锈钢'、'铜'")

class MarketPriceTool(BaseTool):
    name: str = "market_price"
    description: str = "获取原材料的市场行情价格和趋势。MVP 阶段使用模拟数据，后续对接隆众资讯等。"
    args_schema: Type[BaseModel] = MarketPriceInput

    def _run(self, material: str) -> str:
        # MVP 阶段使用模拟数据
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
        }

        # 模糊匹配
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
```

- [ ] **步骤 4：创建 tools/cost_calculator.py**

```python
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

            # TCO 计算
            base_cost = unit_price * actual_qty
            # 运费估算（简化：按数量比例）
            shipping_estimate = actual_qty * 0.02
            # MOQ 超量成本（如果 MOQ > 需求量）
            excess_cost = (actual_qty - quantity) * unit_price if actual_qty > quantity else 0
            # 交期风险成本（交期越长，风险越高）
            delivery_risk = base_cost * (delivery_days / 100) * 0.05

            tco = base_cost + shipping_estimate + excess_cost + delivery_risk

            # 历史价格对比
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

        # 按 TCO 排序
        results.sort(key=lambda x: x["tco"])

        return json.dumps({
            "tco_ranking": results,
            "best_supplier": results[0]["supplier"] if results else "无数据"
        }, ensure_ascii=False)
```

- [ ] **步骤 5：提交**

```bash
git add tools/historical_data.py tools/market_price.py tools/cost_calculator.py data/mock_history.json
git commit -m "feat: 成本分析工具集（历史数据、市场行情、TCO 计算器）"
```

---

## 任务 6：Agent 定义与 CrewAI 编排

**文件：**
- 创建：`agents/__init__.py`, `agents/sourcing_agent.py`, `agents/cost_agent.py`, `crew/__init__.py`, `crew/srm_crew.py`

- [ ] **步骤 1：创建 agents/sourcing_agent.py**

```python
from crewai import Agent
from tools.alibaba_login import AlibabaLoginTool
from tools.alibaba_search import AlibabaSearchTool
from tools.alibaba_shop_info import AlibabaShopInfoTool
from tools.alibaba_chat import AlibabaChatTool
from tools.alibaba_collect import AlibabaCollectTool

def create_sourcing_agent() -> Agent:
    return Agent(
        role="供应商寻源专家",
        goal="在阿里巴巴1688上为用户找到最合适的供应商，获取详细的店铺信息和报价。",
        backstory=(
            "你是一位资深的供应链采购专家，擅长在阿里巴巴平台上寻找优质供应商。"
            "你会系统地搜索产品，筛选评分高、规模大、复购率高的供应商，"
            "并主动联系他们获取报价。你代表深圳奥义电子（主营小家电）进行询价。"
            "当供应商询问你是哪家公司时，回复：深圳奥义电子，主营小家电。"
        ),
        tools=[
            AlibabaLoginTool(),
            AlibabaSearchTool(),
            AlibabaShopInfoTool(),
            AlibabaChatTool(),
            AlibabaCollectTool(),
        ],
        verbose=True,
        memory=True,
        max_iter=15,
    )
```

- [ ] **步骤 2：创建 agents/cost_agent.py**

```python
from crewai import Agent
from tools.historical_data import HistoricalDataTool
from tools.market_price import MarketPriceTool
from tools.cost_calculator import CostCalculatorTool

def create_cost_agent() -> Agent:
    return Agent(
        role="采购成本分析专家",
        goal="对供应商报价进行全面的成本分析，结合历史数据和市场行情，给出最优采购建议。",
        backstory=(
            "你是一位经验丰富的采购成本分析师，擅长进行多维度成本对比分析。"
            "你会从单价、总拥有成本(TCO)、历史价格基准、市场行情趋势、"
            "供应商综合实力（评分、规模、成立年限、复购率）等多个维度进行评估，"
            "最终给出明确的采购推荐和理由。"
        ),
        tools=[
            HistoricalDataTool(),
            MarketPriceTool(),
            CostCalculatorTool(),
        ],
        verbose=True,
        memory=True,
        max_iter=10,
    )
```

- [ ] **步骤 3：创建 agents/__init__.py**

```python
from .sourcing_agent import create_sourcing_agent
from .cost_agent import create_cost_agent
```

- [ ] **步骤 4：创建 crew/srm_crew.py**

```python
import json
from crewai import Crew, Task, Process
from agents.sourcing_agent import create_sourcing_agent
from agents.cost_agent import create_cost_agent
from ws.manager import ws_manager

class SRMCrew:
    def __init__(self):
        self.sourcing_agent = create_sourcing_agent()
        self.cost_agent = create_cost_agent()

    async def run(self, requirement: str) -> dict:
        """执行采购寻源和成本分析流程"""

        # 定义寻源任务
        sourcing_task = Task(
            description=(
                f"用户的采购需求：{requirement}\n\n"
                "请按以下步骤执行：\n"
                "1. 使用 alibaba_login 登录阿里巴巴\n"
                "2. 使用 alibaba_search 搜索相关产品，获取 Top 5 供应商\n"
                "3. 对每个供应商使用 alibaba_shop_info 获取店铺详情\n"
                "4. 对每个供应商使用 alibaba_chat 发送询价消息\n"
                "5. 使用 alibaba_collect 收集每个供应商的回复\n"
                "6. 汇总所有供应商信息和报价，以 JSON 格式返回"
            ),
            expected_output="JSON 格式的供应商列表，包含店铺信息和报价",
            agent=self.sourcing_agent,
            callback=self._on_sourcing_complete,
        )

        # 定义成本分析任务
        cost_task = Task(
            description=(
                f"用户的采购需求：{requirement}\n\n"
                "基于寻源结果，请执行以下分析：\n"
                "1. 使用 historical_data 查询该产品的历史采购价格\n"
                "2. 使用 market_price 获取相关原材料的市场行情\n"
                "3. 使用 cost_calculator 计算各供应商的 TCO\n"
                "4. 综合评估后给出采购推荐，包含推荐供应商、理由和详细分析\n"
                "5. 以 JSON 格式返回完整的分析报告"
            ),
            expected_output="JSON 格式的采购推荐报告，包含推荐供应商、理由和详细分析",
            agent=self.cost_agent,
            context=[sourcing_task],
            callback=self._on_analysis_complete,
        )

        # 创建并执行 Crew
        crew = Crew(
            agents=[self.sourcing_agent, self.cost_agent],
            tasks=[sourcing_task, cost_task],
            process=Process.sequential,
            verbose=True,
        )

        result = crew.kickoff()

        # 尝试解析结果
        try:
            report = json.loads(str(result))
        except (json.JSONDecodeError, TypeError):
            report = {"raw_result": str(result)}

        await ws_manager.send_report(report)
        return report

    def _on_sourcing_complete(self, output):
        """寻源任务完成回调"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            loop.create_task(
                ws_manager.send_progress("search", "success", "寻源阶段完成，开始成本分析")
            )
        except Exception:
            pass

    def _on_analysis_complete(self, output):
        """成本分析任务完成回调"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            loop.create_task(
                ws_manager.send_progress("analysis", "success", "成本分析完成")
            )
        except Exception:
            pass
```

- [ ] **步骤 5：创建 crew/__init__.py**

```python
from .srm_crew import SRMCrew
```

- [ ] **步骤 6：提交**

```bash
git add agents/ crew/
git commit -m "feat: 寻源 Agent + 成本分析 Agent 定义，CrewAI Crew 编排"
```

---

## 任务 7：FastAPI 后端入口

**文件：**
- 创建：`main.py`

- [ ] **步骤 1：创建 main.py**

```python
import asyncio
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from ws.manager import ws_manager
from crew.srm_crew import SRMCrew
from tools.browser_manager import browser_manager

app = FastAPI(title="SRM 多 Agent 采购系统")

# 挂载静态文件
app.mount("/static", StaticFiles(directory="web"), name="static")

@app.get("/")
async def index():
    return FileResponse("web/index.html")

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)

            if msg.get("type") == "procurement_request":
                requirement = msg.get("requirement", "")
                if not requirement:
                    await ws_manager.send_error("请输入采购需求")
                    continue

                # 在后台启动 Crew
                asyncio.create_task(run_crew(requirement))

            elif msg.get("type") == "captcha_response":
                # 验证码响应由 ws_manager 内部处理
                pass

            elif msg.get("type") == "cancel":
                # 取消操作，关闭浏览器
                await browser_manager.close()
                await ws_manager.send_progress("cancel", "success", "操作已取消")

    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception as e:
        ws_manager.disconnect(websocket)

async def run_crew(requirement: str):
    """后台运行 Crew"""
    try:
        await ws_manager.send_progress("start", "started", f"开始处理采购需求：{requirement}")
        crew = SRMCrew()
        result = await crew.run(requirement)
    except Exception as e:
        await ws_manager.send_error(f"处理出错：{str(e)}")
    finally:
        await browser_manager.close()

@app.on_event("shutdown")
async def shutdown():
    await browser_manager.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

- [ ] **步骤 2：提交**

```bash
git add main.py
git commit -m "feat: FastAPI 入口，WebSocket 端点，Crew 后台执行"
```

---

## 任务 8：前端页面

**文件：**
- 创建：`web/index.html`, `web/style.css`, `web/app.js`

- [ ] **步骤 1：创建 web/style.css**

```css
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, "Microsoft YaHei", sans-serif; background: #f5f7fa; color: #333; }

.container { max-width: 1200px; margin: 0 auto; padding: 20px; }
h1 { text-align: center; margin-bottom: 24px; color: #1a1a2e; }

/* 输入区 */
.input-section { background: #fff; border-radius: 12px; padding: 24px; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }
.input-row { display: flex; gap: 12px; }
.input-row input { flex: 1; padding: 12px 16px; border: 2px solid #e0e0e0; border-radius: 8px; font-size: 16px; }
.input-row input:focus { outline: none; border-color: #4a90d9; }
.btn-submit { padding: 12px 32px; background: #4a90d9; color: #fff; border: none; border-radius: 8px; font-size: 16px; cursor: pointer; }
.btn-submit:hover { background: #357abd; }
.btn-submit:disabled { background: #ccc; cursor: not-allowed; }
.btn-cancel { padding: 12px 32px; background: #e74c3c; color: #fff; border: none; border-radius: 8px; font-size: 16px; cursor: pointer; display: none; }

/* 进度区 */
.progress-section { background: #fff; border-radius: 12px; padding: 24px; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); display: none; }
.progress-bar-container { background: #e0e0e0; border-radius: 8px; height: 8px; margin: 16px 0; }
.progress-bar { height: 8px; border-radius: 8px; background: linear-gradient(90deg, #4a90d9, #67b26f); transition: width 0.5s; width: 0%; }
.steps { display: flex; justify-content: space-between; margin-top: 12px; }
.step { text-align: center; font-size: 14px; color: #999; }
.step.active { color: #4a90d9; font-weight: bold; }
.step.done { color: #67b26f; }
.spinner { display: inline-block; width: 20px; height: 20px; border: 3px solid #e0e0e0; border-top-color: #4a90d9; border-radius: 50%; animation: spin 0.8s linear infinite; margin-right: 8px; vertical-align: middle; }
@keyframes spin { to { transform: rotate(360deg); } }
.progress-log { margin-top: 16px; max-height: 120px; overflow-y: auto; font-size: 14px; }
.progress-log p { padding: 4px 0; border-bottom: 1px solid #f0f0f0; }

/* 验证码 */
.captcha-section { background: #fff3cd; border-radius: 8px; padding: 16px; margin-top: 12px; display: none; }
.captcha-section img { max-width: 400px; border: 1px solid #ddd; border-radius: 4px; }
.captcha-input { margin-top: 8px; display: flex; gap: 8px; }
.captcha-input input { padding: 8px 12px; border: 2px solid #f0ad4e; border-radius: 4px; }

/* 供应商表格 */
.table-section { background: #fff; border-radius: 12px; padding: 24px; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); display: none; }
.filters { display: flex; gap: 12px; margin-bottom: 16px; flex-wrap: wrap; align-items: center; }
.filters select { padding: 8px 12px; border: 1px solid #ddd; border-radius: 6px; font-size: 14px; }
.filters label { font-size: 14px; color: #666; }
.btn-reset { padding: 6px 16px; background: #eee; border: none; border-radius: 6px; cursor: pointer; font-size: 14px; }
.btn-compare { padding: 8px 20px; background: #67b26f; color: #fff; border: none; border-radius: 6px; cursor: pointer; font-size: 14px; }
.btn-compare:disabled { background: #ccc; }

table { width: 100%; border-collapse: collapse; }
th { background: #f8f9fa; padding: 12px 8px; text-align: left; font-size: 14px; border-bottom: 2px solid #e0e0e0; cursor: pointer; user-select: none; white-space: nowrap; }
th:hover { background: #e8edf2; }
th .sort-icon { margin-left: 4px; font-size: 12px; }
td { padding: 10px 8px; border-bottom: 1px solid #f0f0f0; font-size: 14px; }
tr:hover { background: #f8f9ff; }
td input[type="checkbox"] { cursor: pointer; }

.status-quoted { color: #67b26f; }
.status-chatting { color: #f0ad4e; }
.status-timeout { color: #e74c3c; }
.status-searching { color: #4a90d9; }
.status-error { color: #e74c3c; }

/* 对比面板 */
.compare-section { background: #fff; border-radius: 12px; padding: 24px; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); display: none; }
.compare-table { width: 100%; border-collapse: collapse; }
.compare-table th, .compare-table td { padding: 10px 12px; border: 1px solid #e0e0e0; text-align: center; }
.compare-table th { background: #f8f9fa; }
.best { color: #67b26f; font-weight: bold; }

/* 报告区 */
.report-section { background: #fff; border-radius: 12px; padding: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); display: none; }
.recommendation { background: #e8f5e9; border-radius: 8px; padding: 16px; margin-bottom: 16px; }
.recommendation h3 { color: #2e7d32; margin-bottom: 8px; }
.analysis-item { padding: 12px 0; border-bottom: 1px solid #f0f0f0; }
.analysis-item h4 { color: #555; margin-bottom: 4px; }
```

- [ ] **步骤 2：创建 web/index.html**

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SRM 智能采购系统</title>
    <link rel="stylesheet" href="/static/style.css">
</head>
<body>
    <div class="container">
        <h1>SRM 智能采购系统</h1>

        <!-- 输入区 -->
        <div class="input-section">
            <div class="input-row">
                <input type="text" id="requirement" placeholder="输入采购需求，如：采购1000个M8不锈钢螺栓" />
                <button class="btn-submit" id="btnSubmit" onclick="submitRequest()">提交</button>
                <button class="btn-cancel" id="btnCancel" onclick="cancelRequest()">取消</button>
            </div>
        </div>

        <!-- 进度区 -->
        <div class="progress-section" id="progressSection">
            <h3><span class="spinner" id="spinner"></span>处理中...</h3>
            <div class="progress-bar-container">
                <div class="progress-bar" id="progressBar"></div>
            </div>
            <div class="steps">
                <div class="step" id="step-login" data-step="login">登录</div>
                <div class="step" id="step-search" data-step="search">搜索</div>
                <div class="step" id="step-shop_info" data-step="shop_info">店铺信息</div>
                <div class="step" id="step-inquiry" data-step="inquiry">询价</div>
                <div class="step" id="step-collect" data-step="collect">收集回复</div>
                <div class="step" id="step-analysis" data-step="analysis">成本分析</div>
            </div>
            <div class="progress-log" id="progressLog"></div>

            <!-- 验证码 -->
            <div class="captcha-section" id="captchaSection">
                <p>请在弹出的浏览器窗口中完成验证码：</p>
                <img id="captchaImg" />
            </div>
        </div>

        <!-- 供应商表格 -->
        <div class="table-section" id="tableSection">
            <h3>供应商寻源结果</h3>
            <div class="filters">
                <label>评分 >=</label>
                <select id="filterRating" onchange="applyFilters()">
                    <option value="0">全部</option>
                    <option value="4.0">4.0+</option>
                    <option value="4.5">4.5+</option>
                </select>
                <label>交期 <=</label>
                <select id="filterDelivery" onchange="applyFilters()">
                    <option value="999">全部</option>
                    <option value="7">7天</option>
                    <option value="15">15天</option>
                    <option value="30">30天</option>
                </select>
                <label>规模</label>
                <select id="filterScale" onchange="applyFilters()">
                    <option value="">全部</option>
                    <option value="50">50人+</option>
                    <option value="100">100人+</option>
                    <option value="200">200人+</option>
                </select>
                <button class="btn-reset" onclick="resetFilters()">重置</button>
                <button class="btn-compare" id="btnCompare" onclick="showCompare()" disabled>对比选中 (<span id="compareCount">0</span>)</button>
            </div>
            <table>
                <thead>
                    <tr>
                        <th width="40"><input type="checkbox" id="checkAll" onchange="toggleAll()" /></th>
                        <th onclick="sortTable('name')">供应商 <span class="sort-icon"></span></th>
                        <th onclick="sortTable('rating')">评分 <span class="sort-icon"></span></th>
                        <th onclick="sortTable('years_in_business')">成立年限 <span class="sort-icon"></span></th>
                        <th>规模</th>
                        <th>复购率</th>
                        <th onclick="sortTable('unit_price')">单价 <span class="sort-icon"></span></th>
                        <th>MOQ</th>
                        <th onclick="sortTable('delivery_days')">交期 <span class="sort-icon"></span></th>
                        <th>付款方式</th>
                        <th>状态</th>
                    </tr>
                </thead>
                <tbody id="supplierTable"></tbody>
            </table>
        </div>

        <!-- 对比面板 -->
        <div class="compare-section" id="compareSection">
            <h3>供应商对比</h3>
            <table class="compare-table" id="compareTable"></table>
            <button class="btn-reset" onclick="hideCompare()" style="margin-top:12px;">关闭对比</button>
        </div>

        <!-- 报告区 -->
        <div class="report-section" id="reportSection">
            <h3>采购推荐报告</h3>
            <div id="reportContent"></div>
        </div>
    </div>

    <script src="/static/app.js"></script>
</body>
</html>
```

- [ ] **步骤 3：创建 web/app.js**

```javascript
// === 状态 ===
let ws = null;
let suppliers = [];
let sortField = null;
let sortAsc = true;
let selectedIndices = new Set();

const statusMap = {
    searching: { text: "搜索中", class: "status-searching" },
    chatting: { text: "询价中", class: "status-chatting" },
    quoted: { text: "已报价", class: "status-quoted" },
    timeout: { text: "超时", class: "status-timeout" },
    error: { text: "出错", class: "status-error" },
};

const stepOrder = ["login", "search", "shop_info", "inquiry", "collect", "analysis"];

// === WebSocket ===
function connectWS() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${protocol}//${location.host}/ws`);
    ws.onmessage = (event) => handleMessage(JSON.parse(event.data));
    ws.onclose = () => setTimeout(connectWS, 3000);
}

function handleMessage(msg) {
    switch (msg.type) {
        case "progress": handleProgress(msg); break;
        case "supplier_update": handleSupplierUpdate(msg); break;
        case "captcha": handleCaptcha(msg); break;
        case "report": handleReport(msg); break;
        case "error": handleError(msg); break;
    }
}

// === 提交/取消 ===
function submitRequest() {
    const input = document.getElementById("requirement");
    const requirement = input.value.trim();
    if (!requirement) return;

    ws.send(JSON.stringify({ type: "procurement_request", requirement }));
    document.getElementById("btnSubmit").disabled = true;
    document.getElementById("btnCancel").style.display = "inline-block";
    document.getElementById("progressSection").style.display = "block";
    document.getElementById("tableSection").style.display = "block";
    document.getElementById("reportSection").style.display = "none";
    document.getElementById("compareSection").style.display = "none";
    document.getElementById("progressLog").innerHTML = "";
    suppliers = [];
    selectedIndices.clear();
    renderTable();
    updateCompareButton();
    resetSteps();
}

function cancelRequest() {
    ws.send(JSON.stringify({ type: "cancel" }));
    document.getElementById("btnSubmit").disabled = false;
    document.getElementById("btnCancel").style.display = "none";
}

// === 进度 ===
function handleProgress(msg) {
    // 更新步骤指示器
    const stepIdx = stepOrder.indexOf(msg.step);
    if (stepIdx >= 0) {
        for (let i = 0; i < stepOrder.length; i++) {
            const el = document.getElementById(`step-${stepOrder[i]}`);
            if (i < stepIdx) el.className = "step done";
            else if (i === stepIdx) el.className = msg.status === "success" ? "step done" : "step active";
            else el.className = "step";
        }
        // 进度条
        const pct = Math.round(((stepIdx + (msg.status === "success" ? 1 : 0.5)) / stepOrder.length) * 100);
        document.getElementById("progressBar").style.width = pct + "%";
    }

    // 日志
    const log = document.getElementById("progressLog");
    const icon = msg.status === "success" ? "✅" : msg.status === "error" ? "❌" : "🔄";
    log.innerHTML += `<p>${icon} ${msg.message}</p>`;
    log.scrollTop = log.scrollHeight;

    // 完成
    if (msg.step === "analysis" && msg.status === "success") {
        document.getElementById("spinner").style.display = "none";
        document.getElementById("btnSubmit").disabled = false;
        document.getElementById("btnCancel").style.display = "none";
    }
}

function resetSteps() {
    stepOrder.forEach(s => document.getElementById(`step-${s}`).className = "step");
    document.getElementById("progressBar").style.width = "0%";
    document.getElementById("spinner").style.display = "inline-block";
}

// === 供应商更新 ===
function handleSupplierUpdate(msg) {
    const idx = msg.index;
    if (idx < suppliers.length) {
        suppliers[idx] = { ...suppliers[idx], ...msg.supplier };
    } else {
        suppliers.push(msg.supplier);
    }
    renderTable();
}

// === 表格渲染 ===
function renderTable() {
    let data = getFilteredSuppliers();

    // 排序
    if (sortField) {
        data.sort((a, b) => {
            let va = getSortValue(a, sortField);
            let vb = getSortValue(b, sortField);
            if (va === null) return 1;
            if (vb === null) return -1;
            return sortAsc ? (va > vb ? 1 : -1) : (va < vb ? 1 : -1);
        });
    }

    const tbody = document.getElementById("supplierTable");
    tbody.innerHTML = data.map((s, i) => {
        const realIdx = suppliers.indexOf(s);
        const q = s.quote || {};
        const st = statusMap[s.status] || { text: s.status || "-", class: "" };
        return `<tr>
            <td><input type="checkbox" ${selectedIndices.has(realIdx) ? "checked" : ""} onchange="toggleSelect(${realIdx})" /></td>
            <td>${s.name || "-"}</td>
            <td>${s.rating || "-"}</td>
            <td>${s.years_in_business ? s.years_in_business + "年" : "-"}</td>
            <td>${s.company_scale || "-"}</td>
            <td>${s.repurchase_rate || "-"}</td>
            <td>${q.unit_price != null ? q.unit_price : "-"}</td>
            <td>${q.moq != null ? q.moq : "-"}</td>
            <td>${q.delivery_days != null ? q.delivery_days + "天" : "-"}</td>
            <td>${q.payment_terms || "-"}</td>
            <td><span class="${st.class}">${st.text}</span></td>
        </tr>`;
    }).join("");
}

function getSortValue(s, field) {
    if (field === "unit_price" || field === "delivery_days") {
        return s.quote ? s.quote[field] : null;
    }
    return s[field] != null ? s[field] : null;
}

// === 排序 ===
function sortTable(field) {
    if (sortField === field) sortAsc = !sortAsc;
    else { sortField = field; sortAsc = true; }
    renderTable();
}

// === 筛选 ===
function getFilteredSuppliers() {
    const minRating = parseFloat(document.getElementById("filterRating").value);
    const maxDelivery = parseInt(document.getElementById("filterDelivery").value);
    const minScale = document.getElementById("filterScale").value;

    return suppliers.filter(s => {
        if (minRating && (s.rating == null || s.rating < minRating)) return false;
        if (maxDelivery < 999 && s.quote && s.quote.delivery_days && s.quote.delivery_days > maxDelivery) return false;
        if (minScale) {
            const scale = parseInt((s.company_scale || "0").replace(/\D/g, ""));
            if (scale < parseInt(minScale)) return false;
        }
        return true;
    });
}

function applyFilters() { renderTable(); }
function resetFilters() {
    document.getElementById("filterRating").value = "0";
    document.getElementById("filterDelivery").value = "999";
    document.getElementById("filterScale").value = "";
    renderTable();
}

// === 选择/对比 ===
function toggleSelect(idx) {
    if (selectedIndices.has(idx)) selectedIndices.delete(idx);
    else selectedIndices.add(idx);
    updateCompareButton();
    renderTable();
}

function toggleAll() {
    const checked = document.getElementById("checkAll").checked;
    if (checked) suppliers.forEach((_, i) => selectedIndices.add(i));
    else selectedIndices.clear();
    updateCompareButton();
    renderTable();
}

function updateCompareButton() {
    document.getElementById("compareCount").textContent = selectedIndices.size;
    document.getElementById("btnCompare").disabled = selectedIndices.size < 2;
}

function showCompare() {
    const selected = [...selectedIndices].map(i => suppliers[i]).filter(Boolean);
    if (selected.length < 2) return;

    const dimensions = [
        { key: "unit_price", label: "单价", getter: s => s.quote?.unit_price, lower: true },
        { key: "moq", label: "MOQ", getter: s => s.quote?.moq, lower: true },
        { key: "delivery_days", label: "交期", getter: s => s.quote?.delivery_days, lower: true, suffix: "天" },
        { key: "rating", label: "评分", getter: s => s.rating, lower: false },
        { key: "repurchase_rate", label: "复购率", getter: s => parseFloat((s.repurchase_rate||"0").replace("%","")), lower: false, suffix: "%" },
        { key: "years_in_business", label: "成立年限", getter: s => s.years_in_business, lower: false, suffix: "年" },
        { key: "company_scale", label: "规模", getter: s => parseInt((s.company_scale||"0").replace(/\D/g,"")), lower: false, suffix: "人+" },
    ];

    let html = `<tr><th></th>${selected.map(s => `<th>${s.name}</th>`).join("")}</tr>`;
    for (const dim of dimensions) {
        const values = selected.map(dim.getter);
        const validValues = values.filter(v => v != null && !isNaN(v));
        const best = validValues.length > 0 ? (dim.lower ? Math.min(...validValues) : Math.max(...validValues)) : null;

        html += `<tr><td><strong>${dim.label}</strong></td>`;
        for (let i = 0; i < selected.length; i++) {
            const v = values[i];
            const display = v != null && !isNaN(v) ? v + (dim.suffix || "") : "-";
            const isBest = v != null && v === best;
            html += `<td class="${isBest ? "best" : ""}">${display}${isBest ? " ⭐" : ""}</td>`;
        }
        html += `</tr>`;
    }

    document.getElementById("compareTable").innerHTML = html;
    document.getElementById("compareSection").style.display = "block";
}

function hideCompare() {
    document.getElementById("compareSection").style.display = "none";
}

// === 验证码 ===
function handleCaptcha(msg) {
    document.getElementById("captchaSection").style.display = "block";
    document.getElementById("captchaImg").src = "data:image/png;base64," + msg.image_base64;
}

// === 报告 ===
function handleReport(msg) {
    const data = msg.data || {};
    const section = document.getElementById("reportSection");
    section.style.display = "block";

    let html = "";
    if (data.recommendation) {
        html += `<div class="recommendation">
            <h3>推荐供应商：${data.recommendation.supplier}</h3>
            <p>${data.recommendation.reason}</p>
        </div>`;
    }
    if (data.analysis) {
        const a = data.analysis;
        if (a.historical_benchmark) {
            html += `<div class="analysis-item"><h4>历史价格对比</h4><p>${a.historical_benchmark}</p></div>`;
        }
        if (a.market_trend) {
            html += `<div class="analysis-item"><h4>市场行情</h4><p>${a.market_trend}</p></div>`;
        }
        if (a.tco_ranking && a.tco_ranking.length) {
            html += `<div class="analysis-item"><h4>TCO 排名</h4><table class="compare-table">
                <tr><th>供应商</th><th>单价</th><th>TCO</th><th>历史对比</th></tr>`;
            for (const r of a.tco_ranking) {
                html += `<tr><td>${r.supplier}</td><td>${r.unit_price}</td><td>${r.tco}</td><td>${r.price_vs_history || "-"}</td></tr>`;
            }
            html += `</table></div>`;
        }
    }
    if (data.raw_result) {
        html += `<div class="analysis-item"><h4>原始结果</h4><pre style="white-space:pre-wrap;">${data.raw_result}</pre></div>`;
    }

    document.getElementById("reportContent").innerHTML = html;
}

// === 错误 ===
function handleError(msg) {
    const log = document.getElementById("progressLog");
    log.innerHTML += `<p>❌ ${msg.message}</p>`;
    document.getElementById("btnSubmit").disabled = false;
    document.getElementById("btnCancel").style.display = "none";
}

// === 初始化 ===
connectWS();
```

- [ ] **步骤 4：提交**

```bash
git add web/
git commit -m "feat: 前端页面（进度指示器、供应商表格排序筛选对比、采购报告）"
```

---

## 任务 9：知识库说明与最终整合

**文件：**
- 创建：`knowledge/README.md`, `data/` 目录确认

- [ ] **步骤 1：创建 knowledge/README.md**

```markdown
# 成本分析 Agent 知识库

本目录用于扩展成本分析 Agent 的知识和数据源。

## 如何添加新数据源

1. 在 `tools/` 目录下创建新的工具文件（继承 `BaseTool`）
2. 在 `agents/cost_agent.py` 中将新工具注册到 Agent 的 `tools` 列表
3. 在 `crew/srm_crew.py` 的成本分析任务描述中添加对新工具的使用说明

## 如何添加市场数据账号

1. 在 `.env` 中添加新的账号密码环境变量
2. 在 `config.py` 中添加对应的配置项
3. 在 `tools/market_price.py` 中添加新数据源的抓取逻辑

## 后续计划

- 对接隆众资讯（需要 Playwright 登录）
- 对接真实历史采购数据库
- 添加行业分析报告数据源
```

- [ ] **步骤 2：确保 data 目录存在**

```bash
mkdir -p data
```

- [ ] **步骤 3：最终提交**

```bash
git add knowledge/ data/
git commit -m "feat: 知识库说明文档，项目初始版本完成"
```

---

## 任务 10：启动验证

- [ ] **步骤 1：启动服务**

```bash
cd "D:\qq lab\SRM 项目\srm-agent"
python main.py
```

- [ ] **步骤 2：浏览器访问验证**

打开 `http://localhost:8000`，确认：
- 页面正常加载
- WebSocket 连接成功
- 输入采购需求后进度指示器显示
- 表格和对比功能可用

- [ ] **步骤 3：修复启动问题并提交**

```bash
git add -A
git commit -m "fix: 修复启动问题"
```
