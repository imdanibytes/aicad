"""The springs a kit stands in a load path's frame (`Kit(frame_springs=("module:Class", ...))`): a carriage on its rail, a
screw drive between its nut and its support. The frame model asks each loaded kit's `FrameSprings` for the ones on a
path and reads them through `FrameSpring`, never knowing which part they are. Working units N, mm, N·mm.

A drive that pushes along a line (a ball screw between its nut and its fixed supports) is also a `DriveTrain`, which a
stiffness check reads at each pose; `FrameSprings.trains` finds them.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from aicad.kit import function, kits, per_registry
from aicad.structure.springs import Band


@dataclass(frozen=True)
class Rated:
    """A spring's rating under a force: its `use` of its capacity, in `words`, the `fix` where it is over, and what it
    warns of, `(code, message)` each."""

    use: float
    words: str
    fix: str
    warns: tuple = ()


@dataclass(eq=False)
class FrameSpring:
    """A spring between path parts `a` and `b` at the world `point`, its six stiffnesses along and about `rows`, and
    `what` it is in words. `kind` is the word a check counts it by ("2 guides"); `replaces`, that it stands for the
    contacts between `a` and `b`; `slides_on`, what `b` slides along it on, in words ("rails"), "" where it holds `b`
    along its first row. `nodes` are its frame nodes once placed."""

    kind: ClassVar[str] = "spring"
    replaces: ClassVar[bool] = False
    slides_on: ClassVar[str] = ""

    a: str
    b: str
    point: np.ndarray
    rows: tuple
    what: str
    nodes: tuple = (0, 0)

    def band(self, force: float = 1.0) -> Band:
        """Its stiffness, stiff end to soft, read at `force` (N) along its first row."""
        raise NotImplementedError(f"{type(self).__name__} gives no band")  # builtin-ok: a kit's bug

    def rated(self, force, case: str) -> Rated:
        """Its rating under `force` (N and N·mm, in its rows) in the load case `case`."""
        raise NotImplementedError(f"{type(self).__name__} gives no rating")  # builtin-ok: a kit's bug


@dataclass(eq=False)
class DriveTrain:
    """A drive along a line, by the children of the checking node it is made of: `nut`, what it pushes; `screw`, what
    it pushes along (its own z axis); `fixed`, the supports that take its thrust, of all its `supports`; `couplers`,
    what joins its motor. `name` is its catalogue name, `makers` whose data its `band` is from; `lead` mm a turn of its
    motor, `play` the most its nut has (a length, with its `source` where it has one)."""

    nut: str
    screw: str
    fixed: tuple
    supports: tuple
    couplers: tuple
    name: str
    makers: str
    lead: float
    play: object

    def band(self, support: str, a_mm: float, force: float, *, holding: float | None = None,
             length: float | None = None) -> Band:
        """Its stiffness along the screw, the nut `a_mm` from the fixed `support`, read at the axial `force` (N);
        `holding` its motor's holding stiffness (N·mm/rad), `length` between two fixed supports."""
        raise NotImplementedError(f"{type(self).__name__} gives no band")  # builtin-ok: a kit's bug


class FrameSprings:
    """A kit's finder of springs: `on` a path, and what to say of one `beside` it."""

    def on(self, node, graph, path: list, links: dict) -> list:
        """The `FrameSpring`s whose two sides stand on `path`; `links` joins its parts pairwise."""
        return []

    def beside(self, node, graph, path: list) -> str:
        """What to say of a spring next to `path` whose own parts are off it, where the frame did not solve ("; ...",
        each); "" for none."""
        return ""

    def trains(self, node) -> list:
        """The `DriveTrain`s of the assemblies at and below `node` whose parts each stand as one child of it."""
        return []


@per_registry
def finders() -> tuple:
    """Each loaded kit's `FrameSprings`, in the kits' load order."""
    return tuple(function(name)() for kit in kits() for name in kit.frame_springs)


def springs_on(node, graph, path: list, links: dict) -> list:
    return [s for f in finders() for s in f.on(node, graph, path, links)]


def springs_beside(node, graph, path: list) -> str:
    return "".join(f.beside(node, graph, path) for f in finders())


def trains(node) -> list:
    return [t for f in finders() for t in f.trains(node)]
