"""The resin kit's settings: `[sla]`, the resin printer, its layers and the limits its lints hold a part to, read
through `Profile.settings("sla")`. The defaults are a mid-size desktop printer's, no one machine's.

**Some limits are provisional.** `max_overhang`, `max_ledge`, `max_bridge` and the drain hole the fixes name are
Formlabs' figures for the Form 2 (`FORM_2`: Clear resin at 0.1mm layers). The rest are aicad's choices, not yet held
against test prints (`PROVISIONAL`). Set your printer's own as its prints show them; a resin that differs gives its own in
`[materials.<name>]` (`resin_materials.LIMITS`), and `for_part` is what one part is held to.

Light: imports `aicad.settings`, `aicad.process`, the sources and the units alone."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.sources import Source
from aicad.core.units import Quantity, deg, mm, mm2
from aicad.process import print_limit
from aicad.settings import (Settings, bad_length, bad_length_or_zero, declared, defaults, read_direction, read_lengths,
                            setting)

FORM_2 = Source("Formlabs, Design specifications for 3D models (Form 2)", "Clear resin, 100 micron layers: supported "
                "wall 0.4mm, unsupported overhang 3mm and 19deg from level, span held at both ends 21mm (a beam 5mm wide "
                "and 3mm thick), drain hole 3.5mm", "maker",
                url="https://formlabs.com/global/support/Design-Specs/")
PROVISIONAL = ("max_cup_area", "max_layer_area", "first_layer_bevel", "tilt", "max_hand_hold", "max_stuck_area", "pry_gap",
               "roof_fill", "brush_gap")
FILLS = 0.25  # of the part above a roof, how much of it fills in below (`roof_fill`): 2mm of part left a 1mm notch open, 9mm did not
SPARE = 0.5  # mm: what a pry notch is drawn over what the blade needs
DRAIN = 3.5 * mm  # a drain hole's least diameter (`FORM_2`)


def _bad_area(value) -> str | None:
    if isinstance(value, Quantity) and value.dim == "area" and 0 < value.value < float("inf"):
        return None
    return 'expected an area more than 0mm2, like "150mm2"'


def _bad_overhang(value) -> str | None:
    if isinstance(value, Quantity) and value.dim == "angle" and 0 <= value.value < 90:
        return None
    return 'expected an angle from vertical of 0deg or more and under 90deg, like "45deg"'


def _bad_layers(value) -> str | None:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return None
    return f"expected how many layers, a whole number like 5, got {value!r}"


def _read_three(raw: object, filename: str, key: str) -> tuple:
    return read_lengths(raw, 3, filename, key)


@dataclass(frozen=True)
class SlaSettings(Settings):
    """`[sla]`: the resin printer, its layers and its lints' limits (the module docstring says which are provisional)."""

    section: ClassVar[str] = "sla"
    help: ClassVar[str] = ("resin printing (SLA, MSLA, DLP), read on sla parts (aicad help resin); some limits are "
                           "provisional:\nset your printer's own as its prints show them; a resin gives its own in "
                           "[materials.<name>]")

    build_volume: tuple = setting(
        (200 * mm, 120 * mm, 200 * mm), '["200mm", "120mm", "200mm"]',
        "sla-build-volume: the plate's two sides, either way round, and the height", read=_read_three)
    layer_height: Quantity = setting(0.05 * mm, '"0.05mm"', "resin.md's layer count", unit="length", check=bad_length)
    bottom_layers: int = setting(5, "5", "how many first layers get the long exposure, which swells them: sla-first-layers",
                                 check=_bad_layers)
    transition_layers: int = setting(
        8, "8", "how many layers after those fade to the normal exposure, still swelled: sla-first-layers", check=_bad_layers)
    print_direction: tuple = setting(
        (0, 0, 1), "[0, 0, 1]",
        "the way the layers stack, in each part's own axes, away from the build plate (a part's\n"
        "class sets its own: print_direction = (0, 0, -1), or a tilt like (0, 0.5, 0.866))", read=read_direction)
    min_wall: Quantity = setting(
        0.8 * mm, '"0.8mm"', "thin-wall, and min_wall() with no argument on an sla part (Formlabs prints 0.4mm;\n"
        "thicker survives washing and handling)", unit="length", check=bad_length)
    max_overhang: Quantity = setting(
        71 * deg, '"71deg"', "from vertical: a flatter face is a ledge (sla-supports-inside), and max_overhang()\n"
        "with no argument on an sla part (Formlabs: 19deg from level)", unit="angle", check=_bad_overhang)
    max_ledge: Quantity = setting(
        3 * mm, '"3mm"', "sla-supports-inside: how far a ledge held on one side reaches with no support\n"
        "(Formlabs)", unit="length", check=bad_length_or_zero)
    max_bridge: Quantity = setting(
        21 * mm, '"21mm"', "sla-supports-inside: how far a ceiling held on both sides spans with no support (Formlabs,\n"
        "on a beam 5mm wide: a wide ceiling may want less)", unit="length", check=bad_length_or_zero)
    max_cup_area: Quantity = setting(
        150 * mm2, '"150mm2"', "sla-suction-cup: a sealed hollow open to the film over more than this (provisional)",
        unit="area", check=_bad_area)
    max_layer_area: Quantity = setting(
        5000 * mm2, '"5000mm2"', "sla-large-layer: one layer's cured area (provisional)", unit="area", check=_bad_area)
    first_layer_bevel: Quantity = setting(
        0.4 * mm, '"0.4mm"', "sla-first-layers: the bevel an edge on the build plate needs, up past the bottom and\n"
        "transition layers; 0mm: not read (provisional)", unit="length", check=bad_length_or_zero)
    max_hand_hold: Quantity = setting(
        35 * mm2, '"35mm2"', "sla-way-under: the hold a hand levers off the build plate: the area on it, times half its\n"
        "narrow side over the part's height (provisional: 33mm2 came off a Saturn 2 by hand, 45mm2 did not)", unit="area",
        check=_bad_area)
    max_stuck_area: Quantity = setting(
        7100 * mm2, '"7100mm2"', "sla-way-under: the area on the build plate for each notch, where a hand can't lever the part\n"
        "off (provisional: a screwdriver twisted in one notch freed 7070mm2)", unit="area", check=_bad_area)
    pry_gap: tuple = setting(
        (12 * mm, 3 * mm, 1 * mm), '["12mm", "3mm", "1mm"]', "sla-way-under and resin.PryNotch: the gap a flat screwdriver needs, how "
        "wide,\nhow far under the part, how high (provisional)", read=_read_three)
    roof_fill: Quantity = setting(
        2 * mm, '"2mm"', "sla-way-under and resin.PryNotch: how far a roof over the build plate can fill in downward as the layers\n"
        "above it are lit, at most: a quarter of what is above it, up to this; 0mm: not read (provisional: a notch 1mm high under\n"
        "9mm of part closed)", unit="length", check=bad_length_or_zero)
    brush_gap: Quantity = setting(
        2 * mm, '"2mm"', "sla-hard-to-wash: the space a brush needs between walls to clean what is there; 0mm: not read\n"
        "(provisional: on a printed coupon, pockets up to 1.5mm across kept their resin)", unit="length", check=bad_length_or_zero)
    tilt: Quantity = setting(
        30 * deg, '"30deg"', "sla-orientation: how far it tries tilting a part off each of its axes (provisional)",
        unit="angle", check=_bad_overhang)


