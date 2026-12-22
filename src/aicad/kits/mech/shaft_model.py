"""`mech.ShaftLoads.of`: a shaft's loads read from the model (the helical reducer's findings 3 and 13, plan rev 2 item 6).
Pure Python: it reads the parts' recorded placements (`.at(x, y, z, turn=, axis=)`, composed through sub-assemblies,
as `aicad.kits.frame_in` does), never the kernel.

What it reads, in the shaft's own axes (its own z along its axis, from its own origin):

- each gear on the shaft: the train's members on its shaft (the shaft itself, cut with a pinion, and its
  `same_shaft` partners), each in a link with a `Rating` given; its face's middle along the shaft (where its face and
  its mate's overlap, each `width` along its own +z from its origin, as `SpurGear` and `Mesh.pose_b` lay a face);
  the direction from the shaft's axis to its mate's (a gear may sit either way up on the shaft); the shaft's
  turning sense, from its own train ratio to the input and the sense the input turns;
- each bearing's centre (half its width along its own z) projected on the axis;
- the shaft's steps: its own `Cylinder` features on its axis, their union, a pinion cut on it at its root diameter;
- its keyseats: each slot cut into its surface along its axis (an `Extrude(Sketch.slot(...), cut=True)` on a radial
  `Datum.frame`), and each `mech.Key` jointed to one of its ports (its seat's place along the axis, its length) or
  built in its axes (`Key(middle=)`) and placed where the shaft is, unless it sits in a cut seat already;
- the coupling (where its own torque enters or leaves): the middle of the end step on its longest end beyond a
  bearing, when its gears' torques leave over `COUPLING_SHARE` (5%) of the largest unbalanced.

A gear, its mate or a bearing whose axis is off the shaft's (by more than `AXIS_TOL`) or tilted is refused
(`bad-gear`), naming how far."""
import math

from aicad.checks import short_name
from aicad.core.features import Cylinder
from aicad.core.part import Assembly, Part, Port
from aicad.core.units import Quantity, deg, mm, value_text
from aicad.kits import _frame_of, frame_in
from aicad.kits.mech.spec import GearError
from aicad.core.vec import dot as _dot
from aicad.core.vec import sub as _sub

AXIS_TOL = 0.01  # mm: how far off the shaft's axis a gear's or a bearing's axis may sit
PARALLEL_TOL = 1e-6  # 1 - cos of the angle between two axes taken as parallel


def world_frame(assembly, part: Part, call: str, source) -> tuple:
    """`(origin, x, y, z)` of `part`'s own axes in `assembly`'s (mm, unit vectors): its `.at()` placement, carried
    through its owners' placements. A part placed by a joint, on a face or a datum is refused: the kit reads
    `.at()` placements, so place it with `.at(x, y, z, turn=, axis=)` or by a Train's `put`."""
    owner = part.owner
    if owner is None:
        raise GearError(f"{call}: {short_name(part)} is not a child part of an assembly", source=source)
    level = owner
    while level is not None and level is not assembly:
        level = level.owner
    if level is None:
        raise GearError(f"{call}: {short_name(part)} is not a part of {short_name(assembly)}", source=source)
    placement = part.__dict__.get("_placement")
    placed = part.__dict__.get("_placed_by")
    jointed = placement is None and any(getattr(j.moving, "owner", None) is part for j in owner._joints)
    if jointed or (placement is not None and (placement.ref is not None or placement.point is not None
                                              or placement.count is not None)):
        how = "a joint" if jointed else (placed[0] if placed else "a frame")
        raise GearError(f"{call}: {short_name(part)} is placed by {how}, and the shaft's loads are read from .at() "
                        f"placements: place it with .at(x, y, z, turn=, axis=) or the train's put(part, pose)",
                        source=source)
    o, u, v, n = _frame_of(placement)
    fo, fu, fv, fn = frame_in(assembly, part)

    def carry(p, direction=False):
        base = (0.0, 0.0, 0.0) if direction else fo
        return tuple(base[k] + p[0] * fu[k] + p[1] * fv[k] + p[2] * fn[k] for k in range(3))

    return carry(o), carry(u, True), carry(v, True), carry(n, True)


class _Local:
    """Points and directions of the assembly read in the shaft's own axes."""

    def __init__(self, frame):
        self.o, self.x, self.y, self.z = frame

    def point(self, p) -> tuple:
        d = _sub(p, self.o)
        return _dot(d, self.x), _dot(d, self.y), _dot(d, self.z)

    def direction(self, d) -> tuple:
        return _dot(d, self.x), _dot(d, self.y), _dot(d, self.z)


