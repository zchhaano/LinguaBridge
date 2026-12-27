"""Offline tests. No Ollama, model credentials, or running agents needed."""
import asyncio
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "plugins" / "linguabridge"))
import bridge as q
import core
import translate as t


class MockSocket:
    def __init__(self, packets):
        self.packets = packets
        self.out = []

    async def __aiter__(self):
        for packet in self.packets:
            yield json.dumps(packet)

    async def send(self, wire):
        self.out.append(json.loads(wire))


class FakeInput:
    def __init__(self):
        self.messages = []

    def write(self, data):
        self.messages.append(json.loads(data))

    async def drain(self):
        pass


def turn(method="turn/start", text="检查 #42"):
    return {"id": 9, "method": method, "params": {"threadId": "thread",
            "input": [{"type":"text", "text":text, "text_elements":[{"placeholder":"old"}]},
                      {"type":"mention","name":"API","path":"api.md"}]}}


class Bridge(unittest.TestCase):
    def setUp(self):
        def fake(path, body):
            self.assertEqual(body["model"],"qwen4:35b-a3b")
            if path=="/api/show":
                return {"details":{"format":"gguf"}}
            self.assertEqual(path,"/api/chat")
            self.assertFalse(body["think"])
            s = body["messages"][-1]["content"]
            if "超时" in s:
                raise TimeoutError()
            if "丢失" in s:
                text = "Missing marker."
            elif "截断" in s:
                return {"message":{"content":"No"},"done":True,"done_reason":"length"}
            elif "危险" in s:
                text = "Still 中文"
            elif "编号" in s:
                text = "Wrong 2345"
            else:
                text = ("Check" if core.HAN.search(s) else "检查完成") + " " + " ".join(core.TAG.findall(s))
            return {"done":True,"done_reason":"stop","message":{"content":text.strip()}}
        mocked = patch.object(core,"local",side_effect=fake)
        self.api = mocked.start()
        self.addCleanup(mocked.stop)

    def send(self,*packets):
        socket = MockSocket(packets)
        incoming = FakeInput()
        asyncio.run(q.up(socket,types.SimpleNamespace(stdin=incoming)))
        return incoming.messages,socket.out

    def test_start_and_steer(self):
        for method in ("turn/start","turn/steer"):
            sent,errors=self.send(turn(method))
            self.assertEqual(errors,[])
            self.assertFalse(core.HAN.search(json.dumps(sent,ensure_ascii=False)))
            block=sent[0]["params"]["input"][0]
            self.assertEqual(block["text"],core.PREFIX+"Check #42")
            self.assertEqual(block["text_elements"],[])
            self.assertEqual(sent[0]["params"]["input"][1]["name"],"API")

    def test_approval_and_plain_english_are_unchanged(self):
        original=[turn(text="Review #42"),{"id":91,"result":{"decision":"decline"}},
                  {"method":"turn/interrupt","params":{"threadId":"id"}}]
        self.assertEqual(self.send(*original),(original,[]))
        self.api.assert_not_called()

    def test_failures_block_entire_request(self):
        for bad in ["丢失 #42","危险","编号 3456","超时","截断","查看 "+chr(96)+"中文代码"+chr(96)]:
            obj=turn()
            obj["params"]["input"].append({"type":"text","text":bad})
            sent,errors=self.send(obj)
            self.assertEqual(sent,[])
            self.assertEqual(errors[0]["id"],9)
            self.assertIn("error",errors[0])

    def test_translation_recovery(self):
        sent,errors=self.send(turn(text="超时"),turn(text="Try again"))
        self.assertEqual(len(sent),1)
        self.assertEqual(len(errors),1)
        self.assertEqual(sent[0]["params"]["input"][0]["text"],"Try again")

    def test_commit_and_goal(self):
        custom={"method":"review/start","params":{"target":{"type":"custom","instructions":"检查 #42"}}}
        goal={"method":"thread/goal/set","params":{"objective":"检查 #42","origin":"user"}}
        sent,errors=self.send(custom,goal)
        self.assertFalse(errors)
        self.assertNotIn("检查",str(sent))
        self.assertEqual(sent[1]["params"]["origin"],"user")

    def test_unknown_content(self):
        packet=turn()
        packet["params"]["input"].append({"type":"other","value":"中文"})
        self.assertFalse(self.send(packet)[0])

    def test_codex_guard(self):
        event={"hook_event_name":"UserPromptSubmit","prompt":"检查 #42"}
        response=t.plugin(event)
        self.assertEqual(response["decision"],"block")
        self.assertIn("Check #42",response["reason"])
        self.assertNotIn("additionalContext",response)
        self.assertEqual(t.plugin(event,True)["decision"],"block")
        self.assertEqual(t.plugin({**event,"prompt":"Check it"}),{})

    def test_stop_never_continues(self):
        self.assertEqual(t.plugin({"hook_event_name":"Stop","last_assistant_message":"The check is complete."}),
                         {"systemMessage":"LinguaBridge · 中文\n检查完成"})
        self.assertEqual(t.plugin({"hook_event_name":"Stop","last_assistant_message":None}),{})

    def test_literals(self):
        for value in ["Rechnungsnummer","LinguaBridge","#23","https://example.org/a","./src/a.py",
                      chr(96)+"X_12()"+chr(96),"~~~js\nconst x = 2;\n~~~"]:
            self.assertTrue(t.english("查看\n"+value).endswith(value))

    def test_reject_remote_model(self):
        with patch.object(core,"local",return_value={"details":{"format":"gguf"},"remote_model":"cloud"}):
            self.assertRaises(core.Blocked,t.english,"检查 #42")

if __name__=="__main__":
    unittest.main()
