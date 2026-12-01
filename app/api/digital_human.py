from app.security import principal_from_token
from app.config import SESSION_COOKIE, CORS_ORIGINS
from fastapi import APIRouter, WebSocket
from typing import Dict

router = APIRouter()

@router.websocket("/ws/digital_human/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """
    WebSocket 数字人（完整路径含 main 中 prefix 时为 /api/ws/digital_human/{session_id}）
    """
    token = websocket.cookies.get(SESSION_COOKIE, "")
    origin = websocket.headers.get("origin", "")
    try:
        principal_from_token(token)
        if origin and origin not in CORS_ORIGINS and origin.split("://", 1)[-1] != websocket.headers.get('host'):
            raise ValueError('origin')
    except Exception:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    try:
        while True:
            # 接收客户端消息
            data = await websocket.receive_text()
            
            # 模拟数字人响应
            response = {
                "type": "digital_human",
                "session_id": session_id,
                "message": "数字人响应",
                "mode": "demo",
                "audio_url": None,
                "video_url": None
            }
            
            # 发送响应
            await websocket.send_json(response)
    except Exception as e:
        __import__("logging").getLogger(__name__).warning("WebSocket error: %s", type(e).__name__)

    finally:
        await websocket.close()