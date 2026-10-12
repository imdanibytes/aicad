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


def outside(chain, q: float) -> str | None:
    """Why a moving end at `q` (mm from mid-stroke) is past the chain's stroke, else None."""
    half = chain.stroke.value / 2
    if abs(q) <= half + RANGE_TOL:
        return None
    need = 2 * math.ceil(abs(q) - 1e-9)
    return (f"{chain.path}'s moving end is {Quantity(q, 'length')} from mid-stroke, past its stroke's "
            f"±{Quantity(half, 'length')}: a longer stroke (DragChain(..., stroke={need}*mm), its fixed end at the "
            f"travel's middle), or its moving end built where the slide is (position=)")


def chain_at(built: Built, q: float, store: dict) -> Built:
    """The chain of `built` (a `DragChain` unit as placed) built whole with its moving end at `q` (mm from
    mid-stroke), placed where `built` is; its local body made once per place (`store`, a sweep's)."""
    from aicad.parts.frame import DragChain

    chain = built.part
    half = chain.stroke.value / 2
    q = max(-half, min(half, q))  # a sweep's rounding at the stroke's end (`outside` refuses past it)
    key = (id(chain), round(q, 9))
    if key not in store:
        part = DragChain(spec=chain.spec, stroke=chain.stroke, pitch=chain.pitch, position=q * mm)
        part.record()
        local = Built(chain, _own_body(part).body)
        store[key] = local if built.placement is None else local.moved(built.placement)
    return store[key]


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
