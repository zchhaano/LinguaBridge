"""Local translator entry points for the two native plugins."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core

FAIL = "LinguaBridge 无法取得完整英文译文。已拦截本次输入，请检查 Ollama 或拆分文本。"


def english(text):
    if not isinstance(text, str):
        raise core.Blocked("输入格式不支持。")
    if not core.HAN.search(text):
        return text
    if text.lstrip().startswith("/"):
        raise core.Blocked("请用英文输入斜杠命令及参数。")
    core.check_model()
    return core.outbound(text)


def chinese(text):
    if not text or not core.LATIN.search(text):
        return text
    core.check_model()
    return core.process(text, False)


def blocked(reason):
    return {"decision": "block", "reason": reason}


def plugin(event, guard=False):
    if not isinstance(event, dict):
        return blocked(FAIL)
    name = event.get("hook_event_name")
    if name == "UserPromptSubmit":
        prompt = event.get("prompt")
        if not isinstance(prompt, str):
            return blocked(FAIL)
        if not core.HAN.search(prompt):
            return {}
        if guard:
            return blocked("LinguaBridge 拦截到未替换的汉字。请检查 Mod 是否已启用，或改用英文。")
        try:
            preview = english(prompt)
        except Exception:
            return blocked(FAIL)
        return blocked("已拦截中文原文。启动 linguabridge-codex 可自动发送译文，或手动提交以下英文。\n\n" + preview)
    if name == "Stop" and not guard:
        raw = event.get("last_assistant_message")
        if not isinstance(raw, str) or not raw.strip() or event.get("stop_hook_active"):
            return {}
        try:
            zh = chinese(raw)
            if raw != zh:
                return {"systemMessage": "LinguaBridge · 中文\n" + zh}
        except Exception:
            return {"systemMessage": "LinguaBridge 回复翻译失败。请查看英文原文，任务不会重发。"}
        return {}
    return blocked(FAIL)


def main():
    mode = sys.argv[1]
    if mode in ("codex", "guard"):
        try:
            event = json.load(sys.stdin)
        except Exception:
            event = None
        print(json.dumps(plugin(event, mode == "guard"), ensure_ascii=False))
        return
    if mode == "doctor":
        core.check_model()
        print("Ollama", core.MODEL, flush=True)
        print(english("检查 #42 的 Rechnungsnummer。不要修改文件。"), flush=True)
        print(chinese("I reviewed #42 without changing any files."), flush=True)
        print("双向翻译完成。没有调用 Codex 或 Claude。")
        return
    if mode not in ("en", "zh"):
        raise SystemExit(2)
    raw = sys.stdin.read()
    sys.stdout.write(english(raw) if mode == "en" else chinese(raw))


if __name__ == "__main__":
    try:
        main()
    except core.Blocked as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
    except Exception:
        print("LinguaBridge 运行失败。", file=sys.stderr)
        sys.exit(2)
