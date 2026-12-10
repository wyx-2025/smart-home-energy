"""WebSocket /ws：連上後先收到完整狀態，之後每次狀態改變都會收到新的 StateOut JSON。"""

from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()


@router.websocket("/ws")
async def state_stream(websocket: WebSocket) -> None:
    """保持連線；用戶端送來的訊息一律忽略（指令請走 REST）。"""
    service = websocket.app.state.service
    await service.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        service.disconnect(websocket)
