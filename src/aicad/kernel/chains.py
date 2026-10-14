"""A drag chain re-solved where its slide puts it (R1 batch 7): an `aicad.parts.DragChain` is drawn whole, its lower
run from its fixed end to its bend, the bend, and its upper run back to its moving end, at the moving end's place
`position` from mid-stroke (its fixed end). A sweep moves the moving end with the carriage (`aicad.checks.Roll`: twice
the bend's motion, along the chain's runs) and builds the chain there, as `kernel.belts` re-solves a band: the same
`DragChain.build`, at that place, never a rigid copy of the chain as built (its runs change length)."""
import math

from aicad.core.graph import ModelError
from aicad.core.units import Quantity, mm
from aicad.kernel.evaluate import Built, _own_body

PARALLEL = 1e-6  # |sin| between a chain's runs and its slide's travel under which they run along each other
RANGE_TOL = 1e-6  # mm: a moving end this far past ±stroke/2 is at its end (a sweep's rounding)


def is_chain(part) -> bool:
    from aicad.parts.frame import DragChain

    return isinstance(part, DragChain)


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
    stroke, the sign is the fault (cable-probe b, stuck point 7: a chain laid end for end, its position along its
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
    mid-stroke), placed where `built` is, as it is measured: its closed envelope (`parts.frame.ChainEnvelope`, R1's
    solid; W1 review fix, soundness 3: the open channel it is drawn as let a part dip into it unmet); its local body
    made once per place (`store`, a sweep's)."""
    from aicad.parts.frame import ChainEnvelope

    chain = built.part
    half = chain.stroke.value / 2
    q = max(-half, min(half, q))  # a sweep's rounding at the stroke's end (`outside` refuses past it)
    key = (id(chain), round(q, 9))
    if key not in store:
        part = ChainEnvelope(spec=chain.spec, stroke=chain.stroke, pitch=chain.pitch, position=q * mm)
        part.record()
        local = Built(chain, _own_body(part).body)
        store[key] = local if built.placement is None else local.moved(built.placement)
    return store[key]


def envelope_of(built: Built, store: dict) -> Built:
    """`built` as a check measures it: a `DragChain` unit its closed envelope where it is built (`chain_at` at its
    `position`), any other unit itself."""
    return chain_at(built, built.part.place.value, store) if is_chain(built.part) else built


def bracket_boxes(chain, q0: float, q1: float, end: str) -> list[tuple[tuple, tuple]]:
    """W1 Task 9b: the boxes `(low corner, high corner)`, in the chain's own frame, that hold its closed envelope
    (`chain_at`) at every place of its moving end from `q0` to `q1` (mm from mid-stroke, q0 <= q1), as its `end`
    bracket ("fixed" or "moving") sees it: from the fixed bracket the chain stands where it is; from the moving one
    each place is moved back by its moving end's travel from where it is built (`chain.position`). Each run is one
    box over every place it reaches (exact: a run's places are intervals that overlap as it rolls), the bend one box
    from its nearest place to its farthest place's outside, the chain's full height and width (its ring's hole
    filled: conservative). Every box stops `END_GAP` short of the bracket's port, as the chain does."""
    from aicad.parts.frame import END_GAP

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
    """W1 fix batch 5: the box `(low corner, high corner)`, in the chain's own frame as built, where its `end`
    bracket ("fixed" or "moving") holds it: the chain's section from its bracket's port to its end `END_GAP` past
    it, grown `MOUNT_TOUCH` all round. A part touching it that moves with the bracket is the chain's mount, as one
    jointed to the port is (`DragChain.mounts`)."""
    from aicad.parts.frame import END_GAP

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
