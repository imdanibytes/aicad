"""A drag chain re-solved where its slide puts it (the cnc kit's flexible body, `aicad.flexible`): a
`cnc.DragChain` is drawn whole, its lower run from its fixed end to its bend, the bend, and its upper run back to its
moving end, at the moving end's place `position` from mid-stroke (its fixed end). A sweep moves the moving end with
the carriage (`aicad.checks.Roll`: twice the bend's motion, along the chain's runs) and builds the chain there, as
`kits.mech.kernel.belts` re-solves a band: the same `DragChain.build`, at that place, never a rigid copy of the chain as built
(its runs change length). `ChainBody` is its re-solver: where a step puts it, its tray and its mounts proved clear
once over the whole sweep, its bound between the steps, its lines along its own slide, and what a sweep says of
them."""
import math

from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad import flexible
from aicad.checks import short_name
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, mm
from aicad.kernel.evaluate import Built, own_body
from aicad.kernel.flexible_body import FlexibleBody, Resting
from aicad.kernel.measure.sweep_hints import still_and_mover
from aicad.kernel.tagged import TagTable, TaggedShape
from aicad.kernel.units import rel
from aicad.traits import has

PARALLEL = 1e-6  # |sin| between a chain's runs and its slide's travel under which they run along each other
RANGE_TOL = 1e-6  # mm: a moving end this far past ±stroke/2 is at its end (a sweep's rounding)


def runs_along(built: Built) -> tuple:
    """The chain's own +x (along its runs, from its fixed end to its bend) in the world, as built."""
    from OCP.gp import gp_Vec

    v = gp_Vec(1.0, 0.0, 0.0)
    if built.placement is not None:
        v = v.Transformed(built.placement)
    return (v.X(), v.Y(), v.Z())


def up_from_tray(built: Built) -> tuple:
    """The chain's own +z (up off its tray) in the world, as built."""
    from OCP.gp import gp_Vec

    v = gp_Vec(0.0, 0.0, 1.0)
    if built.placement is not None:
        v = v.Transformed(built.placement)
    return (v.X(), v.Y(), v.Z())


def _direction(v) -> str:
    """A direction as `(1, 0, 0)`: unit length, its largest component positive (a line, not a sense)."""
    size = math.sqrt(sum(c * c for c in v)) or 1.0
    sign = -1.0 if max(v, key=abs) < 0 else 1.0
    return "(" + ", ".join(f"{round(sign * c / size, 3) + 0.0:g}" for c in v) + ")"


def travel_of(built: Built, travel, decl) -> float:
    """How far `travel` (a world vector: the slide's motion of the moving end) moves the moving end along the
    chain's runs (mm, + toward its bend). A travel across the runs is refused (`bad-check-args`): the chain's runs
    lie along its slide, or it cannot follow it."""
    x = runs_along(built)
    size = math.sqrt(sum(c * c for c in travel))
    along = sum(a * b for a, b in zip(travel, x))
    if size > 1e-9 and math.sqrt(max(size * size - along * along, 0.0)) > PARALLEL * size:
        chain = built.part
        raise ModelError(f"{chain.path}'s runs lie along {_direction(x)}, but its slide moves its moving end along "
                         f"{_direction(travel)}: a drag chain follows its slide along its runs; place it with its own "
                         f"x along the slide (DragChain(...).at(..., turn=...), or axis=)", path=chain.path,
                         code="bad-check-args", source=getattr(decl, "source", None))
    return along


