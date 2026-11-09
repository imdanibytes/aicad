"""The gear-cutting rules the gear lints read (`aicad.processes.gear.kernel.gear_lints`), each on its source: how a `gear` part's teeth
are cut (its class's `gear_method`, "hob" or "shape"), the hob a module is cut with, and the room a hob or a shaper
cutter needs beside the teeth to cut them to full depth.

**Method.** A `gear` part is turned as a blank, then its teeth are cut by a hob (a worm-like cutter rolling with the
blank: fast, external teeth only, and it needs run-out room past each end of the teeth) or a shaper (a pinion-like
cutter stroking along the axis: slower, but it cuts up to a shoulder over a short relief groove, and cuts internal
teeth). `gear_method` is a class attribute (inherited; "hob" by default, "shape" for a part whose spec is internal,
where "hob" is refused: `method_of`); `hob_d` (a length, inherited)
names the hob's outside diameter where the shop's hob is not `hob_for`'s. A bad value is `bad-profile` at the class
line that set it (`check_part`, the gear process's `part_check`).

**Run-out.** A hob of outside diameter D cutting teeth h deep leaves the cut where its tip circle comes out of the
blank: a chord's half-length, sqrt(h (D - h)), along the hob's axis; set over at the helix angle beta, that is
sqrt(h (D - h)) / cos(beta) along the gear's axis (`hob_runout`). A shoulder wider than the teeth's root closer than
that to the teeth's end is cut into, or the teeth are short of full depth there. A shaper strokes a little past the
teeth's end into a relief groove below the root (`shaper_overtravel`).

Every number is typical: the shop's own hob and shaper replace them.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.cards._core import Source
from aicad.errors import AicadError
from aicad.core.part_fields import optional

METHODS = ("hob", "shape")  # `gear_method`'s values

HOB_SIZES = Source("single-start solid gear hobs, DIN 3968 class A", "the outside diameter a maker lists by module "
                   "(m1 Ø50 to m10 Ø160)", "typical",
                   note="remembered, not read: gear-tool makers' catalogues (LMT Fette, Samputensili, Star SU) list "
                        "about these sizes, several per module; the cloud environment could not open them. Past m20, "
                        "12.5 modules")
# (module up to, hob outside diameter), mm: `HOB_SIZES`
HOB_DIAMETERS = ((0.5, 32.0), (0.8, 40.0), (1.0, 50.0), (1.25, 50.0), (1.5, 56.0), (2.0, 63.0), (2.5, 70.0),
                 (3.0, 80.0), (4.0, 90.0), (5.0, 100.0), (6.0, 112.0), (8.0, 140.0), (10.0, 160.0), (12.0, 180.0),
                 (16.0, 220.0), (20.0, 250.0))
PAST = 12.5  # a hob's outside diameter past the table, in modules

SHAPER_RUN = Source("aicad's gear shaper over-travel", "the cutter's stroke runs 2.5mm plus half a module past the "
                    "teeth's end, into a relief groove below the root", "typical",
                    note="a design choice: shaping texts give a stroke over-travel of about 1.5 to 3mm at each end "
                         "and a relief groove at least that wide; no source gives a single figure")
SHAPER_BASE, SHAPER_PER_MODULE = 2.5, 0.5  # mm, and mm per mm of module: `SHAPER_RUN`


def hob_for(module: float) -> float:
    """The outside diameter (mm) of the hob a `module` (mm, normal) is cut with: the table's first entry at least the
    module (`HOB_DIAMETERS`), past it `PAST` modules. Never falls as the module grows."""
    if not (isinstance(module, (int, float)) and math.isfinite(module) and module > 0):
        raise AicadError(f"a hob is chosen by a module over 0mm, got {module!r}", code="bad-gear")
    for up_to, d in HOB_DIAMETERS:
        if module <= up_to + 1e-9:
            return d
    return max(HOB_DIAMETERS[-1][1], PAST * module)


def hob_runout(depth: float, hob_d: float, helix_deg: float = 0.0) -> float:
    """The length (mm) along the gear's axis a hob of outside diameter `hob_d` cutting teeth `depth` deep runs out
    past their end: sqrt(depth (hob_d - depth)) / cos(helix). Grows with the depth (up to half the hob), the hob and
    the helix."""
    if not (0 < depth < hob_d) or not (0 <= abs(helix_deg) < 90):
        raise AicadError(f"a hob's run-out takes a tooth depth over 0 and under the hob's diameter and a helix under "
                         f"90deg, got {depth!r}, Ø{hob_d!r}, {helix_deg!r}deg", code="bad-gear")
    return math.sqrt(depth * (hob_d - depth)) / math.cos(math.radians(helix_deg))


def shaper_overtravel(module: float) -> float:
    """The length (mm) a shaper's stroke runs past the teeth's end (`SHAPER_RUN`): the relief groove's least width."""
    return SHAPER_BASE + SHAPER_PER_MODULE * module


def _declared(part, name):
    from aicad.process import _declared as declared

    return declared(part, name)


def _bad(where, name: str, message: str) -> AicadError:
    from aicad.process import _setter_source

    return AicadError(message, path=where.path, source=_setter_source(where, name), code="bad-profile")


def internal(part) -> bool:
    """Whether `part`'s spec (a `mech.GearSpec`: a `RingGear`'s) is of internal teeth."""
    return bool(getattr(optional(part, "spec"), "internal", False))


def method_of(part) -> str:
    """`part`'s `gear_method` ("hob" or "shape"; inherited; "hob" by default, "shape" for a part whose spec is of
    internal teeth, which a hob can't cut); anything else is `bad-profile`, and so is "hob" with internal teeth."""
    value, where = _declared(part, "gear_method")
    if where is None:
        return "shape" if internal(part) else "hob"
    if not isinstance(value, str) or value not in METHODS:
        shown = repr(value) if isinstance(value, (str, int, float)) else f"(a {type(value).__name__})"
        raise _bad(where, "gear_method", f"gear_method is how the teeth are cut, \"hob\" (a gear hobber) or \"shape\" "
                                         f"(a gear shaper: up to a shoulder, or internal teeth), got {shown}")
    if value == "hob" and internal(part):
        raise _bad(where, "gear_method", "gear_method = \"hob\" with internal teeth (its spec is internal): a hob "
                                         "cuts external teeth only; shape them (gear_method = \"shape\", the "
                                         "default for internal teeth)")
    return value


def hob_d_of(part) -> float | None:
    """`part`'s `hob_d` (mm; inherited), the shop's hob, or None (`hob_for`'s by module); a value that is not a length
    over 0 is `bad-profile`."""
    from aicad.core.units import Quantity

    value, where = _declared(part, "hob_d")
    if where is None:
        return None
    if not (isinstance(value, Quantity) and value.dim == "length" and math.isfinite(value.value)
            and value.value > 0):
        shown = str(value) if isinstance(value, Quantity) else f"(a {type(value).__name__})"
        raise _bad(where, "hob_d", f"hob_d is the hob's outside diameter, a length like 63*mm, got {shown}")
    return float(value.value)


def check_part(part, profile=None) -> None:
    """Raise `bad-profile` for a bad `gear_method` or `hob_d` on `part` (`aicad.process.check_parts`, the gear
    process's `part_check`; `profile` unread)."""
    method_of(part)
    hob_d_of(part)


__all__ = ["HOB_DIAMETERS", "METHODS", "check_part", "hob_d_of", "hob_for", "hob_runout", "internal", "method_of",
           "shaper_overtravel"]