def _on_axis(local: _Local, frame, what: str, shaft: Part, call: str, source) -> float:
    """`frame`'s origin's z along the shaft, its axis checked parallel to the shaft's and on it."""
    o, _, _, n = frame
    x, y, z = local.point(o)
    off = math.hypot(x, y)
    tilt = abs(local.direction(n)[2])
    if tilt < 1 - PARALLEL_TOL:
        angle = math.degrees(math.acos(max(-1.0, min(1.0, tilt))))
        raise GearError(f"{call}: {what}'s axis is tilted {angle:.3g}deg to {short_name(shaft)}'s: a part on the "
                        f"shaft turns about its axis", source=source)
    if off > AXIS_TOL:
        raise GearError(f"{call}: {what} sits {off:.3g}mm off {short_name(shaft)}'s axis (at ({x:.4g}, {y:.4g}) in "
                        f"its axes): put it on the shaft, or read another shaft", source=source)
    return z


def _face(local: _Local, frame, width: float) -> tuple[float, float]:
    """The z range along the shaft of a face `width` along `frame`'s own +z from its origin."""
    o, _, _, n = frame
    z0 = local.point(o)[2]
    z1 = z0 + width * local.direction(n)[2]
    return min(z0, z1), max(z0, z1)


def _width(member: Part, rating) -> float:
    w = getattr(member, "width", None)
    if isinstance(w, Quantity) and w.dim == "length" and w.value > 0:
        return w.value
    return rating.width.value


def _shaft_members(train, shaft) -> list:
    """The train's members on `shaft`'s shaft: itself and its `same_shaft` partners, transitively."""
    on = [shaft]
    grew = True
    while grew:
        grew = False
        for x, y, _ in train.shafts:
            for a, b in ((x, y), (y, x)):
                if a in on and b not in on:
                    on.append(b)
                    grew = True
    return on


def _turned_about(assembly, train, local: _Local, call: str, source) -> tuple:
    """The direction (the assembly's) the train's turns are counted about: its frame's n, where its members stand
    along it; its input's own +z for a train placed by hand with no frame."""
    axes = frame_in(assembly, train.input)[1:]
    n = tuple(sum(c * axis[k] for c, axis in zip(train.layout_axes[3], axes)) for k in range(3))
    for way in (n, world_frame(assembly, train.input, call, source)[3]):
        if abs(local.direction(way)[2]) >= 1 - PARALLEL_TOL:
            return way
    raise GearError(f"{call}: which way {train!r} turns is not read: neither its axis nor its input's is parallel to "
                    f"the shaft: give the Train its frame= (a Datum.frame whose normal the gears turn about)",
                    source=source)


def _rating_for(link, ratings):
    for r in ratings:
        if r.mesh is link.pair:
            return r
    for r in ratings:
        if r.mesh == link.pair:
            return r
    return None


def _steps_of(part: Part, cut, call: str, source) -> list:
    """`part`'s coaxial cylinders as steps [(z0, z1, d)], their union along z; `cut` [(z0, z1, d)] the sections of
    pinions cut on it (their root), filling where no cylinder is."""
    pieces = []
    for f in part.features:
        if not isinstance(f, Cylinder):
            continue
        p = f.placement
        if p is not None and (p.ref is not None or p.axes is not None or p.count is not None or p.point is not None
                              or abs(p.offset[0]) > AXIS_TOL or abs(p.offset[1]) > AXIS_TOL):
            continue  # not on the part's own z axis: not a step of the shaft
        z0 = p.lift if p is not None else 0.0
        pieces.append((z0, z0 + f.h, 2 * f.r))
    if not pieces:
        raise GearError(f"{call}: {short_name(part)} has no Cylinder along its own z to read its steps from: give "
                        f"steps=[(z0, z1, d)]", source=source)
    zs = sorted({z for a, b, _ in pieces + list(cut) for z in (a, b)})
    steps = []
    for a, b in zip(zs, zs[1:]):
        if b - a < 1e-9:
            continue
        mid = (a + b) / 2
        d = max((dd for z0, z1, dd in pieces if z0 <= mid <= z1), default=None)
        if d is None:
            d = max((dd for z0, z1, dd in cut if z0 <= mid <= z1), default=None)
        if d is None:
            lo, hi = min(p[0] for p in pieces), max(p[1] for p in pieces)
            if a >= hi or b <= lo:
                continue  # beyond the shaft's ends
            raise GearError(f"{call}: {short_name(part)} has no Cylinder from z {a:g} to {b:g}mm (a section the kit "
                            f"cannot read): give steps=[(z0, z1, d)]", source=source)
        if steps and steps[-1][1] == a and abs(steps[-1][2] - d) < 1e-9:
            steps[-1] = (steps[-1][0], b, d)
        else:
            steps.append((a, b, d))
    return steps


