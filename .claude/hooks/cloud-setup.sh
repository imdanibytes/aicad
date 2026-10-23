#!/bin/bash
# Cloud sessions only: install uv and the project's dependencies (build123d, OCP) on a fresh Linux machine.
[ "$CLAUDE_CODE_REMOTE" = "true" ] || exit 0
command -v uv >/dev/null 2>&1 || pip install -q uv || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
cd "$CLAUDE_PROJECT_DIR" && uv sync -q
