"""The fdm kit's settings (open core spec §4.4): `[fdm]`, the FDM printer's, and `[sls]`, which has no keys yet. Each
an `aicad.settings.Settings`, declared by the kit's `Kit(settings=...)` and read through `Profile.settings("fdm")`.
The printing lints, `min_wall()` and `max_overhang()` with no argument, holds' printed sections and the hole
vocabulary's printed sizes read `[fdm]`.

Light: imports `aicad.settings` and the units alone (never OCP, `aicad.kernel` or the kit's heavier modules)."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, deg, mm
from aicad.settings import Settings, read_direction, read_lengths, read_number, refused, setting


def _bad_layer_height(layer_height: Quantity, nozzle: Quantity) -> str | None:
    """Why `layer_height` is not a layer height for `nozzle` (it must be
    > 0 and at most the nozzle: the overhang lint's plate, the mesh
    tolerance), or None."""
    if 0 < layer_height.value <= nozzle.value and math.isfinite(layer_height.value):
        return None
    return f"must be > 0 and at most the nozzle ({nozzle}), got {layer_height}"


def _bad_walls(walls: object) -> str | None:
    """Why `walls` is not a wall count (a whole number, 1 or more), or None (E1)."""
    if isinstance(walls, int) and not isinstance(walls, bool) and walls >= 1:
        return None
    return f"walls is how many perimeters the slicer lays, a whole number like 3, got {walls!r}"


def _bad_infill(infill: object) -> str | None:
    """Why `infill` is not an infill density (a number over 0, at most 1), or None (E1)."""
    if isinstance(infill, (int, float)) and not isinstance(infill, bool) and 0 < infill <= 1 and math.isfinite(infill):
        return None
    return f"infill is the core's density, a number over 0 and at most 1 like 0.4 (40%), got {infill!r}"


def _bad_safety(safety: object) -> str | None:
    """Why `safety` is not a pair of safety factors (short, sustained), each 1 or more, or None (E1)."""
    if safety is None:
        return None
    if (isinstance(safety, tuple) and len(safety) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 1 and math.isfinite(v)
                    for v in safety)):
        return None
    return (f"safety is a factor of 1 or more for both kinds of load (safety = 3), or one each (safety = {{ short = "
            f"2.5, sustained = 4 }}), got {safety!r}")


def _read_safety(raw: object, filename: str, key: str) -> tuple:
    """`safety = 3` (both kinds of load) or `safety = { short = 2.5, sustained = 4 }` as (short, sustained) (E1)."""
    if isinstance(raw, dict):
        unknown = set(raw) - {"short", "sustained"}
        if unknown or len(raw) != 2:
            raise refused(filename, key, f"expected {{ short = 2.5, sustained = 4 }}, got {raw!r}")
        value = (raw["short"], raw["sustained"])
    else:
        value = (raw, raw)
    return tuple(read_number(v, filename, key) for v in value)  # checked by `_bad_safety` as the settings are made


def _read_volume(raw: object, filename: str, key: str) -> tuple:
    return read_lengths(raw, 3, filename, key)


@dataclass(frozen=True)
class FdmSettings(Settings):
    """`[fdm]`: the FDM printer's settings, defaulting to a generic 0.4 mm FDM printer. They are what the FDM lints
    use on a part whose process is `"fdm"`, and what the `min_wall()` / `max_overhang()` checks use, under any
    process, when called without an argument."""

    section: ClassVar[str] = "fdm"
    help: ClassVar[str] = "the printer, read on fdm parts unless a line says otherwise"
    unknown_key: ClassVar[str] = "unknown key"

    nozzle: Quantity = setting(
        0.4 * mm, '"0.4mm"',
        "the extrusion width: a printed section's solid perimeters are walls x nozzle (holds,\n"
        "screw_fits(load=)); a gear's top land is one nozzle at least (aicad help gears)", unit="length")
    # `layer_height` (> 0, at most the nozzle) is also the overhang lint's plate: a flat face within the first layer
    # is skipped
    layer_height: Quantity = setting(
        0.2 * mm, '"0.2mm"',
        "over 0, at most the nozzle: potential-overhang and max_overhang() skip a face within\n"
        "the first layer; a nut trap's bridge layer (hole.nut_trap); export's mesh tolerance (a quarter of it)",
        unit="length")
    min_wall: Quantity = setting(
        0.8 * mm, '"0.8mm"',
        "thin-wall; min_wall() with no argument, on any process; a hole spec's under-seat check\n"
        "(aicad help holes); the floor under fdm.split's seam inserts and nut traps; the gear kit's bore and rim walls",
        unit="length")
    max_overhang: Quantity = setting(
        45 * deg, '"45deg"',
        "from vertical: potential-overhang; max_overhang() with no argument, on any process; a\n"
        "printed hole across the layers turns teardrop past it (aicad help holes)", unit="angle")
    # The widest round top (a horizontal hole's roof: its diameter) or round underside rising from the plate (a bottom
    # edge's round: its radius) that prints without support, measured across its downward-facing part: a curved face
    # steeper than `max_overhang` is not flagged when it is this wide or narrower. A round underside is exempt only
    # when it reaches the plate (its lowest steep point within the first layer) and its steep part lies within its
    # radius of the plate; anything off the plate or higher is flagged at any width
    # (`aicad.kernel.print_lints.overhangs`).
    max_round_top: Quantity = setting(
        5 * mm, '"5mm"',
        "potential-overhang and max_overhang() leave alone a round top (a hole's roof) or\n"
        "a round underside on the plate this wide or narrower", unit="length")
    print_direction: tuple = setting(
        (0, 0, 1), "[0, 0, 1]",
        "the way the layers stack, in each part's own axes (a part's class sets its own:\n"
        "print_direction = (0, 0, -1)): potential-overhang, load-across-layers, the hole teardrop rule, holds' across-\n"
        "layer allowables, export --each's print pose (aicad help layout)", read=read_direction)
    build_volume: tuple = setting(
        (220 * mm, 220 * mm, 250 * mm), '["220mm", "220mm", "250mm"]',
        "exceeds-build-volume, axis by axis; mech.Rack's longest\n"
        "piece; a part larger than the bed is cut with fdm.split (aicad help fdm)", read=_read_volume)
    # E1: the perimeters a slicer lays round every section (a count), the core's density (0 to 1), and the safety
    # factors (short, sustained) or None for E1's design choices (2.5, 4): `aicad.strength.data` reads them (the
    # walls-plus-infill section, the allowable)
    walls: int = setting(3, "3", "the perimeters a slicer lays round each section: holds, screw_fits(load=) and mass() count them solid",
                         check=_bad_walls)
    infill: float = setting(0.4, "0.4", "the core's density, over 0 and at most 1: holds' sections, screw_fits(load=)'s boss,\n"
                            "mass()", check=_bad_infill)
    skin: Quantity = setting(0.8 * mm, '"0.8mm"', "the solid layers a slicer lays under each top and over each bottom: mass()",
                             unit="length")
    safety: tuple | None = setting(
        None, "{ short = 2.5, sustained = 4 }",
        "holds' and screw_fits(load=)'s safety factors (the default: E1's\n"
        "design choices, as shown); safety = 3 sets both (aicad help structure)", read=_read_safety, check=_bad_safety)

    def invalid(self) -> tuple | None:
        problem = _bad_layer_height(self.layer_height, self.nozzle)
        return None if problem is None else ("layer_height", problem)


@dataclass(frozen=True)
class SlsSettings(Settings):
    """`[sls]`: powder-bed sintering's settings; it has no keys yet (the section may stand, empty)."""

    section: ClassVar[str] = "sls"
    help: ClassVar[str] = "no keys yet: the section may stand, empty; a key in it is refused"
    unknown_key: ClassVar[str] = "unknown key ([sls] has no settings yet)"


SETTINGS = (FdmSettings, SlsSettings)  # the kit's `settings`, in this order