def _cut_keyseats(shaft: Part, steps) -> list:
    """("keyseat", z0, z1) of each slot cut into `shaft`'s surface along its axis: an `Extrude(Sketch.slot(...),
    cut=True)` on a `Datum.frame` of the shaft whose normal is radial, at the surface of the step it cuts, the slot's
    length along the axis (a keyseat milled with no `mech.Key` part in it)."""
    from aicad.core.datums import Datum
    from aicad.core.features import Extrude
    from aicad.kits.mech.shaft_strength import section_at
    from aicad.kits.mech.train import train_axes

    plain = [tuple(v.value for v in st) for st in steps]
    out = []
    for f in shaft.features:
        if not isinstance(f, Extrude) or not f.cut or getattr(f.sketch, "kind", None) != "slot":
            continue
        p = f.sketch.placement
        datum = getattr(p, "ref", None)
        if (p is None or not isinstance(datum, Datum) or getattr(datum, "kind", None) != "frame"
                or datum.ref is not None or p.count is not None or p.point is not None):
            continue
        o, u, v, n = train_axes(datum, None)
        if abs(n[2]) > 1e-6:
            continue  # not cut toward the axis
        a = math.radians(p.turn)
        along = u if f.sketch.dims.get("along", "u") == "u" else v
        side = v if along is u else u
        sign = 1.0 if along is u else -1.0
        # the slot's length direction after the placement's turn about n (u' = c u + s v, v' = -s u + c v)
        c, s_ = math.cos(a), math.sin(a)
        d = tuple(c * along[k] + sign * s_ * side[k] for k in range(3))
        if abs(abs(d[2]) - 1) > 1e-6:
            continue  # its length is not along the axis
        centre = tuple(o[k] + p.offset[0] * u[k] + p.offset[1] * v[k] for k in range(3))
        radius = math.hypot(centre[0], centre[1])
        section = section_at(plain, centre[2])
        if section is None or abs(radius - section / 2) > 0.5:
            continue  # not on the shaft's surface
        half = f.sketch.dims["length"] / 2
        out.append(("keyseat", centre[2] - half, centre[2] + half))
    return out


def _keyseats(assembly, shaft: Part, local: _Local, call: str, source) -> list:
    """("keyseat", z0, z1) of each `mech.Key` jointed to a port of `shaft` or placed in its axes."""
    from aicad.core.datums import Datum
    from aicad.kits.mech.rating import Key, parallel_key

    out = []
    owner = shaft.owner
    seen = set()
    for j in owner._joints:
        key = getattr(j.moving, "owner", None)
        anchor = j.anchor
        if not isinstance(key, Key) or not isinstance(anchor, Port) or anchor.owner is not shaft:
            continue
        datum = anchor.ref
        if not isinstance(datum, Datum) or getattr(datum, "kind", None) != "frame" or datum.ref is not None:
            continue
        from aicad.kits.mech.train import train_axes

        o, u, v, n = train_axes(datum, source)
        du, dv, dn = j.offset
        z = o[2] + du * u[2] + dv * v[2] + dn * n[2]
        half = key.length.value / 2
        out.append(("keyseat", z - half, z + half))
        seen.add(id(key))
    for key in owner.children.values():
        if not isinstance(key, Key) or id(key) in seen or key.middle is None:
            continue
        if key.__dict__.get("_placement") is None and key.__dict__.get("_placed_by") is None:
            continue
        try:
            frame = world_frame(assembly, key, call, source)
        except GearError:
            continue
        o, x, y, n = frame
        k = parallel_key(key.d)
        seat = tuple(o[i] + (key.d / 2 - k.t1).value * y[i] + key.middle.value * n[i] for i in range(3))
        sx, sy, sz = local.point(seat)
        if abs(local.direction(n)[2]) < 1 - PARALLEL_TOL or math.hypot(sx, sy) > key.d.value:
            continue
        half = key.length.value / 2
        out.append(("keyseat", sz - half, sz + half))
    return out


