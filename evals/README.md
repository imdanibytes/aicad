# Evals

Test tooling for aicad's own development. Nothing here is part of the product or the installed package, and none of it is for users.

## The trace

For developers and the eval harness only. Users and agents designing parts never need it: it is not in the user `README.md` or in any skill.

Set `AICAD_TRACE=<path>` in the environment of an `aicad` command or an `aicad mcp serve` process, and each traced call appends one line of JSON to that file as it completes. The file is created if it does not exist and is never truncated: it is append-only JSON Lines. Unset or empty, nothing is read, computed or written, and no output, exit code or reply changes.

```
AICAD_TRACE=/path/to/trace.jsonl uv run aicad build parts/plate.py
```

One record is one line, compact JSON, with exactly these keys in this order, and `"trace": 1`:

```json
{"trace": 1, "time": "2026-10-03T14:02:11.482Z", "surface": "cli", "command": "build",
 "target": "parts/plate.py", "root": "/abs/plate", "overrides": {"width": "35mm"},
 "ok": true, "exit": 0, "error": null,
 "diagnostics": [{"code": "thin-wall", "level": "warning", "path": "plate", "allowed": false}],
 "checks": {"passed": ["plate: width at least 30mm"], "failed": []},
 "skills": ["designing-an-object", "designing-for-fdm"],
 "source_hash": "sha256:9f2c...", "duration_ms": 812}
```

| Key | Meaning |
|---|---|
| `trace` | The format number, `1`. |
| `time` | When the call started, UTC, to the millisecond. |
| `surface` | `cli` or `mcp`. |
| `command` | The CLI command or MCP tool: `build`, `inspect`, `measure`, `query`, `render`, `export`, `compare`, `catalog` or `test`; `skill` for a skill read on either surface. |
| `target` | What the caller named: the part file as given; for `test` the resolved directory; for `catalog` the query; for `compare` the first option's file; for `skill` `""` (the index), `NAME`, `NAME/FILE` or `NAME/example`. |
| `root` | The absolute project root, or null when there is none (a skill read, a catalog lookup). |
| `overrides` | The `-o` overrides, every value as the string given. |
| `ok` | For a command that builds (`build`, `inspect`, `measure`, `query`, `render`, `export`): whether the build was ok. For the others: whether `exit` is 0. |
| `exit` | The CLI's exit code. An MCP record carries the code the CLI gives for that reply, so one call reads the same on both surfaces; a crash is 1 on MCP and the crash's status on the CLI. |
| `error` | The action's error code, or null. |
| `diagnostics` | Every diagnostic of the reply (for `test`, of every part file, plus the determinism findings): `code`, `level`, `path`, and `allowed` (an `allow()` covered it). |
| `checks` | `passed` and `failed`, each check named `"<part path>: <check name>"`. |
| `skills` | The skills the build listed, in order, once each. |
| `source_hash` | `sha256:` over `project.toml` and `parts/*.py` under the project root (each file's root-relative path and bytes, in name order), so an edit between two calls shows. Null without a root. |
| `duration_ms` | How long the call took, in milliseconds. |

Not traced: a usage error (exit 2: a request refused before it runs, on either surface), `help`, `guide`, and `mcp serve` itself (the server traces its own calls).

A record that cannot be made or written (the path is a directory, its folder is missing, the disk is full) is dropped silently: the trace is never an error of the command and never a line on stderr.

The worker never writes the trace. The front ends do: the CLI around each command (the supervising parent for a build it stopped or saw crash, so a call always has exactly one record) and the MCP server around each worker call and skill read.

The format changes only with a new `"trace"` number; a reader should refuse a number it does not know.
