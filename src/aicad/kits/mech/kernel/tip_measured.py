"""`tip_ok` measured (R2 spec §4): the structural loop between the tool's tip and the work, found in the connection
graph; its pieces (sliced members, bought blocks as rigid bodies, the catalogue's springs, joints with their bands);
its poses; its solves, one reduction for the whole check and a Cholesky per pose and band end.

**The loop.** The parts on some connection path between the tip's part and the work's: the blocks of the connection
graph (biconnected components) on the block-cut tree's path between them. A link is a screw group, a press fit, a
sliding joint, a guide (a carriage on its rail) or a `joint()` between parts that touch; a contact alone is not (the
check is linear, and a contact opens under one of a load's signs), nor a `joint()` across a gap. A ball-screw pair's
drive train (its screw, nut, supports, coupler and motor) is one link, its drive spring, between the parts its nut and
its fixed support are screwed to. Cables, clips, belts, drag chains and feet are never on it.

**Its pieces.** A machined or printed part is sliced into members (E1's `build_member`), all poses' attach points
among its stations; a bought block (a carriage, a nut, a support, a coupler, a motor, a spindle's body), a stubby part
(shorter than twice its section's depth) and the work are rigid bodies, one node with arms to where they join; a
rail goes into the part it is screwed to and a carriage into its plate, so a guide spring joins those two; the cutter
is a spring at its tip and the spindle's nose (when stated) a spring at its nut; a screw group is a joint whose
rotations are a spring with its band (`structure.joint_springs`), its translations tied. R3 (spec §1): a member R2
would band as a plate that passes the plate gate is a Ritz superelement instead (`kernel.plates`), not sliced: one
`frame.Super` over its attach points, its band its patches' two couplings (`plate_ks`); one that fails keeps R2's
band, saying why.

**Poses.** Each pose moves the parts its slides carry; the members and every tie between two parts that move together
are the same at every pose, so the frame is reduced once (`structure.frame.Linear`), and each pose re-places only its
springs (the guides at the carriages' places on their beds, the drives at their nuts' distances) and the work's load
point. Each band end (stiff, centre, soft; and the rigid and pinned outer bounds) is one Cholesky a pose, its three
directions back-substitutions.

Working units N, mm, N·mm."""
import dataclasses
import math
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from aicad.checks import FAIL, Input
from aicad.structure import joint_springs as js
from aicad.structure import member_bands as mb
from aicad.structure import springs as sp
from aicad.structure.frame import REF_FORCE, REF_MOMENT, Beam, BeamFrame, Linear, Spring, Tie
from aicad.traits import has
from aicad.core.part_fields import optional

ENDS = ("stiff", "centre", "soft")
BOUNDS = ("rigid", "pinned")
TOUCH = 0.05  # mm: a `joint()`'s parts this near are touching (a collet's cutter in its spindle's nose overlaps)
STUBBY = 2.0  # a part shorter than this times its section's depth is a block, rigid (E1's STUBBY)
RIGID = (REF_FORCE, REF_FORCE, REF_FORCE, REF_MOMENT, REF_MOMENT, REF_MOMENT)  # a band's "rigid" as a spring
SLID = (0.0, REF_FORCE, REF_FORCE, 0.0, REF_MOMENT, REF_MOMENT)  # a sliding joint: free along and about its rod
SPREAD = 0.01  # R3: a plate's two couplings differing by over this (`PlateMember.spread`) make its term uncertain


def _um(x: float) -> str:
    return f"{x * 1000:.3g}µm"


def along_words(label: str) -> str:
    """A load's direction in words: "along x", or a vector load's own "along it" (fix-D-rereview m5: "along along
    it")."""
    return label if label.startswith("along ") else f"along {label}"


# --- the loop --------------------------------------------------------------------------------------------------------


def _kind(part) -> str:
    """What a loop part is: "carriage", "rail", "drive" (a drive train's), "tool" (an end mill), "block" (a bought
    block: rigid), "skip" (never on the loop) or "member"."""
    from aicad.cables.kernel.solve import is_wiring

    if is_wiring(part) or has(part, "clip") or has(part, "belt") or has(part, "cable-carrier", "foot"):
        return "skip"
    if has(part, "carriage"):
        return "carriage"
    if has(part, "rail"):
        return "rail"
    if has(part, "cutter"):
        return "tool"
    if has(part, "drive"):
        return "drive"
    if has(part, "section"):  # its catalogue section, a member however it is bought (a guide rod is a span its
        # sliding joints load where the carriage stands: R2 fix D)
        return "member"
    if has(part, "tool-holder") or part.kind == "tool" or getattr(part, "process", None) == "none":
        return "block"
    return "member"


