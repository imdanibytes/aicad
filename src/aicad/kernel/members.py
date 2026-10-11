"""A part on a load path as frame members (E1 spec §3, Task 4): sliced at stations along one of its own axes (the
one nearest the line between its farthest attach points), each station's regions grouped (a piece a hole splits off
for one station joins its neighbours: `sections.composite`), regions of neighbouring stations that overlap linked,
chains of single links between junctions (a leg, a plate, a tongue) made beams whose compliance is integrated over
the stations they span (1/EI, 1/EA, 1/GJ averaged over the length: "its stiffness is integrated"), nodes at
junctions, chain ends, the stations nearest each attach point and every span/n. A portal's two legs are two chains
meeting at its plate: its sway is the frame's, not a composite section's."""
import math
from dataclasses import dataclass, field

import numpy as np
from OCP.gp import gp_Vec

from aicad.kernel.evaluate import Built
from aicad.kernel.sections import slice_regions, stations
from aicad.structure.data import KAPPA, NU, core_stiffness
from aicad.structure.frame import Beam, Frame, Tie
from aicad.structure.sections import composite, overlaps

SPAN_NODES = 10  # about this many nodes along a chain (spec: about 10 stations)


def own_axes(b: Built) -> list[np.ndarray]:
    """The part's own x, y and z, as placed (world)."""
    out = []
    for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        w = gp_Vec(*v) if b.placement is None else gp_Vec(*v).Transformed(b.placement)
        out.append(np.array((w.X(), w.Y(), w.Z())))
    return out


def member_axis(b: Built, points) -> np.ndarray:
    """The axis a part is sliced along: of its own three, the one nearest the line between its two farthest attach
    points (its own z for fewer than two)."""
    pts = [np.asarray(p, float) for p in points]
    axes = own_axes(b)
    if len(pts) < 2:
        return axes[2]
    d = max(((q - p) for p in pts for q in pts), key=np.linalg.norm)
    if np.linalg.norm(d) < 1e-6:
        return axes[2]
    axis = max(axes, key=lambda a: abs(float(a @ d)))
    return axis if float(axis @ d) >= 0 else -axis


@dataclass
class Group:
    """One station's group: its position `s` along the axis, the length `w` it stands for, its `section`."""

    s: float
    w: float
    section: object


@dataclass
class MemberBeam:
    """A beam of a member: the frame's `beam`, the station `groups` it spans (in order), from height `h0` to `h1`
    along the member's axis."""

    beam: Beam
    groups: list
    h0: float = 0.0
    h1: float = 0.0


@dataclass
class Member:
    """A path part made frame members: `name`, `built`, `axis`, its `stations` (groups per station), `nodes` (group
    key -> frame node), `beams`, `e` and `g` (MPa), `slices` (how many it cut)."""

    name: str
    built: Built
    axis: np.ndarray
    e: float
    g: float
    groups: list = field(default_factory=list)  # per station: list of Group
    nodes: dict = field(default_factory=dict)
    beams: list = field(default_factory=list)
    slices: int = 0
    chains: list = field(default_factory=list)  # (group keys, node heights, nodes) per chain

    @property
    def length(self) -> float:
        """Its extent along its axis, face to face."""
        if not self.groups:
            return 0.0
        return (self.groups[-1][0].s + self.groups[-1][0].w / 2) - (self.groups[0][0].s - self.groups[0][0].w / 2)

    @property
    def start(self) -> float:
        """Its first face's position along its axis: where "along it" is measured from."""
        return self.groups[0][0].s - self.groups[0][0].w / 2 if self.groups else 0.0

    def nearest(self, frame: Frame, p) -> int:
        """The member node nearest the point `p`."""
        p = np.asarray(p, float)
        return min(self.nodes.values(), key=lambda k: float(np.linalg.norm(np.subtract(frame.nodes[k], p))))

    def attach(self, frame: Frame, p, tag=None) -> int:
        """A frame node at `p`, held to the nearest member node by a rigid arm (the node itself when it is there)."""
        n0 = self.nearest(frame, p)
        if float(np.linalg.norm(np.subtract(frame.nodes[n0], p))) < 1e-6:
            return n0
        k = frame.node(p)
        frame.ties.append(Tie(n0, k, arm=True, tag=tag or ("arm", self.name)))
        return k


