"""The board of a run's parallel checks (`kernel.check_pool`): the units of work its processes share, each taken by the
one that marks it first, and what each process is measuring now. The marks are files in the pool's directory, one per
unit: made exclusively (so two processes never take one), holding `[label, since]` while its check is measured, and
left empty once it is done. No process is given a share, so none sits idle while another has work queued, however
wrong the estimates were; and whoever words a long run (`aicad.client._activity`: the CLI's heartbeat, a timeout's
message) reads from outside which checks are running and for how long.

Pure Python: the CLI's supervisor and the MCP server read it without the kernel."""
import json
import os
import time
from pathlib import Path

SHOWN = 4  # checks named at once, the longest running first


class WorkBoard:
    """`units`: lists of indices into a run's tasks, in the order they are to be taken; `labels`: each task's."""

    def __init__(self, path: str | None, units: list[list[int]], labels: list[str]):
        self.path, self.units, self.labels = path, units, labels
        self.taken: set[int] = set()  # the tasks this process took

    def tasks(self):
        """Each task this process takes, until none is left; the consumer measures it before asking for the next."""
        for u, unit in enumerate(self.units):
            if not self._take(u):
                continue
            self.taken.update(unit)
            for k in unit:
                self._write(u, json.dumps([self.labels[k], time.time()]))
                yield k
            self._write(u, "")

    def _take(self, u: int) -> bool:
        try:
            os.close(os.open(Path(self.path) / f"{u}.unit", os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except OSError:  # another process's, or the run is over and its directory gone
            return False
        return True

    def _write(self, u: int, text: str) -> None:
        try:
            (Path(self.path) / f"{u}.unit").write_text(text)
        except OSError:  # only the words for it are lost
            pass


def running(path: str) -> list[tuple[str, float]]:
    """`(label, seconds so far)` of each check being measured now, the longest running first."""
    found = []
    try:
        for file in Path(path).glob("*.unit"):
            try:
                label, since = json.loads(file.read_text())
                found.append((str(label), max(0.0, time.time() - float(since))))
            except (OSError, ValueError, TypeError):  # done (empty), or being written
                continue
    except OSError:
        return []
    return sorted(found, key=lambda f: -f[1])


def words(path: str) -> str:
    """`running`, as text: `fan: turns(oscillate) (9:36), fan.head: build_order (0:40)`; empty when none is."""
    found = running(path)
    shown = [f"{label} ({int(s) // 60}:{int(s) % 60:02d})" for label, s in found[:SHOWN]]
    return ", ".join(shown + ([f"{len(found) - SHOWN} more"] if len(found) > SHOWN else []))
