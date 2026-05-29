import asyncio
import json
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv

load_dotenv()
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from ws.manager import ws_manager
from crew.srm_crew import SRMCrew
from tools.browser_manager import browser_manager
from tools.supplier_intelligence_runner import result_to_report_dict, run_supplier_intelligence


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时不需要特殊操作
    yield
    # 关闭时清理浏览器
    await browser_manager.close()


app = FastAPI(title="SRM 多 Agent 采购系统", lifespan=lifespan)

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
                asyncio.create_task(run_crew(requirement))

            elif msg.get("type") == "cancel":
                await browser_manager.close()
                await ws_manager.send_progress("cancel", "success", "操作已取消")

    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


async def run_crew(requirement: str):
    """后台运行 Crew"""
    try:
        await ws_manager.send_progress(
            "start", "started", f"开始处理采购需求：{requirement}"
        )
        if is_supplier_intelligence_request(requirement):
            await run_supplier_intelligence_flow(requirement)
            return
        crew = SRMCrew()
        await crew.run(requirement)
    except Exception as e:
        import traceback

        traceback.print_exc()
        await ws_manager.send_error(f"处理出错：{str(e)}")
    finally:
        await browser_manager.close()


def is_supplier_intelligence_request(requirement: str) -> bool:
    """识别偏供应商情报/资质核验的需求，避免误走询价流程。"""
    keywords = (
        "供应商",
        "寻源",
        "询源",
        "塑胶",
        "塑料",
        "原材料",
        "PC",
        "ABS",
        "RoHS",
        "天眼查",
        "官网",
    )
    return any(keyword.lower() in requirement.lower() for keyword in keywords)


async def run_supplier_intelligence_flow(requirement: str):
    await ws_manager.send_progress("parse", "started", "正在解析供应商寻源需求")
    await ws_manager.send_progress("search", "started", "正在搜索公开候选供应商链接")
    result = await run_supplier_intelligence(requirement)
    await ws_manager.send_progress(
        "extract",
        "success",
        f"公开页面抽取完成：候选 {len(result.suppliers)} 家，访问页面 {result.crawl_report.pages_visited} 个",
    )
    await ws_manager.send_progress("analysis", "success", "供应商证据评分完成")
    await ws_manager.send_report(result_to_report_dict(result))


if __name__ == "__main__":
    import argparse
    import uvicorn

    parser = argparse.ArgumentParser(description="SRM采购系统服务")
    parser.add_argument(
        "--port", type=int, default=8000, help="服务端口号 (默认: 8000)"
    )
    parser.add_argument(
        "--host", type=str, default="0.0.0.0", help="绑定地址 (默认: 0.0.0.0)"
    )
    args = parser.parse_args()

    print(f"🚀 SRM采购系统服务启动中...")
    print(f"📡 访问地址: http://localhost:{args.port}")
    print(f"🌐 网络地址: http://{args.host}:{args.port}")
    print("📋 按 Ctrl+C 停止服务")
    print("=" * 50)

    uvicorn.run(app, host=args.host, port=args.port)
