"""The loads `holds` checks (E1 spec §2), generated from the model: a belt's span tension at its wraps and
clamps, each part's weight at its centre of mass (gravity the built root's -z), a `drives` check's peak force at the
moved mass's centre, and the agent's own `Load`s; each carried to the path through what joins the parts
(`kernel.connections`), and the supports that hold the path. Working units N, mm, N·mm."""
import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from aicad.core.part import port_origin
from aicad.core.units import Quantity, record_text
from aicad.kernel.evaluate import Built, placed_direction, port_frame
from aicad.kernel.units import unit_of
from aicad.traits import capable, has
from aicad.core.units import newtons_record as _n

G_MM = 9806.65  # mm/s², standard gravity (G2b's `drive_data.G`)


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


@dataclass(eq=False)
class Carried:
    """A load where it reaches the path: on `holder` (a path part) at `point`, `force` and `moment`, carried
    through `via` (the children between, in order); `of` the load it came from."""

    holder: str
    point: np.ndarray
    force: np.ndarray
    moment: np.ndarray
    via: tuple
    of: PointLoad


def child_of(node: Built, part) -> str | None:
    """The name of `node`'s child that is `part` or holds it (A1: a flat view's unit, by path)."""
    return unit_of(node, part)


def units_of(node: Built, part) -> list[str]:
    """The names of `node`'s children that stand for `part` (A1): the one that is it or holds it; else, for a part
    pattern, its instances', and for a sub-assembly the flat view replaced by its units, each unit below it, in
    order; [] when none is."""
    own = child_of(node, part)
    if own is not None:
        return [own]
    if hasattr(part, "instances"):
        return [k for i in part.instances for k in units_of(node, i)]
    out = []
    for key, b in node.children.items():
        p = b.part
        while p is not None and p is not node.part and p is not part:
            p = p.__dict__.get("_owner")
        if p is part:
            out.append(key)
    return out


def holder_at(node: Built, port, point) -> str | None:
    """The child standing for `port`'s part that holds `point` (its origin): the part the port is declared on (A1
    a forwarded port's own, `port_origin`), else its owner's; of a sub-assembly's units (A1) the nearest
    to it only when that part is itself a sub-assembly (a neighbour touching the port never wins a tie)."""
    keys = units_of(node, port_origin(port).owner) or units_of(node, port.owner)
    if len(keys) <= 1:
        return keys[0] if keys else None
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt

    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*(float(x) for x in point))).Vertex()

    def gap(key):
        d = BRepExtrema_DistShapeShape(vertex, node.children[key].shape)
        return d.Value() if d.IsDone() and d.NbSolution() > 0 else float("inf")

    return min(keys, key=gap)


def belt_name(node: Built, belt) -> str:
    """A belt as a case, a message and a record name it: its path below `node` (A1: `x.belt`, so two placed copies
    are two), else its own name."""
    return child_of(node, belt) or belt.name


def belt_forces(node: Built, belt, tension: float, case: str) -> list[PointLoad]:
    """`belt`'s span tension `tension` (N) on each wrap (the two spans' pulls, at the wrap's centre) and each clamp
    (its span's pull, at its exit point): sustained. The pulls of one belt balance."""
    from aicad.kernel.belts import solve_belt, wrap_frame

    solved = solve_belt(node, belt)
    plane, spans = solved.plane, solved.path.spans
    name = belt_name(node, belt)

    def unit(a, b):
        d = np.asarray(plane.dir3(np.subtract(b, a) / max(np.linalg.norm(np.subtract(b, a)), 1e-12)))
        return d / np.linalg.norm(d)

    out = []
    for k, w in enumerate(belt.wraps):
        inc, outg = (spans[k], spans[k + 1]) if not belt.closed else (spans[k - 1], spans[k])
        pull = tension * (unit(inc.end, inc.start) + unit(outg.start, outg.end))
        origin, _ = wrap_frame(node, w)
        out.append(PointLoad(child_of(node, w.part), np.asarray(origin, float), pull, np.zeros(3), "sustained", case,
                         f"{name}'s {_n(tension)} spans on {w.spec.label}"))
    for i, end in enumerate(solved.ends):
        span = spans[0] if i == 0 else spans[-1]
        a, b = (span.start, span.end) if i == 0 else (span.end, span.start)
        out.append(PointLoad(child_of(node, end.owner), np.asarray(plane.to3(end.point), float), tension * unit(a, b),
                         np.zeros(3), "sustained", case, f"{name}'s {_n(tension)} span at {end.port}"))
    return out


