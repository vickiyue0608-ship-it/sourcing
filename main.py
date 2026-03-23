import asyncio
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from ws.manager import ws_manager
from crew.srm_crew import SRMCrew
from tools.browser_manager import browser_manager

app = FastAPI(title="SRM 多 Agent 采购系统")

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
        await ws_manager.send_progress("start", "started", f"开始处理采购需求：{requirement}")
        crew = SRMCrew()
        await crew.run(requirement)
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
