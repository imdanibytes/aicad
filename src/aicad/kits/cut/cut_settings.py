"""The cut kit's settings (open core spec §4.4): `[cut]`, profile cutting from plate (`aicad.kits.cut.cut_rules`
gives the sources), an `aicad.settings.Settings` declared by the kit's `Kit(settings=...)` and read through
`Profile.settings("cut")`: `method = "laser"` ("waterjet" or "plasma"), what the cut lints read the least hole and
the thickest plate for; `kerf = "0.2mm"` (else the method's typical), which `cut.md` names (the shop offsets its path
by half of it) and no hole may be narrower than; `thickest = { steel = "12mm" }`, the thickest plate the shop cuts,
by material name or family (steel, stainless, aluminium, brass), over the method's typical: `(name, length)` pairs;
and `[wire]`, wire EDM (`WireSettings`).

Light: imports `aicad.settings` and the units alone."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, deg, is_quantity, mm
from aicad.settings import (Settings, bad_draft, bad_length, bad_length_or_zero, read_quantity, refused,
                            setting)

METHODS = ("laser", "waterjet", "plasma")  # aicad.kits.cut.cut_rules.METHODS (a test keeps them one)


def _bad_kerf(value) -> str | None:
    """Why a `[cut] kerf` is not one: a length over 0, at most 5mm (None: the method's typical)."""
    if value is None:
        return None
    if not is_quantity(value, "length") or not 0 < value.value <= 5:
        return "expected a length over 0 and at most 5mm, like \"0.2mm\""
    return None


_THICKEST_TEXT = ("expected a table of lengths over 0 by material or family, like { steel = \"12mm\", aluminium = "
                  "\"8mm\" }")


def _bad_thickest(value) -> str | None:
    """Why a `[cut] thickest` is not one: `(name, length over 0)` pairs."""
    if not isinstance(value, tuple) or any(
            not (isinstance(pair, tuple) and len(pair) == 2 and isinstance(pair[0], str)
                 and is_quantity(pair[1], "length") and pair[1].value > 0) for pair in value):
        return _THICKEST_TEXT
    return None


def _read_thickest(raw, filename: str, key: str) -> tuple:
    if not isinstance(raw, dict):
        raise refused(filename, key, _THICKEST_TEXT)
    return tuple((str(name), read_quantity(v, "length", filename, f"{key}.{name}")) for name, v in raw.items())


@dataclass(frozen=True)
class CutSettings(Settings):
    """`[cut]`: the method, its kerf (None: the method's typical) and the thickest plate the shop cuts (the module
    docstring)."""

    section: ClassVar[str] = "cut"
    help: ClassVar[str] = (
        "profile cutting from plate, read on cut parts (the cut lints, aicad help lints; the fab pack's cut.md and\n"
        "cut/); each default typical, on its source in aicad.kits.cut.cut_rules: a shop's own figures go here")

    method: str = setting(
        "laser", '"laser"',
        "or \"waterjet\" or \"plasma\": cut-small-hole's least hole (a laser about the thickness, a\n"
        "waterjet 1mm, a plasma 1.5 times the thickness) and cut-thickness's thickest plate", values=METHODS)
    kerf: Quantity | None = setting(
        None, '"0.2mm"',
        "an example (default: the method's, laser 0.2, waterjet 0.9, plasma 1.5mm): no hole is cut\n"
        "narrower; cut.md names it (the shop offsets its path by half of it)", unit="length", check=_bad_kerf)
    thickest: tuple = setting(
        (), '{ steel = "12mm" }',
        "an example (default: the method's, a laser's mild steel 20mm): the thickest\n"
        "plate the shop cuts, by material name or family (steel, stainless, aluminium, brass): cut-thickness",
        read=_read_thickest, check=_bad_thickest)


@dataclass(frozen=True)
class WireSettings(Settings):
    """`[wire]`: wire EDM (`aicad.kits.cut.wire_rules` gives the sources): the wire, its spark gap, how far it leans and
    the least hole it is threaded through."""

    section: ClassVar[str] = "wire"
    help: ClassVar[str] = ("wire EDM, read on the faces a wire cuts (the wire lints, aicad help lints; the fab pack's wire.md);\n"
                           "each default on its source in aicad.kits.cut.wire_rules: a shop's own figures go here")

    wire: Quantity = setting(0.25 * mm, '"0.25mm"', "the wire's diameter (0.1 to 0.3mm): wire-corner's radius is half of it "
                                                    "and the gap", unit="length", check=bad_length)
    gap: Quantity = setting(0.025 * mm, '"0.025mm"', "the spark gap each side of the wire", unit="length",
                            check=bad_length_or_zero)
    taper: Quantity = setting(30 * deg, '"30deg"', "wire-path: the most the wire leans from its face's middle line, 0 to "
                                                   "30deg", unit="angle", check=bad_draft)
    start_hole: Quantity = setting(1 * mm, '"1mm"', "wire-narrow: the least hole an inside profile's wire is threaded "
                                                    "through", unit="length", check=bad_length)


SETTINGS = (CutSettings, WireSettings)  # the kit's `settings`
