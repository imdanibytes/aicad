"""A checkout's aicad CLI as a subprocess. The harness never imports aicad, so one harness measures any
commit; and its own calls are never traced (`AICAD_TRACE` is removed from the child's environment)."""
import json
import os
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path

from evals.model import HarnessError

TIMED_OUT = 124  # the exit code `timeout(1)` uses


@dataclass(frozen=True)
class Completed:
    code: int
    stdout: str
    stderr: str


@dataclass(frozen=True)
class Aicad:
    command: list[str]  # e.g. ["uv", "run", "--project", <checkout>, "aicad"]

    def run(self, args: list[str], *, timeout: float = 1800) -> Completed:
        """Run `[*command, *args]` and wait. `timeout` is a backstop (the building commands also take
        `--timeout 600`): on expiry the whole process group, which this call started, is killed. That reaches
        `uv`, aicad and the build worker the CLI starts (checked: the CLI's worker stays in aicad's group, so a
        killed build leaves no process behind; only the MCP server's client puts workers in groups of their own)."""
        env = {k: v for k, v in os.environ.items() if k != "AICAD_TRACE"}
        try:
            proc = subprocess.Popen([*self.command, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=True, env=env, stdin=subprocess.DEVNULL, start_new_session=True)
        except OSError as error:
            raise HarnessError(f"cannot run {self.command[0]!r}: {error.strerror}") from None
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)  # the group is ours: `uv`, the aicad it ran, its workers
            except ProcessLookupError:
                pass
            out, err = proc.communicate()
            return Completed(TIMED_OUT, out or "", (err or "") + f"\ntimed out after {timeout:g}s")
        return Completed(proc.returncode, out, err)

    def call(self, args: list[str], *, timeout: float = 1800) -> tuple[dict | None, Completed]:
        """Run a `--json` command: its reply (the last non-empty stdout line parsed, or None) and what the
        process did, so a caller can say why there was no reply (a timeout, a crash and its stderr)."""
        done = self.run(args, timeout=timeout)
        lines = [line for line in done.stdout.splitlines() if line.strip()]
        reply = None
        if lines:
            try:
                reply = json.loads(lines[-1])
            except ValueError:
                reply = None
        return (reply if isinstance(reply, dict) else None), done

    def json(self, args: list[str], *, timeout: float = 1800) -> dict | None:
        """The reply of a `--json` command: its last non-empty stdout line parsed, or None."""
        return self.call(args, timeout=timeout)[0]


def cause(done: Completed, limit: int = 400) -> str:
    """Why a call gave no reply: its exit code (124 is a timeout, whose message is in stderr) and the tail of
    its stderr."""
    tail = done.stderr.strip()
    if len(tail) > limit:
        tail = "..." + tail[-limit:]
    return f"exit {done.code}" + (f": {tail}" if tail else "")


def for_checkout(checkout: Path) -> Aicad:
    return Aicad(["uv", "run", "--project", str(checkout), "aicad"])