def outside(chain, q: float, flips: bool = False) -> str | None:
    """Why a moving end at `q` (mm from mid-stroke along its runs) is past the chain's stroke, else None. `flips`
    (its slide's travel put it there, from its `place` as built): where the place's other sign puts it within the
    stroke, the sign is the fault (a chain laid end for end, its position along its
    own +x, which the turn points against the slide), so the fix leads: reverse=True, or dropping it."""
    half = chain.stroke.value / 2
    if abs(q) <= half + RANGE_TOL:
        return None
    past = f"moving end is {Quantity(q, 'length')} from mid-stroke, past its stroke's ±{Quantity(half, 'length')}"
    other = q - 2 * chain.place.value  # the same travel from the place built with its other sign
    if flips and abs(other) <= half + RANGE_TOL and abs(other - q) > RANGE_TOL:
        negated = Quantity(-chain.position.value + 0.0, "length")
        if chain.reverse:
            fix = (f"{chain.path}'s reverse=True reads position= against its slide: drop reverse=True (it is for a "
                   f"chain laid end for end, turn=180*deg) or position={negated}")
        else:
            fix = (f"{chain.path}'s position= runs against its slide: DragChain(..., reverse=True) (a chain laid end "
                   f"for end, turn=180*deg, takes the slide's position as is) or position={negated}")
        return f"{fix}: its {past}; with position= negated, {Quantity(other + 0.0, 'length')}, within it"
    need = 2 * math.ceil(abs(q) - 1e-9)
    return (f"{chain.path}'s {past}: a longer stroke (DragChain(..., stroke={need}*mm), its fixed end at the "
            f"travel's middle), or its moving end built where the slide is (position=)")


def chain_at(built: Built, q: float, store: dict) -> Built:
    """The chain of `built` (a `DragChain` unit as placed) built whole with its moving end at `q` (mm from
    mid-stroke), placed where `built` is, as it is measured: its closed envelope (`cnc.chains.ChainEnvelope`, R1's
    solid; W1 review fix, soundness 3: the open channel it is drawn as let a part dip into it unmet); its local body
    made once per place (`store`, a sweep's)."""
    from aicad.kits.cnc.chains import ChainEnvelope

    chain = built.part
    half = chain.stroke.value / 2
    q = max(-half, min(half, q))  # a sweep's rounding at the stroke's end (`outside` refuses past it)
    key = (id(chain), round(q, 9))
    if key not in store:
        part = ChainEnvelope(spec=chain.spec, stroke=chain.stroke, pitch=chain.pitch, position=q * mm)
        part.record()
        local = Built(chain, own_body(part).body)
        store[key] = local if built.placement is None else local.moved(built.placement)
    return store[key]


def envelope_of(built: Built, store: dict) -> Built:
    """`built` (a `DragChain` unit) as a check measures it: its closed envelope where it is built (`chain_at` at
    its `position`)."""
    return chain_at(built, built.part.place.value, store)


def bracket_boxes(chain, q0: float, q1: float, end: str) -> list[tuple[tuple, tuple]]:
    """W1 Task 9b: the boxes `(low corner, high corner)`, in the chain's own frame, that hold its closed envelope
    (`chain_at`) at every place of its moving end from `q0` to `q1` (mm from mid-stroke, q0 <= q1), as its `end`
    bracket ("fixed" or "moving") sees it: from the fixed bracket the chain stands where it is; from the moving one
    each place is moved back by its moving end's travel from where it is built (`chain.position`). Each run is one
    box over every place it reaches (exact: a run's places are intervals that overlap as it rolls), the bend one box
    from its nearest place to its farthest place's outside, the chain's full height and width (its ring's hole
    filled: conservative). Every box stops `END_GAP` short of the bracket's port, as the chain does."""
    from aicad.kits.cnc.chains import END_GAP

    s = chain.spec
    r, h, w, gap = s.r.value, s.outer_h.value, s.outer_w.value, END_GAP.value
    b0, b1 = (chain._bend_at(q) for q in (q0, q1))  # the bend from the fixed end, b0 <= b1
    if end == "moving":
        at = chain.place.value
        d0, d1 = b0 - q0 + at, b1 - q1 + at  # the bend, each place moved back to the moving end's built one: d1 <= d0
        runs, bend = [(at - q1 + gap, d0, 0.0), (at + gap, d0, 2 * r)], (d1, d0 + r + h / 2)
    else:
        runs, bend = [(gap, b1, 0.0), (q0 + gap, b1, 2 * r)], (b0, b1 + r + h / 2)
    out = [((x0, -w / 2, z0), (x1, w / 2, z0 + h)) for x0, x1, z0 in runs if x1 > x0]
    return out + [((bend[0], -w / 2, 0.0), (bend[1], w / 2, 2 * r + h))]


