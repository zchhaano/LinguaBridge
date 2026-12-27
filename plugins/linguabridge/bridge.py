#!/usr/bin/env python3
"""A local Codex TUI transport using the public app-server API.

UI (WebSocket, one private Unix socket) -> translated RPC -> local app-server
(stdio). Server responses and permissions are forwarded without modification.
Nothing is written to a log by this component.
"""
import asyncio
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import tempfile

from websockets.asyncio.server import unix_serve
from websockets.asyncio.client import unix_connect
from websockets.exceptions import ConnectionClosed

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import core
from translate import english
LIMIT = 128 * 1024 * 1024
ACTIONS = {"turn/start", "turn/steer", "review/start", "thread/goal/set", "thread/inject_items"}


def rewrite(message):
    """Only edit known user prose fields. Pass no side copy of the source to the server."""
    method = message.get("method")
    if method not in ACTIONS:
        return
    params = message["params"]
    if method in {"turn/start", "turn/steer"}:
        items = params["input"]
        if not isinstance(items, list):
            raise ValueError("unsupported input")
        for item in items:
            kind = item["type"]
            if kind == "text":
                old = item["text"]
                if core.HAN.search(old):
                    item["text"] = english(old)
                    # Prompt bytes changed. Never reuse old inline UI offsets.
                    for field in ("text_elements", "textElements"):
                        if field in item:
                            item[field] = []
            elif kind not in {"image", "localImage", "audio", "localAudio", "skill", "mention"}:
                raise ValueError("unsupported input type")
    elif method == "review/start" and params["target"]["type"] == "custom":
        params["target"]["instructions"] = english(params["target"]["instructions"])
    elif method == "thread/goal/set" and params.get("objective"):
        params["objective"] = english(params["objective"])
    elif method == "thread/inject_items":
        if core.HAN.search(json.dumps(params, ensure_ascii=False)):
            raise ValueError("unsupported non-English history injection")


async def up(ws, child):
    async for frame in ws:
        if not isinstance(frame, str):
            raise ValueError("expected a text frame")
        obj = json.loads(frame)
        if not isinstance(obj, dict):
            raise ValueError("expected a JSON-RPC object")
        if obj.get("method") in ACTIONS:
            try:
                await asyncio.to_thread(rewrite, obj)
            except Exception:
                # Reject only the failed request. Do not retry the turn or send
                # any part of the unmodified request to Codex.
                if "id" in obj:
                    await ws.send(json.dumps({"id": obj["id"], "error": {
                        "code": -32602,
                        "message": "LinguaBridge: request not sent. Check Ollama, text length and protected literals."
                    }}))
                continue
        wire = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        child.stdin.write((wire + "\n").encode())
        await child.stdin.drain()


async def down(ws, child):
    while True:
        line = await child.stdout.readline()
        if not line:
            return
        await ws.send(line.decode().rstrip("\r\n"))


async def stop_process(p):
    if p.returncode is not None:
        return
    try:
        p.terminate()
        await asyncio.wait_for(p.wait(), 4)
    except asyncio.TimeoutError:
        p.kill()
        await p.wait()
    except ProcessLookupError:
        pass


async def relay(ws):
    child = await asyncio.create_subprocess_exec(
        "codex", "app-server", "--listen", "stdio://",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL, limit=LIMIT, start_new_session=True)
    tasks = {asyncio.create_task(up(ws, child)), asyncio.create_task(down(ws, child))}
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for t in tasks:
            t.cancel()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for err in results:
            if isinstance(err, Exception) and not isinstance(err, ConnectionClosed):
                print("LinguaBridge transport stopped:", type(err).__name__, file=sys.stderr)
        child.stdin.close()
        try:
            await asyncio.wait_for(child.wait(), 2)
        except asyncio.TimeoutError:
            await stop_process(child)


async def probe(path):
    async with unix_connect(path=path, proxy=None, max_size=LIMIT) as ws:
        async def rpc(method, args, index):
            await ws.send(json.dumps({"method": method, "id": index, "params": args}))
            while True:
                result = json.loads(await asyncio.wait_for(ws.recv(), 20))
                if result.get("id") == index and not result.get("method"):
                    if "error" in result:
                        raise RuntimeError("API 未提供 " + method)
                    return result["result"]
        await rpc("initialize", {"clientInfo": {"name": "linguabridge-check", "version": "0.1.0"},
                                 "capabilities": {"experimentalApi": True}}, 1)
        await ws.send(json.dumps({"method": "initialized", "params": {}}))
        result = await rpc("hooks/list", {"cwds": [os.getcwd()]}, 2)
        hooks = [h for row in result["data"] for h in row.get("hooks", [])
                 if h.get("pluginId") == "linguabridge@linguabridge-plugins"]
        print("Local Codex App Server connected. No model request was made.")
        for name in ("userPromptSubmit", "stop"):
            h = next((h for h in hooks if h.get("eventName") == name), {})
            print(name, h.get("trustStatus", "missing"), "enabled" if h.get("enabled") else "disabled")
        if not {"userPromptSubmit", "stop"}.issubset({h.get("eventName") for h in hooks if h.get("enabled")}):
            raise RuntimeError("Both LinguaBridge hooks must be installed and enabled.")
        if any(h.get("trustStatus") not in {"trusted", "managed"} for h in hooks):
            print("ACTION REQUIRED: Review the LinguaBridge hooks in codex with /hooks before use.")
            return False
        return True


async def main():
    args = sys.argv[1:]
    if args not in ([], ["--check"], ["resume"]):
        print("Usage: linguabridge-codex [resume|--check]")
        return 0 if args == ["--help"] else 2
    if not shutil.which("codex"):
        raise RuntimeError("请先安装 Codex CLI。")
    # Keep macOS sockaddr_un paths short. TemporaryDirectory is user-only.
    with tempfile.TemporaryDirectory(prefix="lingua-", dir="/tmp") as work:
        path = work + "/cli.sock"
        async with unix_serve(relay, path=path, origins=[None], compression=None,
                              max_size=LIMIT, ping_interval=None, close_timeout=2):
            os.chmod(path, 0o600)
            if args == ["--check"]:
                return 0 if await probe(path) else 3
            tui = await asyncio.create_subprocess_exec("codex", "--remote", "unix://" + path, *args)
            try:
                return await tui.wait()
            finally:
                await stop_process(tui)


if __name__ == "__main__":
    try:
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError, ConnectionClosed, asyncio.TimeoutError) as exc:
        print("LinguaBridge 启动失败。", type(exc).__name__, str(exc)[:240], file=sys.stderr)
        sys.exit(1)
