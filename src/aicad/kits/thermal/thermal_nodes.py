"""The data of a `thermal.network`: its nodes (`ThermalNode`, `ThermalAir`), its links (`ThermalLink`) and where they
touch (`TouchArea`), and a body's shape as the network reads it (`Slabs`). `kernel.thermal_reader` reads them off the
model, `thermal_split` splits the parts that are not at one temperature, `thermal_network` solves.

Lengths in m, areas in m², volumes in m³. Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, replace

import numpy as np

from aicad.core.vec import dot
from aicad.kits.thermal.thermal_still import StillAir, StillSkin

CONDUCTOR = "conductor"  # the family of a link along solid material: its area is its conductance, W/K
WIRE = (1.0, 1.0, 1.0)  # and its conductance per area this


@dataclass(frozen=True)
class Slabs:
    """A body read in `STATIONS` equal slabs along `axis` (a unit vector) from `lo`, each `pitch` thick: the `volumes`
    in them and the `surfaces` on them."""

    axis: tuple
    lo: float
    pitch: float
    volumes: tuple
    surfaces: tuple

    @property
    def length(self) -> float:
        return self.pitch * len(self.volumes)

    def merged(self, n: int) -> "Slabs":
        """In `n` slabs (a whole share of what it has)."""
        by = len(self.volumes) // n
        return replace(self, pitch=self.pitch * by,
                       volumes=tuple(sum(self.volumes[i * by:(i + 1) * by]) for i in range(n)),
                       surfaces=tuple(sum(self.surfaces[i * by:(i + 1) * by]) for i in range(n)))

    def near(self, points) -> list:
        """The slab holding each of `points`, or the nearest with any of the body in it."""
        held = np.flatnonzero(np.array(self.volumes) > 0)
        x = (np.asarray(points, float) @ np.array(self.axis) - self.lo) / self.pitch
        return [int(i) for i in held[np.abs(held[None] + 0.5 - x[:, None]).argmin(axis=1)]]

    def centre(self, i: int) -> float:
        return self.lo + (i + 0.5) * self.pitch


@dataclass(frozen=True)
class TouchArea:
    """Where two parts touch: its `area`, `points` spread evenly over it, the `normal` of its plane, and how deep the
    first and the second part are behind it (`depth`; None: not read, as at a wire's end)."""

    area: float
    points: tuple
    normal: tuple | None = None
    depth: tuple = (None, None)


@dataclass(frozen=True)
class ThermalNode:
    """One leaf part: its `area` (m², its whole surface), `exposed` (m², less its contacts), `emissivity`
    `(nominal, low, high)`, `conductivity` (W/(m·K), None: not known), `length` (m, its volume over its area: the
    Biot number's length), `cable` (it is a cable: temperature[cable] too), and its `body` along each of its three
    axes (`Slabs`; empty: not read, so it is never split)."""

    area: float
    exposed: float
    emissivity: tuple
    conductivity: float | None
    length: float
    cable: bool = False
    of: object = None  # heat round two: the part (its key) this node is a segment of; None: a part's own node
    share: float = 1.0  # a segment's share of its part's heat
    body: tuple = ()
    holds: float | None = None  # J/K, what warms its whole part by a degree; None: not known, asked for in time only
    keeps: float = 0.0  # W/K: in a step of time, that over how long the step is (`thermal_network._system`)
    reach: tuple | None = None  # a split part's slab: (its axis's index in `body`, from, to)
    sees: tuple = ()  # of its exposed skin that faces more of itself: `(share of it, the share of the room it sees)`
    skin: tuple = ()  # its exposed skin as still air meets it (`thermal_still.StillSkin`s, their shares 1 in all)

    def in_still_air(self) -> tuple:
        """Its `skin`; where that is not read, upright and as long as its surface's square root (assumed: Yovanovich's length for
        a body of any shape)."""
        return self.skin or (StillSkin(1.0, 0, max(self.area, 1e-12) ** 0.5),)

    def covered(self, area: float, normal: tuple | None = None) -> "ThermalNode":
        """With `area` (m²) of its open skin covered, on the side `normal` points to (out of it): what looks at itself is as
        large as before."""
        left = max(self.exposed - area, 0.0)
        if left <= 0:
            return replace(self, exposed=0.0)
        areas = [x.share * self.exposed for x in self.skin]
        side = facing(normal[2]) if normal is not None else None
        for those in (lambda x: x.gap == np.inf and x.faces == side, lambda x: x.gap == np.inf, lambda x: True):
            held = sum(a for a, x in zip(areas, self.skin) if those(x))
            off = min(area, held)
            if off > 0:
                areas = [a * (1 - off / held) if those(x) else a for a, x in zip(areas, self.skin)]
                area -= off
        whole = sum(areas) or 1.0
        return replace(self, exposed=left, sees=shares(self.sees, self.exposed / left),
                       skin=tuple(x._replace(share=a / whole) for a, x in zip(areas, self.skin) if a > 0))

    def along(self, axis: tuple) -> list:
        """Its skin along `axis`: `[(from, to, the share of it there)]` (a body not read: none)."""
        way = max(range(len(self.body)), key=lambda i: abs(dot(self.body[i].axis, axis)), default=None)
        if way is None:
            return []
        s = self.body[way]
        sense = 1.0 if dot(s.axis, axis) > 0 else -1.0
        if self.reach is not None and self.reach[0] == way:
            spans = [(self.reach[1], self.reach[2], 1.0)]
        else:
            whole = sum(s.surfaces) or 1.0
            spans = [(s.lo + i * s.pitch, s.lo + (i + 1) * s.pitch, a / whole) for i, a in enumerate(s.surfaces)]
        return [(*sorted((sense * x, sense * y)), share) for x, y, share in spans]


LEVEL = 0.985  # skin within 10° of level is read as level; the rest by gravity's share along it (published to 60° from upright)


def facing(up):
    """The way skin faces (`StillSkin.faces`), `up` its normal's part along +z (a number or an array)."""
    return np.where(np.abs(up) < LEVEL, 0, np.sign(up)).astype(int)


def shares(parts: tuple, by: float) -> tuple:
    """`parts` (`(share, figure)`) with each share times `by`, all of them the whole at most."""
    by = min(by, 1.0 / (sum(a for a, _ in parts) or 1.0))
    return tuple((a * by, x) for a, x in parts if a * by > 0)


AIR_RHO_CP = 1.2 * 1005.0  # J/(m³·K): air's density (1.2 kg/m³ at 20°C, sea level) times its heat capacity (1005 J/kg·K)


@dataclass(frozen=True)
class ThermalAir:
    """An enclosure's inside air (heat round two): the node keys of the parts inside it (`members`), of its `walls`,
    its `flow` through it (m³/s: ρ·c_p·V̇ to the ambient), the inside convection `h` `(nominal, low, high)` W/(m²·K),
    and its own node `key`. Where the way the air runs is known, an enclosure is several in a row: each takes its air
    from the one `after` which it comes (a key), `box` is the enclosure they make up, and `shares` how much of each
    node's skin is in this one."""

    key: object
    members: tuple
    walls: tuple
    flow: float
    h: tuple
    after: object = None
    box: object = None
    shares: dict | None = None
    span: tuple | None = None  # and from where to where along the way it runs, m
    still: StillAir | None = None  # where set, `h` is what still air's own coefficients are times (`thermal_still`)
    carries: float = AIR_RHO_CP  # J/(m³·K), what a volume of it takes to warm


@dataclass(frozen=True)
class ThermalLink:
    """A contact between two nodes: `area` (m²), its `conductance` per area `(nominal, low, high)`, W/(m²·K), its
    `family` ("metal", "polymer", "unknown": `thermal_data.joint_family`; the band moves each family's joints
    together) and where it is (`patches`, sharing its area)."""

    area: float
    conductance: tuple
    family: str = "metal"
    patches: tuple = ()


__all__ = ["AIR_RHO_CP", "CONDUCTOR", "WIRE", "TouchArea", "Slabs", "ThermalAir", "ThermalLink", "ThermalNode", "facing", "shares"]