MOUNT_TOUCH = 1.0  # mm: a part this close to a bracket's box (`bracket_box`) as built holds that bracket (aicad's own)


def bracket_box(chain, end: str) -> tuple[tuple, tuple]:
    """The box `(low corner, high corner)`, in the chain's own frame as built, where its `end`
    bracket ("fixed" or "moving") holds it: the chain's section from its bracket's port to its end `END_GAP` past
    it, grown `MOUNT_TOUCH` all round. A part touching it that moves with the bracket is the chain's mount, as one
    jointed to the port is (`DragChain.mounts`)."""
    from aicad.kits.cnc.chains import END_GAP

    s = chain.spec
    r, h, w, gap, t = s.r.value, s.outer_h.value, s.outer_w.value, END_GAP.value, MOUNT_TOUCH
    x, z = (chain.place.value, 2 * r) if end == "moving" else (0.0, 0.0)
    return (x - t, -w / 2 - t, z - t), (x + gap + t, w / 2 + t, z + h + t)


def extent_along(built: Built, qs, v, store: dict) -> tuple[float, float]:
    """The chain's extent along the world direction `v` over its moving end's places `qs` (each end of a range:
    its ends and its bend move one way as the moving end does, so the two ends' boxes hold every place between)."""
    from aicad.kernel.faces import bounds

    lo, hi = math.inf, -math.inf
    for q in qs:
        x0, y0, z0, x1, y1, z1 = bounds(chain_at(built, q, store).shape)
        for c in ((x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)):
            d = sum(p * w for p, w in zip(c, v))
            lo, hi = min(lo, d), max(hi, d)
    return lo, hi


# --- the chain in a sweep (`aicad.flexible`'s rolled body) -----------------------------------------------------------

TRAY_LIFT = 0.01  # mm: a drag chain is swept against its tray lifted this far off it (its lower run rests on it)
TRAY_HINT = 1.0  # mm: a contact this close to a drag chain's underside may be its lower run on its tray
GRID_WORDS = "; a drag chain's width along its own slide its height (its bend's thickness, its least)"


def is_chain(part) -> bool:
    """Whether `part` is re-solved by `ChainBody` (a `DragChain`, `aicad.flexible`)."""
    return flexible.rolled(part) and isinstance(flexible.body(part), ChainBody)


def _memo(store: dict, which: str) -> dict:
    """The chains' own memo `which` in a sweep's shared store (`Bands.store`, or a box of slides' `shared`): its
    shapes (`(chain id, place)` -> the chain built there) and units (`(path, place)` -> its `Unit`)."""
    return store.setdefault("rolled_memo", {}).setdefault(which, {})


def chain_place(bands, name: str, moves: dict, key) -> tuple:
    """The drag chain `name`'s moving end's place at `moves` (mm from mid-stroke: as built, its `place`, plus its
    slide's travel along its runs, `travel_of`) and its rigid transform (another slide carrying it); a place past its
    stroke raises `BandBroken` at `key`'s label, naming reverse=True where the place's other sign fits."""
    from aicad.kernel.flexible_body import BandBroken

    built = bands.rolled[name]
    rolled = getattr(moves, "rolls", {}).get(name)
    if rolled is None:
        return built.part.place.value, moves.get(name)
    rigid, travel = rolled
    q = built.part.place.value + travel_of(built, travel, bands.decl)
    why = outside(built.part, q, flips=True)
    if why is not None:
        label = bands._label(key)
        raise BandBroken(label, f"at {label}, {why}", expected=f"{short_name(built.part)}'s moving end within "
                          f"its stroke at every step")
    return q, rigid


def chain_unit(bands, name: str, q: float):
    """The drag chain `name` built whole with its moving end at `q`, as a `Unit` (made once per place)."""
    from aicad.kernel.measure.distance import Unit

    units = _memo(bands.store, "units")
    k = (name, round(q, 9))
    if k not in units:
        units[k] = Unit(chain_at(bands.rolled[name], q, _memo(bands.store, "shapes")), divide=False)
    return units[k]