def weight_forces(node: Built, reader, names, case: str = "weight") -> list[PointLoad]:
    """Each child's (of `names`) weight at its centre of mass, along the world's -z: sustained."""
    from aicad.kernel.mass import mass_and_centre

    out = []
    for name in names:
        b = node.children[name]
        grams, centre = mass_and_centre([b], reader.profile)
        if centre is None or grams <= 0:
            continue
        out.append(PointLoad(name, np.asarray(centre, float), np.array((0.0, 0.0, -grams / 1000 * G_MM / 1000)),
                         np.zeros(3), "sustained", case, f"{name}'s weight, {record_text(Quantity(grams, 'mass'))}"))
    return out


def drive_forces(node: Built, decl, reader, case: str) -> list[PointLoad]:
    """A `drives` check's peak force, m·a plus its slide's friction (the check's own figures: m its moved mass and,
    driven by its belt, the band's, all of which moves at its speed), at the moved parts' centre along the slide:
    short. also the weight along a slide off level and its `force=` along the slide: what the drive
    pushes through its screw or belt into the frame. Batch 7 (audit I1): a counterbalance (`counter=`) is not taken
    off: it reacts on the frame through its own anchor, relieving the screw, not the frame, so the frame carries
    m·(g + a) + friction + the force whatever it is (drives' thrust, torque and holding rules count it)."""
    from aicad.kernel.mass import mass_and_centre
    from aicad.kits.mech.kernel.sizing_measured import _axis

    axis = _axis(node, decl, reader)  # drives' own figures: the moved mass, friction, weight and force along it
    _, centre = mass_and_centre([n for p in decl.slide.moving for n in reader.nodes(p)], reader.profile)
    v = np.asarray(axis.v, float)
    peak = axis.grams / 1000 * decl.accel.value / 1000 + axis.fric + axis.rise + axis.external
    words = "m·a + friction"
    if axis.rise:
        words += " + the weight along it"
    if axis.external:
        words += " + its force= along the slide"
    if decl.counter is not None and decl.counter.value > 0:
        words += ("; its counter= relieves the screw, not the frame" if axis.rise else
                  "; its counter= not counted: the slide is level, with no weight along it to offset")
    return [PointLoad(child_of(node, decl.slide.part), np.asarray(centre, float), peak * v, np.zeros(3), "short", case,
                  f"{decl.label}'s peak {_n(peak)} ({words})")]


def _placed(node: Built, vector) -> np.ndarray:
    """A vector in `node`'s own axes in world axes (`placed_direction`, its size kept)."""
    v = np.asarray(vector, float)
    size = float(np.linalg.norm(v))
    return np.zeros(3) if size < 1e-12 else np.asarray(placed_direction(node, tuple(v / size)), float) * size


def load_direction(node: Built, port) -> tuple:
    """The unit direction (world, as placed) a load of one force on `port` acts along: the port's `load=`, in its own
    part's axes with every placement above it applied, else into its face (-n)."""
    whole = node.whole or node  # A1: the tree as evaluated (a sub-assembly's own port)
    if port.load is None:
        d = tuple(-c for c in port_frame(whole, port).n)
    else:
        owner = _node_of(whole, port.owner)
        if owner is None:
            owner = node.children[holder_at(node, port, port_frame(whole, port).origin)]
        d = placed_direction(owner, port.load)
    size = math.hypot(*d)
    return tuple(c / size for c in d)


