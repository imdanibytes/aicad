"""Holes for a dowel pin and for a wood screw (hardware spec §3): `hole.dowel(pin, fit="press" | "slip")`, and
`hole.clearance(WOOD_8_PAN)` / `hole.pilot(WOOD_8_PAN, "hardwood")` (`hole.make` hands a `WoodScrew` here), so the
connection graph finds a wood screw as it finds a machine screw: through a clearance hole into a pilot, either way up.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.catalog import CatalogError, WoodScrew
from aicad.core.units import mm, value_text
from aicad.errors import caller_source
from aicad.hole.spec import HoleError, HoleSpec, Segment

DOWEL_FITS = {"press": "press", "slip": "slide"}  # hole.dowel's fit: the printed bore's allowance (`BORE_FITS`)
WOOD_PILOTS = ("hardwood", "softwood")


def _pin_spec(pin, source):
    from aicad.core.part import Part
    from aicad.parts.pin_data import DowelPinSpec, dowel_pin

    spec = getattr(pin, "spec", None) if isinstance(pin, Part) else pin
    if isinstance(spec, str):
        spec = dowel_pin(spec)
    if not isinstance(spec, DowelPinSpec):
        raise CatalogError(f"hole.dowel: expected a dowel pin (DowelPin(\"ISO 8734 2\", length=12*mm), its spec, or "
                           f"its name \"ISO 8734 2\"), got {value_text(pin)}", source=source)
    return spec


def dowel(pin, fit: str = "press") -> HoleSpec:
    """The hole a dowel pin (`aicad.parts.DowelPin`, its spec or its name) goes in, at its nominal diameter: `fit=
    "press"` the side it is pressed into, drilled and reamed H7 (an m6 pin's light press: eng-tips' dowel-hole
    practice); `fit="slip"` the side that locates on it and lifts off, F7 (typical). The class is the drawing's
    (`⌀2 H7 (+0.01/0)`) on a part not printed; on FDM the bore takes the printed press or slide allowance instead
    (`hole.bore`'s 0.1 or 0.4mm), as a printed part cannot hold an ISO 286 class. Through the material it starts in
    unless `Holes(spec, depth)` gives a depth (a blind dowel hole: the pin's engagement)."""
    from aicad.parts.pin_data import DOWEL_HOLE, PRESS_CLASS, SLIP_CLASS, SLIP_HOLE

    source = caller_source()
    spec = _pin_spec(pin, source)
    if not isinstance(fit, str) or fit not in DOWEL_FITS:
        raise HoleError(f"hole.dowel fit is 'press' (the side it is pressed into, reamed H7) or 'slip' (the side "
                        f"that lifts off it, F7), got {value_text(fit)}", source=source)
    iso, cite = (PRESS_CLASS, DOWEL_HOLE) if fit == "press" else (SLIP_CLASS, SLIP_HOLE)
    allowance = DOWEL_FITS[fit]
    segment = Segment("circle", spec.d, None, allowance=allowance,
                      label=f"dowel bore ({spec.standard} {spec.d.value:g} {spec.fit} pin, {fit}: {iso})",
                      note=f"the pin's nominal diameter; {iso} machined (ISO 286), the {allowance} allowance printed")
    pin_source = next(iter(spec.sources().values()), "")
    call = f'hole.dowel("{spec.name}"' + (f", fit={fit!r}" if fit != "press" else "") + ")"
    return HoleSpec("bore", spec, allowance, (segment,), sources=(f"{cite.title}: {cite.url or cite.note}",
                                                                  pin_source), call=call, iso_fit=iso)


# --- wood screws ----------------------------------------------------------------------------------------------------


def wood_clearance(screw: WoodScrew, fit: str, seat, source) -> HoleSpec:
    """A wood screw's shank (clearance) hole, the makers' chart's (its `clearances["normal"]`), the head on the face
    it is drilled from (a pan head on the surface; a countersunk head with `seat="countersink"`, a cone of its own
    angle, its mouth the head's width)."""
    if fit not in screw.clearances:
        raise CatalogError(f"hole.clearance: {screw.name} has the fits {', '.join(screw.clearances)}, got "
                           f"{value_text(fit)}", source=source)
    bore = Segment("circle", screw.clearances[fit], None, label="shank hole",
                   note=f"{screw.name}'s {fit} shank hole (the makers' drill chart)")
    if seat is None:
        segments = (bore,)
    elif seat == "countersink":
        if screw.head != "countersunk":
            raise HoleError(f"{screw.name} is a pan head: it bears on the surface, no seat", source=source)
        import math

        half = screw.head_angle.value / 2
        length = (screw.head_d.value - bore.d.value) / (2 * math.tan(math.radians(half)))
        segments = (Segment("cone", screw.head_d, length * mm, role="seat", d_end=bore.d, angle=screw.head_angle,
                            label=f"countersink ({screw.name}, {screw.head_angle.value:g}deg)"), bore)
    else:
        raise HoleError(f"hole.clearance seat for a wood screw is None (a pan head) or 'countersink', got "
                        f"{value_text(seat)}", source=source)
    call = f"hole.clearance({screw.name}" + (f", {fit!r}" if fit != "normal" else "") + \
        (f", seat={seat!r}" if seat else "") + ")"
    return HoleSpec("clearance", screw, fit, segments, sources=(screw.source,), seat=seat, call=call,
                    recess=0 * mm if seat else None)


def wood_pilot(screw: WoodScrew, kind: str, source) -> HoleSpec:
    """A wood screw's pilot (lead) hole for its thread, `kind` "hardwood" or "softwood" (the makers' straight-bit
    chart: `pilot_hardwood`, `pilot_softwood`), as drilled: no allowance on any process. Its screw engages at least
    `WOOD_ENGAGE`·d (`hole.checks.min_engagement`)."""
    if kind not in WOOD_PILOTS:
        raise HoleError(f"hole.pilot kind for a wood screw is 'hardwood' or 'softwood' (its pilot by the makers' "
                        f"chart), got {value_text(kind)}", source=source)
    d = screw.pilot_hardwood if kind == "hardwood" else screw.pilot_softwood
    segment = Segment("circle", d, None, allowance="none", label=f"pilot ({kind})",
                      note=f"{screw.name}'s {kind} pilot (the makers' straight-bit chart)")
    return HoleSpec("pilot", screw, None, (segment,), sources=(screw.source,),
                    call=f"hole.pilot({screw.name}, kind={kind!r})")


__all__ = ["DOWEL_FITS", "WOOD_PILOTS", "dowel", "wood_clearance", "wood_pilot"]
