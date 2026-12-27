#!/bin/bash
# Install from a local checkout. Keep this checkout while using the marketplace.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
root="$(pwd -P)"
plugin='linguabridge@linguabridge-plugins'
part=${1:-both}
case "$part" in
  both|codex|claude) ;;
  *) echo 'Usage: bash install.sh [both|codex|claude]' >&2; exit 2 ;;
esac
python3 -I -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else "Python 3.10+ required")'
if [ "$part" != claude ]; then
  codex plugin marketplace add "$root"
  record="$(codex plugin add "$plugin" --json)"
  installed="$(printf '%s' "$record" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["installedPath"])')"
  bash "$installed/install-launcher.sh"
  echo 'Open codex and inspect both LinguaBridge hooks under /hooks before trusting them.'
fi
if [ "$part" != codex ]; then
  claude plugin validate "$root/plugins/linguabridge"
  claude plugin validate "$root"
  claude plugin marketplace add "$root"
  claude plugin install "$plugin"
  echo 'Start a new Claude Code session. Check /plugin for LinguaBridge.'
fi