def user_force(node: Built, load, case: str, axes: Built | None = None) -> PointLoad:
    """A `Load` as a `PointLoad`: along its port's `load=` direction (else into its face, -n) or as given (x, y, z), and
    its moment, in the axes of the assembly that declared it (audit I2: `axes`, default `node`), placed into
    the world's as every port and the gravity are."""
    from aicad.structure.holds import LoadError

    frame = port_frame(node.whole or node, load.port)  # A1: the tree as evaluated (a sub-assembly's own port)
    holder = holder_at(node, load.port, frame.origin)  # A1: a sub-assembly's port, on its unit there
    if holder is None:
        raise LoadError(f"Load({load.port}): its part is not in this assembly: a load on no port; load a port of a "
                        f"part this assembly holds", source=load.source)
    axes = node if axes is None else axes
    if isinstance(load.force, tuple):
        f = _placed(axes, [q.value for q in load.force])
    else:
        f = load.force.value * np.asarray(load_direction(node, load.port), float)
    moment = np.zeros(3) if load.moment is None else _placed(axes, [t.value * 1000 for t in load.moment])  # N·mm
    return PointLoad(holder, np.asarray(frame.origin, float), f, moment, load.kind, case, f"the Load on {load.port}")


def _node_of(b: Built, part) -> Built | None:
    """The placed node of `part` in `b`'s tree."""
    if b.part is part:
        return b
    for c in b.children.values():
        got = _node_of(c, part)
        if got is not None:
            return got
    return None


def _structural(graph, name: str) -> bool:
    """Whether loads may pass through child `name`: not a belt (its band touches its pulleys and clamps)."""

    return not has(graph.kids[name].part, "belt")


def entry(link) -> np.ndarray:
    """Where a link joins two children: its screws' centroid, else its largest contact's centre, else its touch,
    else its first sliding joint, else its joint's anchor."""
    if link.screws:
        return np.mean([s.point for s in link.screws], axis=0)
    if link.contacts:
        return np.asarray(max(link.contacts, key=lambda c: c.area).centre, float)
    if link.touch is not None:
        return np.asarray(link.touch.point, float)
    if link.slides:
        return np.asarray(link.slides[0].point, float)
    return np.asarray(link.jointed.point, float)


def carry(graph, force: PointLoad, path: set) -> list[Carried]:
    """Where `force` reaches the path: on its own part when that is on it; else on the path parts reached in the
    fewest steps through the parts off it that hang on it (belts left out; a part off the path that stands on feet is
    ground: a load reaching it goes to the floor, not the path); one holder, at the load's own point (an arm to it);
    several, the load (its force and its moment) shared between them at the links that enter their parts: where
    every such link is a screw group, as the least wrench that keeps its resultant (R2, `split`: a tool's cut split
    between two rails' screws keeps its lever); else equally (E1: a rod across two towers is simply supported by
    them, and a press fit or a sliding joint carries no moment about its own axis); none: []."""
    if force.part in path:
        return [Carried(force.part, force.point, force.force, force.moment, (), force)]
    if stands(graph, force.part, path):
        return []
    seen, queue, found, depth_found = {force.part: ()}, deque([force.part]), [], None
    while queue:
        cur = queue.popleft()
        chain = seen[cur]
        if depth_found is not None and len(chain) >= depth_found:
            break
        for nb in graph.neighbours(cur):
            if nb in seen or not _structural(graph, nb):
                continue
            if nb in path:
                found.append((nb, chain + (cur,)))
                depth_found = len(chain) + 1
                continue
            if stands(graph, nb, path):
                continue
            seen[nb] = chain + (cur,)
            queue.append(nb)
    if not found:
        return []
    if len(found) == 1:
        holder, chain = found[0]
        return [Carried(holder, force.point, force.force, force.moment, chain, force)]
    links = [graph.link(chain[-1], h) for h, chain in found]
    at = [entry(link) for link in links]
    if all(link.screws for link in links):  # R2: screw groups carry moments: the least wrench that keeps it
        shares = split(np.asarray(force.point, float), force.force, force.moment, at)
    else:  # E1: a press fit, a contact or a sliding joint does not: equal shares of the force and the moment
        share = 1.0 / len(found)
        shares = [(force.force * share, force.moment * share)] * len(found)
    return [Carried(h, p, f, m, chain, force) for (h, chain), p, (f, m) in zip(found, at, shares)]


