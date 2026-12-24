"""A space frame of round tubes (the bicycle's finding 4): tubes between nodes and rigid arms between nodes, solved by
`aicad.structure.frame` (the direct stiffness method, Timoshenko beams), and each tube's stresses read at its ends.

    sf = SpaceFrame()
    a, b = sf.node((0, 0, 0)), sf.node((500, 0, 0))
    sf.tube(a, b, od=28.575, wall=0.889, e=190000, g=73600, name="top")
    sol = sf.solve({a: "all"}, {b: (0, 0, -100, 0, 0, 0)})
    sol.u[b]                     # the tip's displacement (mm) and rotation (rad)
    sol.stresses(0, end=0)       # (sigma at 36 fibres round the tube, tau from its torque), MPa

A tube's section is round (`TubeSection`): A = pi/4 (D² - d²), I = pi/64 (D⁴ - d⁴), J = 2I, and the shear area A/2 a
thin round tube's (Cowper's 0.5). Each end's internal forces are N (tension +), the shears, T and the two bending
moments in the tube's own axes (x along it, y the `y` hint made square to it); a fibre at angle theta from local y
carries sigma = N/A + M_y z/I - M_z y/I (y = r cos theta, z = r sin theta) and the torsion's tau = T r/J; the
transverse shear's stress is left out (it peaks on the neutral axis, where bending does not). Loads are at nodes, so
along a tube the moments are linear and its ends carry its peaks. Units N, mm, MPa, rad. Pure: numpy only."""
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.errors import AicadError
from aicad.structure.frame import Beam, BeamFrame, Tie, solve

FIBRES = 36  # the fibres round a tube a stress is read at: every 10deg
DOFS = {"x": 0, "y": 1, "z": 2, "rx": 3, "ry": 4, "rz": 5}


class HeldError(AicadError, ValueError):
    """A held dof that is not x, y, z, rx, ry, rz or 0 to 5."""


@dataclass(frozen=True)
class TubeSection:
    """A round tube, `od` x `wall` (mm): its area, second moment, torsion constant and shear area."""

    od: float
    wall: float

    @property
    def area(self) -> float:
        return math.pi / 4 * (self.od ** 2 - (self.od - 2 * self.wall) ** 2)

    @property
    def inertia(self) -> float:
        return math.pi / 64 * (self.od ** 4 - (self.od - 2 * self.wall) ** 4)

    @property
    def polar(self) -> float:
        return 2 * self.inertia

    @property
    def shear_area(self) -> float:
        return self.area / 2

    def stresses(self, forces, fibres: int = FIBRES) -> tuple[np.ndarray, float]:
        """`(sigma, tau)`: the normal stress (MPa) at `fibres` points round the outside from the internal forces
        `forces` = (N, V_y, V_z, T, M_y, M_z) (N, N·mm), and the torsion's shear stress there."""
        n, _, _, t, my, mz = (float(f) for f in forces)
        r = self.od / 2
        theta = np.linspace(0.0, 2 * math.pi, fibres, endpoint=False)
        y, z = r * np.cos(theta), r * np.sin(theta)
        return n / self.area + (my * z - mz * y) / self.inertia, t * r / self.polar


@dataclass
class TubeMember:
    """A tube of the frame: beam `index` of the solver's frame between nodes `i` and `j`, its `section`, E and G
    (MPa), and the `name` and `tag` it was given."""

    index: int
    i: int
    j: int
    section: TubeSection
    e: float
    g: float
    name: str
    tag: object = None


def dofs_of(spec) -> tuple:
    """Held dofs from `"all"`, `"xyz"` (the translations), or names `("x", "y", "rz")`, or dof numbers 0..5."""
    if spec == "all":
        return (0, 1, 2, 3, 4, 5)
    if isinstance(spec, str):
        spec = [c for c in spec] if all(c in "xyz" for c in spec) else spec.split()
    out = []
    for d in spec:
        k = DOFS.get(d, d) if isinstance(d, str) else d
        if not (isinstance(k, int) and 0 <= k <= 5):
            raise HeldError(f"a held dof is x, y, z, rx, ry, rz or 0 to 5, got {d!r}")
        out.append(k)
    return tuple(sorted(set(out)))


