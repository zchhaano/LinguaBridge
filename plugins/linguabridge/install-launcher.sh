#!/bin/bash
# Run explicitly after installing the Codex plugin. Installs only in the user's home.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
python3 -I -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else "Python 3.10+ required")'
base="$HOME/.local/share/linguabridge"
launch="$HOME/.local/bin/linguabridge-codex"
mkdir -p "$base" "$HOME/.local/bin"
if [ -L "$launch" ] || { [ -e "$launch" ] && ! cmp -s linguabridge-codex "$launch"; }; then
  echo "Existing launcher differs. Inspect $launch before moving it." >&2
  exit 1
fi
if [ ! -x "$base/venv/bin/python" ]; then
  python3 -I -m venv "$base/venv"
fi
"$base/venv/bin/python" -I -m pip install --disable-pip-version-check 'websockets==16.0'
if [ ! -e "$launch" ]; then cp -n linguabridge-codex "$launch"; fi
chmod 700 "$launch"
test -f bridge.py
pointer=$(mktemp "$base/path.XXXXXX")
pwd -P > "$pointer"
mv "$pointer" "$base/plugin-path"
echo "Launcher installed at $launch. Use $launch --check to verify Codex."