def tray_envelope(bands, name: str, q0: float, q1: float):
    """The drag chain `name`'s whole sweep with its moving end from `q0` to `q1`, as one unit that
    holds it: the chain at each end (its lower run longest at one, its upper run's far end at the other) and a box
    from its bend's nearest place to its farthest place's outside, its full height and width (each place's bend
    lies in it, its ring's hole filled: conservative, for its tray alone, under it)."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    from aicad.kernel.common import compound
    from aicad.kernel.measure.distance import Unit

    units = _memo(bands.store, "units")
    k = (name, "tray", round(q0, 9), round(q1, 9))
    if k not in units:
        built = bands.rolled[name]
        chain, s = built.part, built.part.spec
        ends = [chain_at(built, q, _memo(bands.store, "shapes")) for q in (q0, q1)]
        b0, b1 = (chain._bend_at(q) for q in (q0, q1))
        r, h, w = s.r.value, s.outer_h.value, s.outer_w.value
        box = BRepPrimAPI_MakeBox(gp_Pnt(b0, -w / 2, 0.0), gp_Pnt(b1 + r + h / 2, w / 2, 2 * r + h)).Shape()
        if built.placement is not None:
            box = box.Moved(TopLoc_Location(built.placement))
        whole = compound([e.shape for e in ends] + [box])
        units[k] = Unit(Built(chain, TaggedShape(whole, TagTable({}))), divide=False)
    return units[k]


def bracket_envelope(bands, name: str, q0: float, q1: float, end: str):
    """The drag chain `name`'s whole sweep with its moving end from `q0` to `q1`, as its `end` bracket ("fixed" or
    "moving") sees it (W1 Task 9b: a mount there moves with it), placed where the chain is built: one unit of
    `bracket_boxes`' boxes (each run's places, the bend's, the ring's hole filled)."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    from aicad.kernel.common import compound
    from aicad.kernel.measure.distance import Unit

    units = _memo(bands.store, "units")
    k = (name, "mount", end, round(q0, 9), round(q1, 9))
    if k not in units:
        built = bands.rolled[name]
        whole = compound([BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(*hi)).Shape()
                           for lo, hi in bracket_boxes(built.part, q0, q1, end)])
        if built.placement is not None:
            whole = whole.Moved(TopLoc_Location(built.placement))
        units[k] = Unit(Built(built.part, TaggedShape(whole, TagTable({}))), divide=False)
    return units[k]


def _within(path: str, part) -> bool:
    from aicad.kernel.measure.sweep_bands import _within as within

    return within(path, part)


def _rests(node: Built, decl, bands, x: Built, y: Built, steps: list, units: dict) -> tuple[str, str] | None:
    """`(chain path, tray path)` when `x`, `y` are a drag chain and its tray, moved alike at every step
    but for the chain's own slide's roll (`_same_rigid`: a slide carrying both, or none), and the tray clear of the
    chain's whole sweep lifted `TRAY_LIFT` off it (`tray_envelope`); else None (swept step by step)."""
    from aicad.kernel.measure.distance import node_axis, placed_unit
    from aicad.kernel.measure.sweep import _rigid_of, _same_rigid
    from aicad.kernel.flexible_body import BandBroken

    for chain, tray in ((x, y), (y, x)):
        t = getattr(chain.part, "tray", None) if is_chain(chain.part) else None
        if t is None or not _within(tray.part.path, t):
            continue
        kc, kt = rel(node, chain.part), rel(node, tray.part)
        if kc not in bands.rolled:
            return None
        qs = []
        for k, (_, moves) in enumerate(steps):
            try:
                q, rigid = chain_place(bands, kc, moves, ("step", k))
            except BandBroken:
                return None  # past its stroke at a step: the sweep fails there, after the steps before it
            if not _same_rigid(rigid, _rigid_of(bands, moves, kt)):
                return None  # another motion moves one of them apart from the other: swept step by step
            qs.append(q)
        envelope = tray_envelope(bands, kc, min(qs), max(qs))
        lift = gp_Trsf()
        lift.SetTranslation(gp_Vec(*(TRAY_LIFT * c for c in up_from_tray(chain))))
        value, _ = envelope.distance(placed_unit(units, tray), lift, None, node_axis(node))
        return (chain.part.path, tray.part.path) if value > decl.clear.value else None
    return None