@dataclass
class SpaceFrame:
    """Round tubes between nodes and rigid arms, for `solve`."""

    frame: BeamFrame = field(default_factory=BeamFrame)
    members: list = field(default_factory=list)

    def node(self, p) -> int:
        return self.frame.node(p)

    def tube(self, i: int, j: int, *, od: float, wall: float, e: float, g: float, name: str = "", y=(0.0, 0.0, 1.0),
             tag=None) -> int:
        """A round tube from node `i` to node `j`; its local y the `y` hint made square to it. Returns its index."""
        s = TubeSection(od, wall)
        self.frame.beams.append(Beam(i, j, e, g, s.area, s.inertia, s.inertia, s.polar, s.shear_area, s.shear_area,
                                     tuple(y), tag))
        self.members.append(TubeMember(len(self.frame.beams) - 1, i, j, s, e, g, name or f"tube {len(self.members)}",
                                   tag))
        return len(self.members) - 1

    def arm(self, i: int, j: int, tag=None) -> None:
        """Node `j` moves rigidly with node `i` (a weld, a plate taken as rigid), at any distance."""
        self.frame.ties.append(Tie(i, j, arm=True, tag=tag))

    def solve(self, holds: dict, loads: dict) -> "SpaceSolution":
        """`holds` node -> held dofs (`dofs_of`), `loads` node -> (fx, fy, fz, mx, my, mz) (N, N·mm). A frame the
        holds leave free to move is `aicad.structure.frame.Unsolved`."""
        fixed = {n: dofs_of(d) for n, d in holds.items()}
        f = {n: np.asarray(v, float) for n, v in loads.items()}
        return SpaceSolution(self, solve(self.frame, fixed, f), f)


@dataclass
class SpaceSolution:
    """A solved `SpaceFrame`: `u` (n, 6) the nodes' displacements (mm) and rotations (rad), `reactions` node -> (6,),
    and each tube's ends."""

    model: SpaceFrame
    raw: object
    loads: dict

    @property
    def u(self) -> np.ndarray:
        return self.raw.u

    @property
    def reactions(self) -> dict:
        return self.raw.reactions

    def forces(self, member: int, end: int) -> np.ndarray:
        """The internal forces (N, V_y, V_z, T, M_y, M_z) of tube `member` at `end` (0 at its node i, 1 at j), in
        its own axes: at i the negative of the force the node puts on the beam, at j that force itself."""
        m = self.model.members[member]
        f = np.asarray(self.raw.beam_ends[m.index], float)
        return -f[:6] if end == 0 else f[6:]

    def length(self, member: int) -> float:
        m = self.model.members[member]
        return float(np.linalg.norm(np.subtract(self.model.frame.nodes[m.j], self.model.frame.nodes[m.i])))

    def forces_at(self, member: int, end: int, offset: float = 0.0) -> np.ndarray:
        """The internal forces of tube `member` `offset` mm in from `end` (at most its middle): loaded only at its
        nodes, its forces are linear along it, so read between its ends' (N, the shears and T constant)."""
        t = min(max(offset, 0.0) / self.length(member), 0.5)
        here, there = self.forces(member, end), self.forces(member, 1 - end)
        return here + t * (there - here)

    def stresses(self, member: int, end: int, offset: float = 0.0) -> tuple[np.ndarray, float]:
        """`(sigma at FIBRES fibres, tau)` (MPa) of tube `member` `offset` mm in from `end`."""
        return self.model.members[member].section.stresses(self.forces_at(member, end, offset))

    def von_mises(self, member: int, end: int, offset: float = 0.0) -> float:
        """The largest von Mises stress round tube `member` `offset` mm in from `end`, sqrt(sigma² + 3 tau²)
        (MPa)."""
        sigma, tau = self.stresses(member, end, offset)
        return float(np.max(np.sqrt(sigma ** 2 + 3 * tau ** 2)))


def stress_range(a: SpaceSolution, b: SpaceSolution | None, member: int, end: int, offset: float = 0.0) -> float:
    """The largest stress range (MPa) round tube `member`, `offset` mm in from `end`, between states `a` and `b`
    (None: unloaded): each fibre's normal-stress range and the torsion's shear range taken together as
    sqrt(d_sigma² + 3 d_tau²) (a simplification of EN 1993-1-9's separate shear check)."""
    sa, ta = a.stresses(member, end, offset)
    sb, tb = (np.zeros_like(sa), 0.0) if b is None else b.stresses(member, end, offset)
    return float(np.max(np.sqrt((sa - sb) ** 2 + 3 * (ta - tb) ** 2)))