def _group(raw: list, axis) -> list:
    """Each station's regions as `Group`s; pieces of one station that overlap one and the same region before it and
    one and the same after it (a member a hole splits for a moment) joined into one composite section. A portal's
    legs overlap different regions below them, so they stay two."""
    out = []
    for k, (s, w, regs) in enumerate(raw):
        if len(regs) > 1 and 0 < k < len(raw) - 1:
            prev, nxt = raw[k - 1][2], raw[k + 1][2]
            keyed: dict = {}
            for r in regs:
                key = (tuple(i for i, q in enumerate(prev) if overlaps(r, q, axis)),
                       tuple(i for i, q in enumerate(nxt) if overlaps(r, q, axis)))
                keyed.setdefault(key, []).append(r)
            merged = []
            for (before, after), rs in keyed.items():
                if len(rs) > 1 and len(before) == 1 and len(after) == 1:
                    merged.append(composite(rs, axis))
                else:
                    merged.extend(rs)
            regs = merged
        out.append([Group(s, w, r) for r in regs])
    return out


def build_member(frame: Frame, b: Built, e: float, attach, *, walls_t: float = 0.0, phi: float = 1.0,
                 axis=None, n: int = SPAN_NODES) -> Member:
    """`b` (a placed child) as frame members in `frame`: slice it (`walls_t` of walls over a core of stiffness share
    `phi`), group, link, chain. Each chain covers its stations' extent (to the part's faces at its ends); its nodes
    lie on its centroid line at its ends, at each attach point's height along it and about every span/n between;
    each beam integrates the compliance of the stations it spans; chains that meet (a leg on its plate) are held
    together by a rigid arm across their shared plane. `e` the modulus (MPa); `attach` the world points joints, loads
    and supports attach at."""
    axis = member_axis(b, attach) if axis is None else np.asarray(axis, float)
    m = Member(b.part.name or b.part.path, b, axis, e, e / (2 * (1 + NU.value)))
    raw = [(s, w, slice_regions(b.shape, axis, s, walls_t, phi)) for s, w in stations(b.shape, axis, n)]
    m.slices = len(raw)
    m.groups = _group(raw, axis)
    links: dict = {}
    for k in range(len(m.groups) - 1):
        for i, ga in enumerate(m.groups[k]):
            for j, gb in enumerate(m.groups[k + 1]):
                if overlaps(ga.section, gb.section, axis):
                    links.setdefault((k, i), []).append((k + 1, j))
                    links.setdefault((k + 1, j), []).append((k, i))

    def side(key, step):
        return [q for q in links.get(key, []) if q[0] - key[0] == step]

    heights = sorted(float(np.asarray(p, float) @ axis) for p in attach)
    span = (m.groups[-1][0].s + m.groups[-1][0].w / 2) - (m.groups[0][0].s - m.groups[0][0].w / 2)
    spacing = span / n
    starts = [(k, i) for k in range(len(m.groups)) for i in range(len(m.groups[k]))
              if len(side((k, i), -1)) != 1 or len(side(side((k, i), -1)[0], +1)) != 1]
    ends = {}
    for start in starts:
        chain, cur = [start], start
        while True:
            fw = side(cur, +1)
            if len(fw) != 1 or len(side(fw[0], -1)) != 1:
                break
            cur = fw[0]
            chain.append(cur)
        first, last = m.groups[chain[0][0]][chain[0][1]], m.groups[chain[-1][0]][chain[-1][1]]
        lo, hi = first.s - first.w / 2, last.s + last.w / 2
        cuts = sorted({lo, hi, *(h for h in heights if lo + 1e-6 < h < hi - 1e-6)})
        cuts = [c for i, c in enumerate(cuts) if i == 0 or c - cuts[i - 1] > 1e-3]  # attach heights 1µm apart: one
        filled = [cuts[0]]
        for c in cuts[1:]:
            gap = c - filled[-1]
            pieces = max(1, math.ceil(gap / spacing - 1e-9))
            filled += [filled[-1] + gap * (i + 1) / pieces for i in range(pieces)]
        groups = [m.groups[k][i] for k, i in chain]
        nodes = [_node_at(frame, m, chain, groups, h) for h in filled]
        for (h0, n0), (h1, n1) in zip(zip(filled, nodes), zip(filled[1:], nodes[1:])):
            _beam(frame, m, groups, h0, h1, n0, n1)
        ends[chain[0]] = nodes[0]
        ends[chain[-1]] = (nodes[0], nodes[-1])[1]
        m.chains.append((chain, filled, nodes))
    for chain, _, nodes in m.chains:  # chains that meet: a rigid arm across their shared plane
        for fwd in side(chain[-1], +1):
            nxt = next(c for c in m.chains if c[0][0] == fwd)
            frame.ties.append(Tie(nodes[-1], nxt[2][0], arm=True, tag=("meet", m.name)))
    return m


