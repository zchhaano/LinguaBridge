# LinguaBridge

Write a coding task in Chinese and read the answer in Chinese while the coding model works with an English user message. This community plugin targets the local Claude Code and Codex terminals. It requires Python 3.10+ and Ollama with the local `qwen4:35b-a3b` model.

Claude Code runs the Mod on ordinary prompt submission and adds a translation below the final answer. In Codex, review the two hooks under `/hooks` and install the companion launcher with `bash install-launcher.sh` from the installed plugin folder. Start `~/.local/bin/linguabridge-codex` to submit translations automatically. The regular Codex launcher only blocks Chinese prompts and offers an English draft when the guard is active.

## Install in Claude Code

Run this in a Claude Code session, then open a fresh session to load the Mod.

```text
/plugin install linguabridge --marketplace zchhaano/LinguaBridge
```

For Codex, follow the [marketplace and launcher instructions](https://github.com/zchhaano/LinguaBridge#codex-marketplace).

## What runs locally

The hooks invoke Python. The Mod passes text on stdin. The translator calls only the local Ollama service on 127.0.0.1 port 11434. It sends translatable prompt and answer text to that service. It does not write conversation logs or use a remote fallback. Your coding client can still send translated text, project files and other context to its configured provider. Requests containing protected Chinese code are rejected instead of silently changing the code.

The optional Codex launcher reads its installation location from your home directory and uses a private Unix socket to talk to a local Codex App Server over standard input and output. Its setup script creates a Python virtual environment and installs websockets 16.0 from your configured package index. It does not approve any hooks or tool requests.

## Try it

- Enter “请解释 Git 的暂存区。” and check the English request.
- Enter “只检查 #42，不要修改任何文件。” and verify that the reference and the negative instruction survive.
- Enter “请检查 `中文示例`” and confirm that the protected literal blocks submission.

Use only non-sensitive examples until you have verified the behavior of your client. For installation, limitations and support see the [project](https://github.com/zchhaano/LinguaBridge) and [issues](https://github.com/zchhaano/LinguaBridge/issues).