def split(point, force, moment, at: list) -> list:
    """R2 (spec §5): a load (`force`, `moment` at `point`) shared between holders entered at the points `at`, as the
    least wrench that keeps its resultant: each share `(f, m)`, Σf = force and Σ(m + (p − point) × f) = moment,
    minimising Σ|f|² + Σ|m|²/(L/10)² (L the holders' spread, so it is scale-free: a share's moment costs as much as
    a force at a tenth of the spread, design choice. Forces before moments: a moment the holders' forces can carry as
    a couple goes mostly as forces, and the part about the line through two holders stays a moment). Equal
    halves of the force with no moment (E1) dropped the lever of a tip load split between two rails' screws: 4.3N·m of
    the 30N cut's 143.5mm along Y."""
    n = len(at)
    pts = [np.asarray(p, float) for p in at]
    # its weight's length, floored at a thousandth of the load's longest lever (and 1µm): holders at one point carry
    # the moment as moments, well conditioned (fuzz: 6e-46mm apart weighed the moment columns under lstsq's cut-off
    # and lost half the force)
    lever = max(float(np.linalg.norm(p - point)) for p in pts)
    spread = max(max((float(np.linalg.norm(a - b)) for a in pts for b in pts), default=0.0), 1e-3 * lever, 1e-3)
    A = np.zeros((6, 6 * n))
    for i, p in enumerate(pts):
        r = p - point
        A[:3, 6 * i:6 * i + 3] = np.eye(3)
        A[3:, 6 * i:6 * i + 3] = np.array([[0.0, -r[2], r[1]], [r[2], 0.0, -r[0]], [-r[1], r[0], 0.0]])
        A[3:, 6 * i + 3:6 * i + 6] = np.eye(3)
    w = np.tile(np.r_[np.ones(3), np.full(3, spread / 10.0)], n)  # x = W y, minimise |y|²: |m|²/(L/10)²
    y = np.linalg.lstsq(A * w, np.r_[force, moment], rcond=None)[0]
    x = w * y
    return [(x[6 * i:6 * i + 3], x[6 * i + 3:6 * i + 6]) for i in range(n)]


@dataclass(eq=False)
class GroundHold:
    """A support: path part `holder` held at `point` by the ground, through a tie in `frame` (rows) holding `dofs` (0-2
    along, 3-5 about its rows) in the rigid bound and `pinned_dofs` in the pinned one (a row of screws is free to
    turn about its line, one screw every way); `what` it is (a foot, a part standing on feet, a Support); `by` the
    part off the path that holds it, and the `screws` (and the `contact` they pass through) of its screw group there,
    if any; `rated`: its screws are rated from its reaction (an explicit `Support(<part>)`)."""

    holder: str
    point: np.ndarray
    dofs: tuple
    pinned_dofs: tuple
    what: str
    foot: bool = False
    frame: tuple = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    by: str = ""
    screws: tuple = ()
    contact: object = None
    rated: bool = False


def held_at(graph, p: str, nb: str, what: str) -> list[GroundHold]:
    """The supports where path part `p` joins `nb` (a part off the path that holds it): one per screw group (the
    screws through one contact patch: fixed in the rigid bound; pinned, free to turn about a row's line, or every way
    for one screw), else one at the link (held in place, free to turn in the pinned bound). A1: a sliding joint
    holds only across its axis (force, and moment with the joints rigid), never along it or about it: a link of
    sliding joints alone is held so at each, and a linear bearing riding a rod holds `p` as its ride does (the Task 8
    they held a carriage along its rods)."""
    from aicad.kernel.frame_model import _group, _joint

    link = graph.link(p, nb)
    if link.slides and not (link.screws or link.contacts or link.touch or link.jointed):
        return [_slid_held(p, s.point, s.axis, what, nb) for s in link.slides]
    rides = _rides_on(graph, nb)
    if rides:
        return [_slid_held(p, entry(link), rides[0].axis, what, nb)]
    out = []
    for screws, contact in _group(link.screws, link.contacts):
        j = _joint(p, nb, screws, contact)
        out.append(GroundHold(p, j.point, (0, 1, 2, 3, 4, 5), j.held("pinned"), what, frame=j.frame, by=nb,
                        screws=tuple(screws), contact=contact))
    if not out:
        out.append(GroundHold(p, entry(link), (0, 1, 2, 3, 4, 5), (0, 1, 2), what, by=nb))
    return out