def _mount_of(chain, part) -> str | None:
    """The bracket ("fixed" or "moving") `part` is a mount of when `chain` is a drag chain and the joint graph ties
    `part` to that bracket's port (W1 Task 9b, `DragChain.mounts`), else None."""
    if not is_chain(chain):
        return None
    return next((end for end, p in chain.mounts if p is part), None)


def _touched_end(chain: Built, part: Built) -> str | None:
    """(a riser placed by .at() under the moving bracket, 0.01mm from the chain's end,
    cost its sweep 10,350 chain rebuilds): the bracket ("fixed" or "moving") whose box (`bracket_box`,
    the chain's section at the port, grown `MOUNT_TOUCH`) the placed `part` touches as built, else None."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    from aicad.kernel.measure.base import TOUCH_EPS

    shape = part.shape
    if shape is None or shape.IsNull():
        return None
    mine = Bnd_Box()
    BRepBndLib.Add_s(shape, mine)
    for end in ("moving", "fixed"):
        lo, hi = bracket_box(chain.part, end)
        box = BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(*hi)).Shape()
        if chain.placement is not None:
            box = box.Moved(TopLoc_Location(chain.placement))
        near = Bnd_Box()
        BRepBndLib.Add_s(box, near)
        if mine.IsOut(near):
            continue
        # the box (a solid) second: a part reaching into it reads 0; a box wholly inside one of the part's solids
        # does not (OCCT-052: a compound's solids are not read), so that part is swept as any part
        found = BRepExtrema_DistShapeShape(shape, box)
        if found.IsDone() and (found.InnerSolution() or found.Value() <= TOUCH_EPS):
            return end
    return None


def _mount_end(chain: Built, part: Built) -> tuple[str, str] | None:
    """`(end, how)` when `part` is a mount of the drag chain `chain` (placed units): jointed to its `end` bracket's
    port (`DragChain.mounts`, how "jointed"), else touching that bracket's box as built (`_touched_end`, how
    "touching"); None for any other pair, and for a cable or belt, which bends and is no mount (the
    fix 5-6 re-review's I1: a cable touching the fixed bracket's box was proved once as built and never swept, so
    turns passed it 943mm3 into the chain; nothing sits on one either, `parts.cable_checks.jointed`). Either is
    proved once from its bracket only while it moves with it at every step (`_mounted`): a mount the bracket does not
    carry is swept as any part, and so is every cable and belt."""
    from aicad.kernel.measure.base import _is_cable

    if not is_chain(chain.part) or part.part.kind == "assembly" or is_chain(part.part):
        return None
    if has(part.part, "belt") or _is_cable(part.part):
        return None
    end = _mount_of(chain.part, part.part)
    if end is not None:
        return end, "jointed"
    tray = getattr(chain.part, "tray", None)
    if tray is not None and _within(part.part.path, tray):
        return None  # its tray, which it rests on (`_rests`)
    end = _touched_end(chain, part)
    return None if end is None else (end, "touching")


def _mounted(node: Built, decl, bands, x: Built, y: Built, steps: list, units: dict) -> tuple[str, str] | None:
    """`(chain path, mount path)` when `x`, `y` are a drag chain and one of its mounts (W1 Task 9b: a part jointed to
    its bracket port; `_mount_end`: or touching its bracket's box as built), the mount moved as its
    bracket at every step (a fixed bracket's with the chain's rigid move, a moving one's with that and its slide's
    travel along the runs) and clear of the chain's whole sweep from that bracket (`bracket_envelope`):
    proved once, left out of the steps, as a chain's tray is (`_rests`). A riser on its port is 0.01mm from the
    chain's end at every step, which no bisection can prove apart (a riser placed by .at() rebuilt a chain
    10,305 times). Else None: swept step by step (a mount that reaches under or over its
    run, or that another motion moves; a cable or belt, never a mount, and a band the sweep re-solves,
    which `_rigid_of` never moves as its bracket)."""
    from aicad.kernel.measure.distance import node_axis, placed_unit
    from aicad.kernel.measure.sweep import _rigid_of, _same_rigid
    from aicad.kernel.flexible_body import BandBroken

    mount_ends = bands.own.setdefault("mount_ends", {})  # (id(chain), id(part)) -> `_mount_end`'s
    for chain, mount in ((x, y), (y, x)):
        key = (id(chain.part), id(mount.part))
        if key not in mount_ends:  # jointed to a bracket's port, or touching its box
            mount_ends[key] = _mount_end(chain, mount)
        if mount_ends[key] is None:
            continue
        end = mount_ends[key][0]
        kc, km = rel(node, chain.part), rel(node, mount.part)
        if kc not in bands.rolled:
            return None
        built = bands.rolled[kc]
        run, at = runs_along(built), chain.part.place.value
        qs = []
        for k, (_, moves) in enumerate(steps):
            try:
                q, rigid = chain_place(bands, kc, moves, ("step", k))
            except BandBroken:
                return None  # past its stroke at a step: the sweep fails there, after the steps before it
            want = rigid
            if end == "moving":  # the moving bracket goes on along the runs as its slide moves it
                shift = gp_Trsf()
                shift.SetTranslation(gp_Vec(*((q - at) * c for c in run)))
                want = shift if rigid is None else rigid.Multiplied(shift)
            if not _same_rigid(want, _rigid_of(bands, moves, km)):
                return None  # the mount is not moved as its bracket: swept step by step
            qs.append(q)
        envelope = bracket_envelope(bands, kc, min(qs), max(qs), end)
        value, _ = envelope.distance(placed_unit(units, mount), None, None, node_axis(node))
        return (chain.part.path, mount.part.path) if value > decl.clear.value else None
    return None


def _chain_bound(node: Built, decl, bands, x: Built, y: Built, units: dict):
    """For a drag chain's pair
    with a part that is no band, `apart(t0, t1)` for the sweep's bisection (`measure.sweep._refine`): where the part
    moves with one of the chain's brackets at both t0 and t1 (a fixed bracket's with the chain's rigid move, a moving
    one's with that and its slide's travel along the runs, as `_mounted` reads a mount; its motion and the bracket's
    are both affine in t, so alike at the two ends is alike between), its distance to the chain's whole sweep over
    that interval as the bracket sees it (`bracket_envelope`'s boxes, which hold the chain at every place:
    `bracket_boxes`), a lower bound on the pair's distance throughout; else None. A part held near the chain was
    bisected down to `REFINE`, and each reading rebuilt the chain where its place put it; a bracket's boxes prove it
    apart at once wherever it rides clear of them. None for any other pair."""
    from aicad.kernel.measure.distance import node_axis, placed_unit
    from aicad.kernel.measure.sweep import _rigid_of, _same_rigid, step_moves
    from aicad.kernel.flexible_body import BandBroken

    follows = {rel(node, p) for f in decl.followers for p in f.moving}  # moved past `step_moves`: not read here
    for chain, other in ((x, y), (y, x)):
        kc, ko = rel(node, chain.part), rel(node, other.part)
        if kc not in bands.rolled or kc in bands.belts or ko in bands or ko in follows or kc in follows:
            continue
        run, at = runs_along(bands.rolled[kc]), chain.part.place.value
        unit = placed_unit(units, other)

        def apart(t0: float, t1: float, kc=kc, ko=ko, run=run, at=at, unit=unit):
            ends, qs = None, []
            for t in (t0, t1):
                moves = step_moves(node, decl, decl.between(t)[1])
                try:
                    q, rigid = chain_place(bands, kc, moves, ("t", t))
                except BandBroken:
                    return None
                shift = gp_Trsf()
                shift.SetTranslation(gp_Vec(*((q - at) * c for c in run)))
                moving = shift if rigid is None else rigid.Multiplied(shift)
                mine = _rigid_of(bands, moves, ko)
                found = {end for end, want in (("fixed", rigid), ("moving", moving)) if _same_rigid(want, mine)}
                ends = found if ends is None else ends & found
                qs.append(q)
            least = None
            for end in sorted(ends):
                envelope = bracket_envelope(bands, kc, min(qs), max(qs), end)
                value, _ = envelope.distance(unit, None, None, node_axis(node))
                least = value if least is None else max(least, value)
            return least

        return apart
    return None


def _built_at(node: Built, path: str) -> Built | None:
    from aicad.kernel.measure.sweep import _built_at as built_at

    return built_at(node, path)


def _by_path(node: Built, path: str):
    from aicad.kernel.measure.sweep import node_at_path as by_path

    return by_path(node, path)


def _on_tray(node: Built, a: str, b: str) -> tuple[str, str] | None:
    """`(chain path, tray path)` when a sample's pair (`a`, `b`: full paths) is a drag chain and its tray (or one of
    its parts), else None."""
    for c, t in ((a, b), (b, a)):
        chain = _by_path(node, c)
        tray = getattr(chain, "tray", None) if is_chain(chain) else None
        if tray is not None and _within(t, tray):
            return c, t
    return None


def _tray_hint(node: Built, decl, bad) -> str:
    """A stroke's failure between a drag chain with no tray and a still part, met at the chain's
    underside (within `TRAY_HINT` of it), says that a part its lower run rests on by design is its tray
    (`DragChain(tray=)`), never rides= (the carriage's); "" for any other failure."""
    pair = still_and_mover(node, decl, bad)
    if pair is None or not is_chain(pair[1].part) or getattr(pair[1].part, "tray", None) is not None:
        return ""
    still, chain = pair
    if chain.to_local(bad.location)[2] > TRAY_HINT:
        return ""
    name = short_name(still.part)
    return (f"; if its lower run rests on {name} by design, give the chain tray=self.{name} (DragChain(..., "
            f"tray=...)): its lower run may touch it, nothing else")


def _mount_hint(node: Built, bad) -> str:
    """W1 Task 9b: a failure between a drag chain and one of its mounts says what a mount may be; "" for any other."""
    for c, m in ((bad.a, bad.b), (bad.b, bad.a)):
        chain, mount = _built_at(node, c), _built_at(node, m)
        found = None if chain is None or mount is None else _mount_end(chain, mount)
        if found is not None:
            end, how = found
            why = f"jointed to its {end} bracket" if how == "jointed" else f"touching its {end} bracket as built"
            return (f"; {short_name(mount.part)} is {short_name(chain.part)}'s mount ({why}): a mount stands beyond "
                    f"the bracket's port (the chain stops 0.01mm short of it) and moves with it; one that reaches "
                    f"under or over the chain, or that another motion moves, is swept as any part")
    return ""


def _rest_words(node: Built, chain: str, other: str) -> str:
    """How a pass names a drag chain's pair proved clear at once (`rested`): its tray it rests on, or a
    mount (W1 Task 9b) that holds its bracket."""
    c, o = _by_path(node, chain), _by_path(node, other)
    if _on_tray(node, chain, other) is None:
        bc, bo = _built_at(node, chain), _built_at(node, other)
        found = None if bc is None or bo is None else _mount_end(bc, bo)
        if found is not None:
            return (f"; {short_name(o)} holds {short_name(c)}'s {found[0]} bracket, clear of the chain's whole sweep "
                    f"past it (measured once)")
    return f"; {short_name(c)} rests on its tray {short_name(o)}, clear of it but for that (the chain's whole sweep, " \
           f"measured once)"


def _chain_lines(node: Built, decl, grid, i: int, chain, other, units: dict, v: tuple, store: dict,
                 gaps: list | None = None) -> list[float]:
    """A drag chain's pair's lines along the chain's own slide (`grid.slides[i]`): the slide re-solves
    the chain (its runs change length), so the rigid band (`grid_band`) does not hold. Where the chain's extent
    along the slide over its whole range (its two ends' boxes hold every place between: `extent_along`)
    meets the other's (moved with the slide too, when it moves it), lines over the band of positions at which the
    other's extent meets that one (the whole range when the slide does not move it), spaced under the pair's
    combined width along it: the other's and the chain's height (final review carry-over 8: the other's alone made
    a 0.3mm part's sweep take 45s; every piece of the drawn chain, a run or its bend, is at least its height along
    the slide and moves at most as fast as the slide, relative to the other too, so a region where they touch spans
    at least that width), the band's ends and where it is built; else none (they never meet)."""
    from aicad.kernel.measure.base import unit_of
    from aicad.kernel.measure.grid import GRID_EPS, _across, grid_band

    slide = grid.slides[i]
    built = unit_of(node, chain, decl)
    sigma = 1.0 if travel_of(built, v, decl) > 0 else -1.0  # refuses a chain whose runs do not lie along it
    half = chain.stroke.value / 2
    qs = [max(-half, min(half, chain.place.value + sigma * (p - slide.at))) for p in (slide.lo, slide.hi)]
    c0, c1 = extent_along(built, qs, v, _memo(store, "shapes"))
    o0, o1 = _across(node, decl, other, units, v)
    moved = grid.moves(other, i) if not any(other is c for c in slide.chains) else 0.0
    d0, d1 = sorted((moved * (slide.lo - slide.at), moved * (slide.hi - slide.at)))
    if c1 < o0 + d0 or o1 + d1 < c0:
        if gaps is not None:
            gaps.append(max(o0 + d0 - c1, c0 - (o1 + d1)))
        return []
    p0, p1 = slide.lo, slide.hi
    if moved:  # where the other's extent, moved with the slide, meets the chain's whole sweep
        p0, p1 = grid_band(slide, (o0, o1), (c0, c1), moved) or (slide.lo, slide.hi)
    width = (o1 - o0) + chain.spec.outer_h.value
    k = max(1, math.ceil((p1 - p0) / max(width - GRID_EPS, GRID_EPS)))
    k += 1 - k % 2
    lines = [p0 + (j + 0.5) * (p1 - p0) / k for j in range(k)]
    return sorted({round(p, 9) for p in (*lines, p0, p1, *((slide.at,) if p0 <= slide.at <= p1 else ()))})


class ChainBody(FlexibleBody):
    """A `DragChain`'s re-solver (`aicad.flexible`, rolled): built whole where its slide's roll puts its moving end
    (`chain_place`, `chain_unit`), measured as its closed envelope (`envelope_of`); its tray and its mounts proved
    clear once over the whole sweep (`_rests`, `_mounted`), its pairs bounded between the steps by its brackets'
    boxes (`_chain_bound`), swept lifted `TRAY_LIFT` off its tray, and named in a sweep's failures and passes."""

    grid_words = GRID_WORDS

    def place(self, bands, name: str, moves: dict, key) -> tuple:
        return chain_place(bands, name, moves, key)

    def unit_at(self, bands, name: str, q: float):
        return chain_unit(bands, name, q)

    def travel(self, built, travel, decl) -> float:
        return travel_of(built, travel, decl)

    def measured(self, built):
        return envelope_of(built, {})

    def rests(self, node, decl, bands, x, y, steps: list, units: dict):
        return _rests(node, decl, bands, x, y, steps, units) or _mounted(node, decl, bands, x, y, steps, units)

    def apart(self, node, decl, bands, x, y, units: dict):
        return _chain_bound(node, decl, bands, x, y, units)

    def lift(self, bands, mine, other):
        tray = getattr(mine.part, "tray", None) if is_chain(mine.part) else None
        if tray is None or not _within(other.part.path, tray):
            return None
        shift = gp_Trsf()
        shift.SetTranslation(gp_Vec(*(TRAY_LIFT * c for c in up_from_tray(mine))))
        return shift

    def resting(self, node, a: str, b: str):
        found = _on_tray(node, a, b)
        if found is None:
            return None
        note = (f"; {short_name(_by_path(node, found[0]))} rests on its tray {short_name(_by_path(node, found[1]))}, "
                f"clear of it but for that (swept step by step)")
        return Resting(TRAY_LIFT, note, f" (the chain over its tray: read {TRAY_LIFT * mm} lifted off it, less that)")

    def hint(self, node, decl, bad) -> str:
        return _tray_hint(node, decl, bad) or _mount_hint(node, bad)

    def rest_words(self, node, a: str, b: str) -> str:
        return _rest_words(node, a, b)

    def lines(self, node, decl, grid, i: int, part, other, units: dict, v: tuple, store: dict,
              gaps: list | None = None) -> list:
        return _chain_lines(node, decl, grid, i, part, other, units, v, store, gaps)
