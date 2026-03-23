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
