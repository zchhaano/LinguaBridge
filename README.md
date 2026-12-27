# LinguaBridge

[中文说明](README.zh.md) · [MIT](LICENSE) · [Test runs](https://github.com/zchhaano/LinguaBridge/actions)

Write a request in Chinese, let a coding assistant see its English translation, and read a Chinese translation beneath the final answer. LinguaBridge uses a local Ollama model for translation. Your existing Claude Code or Codex account still handles the coding task.

**Preview for macOS.** The GitHub repository hosts a community plugin marketplace for each CLI. This project is independent of Anthropic, OpenAI and the Qwen team.

| Client | How to start | What happens when you press Enter |
| --- | --- | --- |
| Claude Code | `claude` | A Mod rewrites ordinary prompts before submission. A guard checks for remaining Chinese text. |
| Codex with the companion launcher | `~/.local/bin/linguabridge-codex` | The terminal connects through a private Unix socket. The launcher translates text before the local App Server receives the turn. |
| Plain Codex | `codex` | The trusted input hook blocks Chinese text and offers a draft for manual submission. It cannot replace the original prompt automatically. |

## Before installing

Use Python 3.10 or later, recent versions of the CLIs you use, and [Ollama](https://ollama.com/download/mac). Open Ollama and pull the [local Qwen4 model](https://ollama.com/library/qwen4:35b-a3b). Allow about 37 GB for the download. The first translation may need extra time to load the model.

```bash
python3 --version
ollama pull qwen4:35b-a3b
```

Install one or both plugins below. Disable other prompt translators first to avoid translating a request twice.

### Claude Code marketplace

In a recent Claude Code session, run this single command.

```text
/plugin install linguabridge --marketplace zchhaano/LinguaBridge
```

Alternatively, run these commands from a terminal.

```bash
claude plugin marketplace add zchhaano/LinguaBridge
claude plugin install linguabridge@linguabridge-plugins
claude plugin list
```

Open a **new** Claude Code session. Check `/plugin` and confirm mods are enabled. If your organization disables local mods, ask your administrator about supported installation options.

### Codex marketplace

```bash
codex plugin marketplace add zchhaano/LinguaBridge
plugin_dir="$(codex plugin add linguabridge@linguabridge-plugins --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["installedPath"])')"
```

For automatic submission, inspect and run the launcher installer from that same terminal. It creates a private virtual environment and installs `websockets==16.0`. Neither the launcher nor the installer changes your shell profile.

```bash
test -n "$plugin_dir" && bash "$plugin_dir/install-launcher.sh"
```

Start `codex`, open `/hooks`, and review the LinguaBridge **UserPromptSubmit** and **Stop** commands before trusting them. Exit Codex and run the connection check from your project. Exit code 3 means the hooks still need review.

```bash
~/.local/bin/linguabridge-codex --check
~/.local/bin/linguabridge-codex
```

Use `~/.local/bin/linguabridge-codex resume` to open the session picker. The Stop hook adds a translation as a system notice. Notice visibility varies by client. Native approvals, tools and file edits remain under Codex control.

### Alternative for a local checkout

Choose this route instead of adding the GitHub marketplace above. Keep the checkout in place so the CLI can find the local catalog.

```bash
git clone https://github.com/zchhaano/LinguaBridge.git
cd LinguaBridge
python3 -IB plugins/linguabridge/translate.py doctor
bash install.sh
```

To install just one client, use `bash install.sh claude` or `bash install.sh codex`. The Codex review step still applies. The doctor command only contacts local Ollama.

## Check the behavior

1. Try “解释 Git 暂存区，不要调用工具。” in a fresh session. Look for an English task and a Chinese translation under the final answer. The composer may locally echo what you typed.
2. Try “只检查 #42，不要修改文件。” Check the number and negative instruction. Use backticks for literal identifiers, file paths and commands.
3. Enter “请检查 `中文示例`”. A protected literal containing Chinese must be blocked. If the task runs, stop and check plugin activation, hook trust and the launch command.
4. To preview a request without contacting a coding model, run this from the checkout.

```bash
printf '%s' '只检查 #42，不要修改文件。' | python3 -IB plugins/linguabridge/translate.py en
```

## Privacy and limits

- The translator sends text to `127.0.0.1:11434` via Ollama's `/api/show` and `/api/chat`. It checks model metadata and has no remote translation fallback. No conversation log is added by LinguaBridge. The host applications and the operating system may retain input or transcripts.
- Only typed prose containing Han characters triggers automatic input translation. Other languages pass through. The filter rejects leftover Han text, altered numbers, missing placeholders and incomplete responses. It cannot prove semantic equivalence or identify every language. Review high-impact requests before submitting.
- Code fences, inline code, common paths, URLs and issue references get placeholders. A request can contain up to 4,100 characters after masking. Long answers are translated in chunks. A failed answer translation leaves the original intact and never repeats the task.
- This is not a data-loss prevention boundary. History, system instructions, slash commands, file contents, audio, images, tool responses, permission dialogs and other plugins can follow other paths. User input reaches the local client before translation. If hooks are skipped, disabled or untrusted, their protections are unavailable.
- The model runs locally **for translation only**. Translated prompts, restored literals and requested files can be processed by the coding provider. Use the launcher only with a trusted local machine and project.

## Updates and removal

Install updates from the same marketplace you added. For Codex, refresh the marketplace with `codex plugin marketplace upgrade linguabridge-plugins`, repeat the plugin and launcher installation steps to point at the new cache directory, and review changed hooks again. Check `/plugin` in Claude Code for available updates.

Run the commands for the clients you installed.

```bash
codex plugin remove linguabridge@linguabridge-plugins
codex plugin marketplace remove linguabridge-plugins
claude plugin uninstall linguabridge@linguabridge-plugins
claude plugin marketplace remove linguabridge-plugins
```

After closing the companion launcher you can remove its two local paths, `~/.local/bin/linguabridge-codex` and `~/.local/share/linguabridge`. The installer leaves your Ollama weights and provider credentials alone.

## Development

From a disposable Python environment with websockets 16.0 and Node.js 20+ installed, run the tests below.

```bash
python3 -IB -m unittest discover -s tests -v
node --test tests/test_mod.mjs
claude plugin test ./plugins/linguabridge
```

GitHub Actions runs on Linux and macOS. The tests use a deterministic local HTTP fixture and a stand-in App Server for the translation round trip. The macOS job also installs both native CLIs, validates the marketplace and checks Codex hook discovery through the launcher. On pushes to this repository's main branch, Linux checks the public GitHub installation commands in a clean home directory. Neither job signs in, approves hooks, downloads the 37 GB model or spends model credits. For a live check, run the doctor command and the three examples above with each client.

Report issues with your CLI and Python versions and a minimal redacted example at [GitHub Issues](https://github.com/zchhaano/LinguaBridge/issues). Never include private prompts or access keys.
