"""The developer trace (1e spec §2, `docs/superpowers/specs/2026-10-03-aicad-1e-evals-design.md`).

With `AICAD_TRACE=<path>` in the environment, each traced CLI command and
MCP call appends one JSON line to <path> as it completes (the format is in
`evals/README.md`, "The trace"). Without it nothing is read, computed or
written, and no output changes. A record that cannot be made or written is
dropped silently: the trace is never an error of the command. A usage
error (exit 2: a request refused before it runs) is not traced.

For developers (the eval harness under `evals/`) only: not in the user
README or the skills.

Pure Python: never imports OCP or the kernel."""
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

ENV = "AICAD_TRACE"
FORMAT = 1
RECORD_KEYS = ("trace", "time", "surface", "command", "target", "root", "overrides", "ok", "exit", "error",
               "partial", "diagnostics", "checks", "skills", "source_hash", "duration_ms")
PARTIAL_EXIT = 3  # `aicad.cli`'s: a partial build or test (--only, --skip) that passed what ran
# what is traced: the commands (and MCP tools) that build, catalog lookups, skill reads and card reads (M2e: the
# target is the card's name, `""` for the index)
TRACED = frozenset({"build", "inspect", "measure", "query", "render", "export", "drawing", "compare", "catalog",
                    "test", "skill", "card"})
BUILDING = frozenset({"build", "inspect", "measure", "query", "render", "export", "drawing"})


def enabled() -> bool:
    return bool(os.environ.get(ENV))


def skill_target(name: str | None, file: str | None = None, example: bool = False) -> str:
    """A skill read's target: `""` (the index), `NAME`, `NAME/FILE` (a resource, by its file name)
    or `NAME/example`."""
    if not name:
        return ""
    if example:
        return f"{name}/example"
    return f"{name}/{Path(file).name}" if file else name


def source_hash(root) -> str | None:
    """`sha256:<hex>` over `project.toml` and `parts/*.py` under `root`, each as its root-relative
    path and its bytes, in name order; None without a root, or with neither."""
    if root is None:
        return None
    root = Path(root)
    files = sorted(p for p in (root / "parts").glob("*.py") if p.is_file())
    if (root / "project.toml").is_file():
        files.insert(0, root / "project.toml")
    if not files:
        return None
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    return f"sha256:{digest.hexdigest()}"


def _results(command: str, result: dict | None, out: dict | None) -> list[dict]:
    """The build results a reply holds: the build's own, or each part file's for `test`."""
    if command == "test":
        return [e["result"] for e in (out or {}).get("parts", ()) if isinstance(e.get("result"), dict)]
    return [result] if isinstance(result, dict) else []


def _partial(command: str, result: dict | None, out: dict | None) -> dict | None:
    """A partial build's or test's `"partial"` (`--only`, `--skip`: `{"only", "skip", "run", "of", "passed"}`), else
    None."""
    reply = out if command == "test" else result
    partial = reply.get("partial") if isinstance(reply, dict) else None
    return partial if isinstance(partial, dict) else None


def facts(command: str, result: dict | None, out: dict | None) -> dict:
    """`{"diagnostics", "checks", "skills", "error"}` of a reply, as the record holds them. `checks` is
    `{"passed", "failed", "codes"}`: each check as `"<path>: <name>"`, and `codes` mapping each check that
    carries a code (a card rule's `follows-rule`, M2e; the error's code for a check that failed on one) to it."""
    diagnostics, passed, failed, skills, codes = [], [], [], [], {}
    for res in _results(command, result, out):
        for d in res.get("diagnostics", ()):
            diagnostics.append({"code": d["code"], "level": d["level"], "path": d["path"],
                                "allowed": d.get("suppressed_reason") is not None})
        for c in res.get("checks", ()):
            entry = f"{c['path']}: {c['name']}"
            (passed if c["status"] == "pass" else failed).append(entry)
            if c.get("code"):
                codes[entry] = c["code"]
        for s in res.get("skills", ()):
            if s["name"] not in skills:
                skills.append(s["name"])
    if command == "test":
        for entry in (out or {}).get("parts", ()):
            diagnostics += [{"code": d["code"], "level": d["level"], "path": d["path"], "allowed": False}
                            for d in entry.get("determinism") or ()]
    if command == "compare":
        for row in (out or {}).get("options", ()):
            diagnostics += [{"code": e["code"], "level": "error", "path": e["path"], "allowed": False}
                            for e in row.get("errors", ())]
    error = (out or {}).get("error")
    return {"diagnostics": diagnostics, "checks": {"passed": passed, "failed": failed, "codes": codes},
            "skills": skills, "error": error.get("code") if isinstance(error, dict) else None}


