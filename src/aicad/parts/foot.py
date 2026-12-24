"""Feet (G2b spec §1): `Foot`, what a machine stands on (3M Bumpon self-adhesive, Keystone screw-on; R1: rated feet,
Sorbothane, Newport, RS PRO), each with its sourced outline; the core's `foot` trait, read by `feet_ok`, holds' supports
and reach's desk. Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import Quantity, mm, value_text
from aicad.errors import caller_source
from aicad.cards._core import plain
from aicad.parts.bought import PartError, bare_cbore, maker_holes, screw_hardware
from aicad.parts.foot_data import FootSpec, foot


def _window(s) -> None:
    """Batch 8 (carry-over 10): a foot's load window is two masses, each above zero, the least first; else refused,
    naming the field (a plain number crashed feet_ok, a force was read as grams)."""
    def kg(q) -> str:
        return f"{q.value / 1000:.3g}kg"

    for name in ("load_min", "load_max"):
        q = getattr(s, name)
        if q is None:
            continue
        if not isinstance(q, Quantity) or q.dim != "mass":
            raise PartError(f"FootSpec {s.name}: {name}= {value_text(q)} is not a mass: its maker's load per foot as "
                            f"a mass, FootSpec(..., {name}={2 if name == 'load_min' else 6}*kg)",
                            source=caller_source())
        if not q.value > 0:
            raise PartError(f"FootSpec {s.name}: {name}= {kg(q)}: a foot's load window is above zero, FootSpec(..., "
                            f"{name}={2 if name == 'load_min' else 6}*kg)", source=caller_source())
    if s.load_min is not None and s.load_max is not None and s.load_min.value > s.load_max.value:
        raise PartError(f"FootSpec {s.name}: load_min= {kg(s.load_min)} is over load_max= {kg(s.load_max)}: the least "
                        f"load per foot first, FootSpec(..., load_min={kg(s.load_max)[:-2]}*kg, "
                        f"load_max={kg(s.load_min)[:-2]}*kg)", source=caller_source())


class Foot(Part):
    """A bumper foot (`Foot("SJ5003")`, `Foot("720")`, `Foot("SORBOTHANE_150_70")`): origin at the face it mounts by,
    +z into the part it holds, its body below (−z). A dome or a cylinder is its d x h envelope; a square a d x d x h
    block; a Keystone screw-on foot a cylinder with its screw's hole and, from its bottom, the counterbore its head
    sits in; a Sorbothane hemisphere its d x h envelope (self-adhesive); a stud mount (Newport, RS PRO) its d x h
    body, its stud's thread its spec's `screw` (the part it holds is tapped for it). A rated foot's spec carries its
    load window (`feet_ok`). Ports `base` (the mounting face, n +z: `joint(self.plate.foot_a, self.feet[0].base)`)
    and on a screw foot `screw` (the counterbore's floor, n −z, hardware its screw). A dome is modelled as its full
    d x h cylinder, an envelope: its volume, and so its mass, reads about three times a real dome's (SJ5027: 1.75g
    against about 0.6g)."""

    traits = frozenset({"foot"})  # `aicad.traits`

    process = "none"
    material = "rubber"
    spec: FootSpec = foot("SJ5003")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = foot(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        _window(s)
        d, h = plain(s.d), plain(s.h)
        if s.family == "square":
            self.body = Box(d, d, h).at(0 * mm, 0 * mm, -h)
        else:
            self.body = Cylinder(d / 2, h).at(0 * mm, 0 * mm, -h)
        self.base_frame = Datum.frame(normal="+z")
        self.port("base", self.base_frame, hardware=s)
        if s.family == "screw":  # R1: its hole for its screw, the head in its counterbore from below
            self.hole = Holes(maker_holes(s.screw, s.hole_d, (s.cb_d, s.cb_depth))).through(self.body.bottom)
            bare = bare_cbore(s.screw, s.cb_d, s.cb_depth)
            if bare is not None:  # a foot of your own naming no screw: a bare hole, and the counterbore its own cut
                self.counterbore = Holes(*bare).through(self.body.bottom)
            self.screw_frame = Datum.frame(at=(0 * mm, 0 * mm, -h + plain(s.cb_depth)), normal="-z")
            self.port("screw", self.screw_frame, **screw_hardware(s.screw))
