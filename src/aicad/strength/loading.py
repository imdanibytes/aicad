"""What puts a load on the frame, published by whatever makes it: a part (a belt, its tension) or a check (a drive, its
peak force) declares its `loading`, and `holds_ok` adds up what is published, never asking what class it is. So a rope or
a chain a kit adds loads the frame with no change here:

    class Rope(Part):
        loading = Loading("rope_kit.kernel.pull:pull", line=True)

- `read`: the `"module:function"` of its kernel reader, `read(node, item, reader) -> Acting` (or None: nothing of its
  own, a rule of a check whose load another result gives), called with the checking node's placed children and the
  run's masses.
- `line`: a line in tension round what it runs over. It pulls on the parts it touches and carries nothing between
  them, so it is never a load-path member and its weight is left out; how far it slackens as the frame gives is read.

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from aicad.core.graph import ModelError
from aicad.core.part_fields import optional
from aicad.kit import function


class LoadError(ModelError):
    """A load, support or path a frame check cannot take: `bad-load`, at the line, naming the fix."""

    code = "bad-load"


@dataclass(frozen=True)
class Loading:
    """How a part or a check loads the frame (the module docstring)."""

    read: str
    line: bool = False

    @property
    def reader(self) -> Callable:
        return function(self.read)


@dataclass(eq=False)
class PointLoad:
    """A load on the child `part`: `force` (N) and `moment` (N·mm) at the world `point` (mm), its `kind` ("sustained"
    or "short"), the `case` it belongs to, and `what` it is in words."""

    part: str
    point: np.ndarray
    force: np.ndarray
    moment: np.ndarray
    kind: str
    case: str
    what: str


@dataclass(frozen=True, eq=False)
class Acting:
    """What a loading's reader gives: `name`, the load case as messages say it ("belt's tension"), its `kind`
    ("sustained" or "short"), its `forces` (`PointLoad`s); a line's `line`, its own name, and `tension` (N)."""

    name: str
    kind: str
    forces: list
    line: str = ""
    tension: float = 0.0


def of(item) -> Loading | None:
    """The `Loading` that `item`'s class declares (a part's, a check's), else None: it loads nothing."""
    return optional(type(item), "loading")


def is_line(part) -> bool:
    """Whether `part` is a line in tension: never a load-path member."""
    found = of(part)
    return found is not None and found.line
