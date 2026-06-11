from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import time
from dataclasses import dataclass
from typing import Any

import pyautogui
import websockets
from PIL import Image


pyautogui.FAILSAFE = True


@dataclass
class Quality:
    fps: int = 8
    scale: float = 0.75
    jpeg_quality: int = 55

    @property
    def interval(self) -> float:
        return 1 / max(1, min(self.fps, 30))


def encode_screenshot(quality: Quality) -> tuple[str, int, int]:
    image = pyautogui.screenshot()
    width, height = image.size
    if quality.scale < 1:
        image = image.resize(
            (max(1, int(width * quality.scale)), max(1, int(height * quality.scale))),
            Image.Resampling.BILINEAR,
        )
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=quality.jpeg_quality, optimize=True)
    return base64.b64encode(buffer.getvalue()).decode("ascii"), width, height


def clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(value, upper))


def screen_point(payload: dict[str, Any]) -> tuple[int, int]:
    screen_w, screen_h = pyautogui.size()
    x = int(clamp(float(payload.get("x", 0)), 0, 1) * (screen_w - 1))
    y = int(clamp(float(payload.get("y", 0)), 0, 1) * (screen_h - 1))
    x = int(clamp(x, 1, max(1, screen_w - 2)))
    y = int(clamp(y, 1, max(1, screen_h - 2)))
    return x, y


def apply_input(payload: dict[str, Any]) -> None:
    event = payload.get("event")
    if event == "move":
        pyautogui.moveTo(*screen_point(payload), duration=0)
    elif event == "mouse_down":
        pyautogui.mouseDown(*screen_point(payload), button=payload.get("button", "left"))
    elif event == "mouse_up":
        pyautogui.mouseUp(*screen_point(payload), button=payload.get("button", "left"))
    elif event == "click":
        pyautogui.click(*screen_point(payload), button=payload.get("button", "left"))
    elif event == "scroll":
        pyautogui.scroll(int(payload.get("dy", 0)))
    elif event == "key":
        key = str(payload.get("key", "")).lower()
        allowed = {
            "backspace",
            "tab",
            "enter",
            "esc",
            "escape",
            "space",
            "delete",
            "home",
            "end",
            "left",
            "right",
            "up",
            "down",
        }
        if key == " ":
            pyautogui.press("space")
        elif len(key) == 1 or key in allowed:
            pyautogui.press("esc" if key == "escape" else key)


async def capture_loop(ws: Any, quality: Quality, state: dict[str, bool]) -> None:
    while state["running"]:
        start = time.perf_counter()
        if state["viewer_connected"]:
            try:
                data, source_w, source_h = encode_screenshot(quality)
                await ws.send(
                    json.dumps(
                        {
                            "type": "frame",
                            "image": data,
                            "sourceWidth": source_w,
                            "sourceHeight": source_h,
                            "fps": quality.fps,
                            "scale": quality.scale,
                        }
                    )
                )
            except Exception as exc:
                await ws.send(json.dumps({"type": "status", "message": f"截图失败: {exc}"}))
        elapsed = time.perf_counter() - start
        await asyncio.sleep(max(0.01, quality.interval - elapsed))


async def run_agent(server: str) -> None:
    url = server.rstrip("/") + "/ws/agent"
    quality = Quality()
    state = {"running": True, "viewer_connected": False}

    async with websockets.connect(url, max_size=16 * 1024 * 1024) as ws:
        registered = json.loads(await ws.recv())
        print(f"被控端已上线，连接码: {registered['code']}")
        viewer_url = server.rstrip("/").replace("ws://", "http://").replace("wss://", "https://")
        print(f"控制端打开 {viewer_url} 并输入连接码即可控制。")
        task = asyncio.create_task(capture_loop(ws, quality, state))
        try:
            async for message in ws:
                payload = json.loads(message)
                kind = payload.get("type")
                if kind == "viewer_connected":
                    state["viewer_connected"] = True
                    print("控制端已连接")
                elif kind in {"viewer_disconnected", "disconnect"}:
                    state["viewer_connected"] = False
                    print("控制端已断开")
                elif kind == "quality":
                    quality.fps = int(clamp(float(payload.get("fps", quality.fps)), 1, 30))
                    quality.scale = clamp(float(payload.get("scale", quality.scale)), 0.25, 1)
                    quality.jpeg_quality = int(
                        clamp(float(payload.get("jpegQuality", quality.jpeg_quality)), 25, 90)
                    )
                elif kind == "input":
                    try:
                        apply_input(payload)
                    except pyautogui.FailSafeException:
                        await ws.send(
                            json.dumps(
                                {
                                    "type": "status",
                                    "message": "PyAutoGUI fail-safe triggered; input ignored.",
                                }
                            )
                        )
        finally:
            state["running"] = False
            await task


def main() -> None:
    parser = argparse.ArgumentParser(description="Remote desktop controlled-side agent")
    parser.add_argument("--server", default="ws://127.0.0.1:10000", help="服务地址，例如 ws://公网IP:10000")
    parser.add_argument(
        "--disable-failsafe",
        action="store_true",
        help="关闭 PyAutoGUI 鼠标角落安全保护，仅在受信任环境使用",
    )
    args = parser.parse_args()
    if args.disable_failsafe:
        pyautogui.FAILSAFE = False
    asyncio.run(run_agent(args.server))


if __name__ == "__main__":
    main()
