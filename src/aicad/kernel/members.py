"""A part on a load path as frame members (E1 spec §3): sliced at stations along one of its body's axes (the
one nearest the line between its farthest attach points), each station's regions grouped (the pieces a hole splits
off over one station or a run of them, between one region before and one after, no longer than they are deep, join
as one composite section a station: `sections.composite`), regions of neighbouring stations that overlap linked,
chains of single links between junctions (a leg, a plate, a tongue) made beams whose compliance is integrated over
the stations they span (1/EI, 1/EA, 1/GJ averaged over the length: "its stiffness is integrated"), nodes at
junctions, chain ends, the stations nearest each attach point and every span/n. A portal's two legs are two chains
meeting at its plate: its sway is the frame's, not a composite section's."""
import math
from dataclasses import dataclass, field

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Vec
from OCP.GProp import GProp_GProps

from aicad.analysis.kernel.backbone_reader import facet
from aicad.core.part import source_of
from aicad.kernel.evaluate import Built, placed_direction
from aicad.kernel.faces import faces_of
from aicad.structure.kernel.sections_solved import slice_regions, stations
from aicad.kernel.units import uname
from aicad.structure.data import KAPPA, NU, core_stiffness
from aicad.structure.frame import Beam, BeamFrame, Tie
from aicad.structure.sections import about, composite, overlaps, principal

SPAN_NODES = 10  # about this many nodes along a chain (spec: about 10 stations)
LEVEL = 2e-3  # mm: a node this near a point's height along the axis is at it (attach heights within 1µm merge; tolerance)


def own_axes(b: Built) -> list[np.ndarray]:
    """The part's own x, y and z, as placed (world)."""
    out = []
    for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        w = gp_Vec(*v) if b.placement is None else gp_Vec(*v).Transformed(b.placement)
        out.append(np.array((w.X(), w.Y(), w.Z())))
    return out


SQUARE = math.cos(math.radians(5))  # a face within 5deg of an axis lies along it: a moulding's draft is under this


def body_axes(b: Built) -> list[np.ndarray]:
    """The three square axes a part's body runs along (world), however it was drawn: the frame most of its flat and
    round skin lies square to or along; its own x, y and z unless another holds more of it (a brace drawn at 30deg)."""
    own = own_axes(b)
    skin = []  # (a flat face's normal or a round one's axis, its area)
    for face in faces_of(b.shape):
        surf = BRepAdaptor_Surface(face)
        if surf.GetType() not in (GeomAbs_Plane, GeomAbs_Cylinder):
            continue
        way = (surf.Plane() if surf.GetType() == GeomAbs_Plane else surf.Cylinder()).Axis().Direction()
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        skin.append((np.array((way.X(), way.Y(), way.Z())), abs(props.Mass())))
    if not skin:
        return own
    ways, areas = np.array([w for w, _ in skin]), np.array([a for _, a in skin])

    def held(frame) -> float:
        return float(areas[np.abs(ways @ np.array(frame).T).max(axis=1) > SQUARE].sum())

    best, most = own, held(own)
    if most > areas.sum() * (1 - 1e-9):
        return own
    order = np.argsort(-areas, kind="stable")
    alike = np.abs(ways[order] @ ways[order].T) > 1 - 1e-9
    alone = ways[order][alike.argmax(axis=1) == np.arange(len(order))]  # each direction once, the largest face's first
    for i, u in enumerate(alone):
        # its second axis: another face's direction square to it, else the one of the part's own nearest square to it
        square = [w for w in alone[i + 1:][np.abs(alone[i + 1:] @ u) < 1e-6]]
        for w in square or [min(own, key=lambda a: abs(float(a @ u)))]:
            w = w - float(w @ u) * u
            w = w / np.linalg.norm(w)
            frame = [u, w, np.cross(u, w)]
            if held(frame) > most * (1 + 1e-6):
                best, most = frame, held(frame)
    return best


