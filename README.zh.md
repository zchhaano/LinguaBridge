# LinguaBridge

[English](README.md) · [MIT](LICENSE)

这个社区插件面向 macOS 上的 Claude Code 和 Codex CLI。你输入中文，本机 Ollama 将普通文字请求译成英文。任务结束后，插件在英文原文下方或系统通知中显示中文译文。编程任务仍使用原来的服务和账号。

## 安装前

需要 Python 3.10 以上、最新的编程客户端和 [Ollama](https://ollama.com/download/mac)。打开 Ollama，下载约 37 GB 的本地模型。建议先停用其他翻译插件，避免重复翻译。

```bash
ollama pull qwen4:35b-a3b
```

## Claude Code

在新版 Claude Code 会话内运行下面一条命令即可安装。

```text
/plugin install linguabridge --marketplace zchhaano/LinguaBridge
```

也可以在终端运行以下命令安装。

```bash
claude plugin marketplace add zchhaano/LinguaBridge
claude plugin install linguabridge@linguabridge-plugins
claude plugin list
```

新开一个 claude 会话，在 /plugin 检查插件及 Mod 状态。普通中文消息会在提交前被英文译文替换。

## Codex

```bash
codex plugin marketplace add zchhaano/LinguaBridge
plugin_dir="$(codex plugin add linguabridge@linguabridge-plugins --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["installedPath"])')"
test -n "$plugin_dir" && bash "$plugin_dir/install-launcher.sh"
```

打开 codex，在 /hooks 查看并审核 LinguaBridge 的 UserPromptSubmit 和 Stop 两项。退出后运行下面的命令。自检返回 3 表示仍需审核。

```bash
~/.local/bin/linguabridge-codex --check
~/.local/bin/linguabridge-codex
```

启动器在用户目录建立独立的 Python 环境并安装 websockets 16.0。它通过临时 Unix 套接字连接本机 Codex App Server。直接打开 codex 时，已启用的原生 Hook 只能拦截中文并显示英文草稿。自动发送译文要用上面的启动器。用 linguabridge-codex resume 可选取历史会话。

## 本地源码安装与测试

如果使用源码安装，跳过上面的市场安装步骤，保留解压目录或 Git 仓库。先在仓库根目录自检，再安装。可用 bash install.sh claude 或 bash install.sh codex 单独安装。Codex 仍需要审核 Hook。

```bash
python3 -IB plugins/linguabridge/translate.py doctor
bash install.sh
```

试用“解释 Git 暂存区，不要调用工具。”和“只检查 #42，不要修改文件。”。确认译文保留编号和限制。输入“请检查 `中文示例`”时，插件应当拦截包含汉字的受保护字面量。

## 使用边界

- 翻译层只连接 127.0.0.1:11434，不会调用外部翻译服务。编程模型可能接收英文请求、代码和项目上下文。客户端和操作系统可能保留历史。
- 仅在普通文字中检测到汉字时翻译。用反引号保护关键标识符。去掉受保护内容后每轮上限 4,100 字符。翻译时校验数字、占位符和残留汉字，无法验证语义完全等价。
- 附件、工具结果、项目文件、历史消息、命令参数和其他扩展有各自的处理路径。插件未加载或 Hook 被跳过时，拦截可能无效。请先使用非敏感内容验证。
- GitHub Actions 中的自动测试用模拟本地模型。真实 Qwen4 翻译质量及客户端交互请按上面的步骤实测。更新、卸载与测试详情见 [英文说明](README.md)。