def _touching(node, a: str, b: str) -> bool:
    """Whether two children's bodies touch or overlap (within `TOUCH`)."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    sa, sb = node.children[a].shape, node.children[b].shape
    d = BRepExtrema_DistShapeShape(sa, sb)
    return d.IsDone() and d.NbSolution() > 0 and d.Value() <= TOUCH


@dataclass
class Drive:
    """A ball-screw pair's drive on the loop: its holders (`a` the fixed support's part, `b` the nut's), its
    units, the pair."""

    pair: object
    a: str
    b: str
    nut: str
    screw: str
    fixed: list
    units: tuple
    holding_given: bool = False


def _drives(node, g, kinds: dict) -> list[Drive]:
    """Each ball-screw pair whose nut and fixed support are screwed to parts (their holders), as a `Drive`."""
    from aicad.kernel.loads import units_of
    from aicad.kits.mech.kernel.spring_measured import pairs_under

    out = []
    for pair in pairs_under(node.part):
        if pair._nut_part is None or pair._screw_part is None:
            continue
        nut, screw = units_of(node, pair._nut_part), units_of(node, pair._screw_part)
        fixed = [u for s in pair.supports if has(s, "screw-support") and s.spec.style == "fixed"
                 for u in units_of(node, s)]
        if len(nut) != 1 or len(screw) != 1 or not fixed:
            continue
        others = [u for s in pair.supports for u in units_of(node, s)]
        coupler = units_of(node, pair.coupler) if pair.coupler is not None else []
        motors = [nb for c in coupler for nb in g.neighbours(c) if kinds.get(nb) == "drive" and nb not in others
                  and nb not in screw]
        train = {nut[0], screw[0], *others, *coupler, *motors}

        def holder(unit):
            near = [nb for nb in g.neighbours(unit) if nb not in train and kinds.get(nb) in ("member", "block")
                    and g.link(unit, nb).screws]
            return near[0] if len(near) == 1 else None

        a, b = holder(fixed[0]), holder(nut[0])
        if a is not None and b is not None and a != b:
            out.append(Drive(pair, a, b, nut[0], screw[0], fixed, tuple(train)))
    return out


def _holder_of(g, unit: str, kinds: dict) -> str | None:
    """The part a carriage or a rail is screwed to (its plate, its bed); a rail on T-nuts, the extrusion they sit in
    (spec §2: a rail on T-nuts, rigid within the band)."""
    near = [nb for nb in g.neighbours(unit) if kinds.get(nb) in ("member", "block") and g.link(unit, nb).screws]
    if len(near) == 1:
        return near[0]
    if near and all(has(g.kids[nb].part, "slot-nut") for nb in near):
        held = {m for nb in near for m in g.neighbours(nb) if m != unit and kinds.get(m) == "member"
                and g.link(nb, m).jointed is not None}
        return next(iter(held)) if len(held) == 1 else None
    return None


def loop_graph(node, g) -> tuple[dict, dict, list, list]:
    """`(adjacency, kinds, drives, guides)`: the loop's graph over the parts that may be on it, each edge a link
    (spec §4 "What is a link"), a drive between its holders, a guide between a rail's holder and its carriage's."""
    from aicad.kernel.connections import SLOT_HOLD

    kinds = {n: _kind(k.part) for n, k in g.kids.items()}
    drives = _drives(node, g, kinds)
    in_train = {u for d in drives for u in d.units}
    adj: dict = {n: set() for n, kind in kinds.items() if kind != "skip" and n not in in_train}
    guides = []
    for a in list(adj):
        for b in g.neighbours(a):
            if b not in adj or b <= a:
                continue
            link = g.link(a, b)
            pair = {kinds[a], kinds[b]}
            if pair == {"carriage", "rail"}:
                if link.contacts:
                    adj[a].add(b)
                    adj[b].add(a)
                    car, rail = (a, b) if kinds[a] == "carriage" else (b, a)
                    guides.append((car, rail))
                continue
            if link.screws or link.touch is not None or link.slides or (link.jointed is not None and (
                    link.jointed.how == SLOT_HOLD[0] or _touching(node, a, b))):  # a T-nut in its slot is held
                adj[a].add(b)
                adj[b].add(a)
    for d in drives:
        adj[d.a].add(d.b)
        adj[d.b].add(d.a)
    return adj, kinds, drives, guides


def _belted(node, loop: set, slides=(), moving=()) -> tuple | None:
    """`(belt, unit)`: an open belt clamped to a part one of the check's `slides` carries (it drives that slide), or,
    with no slides named, to a part on the loop that `moving` says moves along an undriven slide (`_undriven`); else
    None. A belt clamped to the frame of a screw-driven loop drives none of its slides (fix-D-rereview m6: any belt
    clamped to any part on the loop refused it)."""
    from aicad.kits.mech.kernel.covers_measured import _carried
    from aicad.kernel.loads import units_of

    for name, child in sorted(node.children.items()):
        if has(child.part, "belt") and child.part.ends:
            for port in child.part.ends:
                for unit in units_of(node, port.owner):
                    if (any(_carried(node.children[unit].part, s, node.part) for s in slides) if slides else
                            unit in loop and unit in moving):
                        return name, unit
    return None


def _undriven(adj: dict, loop: set, guides: list, link) -> set:
    """The loop's parts that move against one another along a slide no drive spans (`_belted`'s `moving` when the
    check names no slide): every part of the loop when the loop, its sliding joints' and guides' edges taken out
    (`link(a, b).slides` with no screws; each carriage on its rail) and its drives' kept, falls apart; else none. R2
    fix H1 (the final review's I1): taken by role, so a carriage pulled by a belt is found wherever the belt is clamped
    (the plotter's LM8UU pressed into a printed carriage: it was named carriages on rails, their plates and the
    bearing's side, so its carriage was not, and the check failed "a mechanism: carriage moves freely" with no word of
    the belt; a fixed belt clamped to the frame, its motor riding the carriage, alike); a screw-driven loop, its
    drives spanning its slides, holds together, so a belt clamped to its frame drives none of them (fix-D-rereview
    m6)."""
    cut = {frozenset(p) for p in guides} | {frozenset((a, b)) for a in loop for b in adj[a] if a < b and b in loop
                                             and link(a, b).slides and not link(a, b).screws}
    held = {a: {b for b in adj[a] if b in loop and frozenset((a, b)) not in cut} for a in loop}
    start = next(iter(sorted(loop)), None)
    return set() if start is None or _reached(held, start) | {start} == set(loop) else set(loop)


def blocks_between(adj: dict, s: str, t: str) -> set:
    """The vertices of the blocks (biconnected components) on the block-cut tree's path between `s` and `t`: every
    vertex on some simple path between them. Empty when they are not connected."""
    index, low, stack, blocks, counter = {}, {}, [], [], [0]

    def strong(root):
        work = [(root, None, iter(sorted(adj[root])))]
        index[root] = low[root] = counter[0]
        counter[0] += 1
        while work:
            v, parent, it = work[-1]
            advanced = False
            for w in it:
                if w == parent:
                    continue
                if w not in index:
                    stack.append((v, w))
                    index[w] = low[w] = counter[0]
                    counter[0] += 1
                    work.append((w, v, iter(sorted(adj[w]))))
                    advanced = True
                    break
                if index[w] < index[v]:
                    stack.append((v, w))
                    low[v] = min(low[v], index[w])
            if advanced:
                continue
            work.pop()
            if parent is not None:
                low[parent] = min(low[parent], low[v])
                if low[v] >= index[parent]:
                    block = set()
                    while stack:
                        e = stack.pop()
                        block |= set(e)
                        if e == (parent, v):
                            break
                    blocks.append(block)

    if s not in adj or t not in adj:
        return set()
    strong(s)
    if t not in index:
        return set()
    tree: dict = {}
    for i, block in enumerate(blocks):
        for v in block:
            tree.setdefault(("V", v), set()).add(("B", i))
            tree.setdefault(("B", i), set()).add(("V", v))
    prev, queue = {("V", s): None}, deque([("V", s)])
    while queue:
        cur = queue.popleft()
        if cur == ("V", t):
            break
        for nb in tree.get(cur, ()):
            if nb not in prev:
                prev[nb] = cur
                queue.append(nb)
    if ("V", t) not in prev:
        return set()
    out, cur = set(), ("V", t)
    while cur is not None:
        if cur[0] == "B":
            out |= blocks[cur[1]]
        cur = prev[cur]
    return out | {s, t}


# --- poses ------------------------------------------------------------------------------------------------------------


def _slide_vector(node, slide) -> np.ndarray:
    from aicad.checks import Shift
    from aicad.kernel.measure import _motion_trsf

    move = _motion_trsf(node, Shift(tuple(slide.vector), frame=slide.part.owner)).TranslationPart()
    return np.array((move.X(), move.Y(), move.Z()))


def poses_of(node, decl) -> list[tuple[str, dict]]:
    """`[(label, {slide: position})]`: `decl.poses`, else each slide at its two ends and its middle, a vertical one
    (its motion within 25deg of the checking assembly's z) at its lowest only (the longest overhang)."""
    if decl.poses:
        return [(label, dict(pos)) for label, pos in decl.poses]
    choices = []
    for s in decl.slides:
        v = _slide_vector(node, s)
        if abs(v[2]) > math.cos(math.radians(25)) * np.linalg.norm(v):
            choices.append([(s, s.lo if v[2] > 0 else s.hi)])
        else:
            choices.append([(s, s.lo), (s, (s.lo + s.hi) / 2), (s, s.hi)])
    out = [[]]
    for c in choices:
        out = [o + [x] for o in out for x in c]
    from aicad.checks import short_name

    return [(", ".join(f"{short_name(s.part)} {p:g}mm" for s, p in o) or "as built", dict(o)) for o in out]


def _moves(node, units: list, decl) -> tuple[dict, dict]:
    """`(carried, vectors)`: per unit the slides that carry it, per slide its world motion per mm."""
    from aicad.kits.mech.kernel.covers_measured import _carried

    vectors = {id(s): _slide_vector(node, s) for s in decl.slides}
    for _, pose in (decl.poses or ()):
        for s, _ in pose:
            vectors.setdefault(id(s), _slide_vector(node, s))
    slides = list({id(s): s for s in [*decl.slides, *(s for _, pose in (decl.poses or ()) for s, _ in pose)]}.values())
    # each slide once: a slide in several `at=` poses was counted once a pose, so a part it carries moved that many
    # times its shift (R2 fix D: a stage read at two poses put its nut 2x its travel from where it stood)
    carried = {u: [s for s in slides if _carried(node.children[u].part, s, node.part)] for u in units}
    return carried, vectors


def _shift(u: str, pose: dict, carried: dict, vectors: dict) -> np.ndarray:
    """Unit `u`'s translation at `pose` from where it is built."""
    out = np.zeros(3)
    for s in carried[u]:
        if s in pose:
            out += (pose[s] - s.at) * vectors[id(s)]
    return out


# --- the model --------------------------------------------------------------------------------------------------------


@dataclass
class Term:
    """One term of the tip's budget: `key` its name (a part, a joint, a spring), its `kind` (`springs.KINDS`), its
    `model` in words, the frame's `beams` (indices) and the pose's springs (`spring` keys) that are it."""

    key: str
    kind: str
    model: str
    beams: list = field(default_factory=list)
    band: object = None  # a member's `MemberBand`, else None
    cls: str = "member"  # what it is, for its fix and test (`structure.tip_data.FIXES`)
    uncertain: bool = False  # its band has width (or it is bounded): a straddle may turn on it
    extra_names: list = field(default_factory=list)  # a grouped term's joints
    extra_softs: list = field(default_factory=list)  # a bounded term's soft ends (N·mm/rad, EC3's pinned limit)
    short: str = ""  # its line in the ranking (the record keeps `model`)
    plate: object = None  # R3: a plate superelement's `kernel.plates.PlateMember` (its band its couplings' Ks)


@dataclass
class PoseSpring:
    """A spring at a pose: its frame nodes `i`, `j`, rows, its `band` (`springs.Band`), the term it belongs to,
    `joint` (True: a joint's rotations: rigid and pinned as the outer bounds), and its `extra` (a drive's or a
    guide's own reading)."""

    i: int
    j: int
    rows: tuple
    band: object
    term: str
    joint: bool = False
    extra: dict = field(default_factory=dict)


@dataclass
class Loop:
    """A tip check's model: its `frame` (members and ties, the built pose), `fixed` (the work held), `linear` (its
    reduction), `terms` by key, the `poses` ((label, {slide: mm})), per pose its `springs` (`PoseSpring`), its
    nodes' places (`at`: node -> point, the moved parts' nodes) and the work's load node; the `tip` node; `units` on
    the loop; what is `rigid` (named blocks) and `omitted` (what has no data: (what, why))."""

    frame: BeamFrame
    fixed: dict
    linear: Linear
    terms: dict
    poses: list
    springs: list
    at: list
    work_nodes: list
    tip: int
    units: list
    rigid: list
    omitted: list
    axis: np.ndarray
    drives: list = field(default_factory=list)
    inputs: list = field(default_factory=list)  # the record's lines about the loop itself
    drive_axes: dict = field(default_factory=dict)  # a drive's screw -> its axis
    guide_rows: dict = field(default_factory=dict)  # a guide group's term -> (its preload class, its rows)
    reduced: dict = field(default_factory=dict)  # the members' reductions by their terms' ends (`solve_pose`)
    owner: dict = field(default_factory=dict)  # a frame node -> the unit it belongs to (`_owners`)
    tip_unit: str = ""
    tip_holder: str = ""
    tip_point: np.ndarray | None = None
    is_tool: bool = False  # the tip is a cutter's (its load line names the cut's peak)
    plates: list = field(default_factory=list)  # R3: (term key, `PlateMember`) in `frame.supers`' order
    work_unit: str = ""
    masses: dict = field(default_factory=dict)  # R3: a part's (kg, centre as built, inertia kg·mm²), the first mode's


class LoopError(Exception):
    """A loop that cannot be built: `code` and `message` (`bad-load`, `bad-check-args`)."""

    def __init__(self, message: str, code: str = "bad-load"):
        super().__init__(message)
        self.message, self.code = message, code


def _finite(k) -> tuple:
    """A band's stiffness as a spring takes it: rigid (`math.inf`) as `RIGID`."""
    return tuple(RIGID[d] if v == math.inf else float(v) for d, v in enumerate(k))


def _stubby(b) -> bool:
    """Whether a placed child is a block, neither a beam nor a plate: its longest extent under `STUBBY` times its mean
    slab, its volume over the area of its two largest extents, in its own axes (a boss, a nut's block). A plate with a
    boss or a cradle is its plate on average, never its bounding box (R2 fix D, T6 I2: the spindle's mount, 93 x 150 x
    165mm round a 12mm plate, was taken rigid by its box; every plate-like member is banded, Decision 5); a turned
    part reads as built. Its bores filled (`_bored`, fix-D-rereview m2): a bore reads as no thinness, so a nut's block
    30 x 30 x 40 with a Ø20 bore (its slab 19.5mm hollow) or a pillow block stays a block, and a drilled plate's
    holes leave it its thickness. A pocket's flat walls are walls: a pocketed block is sliced (a give priced, not
    none)."""
    from aicad.kernel.faces import bounds, volume

    shape = b.local_body.shape if getattr(b, "local_body", None) is not None else b.shape
    lo = bounds(shape)
    dims = sorted((lo[3] - lo[0], lo[4] - lo[1], lo[5] - lo[2]))
    face = dims[1] * dims[2]
    filled = min(volume(shape) + _bored(shape), dims[0] * face)
    return face > 0 and dims[2] < STUBBY * filled / face


def _bored(shape) -> float:
    """The volume of a shape's bores (mm³): every cylindrical face whose material lies outside it (a hole, through or
    blind, a counterbore, an internal corner's radius), its sector r²·Δθ/2 over its length along the axis. Crossing
    bores count their meeting twice (`_stubby` caps the filled solid at its box)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.BRepTools import BRepTools
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.gp import gp_Pnt, gp_Vec

    from aicad.kernel.faces import faces_of

    out = 0.0
    for f in faces_of(shape):
        surface = BRepAdaptor_Surface(f)
        if surface.GetType() != GeomAbs_Cylinder:
            continue
        u0, u1, v0, v1 = BRepTools.UVBounds_s(f)
        p, n = gp_Pnt(), gp_Vec()
        BRepGProp_Face(f).Normal((u0 + u1) / 2, (v0 + v1) / 2, p, n)  # the material's outward normal (its orientation)
        axis = surface.Cylinder().Axis()
        o, d = axis.Location(), axis.Direction()
        w = np.array((p.X() - o.X(), p.Y() - o.Y(), p.Z() - o.Z()))
        dv = np.array((d.X(), d.Y(), d.Z()))
        radial = w - dv * float(w @ dv)
        if float(radial @ np.array((n.X(), n.Y(), n.Z()))) < 0:  # pointing at the axis: a bore
            out += surface.Cylinder().Radius() ** 2 * abs(u1 - u0) / 2 * abs(v1 - v0)
    return out


def _unit(node, part) -> str:
    from aicad.kernel.loads import units_of

    units = units_of(node, part)
    if len(units) != 1:
        raise LoopError(f"tip_ok: {getattr(part, 'path', part)} is {len(units)} parts here, not one: name one",
                        "bad-check-args")
    return units[0]


def _torques(declared) -> dict:
    """The torque each screw group's holes were stated at (`screw_fits(..., torque=)` in the same checks()): by the
    id of its through Holes."""
    out = {}
    for d in declared:
        if type(d).__name__ == "ScrewFits" and getattr(d, "torque", None) is not None:
            out[id(d.through)] = d.torque.value
    return out


def _rider(node, t) -> tuple[str, str]:
    """`(held, placed)`: a sliding joint's side whose contact rides with it, held at its built point, and the side
    re-placed at each pose (fix-D-rereview I1: by role, never by name: the side whose name sorted first was held, so a
    carriage named after its rods loaded each rod at its built station). The held side is the linear bearing's, else
    the part that is not a `Rod`, else the one shorter along the joint's axis (the bore's, not the rod's)."""
    from aicad.kernel.faces import bounds

    if t.bearing in (t.a, t.b):
        return (t.a, t.b) if t.bearing == t.a else (t.b, t.a)
    rods = [has(node.children[x].part, "rod") for x in (t.a, t.b)]
    if rods[0] != rods[1]:
        return (t.b, t.a) if rods[0] else (t.a, t.b)
    axis = np.asarray(t.axis, float)

    def length(x):  # its extent along the axis, over its bounding box's corners
        lo = bounds(node.children[x].shape)
        ends = [float(np.dot((cx, cy, cz), axis)) for cx in (lo[0], lo[3]) for cy in (lo[1], lo[4])
                for cz in (lo[2], lo[5])]
        return max(ends) - min(ends)

    return (t.a, t.b) if length(t.a) <= length(t.b) else (t.b, t.a)


def _reads(node, decl, profile) -> tuple[tuple, tuple]:
    """`(key, kept)`: exactly what a loop's geometry reads (`_shape`): the checking node, the profile (its materials),
    the tip's port, the work, the slides and the poses, by identity; `kept` holds them, so no id is reused while the
    run keeps the loop. The load, its peak, the torques and the stated `torque` are the check's own (`_bind`)."""
    poses = tuple((label, tuple((id(sl), float(mm)) for sl, mm in pose)) for label, pose in (decl.poses or ()))
    kept = (node, profile, decl.tip, decl.work, *decl.slides, *(sl for _, pose in (decl.poses or ()) for sl, _ in pose))
    return (id(node), id(profile), id(decl.tip), id(decl.work), tuple(id(sl) for sl in decl.slides), poses), kept


def build_loop(node, decl, profile, declared=()) -> Loop:
    """The tip check's model (the module's docstring): its geometry (`_shape`: the members sliced, the frame reduced,
    the springs placed) once per run for the checks that read the same (R2 fix D2, m7: the router's wood and aluminium
    checks built one loop twice, about 7s), never across checking nodes or what they name (`_reads`); its springs'
    bands at the check's own load, peak and torques each time (`_bind`)."""
    from aicad.check_run import memo

    store = memo("loops")  # one run's loops
    if store is None:
        return _bind(_shape(node, decl, profile), node, decl, declared)
    key, kept = _reads(node, decl, profile)
    if key not in store:
        store[key] = (_shape(node, decl, profile), kept)
    return _bind(store[key][0], node, decl, declared)


def _bind(shape: Loop, node, decl, declared) -> Loop:
    """`shape`'s loop with the check's own bands: each face-to-face joint at its torque (a `screw_fits(torque=)`
    beside it, else `torque=`), the cutter at its cut's peak, each drive at the check's force, and the load's lines;
    the frame, its reductions and placements shared (they read none of these), `shape` itself never changed."""
    torques = _torques(declared)
    terms = dict(shape.terms)
    done: dict = {}

    def bound(s: PoseSpring) -> PoseSpring:
        how = s.extra.get("bind")
        if how is None:
            return s
        if id(s) in done:
            return done[id(s)]
        if how == "joint":
            j = s.extra["joint"]
            torque = torques.get(id(j.screws[0].through), decl.torque.value if decl.torque is not None else None)
            reading = js.face_to_face(s.extra["points"], j.edge, j.screws[0].screw.d.value, torque)
            band = reading.band
            terms[s.term] = Term(s.term, band.kind, reading.model, cls="joint", uncertain=band.stiff != band.soft,
                                 short=s.term + (" (face to face: closed to zero preload, Σk·z² about its edge)"
                                                 if torque is None else f" (face to face at {torque:g}N·m)"))
            out = PoseSpring(s.i, s.j, s.rows, band, s.term, joint=True, extra={"joint": j, "reading": reading})
        elif how == "cutter":
            cutter = s.extra["own"]
            band, at_peak = _peaked(cutter, getattr(decl, "peak", ()))
            terms[s.term] = Term(s.term, cutter.kind, f"{s.term}: {cutter.model}{at_peak}", cls="cutter",
                                 uncertain=True, short=f"{s.term}: {s.extra['short']}{at_peak}")
            out = PoseSpring(s.i, s.j, s.rows, band, s.term, extra={"own": cutter})
        elif how == "nose":  # fab gaps 2026-11-08: read from its shaft at this check's force
            band = _nose_band(s.extra["spindle"], decl)
            terms[s.term] = _nose_term(s.term, band)
            out = PoseSpring(s.i, s.j, s.rows, band, s.term, extra={"spindle": s.extra["spindle"]})
        else:
            d, a_mm = s.extra["drive"], s.extra["a"]
            pair = d.pair
            band = sp.drive(pair.screw, s.extra["fixed"], pair.coupler.spec if pair.coupler is not None else None,
                            a_mm, decl.force, holding=s.extra["holding"])
            if terms[s.term] is None:  # its words at the first pose's nut
                terms[s.term] = Term(s.term, "derived", f"{s.term}: {band.model}", cls="drive", uncertain=True,
                                     short=f"{s.term}: {pair.screw.name} nut {a_mm:.0f}mm from its fixed support "
                                           f"(THK, Hiwin)")
            out = PoseSpring(s.i, s.j, s.rows, band, s.term, extra={"drive": d, "a": a_mm})
        done[id(s)] = out
        return out

    springs = [[bound(s) for s in pose] for pose in shape.springs]
    load = ([Input("load", _load_words(decl, shape.is_tool), "declared")] if getattr(decl, "peak_text", "") else []) + \
        ([Input("the cut's teeth", *decl.teeth_text)] if getattr(decl, "teeth_text", ()) else [])
    return dataclasses.replace(shape, terms=terms, springs=springs,
                               inputs=shape.inputs[:2] + load + shape.inputs[2:])


def _nose_term(key: str, band) -> Term:
    return Term(key, band.kind, band.model, cls="nose", short=band.model, uncertain=band.stiff != band.soft)


def _nose_spring(i, j, rows, band, key: str, spindle, terms: dict) -> PoseSpring:
    """The nose's spring: a given stiffness as it is; one read from the shaft left to `_bind`, which reads it at the
    check's own force (the balls' contact stiffens with load), the loop's geometry shared between checks."""
    if band.kind == "given":
        terms[key] = _nose_term(key, band)
        return PoseSpring(i, j, rows, band, key)
    terms[key] = None
    return PoseSpring(i, j, rows, None, key, extra={"bind": "nose", "spindle": spindle})


def _nose_band(spindle, decl):
    """The spindle's nose as a spring (fab gaps 2026-11-08): its `stiffness=` (given), else read from its spec's shaft
    and bearings at the check's load (`springs.nose_from_shaft`, typical, the collet apart), else None (omitted)."""
    given = getattr(spindle, "stiffness", None)
    if given is not None:
        return sp.nose(given.value)
    shaft = getattr(getattr(spindle, "spec", None), "shaft", None)
    if shaft is not None:
        return sp.nose_from_shaft(shaft, float(decl.force))
    return None


def _holder(tip_u: str, adj: dict, loop, role: dict) -> str | None:
    """What holds the tool `tip_u` on the loop: of its neighbours there, a block (the spindle it is jointed to) before
    a member, then by name (final review m11: `next` over a set followed string hashing, so a cutter linking two parts
    could be held by either, run to run); None when nothing on the loop holds it."""
    found = [nb for nb in adj[tip_u] if nb in loop and role.get(nb) in ("block", "member")]
    return min(found, key=lambda nb: (role[nb] != "block", nb), default=None)


def _shape(node, decl, profile) -> Loop:
    """A loop's geometry (`build_loop`): every band that reads the check's load, peak or torques left to `_bind`
    (None, its term's place kept, so the terms rank in the same order)."""
    from aicad.core.part import port_origin
    from aicad.kernel.connections import graph
    from aicad.kernel.evaluate import port_frame
    from aicad.kernel.frame_model import _edge, _frame_of, _group, _joint
    from aicad.kernel.members import build_member, member_axis, member_modulus, section_reduction
    from aicad.process import mechanical_of

    g = graph(node)
    adj, kinds, drives, guides = loop_graph(node, g)
    tip_u = _unit(node, port_origin(decl.tip).owner)
    work_u = _unit(node, decl.work)
    loop = blocks_between(adj, tip_u, work_u)
    slides = [*decl.slides, *(s for _, pose in (decl.poses or ()) for s, _ in pose)]
    # with no slides named: the loop's parts that can slide, by role (`_undriven`, R2 fix H1, the final review's I1)
    moving = set() if slides else _undriven(adj, loop, guides, g.link)
    belted = _belted(node, loop, slides, moving)
    if belted is not None:  # spec §4 "Errors": refused for now, naming §10 (R2 fix D, T6 I5)
        raise LoopError(f"tip_ok: {belted[1]} is driven by the belt {belted[0]}: a belt's stiffness along its slide "
                        f"is R3's (R2 spec §10: a belt-driven slide's spring from G2b's belt EA), so tip_ok can't "
                        f"read this loop yet: drive the slide with a ball screw (mech.BallScrewPair), or check its "
                        f"frame with holds_ok(...) and its belt with mech.belt_ok", "bad-load")
    if not loop:
        reached = _reached(adj, tip_u)
        raise LoopError(f"tip_ok: no loop joins {tip_u} to {work_u}: from the tip it reaches "
                        f"{', '.join(sorted(reached)[:8]) or 'nothing'}; a link is a screw group, a press fit, a "
                        f"sliding joint, a carriage on its rail, a joint() between parts that touch, or a drive "
                        f"(mech.BallScrewPair) between the parts its nut and its fixed support are screwed to")
    units = sorted(loop)
    drives = [d for d in drives if d.a in loop and d.b in loop]
    guides = [(c, r) for c, r in guides if c in loop and r in loop]
    tip_frame = port_frame(node, decl.tip)
    tip_point = np.asarray(tip_frame.origin, float)
    axis = -np.asarray(tip_frame.n, float)  # along the tool, from its tip into its holder
    poses = poses_of(node, decl)
    moved = sorted(set(units) | {u for d in drives for u in d.units})
    carried, vectors = _moves(node, moved, decl)
    shift = {(u, k): _shift(u, pose, carried, vectors) for k, (_, pose) in enumerate(poses) for u in moved}

    # what each unit is in the model
    role = {}
    omitted, rigid = [], []
    for u in units:
        kind = kinds[u]
        if u == work_u:
            role[u] = "block"
            omitted.append((u, "the work: rigid, not priced"))
        elif kind == "member":
            name, data = mechanical_of(node.children[u].part, profile)
            if data is None:
                raise LoopError(f"tip_ok: {u} is {name}, which has no stiffness data in aicad: make it of a material "
                                f"aicad knows (aicad help materials), or take it off the loop", "bad-load")
            role[u] = "block" if _stubby(node.children[u]) else "member"
            if role[u] == "block":
                rigid.append(f"{u} (a block, its give not priced)")
        elif kind in ("block", "tool", "carriage", "rail"):
            role[u] = kind
        else:
            role[u] = kind
    for c, r in guides:
        for x in (c, r):
            if _holder_of(g, x, kinds) not in loop:
                raise LoopError(f"tip_ok: {x} on the loop is screwed to no part on it: screw it down")

    attach: dict = {u: [] for u in units}
    sources: dict = {u: [] for u in units}  # R3: what attaches at each point (a plate's patch, `kernel.plates`)
    from aicad.structure.kernel.plate_measured import PlateAttachment

    point = PlateAttachment("point")

    def add(u, p, src=point):
        attach[u].append(np.asarray(p, float))
        sources[u].append((np.asarray(p, float), src))

    # screw groups between modelled parts
    groups, slid = [], []
    for a in units:
        for b in units:
            if b <= a or role[a] not in ("member", "block") or role[b] not in ("member", "block"):
                continue
            link = g.link(a, b)
            if not link:
                continue
            for ss, contact in _group(link.screws, link.contacts):
                j = _joint(a, b, ss, contact)
                j.edge = _edge(j)
                groups.append(j)
                src = PlateAttachment("joint", tuple(j.screws), f"the joint {j.name}")
                add(j.a, j.point, src)
                add(j.b, j.point, src)
            if link.touch is not None:
                src = PlateAttachment("point", (), "a press fit")
                add(link.touch.a, link.touch.point, src)
                add(link.touch.b, link.touch.point, src)
            for t in link.slides:  # a sliding joint: its riding side where it is built, the other at every pose's
                held, placed = _rider(node, t)
                src = PlateAttachment("point", (), "a sliding joint")
                add(held, t.point, src)
                for k in range(len(poses)):
                    add(placed, np.asarray(t.point, float) + shift[(held, k)] - shift[(placed, k)], src)
                slid.append((t, held, placed))
            if link.jointed is not None and not (link.screws or link.touch or link.slides):
                src = PlateAttachment("point", (), "a joint()")
                add(a, link.jointed.point, src)
                add(b, link.jointed.point, src)
    # guides: the plate side at the block's contact, the bed side at every pose's
    guide_at = []
    for c, r in guides:
        link = g.link(c, r)
        point = np.asarray(max(link.contacts, key=lambda x: x.area).centre, float)
        hc, hr = _holder_of(g, c, kinds), _holder_of(g, r, kinds)
        add(hc, point, PlateAttachment("screws", tuple(g.link(c, hc).screws), f"{c}'s screws"))
        for k in range(len(poses)):
            add(hr, point + shift[(c, k)] - shift[(r, k)], PlateAttachment("rail", tuple(g.link(r, hr).screws),
                                                                  f"{r}'s screws"))
        guide_at.append((c, r, hc, hr, point))
    # drives: the fixed support's part at its centre on the screw's axis; the nut's part there at every pose
    drive_at = []
    for d in drives:
        from aicad.kernel.members import own_axes

        sb = node.children[d.screw]
        saxis = own_axes(sb)[2]
        origin = np.asarray(sb.to_world((0.0, 0.0, 0.0)), float)
        on_axis = lambda p: origin + saxis * float((np.asarray(p, float) - origin) @ saxis)  # noqa: E731
        bk = on_axis(node.children[d.fixed[0]].to_world((0.0, 0.0, 0.0)))
        nut = on_axis(node.children[d.nut].to_world((0.0, 0.0, 0.0)))
        add(d.a, bk, PlateAttachment("screws", tuple(s for f in d.fixed for s in g.link(f, d.a).screws),
                            f"{d.screw}'s fixed support's screws"))
        for k in range(len(poses)):
            add(d.b, bk + shift[(d.a, k)] - shift[(d.b, k)], PlateAttachment("screws", tuple(g.link(d.nut, d.b).screws),
                                                                    f"{d.nut}'s screws"))
        drive_at.append((d, bk, nut, saxis))
    # the tool: the spindle (the block the cutter is jointed to) at the tip and the nut; a tip on any other part (a
    # pen's, a plate's port) is that part's own point
    is_tool = role[tip_u] == "tool"
    holder = _holder(tip_u, adj, loop, role) if is_tool else tip_u
    if holder is None:
        raise LoopError(f"tip_ok: {tip_u} is held by nothing on the loop: joint it into its spindle")
    spindle = node.children[holder].part
    tool = node.children[tip_u].part

    # R3 after-probe: a dial at the collet (tip=<head>.nut) reads the nose too: it stands between the spindle's body
    # and the nut, a spring there when stated, else omitted with its break-even (as a cutter's tip)
    at_nut = not is_tool and has(spindle, "tool-holder") and port_origin(decl.tip).name == "nut"
    add(holder, tip_point, PlateAttachment("point", (), "the tip"))
    nut_point = None
    nose_band = _nose_band(spindle, decl)  # fab gaps 2026-11-08: given, else from its shaft and bearings, else None
    if is_tool and nose_band is not None:
        nut_point = tip_point + axis * float(tool.stickout.value)
        add(holder, nut_point, PlateAttachment("point", (), "the spindle's nut"))
    # the work: the tip's point at every pose
    for k in range(len(poses)):
        add(work_u, tip_point + shift[(tip_u, k)] - shift[(work_u, k)], PlateAttachment("point", (), "the load point"))

    joints_of: dict = {}  # R3: each part's screw groups, `(point, pattern)`: where its warping is held (`_warping`)
    for j in groups:
        for x in (j.a, j.b):
            joints_of.setdefault(x, []).append((np.asarray(j.point, float), j.pattern))
    frame = BeamFrame()
    members, bodies, terms = {}, {}, {}
    for u in units:
        if role[u] == "member":
            b = node.children[u]
            name, data = mechanical_of(b.part, profile)
            walls_t, phi = section_reduction(b.part, profile, data)
            axis_u = member_axis(b, attach[u])
            e_u = member_modulus(data, b.part, profile, axis_u, b)
            pm, refused = _plate(b, data, (walls_t, phi), axis_u, e_u, sources[u], u)
            if pm is not None:  # R3: a plate superelement, not sliced (spec §1)
                pm.place(frame)
                members[u] = pm
                loose = pm.spread > SPREAD
                terms[u] = Term(u, "derived", f"{u}: {data.name}, a plate superelement ({pm.words()})", [], None,
                                "plate", loose, plate=pm,
                                short=f"{u}: {data.name}, a plate (Ritz, its patches "
                                      + ("rigid at their screw centres to mean)" if pm.rigid else "mean)"))
                continue
            first = len(frame.beams)
            members[u] = build_member(frame, b, e_u, attach[u],
                                      walls_t=walls_t, phi=phi, axis=axis_u, g=getattr(data, "g", None) and data.g.value)
            band, beam = _member_band(members[u], b, joints_of.get(u, ()), sources[u])
            cls = "member" if band is None else ("torsion" if band.torsion != (1.0, 1.0) else "plate")
            terms[u] = Term(u, "derived" if band is None else band.kind,
                            f"{u}: {data.name}, sliced" + (f"; {band.model}" if band is not None else "")
                            + (f"; not a superelement ({refused})" if refused and cls == "plate" else "")
                            + (f"; {beam}" if beam else "")
                            + (f"; {members[u].torsion}" if members[u].torsion else ""),
                            list(range(first, len(frame.beams))), band, cls, band is not None)
            terms[u].short = (f"{u}: {data.name}" + ("" if band is None else
                                                     f", a plate banded x{band.weak[0]:g} to x{band.weak[1]:.3g}"
                                                     + (" (read across its short span: bounded)"
                                                        if band.kind == "bounded" else "")
                                                     + (" (not a superelement)" if refused else "")
                                                     if cls == "plate" else f", {band.short}"))
        elif role[u] == "block":
            p = attach[u][0] if attach[u] else np.asarray(node.children[u].to_world((0.0, 0.0, 0.0)), float)
            bodies[u] = frame.node(p)
            if u != work_u and kinds[u] != "member":
                rigid.append(f"{u} (bought: rigid)")

    def at(u, p) -> int:
        """A frame node of unit `u` at point `p` (built coordinates)."""
        if u in members:
            return members[u].attach(frame, p)
        base = bodies[u]
        if float(np.linalg.norm(np.subtract(frame.nodes[base], p))) < 1e-6:
            return base
        k = frame.node(p)
        frame.ties.append(Tie(base, k, arm=True, tag=("arm", u)))
        return k

    joint_springs = []
    bounded_keys: dict = {}
    for j in groups:  # its translations a stiff spring too (`RIGID`: a few hundredths of a µm), so its shear is read
        ia, ib = at(j.a, j.point), at(j.b, j.point)
        u, v = np.asarray(j.frame[1]), np.asarray(j.frame[2])
        pts = [(float((np.asarray(s.point) - j.point) @ u), float((np.asarray(s.point) - j.point) @ v))
               for s in j.screws]
        corner = _bracket_corner(node, j, groups, g, kinds)
        if corner is not None and corner[1] == 0:  # R3 Task 9: a T-nut corner's other leg (its row is on the first)
            frame.ties.append(Tie(ia, ib, tag=("bracket", (j.a, j.b))))
            rigid.append(f"{j.a}–{j.b} (a bracket's leg in a T-nut: the corner's row is on its other leg)")
            continue
        if corner is not None:  # a T-slot bracket's leg screwed to the other part: the joint table's row (spec §2)
            bracket, count, peers = corner
            series = getattr(bracket.spec, "series", None)  # R3 Task 9: a bracket that states its series
            # R3 Task 8: each of the corner's brackets' `Bracket(stiffness=)` (N·m/rad), in place of its share of the row
            given = tuple(None if (k := getattr(node.children[p].part, "stiffness", None)) is None else k.value * 1000
                          for p in peers)
            band = js.bracket(bracket.spec.leg.value, count, in_torsion=True, series=series, given=given)
            if count > 1:  # R3 Task 9: the row is the corner's, its brackets in parallel: each carries its share.
                # `js.bracket` has a row for two (TWO_BRACKETS) and none past it: three or more read the two's row,
                # each 1/count of it, so a third bracket adds nothing to the corner (no data credits it)
                band = sp.Band(*(tuple(k / count for k in ks) for ks in (band.stiff, band.centre, band.soft)),
                            band.kind, band.model, band.sources)
            model = f"{', '.join(peers)}: {band.model}"
            rows = tuple(map(tuple, _axes_of(node, j.a if j.a in _brackets(node, (j.a, j.b)) else j.b)))
            key = (f"the brackets {'–'.join(sorted((j.a, j.b)))}" if count == 1
                   else f"the brackets {', '.join(peers)}")  # one term for the corner's brackets
            stated = sum(k is not None for k in given)
            row = f"{js.series_of(bracket.spec.leg.value, series)}-series row, a placeholder"
            terms[key] = Term(key, band.kind, model, cls="bracket", uncertain=True,
                              short=f"{key}: {count} {bracket.spec.name} "
                                    + ("(given in plane, Bracket(stiffness=); out of plane 0.25x it, a placeholder"
                                       if stated == count else
                                       f"({stated} given in plane, Bracket(stiffness=), the rest the {row}"
                                       if stated else f"({row}")
                                    + "; a single one a friction pivot in torsion)")
            # R3 Task 8: each spring's given share in plane (its corner's given brackets' sum over its springs), which
            # calibration keeps; its out of plane and torsion are placeholders (`js.OUT_OF_PLANE`), given or not
            fixed = (0.0,) * 4 + (sum(k for k in given if k is not None) / max(count, 1), 0.0)
            joint_springs.append(PoseSpring(ia, ib, rows, band, key, joint=True,
                                            extra={"joint": j, "reading": None, "bracket": True, "fixed": fixed,
                                                   "placeholder": (3, 5)}))
            continue
        if j.pattern == "spread" and j.edge is not None:  # its band by its torque, the check's own (`_bind`)
            key = f"the joint {j.name}"
            terms[key] = None
            joint_springs.append(PoseSpring(ia, ib, j.frame, None, key, joint=True,
                                            extra={"joint": j, "reading": None, "bind": "joint", "points": pts}))
            continue
        band = _bounded(j, members, frame)  # its soft end EC3's nominally pinned limit over the member it joins (R2
        # fix C, T4 I3)
        bounded = band.kind == "bounded"
        if bounded:  # one term for every bounded joint between parts of the same two classes (a machine's feet)
            pair = tuple(sorted(type(node.children[x].part).__name__ for x in (j.a, j.b)))
            key = bounded_keys.setdefault(pair, f"the {pair[0]}–{pair[1]} joints")
            had = terms.get(key)
            names = (had.extra_names if had is not None else []) + [j.name]
            softs = (had.extra_softs if had is not None else []) + [k for k in band.soft[3:] if 0 < k < math.inf]
            figures = (f" ({min(softs) / 1e6:.3g}" + (f" to {max(softs) / 1e6:.3g}" if max(softs) > min(softs) *
                                                      1.005 else "") + " kN·m/rad)") if softs else ""
            terms[key] = Term(key, band.kind, f"{key}: {', '.join(names)} (bounded, not modelled: rigid to EN "
                                              f"1993-1-8's nominally pinned limit, S·L/(E·I) = "
                                              f"{js.PINNED_LIMIT.value:g} over the member each joins{figures}, "
                                              f"typical; pinned only in the outer bound)", cls="bounded",
                              uncertain=True)
            terms[key].extra_names = names
            terms[key].extra_softs = softs
            terms[key].short = (f"{key}: {len(names)} {j.screws[0].screw.name} groups (bounded: rigid to EC3's "
                                f"nominally pinned 0.5·E·I/L)")
        else:
            key = f"the joint {j.name}"
            terms[key] = Term(key, band.kind, band.model, cls="joint", uncertain=band.stiff != band.soft, short=key)
        joint_springs.append(PoseSpring(ia, ib, j.frame, band, key, joint=True, extra={"joint": j, "reading": None}))
    for a in units:
        for b in units:
            if b <= a or a not in {**members, **bodies} or b not in {**members, **bodies}:
                continue
            link = g.link(a, b)
            if link.jointed is not None and not (link.screws or link.touch or link.slides) and b in adj.get(a, ()):
                ia, ib = at(a, link.jointed.point), at(b, link.jointed.point)
                frame.ties.append(Tie(ia, ib, tag=("jointed", (a, b))))
                rigid.append(f"{a}–{b} (a joint(): rigid, named)")
            if link.touch is not None:  # a press fit, a clamp's bore: rigid, its grip not rated (spec §1, §10)
                t = link.touch
                frame.ties.append(Tie(at(t.a, t.point), at(t.b, t.point), tag=("touch", t)))
                rigid.append(f"{t.a}–{t.b} (a clamp or press fit: rigid, its grip not rated)")
            if link.slides:  # re-placed at each pose (R2 fix D, T6 I4: tied once, at the built pose, every pose
                # loaded the rod at the built station)
                rigid.append(f"{a}–{b} ({len(link.slides)} sliding joint{'s' if len(link.slides) > 1 else ''}: rigid "
                             f"across its rod, free along and about it, where it stands at each pose)")
    # the tool end: the spindle's side at the tip (through its nose's spring when stated) and the tip's node
    side = at(holder, tip_point)
    tip = frame.node(tip_point) if is_tool or (at_nut and nose_band is not None) else side
    tool_springs = []
    if at_nut and nose_band is not None:  # the nose between the body and the collet's nut, the tip
        tool_springs.append(_nose_spring(side, tip, _frame_of(axis), nose_band, f"{holder}'s nose", spindle, terms))
    elif at_nut:
        omitted.append((f"{holder}'s nose", "no stiffness given: Spindle(..., stiffness=)"))
    if is_tool and nut_point is not None:
        ns, nn = at(holder, nut_point), frame.node(nut_point)
        tool_springs.append(_nose_spring(ns, nn, _frame_of(axis), nose_band, f"{holder}'s nose", spindle, terms))
        side = frame.node(tip_point)
        frame.ties.append(Tie(nn, side, arm=True, tag=("arm", "nose")))
    elif is_tool:
        omitted.append((f"{holder}'s nose", "no stiffness given: Spindle(..., stiffness=)"))
    if nose_band is not None and nose_band.kind != "given" and (is_tool or at_nut):
        omitted.append((f"{holder}'s collet", "no source rates it: its nose's band is the shaft and bearings alone; "
                                              "Spindle(..., stiffness=), measured at the nut, takes it in"))
    if is_tool:  # read at its cut's peak, the check's own (`_bind`)
        cutter = sp.cutter(tool.spec, float(tool.stickout.value))
        terms[tip_u] = None
        tool_springs.append(PoseSpring(side, tip, _frame_of(axis), None, tip_u,
                                       extra={"own": cutter, "bind": "cutter",
                                              "short": sp.cutter_short(tool.spec, float(tool.stickout.value))}))
    work_nodes = [at(work_u, tip_point + shift[(tip_u, k)] - shift[(work_u, k)]) for k in range(len(poses))]
    # per pose: guides, drives, and where the moved nodes stand
    per_pose, places = [], []

    groups_of: dict = {}
    for c, r, hc, hr, point in guide_at:
        groups_of.setdefault((hc, hr), []).append((c, r, point))
    sliding = sp.Band(SLID, SLID, SLID, "derived", "a sliding joint: rigid across its rod, free along and about it",
                      ())
    for k, (_, pose) in enumerate(poses):
        springs = list(joint_springs) + list(tool_springs)
        for t, held, placed in slid:
            ia = at(held, t.point)
            ib = at(placed, np.asarray(t.point, float) + shift[(held, k)] - shift[(placed, k)])
            springs.append(PoseSpring(ia, ib, _frame_of(t.axis), sliding, f"{t.a}–{t.b} sliding",
                                      extra={"slide": t}))
        for (hc, hr), blocks in groups_of.items():
            key = f"{hc} on {hr}'s rails"
            spec = node.children[blocks[0][0]].part.spec
            for c, r, point in blocks:
                part = node.children[c].part
                band = sp.guide(part.spec, optional(part, "preload") if has(part, "carriage") else "Z0")
                ia = at(hr, point + shift[(c, k)] - shift[(r, k)])
                ib = at(hc, point)
                along = _axes_of(node, r)[0]
                radial = _axes_of(node, c)[2]
                radial = radial - along * float(radial @ along)
                radial /= np.linalg.norm(radial)
                rows = (tuple(along), tuple(radial), tuple(np.cross(along, radial)))
                springs.append(PoseSpring(ia, ib, rows, band, key, extra={"carriage": c, "spec": part.spec}))
            if key not in terms:
                terms[key] = Term(key, "unverified", f"{key}: {len(blocks)} {spec.name}: {sp.guide(spec).model}",
                                  cls="guide", uncertain=True,
                                  short=f"{key}: {len(blocks)} {spec.name} (Hiwin radial; lateral and reverse 0.7x, "
                                        f"unverified)")
        for d, bk, nut, saxis in drive_at:  # its band at the check's force (`_bind`)
            a_mm = abs(float((nut + shift[(d.nut, k)] - (bk + shift[(d.a, k)])) @ saxis))
            ia, ib = at(d.a, bk), at(d.b, bk + shift[(d.a, k)] - shift[(d.b, k)])
            side_ = np.cross(saxis, (0.0, 0.0, 1.0) if abs(saxis[2]) < 0.9 else (1.0, 0.0, 0.0))
            side_ /= np.linalg.norm(side_)
            key = f"{d.screw}'s drive"
            springs.append(PoseSpring(ia, ib, (tuple(saxis), tuple(side_), tuple(np.cross(saxis, side_))), None,
                                      key, extra={"drive": d, "a": a_mm, "bind": "drive",
                                                  "fixed": d.fixed and node.children[d.fixed[0]].part.spec,
                                                  "holding": _holding(node, g, d)}))
            if key not in terms:
                terms[key] = None
        per_pose.append(springs)
    fixed = {bodies[work_u]: range(6)}
    linear = Linear(frame, fixed)
    # where each moved node stands at each pose (the frame is built at the as-built pose)
    owner = _owners(frame, members, bodies)
    for k in range(len(poses)):
        places.append({n: tuple(np.asarray(frame.nodes[n]) + shift[(owner[n], k)]) for n in owner})
    for d in drives:
        d.holding_given = _holding(node, g, d) is not None
    loop_ = Loop(frame, fixed, linear, terms, poses, per_pose, places, work_nodes, tip, units, rigid, omitted, axis,
                 drives)
    loop_.drive_axes = {d.screw: saxis for d, _, _, saxis in drive_at}
    loop_.guide_rows = {}
    for s_ in per_pose[0] if per_pose else []:
        if "carriage" in s_.extra and s_.term not in loop_.guide_rows:
            part = node.children[s_.extra["carriage"]].part
            loop_.guide_rows[s_.term] = (optional(part, "preload"), s_.rows)
    loop_.tip_unit, loop_.tip_holder, loop_.tip_point, loop_.is_tool = tip_u, holder, tip_point, is_tool
    loop_.plates = sorted(((t.key, t.plate) for t in terms.values() if t is not None and t.plate is not None),
                          key=lambda kv: kv[1].index)
    loop_.owner = owner
    loop_.work_unit = work_u
    for k in range(len(poses)):  # the tip's node and its tool-end nodes move with the tip's part
        for n in (tip, side) + ((nn,) if nut_point is not None else ()):
            loop_.at[k][n] = tuple(np.asarray(frame.nodes[n]) + shift[(tip_u, k)])
    loop_.inputs = [Input("loop", ", ".join(units), "measured", "the parts on some connection path between the tip "
                          "and the work"),
                    Input("poses", "; ".join(label for label, _ in poses), "declared"),
                    Input("rigid", "; ".join(rigid) or "none", "measured"),
                    Input("omitted", "; ".join(f"{w}: {why}" for w, why in omitted) or "none", "measured")]
    return loop_


def _plate(b, data, reduction: tuple, axis, e: float, sources: list, u: str) -> tuple:
    """R3 (spec §1): `(PlateMember, "")` for a member `member_bands.plate` would band that passes the gate and
    condenses; else `(None, why)`, `why` what keeps it from being a superelement (the gate's words, a printed part's,
    the condensation's refusal, a box read as a beam: `_shape` says it only where R2's slices band it as a plate
    all the same), "" for a catalogue section. Whether it would be banded is read from its box (`_box_reads_plate`;
    on the router's members the two readings agree, tests/mech/test_r3_tip_plates.py). A
    `structure.plates.PlateInvariant` is a bug, never a fallback: it propagates."""
    from aicad.structure.kernel.plate_measured import faces, plate_member
    from aicad.structure.data import NU, Printed
    from aicad.structure.plates import PlateError

    if getattr(type(b.part), "catalog_section", None) is not None:
        return None, ""
    try:
        n, t, _, _ = faces(b)
    except PlateError as err:
        return None, str(err)
    plate, box = _box_reads_plate(b, n, t, axis)
    if not plate:  # only said where R2's slices band it as a plate all the same (`_shape`): the two readings differ
        return None, f"its box ({box}) reads as a beam where its slices read a plate"
    if isinstance(data, Printed) or reduction != (0.0, 1.0):
        return None, "a printed part: its walls over a core are no uniform plate"
    try:
        return plate_member(b, sources, e, NU.value, u), ""
    except PlateError as err:
        return None, str(err)


def _box_reads_plate(b, n, t: float, axis) -> tuple:
    """`(plate, words)`: whether `member_bands.plate` bands a part of `b`'s box, its extent along `axis` its length
    and its other two its section's, the one along the plate's normal `n` its thickness `t` (a boss stands proud of
    it; R2's median slice is the plate); `words` the box's."""
    from aicad.kernel.faces import extent_along
    from aicad.kernel.members import own_axes

    o = np.asarray(b.to_world((0.0, 0.0, 0.0)), float)
    dims = []
    for a in own_axes(b):
        lo, hi = extent_along(b.shape, tuple(o), tuple(a))
        dims.append([a, hi - lo])
    min(dims, key=lambda d: -abs(float(d[0] @ n)))[1] = t
    along = max(dims, key=lambda d: abs(float(d[0] @ axis)))
    rest = [d[1] for d in dims if d is not along]
    return (mb.plate(max(rest), min(rest), along[1]) is not None,
            f"{max(rest):.3g} x {min(rest):.3g}mm, {along[1]:.3g}mm long")


def _peaked(band, peak: tuple) -> tuple:
    """`(band, words)`: the cutter's band read at its cut's peak (R2 fix B2), its spring divided by `peak` (along the
    tool, across it; rows: along, across, across, then its rotations, which a force at its tip leaves unloaded): its
    part of the tip's motion times the factors, exact for the series spring at the tip. Unchanged with no factors."""
    if not peak or all(f == 1.0 for f in peak):
        return band, ""
    along, across = peak
    scale = (along, across, across, 1.0, 1.0, 1.0)
    ends = [tuple(k / f for k, f in zip(band.at(end), scale)) for end in ("stiff", "centre", "soft")]
    words = f"; read at the cut's peak, x{across:.3g} across the tool" + (f", x{along:.3g} along it" if along > 1
                                                                         else "")
    return sp.Band(*ends, band.kind, band.model + words, band.sources), words


def _load_words(decl, is_tool: bool) -> str:
    """The load line (R2 fix B2): what the cutter and the loop are each held at, the cutter's peak first (R2 fix H1);
    with no cutter on the loop, the loop's alone."""
    if is_tool:
        return decl.peak_text
    held = next((part for part in decl.peak_text.split("; ") if part.startswith("the loop")), decl.peak_text)
    return held + "; no cutter in the loop to carry the cut's peak (the tip is no tool's)"


def _brackets(node, units) -> list:

    return [u for u in units if has(node.children[u].part, "bracket")]


def _bracket_corner(node, j, groups, g=None, kinds=None) -> tuple | None:
    """`(bracket part, count, peers)` when screw group `j` is a T-slot bracket's leg screwed to a part that is not a
    T-nut (the corner's other member): `count` the brackets joining the same two members there, `peers` their names,
    sorted; else None.

    R3 Task 9: a bracket whose two legs are both screwed into T-nuts (two extrusions' slots: HTMCNC's every corner) is
    a corner too, read through each T-nut's extrusion (`_nut_holder`, given the graph `g`): the joint table's row goes
    on one leg, the one whose extrusion's name sorts last (`count` and `peers` the brackets joining the same two
    extrusions so), and the other leg is `(bracket part, 0, None)`, tied rigid. Was None for each leg: both read as
    bounded joints, rigid to EC3's nominally pinned limit. With `count` over one the row (`js.bracket`'s) is the whole
    corner's, so the caller splits it over its brackets. A corner's brackets join the same two members (a screwed
    leg's bracket: the same part on its other leg too, `_far`) within `CORNER_SPAN` of each other: two joints between
    the same two members apart (a beam's two ends on one post) are two corners."""
    mine = _brackets(node, (j.a, j.b))
    if len(mine) != 1:
        return None
    other = j.b if mine[0] == j.a else j.a
    if has(node.children[other].part, "slot-nut"):
        if g is None:
            return None
        legs = _nut_legs(node, groups, mine[0], g, kinds)
        if legs is None:
            return None
        here = legs[other]
        there = next(h for n, h in legs.items() if n != other)
        if here < there:
            return node.children[mine[0]].part, 0, None
        pair = {here, there}
        peers = sorted(br for br in dict.fromkeys(b for gg in groups for b in _brackets(node, (gg.a, gg.b)))
                       if (got := _nut_legs(node, groups, br, g, kinds)) is not None and set(got.values()) == pair
                       and _near(node, br, mine[0]))
        return node.children[mine[0]].part, len(peers), peers
    far = _far(node, groups, mine[0], other, g, kinds)
    same = [gg for gg in groups if other in (gg.a, gg.b) and (bs := _brackets(node, (gg.a, gg.b)))
            and not has(node.children[gg.b if gg.a in bs else gg.a].part, "slot-nut")
            and _far(node, groups, bs[0], other, g, kinds) == far and _near(node, bs[0], mine[0])]
    peers = sorted({b for gg in same for b in _brackets(node, (gg.a, gg.b))})
    return node.children[mine[0]].part, len(same), peers


CORNER_SPAN = 100.0  # mm: brackets of one corner lie within it of each other (HTMCNC's pairs 20 apart)


def _near(node, a: str, b: str) -> bool:
    """Whether two brackets' origins lie within `CORNER_SPAN`: of one corner."""
    pa, pb = (np.asarray(node.children[x].to_world((0.0, 0.0, 0.0)), float) for x in (a, b))
    return float(np.linalg.norm(pa - pb)) <= CORNER_SPAN


def _far(node, groups, bracket: str, near: str, g, kinds) -> str | None:
    """The member a bracket's other leg holds (the leg not screwed to `near`): the part it is screwed to, or a T-nut's
    extrusion (`_nut_holder`, given the graph `g`); None when it has no one such."""
    rest = [n for n in (gg.b if gg.a == bracket else gg.a for gg in groups if bracket in (gg.a, gg.b)) if n != near]
    if len(rest) != 1:
        return None
    if has(node.children[rest[0]].part, "slot-nut"):
        return _nut_holder(g, rest[0], kinds) if g is not None else None
    return rest[0]


def _nut_holder(g, nut: str, kinds: dict) -> str | None:
    """The extrusion a T-nut sits in: its one member neighbour held by a `joint()` (a T-nut in its slot)."""
    held = [m for m in g.neighbours(nut) if kinds.get(m) == "member" and g.link(nut, m).jointed is not None]
    return held[0] if len(held) == 1 else None


def _nut_legs(node, groups, bracket: str, g, kinds) -> dict | None:
    """`{T-nut: its extrusion}` for a bracket's two legs when both are screwed into T-nuts in two different
    extrusions, else None."""
    legs = [gg.b if gg.a == bracket else gg.a for gg in groups if bracket in (gg.a, gg.b)]
    if len(legs) != 2 or not all(has(node.children[n].part, "slot-nut") for n in legs):
        return None
    held = {n: _nut_holder(g, n, kinds) for n in legs}
    if None in held.values() or len(set(held.values())) != 2:
        return None
    return held


def _axes_of(node, u):
    from aicad.kernel.members import own_axes

    return own_axes(node.children[u])


def _holding(node, g, d) -> float | None:
    """The motor's holding stiffness (N·mm/rad) in a drive's train, when stated (`Nema(..., holding=)`)."""
    for u in d.units:
        part = node.children[u].part
        if has(part, "motor") and optional(part, "holding") is not None:
            return part.holding.value * 1000
    return None


def _owners(frame, members, bodies) -> dict:
    """Each frame node's unit: a member's nodes, a body's node, and every node an arm hangs on one of them."""
    out = {}
    for u, m in members.items():
        for k in m.nodes.values():
            out[k] = u
    for u, k in bodies.items():
        out[k] = u
    changed = True
    while changed:
        changed = False
        for t in frame.ties:
            if t.arm and t.i in out and t.j not in out:
                out[t.j] = out[t.i]
                changed = True
    return out


def _bounded(j, members: dict, frame) -> object:
    """An unclassified joint's band (`joint_springs.bounded`): its soft end EC3's nominally pinned limit over the
    member it joins, about the rows E1's pinned bound frees; where it joins two members, the softer about those rows
    (the soft side); where it joins none (two blocks), the loop's softest member, said so; where the member it joins
    cannot scale a freed row (it has no beams), the loop's softest member that can (`joint_springs.bounded`'s `loop`:
    fix-C3-report concern 1, T4 I3's never pinned inside the band). R3: a plate superelement's turn is its condensed
    soft K's at the joint's node, its other nodes held (`PlateMember.turn`)."""
    from aicad.structure.kernel.plate_measured import PlateMember

    freed = [d - 3 for d in range(3, 6) if d not in j.held("pinned")] or [0, 1, 2]
    joined = [x for x in (j.a, j.b) if x in members]

    def turn(x):
        if isinstance(members[x], PlateMember):  # R3: a superelement, its condensed K's turn at the joint
            return members[x].turn(j.point, j.frame)
        return js.member_turn([b.beam for b in members[x].beams], frame.nodes, j.frame)

    turns = {x: turn(x) for x in joined or members}
    words = f"{len(j.screws)} {j.screws[0].screw.name} in a {j.pattern}"
    if not turns:  # no member on the loop: nothing to scale it by; E1's pinned bound alone is its soft side
        return js.bounded(words, j.held("pinned"), (0.0, 0.0, 0.0), "no member", loop={})
    over = min(turns, key=lambda x: min(turns[x][d] for d in freed))
    loop = turns if not joined else (  # every member's turn, read only where the joined one cannot scale a row
        {x: turn(x) for x in members} if any(not 0 < turns[over][d] < math.inf for d in freed) else {})
    return js.bounded(words, j.held("pinned"), turns[over],
                      over if joined else f"{over}, the loop's softest member (neither part it joins is one)", loop=loop)


def _warping(m, j: float, cw: float, depth: float, joints, attach):
    """R3 (spec §2): a member's warping band (`member_bands.warping_band`), or None: where it is open and thin-walled
    (`member_bands.thin_walled`) and both its ends are joined to the loop by a spread pattern (a screw group within its
    section's depth of the end face: one further in leaves the end free to warp).

    The torque's entry (the spec's "where the loop's torque enters", `attach` the member's `(point, Source)` pairs,
    `kernel.plates.PlateAttachment`): the attach points between those end zones where the tip's load comes into the member,
    read from what attaches there: a carriage or its rail at each pose, a drive's support or nut, a sliding joint, the
    tip, the load point; never a screw group to another part, which is where the load passes on (a member with no such
    point reads its interior screw groups instead). Which of them carries the tip's moment at a pose is not read: that
    is the solve's, and the band is fixed before it, per member, not per pose. Mid-span where one of them lies in the
    middle half of the span, else at an end. For a member held at both ends the mid-span factor is the least credit a
    single interior entry gets (the end form's kL/2 reads nearer 1), so at an off-centre pose it under-credits the
    warping: the stiff end stays on the soft side of Vlasov's own reading there."""
    if not mb.thin_walled(j, cw, depth):
        return None
    lo, hi = m.start, m.start + m.length
    along = lambda p: float(np.asarray(p, float) @ m.axis)  # noqa: E731
    ends = [along(p) for p, pattern in joints if pattern == "spread"]
    if not (any(h <= lo + depth for h in ends) and any(h >= hi - depth for h in ends)):
        return None
    pairs = [(p, getattr(s, "kind", "point")) for p, s in attach]
    entries = [p for p, kind in pairs if kind != "joint"] or [p for p, _ in pairs]
    inside = [along(p) for p in entries if lo + depth < along(p) < hi - depth]
    mid = any(lo + m.length / 4 <= h <= hi - m.length / 4 for h in inside)
    return mb.warping_band(j, cw, m.e, m.g, m.length, "mid-span" if mid else "end")


def _sliced_torsion(m) -> tuple:
    """`(j, cw, depth, offset, open_)`: a sliced member's J and C_w over its single-region stations whose region the
    warping solve read (each as the beams integrate a stiffness, L over Σ w/x: the safe side for C_w), their median
    depth (largest extent), their shear centre's median offset from their centroid (mm), and whether the class rule
    reads most of them "open"; zeros where the solve read under half its length (an exact rule's rectangles, a
    composite's pieces: no C_w to integrate)."""
    rows = [(g.w, g.section) for groups in m.groups if len(groups) == 1 for g in groups]
    solved = [(w, s) for w, s in rows if s.cw is not None and s.cw > 0 and s.j > 0 and s.shear_centre is not None]
    span = sum(groups[0].w for groups in m.groups if groups)
    length = sum(w for w, _ in solved)
    if not solved or length < span / 2:
        return 0.0, 0.0, 0.0, 0.0, False
    j = length / sum(w / s.j for w, s in solved)
    cw = length / sum(w / s.cw for w, s in solved)
    depth = float(np.median([max(s.extent(np.asarray(s.e1)), s.extent(np.asarray(s.e2))) for _, s in solved]))
    offset = float(np.median([np.linalg.norm(np.subtract(s.shear_centre, s.centre)) for _, s in solved]))
    return j, cw, depth, offset, sum(w for w, s in solved if s.kind == "open") >= length / 2


SHEAR_CENTRE = 0.10  # x its depth: an open section's shear centre this far off its centroid is named (spec §2)


def _member_band(m, b, joints=(), attach=()) -> tuple:
    """`(band, why)`: a member's band, a plate's bending (`member_bands.plate`: any plate-like member, an upright on two
    feet as much as a table on four blocks: point supports, which the band covers), or a catalogue extrusion's
    torsion (R3: Misumi's solved It banded, `member_bands.torsion`), with R3's warping band on an open thin-walled
    member joined at both ends (`_warping`: `joints` its screw groups' `(point, pattern)`, `attach` its attach points'
    `(point, Source)`),
    else None; `why` a sliced member with no band reads as a beam, by its median slice (fix-D-rereview m1: the
    spindle's mount, its boss and cradle over half its length, read "derived" as if certain), and an open section's
    shear centre off its centroid (spec §2: named, not modelled), else ""."""
    catalog = getattr(type(b.part), "catalog_section", None)
    if catalog is not None:
        sec = catalog(b.part)
        spec = b.part.spec
        source = getattr(getattr(spec, "j", None), "source", None)
        from aicad.parts.frame_data import TORSION_SOLVED, TORSION_SOLVED_CELLS, TORSION_TYPICAL

        i_min = min(sec["ix"], sec["iy"])
        band = (mb.torsion(sec["j"], i_min, typical=True) if source is TORSION_TYPICAL else
                mb.torsion(sec["j"], i_min, solved="single") if source is TORSION_SOLVED else
                mb.torsion(sec["j"], i_min, solved="cells") if source is TORSION_SOLVED_CELLS else None)
        cw = getattr(spec, "cw", None)
        warp = _warping(m, sec["j"], cw, max(sec["w"], sec["h"]), joints, attach) if cw else None
        return (band if warp is None else mb.with_warping(band, warp)), ""
    widths, depths = [], []
    for groups in m.groups:
        for grp in groups:
            sec = grp.section
            a, b_ = sec.extent(np.asarray(sec.e1)), sec.extent(np.asarray(sec.e2))
            widths.append(max(a, b_))
            depths.append(min(a, b_))
    if not widths:
        return None, ""
    width, depth = float(np.median(widths)), float(np.median(depths))
    band = mb.plate(width, depth, m.length)
    if band is not None:
        return band, ""
    slice_ = f"its median slice {width:.3g} x {depth:.3g}mm"
    why = (f"{slice_} under {mb.PLATE_RATIO:g}x as wide as deep" if width < mb.PLATE_RATIO * depth else
           f"{m.length:.3g}mm long, {mb.BEAM_ASPECT:g}x or more {slice_}'s width")
    j, cw, d, offset, open_ = _sliced_torsion(m)
    centre = (f"; its shear centre {offset:.3g}mm off its centroid: a transverse load's twist is not modelled"
              if (open_ or mb.thin_walled(j, cw, d)) and offset > SHEAR_CENTRE * d else "")
    warp = _warping(m, j, cw, d, joints, attach)
    if warp is not None:
        return warp, centre.removeprefix("; ")
    return None, f"read as a beam, no plate band: {why}{centre}"


def _reached(adj: dict, s: str) -> set:
    seen, todo = {s}, [s]
    while todo:
        for nb in adj.get(todo.pop(), ()):
            if nb not in seen:
                seen.add(nb)
                todo.append(nb)
    return seen - {s}


# --- the solves -------------------------------------------------------------------------------------------------------


@dataclass
class Reading:
    """One pose, band end and load direction: the tip's motion along the load (`delta`, mm, relative to the work),
    its largest motion across it (`cross`, mm), each term's strain energy (`energy`, N·mm: its share of the work),
    or `free` (a mechanism: what moves)."""

    pose: int
    end: str
    direction: int
    delta: float = 0.0
    cross: float = 0.0
    energy: dict = field(default_factory=dict)
    free: str = ""


def _scaled(beam: Beam, band, end: str) -> Beam:
    """A member's beam at a band's end: its bending compliance about its weak and strong axes and its torsion
    compliance times the band's factors there."""
    if band is None:
        return beam
    weak_y = beam.Iy <= beam.Iz
    fw, fs, ft = band.factor("weak", end), band.factor("strong", end), band.factor("torsion", end)
    iy, iz = (beam.Iy / fw, beam.Iz / fs) if weak_y else (beam.Iy / fs, beam.Iz / fw)
    return Beam(beam.i, beam.j, beam.E, beam.G, beam.A, iy, iz, beam.J / ft, beam.Ay, beam.Az, beam.y, beam.tag)


def _k(spring: PoseSpring, end: str, own: bool = False) -> tuple:
    """A pose's spring's stiffness at a band's `end`, or an outer bound's ("rigid": a joint rigid, any other spring
    at its stiff end; "pinned": a joint pinned as E1 pins it, any other at its soft end); a joint's translations are
    `RIGID` (held, its shear read from its spring). `own`: the cutter at its own stiffness, not at its cut's peak (a
    mode's)."""
    if spring.joint:
        if end == "rigid":
            k = RIGID
        elif end == "pinned":  # E1's pinned: a spread pattern rigid, a row free about its line, one screw every way
            held = spring.extra["joint"].held("pinned")
            k = tuple(RIGID[d] if d in held else 0.0 for d in range(6))
        else:
            k = _finite(spring.band.at(end))
        return tuple(RIGID[:3]) + tuple(k[3:])
    band = spring.extra.get("own", spring.band) if own else spring.band
    return _finite(band.at({"rigid": "stiff", "pinned": "soft"}.get(end, end)))


def _lifted(springs: list, sol, c: int, ends: list) -> list:
    """R2 fix B2 (fix-B-rereview m3): the guide springs, by index, whose group carries its radial load one way on every
    block under load `c` (`ends[i]` each spring's band end). Its blocks pull off their rails together for one of the
    load's two signs, which a linear check does not tell apart, so their radial rows read reverse-radial's own band
    (`GUIDE_REVERSE`, 0.5 to 1.0·k), not the push-pull mean (`PUSH_PULL`) the blocks of a couple share. None at a
    stiff end (both 1.0·k)."""
    if sol.modes and sol.modes[c] is not None:
        return []
    groups: dict = {}
    for i, s in enumerate(springs):
        if "carriage" in s.extra and {"rigid": "stiff", "pinned": "soft"}.get(ends[i], ends[i]) != "stiff":
            groups.setdefault(s.term, []).append(i)
    out = []
    for idx in groups.values():
        f = [float(sol.spring_forces[c][i][1]) for i in idx]
        top = max(abs(x) for x in f)
        if top > 0 and len({x > 0 for x in f if abs(x) > 1e-6 * top}) == 1:
            out.extend(idx)
    return out


def _reverse(k: tuple, end: str) -> tuple:
    """A guide's stiffness `k` at band end `end` with its radial row at reverse-radial's own end (`_lifted`)."""
    i = ("soft", "centre", "stiff").index({"rigid": "stiff", "pinned": "soft"}.get(end, end))
    return k[:1] + (k[1] * sp.GUIDE_REVERSE[i] / sp.PUSH_PULL[i],) + tuple(k[2:])


def _lift_off(run, loads: list, ks: list, springs: list, sol, ends: list):
    """`sol` with each load whose guide groups lift off (`_lifted`) solved again (`run(loads, ks, which)`), those blocks'
    radial rows at reverse-radial's own end."""
    for c in range(len(loads)):
        lifted = _lifted(springs, sol, c, ends)
        if not lifted:
            continue
        ks2 = [(_reverse(k, ends[i]) if i in lifted else k) for i, k in enumerate(ks)]
        one = run([loads[c]], ks2, [c])
        sol.u[c], sol.spring_forces[c] = one.u[0], one.spring_forces[0]
        sol.beam_energy[c], sol.spring_energy[c], sol.work[c] = one.beam_energy[0], one.spring_energy[0], one.work[0]
        if sol.super_energy is not None and len(sol.super_energy):
            sol.super_energy[c] = one.super_energy[0]
        if sol.modes:
            sol.modes[c] = one.modes[0] if one.modes else None
    return sol


def plate_ks(loop: Loop, end_of) -> list | None:
    """R3: each plate superelement's K (`frame.supers`' order) at the band end `end_of(its term's key)` (an outer
    bound's: "rigid" its stiff coupling, "pinned" its soft), for `Linear.solve(..., supers=)`; None with none."""
    return [pm.k(end_of(key)) for key, pm in loop.plates] if loop.plates else None


def term_energy(loop: Loop, sol, c: int, springs: list) -> dict:
    """Each term's strain energy under load `c` (N·mm): its beams', its springs' and R3 its superelement's."""
    beam_term = {b: t.key for t in loop.terms.values() for b in t.beams}
    energy: dict = {}
    for b, e in enumerate(sol.beam_energy[c]):
        key = beam_term.get(b)
        if key is not None:
            energy[key] = energy.get(key, 0.0) + float(e)
    for s, e in zip(springs, sol.spring_energy[c]):
        energy[s.term] = energy.get(s.term, 0.0) + float(e)
    for (key, _), e in zip(loop.plates, sol.super_energy[c] if loop.plates else ()):
        energy[key] = energy.get(key, 0.0) + float(e)
    return energy


def solve_loop(node, loop: Loop, decl) -> list[Reading]:
    """Every pose at every band end (and the two outer bounds), each load direction: `Reading`s."""
    from aicad.kernel.evaluate import placed_direction

    dirs = [np.asarray(placed_direction(node, d), float) for _, d, _ in decl.loads]
    forces = [f for _, _, f in decl.loads]
    member_ends = {}
    for end in (*ENDS, *BOUNDS):
        band_end = {"rigid": "stiff", "pinned": "soft"}.get(end, end)
        ends = tuple((t.key, band_end) for t in loop.terms.values() if t.band is not None)
        if ends not in loop.reduced:
            beams = list(loop.frame.beams)
            for key, e in ends:
                for b in loop.terms[key].beams:
                    beams[b] = _scaled(beams[b], loop.terms[key].band, e)
            loop.reduced[ends] = loop.linear.members(beams)
        member_ends[end] = loop.reduced[ends]
    out = []
    for k in range(len(loop.poses)):
        springs = loop.springs[k]
        loop.linear.place([Spring(s.i, s.j, (0.0,) * 6, s.rows, tag=s.term) for s in springs], at=loop.at[k])
        loads = []
        for d, f in zip(dirs, forces):
            loads.append({loop.tip: np.r_[f * d, 0, 0, 0], loop.work_nodes[k]: np.r_[-f * d, 0, 0, 0]})
        for end in (*ENDS, *BOUNDS):
            A, kept = member_ends[end]
            # a load that drives a free motion marks its own direction free, the others solved (R2 fix batch A: one
            # driven load marked all three)
            ks = [_k(s, end) for s in springs]
            run = _runner(loop, decl, k, springs, A, kept, plate_ks(loop, lambda key: end))
            sol = _lift_off(run, loads, ks, springs, run(loads, ks, range(len(loads))), [end] * len(springs))
            for c, (d, f) in enumerate(zip(dirs, forces)):
                if sol.modes[c] is not None:
                    out.append(Reading(k, end, c, free=_free_words(loop, sol.modes[c], springs)))
                    continue
                if _rounding(sol, c):
                    out.append(Reading(k, end, c, free="a mechanism: only rounding holds it"))
                    continue
                u = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[k]][:3]
                along = float(u @ d)
                across = float(np.linalg.norm(u - along * d))
                out.append(Reading(k, end, c, along, across, term_energy(loop, sol, c, springs)))
    return out


def _rounding(sol, c: int) -> bool:
    """Whether load `c`'s energies are rounding's: a near-mechanism, a free motion only rounding holds (spec §4: an
    outer bound's pinned joints letting the loop move), some element's energy under -1e-6 of their sum."""
    sup = sol.super_energy[c] if sol.super_energy is not None and len(sol.super_energy) else np.zeros(0)
    total = sol.beam_energy[c].sum() + sol.spring_energy[c].sum() + sup.sum()
    return bool(min(sol.beam_energy[c].min(initial=0.0), sol.spring_energy[c].min(initial=0.0),
                    sup.min(initial=0.0)) < -1e-6 * total)


def solved(sol, c: int) -> bool:
    """Whether `solve_pose`'s solution reads direction `c`: solved, its load driving no free motion (each direction
    on its own: R2 fix D, one direction's mechanism blanked the others' terms and first mode) and not a
    near-mechanism (`_rounding`, as `solve_loop` reads it)."""
    return sol is not None and not (sol.modes and sol.modes[c] is not None) and not _rounding(sol, c)


def solve_pose(node, loop: Loop, decl, k: int, end_of=lambda term: "centre", outer: str | None = None,
               spring_end=None, own: bool = False):
    """The loads at pose `k` with each term at the band end `end_of(term key)` (an outer bound for every term when
    `outer`; `spring_end(spring)` a spring's own, a bounded joint's "rigid" or "pinned"): the `LinearSolution`, each
    load that drives a free motion marked in its `modes` (`solved` says which directions read). `own`: the cutter at
    its own stiffness, not its cut's peak (the first mode's shape)."""
    from aicad.kernel.evaluate import placed_direction

    dirs = [np.asarray(placed_direction(node, d), float) for _, d, _ in decl.loads]
    ends = tuple((term.key, {"rigid": "stiff", "pinned": "soft"}.get(outer or end_of(term.key),
                                                                    outer or end_of(term.key)))
                 for term in loop.terms.values() if term.band is not None)
    if ends not in loop.reduced:  # the members' reduction at these ends, once (it is pose-invariant)
        beams = list(loop.frame.beams)
        for key, end in ends:
            for b in loop.terms[key].beams:
                beams[b] = _scaled(beams[b], loop.terms[key].band, end)
        loop.reduced[ends] = loop.linear.members(beams)
    A, kept = loop.reduced[ends]
    springs = loop.springs[k]
    loop.linear.place([Spring(s.i, s.j, (0.0,) * 6, s.rows, tag=s.term) for s in springs], at=loop.at[k])
    loads = [{loop.tip: np.r_[f * d, 0, 0, 0], loop.work_nodes[k]: np.r_[-f * d, 0, 0, 0]}
             for d, (_, _, f) in zip(dirs, decl.loads)]
    ends = [outer or (spring_end(s) if spring_end is not None else end_of(s.term)) for s in springs]
    ks = [_k(s, e, own) for s, e in zip(springs, ends)]
    run = _runner(loop, decl, k, springs, A, kept, plate_ks(loop, lambda key: outer or end_of(key)))
    return _lift_off(run, loads, ks, springs, run(loads, ks, range(len(loads))), ends)


def mode_solve(node, loop: Loop, decl, k: int, loads: list):
    """R3 (spec §3): `loads` at pose `k` on the first mode's stiffness, the one its three figures share: every term at
    its band's centre, the cutter at its own stiffness (not its cut's peak), no lift-off (a mode swings both ways,
    and a unit load's sign is arbitrary). One `Linear.solve`: one factorisation, a back-substitution a load."""
    ends = tuple((term.key, "centre") for term in loop.terms.values() if term.band is not None)
    if ends not in loop.reduced:
        beams = list(loop.frame.beams)
        for key, end in ends:
            for b in loop.terms[key].beams:
                beams[b] = _scaled(beams[b], loop.terms[key].band, end)
        loop.reduced[ends] = loop.linear.members(beams)
    A, kept = loop.reduced[ends]
    springs = loop.springs[k]
    loop.linear.place([Spring(s.i, s.j, (0.0,) * 6, s.rows, tag=s.term) for s in springs], at=loop.at[k])
    ks = [_k(s, "centre", own=True) for s in springs]
    return _runner(loop, decl, k, springs, A, kept, plate_ks(loop, lambda key: "centre"))(loads, ks, range(len(loads)))


def _runner(loop: Loop, decl, k: int, springs: list, A, kept, supers=None):
    """`run(loads, ks, which)`: `Linear.solve` at pose `k`, each load that drives a free motion marked (`keep`). R3:
    no load sits where aicad can't tell whether it drives one (the kinematic reference), so R2's `Undecided`
    rewording is gone; a loop too soft to read is refused `ill-conditioned` by the solver, in its own words. R3: the
    plate superelements at `supers` (`plate_ks`: the band end's coupling)."""
    def run(loads, ks, which):
        return loop.linear.solve(loads, ks, A, kept, keep=True, supers=supers)

    return run


def _motion(loop: Loop, mode, springs=()) -> tuple[str, str | None]:
    """`(what moves, its fix or None)` in a free motion: a guided part sliding along its rails (its drive to
    declare), else the term that moves most in it."""
    for s in springs:
        if "carriage" not in s.extra:
            continue
        rel = mode[s.j][:3] - mode[s.i][:3]
        size = float(np.linalg.norm(rel))
        if size > 0.5 * float(np.abs(mode[:, :3]).max()) and abs(float(rel @ np.asarray(s.rows[0]))) > 0.99 * size:
            plate = s.term.split(" on ")[0]
            return (f"{plate} slides along its rails", f"declare its drive (mech.BallScrewPair with its nut screwed "
                                                       f"to {plate} and its fixed support to the rails' part)")
    peak, what = 0.0, "the loop"
    for term in loop.terms.values():
        ends = [n for b in term.beams for n in (loop.frame.beams[b].i, loop.frame.beams[b].j)]
        if term.plate is not None:  # R3: a superelement's nodes
            ends += list(term.plate.super.nodes)
        for n in ends:
            amp = float(np.linalg.norm(mode[n][:3]))
            if amp > peak:
                peak, what = amp, term.key
    return f"{what} moves", None


def _free_words(loop: Loop, mode, springs=()) -> str:
    """A mechanism's words: a guided part sliding along its rails with nothing driving it (spec §4 "Errors"), else
    the term that moves most in it (`_motion`)."""
    what, fix = _motion(loop, mode, springs)
    return f"{what} with nothing holding it: {fix}" if fix else f"a mechanism: {what} freely"


# --- the check --------------------------------------------------------------------------------------------------------


def measure_tip_ok(node, decl, profile, declared=()):
    """`decl` (a `TipOk`) on `node`'s placed children: the loop, its solves and the verdict (Task 7 words it). R3
    (spec §5): each `measured=` dial's fit (`kernel.tip_calibrate`), its direction solved and read on its own loop, the
    joints on the fit's interval; a dial it can't take fails the check with its code."""
    from aicad.kernel.measure import _result

    try:
        loop = build_loop(node, decl, profile, declared)
    except LoopError as err:
        return _result(node, decl, FAIL, err.message, code=err.code)
    calibrated = {}
    if getattr(decl, "measured", ()):  # R3 (spec §5): each dial's fit, its direction read on its own loop
        from aicad.kits.mech.kernel import tip_calibrate as tc

        for dial in decl.measured:
            try:
                got = tc.fit(node, loop, decl, dial)
            except tc.CalibrationError as err:
                return _result(node, decl, FAIL, err.message, code=err.code, inputs=loop.inputs)
            calibrated[got.direction] = (tc.calibrated(loop, got), got)
    if not calibrated:
        readings = solve_loop(node, loop, decl)
    else:  # each direction solved once: the uncalibrated on the loop, a calibrated one on its own (read back as c)
        rest = [c for c in range(len(decl.loads)) if c not in calibrated]
        runs = [(loop, rest)] if rest else []
        runs += [(own, [c]) for c, (own, _) in calibrated.items()]
        readings = []
        for on, which in runs:
            for r in solve_loop(node, on, dataclasses.replace(decl, loads=tuple(decl.loads[c] for c in which))):
                r.direction = which[r.direction]
                readings.append(r)
    from aicad.kits.mech.kernel.tip_report import report

    return report(node, decl, loop, readings, profile, calibrated=calibrated)


def band_of(readings: list, direction: int, end: str) -> tuple[float, int] | None:
    """The worst (largest) tip motion along `direction` at `end` over the poses, and the pose; None when any pose is
    a mechanism there (`free_at` names it): a mechanism pose is never dropped from the band (R2 fix batch A: a loop
    free at some poses was judged on the others, and its soft end could pass)."""
    got = [(r.delta, r.pose) for r in readings if r.direction == direction and r.end == end]
    if not got or free_at(readings, direction, end) is not None:
        return None
    return max(got)


def free_at(readings: list, direction: int, end: str) -> Reading | None:
    """The first pose's reading along `direction` at `end` that is a mechanism, or None."""
    return next((r for r in readings if r.direction == direction and r.end == end and r.free), None)


def run_tip_ok(node, decl, call):
    """`tip_ok`'s measurer (`aicad.checks.Measured`): the tip's and the work's parts named, the slides exported (A1),
    then measured on the checking node's flat view."""
    from aicad.kernel.measure import _child, _exported
    from aicad.kernel.units import view

    _child(node, decl.tip.owner, decl)
    _child(node, decl.work, decl)
    for slide in decl.slides:
        _exported(node, slide, decl)
    return measure_tip_ok(view(node), decl, call.profile, call.declared)
