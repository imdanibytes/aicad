#!/bin/zsh
# usage: scratch/b.sh FILE [args]   build with the tree and info noise filtered
cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-after/docs/superpowers/practice/router-stiffness-probe-after/project
uv run aicad build "$@" --no-skills 2>&1 | grep -v -E "^ +router|^router|cnc-tap-depth|cnc-thread|cnc-stock|cnc-setups| info |short-engagement" | cut -c1-${W:-1500}
