from __future__ import annotations

import json
import secrets
from dataclasses import dataclass

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles


app = FastAPI(title="Remote Desktop Core")


@dataclass
class Session:
    code: str
    agent: WebSocket | None = None
    viewer: WebSocket | None = None


sessions: dict[str, Session] = {}


def new_code() -> str:
    while True:
        code = f"{secrets.randbelow(1_000_000):06d}"
        if code not in sessions:
            return code


async def safe_send(socket: WebSocket | None, payload: dict) -> None:
    if socket is None:
        return
    try:
        await socket.send_text(json.dumps(payload))
    except RuntimeError:
        pass


@app.get("/")
async def index() -> FileResponse:
    return FileResponse("web/index.html")


@app.get("/api/sessions")
async def list_sessions() -> JSONResponse:
    return JSONResponse(
        [
            {
                "code": session.code,
                "agentOnline": session.agent is not None,
                "viewerOnline": session.viewer is not None,
            }
            for session in sessions.values()
        ]
    )


@app.websocket("/ws/agent")
async def agent_socket(socket: WebSocket) -> None:
    await socket.accept()
    code = new_code()
    session = Session(code=code, agent=socket)
    sessions[code] = session
    await safe_send(socket, {"type": "registered", "code": code})

    try:
        while True:
            message = await socket.receive_text()
            payload = json.loads(message)
            if payload.get("type") in {"frame", "status"}:
                await safe_send(session.viewer, payload)
            elif payload.get("type") == "disconnect":
                await safe_send(session.viewer, {"type": "disconnected"})
                break
    except (WebSocketDisconnect, json.JSONDecodeError):
        pass
    finally:
        await safe_send(session.viewer, {"type": "agent_offline"})
        sessions.pop(code, None)


@app.websocket("/ws/viewer/{code}")
async def viewer_socket(socket: WebSocket, code: str) -> None:
    await socket.accept()
    session = sessions.get(code)
    if session is None or session.agent is None:
        await safe_send(socket, {"type": "error", "message": "连接码无效或被控端不在线"})
        await socket.close()
        return

    if session.viewer is not None:
        await safe_send(socket, {"type": "error", "message": "该被控端已经有控制端连接"})
        await socket.close()
        return

    session.viewer = socket
    await safe_send(socket, {"type": "connected", "code": code})
    await safe_send(session.agent, {"type": "viewer_connected"})

    try:
        while True:
            message = await socket.receive_text()
            payload = json.loads(message)
            if payload.get("type") == "disconnect":
                await safe_send(session.agent, {"type": "disconnect"})
                await safe_send(socket, {"type": "disconnected"})
                break
            await safe_send(session.agent, payload)
    except (WebSocketDisconnect, json.JSONDecodeError):
        pass
    finally:
        if session.viewer is socket:
            session.viewer = None
        await safe_send(session.agent, {"type": "viewer_disconnected"})


app.mount("/static", StaticFiles(directory="web"), name="static")
