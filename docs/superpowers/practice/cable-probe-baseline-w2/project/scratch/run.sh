#!/bin/zsh
# helper: build with --only and show only findings
cd /Users/danibytes/workspace/aicad/.claude/worktrees/w2-baseline/docs/superpowers/practice/cable-probe-baseline-w2/project
uv run aicad build parts/router.py --only "$1" --no-skills --timeout 900 2>&1 | grep -v "^ *router\.\|^router  " | cut -c1-1200
