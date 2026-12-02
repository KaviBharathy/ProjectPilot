"""Module 07, 08 & 09: FastAPI REST, WebSocket Sync, Rate Limiting & SSE Server."""
import asyncio
import os
from pathlib import Path
from typing import List
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from ai_service import PilotAIService
from analytics import compute_board_analytics
from config import APP_TITLE, APP_VERSION, BACKUP_JSON_PATH, DEFAULT_DB_PATH
from models import (
    AIPromptRequest,
    AnalyticsSummary,
    TaskCreate,
    TaskResponse,
    TaskStatusUpdate,
)
from storage import StorageManager, TaskNotFoundError

limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title=APP_TITLE, version=APP_VERSION)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

ai_service = PilotAIService()


def get_storage() -> StorageManager:
    db_path = os.getenv("PILOT_DB_PATH", DEFAULT_DB_PATH)
    return StorageManager(db_path=db_path, seed=True)


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: str) -> None:
        for connection in list(self.active_connections):
            try:
                await connection.send_text(message)
            except Exception:
                self.disconnect(connection)


manager = ConnectionManager()


@app.get("/", include_in_schema=False)
async def serve_dashboard():
    index_path = Path(__file__).parent / "static" / "index.html"
    return FileResponse(index_path)


@app.websocket("/ws/board")
async def websocket_board(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.get("/api/tasks", response_model=List[TaskResponse])
@limiter.limit("60/minute")
async def list_tasks(request: Request):
    return get_storage().get_all_tasks()


@app.post("/api/tasks", response_model=TaskResponse, status_code=201)
@limiter.limit("30/minute")
async def create_task(request: Request, payload: TaskCreate):
    created = get_storage().create_task(payload)
    await manager.broadcast("board_updated")
    return created


@app.patch("/api/tasks/{task_id}/status", response_model=TaskResponse)
@limiter.limit("60/minute")
async def update_task_status(request: Request, task_id: int, payload: TaskStatusUpdate):
    try:
        updated = get_storage().update_status(task_id, payload.status)
        await manager.broadcast("board_updated")
        return updated
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.delete("/api/tasks/{task_id}")
@limiter.limit("30/minute")
async def delete_task(request: Request, task_id: int):
    try:
        get_storage().delete_task(task_id)
        await manager.broadcast("board_updated")
        return {"deleted": True, "id": task_id}
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/analytics", response_model=AnalyticsSummary)
@limiter.limit("60/minute")
async def get_analytics(request: Request):
    tasks = get_storage().get_all_tasks()
    return compute_board_analytics(tasks)


@app.post("/api/backup")
async def export_backup():
    saved_path = get_storage().export_to_json_file(BACKUP_JSON_PATH)
    return {"status": "exported", "file_path": saved_path}


@app.post("/api/pilot/stream")
@limiter.limit("10/minute")
async def stream_ai_tasks(request: Request, payload: AIPromptRequest):
    storage = get_storage()
    loop = asyncio.get_running_loop()

    def event_stream():
        for chunk in ai_service.stream_validated_tasks(
            goal=payload.goal,
            provider=payload.provider,
            storage=storage,
            model_name=payload.model_name,
        ):
            if '"type": "task"' in chunk:
                asyncio.run_coroutine_threadsafe(manager.broadcast("board_updated"), loop)
            yield chunk

    return StreamingResponse(event_stream(), media_type="text/event-stream")