def _node_at(frame: Frame, m: Member, chain: list, groups: list, h: float) -> int:
    """A node on a chain's centroid line at height `h` along the axis: the centroid of the station whose interval
    holds it, moved along the axis to `h`."""
    g = min(groups, key=lambda g: 0.0 if abs(h - g.s) <= g.w / 2 + 1e-9 else abs(h - g.s))
    c = np.asarray(g.section.centre, float) + (h - g.s) * m.axis
    k = frame.node(c)
    m.nodes[(chain[0], round(h, 9))] = k
    return k


def _beam(frame: Frame, m: Member, groups: list, h0: float, h1: float, n0: int, n1: int) -> None:
    """A beam from height `h0` to `h1` along a chain, its compliance integrated over the stations it spans."""
    flex = np.zeros(4)
    spanned = []
    for g in groups:
        part = max(0.0, min(h1, g.s + g.w / 2) - max(h0, g.s - g.w / 2))
        if part > 0:
            sec = g.section
            flex += part / np.array((sec.area_eff, sec.i1_eff, sec.i2_eff, sec.j))
            spanned.append(g)
    L = h1 - h0
    A, I1, I2, J = L / flex
    first = spanned[0].section
    beam = Beam(n0, n1, m.e, m.g, A, I1, I2, J, KAPPA.value * A, KAPPA.value * A, first.e1, tag=(m.name, h0, h1))
    frame.beams.append(beam)
    m.beams.append(MemberBeam(beam, spanned, h0, h1))


def member_modulus(data, part, profile, axis, built: Built) -> float:
    """A member's E (MPa): a printed material's in-plane E, times its across-layer share when the member runs within
    45deg of the print direction (a tower printed upright); a metal's E."""
    from aicad.kernel.evaluate import placed_direction
    from aicad.process import print_direction_of
    from aicad.structure.data import Printed

    if not isinstance(data, Printed):
        return data.e.value
    d = np.asarray(placed_direction(built, print_direction_of(part, profile).value), float)
    d /= np.linalg.norm(d)
    across = abs(float(d @ axis)) >= math.cos(math.radians(45))
    return data.e.value * (data.e_ratio.value if across else 1.0)


def section_reduction(part, profile, data) -> tuple[float, float]:
    """`(walls_t, phi)`: a printed part's walls (`[fdm] walls` x the nozzle) and its core's stiffness share
    (`[fdm] infill` on the ASA curve); a metal's (0, 1): solid."""
    from aicad.process import process_of
    from aicad.structure.data import Printed

    if not isinstance(data, Printed) or process_of(part, profile).value != "fdm":
        return 0.0, 1.0
    return profile.walls * profile.nozzle.value, core_stiffness(profile.infill).value
