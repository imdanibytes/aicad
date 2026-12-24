"""A GT2 belt's end held in a print: `mech.belt_clamp()`, a hole spec (`aicad.hole.spec.HoleSpec`) that `Holes` cuts as a
slot with ridges the belt's teeth drop between. Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.hole.make import length_text
from aicad.hole import HoleError, HoleSpec, Segment
from aicad.hole.spec import mm_text
from aicad.kits.mech.catalogue.drive_data import CLAMP_PRINTED, CLAMP_TEETH, POLYTECH, gt2_belt

TEETH_ON = {"u": ("+v", "-v"), "v": ("+u", "-u")}  # the wall the ridges stand on, by the way the slot runs
CLAMP_DEPTH = 0.5 * mm  # assumed: how far a belt clamp's slot runs past the belt's width (G2b)
CLAMP_PLAIN = 16 * mm  # a plain slot's default length: eight teeth (G2b; Polytech's six at least)


def belt_clamp(width: Quantity = 6 * mm, teeth=8, *, length: Quantity | None = None, along: str = "u",
               teeth_on: str | None = None) -> HoleSpec:
    """A printed clamp for a GT2 belt's end (G2b spec §2): a slot drilled into the face, `along` its u or v, as deep
    as the belt is wide + 0.5mm (assumed), as wide as the belt is thick (1.38mm, NopSCADlib) + `[fits] clearance`; with
    `teeth` (default 8: a printed clamp's 8 to 10, Polytech's six at least) ridges 0.75mm tall and 1mm wide at the 2mm
    pitch on its `teeth_on` wall (default "-v", or "-u" along v) that the belt's teeth drop between; `teeth=False` a
    plain slot `length` long (default 16mm) for a screwed plate. A port on it (`self.port("clamp_a", self.clamp_a)`)
    is a `mech.Belt` end: the belt leaves the slot's end that faces its next wrap, on its pitch line,
    `clamp_pitch_offset` from the slot's centre line away from the ridged wall (the belt centred in its play), on its
    mid-plane (`CLAMP_DEPTH` + half its width below the face)."""
    source = caller_source()
    belt = gt2_belt(require(width, "length", "mech.belt_clamp width", source))
    if teeth is False:
        L = CLAMP_PLAIN if length is None else require(length, "length", "mech.belt_clamp length", source)
        if not L.value > 0:
            raise HoleError(f"mech.belt_clamp length must be positive, got {L}", source=source)
        count = None
    elif isinstance(teeth, int) and not isinstance(teeth, bool) and teeth >= 1:
        if length is not None:
            raise HoleError("mech.belt_clamp length= is a plain slot's (teeth=False); a toothed one is its teeth x "
                            "2mm long", source=source)
        count, L = teeth, teeth * Quantity(belt.pitch.value, "length")
    else:
        raise HoleError(f"mech.belt_clamp teeth is a whole number of teeth, one or more (default {CLAMP_TEETH}: six "
                        f"at least to hold the belt, Polytech) or False for a plain slot, got {value_text(teeth)}",
                        source=source)
    if along not in TEETH_ON:
        raise HoleError(f"mech.belt_clamp along is 'u' or 'v' (the drilled face's axis it runs along), got "
                        f"{value_text(along)}", source=source)
    wall = TEETH_ON[along][1] if teeth_on is None else teeth_on
    if wall not in TEETH_ON[along]:
        raise HoleError(f"mech.belt_clamp teeth_on is {' or '.join(repr(w) for w in TEETH_ON[along])} for a slot "
                        f"along {along}, got {value_text(teeth_on)}", source=source)
    depth = Quantity(belt.width.value, "length") + CLAMP_DEPTH
    thick = Quantity(belt.thickness.value, "length")
    slot = Segment("rect", thick, depth, role="clamp", allowance="clamp",
                   label=f"slot ({mm_text(L.value)} long, {mm_text(depth.value)} deep)",
                   note=f"the GT2 belt's {mm_text(thick.value)} thickness (NopSCADlib)")
    what = f"{count} teeth: ridges 0.75mm x 1mm at the 2mm pitch (typical)" if count else "a plain slot"
    sources = (f"{what}; engaged six teeth at least: {POLYTECH}", f"a printed clamp's 8 to 10 teeth: {CLAMP_PRINTED}",
               "the slot 0.5mm deeper than the belt is wide (assumed)")
    args = [f"width={length_text(belt.width)}"] if belt.width.value != 6 else []
    if teeth is False:
        args.append("teeth=False")
        if length is not None:
            args.append(f"length={length_text(L)}")
    elif teeth != CLAMP_TEETH:
        args.append(f"teeth={teeth}")
    if along != "u":
        args.append(f"along={along!r}")
    if teeth_on is not None:
        args.append(f"teeth_on={wall!r}")
    return HoleSpec("belt_clamp", belt, None, (slot,), sources=sources, call=f"mech.belt_clamp({', '.join(args)})",
                    teeth=count, clamp_length=L, along=along, teeth_on=wall)


def clamp_pitch_offset(spec: HoleSpec) -> float:
    """How far (mm) a clamp's belt's pitch line lies from its slot's centre line, away from the ridged wall: the belt
    centred in its play, its tooth tips half its thickness from the centre, the pitch line 1.004mm over them."""
    belt = spec.item
    return belt.pitch_height.value - belt.thickness.value / 2
