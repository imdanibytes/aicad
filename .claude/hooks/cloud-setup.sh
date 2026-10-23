#!/bin/bash
# Cloud sessions only: install uv (pinned, from PyPI) and the project's locked dependencies (build123d, OCP) on a fresh
# Linux machine. --frozen installs exactly uv.lock, never re-resolving; no curl-into-shell installer.
[ "$CLAUDE_CODE_REMOTE" = "true" ] || exit 0
command -v uv >/dev/null 2>&1 || pip install -q "uv==0.11.26" || exit 1
export PATH="$HOME/.local/bin:$PATH"
cd "$CLAUDE_PROJECT_DIR" && uv sync -q --frozen
