"""The kernel side of a mounted part (`aicad.mounting`): where it sits on its host and what its mount cuts, buys and says
there. Core reads a mounted part through this alone; the cable's clip (`aicad.kits.wiring.kernel.clip_bodies.ClipMount`) is
one."""
from dataclasses import dataclass

from aicad import mounting
from aicad.kit import function


@dataclass(frozen=True)
class MountHole:
    """A mounted part's screw hole in its host: its mouth `point` on the host's face and its unit `axis`
    into the host, both in the host's own frame (the seat `MountCut` cuts its tap from); `screw` the catalogue `Bolt`
    it takes, `drill` its hole's diameter and `depth` how deep it is drilled (mm: a tap's d - P drill, an insert's
    hole, a sheet's clearance), `host` the host's path. Read from a build, never stored on the recorded
    `MountCut`: the model stays as recorded, and the check cache keys a feature's state by value."""

    point: tuple
    axis: tuple
    screw: object
    drill: float
    depth: float
    host: str


class MountedBody:
    """`part` as mounted in `built` (its assembly's `Built`). A subclass gives `frame`, `solid` and `key`; one that takes
    a screw gives `hole`, `call` and `screws` too."""

    def __init__(self, built, part):
        self.built, self.part = built, part

    def frame(self):
        """Its place on its host's face, a `Frame` in the assembly's frame."""
        raise NotImplementedError  # builtin-ok: a kit's MountedBody that lacks it, never the user's model

    def solid(self):
        """The solid its mount cuts from its host, in the part's own frame (z out of the face), or None: it cuts none."""
        raise NotImplementedError  # builtin-ok: a kit's MountedBody that lacks it, never the user's model

    def key(self) -> str:
        """What the mount depends on beyond the part's own body and place (the cut's cache key holds both)."""
        raise NotImplementedError  # builtin-ok: a kit's MountedBody that lacks it, never the user's model

    def hole(self) -> MountHole | None:
        """Its screw's hole in the host, or None: no screw goes into a hole it cuts."""
        return None

    def call(self, hole: MountHole):
        """`hole`'s callout, an `aicad.hole` `HoleCall`."""
        raise NotImplementedError  # builtin-ok: a kit's MountedBody that lacks it, never the user's model

    def screws(self) -> list:
        """The `fab_screws.ScrewRow`s it buys."""
        return []

    def roof_fix(self, cut, span: float, most: float) -> str:
        """The fix of a printed host's roof over the mount `cut` that runs `span` mm, over the `most` a bridge spans."""
        return "print the host with this face up"


def mounted(built, part) -> MountedBody | None:
    """`part`'s `MountedBody` in `built`, or None: it is not a mounted part."""
    found = mounting.of(part)
    return None if found is None else function(found.body)(built, part)


def mounted_on(assembly, host) -> list:
    """The `MountedBody` of each child of `assembly` (a `Built`) that sits on `host` (a part), in tree order."""
    found = (mounted(assembly, c.part) for c in assembly.children.values())
    return [m for m in found if m is not None and m.part.host.path == host.path]