def read_shaft(assembly, shaft, *, train, ratings, bearings, input, speed, steps, notches, coupling, source) -> dict:
    """`Shaft`'s keywords for `shaft` read from `assembly` (see the module's docstring), and "read": a sentence of
    what it read."""
    from aicad.kits.mech.rating import Rating
    from aicad.kits.mech.train import Train

    call = "Shaft.of"
    if not isinstance(assembly, Assembly):
        raise GearError(f"{call} takes the assembly first (Shaft.of(self, self.shaft, ...)), got "
                        f"{value_text(assembly)}", source=source)
    if not isinstance(shaft, Part):
        raise GearError(f"{call}: the shaft is a child part, got {value_text(shaft)}", source=source)
    if not isinstance(train, Train):
        raise GearError(f"{call}: train= is the mech.Train its gears are in, got {value_text(train)}", source=source)
    if not isinstance(ratings, (list, tuple)) or not all(isinstance(r, Rating) for r in ratings) or not ratings:
        raise GearError(f"{call}: ratings= is a list of the train's mech.Ratings, got {value_text(ratings)}",
                        source=source)
    if input not in ("ccw", "cw"):
        raise GearError(f"{call}: input is how the train's input turns about its own +z, 'ccw' or 'cw', got "
                        f"{value_text(input)}", source=source)
    if not (isinstance(bearings, (list, tuple)) and len(bearings) == 2 and all(isinstance(b, Part) for b in bearings)):
        raise GearError(f"{call}: bearings= is the shaft's two bearings, child parts (BallBearing), got "
                        f"{value_text(bearings)}", source=source)
    if shaft not in train.members:
        raise GearError(f"{call}: {short_name(shaft)} is not a member of {train!r}: the shaft is a link's member or "
                        f"on a member's shaft (same_shaft=[(gear, shaft)])", source=source)
    frame = world_frame(assembly, shaft, call, source)
    local = _Local(frame)
    on = _shaft_members(train, shaft)
    s_in = 1.0 if input == "ccw" else -1.0
    gears, cut, speeds, words = [], [], [], []
    for link in train.links:
        for member, mate, role in ((link.a, link.b, "a"), (link.b, link.a, "b")):
            if member not in on:
                continue
            rating = _rating_for(link, ratings)
            if rating is None:
                raise GearError(f"{call}: no Rating in ratings= rates the pair {short_name(link.a)} and "
                                f"{short_name(link.b)} ({link.pair!r}): give its mech.Rating", source=source)
            g_frame = world_frame(assembly, member, call, source)
            m_frame = world_frame(assembly, mate, call, source)
            _on_axis(local, g_frame, short_name(member), shaft, call, source)
            if abs(local.direction(m_frame[3])[2]) < 1 - PARALLEL_TOL:
                raise GearError(f"{call}: {short_name(mate)}'s axis is not parallel to {short_name(shaft)}'s: the "
                                f"rating is of a parallel-axis pair", source=source)
            a0, a1 = _face(local, g_frame, _width(member, rating))
            b0, b1 = _face(local, m_frame, _width(mate, rating))
            lo, hi = max(a0, b0), min(a1, b1)
            if hi <= lo:
                raise GearError(f"{call}: {short_name(member)}'s face (z {a0:g} to {a1:g}mm along "
                                f"{short_name(shaft)}) and {short_name(mate)}'s ({b0:g} to {b1:g}mm) do not overlap: "
                                f"they are not in mesh", source=source)
            mx, my, _ = local.point(m_frame[0])
            toward = math.degrees(math.atan2(my, mx))
            speeds.append(rating.speed if role == "a" else rating.speed_b)
            label = f"{short_name(member)} ({(rating.mesh.a if role == 'a' else rating.mesh.b).label})"
            gears.append((rating, role, (lo + hi) / 2 * mm, toward * deg, label))
            words.append(f"{short_name(member)} at z {(lo + hi) / 2:.4g}mm toward {short_name(mate)} at "
                         f"{toward:.4g}deg")
            if member is shaft:
                spec = rating.mesh.a if role == "a" else rating.mesh.b
                cut.append((a0, a1, spec.root_d.value, spec.tip_d.value))
    if not gears:
        raise GearError(f"{call}: no link of {train!r} has a gear on {short_name(shaft)}'s shaft", source=source)
    # the shaft's own sense, about its own +z: the train's turns are about its axis, so it turns over where the two
    # point opposite ways (a gear flipped on the shaft turns with it all the same)
    kind, factor = train._factors[shaft]
    if kind != "turn":
        raise GearError(f"{call}: {short_name(shaft)} does not turn in {train!r} (it {kind}s)", source=source)
    along = local.direction(_turned_about(assembly, train, local, call, source))[2]
    sense = "ccw" if s_in * factor * along > 0 else "cw"
    placed = []
    for b in bearings:
        spec = getattr(b, "spec", None)
        width = getattr(spec, "width", None)
        if not isinstance(width, Quantity):
            raise GearError(f"{call}: bearing {short_name(b)} has no spec with a width (a BallBearing)", source=source)
        bf = world_frame(assembly, b, call, source)
        _on_axis(local, bf, f"bearing {short_name(b)}", shaft, call, source)
        centre = tuple(bf[0][k] + width.value / 2 * bf[3][k] for k in range(3))
        z = local.point(centre)[2]
        placed.append((z * mm, spec))
        words.append(f"{short_name(b)} at z {z:.4g}mm")
    got_steps = steps
    bar = None
    if steps is None:
        found = _steps_of(shaft, [c[:3] for c in cut], call, source)
        got_steps = [(z0 * mm, z1 * mm, d * mm) for z0, z1, d in found]
        bar = max([d for _, _, d in found] + [c[3] for c in cut]) * mm
        words.append("its steps " + ", ".join(f"Ø{d:g} z {z0:g}..{z1:g}" for z0, z1, d in found))
    cuts = _cut_keyseats(shaft, got_steps)
    keyed = [k for k in _keyseats(assembly, shaft, local, call, source)
             if not any(c[1] - 0.5 <= k[1] and k[2] <= c[2] + 0.5 for c in cuts)]  # a Key in a seat read already
    seats = [tuple(v * mm if i else v for i, v in enumerate(k)) for k in cuts + keyed]
    words.append(("keyseats " + ", ".join(f"z {k[1].value:.4g}..{k[2].value:.4g}" for k in seats) if seats
                  else "no keyseats") + " (slots cut on its surface along its axis, and mech.Keys jointed to it)")
    got_coupling = coupling
    if coupling is None:
        got_coupling, why = _coupling(gears, placed, got_steps)
        words.append(why)
    out = dict(gears=gears, bearings=placed, speed=speed if speed is not None else speeds[0], turning=sense,
               steps=got_steps, notches=list(seats) + list(notches), coupling=got_coupling,
               read="; ".join(words))
    if bar is not None:
        out["bar"] = bar
    return out


