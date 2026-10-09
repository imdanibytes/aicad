#!/bin/zsh
# build helper: the build text without the skills' checklists
cd /Users/danibytes/workspace/aicad
uv run aicad build parts/gadget.py --root docs/superpowers/practice/l1-probe-after/project "$@" 2>&1 | grep -v '^  \[ \]\|^check '