def _slid_held(p: str, point, axis, what: str, nb: str) -> GroundHold:
    """A support through a sliding joint along `axis`: across it only, its rows the joint's (`frame_model`'s slide
    bond: (1, 2, 4, 5) rigid, (1, 2) pinned)."""
    from aicad.kernel.frame_model import _frame_of

    return GroundHold(p, np.asarray(point, float), (1, 2, 4, 5), (1, 2), what, frame=_frame_of(axis), by=nb)


def _rides_on(graph, name: str) -> list:
    """The sliding joints child `name` rides on when it is a linear bearing (A1): each `Slid` of it on a rod."""
    if not capable(graph.kids[name].part, "rod-runner"):
        return []
    return [s for nb in graph.neighbours(name) for s in graph.link(name, nb).slides if s.bearing]


def is_joint(graph, name: str, path) -> bool:
    """Whether child `name`, off the path, is a joint between two path parts rather than a support: a linear bearing
    riding a path rod and held in another path part (`structure._through_bearings` joins them by it)."""
    rides = [nb for nb in graph.neighbours(name) if nb in path and any(s.bearing for s in graph.link(name, nb).slides)]
    return bool(rides) and any(nb in path and nb not in rides for nb in graph.neighbours(name))


def default_supports(graph, path: set) -> list[GroundHold]:
    """The feet under the path (each `aicad.parts.Foot` touching a path part: held in place at its contact), then
    the parts off the path that stand on feet (each held where it joins the path: `held_at`)."""
    out = []
    for p in sorted(path):
        for nb in graph.neighbours(p):
            if nb in path or not _structural(graph, nb) or is_joint(graph, nb, path):
                continue
            if has(graph.kids[nb].part, "foot"):
                out.append(GroundHold(p, entry(graph.link(p, nb)), (0, 1, 2), (0, 1, 2), f"the foot {nb}", foot=True))
            elif stands(graph, nb, path):
                out += held_at(graph, p, nb, f"{nb} (it stands on feet)")
    return out


def stands(graph, start: str, path: set) -> bool:
    """Whether the child `start`, off the path, stands on feet: a Foot itself, or one reached through parts off the
    path (memoised on the graph for this path)."""
    memo = graph.__dict__.setdefault("_stands", {})
    key = (start, frozenset(path))
    if key in memo:
        return memo[key]
    seen, queue, found = {start}, deque([start]), False
    while queue and not found:
        cur = queue.popleft()
        if has(graph.kids[cur].part, "foot"):
            found = True
            break
        for nb in graph.neighbours(cur):
            if nb not in seen and nb not in path and _structural(graph, nb):
                seen.add(nb)
                queue.append(nb)
    memo[key] = found
    return found


def neighbour_supports(graph, path: set) -> list[GroundHold]:
    """Every part off the path that joins it, held where it joins (`held_at`): the fallback when nothing stands on
    feet."""
    out = []
    for p in sorted(path):
        for nb in graph.neighbours(p):
            if nb not in path and _structural(graph, nb) and not is_joint(graph, nb, path):
                out += held_at(graph, p, nb, nb)
    return out


def balanced(forces) -> bool:
    """Whether loads balance: their resultant force and moment (about the origin) vanish, to 1e-6 of their size."""
    if not forces:
        return True
    F = sum(f.force for f in forces)
    M = sum(f.moment + np.cross(f.point, f.force) for f in forces)
    size = sum(np.linalg.norm(f.force) for f in forces) or 1.0
    reach = max(np.linalg.norm(f.point) for f in forces) or 1.0
    return np.linalg.norm(F) <= 1e-6 * size and np.linalg.norm(M) <= 1e-6 * size * reach