def long_lit(sla: SlaSettings) -> float:
    """How far up (mm) the layers get more than the normal exposure, and swell: the bottom layers and those that fade."""
    return (sla.bottom_layers + sla.transition_layers) * sla.layer_height.value


def opening(high: float, fill: float, tall: float) -> float:
    """How high (mm) to leave the space under a part whose top there is `tall` above the plate, for `high` of it to stay open:
    its roof fills in by `FILLS` of the part above it, up to `fill`."""
    return max(high, min(high + fill, (high + FILLS * tall) / (1 + FILLS)))


def notch_size(sla: SlaSettings) -> tuple:
    """`(wide, deep, high)` (mm) of a pry notch, `pry_gap` with `SPARE`, and what the first layers' swelling takes off its sides
    and back: its height is what must stay open, the notch is drawn as high as `opening` says."""
    wide, deep, high = (q.value for q in sla.pry_gap)
    lost = sla.first_layer_bevel.value + SPARE
    return wide + 2 * lost, deep + lost, high + SPARE


def for_part(part, profile) -> tuple[SlaSettings, dict]:
    """`(settings, said)`: `[sla]` as `part` is held to it, its resin's own limits laid over the printer's, and for each
    setting where its value is given, in words: `"[materials.blu] max_ledge"`, or `[sla]`'s, said to be provisional
    where it is still aicad's own guess."""
    values, said = {}, {}
    for key in declared(SlaSettings):
        values[key], said[key] = print_limit(part, profile, key)
        if key in PROVISIONAL and said[key].startswith("[sla]") and values[key] == getattr(defaults("sla"), key):
            said[key] += ", aicad's provisional default"
    return SlaSettings(**values), said


SETTINGS = (SlaSettings,)  # the kit's `settings`