COUPLING_SHARE = 0.05  # gears' torques unbalanced by more than this share of the largest: a coupling's torque


def _coupling(gears, bearings, steps):
    """`(z, why)`: the middle of the end step on the shaft's longest end beyond a bearing, where its gears' torques
    do not balance (by over `COUPLING_SHARE` of the largest: a shaft driven or driving through its end); None when
    they do (a mesh's loss) or no end reaches past a bearing; `why` says which, for the checks' note."""
    torques = []
    for rating, role, *_ in gears:
        torques.append(rating.torque.value if role == "a" else -rating.torque.value * rating.mesh.b.teeth
                       / rating.mesh.a.teeth)
    biggest = max(abs(t) for t in torques)
    share = abs(sum(torques)) / biggest
    if share <= COUPLING_SHARE:
        return None, (f"no coupling: its gears' torques balance within {share:.0%} (under {COUPLING_SHARE:.0%}: a "
                      f"mesh's loss)")
    zs = sorted(z.value for z, _ in bearings)
    lo, hi = steps[0][0].value, steps[-1][1].value
    over_lo, over_hi = zs[0] - lo, hi - zs[-1]
    if max(over_lo, over_hi) <= 0:
        return None, (f"no coupling: its gears' torques leave {share:.0%} unbalanced (over {COUPLING_SHARE:.0%}) but "
                      f"no end reaches past a bearing (give coupling=)")
    if over_hi >= over_lo:
        z0, z1, _ = steps[-1]
    else:
        z0, z1, _ = steps[0]
    z = (z0 + z1) / 2
    return z, (f"the coupling at z {z.value:.4g}mm (its gears' torques leave {share:.0%} unbalanced, over "
               f"{COUPLING_SHARE:.0%}: the middle of its longest end past a bearing)")
