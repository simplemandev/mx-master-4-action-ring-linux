#!/bin/sh
# Launcher used by autostart. Logs go to ~/.cache/mxring.log
cd "$(dirname "$0")" || exit 1
mkdir -p "$HOME/.cache"
exec python3 -u -m mxring >>"$HOME/.cache/mxring.log" 2>&1
