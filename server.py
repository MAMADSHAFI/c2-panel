import asyncio
import json
import base64
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

app = FastAPI()

# active agents: id -> websocket
agents = {}
# screenshots: id -> base64 string
screenshots = {}

# HTML for the web panel (we'll create this later)
@app.get("/", response_class=HTMLResponse)
async def index():
    return "Panel is running. Go to /panel"

@app.websocket("/ws/agent")
async def agent_endpoint(websocket: WebSocket):
    await websocket.accept()
    agent_id = None
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            if msg["type"] == "register":
                agent_id = msg["id"]
                agents[agent_id] = websocket
                print(f"Agent connected: {agent_id}")
            elif msg["type"] == "output":
                # forward to the web client that is watching this agent
                # simplified: just print
                print(f"[{agent_id}] {msg['data']}")
            elif msg["type"] == "screenshot":
                screenshots[agent_id] = msg["data"]
                print(f"Screenshot received from {agent_id}")
    except WebSocketDisconnect:
        if agent_id:
            agents.pop(agent_id, None)
            screenshots.pop(agent_id, None)
            print(f"Agent disconnected: {agent_id}")

@app.post("/upload_screenshot")
async def upload_screenshot(request: Request):
    data = await request.json()
    agent_id = data["id"]
    screenshots[agent_id] = data["data"]
    return {"status": "ok"}

@app.websocket("/ws/panel")
async def panel_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            if msg["type"] == "command":
                target = msg["target"]
                cmd = msg["cmd"]
                if target in agents:
                    await agents[target].send_text(json.dumps({"type": "command", "cmd": cmd}))
            elif msg["type"] == "get_screenshot":
                target = msg["target"]
                if target in screenshots:
                    await websocket.send_text(json.dumps({"type": "screenshot", "id": target, "data": screenshots[target]}))
            elif msg["type"] == "list":
                await websocket.send_text(json.dumps({"type": "agents", "agents": list(agents.keys())}))
    except WebSocketDisconnect:
        pass

import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)