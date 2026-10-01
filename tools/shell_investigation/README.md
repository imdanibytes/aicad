# Shell investigation scripts

The capture, hunt, variance and classification scripts behind
`docs/superpowers/research/2026-10-01-shell-investigation.md`, kept so the
numbers there can be re-measured. They were written as one-off probes: run each
through `uv run python tools/quiet.py tools/shell_investigation/<script>.py`
(Shell is a native-crash class), from a scratch directory, since they write
their captured inputs (`cap*/`, `*.json`, about 14MB) next to the working
directory. Not part of the test suite and not maintained as an API.
