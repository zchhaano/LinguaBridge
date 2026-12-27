"""Manifest consistency, loopback Ollama contract and native Codex transport."""
import asyncio
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "linguabridge"
sys.path.insert(0, str(PLUGIN))
import bridge
import core
from translate import english, plugin


class Package(unittest.TestCase):
    def test_both_marketplaces(self):
        versions = set()
        for client, folder in (("claude", ".claude-plugin"), ("codex", ".agents/plugins")):
            market = json.loads((ROOT / folder / "marketplace.json").read_text())
            self.assertEqual(market["name"], "linguabridge-plugins")
            item, = market["plugins"]
            source = item["source"] if client == "claude" else item["source"]["path"]
            self.assertEqual((ROOT / source).resolve(), PLUGIN)
            manifest = json.loads((PLUGIN / f".{client}-plugin/plugin.json").read_text())
            self.assertEqual(item["name"], manifest["name"])
            self.assertEqual(manifest["name"], "linguabridge")
            self.assertEqual(manifest["license"], "MIT")
            versions.update([manifest["version"], item.get("version", manifest["version"])])
            config = PLUGIN / manifest.get("hooks", "./hooks/hooks.json")
            cfg = json.loads(config.read_text())
            self.assertIn("UserPromptSubmit", cfg["hooks"])
            if client == "codex":
                self.assertIn("Stop", cfg["hooks"])
                self.assertNotIn("modules", cfg)
            else:
                self.assertTrue((config.parent / cfg["modules"][0]).is_file())
        self.assertEqual(len(versions), 1)
        self.assertEqual((ROOT / "LICENSE").read_bytes(), (PLUGIN / "LICENSE").read_bytes())
        self.assertGreater(len((PLUGIN / "README.md").read_text().split()), 40)

    def test_cli_guards(self):
        import subprocess
        for role in ["guard", "codex"]:
            r = subprocess.run([sys.executable, "-IB", str(PLUGIN / "translate.py"), role],
                               input="{", text=True, capture_output=True, check=True)
            self.assertEqual(json.loads(r.stdout)["decision"], "block")


class OllamaFixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        content = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert content["model"] == core.MODEL
        if self.path == "/api/show":
            result = {"details": {"format": "gguf"}}
        elif self.path == "/api/chat":
            assert content["think"] is False and content["stream"] is False
            prompt = content["messages"][-1]["content"]
            assert "QZ0000ZQ" in prompt
            translation = "Check QZ0000ZQ." if core.HAN.search(prompt) else "检查完成 QZ0000ZQ。"
            result = {"done": True, "done_reason": "stop", "message": {"content": translation}}
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())


class Roundtrip(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), OllamaFixture)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        change = patch.object(core, "PORT", self.server.server_port)
        change.start()
        self.addCleanup(change.stop)

    def test_translation_roundtrip(self):
        self.assertEqual(english("检查 #42"), core.PREFIX + "Check #42.")
        result = plugin({"hook_event_name": "Stop", "last_assistant_message": "I checked #42."})
        self.assertEqual(set(result), {"systemMessage"})
        self.assertIn("检查完成 #42", result["systemMessage"])

    def test_unix_socket_to_stdio(self):
        async def run(d):
            server = Path(d) / "codex"
            server.write_text(
                "#!/usr/bin/env python3\nimport json,sys\n"
                "assert sys.argv[1:] == ['app-server','--listen','stdio://']\n"
                "for line in sys.stdin:\n"
                "    obj = json.loads(line)\n"
                "    print(json.dumps({'id':obj['id'],'result':obj}), flush=True)\n"
            )
            server.chmod(stat.S_IRWXU)
            path = d + "/t.sock"
            async with bridge.unix_serve(bridge.relay, path=path, origins=[None], compression=None):
                async with bridge.unix_connect(path=path, proxy=None) as client:
                    async def call(index, msg):
                        request = {"method": "turn/start", "id": index, "params": {
                            "threadId": "unit", "input": [{"type": "text", "text": msg}]}}
                        await client.send(json.dumps(request))
                        return json.loads(await asyncio.wait_for(client.recv(), 10))
                    first = await call(1, "检查 #42")
                    self.assertNotIn("检查", str(first))
                    self.assertEqual(first["result"]["params"]["input"][0]["text"],
                                     core.PREFIX + "Check #42.")
                    fail = await call(2, "检查 " + chr(96) + "中文" + chr(96))
                    self.assertIn("error", fail)
                    self.assertEqual((await call(3, "English only"))["id"], 3)
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            with patch.dict(os.environ, {"PATH": tmp + os.pathsep + os.environ["PATH"]}):
                try:
                    asyncio.run(run(tmp))
                except PermissionError as exc:
                    if os.environ.get("CI") or sys.platform == "darwin":
                        raise
                    self.skipTest("Unix sockets unavailable on this Linux host: " + str(exc))


if __name__ == "__main__":
    unittest.main()