def exit_code(command: str, result: dict | None, out: dict | None) -> int:
    """The exit code `aicad <command>` gives for this reply (`aicad.cli`'s rules), so an MCP call's
    record reads as the same CLI call's. A reply the worker never answered (a crash: no output,
    a failed synthetic result) is 1."""
    if not out and command not in BUILDING and isinstance(result, dict) and not result.get("ok"):
        return 1
    out = out or {}
    error = out.get("error")
    if command == "test":
        return 0 if out.get("ok") else PARTIAL_EXIT if (out.get("partial") or {}).get("passed") else 1
    if command == "compare":
        return 0 if error is None else (2 if error.get("code") == "bad-request" else 1)
    if command == "card":  # a name no card has is bad usage, as `aicad card` exits
        return 0 if error is None else (2 if error.get("code") == "unknown-card" else 1)
    if command in ("catalog", "skill"):
        return 1 if error else 0
    built = bool(result and result.get("ok"))
    if command == "build":
        return 0 if built else PARTIAL_EXIT if ((result or {}).get("partial") or {}).get("passed") else 1
    failed = error is not None or any("error" in item for item in out.get("results", ()))
    return 1 if failed or not built else 0


class TracedCall:
    """One traced command or MCP call, from `start()` to `finish()`."""

    def __init__(self, path: str, surface: str, command: str, target: str, overrides: dict | None, root):
        self.path, self.surface, self.command, self.target = path, surface, command, target
        self.overrides = {str(k): str(v) for k, v in (overrides or {}).items()}
        self.root = root
        self.result: dict | None = None
        self.out: dict | None = None
        self._time = datetime.now(timezone.utc)
        self._started = time.monotonic()

    def attach(self, *, result: dict | None = None, out: dict | None = None, root=None) -> None:
        """Hand the call its reply: the build's `to_dict()`, the action's output, the project root."""
        if result is not None:
            self.result = result
        if out is not None:
            self.out = out
        if root is not None:
            self.root = root

    def record(self, exit_code: int) -> dict:
        found = facts(self.command, self.result, self.out)
        ok = bool(self.result and self.result.get("ok")) if self.command in BUILDING else exit_code == 0
        return {
            "trace": FORMAT,
            "time": self._time.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "surface": self.surface, "command": self.command, "target": self.target,
            "root": str(Path(self.root).resolve()) if self.root is not None else None,
            "overrides": self.overrides, "ok": ok, "exit": exit_code, "error": found["error"],
            "partial": _partial(self.command, self.result, self.out),
            "diagnostics": found["diagnostics"], "checks": found["checks"], "skills": found["skills"],
            "source_hash": source_hash(self.root),
            "duration_ms": round((time.monotonic() - self._started) * 1000),
        }

    def finish(self, exit_code: int) -> None:
        """Append the record, unless `exit_code` is 2 (a usage error). Never raises."""
        if exit_code == 2:
            return
        try:
            line = json.dumps(self.record(exit_code), ensure_ascii=False, separators=(",", ":"),
                              allow_nan=False)
            with open(self.path, "a", encoding="utf-8") as stream:
                stream.write(line + "\n")
        except Exception:  # builtin-ok: the trace is never an error of the command (1e spec §2)
            pass


def start(surface: str, command: str, target: str, overrides: dict | None = None, root=None) -> TracedCall | None:
    """A `TracedCall` to attach the reply to and finish, or None when `AICAD_TRACE` is unset or empty, or
    `command` is not traced: then nothing else is done."""
    path = os.environ.get(ENV)
    if not path or command not in TRACED:
        return None
    return TracedCall(path, surface, command, target, overrides, root)
