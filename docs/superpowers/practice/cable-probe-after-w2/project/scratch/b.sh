#!/bin/zsh
cd /Users/danibytes/workspace/aicad/.claude/worktrees/w2-after/docs/superpowers/practice/cable-probe-after-w2/project
uv run aicad build "$@" --no-skills > scratch/last.txt 2>&1
grep -v -E "^ *router[^ ]* .*[0-9]+ ports?( *\[incomplete\])?$|^router " scratch/last.txt | cut -c1-900