def member_axis(b: Built, points) -> np.ndarray:
    """The axis a part is sliced along: of its body's three (`body_axes`), the one nearest the line between its two
    farthest attach points (its own z for fewer than two)."""
    pts = [np.asarray(p, float) for p in points]
    if len(pts) < 2:
        return own_axes(b)[2]
    d = max(((q - p) for p in pts for q in pts), key=np.linalg.norm)
    if np.linalg.norm(d) < 1e-6:
        return own_axes(b)[2]
    axis = max(body_axes(b), key=lambda a: abs(float(a @ d)))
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
    along the member's axis; `ends`, the groups whose stations hold each end (two where an end lies on the boundary
    between them, whatever the overlap's rounding): a beam's moment peaks at its ends, where they are read."""

    beam: Beam
    groups: list
    h0: float = 0.0
    h1: float = 0.0
    ends: tuple = ((), ())


@dataclass
class PathMember:
    """A path part made frame members: `name`, `built`, `axis`, `e` and `g` (MPa), its `groups` (per station, its
    `Group`s), `nodes` ((chain's first group key, height) -> frame node), `beams` (`MemberBeam`s), `slices` (how many
    stations it cut), `chains` (per chain: its group keys, its node heights, its nodes), `torsion` (R3: how its
    regions' J was found, in words, `torsion_words`; "" for a catalog section, whose J its record names)."""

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
    torsion: str = ""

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

    def nearest(self, frame: BeamFrame, p) -> int:
        """The member node nearest the point `p` at its own height along the axis (a point in a plate above a leg is
        the plate's; a lap's patch corner its ply's at that station), else the nearest of all."""
        p = np.asarray(p, float)
        h = float(p @ self.axis)
        level = [k for (_, hk), k in self.nodes.items() if abs(hk - h) <= LEVEL]
        return min(level or self.nodes.values(), key=lambda k: float(np.linalg.norm(np.subtract(frame.nodes[k], p))))

    def attach(self, frame: BeamFrame, p, tag=None) -> int:
        """A frame node at `p`, held to the nearest member node by a rigid arm (the node itself when it is there)."""
        n0 = self.nearest(frame, p)
        if float(np.linalg.norm(np.subtract(frame.nodes[n0], p))) < 1e-6:
            return n0
        k = frame.node(p)
        frame.ties.append(Tie(n0, k, arm=True, tag=tag or ("arm", self.name)))
        return k


def _keyed(raw: list, k: int, axis) -> list:
    """Station `k`'s regions, those that overlap one and the same region before it and one and the same after it (a
    member a hole splits for one station) joined into one composite section."""
    prev, nxt = raw[k - 1][2], raw[k + 1][2]
    keyed: dict = {}
    for r in raw[k][2]:
        key = (tuple(i for i, q in enumerate(prev) if overlaps(r, q, axis)),
               tuple(i for i, q in enumerate(nxt) if overlaps(r, q, axis)))
        keyed.setdefault(key, []).append(r)
    merged = []
    for (before, after), rs in keyed.items():
        if len(rs) > 1 and len(before) == 1 and len(after) == 1:
            merged.append(composite(rs, axis))
        else:
            merged.extend(rs)
    return merged


def _split(raw: list, k: int, m: int, axis) -> bool:
    """Whether stations `k` to `m` (each of several regions) are a hole's split: every piece at k overlaps one and
    the same region before the run and nothing else there, every piece at m one and the same after it, and the run is
    no longer than those regions are deep (a window longer than that is a portal's two legs, not a hole)."""
    def single(pieces, others):
        hits = {tuple(i for i, q in enumerate(others) if overlaps(r, q, axis)) for r in pieces}
        return len(hits) == 1 and len(next(iter(hits))) == 1

    if not (single(raw[k][2], raw[k - 1][2]) and single(raw[m][2], raw[m + 1][2])):
        return False
    before = next(q for q in raw[k - 1][2] if overlaps(raw[k][2][0], q, axis))
    after = next(q for q in raw[m + 1][2] if overlaps(raw[m][2][0], q, axis))
    return sum(raw[i][1] for i in range(k, m + 1)) <= min(before.depth, after.depth) + 1e-9


def _group(raw: list, axis) -> list:
    """Each station's regions as `Group`s. A run of stations split into pieces between one region before and one
    after (a hole across the member: a catalog hole's two stations, a nut trap's rows) joined into one composite
    section a station (`_split`); otherwise each split station's pieces that share one region before and one after
    joined as one (`_keyed`). A portal's legs overlap different regions below them, so they stay two."""
    regs = [list(r) for _, _, r in raw]
    k = 1
    while k < len(raw) - 1:
        if len(raw[k][2]) < 2:
            k += 1
            continue
        m = k
        while m + 1 < len(raw) - 1 and len(raw[m + 1][2]) > 1:
            m += 1
        if len(raw[m + 1][2]) > 1:  # the run reaches the member's last station: each station keyed alone, as before
            for i in range(k, m + 1):
                regs[i] = _keyed(raw, i, axis)
        elif _split(raw, k, m, axis):
            for i in range(k, m + 1):
                regs[i] = [composite(raw[i][2], axis)]
        else:
            for i in range(k, m + 1):
                regs[i] = _keyed(raw, i, axis)
        k = m + 1
    return [[Group(s, w, r) for r in rs] for (s, w, _), rs in zip(raw, regs)]


def torsion_words(sections: list) -> str:
    """R3 (spec §2, §10.2: a solved section names its kind and its mesh): how a sliced member's regions' J was found,
    in words: how many of them the warping solve read (its solver and mesh), how many an exact rule (a plain rectangle,
    a circle, an annulus), and how many fell back to the class rule, with the first failure's words (R3 plan Decision
    7: never silent)."""
    solved = [s.j_source for s in sections if s.j_source.startswith("the warping solve")]
    failed = [s.j_source for s in sections if s.j_source.startswith("the class rule")]
    exact = len(sections) - len(solved) - len(failed)
    parts = []
    if solved:
        how = solved[0].removeprefix("the warping solve (").split(":")[0]  # "sectionproperties 3.10.2, mesh A/400"
        parts.append(f"the warping solve ({how}) at {len(solved)}")
    if exact:
        parts.append(f"an exact rule (Roark's rectangle, πd⁴/32) at {exact}")
    if failed:
        parts.append(f"{failed[0]} at 1" if len(failed) == 1 else
                     f"the class rule at {len(failed)} (the first {failed[0].removeprefix('the class rule, ')})")
    return f"J by {', '.join(parts)} of its {len(sections)} slices' regions" if parts else ""


def _cited(source) -> str:
    """A catalog value's source as its record names it: a `Source` by `structure.data.cite` and what it states, else
    the spec's own text."""
    from aicad.cards._core import Source
    from aicad.structure.data import cite

    return f"{cite(source)}: {source.where}" if isinstance(source, Source) else str(source)


def catalog_region(b: Built, sec: dict, axis, s: float):
    """R1: a bought part's catalog section at station `s` along `axis` (world) as a `StationSection`: its own x and y the
    section's axes (`ix` about x, `iy` about y), its centre on its own z axis, its outline its `w` x `h`, its J the
    spec's (kind "catalog"); `cite` names the section's source and its J's (a typical J says so)."""
    import dataclasses

    from aicad.cards._core import Source
    from aicad.structure.data import cite
    from aicad.structure.sections import make

    x, y, _ = own_axes(b)
    o = np.asarray(b.to_world((0.0, 0.0, 0.0)), float)
    c = o + (s - float(o @ axis)) * np.asarray(axis, float)
    S = sec["iy"] * np.outer(x, x) + sec["ix"] * np.outer(y, y)  # ∫xx dA = Iy, ∫yy dA = Ix
    w, h = sec["w"] / 2, sec["h"] / 2
    edge = [c + p * x + q * y for p in (-w, 0.0, w) for q in (-h, 0.0, h) if (p, q) != (0.0, 0.0)]
    src = sec.get("source")
    how = (f"the maker's catalogue section: {cite(src)}" if isinstance(src, Source) and src.kind == "maker" else
           f"its catalogue section: {cite(src)}" if isinstance(src, Source) else f"its section: {src}")
    return dataclasses.replace(make(sec["area"], c, axis, S, "catalog", sec["j"], sec["area"], S, edge, 0),
                               cite=(how, _cited(sec.get("j_source"))))


def build_member(frame: BeamFrame, b: Built, e: float, attach, *, walls_t: float = 0.0, phi: float = 1.0,
                 axis=None, n: int = SPAN_NODES, g: float | None = None, strength: bool = False) -> PathMember:
    """`b` (a placed child) as frame members in `frame`: slice it (`walls_t` of walls over a core of stiffness share
    `phi`), group, link, chain. Each chain covers its stations' extent (to the part's faces at its ends); its nodes
    lie on its centroid line at its ends, at each attach point's height along it and about every span/n between;
    each beam integrates the compliance of the stations it spans; chains that meet (a leg on its plate) are held
    together by a rigid arm across their shared plane. `e` the modulus (MPa); `attach` the world points joints, loads
    and supports attach at. `strength` (holds', R3): a catalogue extrusion's J is its torsion band's conservative end
    (`ExtrusionSpec.strength_j`), not the J tip_ok bands."""
    axis = member_axis(b, attach) if axis is None else np.asarray(axis, float)
    m = PathMember(uname(b) or b.part.path, b, axis, e, g if g is not None else e / (2 * (1 + NU.value)))
    # the class's, not the part's: a plain part's __getattr__ would record it and read its caller per member
    catalog = getattr(type(b.part), "catalog_section", None)
    if catalog is not None:  # R1: a bought extrusion is its catalog section: a slice would read its bore as closed
        axis = own_axes(b)[2] * (1.0 if float(own_axes(b)[2] @ axis) >= 0 else -1.0)
        m.axis = axis
        sec = catalog(b.part)
        least = getattr(getattr(b.part, "spec", None), "strength_j", None) if strength else None
        least = least() if callable(least) else None
        if least is not None:
            sec = {**sec, "j": least.value, "j_source": least.source}
        raw = [(s, w, [catalog_region(b, sec, axis, s)]) for s, w in stations(b.shape, axis, n)]
    else:
        raw = [(s, w, slice_regions(b.shape, axis, s, walls_t, phi, m.name, source_of(b.part)))
               for s, w in stations(b.shape, axis, n)]
        m.torsion = torsion_words([sec for _, _, regions in raw for sec in regions])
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
        m.chains.append((chain, filled, nodes))
    for chain, _, nodes in m.chains:  # chains that meet: a rigid arm across their shared plane
        for fwd in side(chain[-1], +1):
            nxt = next(c for c in m.chains if c[0][0] == fwd)
            frame.ties.append(Tie(nodes[-1], nxt[2][0], arm=True, tag=("meet", m.name)))
    return m


def _node_at(frame: BeamFrame, m: PathMember, chain: list, groups: list, h: float) -> int:
    """A node on a chain's centroid line at height `h` along the axis: the centroid of the station whose interval
    holds it, moved along the axis to `h`."""
    g = min(groups, key=lambda g: 0.0 if abs(h - g.s) <= g.w / 2 + 1e-9 else abs(h - g.s))
    c = np.asarray(g.section.centre, float) + (h - g.s) * m.axis
    k = frame.node(c)
    m.nodes[(chain[0], round(h, 9))] = k
    return k


def _beam(frame: BeamFrame, m: PathMember, groups: list, h0: float, h1: float, n0: int, n1: int) -> None:
    """A beam from height `h0` to `h1` along a chain, its compliance integrated over the stations it spans, each
    station's second moments taken about the beam's own y and z (at a step the principal axes may turn: a foot's are
    not its post's). The beam's y is the first station's e1, unless the stations' summed second moments turn it."""
    spanned = []
    for g in groups:
        part = max(0.0, min(h1, g.s + g.w / 2) - max(h0, g.s - g.w / 2))
        if part > 0:
            spanned.append((part, g))
    axis = np.asarray(m.axis, float)
    y = np.asarray(spanned[0][1].section.e1, float)
    total = sum(part * np.asarray(g.section.S_eff, float) for part, g in spanned)
    i1, i2, e1, _ = principal(total, axis)
    if i1 - i2 > 1e-9 * max(i1, 1e-300) and abs(about(total, axis, y) - i1) > 1e-6 * i1:
        y = np.asarray(e1, float)
    z = np.cross(axis, y)
    flex = np.zeros(4)
    for part, g in spanned:
        sec = g.section
        flex += part / np.array((sec.area_eff, about(sec.S_eff, axis, y), about(sec.S_eff, axis, z), sec.j))
    L = h1 - h0
    A, I1, I2, J = L / flex
    beam = Beam(n0, n1, m.e, m.g, A, I1, I2, J, KAPPA.value * A, KAPPA.value * A, tuple(y), tag=(m.name, h0, h1))
    frame.beams.append(beam)

    def holding(h):  # within 1µm of a station's interval (tolerance): an end on a boundary is both stations'
        return tuple(g for g in groups if g.s - g.w / 2 - 1e-3 <= h <= g.s + g.w / 2 + 1e-3)

    m.beams.append(MemberBeam(beam, [g for _, g in spanned], h0, h1, (holding(h0), holding(h1))))


def member_modulus(data, part, profile, axis, built: Built) -> float:
    """A member's E (MPa): its `modulus` facet (analysis layer §2.8, `backbone_reader.facet`: its material's E in
    `data` unless an analysis this run solves it), a printed material's in-plane E times its across-layer share when
    the member runs within 45deg of the print direction (a tower printed upright)."""
    from aicad.process import print_direction_of
    from aicad.structure.data import Printed

    e = facet(part, "modulus", profile=profile)[0]
    if not isinstance(data, Printed):
        return e
    d = np.asarray(placed_direction(built, print_direction_of(part, profile).value), float)
    d /= np.linalg.norm(d)
    across = abs(float(d @ axis)) >= math.cos(math.radians(45))
    return e * (data.e_ratio.value if across else 1.0)


def section_reduction(part, profile, data) -> tuple[float, float]:
    """`(walls_t, phi)`: an extruded print's (`aicad.process.Process.extruded`: FDM's) walls (`[fdm] walls` x the
    nozzle) and its core's stiffness share (`[fdm] infill` on the ASA curve); a metal's (0, 1): solid."""
    from aicad.process import printer_settings, process_of, processes
    from aicad.structure.data import Printed

    if not isinstance(data, Printed) or not processes()[process_of(part, profile).value].extruded:
        return 0.0, 1.0
    fdm = printer_settings(profile)
    return fdm.walls * fdm.nozzle.value, core_stiffness(fdm.infill).value
