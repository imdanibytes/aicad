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
        `--timeout 600`): on expiry the whole process group, which this call started, is killed."""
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

    def json(self, args: list[str], *, timeout: float = 1800) -> dict | None:
        """The reply of a `--json` command: its last non-empty stdout line parsed, or None."""
        lines = [line for line in self.run(args, timeout=timeout).stdout.splitlines() if line.strip()]
        if not lines:
            return None
        try:
            reply = json.loads(lines[-1])
        except ValueError:
            return None
        return reply if isinstance(reply, dict) else None


def for_checkout(checkout: Path) -> Aicad:
    return Aicad(["uv", "run", "--project", str(checkout), "aicad"])
